# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        el lado de Windows de la caja, sin el modelo: quien enciende, quien apaga y de quien es cada carpeta
  falso_motor()  hace de levanta_motor()
  motor()        si el motor falso escucha
  anota()        un caso
  espera()       aguardar a que algo pase
  hijo()         otra ventana del agente, en un proceso aparte, para cerrarla de golpe
  en_el_hijo()   lo que hace esa otra ventana
  carpetas()    dos con el mismo nombre, una que se rehace, una abierta dos veces
  encendido()   el motor y la pasarela: entrar, salir, fallar a mitad, cerrar con la X, dos a la vez
  main()        linea de comandos

---

De una revision del codigo: cerrar la ventana durante los 20 s de carga dejaba el motor
encendido para siempre, y dos carpetas llamadas igual compartian el encargo.

El «motor» es un servidor vacio en el 18099. El de verdad, en su puerto, no se toca: puede estar
trabajando. `PASARELA_PRUEBA` hace que solo se miren las cajas de esta prueba y que no se cierre wslc.
Los datos de la caja (`CAJA_DATOS`) van a una carpeta temporal. Si todo pasa, se borra al terminar.

    python -P prueba_windows.py [--de carpeta]      prueba los ficheros de esa carpeta
    python -P prueba_windows.py --solo-carpetas     solo las carpetas: sin wslc ni pasarela
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
DE = os.path.abspath(sys.argv[sys.argv.index('--de') + 1]) if '--de' in sys.argv else AQUI
BASE = os.path.join(tempfile.gettempdir(), 'prueba-windows')
MOTOR = 18099
os.environ['PASARELA_PRUEBA'] = '1'
os.environ['CAJA_DATOS'] = BASE                     # antes de importar la caja: el PID del motor falso va aqui
os.environ['CAJA_PUERTO'] = str(MOTOR)
os.environ['CAJA_PUERTO_MEDIDA'] = str(MOTOR - 1)
sys.path.insert(0, DE)
import caja                                                             # noqa: E402
import pasarela                                                         # noqa: E402

caja.PUERTO, caja.ENCARGOS, caja.SESIONES = MOTOR, BASE + r'\encargos', BASE + r'\sesiones'
caja.Turno.nombre = 'Local\\agente_local_motor_prueba'
CASOS = []


def anota(que, ok, dato: object = ''):
    CASOS.append(bool(ok))
    print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:220] if not ok else ''), flush=True)


def falso_motor(*_a, **_k):
    """Hace de levanta_motor(): apunta que lo han encendido, escucha en el 18099 y deja su PID donde lo
    deja el motor de verdad, para que lo apague `motor.apaga()`."""
    with open(BASE + r'\encendidos.txt', 'a') as f:
        f.write('%d\n' % os.getpid())
    p = subprocess.Popen([sys.executable, '-m', 'http.server', str(MOTOR), '--bind', '127.0.0.1'], cwd=BASE + r'\sesiones',
                         creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    caja.motor.apunta(p.pid)
    return espera(lambda: motor(), 15)


def motor():
    return pasarela.ocupado('127.0.0.1', MOTOR)


def espera(que, seg):
    fin = time.time() + seg
    while time.time() < fin:
        if que():
            return True
        time.sleep(0.3)
    return bool(que())


caja.levanta_motor = falso_motor
caja.motor.vivo = lambda *a, **k: (motor(), 'falso')


def hijo(que, *mas):
    return subprocess.Popen([sys.executable, '-P', os.path.abspath(__file__), '--de', DE, '--hijo', que, *mas], creationflags=0x08000000)


def en_el_hijo(que, mas):
    if que == 'abre':                                    # abre una carpeta y se queda
        with caja.Ocupada(mas[0]):
            open(BASE + r'\abierta.txt', 'w').close()
            time.sleep(120)
    if que == 'carga':                                   # el motor ya escucha, pero la ventana sigue cargando
        def lento():
            falso_motor()
            open(BASE + r'\cargando.txt', 'w').close()
            time.sleep(120)
        caja.levanta_motor = lento
    with caja.Entorno():
        open(BASE + '\\dentro-%d.txt' % os.getpid(), 'w').close()
        if que == 'caja':                                # con su contenedor en marcha
            subprocess.Popen([caja.WSLC, 'run', '--rm', '--name', 'caja-%d-prueba' % os.getpid(), caja.IMAGEN, 'sleep', '90'], creationflags=0x08000000,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(float(mas[0]) if mas else 120)


def carpetas():
    print('== carpetas')
    a, b = BASE + r'\a\web', BASE + r'\b\web'
    os.makedirs(a)
    os.makedirs(b)
    ea, eb = caja.estado_de(a, crea=True), caja.estado_de(b, crea=True)
    anota('dos carpetas con el mismo nombre no comparten el encargo', os.path.basename(ea) == 'web' and eb != ea and os.path.basename(eb).startswith('web-'), (ea, eb))
    anota('y cada una encuentra siempre el suyo', caja.estado_de(a) == ea and caja.estado_de(b + '\\') == eb and caja.estado_de(a.upper()).lower() == ea.lower(), (caja.estado_de(a), caja.estado_de(b), caja.estado_de(a.upper())))
    v = BASE + r'\encargos\vieja'
    os.makedirs(v)
    os.makedirs(BASE + r'\c\vieja')
    anota('un estado de antes, sin dueño apuntado, es de la carpeta que se llama asi', caja.estado_de(BASE + r'\c\vieja', crea=True) == v)
    with open(ea + r'\estado.json', 'w') as f:
        json.dump({'pedidos': ['x'], 'plan': {}, 'construido': False}, f)
    anota('cortado antes de escribir nada: el encargo sigue ahi', os.path.exists(caja.estado_de(a, crea=True) + r'\estado.json'))
    with open(ea + r'\estado.json', 'w') as f:
        json.dump({'pedidos': ['x'], 'construido': True}, f)
    open(a + r'\app.py', 'w').close()
    anota('con el programa en la carpeta, tambien', os.path.exists(caja.estado_de(a, crea=True) + r'\estado.json'))
    os.remove(a + r'\app.py')
    anota('la carpeta se borro y se hizo otra igual: el encargo viejo se aparta', not os.path.exists(caja.estado_de(a, crea=True) + r'\estado.json') and len(os.listdir(BASE + r'\encargos\_viejos')) == 1)

    p = hijo('abre', b)
    espera(lambda: os.path.exists(BASE + r'\abierta.txt'), 20)
    try:
        with caja.Ocupada(b):
            dice = 'ha entrado'
    except RuntimeError as e:
        dice = str(e)
    anota('la segunda ventana en la misma carpeta no entra, y dice por que', 'ya está abierta' in dice, dice)
    with caja.Ocupada(a):
        anota('en otra carpeta si', True)
    p.kill()
    p.wait()
    f = os.path.join(caja.estado_de(b), 'trabajando')
    with caja.Ocupada(b) as o:
        anota('cerrada la primera, de la forma que sea, ya se puede', True)
        with open(f, 'w') as g:
            g.write(str(int(time.time())))
        a = espera(lambda: o.despierto.puesto, 20)
        os.remove(f)
        anota('mientras trabaja, y enchufado, el equipo no se duerme; al parar, si', a == caja.Despierto.enchufado() and espera(lambda: not o.despierto.puesto, 20), a)

    anota('sin capataz, el icono se puede abrir', not caja.trabaja(b))
    with open(f, 'w') as g:
        g.write(str(int(time.time())))
    anota('con el capataz trabajando, no', caja.trabaja(b))
    with open(f, 'w') as g:
        g.write(str(int(time.time()) - 300))
    anota('si se corto hace rato, si', not caja.trabaja(b))


def encendido():
    print('== encendido')
    ip = pasarela.ip_del_switch()

    def apagado():
        return not motor() and not pasarela.ocupado(ip, MOTOR)

    with caja.Entorno() as e:
        anota('al entrar hay motor y pasarela', motor() and pasarela.ocupado(ip, MOTOR))
        e.pasarela.kill()
        anota('si la pasarela se cae, la guardia la vuelve a poner', espera(lambda: not pasarela.ocupado(ip, MOTOR), 5) and espera(lambda: pasarela.ocupado(ip, MOTOR), 30))
    anota('al salir se apaga todo', espera(apagado, 15), (motor(), pasarela.ocupado(ip, MOTOR)))

    def se_cancela():
        falso_motor()
        raise KeyboardInterrupt
    caja.levanta_motor = se_cancela
    try:
        with caja.Entorno():
            pass
    except KeyboardInterrupt:
        pass
    caja.levanta_motor = falso_motor
    anota('Ctrl+C mientras carga: se apaga todo', espera(apagado, 15), (motor(), pasarela.ocupado(ip, MOTOR)))

    p = hijo('carga')
    espera(lambda: os.path.exists(BASE + r'\cargando.txt'), 40)
    habia = motor()
    p.kill()
    anota('cerrar la ventana con la X mientras carga: tambien', habia and espera(apagado, 60), (habia, motor(), pasarela.ocupado(ip, MOTOR)))

    open(BASE + r'\encendidos.txt', 'w').close()
    ps = [hijo('normal', '25'), hijo('normal', '25')]
    espera(lambda: all(os.path.exists(BASE + '\\dentro-%d.txt' % p.pid) for p in ps), 60)
    n = len(open(BASE + r'\encendidos.txt').read().split())
    anota('dos ventanas a la vez encienden un solo motor', n == 1, n)
    for p in ps:
        p.wait()
    anota('y cuando salen las dos, se apaga', espera(apagado, 60), (motor(), pasarela.ocupado(ip, MOTOR)))

    p1 = hijo('normal', '45')
    espera(lambda: os.path.exists(BASE + '\\dentro-%d.txt' % p1.pid), 40)
    p2 = hijo('caja')
    suya = 'caja-%d-prueba' % p2.pid
    hay = espera(lambda: suya in pasarela.cajas(), 60)
    p2.kill()
    p1.wait()
    anota('la segunda se cerro con la X y dejo su caja: al salir la primera se apaga igual', hay and espera(lambda: apagado() and suya not in pasarela.cajas(), 90), (hay, motor(), pasarela.cajas()))

    era, pasarela.soy_admin = pasarela.soy_admin, lambda: True
    try:
        with caja.Entorno():
            dice = 'ha entrado'
    except RuntimeError as x:
        dice = str(x)
    pasarela.soy_admin = era
    anota('desde una ventana de administrador no arranca, y lo explica', 'administrador' in dice and apagado(), dice)


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')          # type: ignore
    if '--hijo' in sys.argv:
        i = sys.argv.index('--hijo')
        return en_el_hijo(sys.argv[i + 1], sys.argv[i + 2:])
    solo = '--solo-carpetas' in sys.argv
    if not solo and pasarela.soy_admin():
        print('Esta consola es de administrador: desde ella no se ven las cajas. Pasala desde una normal.')
        return 1
    shutil.rmtree(BASE, ignore_errors=True)
    for d in ('encargos', 'sesiones'):
        os.makedirs(os.path.join(BASE, d))
    ctypes.windll.kernel32.SetErrorMode(1)
    try:
        carpetas()
        if not solo:
            encendido()
    finally:
        if motor():
            caja.motor.apaga()
    print('%d de %d' % (sum(CASOS), len(CASOS)))
    if all(CASOS):
        shutil.rmtree(BASE, ignore_errors=True)        # si algo falla, la carpeta se queda para mirarla
    return 0 if all(CASOS) else 1


if __name__ == '__main__':
    sys.exit(main())
