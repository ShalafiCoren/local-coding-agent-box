# -*- coding: utf-8 -*-
"""Mata los procesos que dejo una prueba: los procesos que llevan su marca en el entorno (CAPATAZ_PRUEBA=<marca>).

En el encargo del chat, la prueba C8 se colgo 300 s y la cortaron de golpe. `ensayo.py` no llego a recoger,
y el servidor del programa, que va en su propio grupo de procesos, siguio en el puerto 8000. Las nueve pruebas
siguientes fallaron con «el puerto 8000 esta ocupado», y el agente paso seis horas arreglando fallos que no eran suyos.

La marca la hereda todo lo que arranque la prueba, aunque cambie de grupo o de sesion. Se mata al acabar cada prueba,
haya ido bien, mal o se haya colgado. Lo que se arranca con la herramienta `servicio` no lleva la marca y sigue.

    python3 mata_prueba.py <marca>        # dice cuantos ha matado
"""
import os
import signal
import sys


def mata_prueba(marca):
    yo, clave, n = os.getpid(), b'CAPATAZ_PRUEBA=' + marca.encode() + b'\x00', 0
    for d in os.listdir('/proc'):
        if not d.isdigit() or int(d) in (yo, 1):
            continue
        try:
            with open('/proc/%s/environ' % d, 'rb') as f:
                if clave in b'\x00' + f.read() + b'\x00':
                    os.kill(int(d), signal.SIGKILL)
                    n += 1
        except (OSError, ValueError):
            pass
    return n


if __name__ == '__main__':
    print(mata_prueba(sys.argv[1]))
