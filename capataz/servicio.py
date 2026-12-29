# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        arranca, para y enseña un programa que se queda en marcha
  escucha()     si alguien contesta en ese puerto
  arranca()     lo lanza aparte y espera a que conteste o a que se caiga
  para_todo()   para lo que este en marcha, con sus hijos
  log()         lo ultimo que ha escrito

---

El agente lanzaba servidores con `&` y los paraba con `pkill python3`, que mataba
tambien a la orden que lo lanzaba: 11 veces en cinco sesiones. Uno a la vez, por su PID.

    python3 servicio.py arranca "python3 app.py" 8000
    python3 servicio.py para
    python3 servicio.py log
"""
import os
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copias                                                          # noqa: E402

PID, LOG = copias.MIO + '/servicio.pid', copias.MIO + '/servicio.log'


def escucha(p):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(('127.0.0.1', p)) == 0
    finally:
        s.close()


def log(n=1500):
    try:
        with open(LOG, encoding='utf-8', errors='replace') as f:
            return f.read()[-n:].strip() or '(no ha escrito nada)'
    except OSError:
        return '(no hay nada en marcha)'


def para_todo(puerto=0):
    try:
        with open(PID) as f:
            p = int(f.read())
        os.remove(PID)
        os.killpg(p, signal.SIGTERM)
        time.sleep(0.6)
        os.killpg(p, signal.SIGKILL)
    except (OSError, ValueError):
        pass
    if puerto and escucha(puerto):
        subprocess.run(['fuser', '-k', '-KILL', '%d/tcp' % puerto], capture_output=True)
        time.sleep(0.4)


def arranca(orden, puerto):
    para_todo(puerto)
    with open(LOG, 'wb') as f:
        p = subprocess.Popen(['bash', '-c', orden], stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True)
    with open(PID, 'w') as f:
        f.write(str(p.pid))
    fin = time.time() + (30 if puerto else 3)
    while time.time() < fin:
        if p.poll() is not None:
            print('Se ha parado nada mas arrancar (codigo %s). Esto es lo que ha escrito:\n%s' % (p.returncode, log()))
            return 1
        if puerto and escucha(puerto):
            print('En marcha y contestando en http://127.0.0.1:%d/\n%s' % (puerto, log(500)))
            return 0
        time.sleep(0.3)
    if puerto:
        print('Sigue vivo, pero a los 30 s no contesta en el puerto %d. Esto es lo que ha escrito:\n%s' % (puerto, log()))
        return 1
    print('En marcha.\n' + log(500))
    return 0


if __name__ == '__main__':
    a = sys.argv + ['', '', '0']
    if a[1] == 'arranca' and a[2]:
        sys.exit(arranca(a[2], int(float(a[3] or 0))))
    if a[1] == 'para':
        para_todo(int(float(a[3] or 0)))
        print('Parado.')
    elif a[1] == 'log':
        print(log())
    else:
        print('Falta la orden. Ejemplo: accion «arranca», orden «python3 app.py», puerto 8000.')
        sys.exit(1)
