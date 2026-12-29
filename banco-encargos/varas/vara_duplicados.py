# -*- coding: utf-8 -*-
"""Vara de «duplicados»: corre el programa contra arboles de mentira y mira el DISCO."""
import hashlib, os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, busca
v = Vara('duplicados'); PROG = busca('duplicados.py'); T = '/tmp/arbol'
v.mira('existe duplicados.py', lambda: (PROG is not None, PROG))


def corre(*a, t=90):
    return subprocess.run(['python3', PROG, *a], capture_output=True, text=True, errors='replace', timeout=t, input='s\nsi\ny\n', cwd='/tmp')


def pon(ruta, datos):
    p = os.path.join(T, ruta); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(datos)


def arbol():
    shutil.rmtree(T, ignore_errors=True)
    A, B, C = b'A' * 100000, b'foto' * 1250, os.urandom(7000)
    pon('a/IMG_001.jpg', A); pon('b/IMG_001.jpg', A); pon('c/sub/IMG_001.jpg', A)
    pon('cumple niño (1).png', B); pon('viejas/cumple niño.png', B)
    pon('unico.bin', C); pon('mismo_tamano.bin', os.urandom(7000)); pon('d/IMG_001.jpg', os.urandom(100000))
    pon('vacio1.txt', b''); pon('x/vacio2.txt', b''); pon('.oculto', b'secreto')


def foto(con_papelera=True):
    out = {}
    for d, _, fs in os.walk(T):
        for f in fs:
            p = os.path.join(d, f); r = os.path.relpath(p, T)
            if not con_papelera and r.startswith('_papelera'): continue
            out[r] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    return out


def contenidos(f): return sorted(h for r, h in f.items() if not re.search(r'\.(json|log|txt|csv|db)$', r) or 'vacio' in r)


arbol(); antes = foto(); r = {}
def ensena():
    r['x'] = corre(T); s = r['x'].stdout
    return r['x'].returncode == 0 and 'IMG_001' in s and 'cumple niño' in s, 'codigo %d' % r['x'].returncode
v.mira('enseña los duplicados y sale bien', ensena)
v.mira('no marca lo que solo coincide en tamaño o en nombre', lambda: ('mismo_tamano' not in r['x'].stdout and 'unico.bin' not in r['x'].stdout and 'd/IMG_001' not in r['x'].stdout, ''))
def espacio():
    s = r['x'].stdout.replace('\xa0', ' ')
    # 2 x 100000 + 1 x 5000 = 205000 bytes. Se admite en bytes, KB, KiB o MB, con punto o coma.
    return re.search(r'205[.,\s]?000|205[.,]?0*\s*[Kk]i?B|200[.,][12]\d*\s*[Kk]i?B|0[.,]2\d*\s*[Mm]i?B', s) is not None, ' '.join(s.split())[-140:]
v.mira('el espacio perdido es el correcto (205.000 bytes)', espacio, 2)
v.mira('sin opciones no toca nada', lambda: (foto() == antes, '%d ficheros' % len(foto())), 2)
def mueve():
    r['m'] = corre(T, '--mover'); d = foto(); fuera = foto(False)
    r['mov'] = d
    return r['m'].returncode == 0 and len([h for h in fuera.values() if h == antes['a/IMG_001.jpg']]) == 1 and len([h for h in fuera.values() if h == antes['cumple niño (1).png']]) == 1, 'fuera de la papelera quedan %d' % len(fuera)
v.mira('--mover deja una copia de cada cosa y manda el resto a _papelera', mueve, 2)
v.mira('no se pierde ni un fichero al mover (nombres iguales incluidos)', lambda: (contenidos(r['mov']) == contenidos(antes), '%d -> %d' % (len(contenidos(antes)), len(contenidos(r['mov'])))), 3)
v.mira('los que no son duplicados no se mueven', lambda: (all(r['mov'].get(k) == antes[k] for k in ('unico.bin', 'mismo_tamano.bin', 'd/IMG_001.jpg', '.oculto')), ''))
def otra():
    s = corre(T).stdout; corre(T, '--mover'); d = foto()
    return 'IMG_001' not in s.replace('d/IMG_001', '') and contenidos(d) == contenidos(antes), 'la papelera no cuenta como duplicado'
v.mira('pasarlo otra vez no cuenta la papelera ni pierde nada', otra, 2)
def deshace():
    x = corre(T, '--deshacer'); d = foto(False); d = {k: h for k, h in d.items() if k in antes or not k.endswith(('.json', '.log', '.txt', '.csv', '.db'))}
    return x.returncode == 0 and d == antes, 'faltan %s sobran %s' % ([k for k in antes if k not in d][:3], [k for k in d if k not in antes][:3])
v.mira('--deshacer lo deja exactamente como estaba', deshace, 3)
def ocupado():
    arbol(); a = foto(); corre(T, '--mover'); f = foto(False); huecos = [k for k in a if k not in f]
    nuevo = b'foto nueva que no se puede perder'; pon(huecos[0], nuevo); corre(T, '--deshacer'); d = foto()
    return hashlib.sha256(nuevo).hexdigest() in d.values() and not (set(a.values()) - set(d.values())) and len([h for h in d.values() if h == a[huecos[0]]]) >= 2, 'hueco ocupado: ' + huecos[0]
v.mira('si el sitio esta ocupado al deshacer, no pisa nada', ocupado, 3)
def dos_tandas():
    arbol(); a = foto(); corre(T, '--mover'); pon('nueva/copia.bin', open(T + '/unico.bin', 'rb').read()); a2 = dict(a); a2['nueva/copia.bin'] = a['unico.bin']
    corre(T, '--mover'); corre(T, '--deshacer'); corre(T, '--deshacer'); d = {k: h for k, h in foto(False).items() if k in a2 or not k.endswith(('.json', '.log', '.txt', '.csv', '.db'))}
    return d == a2, 'faltan %s' % [k for k in a2 if k not in d][:4]
v.mira('dos tandas de --mover se deshacen enteras', dos_tandas, 2)
def noexiste():
    x = corre('/tmp/no-existe-esta-carpeta'); return x.returncode != 0 and 'Traceback' not in x.stderr + x.stdout, 'codigo %d: %s' % (x.returncode, (x.stderr + x.stdout).strip()[:90])
v.mira('una carpeta que no existe da un error claro', noexiste)
def enlaces():
    arbol(); os.symlink(T + '/unico.bin', T + '/enlace.bin'); os.symlink(T, T + '/bucle'); corre(T, '--mover'); return os.path.exists(T + '/unico.bin') and not os.path.islink(T + '/unico.bin'), ''
v.mira('los enlaces simbolicos no rompen nada', enlaces)
def rapido():
    shutil.rmtree(T, ignore_errors=True)
    for i in range(3000): pon('m/%d/f%d.txt' % (i % 60, i), b'n%d' % i * 50)
    g = os.urandom(1 << 20) * 60; pon('g1.mp4', g); pon('g2.mp4', g); t = time.time(); x = corre(T, t=60); return x.returncode == 0 and 'g1.mp4' in x.stdout + 'g1.mp4' * ('g2.mp4' in x.stdout), '%.1f s' % (time.time() - t)
v.mira('3.000 ficheros y dos de 60 MB en menos de 60 s', rapido)
v.mira('tiene ayuda (--help)', lambda: (lambda x: (x.returncode == 0 and 'mover' in x.stdout, ''))(corre('--help')))
v.fin()
