# -*- coding: utf-8 -*-
"""Vara de «fotos» (examen): fotos con fecha, giradas, pequeñas, rotas y con el mismo nombre."""
import hashlib, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, busca
from PIL import Image, ImageOps
v = Vara('fotos'); P = busca('fotos.py'); T, S = '/tmp/mis fotos', '/tmp/salida'
v.mira('existe fotos.py', lambda: (P is not None, P))


def corre(*a): return subprocess.run(['python3', P, *a], capture_output=True, text=True, errors='replace', timeout=120, cwd='/tmp', input='s\n')
def foto(r, t, color, fecha=None, giro=None, **k):
    p = os.path.join(T, r); os.makedirs(os.path.dirname(p), exist_ok=True); im = Image.new('RGB', t, color); im.paste((255, 255, 255), (0, 0, t[0] // 4, t[1] // 4)); e = Image.Exif()
    if fecha: e.get_ifd(0x8769)[0x9003] = fecha; e[0x0132] = '2024:01:01 00:00:00'
    if giro: e[0x0112] = giro
    im.save(p, exif=e, **k) if fecha or giro else im.save(p, **k)
def arbol():
    shutil.rmtree(T, ignore_errors=True); shutil.rmtree(S, ignore_errors=True); os.makedirs(T)
    foto('playa.jpg', (4000, 3000), (200, 30, 30), '2019:07:21 18:30:05'); foto('sub/playa.jpg', (3000, 4000), (30, 200, 30), '2019:07:21 10:00:00'); foto('girada.jpg', (3000, 2000), (30, 30, 200), '2021:12:31 23:59:59', 6)
    foto('icono.png', (800, 600), (90, 90, 90)); foto('cumple niño 1.JPG', (2000, 1000), (200, 200, 30), '2020:02:29 12:00:00', format='JPEG'); foto('panel.webp', (2400, 600), (10, 90, 200))
    os.utime(T + '/icono.png', (1577923200, 1577923200)); os.utime(T + '/panel.webp', (1577923200, 1577923200)); open(T + '/rota.jpg', 'wb').write(b'\xff\xd8\xff\xe0basura' * 20); open(T + '/notas.txt', 'w').write('hola')
def huellas(): return {os.path.relpath(os.path.join(d, f), T): (hashlib.md5(open(os.path.join(d, f), 'rb').read()).hexdigest(), int(os.path.getmtime(os.path.join(d, f)))) for d, _, fs in os.walk(T) for f in fs}
def sale(raiz=S):
    o = {}
    for d, _, fs in os.walk(raiz):
        for f in fs:
            try: im = Image.open(os.path.join(d, f)); im.load(); o[os.path.relpath(os.path.join(d, f), raiz)] = im
            except Exception: pass
    return o
def cual(o, trozo, color=None):
    for f, im in o.items():
        if trozo in f and (color is None or all(abs(a - b) < 40 for a, b in zip(im.convert('RGB').getpixel((im.width - 5, im.height - 5)), color))): return f, im
    return '', None


R = {}; arbol(); antes = huellas()
v.mira('termina bien con una carpeta normal', lambda: (lambda x: (R.setdefault('x', x).returncode == 0 and 'Traceback' not in x.stderr, (x.stderr or x.stdout)[-150:]))(corre(T, S)), 2)
O = sale()
v.mira('salen las seis fotos buenas, ni una menos', lambda: (len(O) == 6, sorted(O)), 3)
v.mira('las originales no cambian ni una letra', lambda: (huellas() == antes, ''), 3)
v.mira('ninguna pasa de 1600 y conservan la proporcion', lambda: (lambda s: (bool(s) and all(max(x.size) <= 1600 for x in O.values()) and cual(O, 'playa', (200, 30, 30))[1].size == (1600, 1200), [x.size for x in O.values()]))(O), 3)
v.mira('las que ya eran pequeñas no se agrandan', lambda: (cual(O, 'icono')[1].size == (800, 600), cual(O, 'icono')[1].size))
v.mira('la girada sale derecha', lambda: (lambda im: (ImageOps.exif_transpose(im).size == (1067, 1600) or ImageOps.exif_transpose(im).size == (1066, 1600), ImageOps.exif_transpose(im).size))(cual(O, 'girada')[1]), 3)
v.mira('la fecha es la de la foto, no la del fichero ni la de edicion', lambda: (all(re.match(r'%s[-_.]?%s[-_.]?%s' % tuple(d.split('-')), os.path.basename(cual(O, t)[0])) for t, d in (('girada', '2021-12-31'), ('cumple', '2020-02-29'))), sorted(O)), 3)
v.mira('dos fotos con el mismo nombre y dia salen las dos', lambda: (cual(O, 'playa', (200, 30, 30))[1] is not None and cual(O, 'playa', (30, 200, 30))[1] is not None, [f for f in O if 'playa' in f]), 3)
v.mira('sin fecha dentro, usa la del fichero', lambda: (re.match(r'2020[-_.]?01[-_.]?02', os.path.basename(cual(O, 'icono')[0])) is not None, cual(O, 'icono')[0]))
v.mira('avisa de la foto rota por su nombre y sigue', lambda: ('rota' in R['x'].stdout + R['x'].stderr, ''))
# El encargo pide la fecha delante del nombre, no dentro. Guardar sin metadatos para subirlas a la web es valido
# (una version del agente los quita, la referencia los guarda). Lo que no vale es llevar dentro una fecha equivocada.
v.mira('si la foto lleva fecha dentro, es la de la foto', lambda: (lambda d: (not d or d.startswith('2020:02:29'), d or 'sin fecha dentro'))(cual(O, 'cumple')[1].getexif().get_ifd(0x8769).get(0x9003) or ''))
def dentro():
    arbol(); s = T + '/para la web'; corre(T, s); a = len(sale(s)); corre(T, s); return a == 6 and len(sale(s)) == 6, '%d y luego %d' % (a, len(sale(s)))
v.mira('con la salida dentro de la carpeta y pasandolo dos veces, siguen siendo seis', dentro, 2)
v.mira('una carpeta que no existe da un error claro', lambda: (lambda x: (x.returncode != 0 and 'Traceback' not in x.stderr, x.stderr[-90:]))(corre('/tmp/no-existe', S)))
def vacia(): shutil.rmtree('/tmp/vacia', ignore_errors=True); os.makedirs('/tmp/vacia'); x = corre('/tmp/vacia', '/tmp/s2'); return 'Traceback' not in x.stderr and len((x.stdout + x.stderr).strip()) > 5, (x.stdout + x.stderr)[-80:]
v.mira('una carpeta sin fotos lo dice', vacia)
v.fin()
