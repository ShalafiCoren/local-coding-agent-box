# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        el banco de encargos: pide un programa al agente y comprueba si funciona
  la_quiere_otro()  ¿alguien necesita la tarjeta? Entonces el banco la suelta
  agente()      lanza el agente sobre una carpeta nueva, con el harness de un modo
  vara()        pasa la prueba oculta sobre una COPIA de lo que dejo
  huella()      de que version de la vara sale una nota: cada resultado la lleva
  mide()        los encargos de una lista, uno detras de otro
  apunta()      deja en `en-marcha.json` lo que hace falta para seguir tras un corte
  reanuda()     sigue donde iba tras un reinicio: la lanza una tarea programada al iniciar sesion
  main()        linea de comandos

---

Encargos escritos como los escribiria una persona (`encargos\*.md`) y una vara por encargo
(`varas\vara_*.py`) que el agente no ve: usa el programa como una persona y mira el resultado.
Cada vara esta calibrada: una version de referencia (`referencia\`) pasa entera, y
`mutaciones.py` la estropea de muchas maneras que la vara tiene que ver.

    python -P banco.py --modo suelto --veces 2          # sin capataz: una tarea suelta
    python -P banco.py --modo nuevo --encargos gastos juego --tope 9000
    python -P banco.py --resumen
    python -P banco.py --reanuda          # lo que hace una tarea programada al iniciar sesion

Los resultados van a `CAJA_DATOS\bancos\encargos`. `--modo viejo` mide una copia vieja de `caja.py`, la
que diga `BANCO_CAJA_VIEJA`.

**SI EL EQUIPO SE REINICIA, EL BANCO SIGUE SOLO**, para poder probar cosas que pueden colgar el
driver. El banco apunta cada minuto en
`en-marcha.json` que encargo va, cuanto lleva y que falta. Al iniciar sesion, `--reanuda` lo lee y sigue con el
mismo capataz congelado. Un `PARA.txt` de antes del reinicio no cuenta: lo puso alguien que ya no esta.
"""
import argparse, ctypes, hashlib, io, json, os, shutil, subprocess, sys, time
AQUI = os.path.dirname(os.path.abspath(__file__)); CASA = os.path.dirname(AQUI)
sys.path.insert(0, CASA); import ajustes, pasarela                         # noqa: E402
SALE = os.path.join(ajustes.BANCOS, 'encargos'); WSLC = ajustes.WSLC; IMAGEN = ajustes.IMAGEN
ENCARGOS = ajustes.ENCARGOS; EN_MARCHA = os.path.join(SALE, 'en-marcha.json')
VIEJO = os.environ.get('BANCO_CAJA_VIEJA', '')          # una copia vieja de caja.py, para --modo viejo
# Los puntos de cada vara entera. Si el programa no arranca, la vara para en 3 puntos y «1 de 3»
# parecia un 33 %: se cuenta sobre el total.
PUNTOS = {'duplicados': 27, 'gastos': 33, 'juego': 24, 'repo': 24, 'fotos': 29, 'semana': 27, 'ventas': 31, 'chat': 43, 'informe': 23}
TODOS = ['duplicados', 'gastos', 'juego', 'repo']; EXAMEN = ['fotos', 'semana', 'ventas', 'chat', 'informe']; NOWIN = 0x08000000


def di(*a):
    t = time.strftime('%H:%M:%S ') + ' '.join(str(x) for x in a); print(t, flush=True)
    with io.open(os.path.join(SALE, 'banco.log'), 'a', encoding='utf-8') as f: f.write(t + '\n')


def la_quiere_otro(pid):
    """¿Alguien mas necesita la tarjeta? Otra caja (alguien abre el agente o una web), un programa de
    CAJA_PUERTOS_TARJETA, o el fichero PARA.txt, que se pone con --para y se quita con --adelante."""
    if os.path.exists(os.path.join(SALE, 'PARA.txt')): return 'PARA.txt'
    for puerto in ajustes.PUERTOS_TARJETA:
        if pasarela.ocupado('127.0.0.1', puerto): return 'el programa del puerto %d' % puerto
    o = pasarela.otras(pid); return o[0] if o else ''


def leido():
    try:
        with io.open(EN_MARCHA, encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {}


def apunta(**k):
    """Lo que hace falta para seguir tras un corte: con que capataz va, que encargo, cuanto lleva y que falta."""
    d = leido(); d.update(k)
    with io.open(EN_MARCHA + '.tmp', 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(EN_MARCHA + '.tmp', EN_MARCHA)


def espera_libre():
    libre = 0
    while libre < 6: time.sleep(10); libre = 0 if la_quiere_otro(0) else libre + 1          # un minuto entero sin nadie


def agente(modo, carpeta, encargo, tope, previos=0, resto=None):
    """Un encargo entero. Si otro quiere la tarjeta, lo corta, espera a que termine y lo retoma: son
    horas de motor, y mientras tanto el ordenador es de quien lo usa. Devuelve (codigo, segundos de trabajo).
    `previos`: lo que ya llevaba antes de un corte. `resto`: el tiempo que se le da la primera vez, sin el minimo de
    1.800 s; con 60, el capataz solo hace su ultima pasada y entrega."""
    ped = os.path.join(AQUI, 'encargos', encargo + '.md'); seg, cod = previos, 0
    if modo == 'viejo' and not os.path.isfile(VIEJO):
        raise SystemExit('--modo viejo necesita BANCO_CAJA_VIEJA: la ruta de una copia vieja de caja.py')
    while True:
        if la_quiere_otro(0):                  # al seguir tras un corte puede haber un PARA.txt o una caja abierta a mano
            di('ESPERO: la tarjeta la tiene %s' % la_quiere_otro(0)); espera_libre(); di('SIGO')
            modo = 'sigue' if os.path.exists(os.path.join(ENCARGOS, os.path.basename(carpeta), 'plan.json')) else modo
        orden = [sys.executable, '-P', VIEJO if modo == 'viejo' else os.path.join(CASA, 'caja.py'), '--carpeta', carpeta, '--tope', str(resto if resto is not None else max(1800, tope - round(seg)))]
        orden += ['--tarea-de', ped] if modo in ('viejo', 'suelto') else ['--sigue'] if modo == 'sigue' else ['--encargo-de', ped]
        t0, cede = time.time(), ''
        with open(os.path.join(SALE, os.path.basename(carpeta) + '.salida.txt'), 'ab') as f:
            p = subprocess.Popen(orden, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=NOWIN); visto = 0
            while p.poll() is None:
                time.sleep(4); cede = '' if modo in ('viejo', 'suelto') else la_quiere_otro(p.pid)
                if time.time() - visto > 60:
                    apunta(segundos=round(seg + time.time() - t0)); visto = time.time()
                if cede:
                    if not pasarela.recoge_suyas(p.pid):
                        # Si cede antes de que la caja tenga contenedor, no para nada, y el banco esperaba con la
                        # pausa puesta a que la caja acabara el encargo entero. Se corta la caja; su pasarela (--vigila)
                        # recoge el contenedor y el motor.
                        subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=NOWIN)
                    p.wait()
        seg += time.time() - t0; cod = p.returncode; resto = None
        if cede and terminado(carpeta):
            cede = ''          # acabo por su cuenta mientras se le pedia parar: con --sigue se reabriria y tendria mas tiempo
        if not cede: return cod, round(seg)
        di('CEDO la tarjeta a %s' % cede); apunta(segundos=round(seg)); espera_libre()
        di('SIGO'); modo = 'sigue' if os.path.exists(os.path.join(ENCARGOS, os.path.basename(carpeta), 'plan.json')) else modo


def terminado(carpeta):
    """¿El capataz dio el encargo por entregado?"""
    try:
        with io.open(os.path.join(ENCARGOS, os.path.basename(carpeta), 'estado.json'), encoding='utf-8') as f: return bool(json.load(f).get('terminado'))
    except (OSError, ValueError): return False


def vara(carpeta, encargo):
    p = subprocess.run([WSLC, 'run', '--rm', '--name', 'caja-9-vara-%d' % os.getpid(), '-v', carpeta + ':/ref:ro', '-v', os.path.join(AQUI, 'varas') + ':/vara:ro', '-e', 'PYTHONUSERBASE=/work/.py',
                        IMAGEN, 'sh', '-c', 'cp -r /ref/. /work/ && timeout 600 python3 /vara/vara_%s.py' % encargo], capture_output=True, creationflags=NOWIN)
    s = p.stdout.decode('utf-8', 'replace')
    if 'RESULTADO ' not in s: return {'bien': 0, 'total': 1, 'casos': [{'que': 'la vara no termino', 'ok': False, 'peso': 1, 'dato': (s + p.stderr.decode('utf-8', 'replace'))[-400:]}]}
    return json.loads(s.split('RESULTADO ')[-1].splitlines()[0])


def huella(encargo):
    """Las 12 primeras cifras del sha256 de la vara de un encargo. Dos notas solo se comparan si salen de la misma."""
    try:
        with open(os.path.join(AQUI, 'varas', 'vara_%s.py' % encargo), 'rb') as f: return hashlib.sha256(f.read()).hexdigest()[:12]
    except OSError: return None


def resumen():
    """Una fila por version; las de examen, aparte: no se usan para ajustar nada.

    Si `revara.py` volvio a puntuar una carpeta con la vara de hoy, cuenta esa nota (marca *). Una nota que salio
    de otra version de la vara se marca con !: comparar dos notas de varas distintas es medir dos cosas."""
    f = os.path.join(SALE, 'resultados.jsonl'); L = [json.loads(x) for x in io.open(f, encoding='utf-8')] if os.path.exists(f) else []
    fr = os.path.join(SALE, 'revaras.jsonl'); rv = {}
    for x in (io.open(fr, encoding='utf-8') if os.path.exists(fr) else []): x = json.loads(x); rv[x['carpeta']] = x      # la ultima de cada carpeta
    hoy, marcas = {}, {'*': 0, '!': 0, '': 0, 'sin': 0}
    def nota(x):
        r = rv.get(x.get('carpeta')); h = (r or x).get('huella'); a = hoy.setdefault(x['encargo'], huella(x['encargo']))
        m = '!' if h and h != a else '*' if r else ''; marcas[m] += 1; marcas['sin'] += not h
        return (r or x)['bien'], (r or x)['total'], m
    modos = sorted({(x['modo'], x.get('version', '')) for x in L})
    for nombre, cuales in (('AJUSTE', TODOS), ('EXAMEN', EXAMEN)):
        print('%-14s' % nombre + ''.join('%-20s' % t for t in cuales) + 'media')
        for m in modos:
            fila, todo = '%-14s' % (' '.join(m)), []
            for t in cuales:
                r = [x for x in L if (x['modo'], x.get('version', '')) == m and x['encargo'] == t]; n = [nota(x) for x in r]
                pc = [100 * b / max(tt, PUNTOS.get(t, 0)) for b, tt, _ in n]; todo += pc
                fila += '%-20s' % (' '.join('%d%%/%dm%s' % (round(p), round(x['segundos'] / 60), k[2]) for p, x, k in zip(pc, r, n)) or '-')
            if todo:
                print(fila + '%.0f%%' % (sum(todo) / len(todo)))
    if marcas['*']: print('* vuelta a puntuar con la vara de hoy (revaras.jsonl)')
    if marcas['!']: print('! %d notas salen de OTRA version de su vara: python -P revara.py <encargo>' % marcas['!'])
    if marcas['sin']: print('  %d notas no dicen de que vara salen (medidas antes de apuntar la huella)' % marcas['sin'])


def mide(modo, version, modelo, tope, lista, sigue=None, ya=None, resto=None):
    """Los encargos de `lista`, uno detras de otro. `ya`: (carpeta, segundos) del que iba cuando se corto."""
    while lista:
        e = lista[0]
        if ya:
            (c, previos), ya = ya, None; di('REANUDO %s tras un corte: llevaba %d s' % (os.path.basename(c), previos))
            m = 'sigue' if os.path.exists(os.path.join(ENCARGOS, os.path.basename(c), 'plan.json')) else modo
        else:
            c = os.path.join(SALE, sigue or '%s%s-%s-%s' % (modo, version, e, time.strftime('%m%d%H%M%S'))); os.makedirs(c, exist_ok=bool(sigue)); di('SIGUE' if sigue else 'EMPIEZA', os.path.basename(c))
            m, previos, resto = 'sigue' if sigue else modo, 0, None      # `resto` es solo del encargo que se reanuda
        if not sigue: apunta(carpeta=c, encargo=e, segundos=previos, pendientes=lista, resto=resto)
        cod, seg = agente(m, c, e, tope, previos, resto); r = vara(c, e); v1 = os.path.join(ENCARGOS, os.path.basename(c), 'versiones', 'primera'); r['primera'] = vara(v1, e)['bien'] if modo == 'nuevo' and os.path.isdir(v1) else None; r.update(modo=modo, version=version, modelo=modelo or os.path.basename(os.environ.get('CAJA_MODELO', '')), encargo=e, segundos=seg, codigo=cod, carpeta=c, cuando=time.strftime('%Y-%m-%d %H:%M'))
        r['huella'] = huella(e)
        with io.open(os.path.join(SALE, 'resultados.jsonl'), 'a', encoding='utf-8') as f: f.write(json.dumps(r, ensure_ascii=False) + '\n')
        di('TERMINA %s  %d de %d (la primera version, %s)  en %d s  fallan: %s' % (os.path.basename(c), r['bien'], r['total'], r['primera'], seg, ' | '.join(x['que'][:50] for x in r['casos'] if not x['ok']) or 'nada'))
        lista = lista[1:]
        if not sigue: apunta(carpeta=None, encargo=None, segundos=0, pendientes=lista)
    di('BANCO FIN', modo)
    if not sigue and os.path.exists(EN_MARCHA): os.remove(EN_MARCHA)


def banco_vivo():
    """El PID de otro banco en marcha, o 0. Por la linea de ordenes: tras un reinicio, el PID apuntado puede ser de otro programa."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*banco.py*' -and "
          "$_.CommandLine -notmatch '--(para|adelante|resumen)' -and $_.ProcessId -ne %d } | ForEach-Object { $_.ProcessId }" % os.getpid())
    s = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, creationflags=NOWIN).stdout.split()
    return int(s[0]) if s else 0


def reanuda():
    """Sigue lo que se corto. Sin nada a medias, o con otro banco en marcha, no hace nada."""
    d = leido()
    if not d.get('pendientes'): return print('el banco no tiene nada a medias')
    otro = banco_vivo()
    if otro: return print('el banco ya esta en marcha (PID %d)' % otro)
    para, arranque = os.path.join(SALE, 'PARA.txt'), time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000
    if os.path.exists(para) and os.path.getmtime(para) < arranque:
        os.remove(para); di('QUITO el PARA.txt de antes del reinicio: lo puso alguien que ya no esta')
    os.makedirs(SALE, exist_ok=True); os.environ.update(d.get('entorno') or {}); apunta(pid=os.getpid())
    mide(d['modo'], d.get('version', ''), d.get('modelo'), d['tope'], d['pendientes'], ya=(d['carpeta'], d.get('segundos', 0)) if d.get('carpeta') else None,
         resto=d.get('resto'))


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    a = argparse.ArgumentParser(); a.add_argument('--modo', default='nuevo'); a.add_argument('--version', default=''); a.add_argument('--encargos', nargs='*', default=TODOS)
    a.add_argument('--modelo', help='el fichero del modelo para el agente (pone CAJA_MODELO); sin esto, el de la configuracion')
    a.add_argument('--para', action='store_true', help='suelta la tarjeta hasta --adelante'); a.add_argument('--adelante', action='store_true'); a.add_argument('--sigue', help='retoma una medida que se paro: el nombre de su carpeta'); a.add_argument('--veces', type=int, default=1); a.add_argument('--tope', type=int, default=3600); a.add_argument('--resumen', action='store_true'); a.add_argument('--reanuda', action='store_true', help='sigue lo que se corto'); o = a.parse_args()
    if o.resumen: return resumen()
    if o.reanuda: return reanuda()
    if o.para or o.adelante:
        f = os.path.join(SALE, 'PARA.txt'); open(f, 'w').close() if o.para else os.path.exists(f) and os.remove(f)
        return print('El banco suelta la tarjeta en unos segundos. Sigue con --adelante.' if o.para else 'El banco sigue en un minuto.')
    os.makedirs(SALE, exist_ok=True); os.environ['CAJA_SIN_AVISO'] = '1'
    if o.modo != 'viejo':                     # una copia congelada del capataz por medida
        os.environ['CAJA_CAPATAZ'] = os.path.join(SALE, '_capataz', '%s-%s' % (o.version or 'x', time.strftime('%m%d%H%M%S')))
        shutil.copytree(os.path.join(CASA, 'capataz'), os.environ['CAJA_CAPATAZ'], ignore=shutil.ignore_patterns('__pycache__', 'prueba_*'))
        os.environ['CAJA_LECCIONES'] = os.path.join(SALE, '_lecciones', o.version or 'x'); os.makedirs(os.environ['CAJA_LECCIONES'], exist_ok=True)
        if o.modelo: os.environ['CAJA_MODELO'] = o.modelo
    if o.sigue: o.encargos, o.veces = [o.sigue.split('-')[1]], 1
    lista = [e for n in range(o.veces) for e in o.encargos]
    if not o.sigue:
        apunta(pid=os.getpid(), argv=sys.argv[1:], modo=o.modo, version=o.version, modelo=o.modelo, tope=o.tope, pendientes=lista, carpeta=None, encargo=None, segundos=0,
               entorno={k: os.environ[k] for k in ('CAJA_CAPATAZ', 'CAJA_LECCIONES', 'CAJA_MODELO', 'CAJA_SIN_AVISO') if k in os.environ}, empezo=time.strftime('%Y-%m-%d %H:%M:%S'))
    mide(o.modo, o.version, o.modelo, o.tope, lista, o.sigue)


if __name__ == '__main__': main()
