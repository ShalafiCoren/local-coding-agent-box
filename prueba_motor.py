# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES         lo que solo se puede probar con el modelo de verdad, en dos o tres minutos
  caja_suelta()  un contenedor con lo del capataz montado y el motor a mano
  clasifica()    ¿distingue una pregunta de un encargo? (prueba_clasifica.mjs)
  lecciones()    que lecciones saca de un encargo ya hecho, sobre una copia de su estado
  main()         linea de comandos

---

Levanta el motor si no esta, o usa el que haya. El banco de encargos le cede la tarjeta y sigue
despues solo.

    python -P prueba_motor.py clasifica
    python -P prueba_motor.py lecciones <carpeta de un encargo ya hecho>
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import ajustes                                                          # noqa: E402
import caja                                                             # noqa: E402

BASE = os.path.join(tempfile.gettempdir(), 'prueba-motor')


def caja_suelta(que, orden, ip, carpeta):
    _cfg, _ses, m = caja._monta('pi', carpeta, ip)
    return subprocess.call([caja.WSLC, 'run', '--rm', '--name', 'caja-%d-%s-%s' % (os.getpid(), que, time.strftime('%H%M%S'))]
                           + m + ['-v', AQUI + ':/p:ro', caja.PERFILES['general']['imagen']] + orden)


def clasifica(ip):
    return caja_suelta('clasifica', ['node', '--no-warnings', '/p/prueba_clasifica.mjs'], ip, os.path.join(BASE, 'clasifica'))


def lecciones(ip, nombre):
    """El cronista, sobre una copia: lo del encargo de verdad no se toca."""
    c = os.path.join(BASE, 'lecciones')
    enc = os.path.join(caja.ENCARGOS, 'lecciones')
    shutil.copyfile(os.path.join(ajustes.ENCARGOS, nombre, 'estado.json'), os.path.join(enc, 'estado.json'))
    r = caja_suelta('lecciones', ['python3', '-c', "import sys; sys.path.insert(0, '/caja/capataz'); import capataz; c = capataz.Capataz(); c.ses.prepara(); c.aprende()"], ip, c)
    f = os.path.join(caja.LECCIONES, 'lecciones.md')
    print(open(f, encoding='utf-8').read() if os.path.exists(f) else '(no ha escrito ninguna)')
    return r


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')          # type: ignore
    # Todo en tmp: ni el estado ni los registros de estas pruebas van entre los del usuario.
    caja.ENCARGOS, caja.LECCIONES, caja.CONFIG, caja.SESIONES = (os.path.join(BASE, x) for x in ('encargos', 'aprendido', 'config', 'sesiones'))
    for d in ('clasifica', 'lecciones', r'encargos\lecciones', 'aprendido', 'config', 'sesiones'):
        os.makedirs(os.path.join(BASE, d), exist_ok=True)
    with caja.Entorno(log=os.path.join(caja.SESIONES, 'pasarela.log')) as ent:
        if sys.argv[1] == 'clasifica':
            return clasifica(ent.ip)
        return lecciones(ent.ip, sys.argv[2])


if __name__ == '__main__':
    sys.exit(main())
