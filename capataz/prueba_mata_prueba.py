# -*- coding: utf-8 -*-
"""Una prueba colgada no deja su servidor en el puerto: la de detras arranca el programa.

En el encargo del chat, la prueba C8 se colgo, el servidor del programa siguio en el 8000 y las nueve
pruebas siguientes fallaron por «puerto ocupado». Esto lo reproduce con un programa de juguete y comprueba
`mata_prueba.py`, con su control: sin recoger, la de detras no arranca.

    python -P prueba_mata_prueba.py          # desde Windows: corre dentro de la caja
"""
import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

APP = '''import http.server, socket, sys
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(("0.0.0.0", 8123))
except OSError:
    print("El puerto 8123 esta ocupado")
    sys.exit(1)
s.close()
http.server.HTTPServer(("0.0.0.0", 8123), http.server.SimpleHTTPRequestHandler).serve_forever()
'''
# Sin decir el puerto, como las del chat: su plan no lo traia, y asi `arranca()` no puede liberarlo.
COLGADA = "p = arranca('python3 app.py')\nimport time\ntime.sleep(999)\n"
BUENA = "p = arranca('python3 app.py')\nimport time\ntime.sleep(2)\ncumple(p.poll() is None, 'el programa sigue en marcha')\nprint('ARRANCA_OK')\n"


def main():
    if os.name == 'nt':
        import prueba_capataz
        sys.exit(prueba_capataz.en_la_caja(os.path.basename(__file__)))
    import mata_prueba
    casos = []

    def anota(que, ok, dato=''):
        casos.append(bool(ok))
        print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:260] if not ok else ''), flush=True)

    d = tempfile.mkdtemp(prefix='prueba-mata-')
    with open(os.path.join(d, 'app.py'), 'w') as f:
        f.write(APP)

    def corre(guion, marca, tope=10):
        g = os.path.join(d, 'g-%s.py' % marca)
        with open(g, 'w') as f:
            f.write(guion)
        try:
            r = subprocess.run([sys.executable, os.path.join(AQUI, 'ensayo.py'), '--fijo', g], capture_output=True, text=True,
                               timeout=tope, cwd=d, env=dict(os.environ, CAPATAZ_PRUEBA=marca, CAPATAZ_TRABAJO=d))       # el proyecto es la carpeta de la prueba
            return r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            return 'colgada', ''

    # Control: como paso en el banco. La colgada se corta de golpe y nadie recoge
    cod, _ = corre(COLGADA, 'm1')
    anota('la prueba de juguete se cuelga', cod == 'colgada', cod)
    cod, s = corre(BUENA, 'm2')
    anota('sin recoger, la de detras no arranca el programa (control)', cod != 0 and 'ocupado' in s, (cod, s[-300:]))
    n = mata_prueba.mata_prueba('m1')
    anota('mata_prueba encuentra lo que dejo la colgada', n >= 1, n)

    # Con el arreglo: se recoge al acabar cada prueba
    cod, _ = corre(COLGADA, 'm3')
    n = mata_prueba.mata_prueba('m3')
    cod, s = corre(BUENA, 'm4')
    anota('recogida la colgada, la de detras arranca el programa', cod == 0 and 'ARRANCA_OK' in s, (n, cod, s[-300:]))

    # Lo que no lleva su marca no se toca: lo de la herramienta `servicio`, por ejemplo
    otro = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)
    mata_prueba.mata_prueba('m5')
    anota('no toca un proceso sin su marca', otro.poll() is None)
    otro.kill()
    print('%d de %d' % (sum(casos), len(casos)))
    sys.exit(0 if all(casos) else 1)


if __name__ == '__main__':
    main()
