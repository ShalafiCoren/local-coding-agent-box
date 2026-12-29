# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES           lleva un encargo de principio a fin sin que nadie empuje al modelo
  PAPELES, LENTES  que puede hacer cada sesion, y por donde ataca cada adversario
  lee()            un fichero de texto, o lo que se diga si no esta
  graba()          un fichero de texto, entero o nada
  limite_de()      «hasta las 8:00», «3 horas»: cuando acaba el trabajo
  prisa_de()       los minutos que da el pedido, para no planear de mas
  tiempo_claro()   el limite, cuando el pedido lo dice sin dudas
  parecidos()      ¿dicen lo mismo dos criterios?
  sin_work()       quita «/work/» de la orden y del fichero principal
  corto()          una frase que se lee de un vistazo, cortada donde acaba una idea
  con_tildes()     pone las tildes a las quejas, que el codigo escribe sin ellas
  motivo()         lo que dijo la prueba al fallar, sin la ristra tecnica de detras
  VISTAS           que es cada cosa que se ve mal, para no pelearse tres veces con cada ejemplo
  sin_id()         quita el «C3:» que el modelo copia dentro del texto
  Sesiones         lanza una sesion limpia de Pi con un papel, la vigila y recoge lo que entrega. Varias a la vez
                   si el motor tiene ranuras: cada una recoge solo lo suyo al acabar
  Capataz          el encargo. Sus pasos, por orden: planifica (uno lo piensa, otro lo
                   escribe y otro lo corrige), construye, fija (lo que se mide
                   siempre), examina (una prueba por criterio), pasa_todas, arregla, arbitra
                   (¿falla el programa o la prueba?), ataca (otro busca fallos y los demuestra),
                   y entrega el parte con lo medido. El bucle es `obra`
  main()           linea de comandos

---

**LO QUE PASABA, MEDIDO EN SUS CINCO SESIONES.** El modelo terminaba cuando queria: «hasta las
8:00» duro 2 minutos. Se revisaba a si mismo: su «agente adversario» era un script de grep, y
cuando encontraba fallos reescribia el script hasta que salia en verde. Probaba contra un motor
inventado por el. Y lo falso quedaba escrito en MEMORIA.md para la sesion siguiente.

**LO QUE HACE ESTO.** El modelo no decide cuando ha terminado: lo deciden pruebas que se
ejecutan. Cuatro reglas:

  1. Quien construye no es quien examina. Cada sesion empieza limpia y con un solo trabajo.
  2. Nada cuenta sin ejecutarlo. Un criterio sin prueba no esta cumplido, y un fallo sin guion
     que lo demuestre no es un fallo.
  3. Las pruebas no las toca el que construye. Viven en la memoria de este proceso y se
     reescriben antes de cada pasada. Si una esta mal, lo decide un tercero ejecutandola.
  4. El parte sale de las pruebas, no de lo que el modelo cuenta.

  5. Lo del usuario no se toca. Ni lo que habia al empezar, ni lo que deje mientras se trabaja, ni lo
     que guarde usando el programa. Nada se borra: lo que sobra va a `restos`, y de lo que habia
     queda una copia antes de empezar.

La quinta sale de una revision del codigo: `vuelve_a` vaciaba la carpeta y la rehacia desde
una copia. Un PDF que el usuario dejara alli mientras trabajaba un
examinador desaparecia, y sus datos guardados se trataban como restos de las pruebas.

Corre DENTRO de la caja. `/encargo` es el estado y se puede retomar: si se corta, la siguiente
vez sigue donde iba.

    python3 capataz.py --pedido-de /encargo/pedido-nuevo.md --tope 18000
    python3 capataz.py --sigue
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import copias                                                          # noqa: E402
import mata_prueba                                                     # noqa: E402
import testigo                                                         # noqa: E402

ENCARGO = os.environ.get('CAPATAZ_ENCARGO', '/encargo')
TRABAJO = os.environ.get('CAPATAZ_TRABAJO', '/work')
LECCIONES = os.environ.get('CAPATAZ_LECCIONES', '/lecciones/lecciones.md')
AGENTE = os.environ.get('CAPATAZ_AGENTE', '/agente')
PI = os.environ.get('CAPATAZ_PI', 'pi')
MIN = 60
GRANDE = 20 << 20      # por encima, la huella de un fichero es su tamaño y su fecha: no se lee entero en cada paso
PESADO = 50 << 20      # por encima, y si no es obra del agente, no se guarda en cada version
INTERNO = ('ENTREGA.md', 'MEMORIA.md', 'AGENTS.md')
PARTES = ('ENTREGA.md', 'MEMORIA.md')      # los escribe solo el capataz, con lo que mide
NO_VERSION = ('node_modules', '.git', '.py', '.venv', 'venv') + copias.CACHES
RESTOS = re.compile(r'(\.(db|sqlite3?|db-journal|db-wal|db-shm|log|pid)|(^|/)nohup\.out)$', re.I)

# Lo que se llama asi en la raiz y no lo usa el programa son cosas de probar.
DE_PROBAR = re.compile(r'^(test|prueba|tmp|temp|demo|ejemplo|sample|borra|salida|output)s?([_\W\d]|$)|[_-](test|prueba|tmp|demo|ejemplo)s?(\W|$)', re.I)

# papel: (herramientas de Pi, herramientas propias, cuanto razona, limite en minutos)
PAPELES = {
    'analista': ('read,bash,grep,find,ls', 'busca,lee_web', 'high', 20),
    'planificador': ('read,bash,grep,find,ls', 'plan,busca,lee_web,calcula', 'high', 20),
    'critico': ('', 'objecion,calcula', 'high', 12),    # cuentas con `calcula`: un plan llego a decir que 100 °F son 36,5 °C
    'constructor': ('read,bash,edit,write,grep,find,ls', 'ensaya,servicio,busca,lee_web', 'medium', 60),
    'examinador': ('read,bash,grep,find,ls', 'ensaya,prueba,imposible', 'low', 35),
    'adversario': ('read,bash,grep,find,ls', 'ensaya,fallo', 'medium', 22),
    'arbitro': ('read,bash,grep,find,ls', 'ensaya,dictamen', 'high', 15),
    'cronista': ('', 'leccion', 'low', 6),
}

# Por donde ataca cada adversario. Uno por sesion: con todo a la vez, miraba poco de cada cosa.
LENTES = {
    'uso': 'Usa el programa como el usuario en su primera semana: para lo que lo pidio, de principio a fin y varias '
           'veces, con datos como los suyos (importes con coma, tildes, eñes, nombres largos). Hazlo todo: crear, '
           'mirar, cambiar, quitar. Cierra y vuelve a abrir. Cambia de idea a mitad. Sigue despues de terminar.',
    'raro': 'Intenta romperlo sin mala intencion, como pasa en la vida: campos vacios, numeros raros, textos '
            'larguisimos, HTML dentro de los textos, doble clic, pulsar dos veces, recargar a mitad, dos pestañas, '
            'un corte de luz (reinicia(True)), la pantalla del movil, el dedo en vez del raton.',
    'perdida': 'Solo te importa una cosa: ¿se puede perder, pisar o estropear algo del usuario? Nombres repetidos, '
               'hacerlo dos veces, deshacer cuando el sitio ya esta ocupado, parar a la mitad, sin permiso, sin '
               'sitio, enlaces, carpetas dentro de carpetas. Cuenta los ficheros y compara su contenido antes y despues. ¿Se deja alguno sin mirar y no lo dice?',
    'fiel': 'Lee el pedido palabra por palabra y compara con lo que hay. ¿Falta algo, se ha cambiado por otra cosa, '
            'se ha dejado a medias? ¿El programa dice que hace algo que no hace? Busca en el codigo datos inventados, '
            'respuestas escritas a mano, opciones que no hacen nada y textos en ingles que el usuario vaya a ver.',
    'vista': 'Mira el programa con capturas, a 1280 y en el movil, en todos sus estados: vacio, con pocos datos, con '
             'muchos, con un error, a mitad de uso y al final. ¿Se entiende a la primera que hay que hacer? ¿Hay texto '
             'cortado, cosas encima de otras, letra que no se lee, huecos raros, botones que no lo parecen? Para '
             'demostrarlo, el guion mide: igual(p.defectos(), []) en ese estado, o con p.js las posiciones (getBoundingClientRect).',
    'codigo': 'Lee el codigo entero, fichero a fichero, como quien lo va a mantener. Busca errores de verdad: casos que '
              'no estan, cuentas mal hechas, fechas en UTC, ficheros sin cerrar, dos peticiones a la vez, texto pegado '
              'en una consulta, errores que se tragan sin avisar. Cada uno que encuentres, demuestralo ejecutandolo.',
}
LENTES['hondo'] = ('Busca lo que le falta para que al usuario le sirva de verdad: fuentes que nadie ha mirado, datos sin contrastar, '
                   'enlaces que no abren, partes que se quedan en la superficie, preguntas que se haria el al leerlo. Cada hueco es un '
                   'fallo: el guion comprueba que el documento ya lo trata, con su fuente.')
# La unica de un cambio pequeño. Con «fiel», «que salga con tres decimales» llego a llevar una hora y doce
# fallos que no tenian que ver con los decimales.
LENTES['cambio'] = ('El usuario ha pedido un cambio pequeño en un programa que ya usa. Mira dos cosas. Una: ¿esta hecho entero, en todos '
                    'los sitios donde toca (pantalla, consola, ficheros que escribe, ayuda)? Dos: ¿se ha roto algo que antes iba? Usalo para lo de '
                    'siempre y compara. Lo que no tenga que ver con el cambio no es de este encargo: apuntalo solo si pierde datos o no deja usar el programa.')
# Lo que cuenta el parte si no ha dado tiempo a una de ellas.
QUE_MIRA = {'uso': 'usarlo como en una semana normal', 'raro': 'intentar romperlo', 'perdida': 'ver si puede perder o pisar algo', 'fiel': 'compararlo con el pedido palabra por palabra',
            'vista': 'mirar el aspecto en todas sus pantallas', 'codigo': 'repasar el código entero', 'hondo': 'buscar lo que le falta al contenido',
            'cambio': 'ver si el cambio ha roto algo de lo que iba'}
# Para un encargo a medias y escribe otra cosa. ¿Lo deja, o lo quiere de nuevo? Si no, es que lo corrige.
LO_DEJA = re.compile(r'\b(olv[ií]da(te|lo)?|d[eé]jalo|otra cosa|cancela(lo)?|en vez de (eso|esto))\b')
DE_NUEVO = re.compile(r'\b(desde cero|empieza de nuevo|empezar de nuevo)\b')
# Lo que dice Pi cuando pierde el motor a mitad de una sesion.
CORTE = re.compile(r'ECONN|fetch failed|socket|connection|network|\b50[234]\b|terminated|loading model', re.I)
# Quejas de la vara fija que no impiden usarlo. Si no hay forma de quitarlas, son un detalle del parte.
BLANDA = re.compile(r'parece a medias o simulado|esta vacio \(0 bytes\)|^en la pagina, |falta <meta|no tiene <title>')
# Lo que se ve mal con datos, al acabar cada prueba. Se agrupa por clase: «Gimnasio» partido y «Peñiscola» partido son lo mismo.
VISTAS = (('partida', 'sale partida'), ('tapado', 'tapado'), ('encima', 'uno encima del otro'), ('contraste', r'contraste [12][.]'), ('fabrica', 'de fabrica'),
          ('ancho', 'se sale'), ('encogida', 'sale encogida'), ('diminuta', 'no se lee: '))
# Un encargo de buscar y contar: aunque se entregue como pagina web, lleva la guia de documentos y la revision de fuentes.
DE_DATOS = re.compile(r'\b(?:hazme|haz|quiero|necesito|prepara(?:me)?|dame)\s+(?:un|una)\s+(?:informe|investigaci[oó]n|comparativa|estudio)\b'
                      r'|\bbusca\w*\s+(?:por|en)\s+(?:internet|la web|la red)\b|(?:^|[.,;]\s*)investiga\b')
POR_TIPO = {'ordenes': ['uso', 'perdida', 'raro', 'fiel', 'codigo'], 'biblioteca': ['uso', 'raro', 'fiel', 'codigo'],
            'documento': ['fiel', 'hondo', 'uso', 'vista'], 'datos': ['fiel', 'hondo', 'uso']}


def lee(p, si_no=''):
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return si_no


def graba(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8', newline='\n') as f:
        f.write(s)
        f.flush()
        os.fsync(f.fileno())                 # un corte de luz no puede dejar a medias el estado
    os.replace(p + '.tmp', p)


CIFRAS = dict(zip('un una dos tres cuatro cinco seis siete ocho nueve diez doce quince veinte treinta cuarenta cincuenta'.split(),
                  (1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 30, 40, 50)))


def limite_de(pedido, ahora=None):
    """(segundo en que acaba, 'como lo dice') si el pedido pone hora o duracion; (None, '') si no.
    Si lo dice con una hora del reloj, `como` empieza por «hasta»."""
    ahora = ahora or time.time()
    t = ' '.join(pedido.lower().split())
    if re.search(r'\btoda la noche\b', t):
        t = 'hasta las 8:00'
    m = re.search(r'\bhasta las (\d{1,2})(?:[:.](\d{2}))?(?:\s*h(?:oras)?\b)?(?:\s*(utc|gmt))?(?:\s*(?:de|por) la (mañana|manana|tarde|noche))?', t)
    if m and int(m[1]) < 25:
        h, mi = int(m[1]) % 24, int(m[2] or 0)
        if m[4] in ('tarde', 'noche') and h < 12:
            h += 12
        x = time.gmtime(ahora) if m[3] else time.localtime(ahora)
        falta = (h * 60 + mi) - (x.tm_hour * 60 + x.tm_min)
        if falta <= 0:
            falta += 24 * 60
        return ahora + falta * 60 - x.tm_sec, m[0].strip()
    for dice, mins in ((r'\btres cuartos de hora\b', 45), (r'\b(?:un )?cuarto de hora\b', 15), (r'\b(?:un )?par de horas\b', 120), (r'(?<!y )\bmedia hora\b', 30)):
        m = re.search(dice, t)
        if m:
            return ahora + mins * 60, m[0].strip()
    m = re.search(r'\b(\d+(?:[.,]\d)?|%s)\s*(h\b|horas?\b|min\b|minutos?\b)(\s+y\s+(?:media|cuarto)\b)?' % '|'.join(CIFRAS), t) or re.search(r'\b(hora)( )(y\s+media)\b', t)
    if m:
        v = 1 if m[1] == 'hora' else CIFRAS[m[1]] if m[1] in CIFRAS else float(m[1].replace(',', '.'))
        n = v * (60 if m[2].startswith('min') else 3600)
        if m[3] and not m[2].startswith('min'):
            n += 1800 if 'media' in m[3] else 900
        return ahora + n, m[0].strip()
    return None, ''


def prisa_de(pedido, ahora=None):
    """Minutos que da el pedido para todo el trabajo, si lo dice claro («dedicale 20 minutos»); 0 si no.
    Solo sirve para planear corto. El limite de verdad lo separa el planificador: «un temporizador de
    25 minutos» tambien lleva un tiempo, y no es el del trabajo."""
    ahora = ahora or time.time()
    for x in re.split(r'[.;\n]+(?:\s|$)|,\s|\sy\s(?!media\b|cuarto\b)', pedido.lower()):
        if re.search(r'\b(ded[ií]ca|trabaja|tienes\b|emplea|speedrun|como mucho|m[aá]ximo|en menos de|hasta las)', x):
            fin, _ = limite_de(x, ahora)
            if fin:
                return (fin - ahora) / MIN
    return 0


CLARO = re.compile(r'\bded[ií]cales?\b|\bspeedrun\b|(?:^|\by\s)trabaja hasta\b'
                   r'|(?:^|\by\s)tienes\s+(?:\S+\s+){1,4}?para\s+(?:hacerl[oa]s?|hacerme(?:l[oa])?|terminarl[oa]|acabarl[oa]|esto|ello)\b')


def tiempo_claro(pedido, ahora=None):
    """Como `limite_de`, solo si se lo dice al que trabaja: «dedicale 20 minutos». Una vez el planificador no copio ese
    tiempo y el encargo se iba a las 5 horas. «Un juego donde tienes 3 minutos para escapar» no es un limite, ni «mi
    peluqueria trabaja hasta las 20:00». El tiempo va pegado a la orden: lo de antes en la frase no cuenta."""
    for x in re.split(r'[.;:\n]+(?:\s|$)|,\s', pedido.split('\n\n(Lo dice despues')[0].lower()):
        x = x.strip()
        for m in CLARO.finditer(x):
            fin, como = limite_de(x[m.start():m.start() + 60], ahora)
            if fin:
                return fin, como
    return None, ''


def parecidos(a, b):
    """¿Dicen lo mismo dos criterios? El critico cambiaba uno y ademas lo añadia: 4 de 23 repetidos."""
    def ps(t):
        t = unicodedata.normalize('NFD', t.lower())
        return set(re.findall(r'[a-z0-9_]{4,}', ''.join(x for x in t if not unicodedata.combining(x))))
    x, y = ps(a), ps(b)
    return len(x & y) >= 0.65 * max(1, min(len(x), len(y)))


def sin_id(t):
    return re.sub(r'^\s*(C\d+(\.\d+)?[A-Za-z]?(?=\s*[:.)(-])\s*)?(\((oficio|pedido)\))?\s*[:.)-]*\s*', '', t, flags=re.I).strip()


def sin_work(t):
    """El programa va con su carpeta: «cd /work && python3 /work/app.py» es «python3 app.py». Con la ruta
    entera, las pruebas no correrian en la copia sino en la carpeta de verdad."""
    w = '(?:/work|%s)' % re.escape(TRABAJO.rstrip('/'))
    t = re.sub(r'^\s*cd\s+(?:%s|\.)/?\s*(?:&&|;)\s*' % w, '', str(t or ''))
    return re.sub(r'(?<![\w/.-])%s/' % w, '', t).strip()


def corto(t, n=170):
    """Una frase que se lee de un vistazo. Corta donde acaba una idea, no a mitad de palabra."""
    t = ' '.join(str(t).split())
    if len(t) <= n:
        return t
    x = max(t.rfind(y, 60, n) for y in ('. ', '; ', ': '))
    return t[:x] if x > 0 else t[:n].rsplit(' ', 1)[0].rstrip(',;:(«') + '…'


TILDES = {'pagina': 'página', 'movil': 'móvil', 'fabrica': 'fábrica', 'vacio': 'vacío', 'esta vacio': 'está vacío', 'esta tapado': 'está tapado', 'raton': 'ratón',
          'imagenes': 'imágenes', 'mas': 'más', 'linea': 'línea', 'codigo': 'código', 'vera': 'verá', 'sesion': 'sesión'}


def con_tildes(t):
    """Las quejas las escribe el codigo, sin tildes, y acaban en el parte que lee el usuario. Lo que va entre «» o entre `` se
    queda como esta, y una palabra pegada a un punto o a una barra es un nombre de fichero: «pagina.html» no es «página.html»."""
    r = re.compile(r'(?<![\w./\\-])(%s)(?![\w./\\-])' % '|'.join(sorted(TILDES, key=len, reverse=True)))
    return ''.join(x if x[:1] in '«`' else r.sub(lambda m: TILDES[m[1]], x) for x in re.split(r'(«[^»]*»|`[^`]*`)', t))


def motivo(p):
    """Lo que dijo la prueba al fallar, sin la ristra tecnica de detras."""
    t = re.split(r'\n|Errores en la pagina|En la pagina se leia', p.get('salida', '').partition('NO CUMPLE:')[2] or p.get('salida', ''))
    return corto(next((x for x in t if x.strip()), ''), 160)


class Sesiones:
    """Cada sesion es un Pi nuevo, con su papel y sin memoria de las otras."""

    def __init__(self, di):
        self.di, self.n = di, 0
        self.cfg = copias.MIO + '/pi-hijo'
        self.tokens = 0
        self.dormido = 0                         # segundos con el equipo suspendido
        self.al_dormir, self._reloj, self._cerrojo = None, None, threading.Lock()
        self._uno = threading.Lock()             # varias sesiones a la vez: el numero y las fichas, de una en una

    def ahora(self):
        """El reloj del trabajo: sin el rato que el equipo ha estado suspendido. Lo mira cualquiera, y el primero que ve el
        salto lo cuenta, una vez. Dos señales: el reloj de pared adelanta al monotonico (este no corre suspendido), o entre
        dos miradas han pasado mas de 5 min, cuando `_late` mira cada 20 s."""
        with self._cerrojo:
            p, m = time.time(), time.monotonic()
            salto = 0
            if self._reloj:
                dp, dm = p - self._reloj[0], m - self._reloj[1]
                salto = max(dp - dm, dp - 20 if dp > 5 * MIN else 0)
            self._reloj = (p, m)
        if salto > 2 * MIN:
            self.suspendido(salto)
        return time.time() - self.dormido

    def suspendido(self, s):
        self.dormido += s
        if self.al_dormir:
            self.al_dormir(s)

    def prepara(self):
        shutil.rmtree(self.cfg, ignore_errors=True)
        os.makedirs(self.cfg)
        for f in ('models.json', 'settings.json', 'auth.json'):
            if os.path.exists(os.path.join(AGENTE, f)):
                shutil.copy(os.path.join(AGENTE, f), self.cfg)

    def lanza(self, papel, sistema, encargo, entorno=None, minutos=None, al_acabar=None):
        """Devuelve {'texto', 'entregas', 'fin', 'llamadas', 'segundos'}."""
        with self._uno:
            self.n += 1
            etiqueta = '%03d-%s' % (self.n, papel)
        de_pi, propias, pensar, tope = PAPELES[papel]
        base = os.path.join(ENCARGO, 'sesiones', etiqueta)
        os.makedirs(os.path.dirname(base), exist_ok=True)
        graba(base + '.sistema.md', sistema)
        graba(base + '.encargo.md', encargo)
        salida = base + '.entregas.jsonl'
        if os.path.exists(salida):
            os.remove(salida)
        env = dict(os.environ, CAPATAZ_PAPEL=papel, CAPATAZ_SALIDA=salida, CAPATAZ_CASA=AQUI,
                   CAPATAZ_HERRAMIENTAS=propias, CAPATAZ_HIJO='1', CAPATAZ_SESION=etiqueta, **(entorno or {}))
        rutas = os.path.join(os.path.dirname(AQUI), 'extensiones', 'rutas.ts')    # «work/x» pasa a «x»
        orden = [PI, '--mode', 'json', '--offline', '--agent-dir', self.cfg, '--no-session', '--no-context-files',
                 '--no-skills', '--no-prompt-templates', '--no-extensions', *(['-e', rutas] if os.path.exists(rutas) else []), '-e', os.path.join(AQUI, 'herramientas.ts'),
                 '--system-prompt', base + '.sistema.md', '--tools', ','.join(x for x in (de_pi, propias) if x),
                 '--thinking', pensar, '--model', 'llamacpp/qwen', '--', encargo]
        t0, fin, texto, llamadas, queja = self.ahora(), 'normal', '', 0, ''
        limite = t0 + (minutos or tope) * MIN
        err = open(base + '.errores.txt', 'wb')
        p = subprocess.Popen(orden, cwd=TRABAJO, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=err, start_new_session=True)
        reg = open(base + '.jsonl', 'wb')
        sel = selectors.DefaultSelector()
        sel.register(p.stdout, selectors.EVENT_READ)
        resto, visto, args = b'', self.ahora(), {}
        while True:
            if self.ahora() > limite or self.ahora() - visto > 15 * MIN:
                fin = 'tiempo' if self.ahora() > limite else 'colgada'
                break
            if not sel.select(timeout=5):
                if p.poll() is not None:
                    break
                continue
            b = os.read(p.stdout.fileno(), 1 << 16)
            if not b:
                break
            visto = self.ahora()
            *lineas, resto = (resto + b).split(b'\n')
            for x in lineas:
                if not x.strip() or x.startswith(b'{"type":"message_update"') or x.startswith(b'{"type":"tool_execution_update"'):
                    continue
                reg.write(x + b'\n')
                try:
                    e = json.loads(x)
                except ValueError:
                    continue
                k = e.get('type')
                if k == 'tool_execution_start':
                    llamadas += 1
                    args[e.get('toolCallId')] = e.get('args')
                    self._cuenta(papel, e)
                elif k == 'tool_execution_end' and al_acabar:
                    al_acabar(dict(e, args=args.get(e.get('toolCallId'))))
                elif k == 'message_end' and e['message'].get('role') == 'assistant':
                    m = e['message']
                    with self._uno:
                        self.tokens += (m.get('usage') or {}).get('output') or 0
                    t = ''.join(c.get('text', '') for c in m.get('content') or [] if c.get('type') == 'text').strip()
                    if t:
                        texto = t
                    queja = str(m.get('errorMessage') or 'error')[:300] if m.get('stopReason') == 'error' else ''
        self._mata(p, etiqueta)
        reg.close()
        err.close()
        entregas = []
        for x in lee(salida).splitlines():
            try:
                entregas.append(json.loads(x))
            except ValueError:
                pass
        rizo = [x for x in entregas if x.get('tipo') == 'bucle']
        if rizo:
            entregas = [x for x in entregas if x.get('tipo') != 'bucle']
            fin = 'bucle' if fin == 'normal' else fin
            self.di('    %s: se repetia sin avanzar (%s); corto esa sesion' % (papel, rizo[0].get('porque', '')[:80]))
        if fin == 'normal' and not llamadas and not texto and not entregas:
            fin, queja = 'error', queja or lee(base + '.errores.txt')[-400:]
        elif fin == 'normal' and CORTE.search(queja):     # trabajaba, y lo ultimo fue que el motor no estaba: no ha terminado
            fin = 'motor'
        return {'texto': texto, 'entregas': entregas, 'fin': fin, 'llamadas': llamadas, 'queja': queja,
                'segundos': round(self.ahora() - t0), 'etiqueta': etiqueta}

    def _cuenta(self, papel, e):
        a = e.get('args') or {}
        n = e.get('toolName')
        q = {'write': 'escribe ' + os.path.relpath(str(a.get('path', '')), TRABAJO) if str(a.get('path', '')).startswith('/') else 'escribe %s' % a.get('path', ''),
             'edit': 'cambia %s' % a.get('path', ''), 'ensaya': 'usa el programa', 'prueba': 'prueba %s' % a.get('criterio', ''),
             'fallo': 'cree haber visto: %s' % a.get('titulo', ''), 'busca': 'busca «%s»' % a.get('texto', ''),
             'lee_web': 'lee %s' % a.get('url', ''), 'servicio': 'servicio: %s' % a.get('accion', '')}.get(n)
        if q:
            self.di('    %s: %s' % (papel, ' '.join(q.split())[:110]))

    def _mata(self, p, etiqueta):
        """La sesion y todo lo que haya dejado en marcha: un servidor olvidado contesta por el nuevo. Solo lo suyo: con varias
        a la vez, la que acaba no puede llevarse los programas de las otras."""
        for s in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(p.pid, s)
            except (ProcessLookupError, PermissionError):
                break
            try:
                p.wait(4)
                break
            except subprocess.TimeoutExpired:
                continue
        yo, marca = os.getpid(), b'CAPATAZ_SESION=' + etiqueta.encode() + b'\x00'
        for d in os.listdir('/proc'):
            if d.isdigit() and int(d) not in (yo, 1):
                try:
                    with open('/proc/%s/environ' % d, 'rb') as f:
                        if marca in f.read() + b'\x00':
                            os.kill(int(d), signal.SIGKILL)
                except (OSError, ValueError):
                    pass


class Capataz:
    def __init__(self, tope=5 * 3600):
        self.tope = tope
        self.f_estado = os.path.join(ENCARGO, 'estado.json')
        self.e, self.bueno = {}, ''
        for f in (self.f_estado, self.f_estado + '.anterior'):
            try:
                self.e = json.loads(lee(f) or '{}')
                break
            except ValueError:
                self.di('  %s no se puede leer: uso el anterior' % os.path.basename(f))
        self.ses = Sesiones(self.di)
        self.ses.al_dormir = self._dormido
        self.ses.n = self.e.get('sesiones', 0)
        self.originales, self.testigo, self.toco, self.leidos = {}, None, None, {}
        self._ranuras = None

    # ------------------------------------------------------------ estado y parte
    def di(self, t):
        linea = time.strftime('%H:%M ') + t
        print(linea, flush=True)
        os.makedirs(ENCARGO, exist_ok=True)
        with open(os.path.join(ENCARGO, 'progreso.log'), 'a', encoding='utf-8') as f:
            f.write(linea + '\n')

    def guarda(self):
        self.e['sesiones'] = self.ses.n
        self.e['tokens'] = self.e.get('tokens', 0) + self.ses.tokens
        self.e['visto'] = time.time()            # si se corta, desde aqui cuenta la pausa
        self.ses.tokens = 0
        if self.bueno:
            graba(self.f_estado + '.anterior', self.bueno)
        self.bueno = json.dumps(self.e, ensure_ascii=False, indent=1)
        graba(self.f_estado, self.bueno)

    def apunta(self, t):
        self.e.setdefault('bitacora', []).append('%s %s' % (time.strftime('%H:%M'), t.strip()[:900]))
        self.guarda()

    @property
    def pedido(self):
        return self.e['pedidos'][-1]

    @property
    def plan(self):
        return self.e.get('plan') or {}

    @property
    def pruebas(self):
        return [p for p in self.e.setdefault('pruebas', []) if not p.get('retirada')]

    def queda(self):
        self.ses.ahora()                         # si el equipo ha dormido, antes se mueve el plazo
        return self.e['limite'] - time.time()

    # ------------------------------------------------------------ textos para las sesiones
    def guias(self, *cuales):
        e, out = self.plan.get('entregable') or {}, list(cuales)
        t = (self.pedido + ' ' + json.dumps(self.plan, ensure_ascii=False)).lower()
        tipo = e.get('tipo')
        if 'oficio' in out:
            out.remove('oficio')
            if tipo == 'web' or e.get('puerto'):
                out.append('web')
            if tipo == 'html' or str(e.get('principal', '')).endswith('.html'):
                out.append('html')
            if tipo in ('ordenes', 'biblioteca'):
                out.append('ordenes')
            if tipo in ('documento', 'datos') or DE_DATOS.search(self.pedido.lower()):
                out.append('documento')
            if re.search(r'\bjuego|partida|jugar', t):
                out.append('juego')
            if re.search(r'github\.com|gitlab|repositorio|\bclon', t):
                out.append('repo')
            if re.search(r'\bmotor\b|modelo local|\bllm\b|\bia\b|chat(bot)?\b|asistente', t):
                out.append('motor')
            if tipo in ('web', 'html', 'documento') or e.get('puerto'):
                out.append('diseno')
        return '\n\n'.join(lee(os.path.join(AQUI, 'guias', g + '.md')) for g in dict.fromkeys(out))

    def sistema(self, papel, *guias):
        return (lee(os.path.join(AQUI, 'roles', papel + '.md')).replace('{caja}', lee(os.path.join(AQUI, 'roles', '_caja.md')))
                .replace('{guias}', self.guias(*guias)))

    def cabecera(self, con_plan=True):
        ps = self.e['pedidos']
        t = '# El pedido del usuario, tal como lo ha escrito\n\n%s\n' % self.pedido
        if len(ps) > 1:
            t = '# Lo que el usuario pidio antes (ya esta hecho)\n\n%s\n\n' % '\n---\n'.join(ps[:-1])[-3000:] + t
        notas = lee(os.path.join(ENCARGO, 'notas.md')).strip()      # las escribe encargo.ts
        if notas:
            t += '\n# Lo que el usuario ha añadido despues (manda sobre lo de arriba)\n\n%s\n' % notas
        if con_plan and self.plan:
            e = self.plan['entregable']
            t += '\n# El plan\n\n%s\n\nSe entrega: %s%s%s\n\nCriterios que se van a comprobar usando el programa:\n%s\n' % (
                self.plan['resumen'], e['principal'], ' · arranca con «%s»' % e['arranque'] if e.get('arranque') else '',
                ' · puerto %d' % int(e['puerto']) if e.get('puerto') else '',
                '\n'.join('- %s%s: %s' % (c['id'], '' if c['origen'] == 'pedido' else ' (oficio)', c['que']) for c in self.criterios()))
            if self.datos():
                t += ('\nOjo: el usuario ya usa este programa y esto son datos suyos: %s. No los borres ni los cambies. En las pruebas no estan. '
                      'Si cambias como se guardan, el programa convierte lo que haya al arrancar, sin perder nada.\n' % ', '.join(self.datos()[:10]))
            if self.plan.get('cuidado'):
                t += '\nCuidado con:\n' + '\n'.join('- ' + x for x in self.plan['cuidado']) + '\n'
        return t

    def criterios(self):
        return self.plan.get('criterios') or []

    def lecciones(self):
        L = [x for x in lee(LECCIONES).splitlines() if x.startswith('- ')][-25:]
        return '\n# Lecciones de otros encargos\n\n%s\n' % '\n'.join(L) if L else ''

    def arbol(self, raiz=None):
        raiz, out = raiz or TRABAJO, []
        for d, ds, fs in os.walk(raiz):
            ds[:] = sorted(x for x in ds if x not in NO_VERSION)
            for f in sorted(fs):
                out.append(os.path.relpath(os.path.join(d, f), raiz))
        return out

    # ------------------------------------------------------------ de quien es cada fichero
    def ficha(self, p):
        """La huella de un fichero; '' si no se puede leer. Solo se relee si ha cambiado desde la ultima vez."""
        try:
            x = os.stat(p)
            if x.st_size > GRANDE:
                return 'g%d-%d' % (x.st_size, x.st_mtime)
            k = (x.st_size, x.st_mtime_ns, x.st_ctime_ns)
            ya = self.leidos.get(p)
            if not ya or ya[0] != k or time.time() - x.st_mtime < 3:      # recien escrito: dos cambios seguidos pueden llevar la misma hora
                with open(p, 'rb') as f:
                    ya = self.leidos[p] = (k, hashlib.sha256(f.read()).hexdigest()[:20])
            return ya[1]
        except OSError:
            return ''

    @staticmethod
    def de_windows(r):
        """Lo creado en Windows llega a la caja con permisos 777; lo que crea la caja, con 644 o 755.
        Medido con ficheros hechos a los dos lados."""
        try:
            return stat.S_IMODE(os.lstat(os.path.join(TRABAJO, r)).st_mode) == 0o777
        except OSError:
            return False

    def hechos(self):
        """Los ficheros que ha creado o cambiado quien construye."""
        return set(self.e.get('hechos', []))

    def datos(self):
        """Lo que el usuario ha guardado usando el programa despues de una entrega. No son restos de pruebas: no
        se cambian, no se apartan, y las pruebas corren sin ellos."""
        return [r for r in self.e.get('datos', []) if os.path.lexists(os.path.join(TRABAJO, r))]

    def _busca_datos(self, producto):
        """Lo que hay ahora, no estaba al entregar, y lo ha guardado el programa: una base de datos, o un
        fichero que su codigo nombra. Un CSV que el usuario deja al lado para que lo use no es un dato guardado:
        ese si entra en las pruebas. Ni un texto que le pidio al agente en la conversacion."""
        codigo = ' '.join(lee(os.path.join(TRABAJO, r)) for r in producto or [] if r.endswith(('.py', '.js', '.ts', '.sh', '.html')) and self._pesa(r) < 400000)
        out = []
        for r in self.arbol():
            if r in INTERNO or r.endswith('.lnk') or producto and r in producto:
                continue
            if RESTOS.search(r) or not self.de_windows(r) and any(len(x) > 3 and x in codigo for x in r.split('/')):
                out.append(r)
        return out

    def _hecho(self, antes, toco):
        """Despues de construir o arreglar: que ha tocado. Y los datos del usuario, como estaban."""
        ahora = self.foto()
        cambia = {r for r in set(antes) | set(ahora) if antes.get(r) != ahora.get(r)}
        # Sin testigo, por los permisos: lo que ha aparecido desde Windows lo ha dejado el usuario.
        nuestro = {r for r in cambia if (toco(r) if toco else r in antes or not self.de_windows(r))}
        datos = set(self.e.get('datos', []))
        self._mis_partes(nuestro, bool(toco))
        self.e['hechos'] = sorted((self.hechos() | nuestro) - datos - set(self.e.get('partes', [])))
        self.e.pop('foto_sesion', None)
        origen, vueltos = self.version(self.e.get('como_estaba', '')), []
        for r in sorted(nuestro & datos):
            if not origen or not os.path.exists(os.path.join(origen, r)):
                continue
            if self.ficha(os.path.join(origen, r)) != self.e.get('al_empezar', {}).get(r):      # la copia ya no es lo que habia
                self.di('    no devuelvo %s: su copia de antes ha cambiado desde que se hizo' % r)
                continue
            self.aparta([r + x for x in ('-wal', '-shm', '-journal') if r + x in ahora and r + x not in datos])   # lo pendiente de la nueva estropea la vieja
            if not copias.sustituye(os.path.join(origen, r), os.path.join(TRABAJO, r)):
                vueltos.append(r)
        if vueltos:
            self.di('    dejo los datos del usuario como estaban: ' + ', '.join(vueltos[:5]))

    def _apunta_partes(self):
        """Como estan ENTREGA.md y MEMORIA.md antes de que trabaje quien construye. Los escribe el capataz con lo que mide:
        una vez los reescribio quien construia con un «Terminado y comprobado» y seis fallos abiertos, se cerro la
        ventana, y eso es lo que quedo en la carpeta."""
        d = os.path.join(ENCARGO, 'partes')
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d, exist_ok=True)
        self.e['partes'] = [f for f in PARTES if f.lower() not in self.pedido.lower()]
        for f in self.e['partes']:
            if os.path.exists(os.path.join(TRABAJO, f)):
                shutil.copyfile(os.path.join(TRABAJO, f), os.path.join(d, f))

    def _mis_partes(self, tocados, seguro):
        """Los deja como estaban. Sin testigo no se sabe si el de MEMORIA.md lo ha cambiado el usuario: ese se queda."""
        for f in self.e.get('partes', []):
            if f not in tocados or not seguro and f != 'ENTREGA.md':
                continue
            de = os.path.join(ENCARGO, 'partes', f)
            self.aparta([f], copia=os.path.exists(de))
            if os.path.exists(de):
                copias.sustituye(de, os.path.join(TRABAJO, f))

    def _en_marcha(self, que=''):
        """El parte que hay es de la entrega anterior. Mientras se cambia el programa lo dice, por si el trabajo se corta."""
        p = os.path.join(TRABAJO, 'ENTREGA.md')
        t = re.sub(r'\A> \*\*Cambio en marcha.*?\n\n', '', lee(p), flags=re.S)
        if t and self.e.get('entregables'):
            graba(p, '> **Cambio en marcha** desde el %s: %s. Lo de abajo es de la entrega anterior. Si el trabajo se corta, `/retoma` lo sigue.\n\n%s' % (
                time.strftime('%d-%m a las %H:%M'), que or '«%s»' % corto(self.pedido.split('\n')[0], 120), t))

    def aparta(self, rs, copia=False):
        """A `restos`, nunca a la basura. Devuelve los que ha podido."""
        out, d = [], os.path.join(ENCARGO, 'restos', '%03d' % self.ses.n)
        for r in rs:
            a, n = os.path.join(d, r), 1
            while os.path.lexists(a):
                n += 1
                a = '%s.%d' % (os.path.join(d, r), n)
            try:
                os.makedirs(os.path.dirname(a), exist_ok=True)
                (shutil.copyfile if copia else shutil.move)(os.path.join(TRABAJO, r), a)
                out.append(r)
            except OSError as e:
                self.di('    no puedo apartar %s: %s' % (r, e.strerror or e))
        return out

    # ------------------------------------------------------------ versiones
    def huella(self):
        return hashlib.sha256(json.dumps(self.foto(), sort_keys=True).encode()).hexdigest()

    def copia(self, nombre, todo=False):
        """Una version entera, o ninguna: se hace al lado y se cambia de golpe. Lo que pesa mucho y no es obra
        del agente no se copia en cada paso; en la copia de antes de empezar (`todo`), hasta 2 GB."""
        d = os.path.join(ENCARGO, 'versiones', nombre)
        cabe, sin, mios = 2 << 30, set(), self.hechos()
        for r in sorted(self.arbol(), key=lambda r: self._pesa(r)):
            n = self._pesa(r)
            cabe -= n if todo else 0
            if todo and cabe < 0 or not todo and n > PESADO and r not in mios:
                sin.add(r)
        shutil.rmtree(d + '.nueva', ignore_errors=True)
        for x in copias.copia_arbol(TRABAJO, d + '.nueva', NO_VERSION, salta=sin)[:3]:
            self.di('    no he podido guardar %s' % x[:150])
        shutil.rmtree(d + '.vieja', ignore_errors=True)
        for de, a in ((d, d + '.vieja'), (d + '.nueva', d)):
            for intento in range(8):             # en Windows, el antivirus puede tenerla cogida un momento
                if not os.path.isdir(de):
                    break
                try:
                    os.rename(de, a)
                    break
                except OSError:
                    if intento == 7:
                        raise
                    time.sleep(0.5)
        shutil.rmtree(d + '.vieja', ignore_errors=True)
        return sorted(sin)

    @staticmethod
    def _pesa(r):
        try:
            return os.stat(os.path.join(TRABAJO, r)).st_size
        except OSError:
            return 0

    def version(self, nombre):
        """La carpeta de esa copia. Si se corto justo al cambiarla, la de antes."""
        d = os.path.join(ENCARGO, 'versiones', nombre)
        return next((x for x in (d, d + '.vieja') if nombre and os.path.isdir(x)), '')

    def origen(self):
        """Lo que prueban los que examinan: el programa como estaba, sin lo que ellos dejen en /work."""
        return self.version('antes-de-examinar')

    def vuelve_a(self, nombre, toco=None):
        """Deshace cambios del agente, fichero a fichero, con lo que hay en esa copia. `toco`: lo que ha tocado la
        ultima sesion; sin el, lo que ha hecho quien construye. Lo que haya cambiado el usuario entre tanto se
        queda, y de lo que se cambia queda copia en `restos`."""
        d = self.version(nombre)
        if not d:
            return
        ahora, antes, hechos = self.foto(), self.foto(d), self.hechos()
        toco, sobra = toco or (lambda r: r in hechos), []
        for r in sorted(set(antes) | set(ahora)):
            if antes.get(r) == ahora.get(r) or not toco(r):
                continue
            if r not in antes:
                if self._pesa(r) <= PESADO or r in hechos:      # los pesados no se copian: que no este en la copia no dice nada
                    sobra.append(r)
                continue
            if r in ahora:
                self.aparta([r], copia=True)
            mal = copias.sustituye(os.path.join(d, r), os.path.join(TRABAJO, r))
            if mal:
                self.di('    no puedo devolver %s a como estaba: %s' % (r, mal))
        self._vacias({os.path.dirname(r) for r in self.aparta(sobra)})

    def limpia_examen(self):
        """Lo que haya dejado o cambiado en /work quien solo tenia que mirar."""
        habia = set(self.arbol(self.origen())) if self.origen() else set()
        self.vuelve_a('antes-de-examinar', self.toco or (lambda r: r in habia or not self.de_windows(r)))

    def _vacias(self, ds):
        """Quita las carpetas que se han quedado sin nada."""
        for x in sorted(ds, key=len, reverse=True):
            while x and os.path.isdir(os.path.join(TRABAJO, x)) and not os.listdir(os.path.join(TRABAJO, x)):
                os.rmdir(os.path.join(TRABAJO, x))
                x = os.path.dirname(x)

    def nuevos(self):
        """Los ficheros que son obra del agente: ni los que ya estaban ni los de un proyecto clonado."""
        ini, datos = set({**self.e.get('al_empezar', {}), **self.originales}.values()), set(self.datos())
        return [r for r, h in self.foto().items() if h and h not in ini and r not in datos]

    def foto(self, raiz=None):
        raiz = raiz or TRABAJO
        return {r: self.ficha(os.path.join(raiz, r)) for r in self.arbol(raiz)}

    def _clon(self, ev):
        """Justo despues de un «git clone» se apunta lo que traia: no es obra del agente."""
        if ev.get('toolName') == 'bash' and not ev.get('isError') and 'clone' in str((ev.get('args') or {}).get('command')):
            self.originales.update(self.foto())
            self.e['originales'] = self.originales

    def quita_restos(self):
        """Lo que dejan las pruebas (bases de datos, registros) no se entrega. Si sin ello no
        arranca, se devuelve: entonces era parte del programa. Lo del usuario no entra en la cuenta."""
        ini, datos = self.e.get('al_empezar', {}), set(self.datos())
        mios = [r for r in self.arbol() if r not in ini and r not in self.originales and r not in datos and (r in self.hechos() or not self.de_windows(r))]
        prin = (self.plan.get('entregable') or {}).get('principal') or ''
        codigo = ' '.join(lee(os.path.join(TRABAJO, r)) for r in mios if not DE_PROBAR.search(r.split('/')[0]) and r.endswith(('.py', '.js', '.ts', '.html', '.css', '.json', '.sh', '.md')))
        arriba = {r.split('/')[0] for r in mios if DE_PROBAR.search(r.split('/')[0]) and not prin.startswith(r.split('/')[0])}
        sobra = {a for a in arriba if os.path.splitext(a)[0] not in codigo and a not in self.pedido}
        rs = self.aparta([r for r in mios if RESTOS.search(r) or r.split('/')[0] in sobra])
        if not rs:
            return
        if any('no existe' in x or 'se para al arrancar' in x or 'no such table' in x for x in self.fija()):
            for r in rs:
                copias.sustituye(os.path.join(ENCARGO, 'restos', '%03d' % self.ses.n, r), os.path.join(TRABAJO, r))
            return
        self._vacias({os.path.dirname(r) for r in rs})
        self.di('    aparto lo que dejaron las pruebas: ' + ', '.join(sorted(sobra) + [r for r in rs if r.split('/')[0] not in sobra][:5]))

    # ------------------------------------------------------------ lo que se ejecuta sin modelo
    def fija(self):
        f = os.path.join(ENCARGO, 'nuevos.json')
        graba(f, json.dumps(self.nuevos()))
        try:
            p = subprocess.run([sys.executable, os.path.join(AQUI, 'fija.py')], capture_output=True, text=True, errors='replace',
                               timeout=400, env=dict(os.environ, CAPATAZ_NUEVOS=f, CAPATAZ_HIJO='1'))
        except subprocess.TimeoutExpired:
            return ['el programa se queda colgado al abrirlo en una copia limpia']
        out = []
        for x in p.stdout.splitlines():
            try:
                out.append(json.loads(x))
            except ValueError:
                pass
        return out if out or p.returncode == 0 else ['no se ha podido comprobar: ' + (p.stderr or p.stdout)[-400:]]

    def pasa(self, p):
        """Ejecuta una prueba guardada. Dos veces si falla: un tropiezo suelto no es un fallo."""
        f = os.path.join(ENCARGO, 'pruebas', p['id'] + '.py')
        for intento in (1, 2):
            graba(f, p['guion'])
            marca = '%s-%d-%d' % (p['id'], os.getpid(), time.monotonic_ns())
            try:
                r = subprocess.run([sys.executable, os.path.join(AQUI, 'ensayo.py'), '--fijo', f], capture_output=True, text=True, errors='replace',
                                   timeout=int(os.environ.get('CAPATAZ_PRUEBA_TOPE', 620)), cwd=copias.MIO, env=dict(os.environ, CAPATAZ_PRUEBA=marca, CAPATAZ_HIJO='1', CAPATAZ_SIN=json.dumps(self.e.get('datos', [])), CAPATAZ_CAPTURAS=copias.MIO + '/capturas-fijas', CAPATAZ_VISTO='1'))
                ok, s = r.returncode == 0, (r.stdout + r.stderr).strip()
            except subprocess.TimeoutExpired:
                ok, s = False, 'no ha terminado en 600 s'
            finally:
                # Colgada o no, lo que arranco no sigue: un servidor suyo en el puerto tumbaba todas las de detras.
                mata_prueba.mata_prueba(marca)
            if ok:
                break
        m = re.findall(r'^VISTO: (\{.*\})', s, re.M)          # la ultima: la escribe ensayo.py al acabar
        try:
            p['visto'] = json.loads(m[-1]) if ok and m else {}
        except ValueError:
            p['visto'] = {}
        p['ok'], p['salida'] = ok, re.sub(r'^(CAPTURA|VISTO): .*\n?', '', s, flags=re.M)[-1500:]
        if ok and intento == 2:
            p['inestable'] = p.get('inestable', 0) + 1
        return ok

    def vistas(self):
        """[(clase, que se ve mal, prueba que lo deja asi)], con la pagina llena, a 1280 y en el movil. Sale de las pruebas que van
        bien, sin gastar una sesion. En un cambio pequeño no cuenta lo que ya se veia mal al entregar."""
        d, sin = {}, set(self.e.get('vistas_viejas', [])) if self.plan.get('tamano') == 'retoque' else set()
        if self.originales:                      # en un proyecto clonado, los enlaces son de su autor
            sin.add('fabrica')
        for p in self.pruebas:
            v = p.get('visto')
            for donde, xs in (v.items() if isinstance(v, dict) else ()):
                for x in xs if isinstance(xs, list) else ():
                    k = next((n for n, r in VISTAS if re.search(r, x)), '') if isinstance(x, str) else ''
                    if k and k not in sin:
                        y = d.setdefault(k, ({}, {}, p))
                        y[0][x] = y[1][donde] = 1
        return [(k, 'en la pagina, con datos, %s: %s' % (' y '.join(sorted(y[1])), '; '.join(list(y[0])[:3])), y[2]) for k, y in d.items()]

    def _que_se_vea(self):
        """True si ha mandado arreglar algo. Cada clase, tres veces como mucho."""
        feas = [x for x in self.vistas() if self._veces('vista ' + x[0]) < 3][:4]
        if not feas or self.acabado():
            return False
        for k, t, _ in feas:
            self._veces('vista ' + k, 1)
            self.di('  se ve mal: ' + t[:170])
        p = feas[0][2]
        self.arregla([], [t for _, t, _ in feas] + [
            'Se ve asi al acabar la prueba de abajo, que va bien y tiene que seguir yendo. Ejecutala con `ensaya`, añadiendo al final '
            '`p.captura("queda"); print(p.defectos())`, y lo mismo con `abre(..., movil=True)`. Arregla la causa (casi siempre, algo al lado que ocupa demasiado), no ese texto.\n\n```\n%s\n```' % p['guion'].strip()[:2500]],
            'como se ve con datos')
        return True

    def pasa_todas(self):
        antes, t0 = {p['id'] for p in self.pruebas if p.get('ok')}, time.time()
        malas = []
        for p in self.pruebas:
            if not self.pasa(p):
                p['antes_iba'] = p['id'] in antes
                malas.append(p)
        self.e['dura'] = round(time.time() - t0)
        self.guarda()
        self.di('  pruebas: %d de %d bien%s' % (len(self.pruebas) - len(malas), len(self.pruebas),
                '. Fallan: ' + ', '.join(p['id'] for p in malas) if malas else ''))
        self._mejor(malas)
        return malas

    def _puntos(self, malas):
        peso = {'pedido': 5, 'oficio': 2, 'grave': 3, 'leve': 1}
        return sum(peso.get(p.get('peso'), 2) for p in self.pruebas if p not in malas)

    def _mejor(self, malas):
        n = self._puntos(malas)
        if n >= self.e.get('mejor', {}).get('puntos', -1):
            self.copia('mejor')
            self.e['mejor'] = {'puntos': n, 'malas': [p['id'] for p in malas], 'cuando': time.strftime('%H:%M')}
            self.guarda()

    # ------------------------------------------------------------ las sesiones
    def sesion(self, papel, encargo, *guias, rol=None, **k):
        minutos = min(k.pop('minutos', None) or PAPELES[papel][3], max(3, self.queda() / MIN - 1))
        entorno = dict(k.pop('entorno', None) or {}, CAPATAZ_SIN=json.dumps(self.e.get('datos', [])))
        intento, hecho = 0, []
        antes = self.foto() if papel == 'constructor' else None      # es el unico que puede cambiar el programa
        if antes is not None:
            self._apunta_partes()
        entorno['CAPATAZ_PARTES'] = ','.join(self.e.get('partes', []))
        if self.testigo:
            self.testigo.limpia()
        while intento < 4:
            if antes is not None:                # si se corta la luz, al seguir se sabe desde donde mirar
                self.e['foto_sesion'] = antes
                self.guarda()
            r = self.ses.lanza(papel, self.sistema(rol or papel, *guias), encargo, minutos=minutos, entorno=entorno, **k)
            self.toco = self.testigo.recoge() if self.testigo else None
            if antes is not None:
                self._hecho(antes, self.toco)
            self.guarda()
            r['entregas'] = hecho + r['entregas']      # lo que entrego antes de cortarse tambien cuenta
            if r['fin'] not in ('error', 'motor'):
                return r
            intento, hecho = intento + 1, r['entregas']
            if r['fin'] == 'motor' and '# Se corto' not in encargo:
                encargo += '\n# Se corto\n\nTu sesion anterior se corto a la mitad. Mira lo que hay en /work y lo que falta, y sigue desde ahi.\n'
            self.di('    la sesion se ha cortado (%s); espero y repito' % ' '.join(r['queja'].split())[:140])
            if self._motor():
                time.sleep(20 * intento)
            else:
                self._espera_motor()
                intento -= 1
        if r['fin'] == 'motor':
            return r                             # algo ha hecho, y el motor contesta: se sigue con lo que hay
        raise RuntimeError('el motor no contesta: ' + r['queja'])

    def paralelo(self):
        """Cuantas sesiones que solo miran pueden ir a la vez: las ranuras del motor, hasta 3. Medido: con 4 a la vez
        el motor saca 70 tokens por segundo entre todas, contra 44 de una sola."""
        if os.environ.get('CAPATAZ_PARALELO'):
            return max(1, int(os.environ['CAPATAZ_PARALELO']))
        if self._ranuras is None:
            self._ranuras = 1
            if os.environ.get('MOTOR'):
                try:
                    d = json.loads(urllib.request.urlopen(os.environ['MOTOR'].rsplit('/v1', 1)[0] + '/props', timeout=10).read())
                    self._ranuras = int(d.get('total_slots') or 1)
                except (OSError, ValueError):
                    pass
        return max(1, min(3, self._ranuras))

    def _suelta(self, papel, encargo, *guias, **k):
        """Una sesion que solo mira, para ir con otras a la vez: sin guardar el estado ni mirar quien toca que (eso lo hace
        `_a_la_vez`, una vez para todas). Si se corta, se repite; si el motor no esta, lo dice y decide quien llama."""
        minutos = min(k.pop('minutos', None) or PAPELES[papel][3], max(3, self.queda() / MIN - 1))
        entorno = dict(k.pop('entorno', None) or {}, CAPATAZ_SIN=json.dumps(self.e.get('datos', [])), CAPATAZ_PARTES=','.join(self.e.get('partes', [])))
        hecho, r = [], {}
        for intento in range(4):
            r = self.ses.lanza(papel, self.sistema(papel, *guias), encargo, minutos=minutos, entorno=entorno, **k)
            r['entregas'] = hecho + r['entregas']
            if r['fin'] not in ('error', 'motor'):
                return r
            hecho = r['entregas']
            self.di('    la sesion %s se ha cortado (%s); espero y repito' % (r['etiqueta'], ' '.join(r['queja'].split())[:120]))
            time.sleep(20 * (intento + 1))
        return r

    def _a_la_vez(self, tareas):
        """Varias sesiones que solo miran, a la vez. [((papel, encargo, guias...), {opciones})] -> sus resultados, en orden."""
        if len(tareas) == 1:
            return [self.sesion(*tareas[0][0], **tareas[0][1])]
        if self.testigo:
            self.testigo.limpia()
        with concurrent.futures.ThreadPoolExecutor(len(tareas)) as x:
            rs = list(x.map(lambda t: self._suelta(*t[0], **t[1]), tareas))
        self.toco = self.testigo.recoge() if self.testigo else None
        if any('context' in (r.get('queja') or '').lower() and ('exceed' in r['queja'].lower() or 'size' in r['queja'].lower()) for r in rs):
            # Las ranuras comparten el contexto: si entre todas se pasan, el motor las corta a la vez. De una en una.
            self._ranuras = 1
            self.di('  el motor ha cortado por contexto con varias sesiones a la vez: sigo de una en una')
        if any(r['fin'] == 'motor' for r in rs) and not self._motor():
            self._espera_motor()
        self.guarda()
        return rs

    def _reparte(self, cs):
        """Los criterios sin prueba, en grupos de hasta 5, uno por sesion."""
        n = self.paralelo()
        cs = cs[:5 * n]
        k = max(1, min(n, -(-len(cs) // 2)))          # no se abre una sesion para un solo criterio si caben en menos
        return [cs[i::k] for i in range(k)]

    @staticmethod
    def _motor():
        """¿Contesta el motor? Sin `MOTOR` (las pruebas sin modelo), no hay nada que mirar."""
        if not os.environ.get('MOTOR'):
            return True
        try:
            return urllib.request.urlopen(os.environ['MOTOR'] + '/models', timeout=15).status == 200
        except OSError:
            return False

    def _espera_motor(self):
        """El motor puede estar apagado porque la tarjeta la usa otro programa. Se espera, y ese rato no
        cuenta como trabajo ni contra el tiempo del encargo."""
        self.di('  el motor no contesta: puede que otro programa este usando la tarjeta. Espero a que vuelva')
        t0 = self.ses.ahora()                    # sin lo suspendido: eso ya lo cuenta `_dormido`
        while not self._motor():
            if self.ses.ahora() - t0 > 12 * 3600:
                raise RuntimeError('el motor lleva 12 horas sin contestar')
            time.sleep(15)
        espera = self.ses.ahora() - t0
        self.e['inicio'] += espera
        if not str(self.e.get('obligado', '')).startswith('hasta'):
            self.e['limite'] += espera
        self.di('  el motor ha vuelto, a los %d min' % (espera // 60))

    def planifica(self):
        self.di('PLAN: leo el pedido y decido que hay que cumplir')
        hay = self.arbol()
        t = self.cabecera(False) + ('\n# Lo que ya hay en /work\n\n%s\n\n%s\n' % ('\n'.join('- ' + x for x in hay[:80]), lee(os.path.join(TRABAJO, 'MEMORIA.md'))[-4000:]) if hay else '\n/work esta vacio.\n')
        if self.e.get('entregables'):
            t += '\nEl programa actual se entrego asi: %s\n' % json.dumps(self.e['entregables'][-1], ensure_ascii=False)
        # El aspecto tambien: cuantos botones lleva cada cosa, y por donde se coge, se decide aqui.
        todas = ('web', 'html', 'juego', 'ordenes', 'repo', 'motor', 'documento', 'diseno')
        if self.e.get('entregables') and self._retoque(t):
            return
        poco = prisa_de(self.pedido)
        r = self.sesion('analista', t + self.lecciones(), *todas, minutos=4 if 0 < poco < 40 else None)
        if len(r['texto']) < 1500:
            r2 = self.sesion('analista', t + '\nEscribe el analisis entero, con sus seis puntos, en tu respuesta final.', *todas)
            r = max(r, r2, key=lambda x: len(x['texto']))
        self.e['analisis'] = r['texto'][:14000]
        graba(os.path.join(ENCARGO, 'analisis.md'), self.e['analisis'])
        t += '\n# El analisis\n\n%s\n' % self.e['analisis']
        if 0 < poco < 100:
            t += ('\n# El tiempo\n\nHay %d minutos para todo: planear, construir, probar y arreglar. Plan corto: unos %d criterios, los que mas importan. '
                  'Lo demas se hace bien sin escribirlo como criterio.\n' % (poco, max(4, int(((poco - 5) * .6 - 4) / 3))))
        r = self.sesion('planificador', t, *todas)
        ps = [x for x in r['entregas'] if x['tipo'] == 'plan' or 'entregable' in x]
        if not ps:
            self.di('  el planificador no ha entregado un plan; lo intento otra vez')
            r = self.sesion('planificador', t + '\nEntrega el plan con la herramienta `plan` en cuanto lo tengas claro. No construyas nada.')
            ps = [x for x in r['entregas'] if 'entregable' in x]
        plan = self._pon_plan(ps[-1] if ps else {'titulo': 'Encargo', 'resumen': self.pedido, 'cuidado': [], 'pasos': [],
                                  'entregable': {'tipo': 'otro', 'principal': '', 'arranque': '', 'puerto': 0},
                                  'criterios': [{'que': self.pedido, 'origen': 'pedido'}]})
        caben = self.caben()
        prisa = '\n# El tiempo\n\nQuedan %d minutos para construir, probar y arreglar. Caben unos %d criterios, y hay %d: no añadas mas que los imprescindibles y quita los de oficio que menos importen.\n' % (
            self.queda() // MIN, caben, len(plan['criterios'])) if caben else ''
        r = {'entregas': []}
        if not caben or self.queda() > 40 * MIN:     # con menos, la segunda revision se come las pruebas
            r = self.sesion('critico', self.cabecera() + '\n# Pasos del plan\n\n%s\n\n# El analisis\n\n%s\n%s' % ('\n'.join('- ' + x for x in plan.get('pasos', [])), self.e['analisis'], prisa), 'oficio')
        mas, camb, quit_ = self._corrige(r)
        while caben and len(plan['criterios']) > caben and plan['criterios'][-1]['origen'] != 'pedido':
            plan['criterios'].pop()
            quit_ += 1
        self.di('  %d criterios (el que revisa el plan añade %d, cambia %d y quita %d)' % (len(plan['criterios']), mas, camb, quit_))
        graba(os.path.join(ENCARGO, 'plan.json'), json.dumps(plan, ensure_ascii=False, indent=1))
        self.guarda()

    def caben(self):
        """Cuantos criterios da tiempo a probar, si el usuario ha puesto poco. 0: los que hagan falta.
        Medido: de dos a tres minutos cada uno. Con 15 minutos salio un plan de 19."""
        m = self.queda() / MIN
        return max(4, int((m * .6 - 4) / 3)) if self.e.get('obligado') and m < 100 else 0

    def _pon_plan(self, plan):
        e = plan['entregable']
        e['puerto'] = int(e.get('puerto') or 0)
        e['principal'], e['arranque'] = re.sub(r'^\./', '', sin_work(e.get('principal'))), sin_work(e.get('arranque'))
        for c in plan['criterios']:
            c['que'] = sin_id(c['que'])
        self.e['plan'] = plan
        self._numera()
        self.di('  %s: %s' % (plan['titulo'], plan['resumen'][:200]))
        # La hora la separa el planificador: «hasta las 8:00» puede ser del trabajo o del programa.
        fin, como = limite_de(str(plan.get('tiempo') or ''), self.e['inicio'])
        if not fin:                              # no lo ha copiado: si el pedido lo dice claro, vale
            fin, como = tiempo_claro(self.pedido, self.e['inicio'])
        if fin:
            self.e.update(limite=min(fin, self.e['inicio'] + 24 * 3600), obligado=como, dado=0 if como.startswith('hasta') else fin - self.e['inicio'])
            self.di('  el pedido pone tiempo («%s»): trabajo hasta las %s' % (como, time.strftime('%H:%M', time.localtime(self.e['limite']))))
        return plan

    def _retoque(self, t):
        """Con un programa ya entregado, «pon el boton mas grande» no pide un plan entero. Lo decide
        el planificador; las pruebas del encargo anterior siguen corriendo despues de cada cambio."""
        r = self.sesion('planificador', t + '\n# Ojo\n\nEl programa ya esta hecho y entregado. Miralo. Si lo que pide ahora es un cambio pequeño, entrega el plan '
                        'con `tamano: retoque` y solo los criterios de ese cambio. Si es algo grande, `tamano: programa`.\n', 'oficio')
        ps = [x for x in r['entregas'] if 'entregable' in x]
        if not ps or ps[-1].get('tamano') != 'retoque':
            return False
        plan = self._pon_plan(ps[-1])
        while len(plan['criterios']) > 5 and plan['criterios'][-1]['origen'] != 'pedido':      # lo de antes ya tiene sus pruebas
            plan['criterios'].pop()
        self.di('  es un retoque: %d criterio(s), y lo de antes tiene que seguir yendo' % len(self.criterios()))
        graba(os.path.join(ENCARGO, 'plan.json'), json.dumps(self.plan, ensure_ascii=False, indent=1))
        self.guarda()
        return True

    def _corrige(self, r, origen='oficio'):
        """Aplica al plan lo que entrega el critico. Al repasar el plan, lo que pide el usuario no se puede
        quitar. Cuando es el quien acaba de escribir (`pedido`), manda: se quita y se añade lo que diga."""
        mas = camb = quit_ = 0
        cs, manda = self.plan['criterios'], origen == 'pedido'
        for x in r['entregas']:
            if x['tipo'] != 'objecion':
                continue
            for y in x.get('cambia', []):
                for c in cs:
                    if c['id'] == y['id'] and y['que'].strip():
                        c['que'], camb = sin_id(y['que']), camb + 1
            fuera = [i for i in x.get('quita', []) if any(c['id'] == i and (manda or c['origen'] != 'pedido') for c in cs)]
            if manda or len(cs) - len(fuera) >= 4:
                cs[:] = [c for c in cs if c['id'] not in fuera]
                quit_ += len(fuera)
            for y in x.get('anade', []):
                q = sin_id(y['que'])
                if not manda and any(parecidos(q, c['que']) for c in cs):
                    continue
                cs.append({'que': q, 'origen': origen, 'porque': y.get('porque', ''), 'nuevo': manda})
                mas += 1
        self._numera()
        return mas, camb, quit_

    def _numera(self):
        letra = 'C' if len(self.e['pedidos']) == 1 else 'C%d.' % len(self.e['pedidos'])
        usados = set(self.e.get('usados', [])) | {c.get('id') for c in self.plan['criterios'] if c.get('id')}      # ni el de uno que se quito
        n = 0
        for c in self.plan['criterios']:
            while not c.get('id'):               # el id no cambia: las pruebas lo llevan
                n += 1
                if '%s%d' % (letra, n) not in usados:
                    c['id'] = '%s%d' % (letra, n)
                    usados.add(c['id'])
        self.e['usados'] = sorted(usados)

    def construye(self):
        self.di('CONSTRUYE')
        t = self.cabecera() + '\n# Pasos propuestos\n\n%s\n' % '\n'.join('%d. %s' % (i, x) for i, x in enumerate(self.plan.get('pasos', []), 1))
        hechos = [x for x in self.arbol() if x not in self.e.get('al_empezar', {}) and x not in INTERNO]
        if hechos:                               # se corto construyendo y se retoma
            t += ('\n# Ya hay trabajo hecho\n\nUna sesion anterior se corto a la mitad. Esto es lo que dejo: %s. Leelo, aprovecha lo que valga y '
                  'termina lo que falte; no empieces de cero si no hace falta.\n' % ', '.join(hechos[:30]))
        minutos = None
        if self.caben():                         # el usuario ha puesto poco tiempo: que quede para probarlo
            minutos = max(4, int(self.queda() / MIN * .45))
            t += '\n# El tiempo\n\nTienes %d minutos. Primero, algo que funcione entero; despues, lo demas. Lo que no este guardado cuando se acabe se pierde.\n' % minutos
        fin = '\nConstruyelo entero y usalo antes de terminar.'
        if self.plan.get('tamano') == 'retoque':
            fin = '\nEs un cambio pequeño en un programa que ya funciona. Cambia lo justo, comprueba que el cambio va, y termina: lo demas se vuelve a probar solo despues de ti.'
            minutos = min(minutos or 30, 30)
        r = self.sesion('constructor', t + self.lecciones() + fin, 'ensayo', 'oficio', minutos=minutos, al_acabar=self._clon)
        self.apunta('Primera version (%d min, %d llamadas). %s' % (r['segundos'] // 60, r['llamadas'], r['texto']))
        self.e['cuenta'] = r['texto'].strip()[:1800]
        self.quita_restos()
        self.copia('primera')                    # el banco mide cuanto ponen el examen y los adversarios
        if r['fin'] != 'normal':
            self.di('  la sesion se ha cortado (%s)' % r['fin'])

    def examina(self, cs):
        """Una prueba por criterio. `cs`: unos criterios, o varios grupos de ellos, una sesion por grupo y a la vez."""
        grupos = cs if cs and isinstance(cs[0], list) else [cs]
        self.di('EXAMINA: %s' % ' · '.join(', '.join(c['id'] for c in g) for g in grupos))
        antes = self.huella()
        self.copia('antes-de-examinar')
        tareas = []
        for g in grupos:
            t = self.cabecera() + '\n# Tu trabajo ahora\n\nHaz una prueba para cada uno de estos criterios: %s.\n\nFicheros del proyecto: %s\n' % (
                ', '.join(c['id'] for c in g), ', '.join(self.arbol()[:40]))
            if self.caben():
                t += '\nTienes %d minutos. Primero lo que pide el usuario. Entrega cada prueba en cuanto la tengas: la que no este entregada cuando se acabe el tiempo se pierde.\n' % max(3, self.queda() // MIN - 1)
            if len(grupos) > 1:
                t += '\nA la vez que tu, otros prueban otros criterios del mismo programa. Si al arrancarlo el puerto esta ocupado, espera unos segundos y repite.\n'
            tareas.append((('examinador', t, 'ensayo'), {'entorno': {'CAPATAZ_CRITERIOS': json.dumps([c['id'] for c in g]), 'CAPATAZ_ORIGEN': self.origen(),
                                                                    'CAPATAZ_DEL_PEDIDO': json.dumps([c['id'] for c in g if c['origen'] == 'pedido'])}}))
        rs = self._a_la_vez(tareas)
        if self.huella() != antes:
            self.limpia_examen()
        for r, cs in zip(rs, grupos):
            self._apunta_pruebas(r, cs)
        self.guarda()

    def _apunta_pruebas(self, r, cs):
        for x in r['entregas']:
            if x['tipo'] == 'imposible':
                for c in cs:
                    if c['id'] == x['criterio'] and c['origen'] != 'pedido':
                        c['sin_prueba'] = x['porque'][:300]
                        self.di('  %s no se puede comprobar: %s' % (c['id'], ' '.join(x['porque'].split())[:120]))
            if x['tipo'] != 'prueba':
                continue
            c = next((c for c in cs if c['id'] == x['criterio']), None)
            if c:
                self.e['pruebas'] = [p for p in self.e['pruebas'] if p['id'] != c['id']]
                self.e['pruebas'].append({'id': c['id'], 'titulo': c['que'], 'peso': c['origen'], 'guion': x['guion'], 'ok': x['codigo'] == 0, 'salida': x['salida'], 'intentos': 0})

    def arregla(self, malas, quejas=(), que='lo que se mide siempre'):
        malas = sorted(malas, key=lambda p: ({'pedido': 0, 'grave': 1, 'oficio': 2, 'leve': 3}.get(p.get('peso'), 2), p['intentos']))[:4]
        self.di('ARREGLA: ' + (', '.join(p['id'] for p in malas) or que))
        antes = self.huella()
        t = self.cabecera() + '\n# Lo que falla ahora\n\nEl programa ya esta hecho. Alguien lo ha usado y esto no va. Arregla la causa, no el sintoma, y no estropees lo que funciona.\n'
        for q in quejas:
            t += '\n- %s\n' % q
        for p in malas:
            t += '\n## %s%s\n\n%s\n\nAsi se comprueba (no se puede cambiar esta prueba):\n\n```\n%s\n```\n\nLo que pasa:\n\n```\n%s\n```\n' % (
                p['id'], ' · FUNCIONABA antes de tu ultimo cambio' if p.get('antes_iba') else '', p['titulo'], p['guion'].strip()[:3500], p['salida'][-1200:])
            if p.get('pista'):
                t += '\nUn tercero lo ha mirado y dice: %s\n' % p['pista']
            if p.get('historia'):
                t += '\nYa se intento esto y sigue fallando:\n%s\n' % '\n'.join('- ' + x for x in p['historia'][-3:])
            if p['intentos'] >= 4:
                t += '\nVarios arreglos pequeños no han servido. Reescribe desde cero la parte que hace esto, de otra manera.\n'
        t += '\n# Lo ultimo que se ha hecho\n\n%s\n' % '\n'.join('- ' + x for x in self.e.get('bitacora', [])[-4:])
        m = 30 if malas else 15
        if self.caben():
            m = min(m, max(4, int(self.libre() / MIN * .5)))
            t += '\nTienes %d minutos.\n' % m
        r = self.sesion('constructor', t + self.lecciones() + '\nArregla eso, comprueba que ya va, y termina. Lo demas se vuelve a probar solo.', 'ensayo', 'oficio', rol='reparador', minutos=m, al_acabar=self._clon)
        igual = self.huella() == antes
        for p in malas:
            p['intentos'] += 1
            p.setdefault('historia', []).append('no se cambio ningun fichero' if igual else r['texto'][:500])
        self.apunta('Arreglo de %s. %s' % (', '.join(p['id'] for p in malas) or que, 'No cambio nada.' if igual else r['texto']))
        self.quita_restos()

    def arbitra(self, p):
        self.di('ARBITRA: %s' % p['id'])
        antes = self.huella()
        self.copia('antes-de-examinar')
        t = self.cabecera(False) + '\n# La duda\n\nCriterio: %s\n\nGuion de la prueba:\n\n```\n%s\n```\n\nLo que sale al ejecutarlo:\n\n```\n%s\n```\n\nLo que el autor ha intentado:\n%s\n\nFicheros: %s\n' % (
            p['titulo'], p['guion'], p['salida'][-1500:], '\n'.join('- ' + x for x in p.get('historia', [])[-3:]), ', '.join(self.arbol()[:40]))
        r = self.sesion('arbitro', t, 'ensayo', entorno={'CAPATAZ_ORIGEN': self.origen()})
        if self.huella() != antes:
            self.limpia_examen()
        d = next((x for x in r['entregas'] if x['tipo'] == 'dictamen'), None)
        p['arbitrajes'] = p.get('arbitrajes', 0) + 1
        if not d:
            return
        self.di('  falla %s: %s' % ('la prueba' if d['culpable'] == 'prueba' else 'el programa', ' '.join(d['porque'].split())[:180]))
        if d['culpable'] == 'prueba' and d.get('guion'):
            p.setdefault('guiones', []).append(p['guion'])
            p.update(guion=d['guion'], intentos=0, historia=[], ok=d.get('codigo') == 0, salida=d.get('salida', ''))
        else:
            p['pista'] = (d.get('pista') or d['porque'])[:1200]
        self.apunta('Arbitraje de %s: falla %s. %s' % (p['id'], 'la prueba' if d['culpable'] == 'prueba' else 'el programa', d['porque'][:400]))

    def ataca(self, lente, vuelta, minutos=None):
        """Una revision: (fallos nuevos, como acabo)."""
        return self.ataca_varias([(lente, vuelta)], minutos)[0][1:]

    def ataca_varias(self, cuales, minutos=None):
        """Varias revisiones a la vez, una por lente: [(lente, vuelta)] -> [(lente, fallos nuevos, como acabo)]."""
        self.di('BUSCA FALLOS (%s)' % ', '.join(x[0] for x in cuales))
        antes = self.huella()
        self.copia('antes-de-examinar')
        tareas = [(('adversario', self._texto_ataque(lente, vuelta, minutos, len(cuales)), 'ensayo'), {'entorno': {'CAPATAZ_ORIGEN': self.origen()}, 'minutos': minutos}) for lente, vuelta in cuales]
        rs = self._a_la_vez(tareas)
        if self.huella() != antes:
            self.limpia_examen()
        return [(lente,) + self._apunta_fallos(r, lente) for (lente, _), r in zip(cuales, rs)]

    def _texto_ataque(self, lente, vuelta, minutos, cuantas=1):
        ya = [p['titulo'] for p in self.e['pruebas'] if p['id'].startswith('F')]
        t = self.cabecera() + '\n# Tu trabajo ahora\n\n%s\n\nLos criterios de arriba ya tienen cada uno su prueba y las pasan. No los repitas: busca lo que esas pruebas no miran.\n\nFicheros del proyecto: %s\n' % (LENTES[lente], ', '.join(self.arbol()[:40]))
        if lente == 'cambio' and self.version(self.e.get('como_estaba', '')):
            # Una copia nueva cada vez: si el adversario usa el programa de antes, lo que guarde queda ahi, no en la copia
            # con la que se devuelven los datos del usuario.
            shutil.rmtree('/tmp/antes-del-cambio', ignore_errors=True)
            copias.copia_arbol(self.version(self.e['como_estaba']), '/tmp/antes-del-cambio', NO_VERSION)
            t += '\nEl programa como estaba antes del cambio esta copiado en /tmp/antes-del-cambio, por si quieres compararlo. Usalo ahi.\n'
        if ya:
            t += '\nEsto ya se encontro y se arreglo o se esta arreglando. No lo repitas, busca otras cosas:\n%s\n' % '\n'.join('- ' + x for x in ya[-25:])
        t += '\nTienes %d minutos. Demuestra cada fallo en cuanto lo veas, no al final: lo que no este demostrado cuando se acabe el tiempo se pierde.\n' % (minutos or PAPELES['adversario'][3])
        if vuelta > 1:
            t += '\nEs la vuelta %d: lo facil ya lo han encontrado otros. Ve a lo que nadie ha mirado.\n' % vuelta
        if cuantas > 1:
            t += '\nA la vez que tu, otros buscan fallos del mismo programa por otro lado. Si al arrancarlo el puerto esta ocupado, espera unos segundos y repite.\n'
        return t + self.lecciones()

    def _apunta_fallos(self, r, lente):
        nuevos = []
        for x in r['entregas']:
            if x['tipo'] != 'fallo' or len(nuevos) >= 6:
                continue
            p = {'id': 'F%d' % (1 + sum(1 for q in self.e['pruebas'] if q['id'].startswith('F'))), 'titulo': x['titulo'], 'peso': x['gravedad'],
                 'guion': x['guion'], 'ok': False, 'salida': x['salida'], 'intentos': 0, 'lente': lente}
            if self.pasa(p):                          # al repetirlo no falla: no era un fallo
                continue
            self.e['pruebas'].append(p)
            nuevos.append(p)
            self.di('  %s %s: %s' % (p['id'], p['peso'], p['titulo'][:130]))
        if not nuevos:
            self.di('  %s: no encuentra nada' % lente if r['fin'] in ('normal', 'tiempo') else '  %s: esa revision se ha cortado (%s), no cuenta' % (lente, r['fin']))
        self.guarda()
        return nuevos, r['fin']

    # ------------------------------------------------------------ el bucle
    def acabado(self):
        """Se deja sitio para la ultima pasada: el parte sale a su hora, no despues."""
        return self.libre() <= 0 and not self._prorroga()

    def _prorroga(self):
        """«Dedicale 20 minutos», y a los 22 entrego un conversor que no convertia, sin una sola prueba hecha. Si lo que pide
        el usuario falla o esta sin comprobar, se toma un rato mas, hasta la mitad de lo que dio. Con una hora del reloj, no."""
        dado = self.e.get('dado', 0)
        ps = {p['id']: p for p in self.pruebas}
        mal = [c for c in self.criterios() if c['origen'] == 'pedido' and not c.get('sin_prueba') and not (ps.get(c['id']) or {}).get('ok') and not (ps.get(c['id']) or {}).get('imposible')]
        mas = min(7 * MIN, max(10 * MIN, dado / 2) - self.e.get('prorroga', 0))
        if not dado or dado > 100 * MIN or not mal or not self.e.get('construido') or mas < MIN:
            return False
        self.e['prorroga'] = self.e.get('prorroga', 0) + mas
        self.e['limite'] = time.time() + mas + max(min(4 * MIN, dado / 10), 2 * self.e.get('dura', 0) + MIN)
        self.di('  es la hora, y %s: sigo %d min mas' % ('lo que pidio esta sin comprobar' if not ps else 'algo de lo que pidio no esta bien', mas // MIN))
        self.guarda()
        return True

    def libre(self):
        """Segundos de trabajo que quedan, quitando la ultima pasada."""
        total = self.e['limite'] - self.e['inicio']
        return self.queda() - max(min(4 * MIN, total / 10), 2 * self.e.get('dura', 0) + MIN)

    def lentes(self):
        if self.plan.get('tamano') == 'retoque':
            return ['cambio']
        tipo = (self.plan.get('entregable') or {}).get('tipo')
        ls = POR_TIPO.get(tipo, ['uso', 'raro', 'vista', 'fiel', 'codigo'])
        return ls if 'hondo' in ls or not DE_DATOS.search(self.pedido.lower()) else ['fiel', 'hondo'] + [x for x in ls if x != 'fiel']

    def miradas(self):
        """Cuantas veces se ha completado cada revision."""
        return self.e.setdefault('miradas', {x: 1 for x in self.lentes()[:self.e.get('lente', 0)]})

    def sin_oir(self):
        """Lo que el usuario ha escrito y todavia no ha entrado en el plan."""
        return lee(os.path.join(ENCARGO, 'notas.md')).strip()[len(self.e.get('notas_vistas', '')):].strip()

    def oye(self):
        """Lo que el usuario escribe mientras se trabaja entra como criterio, no solo como aviso."""
        notas, nuevas = lee(os.path.join(ENCARGO, 'notas.md')).strip(), self.sin_oir()
        if not nuevas:
            return
        self.di('EL USUARIO AÑADE: ' + ' '.join(nuevas.split())[:200])
        fs = [p for p in self.pruebas if p['id'].startswith('F')]
        t = self.cabecera() + ('\n# Tu trabajo ahora\n\nEl usuario acaba de añadir esto:\n\n%s\n\nEscribe solo los criterios nuevos que hacen falta para cumplirlo. Si cambia algo que ya '
                               'estaba en el plan, escribelo como queda. Si pide quitar algo, pon su criterio en `quita` y añade uno que diga que ya no esta. Si no pide nada, deja las listas vacias.\n' % nuevas)
        if fs:
            t += '\nTambien se comprueba que estos fallos no vuelvan. Si con lo que pide ahora alguno ya no tiene sentido, ponlo en `quita`:\n%s\n' % '\n'.join('- %s: %s' % (p['id'], p['titulo']) for p in fs)
        r = self.sesion('critico', t)
        if not any(x['tipo'] == 'objecion' for x in r['entregas']):
            r = self.sesion('critico', t + '\nEntregalo con la herramienta `objecion`.')
        antes = {c['id']: c['que'] for c in self.criterios()}
        if any(x['tipo'] == 'objecion' for x in r['entregas']):
            self._corrige(r, 'pedido')
        else:                                    # nadie lo ha traducido: lo que ha escrito es el criterio
            self.plan['criterios'].append({'que': 'El usuario ha pedido despues, y se cumple: ' + ' '.join(nuevas.split())[:600], 'origen': 'pedido', 'nuevo': True})
            self._numera()
        ahora = {c['id']: c['que'] for c in self.criterios()}
        caen = {i for i, q in antes.items() if ahora.get(i) != q} | {i for x in r['entregas'] for i in x.get('quita', []) if i.startswith('F')}
        nuevos = [c for c in self.criterios() if c.pop('nuevo', None)]
        if caen or nuevos:
            self.e['pruebas'] = [p for p in self.e['pruebas'] if p['id'] not in caen]      # comprobaban lo de antes
            self.e.pop('mejor', None)            # la mejor version de antes no tiene esto
        else:
            self.di('  no cambia lo que hay que cumplir')
        self.e['notas_vistas'] = notas
        graba(os.path.join(ENCARGO, 'plan.json'), json.dumps(self.plan, ensure_ascii=False, indent=1))
        self.guarda()
        cambian = [c for c in self.criterios() if c['id'] in caen and c not in nuevos]
        if nuevos or cambian:
            self.arregla([], ['El usuario acaba de pedir esto, y todavia no esta: ' + c['que'] for c in nuevos + cambian], 'lo que acabas de pedir')

    def _veces(self, queja, mas=0):
        """Sesiones gastadas en esa queja. A la tercera se deja: puede ser falsa, y sale en el parte."""
        k, d = re.sub(r'\d+', '#', ' '.join(queja.split()))[:90], self.e.setdefault('quejas_vistas', {})
        d[k] = d.get(k, 0) + mas
        return d[k]

    def _se_tuerce(self, malas):
        """Con tres arreglos seguidos por debajo de la mejor version, se vuelve a ella y se sigue desde ahi. Sin
        esto, un arreglo que lo rompia todo se llevaba ocho sesiones intentando componer la version rota."""
        m = self.e.get('mejor') or {}
        self.e['peor'] = self.e.get('peor', 0) + 1 if m and self._puntos(malas) < m['puntos'] else 0
        if self.e['peor'] < 3:
            return False
        self.e['peor'] = 0
        self.di('  los tres ultimos arreglos son peores que la version de las %s: vuelvo a ella' % m['cuando'])
        self.vuelve_a('mejor')
        for p in self.pruebas:
            if p['id'] in m['malas']:
                p.setdefault('historia', []).append('Los arreglos de despues de las %s rompieron cosas que funcionaban, y se ha vuelto a la version de esa hora. Prueba de otra manera.' % m['cuando'])
            else:
                p.update(intentos=0, historia=[])
        self.guarda()
        return True

    def pon_bien(self):
        """Arregla hasta que todo pase, o hasta que lo que queda no salga."""
        while not self.acabado():
            self.oye()
            q = [x for x in self.fija() if self._veces(x) < 3]
            if q:
                for x in q[:6]:
                    self._veces(x, 1)
                    self.di('  no pasa: ' + ' '.join(x.split())[:170])
                self.arregla([], q[:6])
                continue
            con = {p['id'] for p in self.e.setdefault('pruebas', [])}
            sin = [c for c in self.criterios() if c['id'] not in con and c.get('veces', 0) < 3 and not c.get('sin_prueba')]
            if sin:
                grupos = self._reparte(sin)
                for c in (c for g in grupos for c in g):
                    c['veces'] = c.get('veces', 0) + 1
                self.examina(grupos)
                continue
            todas = self.pasa_todas()
            if self._se_tuerce(todas):
                continue
            malas = [p for p in todas if not p.get('imposible')]
            if not malas:
                if self._que_se_vea():
                    continue
                return True
            for p in malas:
                # La prueba de un adversario nadie la ha visto pasar: si no sale a la primera, se mira antes.
                if p['intentos'] >= (1 if p['id'].startswith('F') else 2) and p.get('arbitrajes', 0) < 1 or p['intentos'] >= 5 and p.get('arbitrajes', 0) < 2:
                    self.arbitra(p)
                if p['intentos'] >= 7:
                    p['imposible'] = True
                    self.di('  %s no sale despues de %d intentos: lo dejo y sigo con lo demas' % (p['id'], p['intentos']))
            malas = [p for p in malas if not p['ok'] and not p.get('imposible')]
            if malas:
                self.arregla(malas)
        return False

    def obra(self):
        if not self.plan:
            self.planifica()
        if not self.e.get('construido'):
            self.construye()
            self.e['construido'] = True
            self.guarda()
        self.originales = self.e.get('originales', {})
        lentes, retoque = self.lentes(), self.plan.get('tamano') == 'retoque'
        hechas, cortes = self.miradas(), self.e.setdefault('cortes', {})
        self.e.setdefault('limpias', 0)
        while not self.acabado():
            if not self.pon_bien():
                break
            # Termina cuando han pasado todos los adversarios y los dos ultimos no ven nada grave.
            # Con una hora puesta en el pedido, sigue buscando hasta esa hora.
            valen = [x for x in lentes if cortes.get(x, 0) < 2]      # a la que se corta dos veces no se le da una tercera
            # Un cambio pequeño lleva una revision, y otra si la primera encuentra algo grave.
            if not valen or retoque and hechas.get('cambio', 0) >= 2 or all(hechas.get(x) for x in valen) and self.e['limpias'] >= (1 if retoque else 2) and (retoque or not self.e.get('obligado')):
                break
            # La mitad de lo que queda es para buscar y la otra para arreglar: una vez un adversario
            # encontro cinco fallos dos minutos antes de la hora y salieron en el parte sin arreglar.
            minutos = min(PAPELES['adversario'][3], int(self.libre() / MIN / 2))
            if minutos < (4 if self.e.get('obligado') else 7):
                self.di('  no queda tiempo para buscar mas y arreglarlo')
                break
            cuales = sorted(valen, key=lambda x: (hechas.get(x, 0), lentes.index(x)))[:1 if retoque else self.paralelo()]
            for cual, n, fin in self.ataca_varias([(x, 1 + hechas.get(x, 0)) for x in cuales], minutos):
                if fin in ('normal', 'tiempo') or n:
                    hechas[cual] = hechas.get(cual, 0) + 1
                    self.e['limpias'] = 0 if any(p['peso'] == 'grave' for p in n) else self.e['limpias'] + 1
                else:
                    cortes[cual] = cortes.get(cual, 0) + 1
            self.guarda()
        self.cierra()

    def cierra(self):
        """La ultima comprobacion manda. Si la mejor version fue otra, se entrega esa."""
        self.di('CIERRA: ultima pasada sobre una copia limpia')
        self.quita_restos()
        malas = self.pasa_todas() if self.pruebas else []
        m = self.e.get('mejor') or {}
        if m and self._puntos(malas) < m['puntos']:
            self.di('  la version de las %s era mejor: vuelvo a ella' % m['cuando'])
            self.vuelve_a('mejor')
            malas = self.pasa_todas()
        v = self.vistas()
        self.e['vistas_al_entregar'] = sorted({*self.e.get('vistas_viejas', []), *(k for k, _, _ in v)})
        q = self.fija()
        self.entrega(malas, q + [t for _, t, _ in v])

    def quedan(self):
        """Lo que no esta acabado. Sin nada de esto, el encargo esta completo."""
        con, h = {p['id'] for p in self.pruebas}, self.miradas()
        return {'fallos': [p for p in self.e.get('pruebas', []) if not p.get('ok')],          # tambien los de un encargo anterior
                'sin': [c for c in self.criterios() if c['id'] not in con and not c.get('sin_prueba')],
                'mirar': [x for x in self.lentes() if not h.get(x)], 'quejas': self.e.get('quejas', []), 'nota': self.sin_oir()}

    def veredicto(self, malas, quejas, sin):
        """La primera linea del parte. Sale de las pruebas y de su peso, no de lo que cuente el modelo."""
        duras = [x for x in quejas if not BLANDA.search(x)]
        if not self.pruebas and not duras:
            return 'Está escrito y arranca, pero sin comprobar: no ha dado tiempo.'
        if duras or any(p.get('peso') in ('pedido', 'grave') for p in malas):
            return 'No todo funciona: lo que falla está abajo.'
        n = sum(c['origen'] == 'pedido' for c in sin)
        if n:
            return 'Lo que se ha comprobado funciona, pero %s sin comprobar.' % ('falta una cosa de las que pediste' if n == 1 else 'faltan %d cosas de las que pediste' % n)
        n = sum(p.get('peso') == 'oficio' for p in malas)
        if n:
            return 'Hace lo que pediste, pero %s bien, abajo.' % ('falla una cosa que debería ir' if n == 1 else 'fallan %d cosas que deberían ir' % n)
        n = len(malas) + len(quejas)
        if n:
            return 'Hace lo que pediste. %s por arreglar, abajo.' % ('Queda un detalle' if n == 1 else 'Quedan %d detalles' % n)
        return 'Todo lo que se ha comprobado funciona.'

    def entrega(self, malas, quejas):
        """El parte: primero si vale, despues como se abre y lo que falla. Corto: lo lee una persona."""
        e, ps = self.plan['entregable'], self.pruebas
        self.e['quejas'] = list(quejas)
        ids, q = {p['id'] for p in malas}, self.quedan()
        sin = [c for c in self.criterios() if c['id'] not in {p['id'] for p in ps}]
        fs, falta, nota = [p for p in ps if p['id'].startswith('F')], q['mirar'], q['nota']
        viejas = [p for p in self.e['pruebas'] if p.get('retirada') and not p.get('ok')]
        orden = {'pedido': 0, 'grave': 1, 'oficio': 2, 'leve': 3}
        malas = sorted(malas, key=lambda p: orden.get(p.get('peso'), 2))
        v = self.veredicto(malas, quejas, sin)
        L = ['# ' + self.plan['titulo'], '', '**%s**' % v, '', self.plan['resumen'], '']
        if e.get('puerto') or str(e['principal']).endswith(('.html', '.htm')):
            L += ['- Para abrirlo: el icono «Abrir %s» de esta carpeta.' % self.plan['titulo']]
        L += ['- Fichero principal: `%s`%s' % (e['principal'], ' · arranca con `%s`' % e['arranque'] if e.get('arranque') else ''),
              '- Trabajo: %s%s. %d comprobaciones usando el programa, %d bien.' % (self._dura(), ', más de lo que dijiste: a esa hora no estaba bien o faltaba comprobarlo' if self.e.get('prorroga') else '', len(ps), len(ps) - len(malas))]
        if fs:
            L += ['- Otros han buscado fallos: encontraron %d y hay %d arreglados.' % (len(fs), len([p for p in fs if p['id'] not in ids]))]
        if malas or quejas or sin or falta or nota or viejas:
            L += ['', '## Lo que queda', '']
            L += ['- Lo último que pediste no ha entrado: ' + corto(nota.lstrip('- '), 260)] if nota else []
            L += ['- ' + con_tildes(corto(x, 260)) for x in quejas]
            for p in malas:
                L += ['- %s%s' % (corto(p['titulo'], 200), '' if p['id'].startswith('F') else ' **No se cumple:** ' + motivo(p))]
            L += ['- De un encargo anterior, sin arreglar: ' + corto(p['titulo'], 200) for p in viejas[:8]]
            L += ['- Sin comprobar: %s%s' % (corto(c['que'], 130), ' Motivo: ' + corto(c['sin_prueba']) if c.get('sin_prueba') else '') for c in sin[:6]]
            L += ['- Y %d cosas más sin comprobar.' % (len(sin) - 6)] if len(sin) > 6 else []
            L += ['- No se ha podido terminar esto: %s.' % ', '.join(QUE_MIRA[x] for x in falta)] if falta else []
            L += ['', '`/retoma` sigue con esto.'] if any(q.values()) else []
        L += self._lo_suyo()
        if self.e.get('cuenta'):
            L += ['', '## Lo que cuenta quien lo construyó', '', self.e['cuenta']]
        for que, cuales in (('Comprobado usando el programa', [p for p in ps if not p['id'].startswith('F')]), ('Fallos que se encontraron y ya no están', fs)):
            bien = ['- ' + corto(p['titulo']) for p in cuales if p['id'] not in ids]
            L += ['', '## ' + que, ''] + bien if bien else []
        graba(os.path.join(TRABAJO, 'ENTREGA.md'), '\n'.join(L) + '\n')
        mem = lee(os.path.join(TRABAJO, 'MEMORIA.md'))
        if '<!-- capataz -->' not in mem:
            mem = ('# Memoria del proyecto\n<!-- capataz -->\nLa escribe el capataz con lo que ha medido. Puedes corregirla o borrarla.\n' + ('\n## Notas de antes, sin comprobar\n\n' + mem if mem.strip() else ''))
        mem += '\n## %s · %s\n\n- Pedido: %s\n- Se usa: `%s` %s\n- Estado medido: %d de %d pruebas bien.%s\n- Ficheros: %s\n' % (
            time.strftime('%d-%m-%Y %H:%M'), self.plan['titulo'], ' '.join(self.pedido.split())[:400], e['principal'], '(`%s`)' % e['arranque'] if e.get('arranque') else '',
            len(ps) - len(malas), len(ps), ''.join('\n  - Falla: %s' % corto(p['titulo'], 220) for p in (malas + viejas)[:12]), ', '.join(self.arbol()[:25]))
        graba(os.path.join(TRABAJO, 'MEMORIA.md'), mem)
        codigo = ' '.join(lee(os.path.join(TRABAJO, r)) for r in self.arbol() if r.endswith(('.py', '.js', '.ts', '.html')) and self._pesa(r) < 400000)
        fin = dict(e, titulo=self.plan['titulo'], usa_motor=bool(re.search(r'\bMOTOR\b', codigo)), bien=len(ps) - len(malas), total=len(ps), veredicto=v.split(':')[0].replace(', abajo', '').rstrip('.'), cuando=time.strftime('%Y-%m-%d %H:%M'))
        graba(os.path.join(ENCARGO, 'entrega.json'), json.dumps(fin, ensure_ascii=False, indent=1))
        self.e.setdefault('entregables', []).append(fin)
        self.e.update(terminado=True, completo=not any(q.values()), fin=time.time(), producto=[r for r in self.arbol() if r not in self.e.get('datos', [])])
        self.guarda()
        self.ya_no()                             # lo que queda son las lecciones: ya se puede abrir
        self.di('ENTREGADO: %s · %s · %d de %d pruebas bien · %s' % (self.plan['titulo'], fin['veredicto'], len(ps) - len(malas), len(ps), self._dura()))
        self.aprende()

    def _lo_suyo(self):
        """Que ha pasado con los ficheros que ya estaban. La copia de antes se queda, y aqui se dice donde."""
        ini, n = self.e.get('al_empezar', {}), self.e.get('copia_inicial')
        if not n or not ini:
            return []
        ahora, prod = self.foto(), set(self.e.get('producto') or [])
        fuera = [r for r in ini if r not in INTERNO and r not in ahora and not r.endswith('.lnk')]
        otros = [r for r in ini if r not in INTERNO and r in ahora and r not in prod and ahora[r] != ini[r] and r in self.hechos()]
        if not fuera and not otros and not self.e.get('sin_copia'):
            return []
        L = ['', '## Tus ficheros de antes', '']
        L += ['- Ya no están: %s%s.' % (', '.join(fuera[:12]), ' y %d más' % (len(fuera) - 12) if len(fuera) > 12 else '')] if fuera else []
        L += ['- Han cambiado: %s%s.' % (', '.join(otros[:12]), ' y %d más' % (len(otros) - 12) if len(otros) > 12 else '')] if otros else []
        L += ['- Como estaban al empezar: `%s`.' % '\\'.join((os.environ.get('CAJA_ENCARGO') or ENCARGO, 'versiones', n))]
        L += ['- De estos no hay copia, por su tamaño: %s.' % ', '.join(self.e['sin_copia'][:8])] if self.e.get('sin_copia') else []
        return L

    def _dura(self):
        s = int(time.time() - self.e['inicio'])
        return '%d h %02d min' % (s // 3600, s % 3600 // 60) if s >= 3600 else '%d min' % max(1, s // 60)

    def aprende(self):
        """De lo que fallo aqui, lo que vale para el siguiente encargo."""
        fs = [p for p in self.e['pruebas'] if p.get('intentos') or p['id'].startswith('F')]
        if not fs:
            return
        t = '# Lo que fallo\n\n%s\n\n# Como se arreglo\n\n%s\n\n# Las lecciones que ya hay\n\n%s\n' % (
            '\n'.join('- %s' % p['titulo'] for p in fs[:20]), '\n'.join('- ' + x for x in self.e.get('bitacora', [])[-10:]), lee(LECCIONES)[-5000:] or '(ninguna)')
        try:
            self.e['limite'] = max(self.e['limite'], time.time() + 8 * MIN)
            r = self.sesion('cronista', t)
        except RuntimeError:
            return
        L = [' '.join(x.split()) for y in r['entregas'] if y['tipo'] == 'leccion' for x in y['lecciones']][:3]
        ya = lee(LECCIONES)
        L = [x for x in L if 30 < len(x) < 400 and x[:60] not in ya]
        if L:
            graba(LECCIONES, (ya.rstrip() + '\n' if ya.strip() else '# Lecciones de los encargos\n\n') + '\n'.join('- ' + x for x in L) + '\n')
            self.di('  apunto %d leccion(es) para los siguientes encargos' % len(L))
        self.guarda()

    # ------------------------------------------------------------ entrar
    def nuevo(self, pedido):
        """Un pedido nuevo. Si ya habia un proyecto, es un cambio: lo de antes sigue teniendo que ir."""
        viejo, pedido, notas = self.e, pedido.strip(), os.path.join(ENCARGO, 'notas.md')
        pedidos = list(viejo.get('pedidos', []))
        if pedidos and not viejo.get('terminado'):   # paro uno a medias y escribe: lo que no se hizo no se da por hecho
            if pedidos[-1] == pedido and viejo.get('plan'):
                return self.sigue()
            if pedidos[-1] == pedido or LO_DEJA.search(pedido.lower()):
                pedidos.pop()
            elif viejo.get('plan') and not DE_NUEVO.search(pedido.lower()):
                with open(notas, 'a', encoding='utf-8') as f:
                    f.write('- %s\n' % ' '.join(pedido.split()))
                return self.sigue()
            else:
                pedido = pedidos.pop() + '\n\n' + pedido
        # Lo que fallaba al entregar solo vuelve si el usuario habla de ello: «pon el boton mas grande» no espera a
        # eso. Pero no se olvida: queda apartado y el parte lo dice.
        resto = re.search(r'\b(lo que (queda|falta|falla|no )|pendiente|fallos?\b|detalles?\b|errores?\b|todo lo demas)', pedido.lower())
        pruebas = viejo.get('pruebas', [])
        for p in pruebas:
            p.pop('retirada', None)
            if not p.get('ok') and not resto:
                p['retirada'] = True
        self._de_cero(pruebas)
        n = len(pedidos) + 1
        self.e = {'pedidos': pedidos + [pedido], 'pruebas': pruebas, 'entregables': viejo.get('entregables', []), 'sesiones': viejo.get('sesiones', 0), 'tokens': viejo.get('tokens', 0),
                  'inicio': time.time(), 'limite': time.time() + self.tope, 'obligado': '', 'producto': viejo.get('producto'), 'vistas_viejas': viejo.get('vistas_al_entregar', [])}
        self._al_empezar('como-estaba-%d' % n)
        if os.path.exists(notas):                  # las del encargo anterior
            os.replace(notas, os.path.join(ENCARGO, 'notas-%d-%s.md' % (n, time.strftime('%m%d%H%M%S'))))
        self._en_marcha()
        self.guarda()
        self.di('ENCARGO: ' + ' '.join(pedido.split())[:200])

    def _al_empezar(self, nombre):
        """Como esta la carpeta antes de tocar nada: las huellas, una copia, y que son datos del usuario."""
        self.e['al_empezar'] = self.foto()
        self.e['datos'] = self._busca_datos(self.e.get('producto')) if self.e.get('entregables') else []
        self.e['como_estaba'] = nombre if self.e['al_empezar'] else ''
        if self.e['al_empezar']:
            self.e['sin_copia'] = self.copia(nombre, todo=True)
            self.e.setdefault('copia_inicial', nombre)
            if self.e['sin_copia']:
                self.di('  de estos no cabe una copia: ' + ', '.join(self.e['sin_copia'][:5]))

    @staticmethod
    def _de_cero(ps):
        """Otra oportunidad entera: tambien para lo que se dejo por imposible."""
        for p in ps:
            p.update(intentos=0, arbitrajes=0)
            p.pop('imposible', None)

    def reabre(self):
        """Un encargo entregado con algo sin acabar se puede seguir. Entre tanto, el usuario lo ha usado."""
        q = self.quedan()
        if not any(q.values()):
            return False
        self._de_cero(q['fallos'])
        for p in q['fallos']:
            p.pop('retirada', None)
        hecho = self.e.get('fin', time.time()) - self.e['inicio']
        self.e.update(terminado=False, inicio=time.time() - hecho, limite=time.time() + self.tope / 2, limpias=0, obligado='', dado=0, prorroga=0, cortes={}, quejas_vistas={})
        ini, hechos = self.e.get('al_empezar', {}), self.e.get('hechos', [])
        self._al_empezar('como-estaba-%d-%s' % (len(self.e['pedidos']), time.strftime('%m%d%H%M')))
        # Sigue siendo el mismo encargo: lo suyo de ahora son los datos; el programa es obra del agente.
        self.e['al_empezar'] = {**ini, **{r: self.e['al_empezar'][r] for r in self.e['datos']}}
        self.e['hechos'] = hechos
        self._en_marcha('lo que quedaba por arreglar o revisar')
        self.guarda()
        self.di('REABRO: quedan ' + ', '.join('%d %s' % (len(q[k]), n) for k, n in (('fallos', 'fallos'), ('sin', 'cosas sin comprobar'), ('mirar', 'revisiones'), ('quejas', 'quejas')) if q[k]) + (' y lo que has añadido' if q['nota'] else ''))
        return True

    def sigue(self):
        """Donde iba. La pausa no cuenta: ni como trabajo, ni contra el tiempo que puso el usuario."""
        ahora = time.time()
        try:
            visto = self.e.get('visto') or os.path.getmtime(self.f_estado)
        except OSError:
            visto = ahora
        pausa = max(0, ahora - visto)
        self.e['inicio'] += pausa
        if str(self.e.get('obligado', '')).startswith('hasta'):     # una hora del reloj no se mueve
            if self.e['limite'] < ahora + 10 * MIN:
                self.e.update(limite=ahora + self.tope / 2, obligado='')
        else:
            self.e['limite'] += pausa
            self.e['limite'] = max(self.e['limite'], ahora + (5 * MIN if self.e.get('obligado') else min(self.tope, 60 * MIN)))
        if self.e.get('foto_sesion'):              # se corto construyendo: lo que cambio desde entonces es suyo
            self._hecho(self.e['foto_sesion'], None)
        self.guarda()
        self.di('SIGO donde iba')

    def _dormido(self, s):
        """El equipo ha estado suspendido `s` segundos: no cuentan como trabajo ni contra el tiempo del encargo. Sin esto, al
        abrir el portatil por la mañana el plazo habia pasado y se entregaba a medias."""
        self.e['inicio'] = self.e.get('inicio', time.time()) + s
        if not str(self.e.get('obligado', '')).startswith('hasta'):      # una hora del reloj no se mueve
            self.e['limite'] = self.e.get('limite', time.time()) + s
        self.di('  el equipo ha estado suspendido %d min: no cuentan' % (s // 60))

    def _late(self):
        """Mientras trabaja, deja la hora en `trabajando`: el icono del programa la mira antes de abrirlo. Y mira si el reloj
        ha dado un salto: el monotonico no corre con el equipo suspendido."""
        while True:
            try:
                self.ses.ahora()
            except Exception:                                  # noqa: BLE001 - este hilo no puede morir: sin el, cualquier espera larga pareceria sueño
                pass
            if not self.e.get('terminado'):
                try:
                    with open(os.path.join(ENCARGO, 'trabajando'), 'w') as f:
                        f.write(str(int(time.time())))
                except OSError:
                    pass
            time.sleep(20)

    @staticmethod
    def ya_no():
        try:
            os.remove(os.path.join(ENCARGO, 'trabajando'))
        except OSError:
            pass

    def corre(self):
        self.ses.prepara()
        self.testigo = testigo.Testigo(TRABAJO, NO_VERSION)
        threading.Thread(target=self._late, daemon=True).start()
        vistos = {}
        while True:
            try:
                self.obra()
                if self.sin_oir() and self.reabre():       # lo ha escrito mientras se apuntaban las lecciones
                    continue
                return 0
            except RuntimeError as x:
                self.di('PARADO: %s' % x)
                self.guarda()
                return 2
            except Exception as x:                                     # noqa: BLE001
                # Un error mio no puede llevarse por delante horas de trabajo: queda escrito y se
                # sigue desde el estado guardado. Si se repite en el mismo sitio, se entrega lo que hay.
                import traceback
                t = traceback.format_exc()
                with open(os.path.join(ENCARGO, 'error.txt'), 'a', encoding='utf-8') as f:
                    f.write(time.strftime('%H:%M\n') + t + '\n')
                donde = re.findall(r'line (\d+), in (\w+)', t)[-1:]
                vistos[str(donde)] = vistos.get(str(donde), 0) + 1
                self.di('  error del capataz en %s: %s: %s' % (donde, type(x).__name__, ' '.join(str(x).split())[:160]))
                self.guarda()
                if vistos[str(donde)] < 3 and sum(vistos.values()) < 8:
                    time.sleep(3)
                    continue
                self.di('PARADO por un error del capataz que se repite')
                if self.plan and self.arbol():
                    try:
                        self.entrega([p for p in self.pruebas if not p.get('ok')], ['el trabajo se paro antes de acabar por un error del capataz'])
                    except Exception:                                  # noqa: BLE001
                        pass
                return 3


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--pedido-de', help='fichero con el pedido')
    a.add_argument('--sigue', action='store_true', help='retoma el encargo que quedo a medias, o lo que quedo por arreglar')
    a.add_argument('--tope', type=int, default=5 * 3600, help='segundos como mucho, si el pedido no pone tiempo')
    o = a.parse_args()
    c = Capataz(o.tope)
    if o.pedido_de:
        c.nuevo(lee(o.pedido_de))
    elif not o.sigue or not c.e.get('pedidos'):
        raise SystemExit('No hay ningun encargo a medias.')
    elif not c.e.get('terminado'):
        c.sigue()
    elif not c.reabre():
        raise SystemExit('El ultimo encargo se entrego entero: no queda nada por seguir.')
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        fin = c.corre()
    finally:
        c.ya_no()
    raise SystemExit(fin)


if __name__ == '__main__':
    main()
