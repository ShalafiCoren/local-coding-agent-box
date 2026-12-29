# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES             un agente local dentro de una caja: un contenedor de wslc que solo ve
                     UNA carpeta de Windows y llega al motor local
  POR QUE            un harness con shell en el host llega a todo el disco
  NORMAS             lo que el agente lee al empezar: memoria en MEMORIA.md, respuestas directas
  ARNESES            como se lanza cada harness, con conversacion y sin ella
  PERFILES           general, ciber y reversing: imagen, normas y plantillas de cada uno
  abierto()          el primer servicio protegido que contesta sin clave, o ''
  caja_cerrada()     True si ningun servicio protegido contesta sin clave
  motor_host()       donde busca la caja al motor: host.wslc.internal, o la IP del switch
  carpeta_permitida()  la caja no se abre sobre sus propias carpetas, ni sobre una raiz
  elige_carpeta()    la ventana de Windows para elegir carpeta
  abre_carpeta()     la carpeta del agente en el Explorador de Windows
  despedida()        al salir, dice donde quedo lo hecho y lo abre con Intro
  prepara_arnes()    escribe la configuracion del harness FUERA de la carpeta del agente
  pon_normas()       crea AGENTS.md en la carpeta si no lo tiene (para Letta)
  del_modelo()       un dato de la ficha del modelo que se sirve: ojos, muestreo, opciones
  ranuras()          cuantas sesiones a la vez pide el capataz en uso (su `motor.json`)
  levanta_motor()    enciende llama-server con el modelo, el contexto y las opciones de su ficha
  Guardia            si el motor o la pasarela se caen a mitad de un encargo, los levanta otra vez
  Turno              que dos ventanas no enciendan el motor a la vez
  estado_de()        donde guarda el capataz lo de una carpeta, aunque otra se llame igual
  Ocupada            que dos ventanas no trabajen sobre la misma carpeta
  trabaja()          si el capataz esta trabajando ahora en esa carpeta
  Despierto          mientras trabaja y hay corriente, Windows no suspende el equipo
  zona()             la hora local para la caja, que no tiene zonas horarias
  Entorno            levanta el motor y la pasarela si hacen falta, y los para al salir
  ejecuta()          una tarea sin conversacion: contenedor nuevo, salida a fichero
  interactivo()      una conversacion con el agente en esta consola
  encargo()          un encargo entero, que lleva el capataz hasta que funciona
  acceso()           el icono para abrir en Windows lo que ha entregado
  avisa()            un aviso de Windows al terminar, sin quitar el foco
  Entregas           mira si el capataz entrega algo mientras dura la conversacion
  plantillas()       las tareas de ejemplo que salen al escribir /
  contexto_motor()   el contexto con que arranco el motor; Pi se ajusta a el
  menu()             el menu de la consola: carpeta nueva, la ultima u otra
  main()             linea de comandos

---

**LA CAJA.** El harness corre DENTRO de un contenedor de `wslc`. El contenedor monta:

  /work      la carpeta del agente (lectura y escritura): lo unico del disco que ve
  /agente    la configuracion del harness, fuera de la carpeta del agente
  /sesiones  los registros de cada sesion, fuera de la carpeta: el agente no los reescribe
  /encargo   el estado del capataz: pedido, plan y pruebas. El que construye no puede tocarlo
  /lecciones lo aprendido en otros encargos

Y le pasa `CAJA_WINDOWS`, la ruta de Windows de /work: con ella, `extensiones\rutas.ts`
enseña en el pie de Pi donde esta /work, da la ruta de Windows de cada fichero que escribe
y entiende las rutas de Windows que se le den (`prueba_rutas.py`).

**EL MOTOR Y LA RED.** La caja busca el motor en `CAJA_MOTOR_HOST`, por defecto
`host.wslc.internal`: el loopback del host. Con los ajustes de fabrica de wslc, el contenedor
alcanza TODO lo que escucha en el 127.0.0.1 del host, y un servicio que se fie de la cabecera
`Host` le contesta como si la peticion fuera local. Por eso, antes de abrir la caja,
`caja_cerrada()` comprueba que cada URL de `CAJA_SERVICIOS_PROTEGIDOS` pide clave. Para cortar
el loopback del todo: `session.hostLoopback: none` en `%LOCALAPPDATA%\wslc\settings.yaml` y
`CAJA_MOTOR_HOST=switch`. Entonces la caja solo llega a la pasarela (`pasarela.py`), que
publica el puerto del motor en la IP del Default Switch, y nada mas.

La pasarela se lanza siempre, porque ademas VIGILA esta ventana: si se cierra de golpe, ella
para el contenedor y, si lo encendio la caja, el motor.

**LA MEMORIA** es un fichero que se puede leer: `MEMORIA.md` dentro de la carpeta. Pi lee
las NORMAS desde su carpeta de configuracion (`<agent-dir>/AGENTS.md`), asi que no hay que
escribir nada en la carpeta del usuario. Las normas llevan la fecha del dia: sin ella, Pi
apuntaba en la memoria una fecha inventada.

**Letta Code no usa MEMORIA.md**: guarda en su propia memoria (MemFS), tambien en markdown,
en `CONFIG\letta\<carpeta>\lc-local-backend\memfs\<agente>\memory\MEMORY.md`. Y deja en la
carpeta del agente un `.letta\settings.local.json`. Medido en dos corridas: la primera dijo
«lo he apuntado en MEMORIA.md» y ese fichero no existia.

**LO QUE NO CIERRA**: el contenedor tiene salida a internet (la necesitan curl, npm y pip).
Y el agente es root dentro del contenedor; fuera de el no es nadie.

**EL MODELO** sale del fichero de modelos (`CAJA_MODELOS`, `modelos.json`; hay un ejemplo en
`modelos.ejemplo.json`): el que diga `CAJA_MODELO`, o el primero de `preferidos` que este en el
disco. Su ficha dice con que llama-server se sirve, su contexto, sus ojos y su muestreo. Las
rutas, el puerto y las imagenes, en `ajustes.py`.

    python -P caja.py --menu                     # el menu: elegir carpeta y conversar
    python -P caja.py --carpeta <dir> "tarea"    # una tarea sin conversacion
    python -P caja.py --carpeta <dir> --interactivo
    python -P caja.py --carpeta <dir> --encargo "hazme ..."     # lo lleva el capataz
    python -P caja.py --carpeta <dir> --sigue                  # retoma el que quedo a medias
"""
import argparse
import ctypes
import glob
import io
import json
import msvcrt
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:                                  # con `-P` no entra sola
    sys.path.insert(0, AQUI)
import ajustes                                                         # noqa: E402
import motor                                                           # noqa: E402
import pasarela                                                        # noqa: E402

WSLC = ajustes.WSLC
AJUSTES_WSLC = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'wslc', 'settings.yaml')
IMAGEN = ajustes.IMAGEN
SESIONES = ajustes.SESIONES
CONFIG = ajustes.CONFIG
ENCARGOS = ajustes.ENCARGOS                              # el estado del capataz, por carpeta
LECCIONES = os.environ.get('CAJA_LECCIONES') or ajustes.LECCIONES     # lo aprendido, para todos los encargos
# El banco corre cada medida con una copia congelada del capataz y sus propias lecciones: si se
# edita a mitad, la medida no cambia, y lo que aprende probando no llega a los encargos del usuario.
CAPATAZ = os.environ.get('CAJA_CAPATAZ') or os.path.join(AQUI, 'capataz')
PROYECTOS = ajustes.PROYECTOS
ULTIMA = os.environ.get('CAJA_ULTIMA') or os.path.join(CONFIG, 'ultima-carpeta.txt')      # las pruebas usan otro: el del usuario es suyo
PLANTILLAS = os.path.join(AQUI, 'plantillas')
EXTENSIONES = os.path.join(AQUI, 'extensiones')
PUERTO = ajustes.PUERTO
MOTOR_HOST = ajustes.MOTOR_HOST
# Contexto y cache que pide la caja cuando levanta ella el motor, si la ficha del modelo no dice
# otro contexto. Si el motor ya estaba en marcha, se usa el que tenga. El agente trabaja mejor
# con sesiones cortas y limpias que con una larga.
CONTEXTO, CACHE = ajustes.CONTEXTO, 'q8_0'
# La ficha de cada modelo, en el fichero de modelos (ver modelos.ejemplo.json):
#   nombre      el que sale en la cabecera del menu
#   motor       el llama-server que lo sirve; sin el, CAJA_LLAMA_SERVER. Sin carpeta, el del PATH
#   mas         opciones de llama-server para ese modelo
#   contexto    tokens de contexto; sin el, CAJA_CONTEXTO
#   ranuras     sesiones a la vez; sin el, las que pida el capataz
#   ojos        el proyector de vision (mmproj). Va a mano y a proposito: el proyector de otro
#               modelo con las mismas dimensiones carga sin avisar y describe lo que no hay
#   imagen_min  0 para no pedir `--image-min-tokens 1024` con los ojos
#   muestreo    temperature, top_p, top_k y min_p: los que recomienda la ficha del modelo
# Las rutas relativas van desde la carpeta de los modelos. `--spec-type ngram-mod` en `mas` adivina
# lo que ya esta escrito en la sesion: al reescribir codigo, un modelo paso de 55 a 71-80 tok/s
# sin ocupar mas tarjeta.
MODELO = motor.elegido()
# La cache de sesiones viejas se queda en 1 GB: de fabrica son 8. Los lotes de 2.048 leen casi
# tres veces mas rapido (18.351 tokens: de 53 s a 20) y no ocupan mas tarjeta: escribir baja de
# 50 a 46 tok/s. Medido con tres modelos.
MAS = '--cache-ram 1024 -ub 2048 -b 2048'
# Cuanto puede razonar en cada respuesta, en tokens. Con el razonamiento apagado, el agente daba
# por terminado lo que no habia probado.
RAZONA = {'minimal': 600, 'low': 1500, 'medium': 4000, 'high': 10000}

# Las rutas van escritas enteras. Con «trabaja solo en esta carpeta» y las normas en
# /agente/AGENTS.md, Pi entendio que «esta carpeta» era /agente: escribio alli primos.txt,
# y el banco dejo informe.md y MEMORIA.md en agente/. Sin la ruta, el modelo la adivina.
NORMAS = (
    '# Normas\n\n'
    '- Tu carpeta de trabajo es /work, el directorio actual. Lee y escribe solo ahi.\n'
    '- Una ruta sin carpeta delante (por ejemplo informe.md) va en /work, en su raiz.\n'
    '- /agente y /sesiones son de la configuracion: no escribas en ellas.\n'
    '- Al empezar cualquier sesion, lee /work/MEMORIA.md si existe: es lo que recuerdas de '
    'sesiones anteriores.\n'
    '- Esa memoria la escribe el capataz con lo que ha medido. Solo la cambias si el usuario te lo pide, y '
    'entonces apuntas lo que has comprobado, no lo que esperas.\n'
    '- No digas que algo funciona si no lo has ejecutado ahora. Si no lo sabes, dilo.\n'
    '- Si un fichero es grande, leelo por partes.\n'
    '- Ve al grano: haz lo que se pide, sin rodeos ni relleno.\n'
    '- Responde en español, corto y directo: primero la respuesta. Sin emojis ni adornos.\n')

# PERFILES: lo que cambia entre el agente general, el de ciberseguridad y el de ingenieria
# inversa. La imagen trae las herramientas; las normas y las plantillas, la forma de usarlas.
PERFILES = {
    'general': {
        'titulo': 'Pi con %s' % (motor.ficha(MODELO).get('nombre') or 'el modelo del motor'),
        'imagen': IMAGEN,
        'plantillas': [PLANTILLAS],
        'normas': '',
    },
    'ciber': {
        'titulo': 'CIBERSEGURIDAD: auditar, endurecer, logs, pentest autorizado y CTF',
        'imagen': ajustes.IMAGEN_SEGURIDAD,
        'plantillas': [PLANTILLAS, os.path.join(PLANTILLAS, 'ciber')],
        'normas': ('- Solo actuas sobre sistemas del usuario o con su permiso. Si un objetivo de '
                   'red no consta como suyo, preguntas antes de escanearlo.\n'
                   '- Lo ofensivo es para pentest autorizado, CTF y aprender a defenderse.\n'
                   '- Tienes nmap, netcat, dig, whois, gdb, binwalk, radare2 y Python.\n'),
    },
    'reversing': {
        'titulo': 'INGENIERIA INVERSA: analisis estatico de binarios y firmware, en local',
        'imagen': ajustes.IMAGEN_SEGURIDAD,
        'plantillas': [PLANTILLAS, os.path.join(PLANTILLAS, 'reversing')],
        'normas': ('- No ejecutes los binarios que analizas: analisis estatico (file, strings, '
                   'objdump, readelf, radare2, pefile, lief). Si hace falta ejecutar algo, dilo '
                   'antes y espera la orden.\n'
                   '- Deja los resultados en ficheros .md dentro de la carpeta.\n'),
    },
}

# Rutas donde la caja no se abre, ni dentro ni por encima: la propia caja, sus datos (menos los
# proyectos y los bancos, que son carpetas para el agente), las claves del usuario y las que diga
# CAJA_PROTEGIDAS.
PROTEGIDAS = [AQUI, SESIONES, CONFIG, ENCARGOS, LECCIONES,
              os.path.join(os.path.expanduser('~'), '.ssh'),
              os.path.join(os.path.expanduser('~'), '.claude')] + ajustes.PROTEGIDAS


def contexto_motor(defecto=32768):
    """El contexto con que arranco el motor (`n_ctx` de /props). Se le pregunta a el: si arranca
    con otro contexto, Pi se entera solo."""
    try:
        return int(motor.props()['default_generation_settings']['n_ctx'])
    except (KeyError, TypeError, ValueError):
        return defecto


def _pi_config(dir_cfg, url, perfil='general'):
    """models.json, settings.json, AGENTS.md con la fecha, las plantillas como /ordenes y
    la extension de rutas. Se reescribe en cada arranque: asi lo nuevo llega solo."""
    ctx = contexto_motor()
    ve = 'multimodal' in motor.capacidades()
    # Con `maxTokens` en 4096 un fichero largo no cabia en una respuesta: la orden de escribirlo
    # salia cortada y Pi no la ejecutaba. El muestreo de defecto es el que recomienda Qwen para
    # programar; la ficha del modelo lo cambia.
    modelos = {'providers': {'llamacpp': {
        'baseUrl': url, 'api': 'openai-completions', 'apiKey': 'local',
        'compat': {'thinkingFormat': 'qwen-chat-template', 'supportsDeveloperRole': False,
                   'supportsReasoningEffort': False, 'maxTokensField': 'max_tokens',
                   'thinkingTokenBudgetField': 'thinking_budget_tokens'},
        'models': [{'id': 'qwen', 'reasoning': True, 'input': ['text', 'image'] if ve else ['text'],
                    'contextWindow': ctx, 'maxTokens': min(32768, ctx // 3),
                    'samplingParams': del_modelo('muestreo', {'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'min_p': 0},
                                                 motor.vivo()[1])}]}}}
    # Se resume a los 80.000 tokens, no al llenarse: con mucho contexto el modelo se despista.
    # `httpIdleTimeoutMs`: leer 100.000 tokens de golpe son 5 minutos sin un solo byte.
    opciones = {'quietStartup': 'header', 'hideThinkingBlock': True, 'defaultThinkingLevel': 'off',
                'thinkingBudgets': RAZONA, 'httpIdleTimeoutMs': 1800000,
                'retry': {'maxRetries': 6, 'baseDelayMs': 4000},
                'compaction': {'reserveTokens': max(6000, min(16384, ctx // 8), ctx - 80000),
                               'keepRecentTokens': min(20000, ctx // 4)}}
    for nombre, obj in (('models.json', modelos), ('settings.json', opciones)):
        io.open(os.path.join(dir_cfg, nombre), 'w', encoding='utf-8').write(
            json.dumps(obj, indent=2))
    io.open(os.path.join(dir_cfg, 'AGENTS.md'), 'w', encoding='utf-8', newline='\n').write(
        NORMAS + PERFILES[perfil]['normas'] + '\nFecha de hoy: %s. Tu contexto es de %d tokens.\n'
        % (time.strftime('%Y-%m-%d'), ctx))
    # plantillas (/ordenes) del perfil y extensiones (rutas.ts corrige «work/x»): copias
    # frescas. Las de antes se quitan: si esta carpeta se abrio con otro perfil, sus /ordenes
    # no deben quedarse.
    dp = os.path.join(dir_cfg, 'prompts')
    os.makedirs(dp, exist_ok=True)
    for f in glob.glob(os.path.join(dp, '*.md')):
        os.remove(f)
    for origen in PERFILES[perfil]['plantillas']:
        for f in glob.glob(os.path.join(origen, '*.md')):
            shutil.copyfile(f, os.path.join(dp, os.path.basename(f)))
    dx = os.path.join(dir_cfg, 'extensions')
    os.makedirs(dx, exist_ok=True)
    for f in glob.glob(os.path.join(EXTENSIONES, '*.ts')):
        shutil.copyfile(f, os.path.join(dx, os.path.basename(f)))


def _modelo_local():
    """El id que da el motor en /v1/models. llama.cpp devuelve la ruta del gguf."""
    d = json.loads(urllib.request.urlopen(motor.BASE + '/v1/models', timeout=10).read())
    return d['data'][0]['id']


def _letta_config(dir_cfg, url, perfil='general'):
    """Letta guarda agentes, memoria y proveedor en ~/.letta: la carpeta de config se monta
    ahi. El proveedor se da de alta una vez por carpeta, en un contenedor aparte."""
    marca = os.path.join(dir_cfg, '.conectado')
    if os.path.exists(marca) and io.open(marca, encoding='utf-8').read().strip() == url:
        return
    p = subprocess.run([WSLC, 'run', '--rm', '-v', '%s:/root/.letta' % dir_cfg, IMAGEN,
                        'sh', '-c', 'letta --backend local connect llama-cpp --base-url %s '
                        '&& letta backend local' % url], capture_output=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError('letta connect fallo: %s'
                           % p.stdout.decode('utf-8', 'replace')[-400:])
    io.open(marca, 'w', encoding='utf-8').write(url)


def _letta_orden(dir_cfg):
    """La primera vez crea el agente; despues, conversacion nueva con el MISMO agente, que
    es lo que conserva su memoria."""
    base = ['letta', '--backend', 'local', '-m', 'llama.cpp/' + _modelo_local()]
    if os.path.exists(os.path.join(dir_cfg, '.agente')):
        return base + ['--new', '-p']
    return base + ['--new-agent', '-p']


def _letta_despues(dir_cfg, codigo):
    if codigo == 0:
        io.open(os.path.join(dir_cfg, '.agente'), 'w', encoding='utf-8').write(
            time.strftime('%Y-%m-%d %H:%M:%S'))


_PI = ['pi', '--offline', '--agent-dir', '/agente', '--session-dir', '/sesiones',
       '--model', 'llamacpp/qwen']

# config: escribe la configuracion; monta: donde la ve el harness; normas: «agente» si las
# lee de su configuracion, «carpeta» si hace falta AGENTS.md en la carpeta; orden: lista o
# funcion de la carpeta de config, sin conversacion; interactivo: la orden con conversacion;
# despues: se llama con el codigo de salida; memoria: su memoria propia, si la tiene.
ARNESES = {
    'pi': {
        'config': _pi_config,
        'monta': '/agente',
        'normas': 'agente',
        'orden': _PI[:1] + ['-p'] + _PI[1:],
        # Modo «regular»: probado en un terminal simulado, Pi recibe la pregunta y contesta en
        # 8 s. En pantalla completa (el de fabrica) no recogio el teclado en ese terminal, ni con
        # el aviso de foco. En la consola antigua de Windows, el modo regular repinta mal cada
        # tecla (Pi, docs/windows.md): mejor Windows Terminal.
        'interactivo': _PI + ['--tui-mode', 'regular'],
    },
    'letta': {
        'config': _letta_config,
        'monta': '/root/.letta',
        'normas': 'carpeta',
        'orden': _letta_orden,
        'despues': _letta_despues,
        'memoria': 'lc-local-backend/memfs',
    },
}


NO_CERRADA = ('el servicio %s contesta sin clave, y la caja llega a el por el loopback del host. '
              'Protegelo con una clave, o corta el loopback: «hostLoopback: none» en %s y CAJA_MOTOR_HOST=switch.')


def abierto():
    """El primer servicio de CAJA_SERVICIOS_PROTEGIDOS que contesta sin clave, o ''.

    El contenedor alcanza el loopback del host, asi que antes de abrir la caja se mide la
    CONSECUENCIA, no un proxy: un GET sin clave a cada URL tiene que dar 401 o 403. Si nada
    escucha en ese puerto, no hay nada que proteger. Cualquier otra respuesta (200, un error raro,
    un plazo agotado) cuenta como abierto: ante la duda, la caja no se abre. Las URL deben ser de
    peticiones inocuas aunque el servicio no estuviera protegido."""
    for url in ajustes.SERVICIOS_PROTEGIDOS:
        try:
            urllib.request.urlopen(url, timeout=4).read(1)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                continue
        except urllib.error.URLError as e:
            if isinstance(e.reason, ConnectionRefusedError):
                continue
        except Exception:                                              # noqa: BLE001
            pass
        return url
    return ''


def caja_cerrada():
    """True si ningun servicio de CAJA_SERVICIOS_PROTEGIDOS contesta sin clave (ver `abierto`)."""
    return not abierto()


def motor_host(ip):
    """Donde busca la caja al motor: CAJA_MOTOR_HOST, o la IP del Default Switch (la pasarela) si vale «switch»."""
    return ip if MOTOR_HOST == 'switch' else MOTOR_HOST


def _real(p):
    try:
        return os.path.normcase(os.path.realpath(p))
    except OSError:
        return os.path.normcase(os.path.abspath(p))


def carpeta_permitida(ruta):
    """(True, '') o (False, motivo). La caja da lectura y escritura sobre la carpeta: no se
    abre sobre sus propias carpetas, las claves del usuario ni las de CAJA_PROTEGIDAS, ni sobre
    algo que las contenga."""
    r = _real(ruta)
    if len(r.rstrip('\\/')) <= 2:
        return False, 'es la raíz de una unidad'
    for p in PROTEGIDAS:
        rp = _real(p)
        if r == rp or r.startswith(rp + os.sep):
            return False, 'está dentro de %s' % p
        if rp.startswith(r + os.sep):
            return False, 'contiene %s' % p
    for v in ('USERPROFILE', 'WINDIR', 'ProgramFiles', 'ProgramFiles(x86)', 'ProgramData'):
        if os.environ.get(v) and r == _real(os.environ[v]):
            return False, 'es %s' % os.environ[v]
    return True, ''


def elige_carpeta(inicial):
    """La ventana de Windows para elegir carpeta. None si se cancela."""
    # Sin la primera linea, PowerShell contesta en cp850 y «Año nuevo» llegaba como «A¤o nuevo»: se creaba esa.
    ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; "
          "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
          "$d.Description = 'Carpeta del agente: es lo único que verá'; "
          "$d.SelectedPath = '%s'; $d.ShowNewFolderButton = $true; "
          "if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }") % inicial.replace("'", "''")
    out = subprocess.run(['powershell', '-NoProfile', '-STA', '-Command', ps],
                         capture_output=True).stdout.decode('utf-8', 'replace').strip().lstrip('\ufeff')
    return out or None


def abre_carpeta(ruta):
    """La carpeta en el Explorador. Con `CAJA_SIN_ABRIR=1` solo lo dice: es para las pruebas,
    que no deben abrir ventanas."""
    if os.environ.get('CAJA_SIN_ABRIR'):
        print('  (abriria %s)' % ruta)
        return
    os.startfile(ruta)                                                 # noqa: S606


def despedida(carpeta):
    """Al salir: donde quedo lo hecho, y abrirlo con Intro. La ruta solo salia ANTES de
    arrancar, y al terminar la ventana se cierra sola: lo hecho no se veia."""
    print('  Lo que ha hecho está en: %s' % carpeta)
    try:
        if input('  Intro para abrir la carpeta, 0 para salir: ').strip() != '0':
            abre_carpeta(carpeta)
    except EOFError:                   # sin consola delante: no hay a quien preguntar
        pass


def prepara_arnes(arnes, ip, d, perfil='general'):
    """Escribe la configuracion del harness en `d`. Una carpeta de config por carpeta de
    agente: si se compartiera, la memoria de un proyecto entraria en otro."""
    os.makedirs(d, exist_ok=True)
    ARNESES[arnes]['config'](d, 'http://%s:%d/v1' % (motor_host(ip), PUERTO), perfil)
    return d


def pon_normas(carpeta):
    ruta = os.path.join(carpeta, 'AGENTS.md')
    if not os.path.exists(ruta):
        io.open(ruta, 'w', encoding='utf-8', newline='\n').write(NORMAS)
        return True
    return False


def estado_de(carpeta, crea=False):
    """Donde guarda el capataz lo de esa carpeta. Va por su nombre, para encontrarlo a simple vista. Si otra
    carpeta se llama igual, esta lleva detras un numero que sale de su ruta: con el mismo estado, la segunda
    ofrecia retomar el encargo de la primera."""
    ruta = os.path.abspath(carpeta).rstrip('\\/')
    nombre = os.path.basename(ruta) or 'agente'
    d = ''
    for n in (nombre, '%s-%08x' % (nombre, zlib.crc32(ruta.lower().encode('utf-8')))):
        d = os.path.join(ENCARGOS, n)
        try:
            de = io.open(os.path.join(d, 'carpeta.txt'), encoding='utf-8').read().strip()
        except OSError:
            de = ''
        if not de or de.lower() == ruta.lower():
            break
    if crea:
        # La carpeta se borro y se ha hecho otra igual: lo entregado alli no es de esta.
        try:
            e = json.load(io.open(os.path.join(d, 'estado.json'), encoding='utf-8'))
        except (OSError, ValueError):
            e = {}
        if e.get('construido') and not any(x != 'AGENTS.md' for x in os.listdir(carpeta)):
            v = os.path.join(ENCARGOS, '_viejos', '%s-%s' % (os.path.basename(d), time.strftime('%Y%m%d%H%M%S')))
            os.makedirs(os.path.dirname(v), exist_ok=True)
            os.rename(d, v)
        os.makedirs(d, exist_ok=True)
        if not os.path.exists(os.path.join(d, 'carpeta.txt')):
            io.open(os.path.join(d, 'carpeta.txt'), 'w', encoding='utf-8').write(ruta)
    return d


class Despierto(threading.Thread):
    """Mientras el capataz trabaja, pide a Windows que no suspenda el equipo. Un encargo dura horas y nadie mira:
    con bateria se para a los 45 min, y el plan «Performance» lo hacia a los 5 tambien enchufado. Solo con
    corriente: en bateria decide Windows. La pantalla se apaga a su hora, y la peticion muere con el proceso."""

    def __init__(self, carpeta):
        super().__init__(daemon=True)
        self.carpeta, self.fin, self.puesto = carpeta, threading.Event(), False

    @staticmethod
    def enchufado():
        b = (ctypes.c_ubyte * 12)()
        return not ctypes.WinDLL('kernel32').GetSystemPowerStatus(ctypes.byref(b)) or b[0] != 0

    def run(self):
        k = ctypes.WinDLL('kernel32')
        k.SetThreadExecutionState.argtypes = [ctypes.c_uint]
        while True:
            acaba = self.fin.is_set()
            quiere = not acaba and trabaja(self.carpeta) and self.enchufado()
            if quiere != self.puesto:
                k.SetThreadExecutionState(0x80000001 if quiere else 0x80000000)     # la guarda el hilo: siempre desde aqui
                self.puesto = quiere
            if acaba:
                return
            self.fin.wait(15)


class Ocupada:
    """Una carpeta, una ventana. Con dos, trabajarian dos capataces sobre los mismos ficheros y el mismo
    estado. El cerrojo lo suelta Windows cuando el proceso acaba, se cierre como se cierre."""

    def __init__(self, carpeta):
        self.f, self.ruta = None, os.path.join(estado_de(carpeta, crea=True), 'abierta.lock')
        self.despierto = Despierto(carpeta)

    def __enter__(self):
        self.f = open(self.ruta, 'a+')
        try:
            self.f.seek(0)
            msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.f.close()
            raise RuntimeError('esa carpeta ya está abierta en otra ventana del agente. Sigue en esa, o elige otra carpeta.') from None
        self.despierto.start()
        return self

    def __exit__(self, *_):
        self.despierto.fin.set()
        self.f.close()


def trabaja(carpeta):
    """True si el capataz esta trabajando ahora mismo en esa carpeta: deja la hora cada 20 s."""
    try:
        return time.time() - float(io.open(os.path.join(estado_de(carpeta), 'trabajando')).read() or 0) < 60
    except (OSError, ValueError):
        return False


def zona():
    """`TZ` para la caja. Sin ella, «hoy» es ayer hasta la una de la madrugada."""
    mins = -time.timezone // 60 + (60 if time.localtime().tm_isdst > 0 else 0)
    return 'LOCAL%s%d:%02d' % ('-' if mins >= 0 else '+', abs(mins) // 60, abs(mins) % 60)


def del_modelo(que, defecto=None, nombre=None):
    """Un dato de la ficha del modelo que se va a servir (o de `nombre`)."""
    return motor.ficha(nombre or MODELO).get(que, defecto)


def ranuras():
    """Las sesiones a la vez que pide el capataz en uso, en su `motor.json`. El que trabaja en paralelo pide 3; uno
    congelado de antes (el del banco) no lo trae y sigue con 1, para no cambiar a mitad lo que se esta midiendo.
    Varias ranuras que comparten el contexto (`--kv-unified`) sirven mas tokens por segundo entre todas que una
    sola; cada sesion va algo mas lenta."""
    try:
        with open(os.path.join(CAPATAZ, 'motor.json'), encoding='utf-8') as f:
            return max(1, min(4, int(json.load(f).get('ranuras', 1))))
    except (OSError, ValueError, AttributeError):
        return 1


def levanta_motor(plazo=420):
    """Enciende llama-server con el modelo, el contexto, los ojos y las opciones de su ficha, y espera a que conteste.

    True si contesta, o si ya contestaba. False si no hay modelo o no arranca; lo que dijo queda en SESIONES\\motor.log.
    Lo apaga quien lo encendio, por su PID (`motor.apaga`): la pasarela escucha en el mismo puerto en otra direccion.
    Con `--kv-unified` cada sesion puede usar el contexto entero; si dos respuestas juntas pasan del contexto, el motor
    las corta, y por eso el capataz solo pone a la vez las sesiones cortas y vuelve a una si pasa."""
    if motor.vivo()[0]:
        return True
    if not MODELO:
        return False
    f = motor.ficha(MODELO)
    n, ojos = f.get('ranuras') or ranuras(), motor.en_carpeta(f.get('ojos', ''))
    exe = f.get('motor') or ajustes.LLAMA_SERVER
    exe = motor.en_carpeta(exe) if os.path.dirname(exe) else exe        # sin carpeta: el del PATH
    orden = ([exe, '-m', MODELO, '--host', '127.0.0.1', '--port', str(PUERTO), '-c', str(f.get('contexto') or CONTEXTO),
              '-np', str(n)] + (['--kv-unified'] if n > 1 else [])
             + ['--jinja', '--reasoning', 'off', '-fa', 'on', '-ctk', CACHE, '-ctv', CACHE, '--no-ui'] + MAS.split() + f.get('mas', '').split()
             + ((['--mmproj', ojos] + (['--image-min-tokens', '1024'] if f.get('imagen_min', 1) else [])) if ojos and os.path.isfile(ojos) else []))
    return motor.arranca(orden, plazo, log=os.path.join(SESIONES, 'motor.log'))


class Guardia(threading.Thread):
    """Si el motor se cae a mitad de un encargo, lo levanta otra vez con las mismas opciones.

    Un encargo dura horas y nadie mira. Pi reintenta durante unos tres minutos y el motor tarda
    menos de uno en volver, asi que la sesion sigue donde iba. Solo guarda el motor que levanto la
    caja, y diez veces como mucho: si se cae mas, el problema es otro. Y si un programa de
    CAJA_PUERTOS_TARJETA (ComfyUI, por ejemplo) lo ha apagado para usar la tarjeta, espera a que
    termine: no caben los dos.
    """

    def __init__(self, entorno):
        super().__init__(daemon=True)
        self.fin, self.veces, self.entorno = threading.Event(), 0, entorno

    def run(self):
        mal = 0
        while not self.fin.wait(5):
            # Si la pasarela se cae, se pone otra: es la que recoge si la ventana se cierra de golpe.
            if self.entorno.pasarela is not None and self.entorno.pasarela.poll() is not None:
                self.entorno.pon_pasarela()
            mal = 0 if pasarela.ocupado('127.0.0.1', PUERTO) else mal + 1
            if mal >= 2 and self.veces < 10 and not any(pasarela.ocupado('127.0.0.1', x) for x in ajustes.PUERTOS_TARJETA):
                mal, self.veces = 0, self.veces + 1
                with io.open(os.path.join(SESIONES, 'motor-caidas.log'), 'a', encoding='utf-8') as f:
                    f.write('%s el motor no escucha: lo levanto (%d)\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), self.veces))
                levanta_motor(plazo=240)

    def para(self):
        self.fin.set()
        if self.is_alive():
            self.join(250)


class Turno:
    """Encender el motor tarda 20 s, y mientras carga no contesta: otra ventana abierta en ese rato creeria que
    esta apagado y encenderia el suyo. De uno en uno."""
    nombre = 'Local\\agente_local_motor'

    def __enter__(self):
        self.k = ctypes.WinDLL('kernel32', use_last_error=True)
        self.k.CreateMutexW.restype = ctypes.c_void_p
        self.asa = ctypes.c_void_p(self.k.CreateMutexW(None, False, self.nombre))
        self.k.WaitForSingleObject(self.asa, 180000)

    def __exit__(self, *_):
        self.k.ReleaseMutex(self.asa)
        self.k.CloseHandle(self.asa)


class Entorno:
    """Motor y pasarela: los levanta si no estan y para al salir SOLO lo que levanto."""

    def __init__(self, log=None):
        self.log = log
        self.motor_mio = False
        self.guardia = Guardia(self)
        self.pasarela = None
        self.ip = None

    def __enter__(self):
        if pasarela.soy_admin():
            raise RuntimeError('esta ventana es de administrador, y desde ella Windows no deja ver las cajas del '
                               'agente. Ábrelo desde una ventana normal.')
        if pasarela.ocupado('127.0.0.1', ajustes.PUERTO_MEDIDA):
            raise RuntimeError('hay un modelo midiéndose en el %d (mide_contexto.py); con los dos cargados '
                               'no cabe en la tarjeta. Prueba cuando termine.' % ajustes.PUERTO_MEDIDA)
        with Turno():
            pasarela.huerfanas()
            self.ip = pasarela.ip_del_switch()
            if not self.ip:
                raise RuntimeError('no hay adaptador «vEthernet (Default Switch)»')
            self.motor_mio = not motor.vivo()[0]
            # Primero la pasarela, que es quien recoge si esta ventana se cierra de golpe. Despues el motor:
            # al reves, cerrarla durante la carga lo dejaba encendido sin nadie que lo apagara.
            try:
                if not pasarela.ocupado(self.ip, PUERTO):
                    self.pon_pasarela()
                    if not pasarela.ocupado(self.ip, PUERTO):
                        raise RuntimeError('la pasarela no escucha en %s:%d' % (self.ip, PUERTO))
                if self.motor_mio and not levanta_motor():
                    raise RuntimeError('el motor del :%d no arranca; lo que dijo está en %s' % (PUERTO, os.path.join(SESIONES, 'motor.log'))
                                       if MODELO else 'no hay modelo: pon uno en %s (mira modelos.ejemplo.json), o su ruta en '
                                       'CAJA_MODELO' % ajustes.MODELOS)
            except BaseException:
                self.__exit__()
                raise
        if self.motor_mio:
            self.guardia.start()
        return self

    def pon_pasarela(self):
        """La pasarela vigila a este proceso: si la ventana se cierra y Windows lo corta, ella para el
        contenedor y, si lo levanto la caja, el motor."""
        orden = [sys.executable, '-P', pasarela.__file__, '--puerto', str(PUERTO), '--destino', str(PUERTO), '--vigila', str(os.getpid())]
        if self.motor_mio:
            orden.append('--apaga-motor')
        if self.log:
            orden += ['--log', self.log]
        for banderas in (0x08000000 | 0x01000000, 0x08000000):      # fuera de un posible Job object que la mataria con la ventana
            try:
                self.pasarela = subprocess.Popen(orden, creationflags=banderas, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                break
            except OSError:
                continue
        fin = time.time() + 15
        while time.time() < fin and not pasarela.ocupado(self.ip, PUERTO):
            time.sleep(0.5)

    def __exit__(self, *_):
        self.guardia.para()
        pasarela.huerfanas()       # la de una ventana cerrada con la X no cuenta como otra que lo usa
        if self.pasarela is not None and pasarela.otras(os.getpid()):
            return                 # otra caja usa este motor: lo apaga la pasarela cuando salga la ultima
        if self.pasarela is not None:
            subprocess.run(['taskkill', '/PID', str(self.pasarela.pid), '/T', '/F'],
                           capture_output=True)
        if self.motor_mio:
            motor.apaga()
        pasarela.cierra_wslc()


def _monta(arnes, carpeta, ip, config=None, sesiones=None, perfil='general', con_capataz=None):
    """Prepara config y registros y devuelve (cfg, ses, montajes) para `wslc run`.
    con_capataz monta el capataz. Por defecto solo en el perfil general.
    El encargo autonomo (encargo()) es solo para general; ciber y reversing van por
    tarea suelta o chat (--menu), no por el capataz, que supone construir y ejecutar."""
    h = ARNESES[arnes]
    if con_capataz is None:
        con_capataz = perfil == 'general'
    enc = estado_de(carpeta, crea=con_capataz)
    nombre = os.path.basename(enc)               # config y sesiones, con el mismo nombre que el estado
    cfg = prepara_arnes(arnes, ip, config or os.path.join(CONFIG, arnes, nombre), perfil)
    if h.get('normas') == 'carpeta':
        pon_normas(carpeta)
    ses = sesiones or os.path.join(SESIONES, nombre, arnes)
    os.makedirs(ses, exist_ok=True)
    # CAJA_WINDOWS: la ruta de Windows de /work. La usa extensiones\rutas.ts para enseñarla
    # en pantalla y para entender las rutas de Windows que le den (prueba_rutas.py).
    m = ['-v', '%s:/work' % carpeta, '-v', '%s:%s' % (cfg, h['monta']), '-v', '%s:/sesiones' % ses, '-w', '/work',
         '-m', '7G', '-e', 'CAJA_WINDOWS=%s' % carpeta, '-e', 'MOTOR=http://%s:%d/v1' % (motor_host(ip), PUERTO)]
    if not con_capataz:             # chat o tarea suelta: sin capataz
        return cfg, ses, m
    # /encargo es el estado del capataz y /lecciones lo aprendido: fuera de la carpeta, para que
    # quien construye no toque el pedido ni las pruebas. De /caja se monta solo lo suyo: el banco
    # de encargos lleva las pruebas ocultas y el agente no puede verlas.
    os.makedirs(LECCIONES, exist_ok=True)
    return cfg, ses, m + ['-v', '%s:/encargo' % enc, '-v', '%s:/lecciones' % LECCIONES,
                          '-v', '%s:/caja/capataz:ro' % CAPATAZ, '-v', '%s:/caja/extensiones:ro' % EXTENSIONES,
                          # la hora local, sin depender de que la caja tenga zonas horarias
                          '-e', 'TZ=' + zona(), '-e', 'CAJA_ENCARGO=%s' % enc,
                          # lo que instale con pip queda en la carpeta, y el programa lo encuentra
                          '-e', 'PYTHONUSERBASE=/work/.py', '-e', 'PIP_USER=1']


def ejecuta(arnes, carpeta, tarea, ip, tope=900, etiqueta=None, sesiones=None,
            config=None, perfil='general'):
    """Una tarea en un contenedor nuevo. Devuelve dict con salida, codigo y segundos.
    `sesiones` fija donde van los registros; por defecto SESIONES\\<carpeta>\\<arnes>."""
    if arnes not in ARNESES:
        raise ValueError('harness desconocido: %s' % arnes)
    carpeta = os.path.abspath(carpeta)
    h = ARNESES[arnes]
    cfg, ses, montajes = _monta(arnes, carpeta, ip, config, sesiones, perfil)
    orden_h = h['orden'](cfg) if callable(h['orden']) else list(h['orden'])
    marca = time.strftime('%Y%m%d-%H%M%S') + ('-' + etiqueta if etiqueta else '')
    cont = 'caja-%d-%s-%s' % (os.getpid(), arnes, time.strftime('%H%M%S'))
    # La fecha va delante: sin ella, Pi apuntaba en MEMORIA.md fechas inventadas. El modelo no
    # sabe que dia es, y un recuerdo con la fecha mal es un recuerdo falso.
    # Pero una orden «/plantilla» tiene que ir PRIMERA: Pi solo la expande si el texto empieza
    # por «/». Con la fecha delante, /analiza y /audita-config llegaban como texto suelto y no
    # escribian su informe. Pi ya lleva la fecha en sus normas (AGENTS.md).
    con_fecha = (tarea if tarea.lstrip().startswith('/')
                 else 'Fecha de hoy: %s.\n\n%s' % (time.strftime('%Y-%m-%d'), tarea))
    orden = ([WSLC, 'run', '--rm', '--name', cont] + montajes + [PERFILES[perfil]['imagen']]
             + orden_h + [con_fecha])
    t0 = time.time()
    try:
        p = subprocess.run(orden, capture_output=True, timeout=tope)
        salida = p.stdout.decode('utf-8', 'replace')
        errores = p.stderr.decode('utf-8', 'replace')
        codigo = p.returncode
    except subprocess.TimeoutExpired:
        subprocess.run([WSLC, 'kill', cont], capture_output=True)
        salida, errores, codigo = '', 'tope de %d s alcanzado' % tope, -1
    seg = round(time.time() - t0, 1)
    if h.get('despues'):
        h['despues'](cfg, codigo)
    io.open(os.path.join(ses, marca + '.salida.txt'), 'w', encoding='utf-8').write(
        'TAREA:\n%s\n\nSALIDA (codigo %s, %.1f s):\n%s\n\nERRORES:\n%s\n'
        % (tarea, codigo, seg, salida, errores))
    return {'salida': salida, 'errores': errores, 'codigo': codigo, 'segundos': seg,
            'registro': ses}


def interactivo(arnes, carpeta, ip, seco=False, perfil='general'):
    """Una conversacion con el agente en esta consola. Devuelve el codigo de salida."""
    h = ARNESES[arnes]
    if 'interactivo' not in h:
        raise ValueError('%s no tiene modo conversacion en la caja' % arnes)
    carpeta = os.path.abspath(carpeta)
    _cfg, _ses, montajes = _monta(arnes, carpeta, ip, perfil=perfil)
    orden = ([WSLC, 'run', '--rm', '-i', '-t', '--name',
              'caja-%d-%s-%s' % (os.getpid(), arnes, time.strftime('%H%M%S'))]
             + montajes + [PERFILES[perfil]['imagen']] + h['interactivo'])
    if seco:
        print(subprocess.list2cmdline(orden))
        return 0
    mira = Entregas(carpeta)
    mira.start()
    try:
        return subprocess.call(orden)
    finally:
        mira.fin.set()


def acceso(carpeta):
    """Deja en la carpeta «Abrir <titulo>.lnk», que abre lo entregado dentro de la caja.

    El agente vive en una caja Linux: un `.bat` que escribiera no lo podria probar, y no arrancaba.
    El icono lo pone Windows, que si puede, y al cerrar la ventana se apaga todo (`abre_web.py`).
    """
    try:
        with open(os.path.join(estado_de(carpeta), 'entrega.json'), encoding='utf-8') as f:
            e = json.load(f)
    except (OSError, ValueError):
        return None
    prin, arr = e.get('principal') or '', e.get('arranque') or ''
    if not (e.get('puerto') or prin.endswith(('.html', '.htm'))):
        return None
    titulo = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', e.get('titulo') or 'programa').strip()[:60]
    args = ['-P', os.path.join(AQUI, 'abre_web.py'), carpeta, prin, '--titulo', titulo]
    args += ['--puerto', str(int(e['puerto'])), '--orden', arr] if e.get('puerto') else []
    args += [] if e.get('usa_motor') else ['--sin-motor']
    lnk = os.path.join(carpeta, 'Abrir %s.lnk' % titulo)
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);$s.TargetPath=$env:EXE;"
          "$s.Arguments=$env:ARGS;$s.WorkingDirectory=$env:DIR;$s.IconLocation='C:\\Windows\\System32\\shell32.dll,13';$s.Save()")
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], creationflags=0x08000000, capture_output=True,
                   env=dict(os.environ, LNK=lnk, EXE=os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'),
                            ARGS=subprocess.list2cmdline(args), DIR=carpeta))
    return lnk if os.path.exists(lnk) else None


def avisa(carpeta):
    """Un aviso de Windows al entregar, sin quitar el foco. Un encargo dura horas: sin esto, nadie se
    entera hasta que mira. El banco de encargos lo apaga con CAJA_SIN_AVISO."""
    if os.environ.get('CAJA_SIN_AVISO'):
        return
    try:
        with open(os.path.join(estado_de(carpeta), 'entrega.json'), encoding='utf-8') as f:
            e = json.load(f)
    except (OSError, ValueError):
        return
    bien, total = e.get('bien', 0), e.get('total', 0)
    ps = ("$m=[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime];"
          "$x=$m::GetTemplateContent(5);$t=$x.GetElementsByTagName('text');"
          "[void]$t.Item(0).AppendChild($x.CreateTextNode($env:TITULO));[void]$t.Item(1).AppendChild($x.CreateTextNode($env:TEXTO));"
          "$m::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe')"
          ".Show([Windows.UI.Notifications.ToastNotification]::new($x))")
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], creationflags=0x08000000, capture_output=True,
                   env=dict(os.environ, TITULO='Agente local: %s' % (e.get('titulo') or 'encargo'),
                            TEXTO='%s. Pasan %d de %d pruebas. El parte, en ENTREGA.md.' % (e.get('veredicto') or 'Ha terminado', bien, total)))


class Entregas(threading.Thread):
    """Mientras dura la conversacion, pone el icono en cuanto el capataz entrega."""

    def __init__(self, carpeta):
        super().__init__(daemon=True)
        self.carpeta, self.fin = carpeta, threading.Event()
        self.f = os.path.join(estado_de(carpeta), 'entrega.json')

    def _cuando(self):
        try:
            return os.path.getmtime(self.f)
        except OSError:
            return 0

    def run(self):
        visto = self._cuando()
        while not self.fin.wait(3):
            if self._cuando() != visto:
                visto = self._cuando()
                acceso(self.carpeta)
                avisa(self.carpeta)


def encargo(carpeta, ip, pedido=None, tope=5 * 3600, perfil='general'):
    """Un encargo entero, sin conversacion. `pedido=None` retoma el que quedo a medias.

    Lo lleva `capataz\\capataz.py` dentro de la caja: planifica, construye, examina, ataca y
    arregla en sesiones separadas, y no termina hasta que las pruebas pasan o se acaba el tiempo.
    """
    carpeta = os.path.abspath(carpeta)
    if perfil != 'general':
        sys.stderr.write('encargo autonomo solo en el perfil general; %s va por tarea suelta o chat (--menu --perfil %s)\n' % (perfil, perfil))
        return 2
    _cfg, _ses, montajes = _monta('pi', carpeta, ip, perfil=perfil)
    enc = estado_de(carpeta)
    orden = ['python3', '-u', '/caja/capataz/capataz.py', '--tope', str(tope)]
    if pedido is None:
        orden.append('--sigue')
    else:
        io.open(os.path.join(enc, 'pedido-nuevo.md'), 'w', encoding='utf-8', newline='\n').write(pedido)
        orden += ['--pedido-de', '/encargo/pedido-nuevo.md']
    r = subprocess.call([WSLC, 'run', '--rm', '--name', 'caja-%d-encargo-%s' % (os.getpid(), time.strftime('%H%M%S'))]
                        + montajes + [PERFILES[perfil]['imagen']] + orden)
    lnk = acceso(carpeta) if r == 0 else None
    avisa(carpeta)
    if lnk:
        print('Se abre con: %s' % lnk)
    return r


def plantillas(perfil='general'):
    """[(orden, argumentos, descripcion)] de las plantillas que salen al escribir /."""
    out = []
    ficheros = []
    for origen in PERFILES[perfil]['plantillas']:
        ficheros += sorted(glob.glob(os.path.join(origen, '*.md')))
    for f in ficheros:
        txt = io.open(f, encoding='utf-8').read()
        desc = re.search(r'^description:\s*(.+)$', txt, re.M)
        args = re.search(r'^argument-hint:\s*"?([^"\n]*)"?$', txt, re.M)
        out.append(('/' + os.path.splitext(os.path.basename(f))[0],
                    args.group(1) if args else '', desc.group(1).strip() if desc else ''))
    return out


CABECERA = """
  AGENTE LOCAL  ·  %s
  Trabaja dentro de una caja: solo ve la carpeta que elijas.
"""

AYUDA = """
  Cómo se usa
    - Escribe lo que quieres y pulsa Intro, como se lo dirías a una persona.
    - Si es un encargo («hazme una web para...», «no guarda los datos, arréglalo»), lo hace
      él solo: planifica, construye, lo prueba como lo usarías tú y corrige hasta que va.
      Puede tardar horas. Ves por dónde va, y puedes escribir para añadir cosas.
      /para lo para. /retoma sigue lo que quedó a medias o por arreglar.
    - Si pones una hora («trabaja hasta las 8:00»), la usa entera.
    - Al acabar: el parte en ENTREGA.md y, si tiene pantalla, un icono «Abrir ...» en la carpeta.
    - Escribe / para ver las tareas preparadas: /resumen, /informe, /web...
    - Esc detiene lo que esté haciendo. /quit o Ctrl+C dos veces para salir.
    - Lo que crea queda en la carpeta. Lo que recuerda, en MEMORIA.md.

  Capacidad
    - Lo que cabe en una sesión lo dice el motor al arrancar. Lo grande, por partes.
    - Ejecuta Python, Node y bash, y baja cosas de internet.
    - No ve nada fuera de la carpeta, ni el resto del equipo.
"""


def menu(arnes='pi', seco=False, perfil='general'):
    os.makedirs(PROYECTOS, exist_ok=True)
    os.makedirs(CONFIG, exist_ok=True)
    ultima = io.open(ULTIMA, encoding='utf-8').read().strip() if os.path.exists(ULTIMA) else ''
    if ultima and not os.path.isdir(ultima):
        ultima = ''
    while True:
        print(CABECERA % PERFILES[perfil]['titulo'])
        print('  1  Carpeta nueva en %s' % PROYECTOS)
        if ultima:
            print('  2  Seguir en %s' % ultima)
        print('  3  Elegir otra carpeta')
        print('  4  Ver las tareas preparadas')
        print('  5  Abrir en el Explorador  %s' % (ultima or PROYECTOS))
        print('  0  Salir\n')
        op = input('  > ').strip()
        if op == '1':
            nom = input('  Nombre de la carpeta (Intro = fecha y hora): ').strip()
            nom = re.sub(r'[<>:"/\\|?*]', '-', nom) or time.strftime('%Y%m%d-%H%M')
            carpeta = os.path.join(PROYECTOS, nom)
        elif op == '2' and ultima:
            carpeta = ultima
        elif op == '3':
            carpeta = elige_carpeta(ultima or PROYECTOS)
            if not carpeta:
                continue
        elif op == '4':
            print()
            for orden, args, desc in plantillas(perfil):
                print('  %-16s %-26s %s' % (orden, args, desc))
            input('\n  Intro para volver')
            continue
        elif op == '5':
            abre_carpeta(ultima or PROYECTOS)
            continue
        elif op == '0':
            return 0
        else:
            continue
        ok, motivo = carpeta_permitida(carpeta)
        if ok:
            break
        print('\n  NO: la carpeta %s. Ahí la caja podría borrar o cambiar lo tuyo.' % motivo)
    os.makedirs(carpeta, exist_ok=True)
    io.open(ULTIMA, 'w', encoding='utf-8').write(carpeta)
    print(AYUDA)
    print('  Carpeta: %s' % carpeta)
    # Dentro de la caja la carpeta se llama /work, y el agente da asi sus rutas: sin esto,
    # «/work/informe.md» no se sabe donde esta.
    print('  El agente la llama /work: «/work/informe.md» es %s'
          % os.path.join(carpeta, 'informe.md'))
    fuera = abierto()
    if fuera:
        print('\n  NO ARRANCO: ' + NO_CERRADA % (fuera, AJUSTES_WSLC))
        return 1
    if seco:
        return interactivo(arnes, carpeta, '0.0.0.0', seco=True, perfil=perfil)
    print('  Arrancando el motor y la caja (unos 20 s la primera vez)...')
    with Ocupada(carpeta), Entorno(log=os.path.join(SESIONES, 'pasarela.log')) as ent:
        ctx = contexto_motor()
        print('  Contexto del motor: %d tokens, unos %d KB de texto.\n' % (ctx, ctx * 3 // 1000))
        r = interactivo(arnes, carpeta, ent.ip, perfil=perfil)
    print('\n  Caja cerrada. Motor y pasarela apagados si los arranqué yo.')
    despedida(carpeta)
    return r


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--menu', action='store_true', help='el menu: elegir carpeta y conversar')
    ap.add_argument('--interactivo', action='store_true', help='conversacion en la consola')
    ap.add_argument('--seco', action='store_true', help='solo enseña la orden de wslc')
    ap.add_argument('--arnes', default='pi', choices=sorted(ARNESES))
    ap.add_argument('--perfil', default='general', choices=sorted(PERFILES))
    ap.add_argument('--carpeta')
    ap.add_argument('--tarea-de', help='fichero con la tarea')
    ap.add_argument('--encargo', help='un encargo entero: lo lleva el capataz hasta que funciona')
    ap.add_argument('--encargo-de', help='fichero con el encargo')
    ap.add_argument('--sigue', action='store_true', help='retoma el encargo que quedo a medias')
    ap.add_argument('--tope', type=int, default=0, help='segundos (900 una tarea, 5 h un encargo)')
    ap.add_argument('tarea', nargs='?')
    a = ap.parse_args()
    if a.menu:
        try:
            return menu(a.arnes, seco=a.seco, perfil=a.perfil)
        except (KeyboardInterrupt, EOFError):
            return 0
        except RuntimeError as e:                                      # los que ya dicen que pasa y que hacer
            print('\n  NO ARRANCO: %s' % e)
            input('  Intro para cerrar')
            return 1
        except Exception as e:                                         # noqa: BLE001
            print('\n  FALLO: %s: %s' % (type(e).__name__, e))
            input('  Intro para cerrar')
            return 1
    if not a.carpeta:
        ap.error('falta --carpeta (o --menu)')
    ok, motivo = carpeta_permitida(a.carpeta)
    if not ok:
        print('NO: la carpeta %s.' % motivo)
        return 1
    fuera = abierto()
    if fuera:
        print('NO ARRANCO: ' + NO_CERRADA % (fuera, AJUSTES_WSLC))
        return 1
    os.makedirs(a.carpeta, exist_ok=True)
    if a.interactivo:
        if a.seco:
            return interactivo(a.arnes, a.carpeta, '0.0.0.0', seco=True, perfil=a.perfil)
        with Ocupada(a.carpeta), Entorno(log=os.path.join(SESIONES, 'pasarela.log')) as ent:
            return interactivo(a.arnes, a.carpeta, ent.ip, perfil=a.perfil)
    if a.encargo or a.encargo_de or a.sigue:
        ped = io.open(a.encargo_de, encoding='utf-8').read() if a.encargo_de else a.encargo
        with Ocupada(a.carpeta), Entorno(log=os.path.join(SESIONES, 'pasarela.log')) as ent:
            return encargo(a.carpeta, ent.ip, None if a.sigue else ped, a.tope or 5 * 3600, a.perfil)
    tarea = io.open(a.tarea_de, encoding='utf-8').read() if a.tarea_de else a.tarea
    if not tarea:
        ap.error('falta la tarea')
    with Entorno(log=os.path.join(SESIONES, 'pasarela.log')) as ent:
        r = ejecuta(a.arnes, a.carpeta, tarea, ent.ip, tope=a.tope or 900, perfil=a.perfil)
    print(r['salida'].strip() or '(sin salida)')
    print('\n--- %s s, codigo %s, registro en %s' % (r['segundos'], r['codigo'], r['registro']))
    return 0 if r['codigo'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
