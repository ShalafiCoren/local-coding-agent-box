# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES         la prueba de lo que no necesita ni el modelo ni wslc: ajustes, motor y los frenos de la caja
  FALSO          un servidor que contesta como llama-server, para encenderlo y apagarlo de verdad
  libre()        un puerto libre en 127.0.0.1
  sirve()        un servidor en un hilo que contesta siempre con el mismo codigo
  anota()        un caso
  main()         todos los casos, sobre una carpeta temporal

---

Lo que se mira:

  - el fichero de modelos: el modelo elegido, su ficha, y que un fichero roto da error
  - la orden que monta `caja.levanta_motor()` con la ficha
  - `motor.arranca()` y `motor.apaga()` con un servidor de verdad, por su PID; y que un PID
    apuntado que ya es de otro proceso no se toca
  - `caja.abierto()`: 401 o 403 cierra, 200 abre, un puerto sin nadie no cuenta
  - `caja.carpeta_permitida()`, `caja.motor_host()` y `caja.zona()`
  - `pasarela.cierra_wslc()` no cierra la sesion si queda otro contenedor (sin llamar a wslc)

Los datos de la caja (`CAJA_DATOS`) y el fichero de modelos van a una carpeta temporal, que se borra
al empezar y al acabar.

    python -P prueba_sin_modelo.py
"""
import http.server
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(tempfile.gettempdir(), 'prueba-sin-modelo-caja')
CASOS = []

FALSO = r'''import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        r = {'/health': {'status': 'ok'}, '/v1/models': {'data': [{'id': 'falso.gguf'}], 'models': [{'capabilities': ['completion']}]},
             '/props': {'default_generation_settings': {'n_ctx': 4096}, 'modalities': {'vision': True}}}.get(self.path)
        b = json.dumps(r or {}).encode()
        self.send_response(200 if r else 404); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
'''


def libre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def sirve(codigo):
    """Un servidor en un hilo que contesta `codigo` a todo. Devuelve (url, servidor)."""
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(codigo)
            self.send_header('Content-Length', '2')
            self.end_headers()
            self.wfile.write(b'{}')

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return 'http://127.0.0.1:%d/control' % s.server_address[1], s


def anota(que, ok, dato=''):
    CASOS.append(bool(ok))
    print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:240] if not ok else ''), flush=True)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    shutil.rmtree(BASE, ignore_errors=True)                     # al empezar: una corrida cortada deja su carpeta
    os.makedirs(os.path.join(BASE, 'modelos', 'ojos'))
    os.makedirs(os.path.join(BASE, 'secreto'))
    for f in (r'modelos\b.gguf', r'modelos\a.gguf', r'modelos\ojos\b.mmproj'):
        open(os.path.join(BASE, f), 'w').close()
    fichero = os.path.join(BASE, 'modelos.json')
    with io.open(fichero, 'w', encoding='utf-8') as f:
        json.dump({'carpeta': 'modelos', 'preferidos': ['no-esta.gguf', 'b.gguf'],
                   'modelos': {'b.gguf': {'nombre': 'Modelo B', 'motor': r'bin\servidor.exe', 'mas': '-t 4', 'contexto': 4096,
                                          'ojos': r'ojos\b.mmproj', 'muestreo': {'temperature': 0.3}}}}, f)
    puerto = libre()
    os.environ.update(CAJA_DATOS=os.path.join(BASE, 'datos'), CAJA_MODELOS=fichero, CAJA_PUERTO=str(puerto),
                      CAJA_PROTEGIDAS=os.path.join(BASE, 'secreto'), CAJA_SERVICIOS_PROTEGIDOS='')
    for v in ('CAJA_MODELO', 'CAJA_MODELOS_DIR', 'CAJA_MOTOR_HOST', 'PASARELA_PRUEBA'):
        os.environ.pop(v, None)
    sys.path.insert(0, AQUI)
    import ajustes                                                     # noqa: E402
    import caja                                                        # noqa: E402
    import motor                                                       # noqa: E402
    import pasarela                                                    # noqa: E402
    procesos = []
    try:
        print('== modelos')
        b = os.path.join(BASE, 'modelos', 'b.gguf')
        anota('elige el primero de «preferidos» que esta en el disco', motor.elegido() == b, motor.elegido())
        anota('la ficha se busca por el nombre del fichero', motor.ficha(r'X:\otra\b.gguf').get('nombre') == 'Modelo B', motor.ficha('b.gguf'))
        anota('un modelo sin ficha da una ficha vacia', motor.ficha('otro.gguf') == {})
        os.environ['CAJA_MODELO'] = 'a.gguf'
        anota('CAJA_MODELO manda sobre «preferidos»', motor.elegido() == os.path.join(BASE, 'modelos', 'a.gguf'), motor.elegido())
        del os.environ['CAJA_MODELO']
        anota('la cabecera del menu lleva el nombre de la ficha', caja.PERFILES['general']['titulo'] == 'Pi con Modelo B', caja.PERFILES['general']['titulo'])
        anota('el muestreo sale de la ficha', caja.del_modelo('muestreo') == {'temperature': 0.3}, caja.del_modelo('muestreo'))
        with io.open(fichero, 'w', encoding='utf-8') as f:
            f.write('{ roto')
        try:
            motor.fichas()
            roto = 'no ha dado error'
        except RuntimeError as e:
            roto = str(e)
        anota('un fichero de modelos roto da error, no «no hay modelos»', 'no se puede leer' in roto, roto)
        ajustes.MODELOS = os.path.join(BASE, 'no-existe.json')
        anota('sin fichero de modelos no hay ninguno, y no es un error', motor.fichas()['modelos'] == {} and motor.elegido() == '')
        ajustes.MODELOS = fichero
        with io.open(fichero, 'w', encoding='utf-8') as f:
            json.dump({'carpeta': 'modelos', 'preferidos': ['b.gguf'],
                       'modelos': {'b.gguf': {'nombre': 'Modelo B', 'motor': r'bin\servidor.exe', 'mas': '-t 4', 'contexto': 4096,
                                              'ojos': r'ojos\b.mmproj'}}}, f)

        print('== la orden del motor')
        visto = []
        era_arranca, era_vivo = motor.arranca, motor.vivo
        motor.arranca = lambda orden, plazo=420, log=None: (visto.append((orden, log)), True)[1]
        motor.vivo = lambda base=None: (False, None)
        ok = caja.levanta_motor()
        motor.arranca, motor.vivo = era_arranca, era_vivo
        orden = visto[0][0] if visto else []
        anota('levanta_motor pide arrancar el motor', ok and len(visto) == 1, visto)
        anota('con el llama-server de la ficha, relativo a la carpeta de modelos', orden[:1] == [os.path.join(BASE, 'modelos', 'bin', 'servidor.exe')], orden[:1])
        par = dict(zip(orden, orden[1:]))
        anota('con el modelo, el puerto y el contexto de la ficha', par.get('-m') == b and par.get('--port') == str(puerto) and par.get('-c') == '4096', par)
        anota('con sus ojos y sus opciones', par.get('--mmproj') == os.path.join(BASE, 'modelos', 'ojos', 'b.mmproj') and par.get('-t') == '4', orden)
        anota('el registro del motor va a las sesiones de la caja', visto and visto[0][1] == os.path.join(caja.SESIONES, 'motor.log'), visto and visto[0][1])

        print('== encender y apagar por el PID')
        falso = os.path.join(BASE, 'falso.py')
        with io.open(falso, 'w', encoding='utf-8') as f:
            f.write(FALSO)
        t0 = time.time()
        ok = motor.arranca([sys.executable, '-I', falso, str(puerto)], plazo=30, log=os.path.join(BASE, 'falso.log'))
        anota('arranca espera a que conteste', ok and motor.vivo() == (True, 'falso.gguf'), (ok, motor.vivo(), round(time.time() - t0, 1)))
        pid = int(io.open(motor.PID, encoding='utf-8').read().split()[0]) if os.path.exists(motor.PID) else 0
        anota('y deja apuntado su PID', pid > 0, pid)
        anota('lo que declara: contexto, capacidades y ojos', caja.contexto_motor() == 4096 and motor.capacidades() == {'completion', 'multimodal'},
              (caja.contexto_motor(), motor.capacidades()))
        anota('apaga cierra el que encendio', motor.apaga() is True and not os.path.exists(motor.PID), os.path.exists(motor.PID))
        fin = time.time() + 15
        while time.time() < fin and pasarela.ocupado('127.0.0.1', puerto):
            time.sleep(0.3)
        anota('y el puerto queda libre', not pasarela.ocupado('127.0.0.1', puerto))
        anota('sin nada apuntado, apaga no hace nada', motor.apaga() is False)

        otro = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'], creationflags=0x08000000)
        procesos.append(otro)
        with io.open(motor.PID, 'w', encoding='utf-8') as f:
            f.write('%d 12345\n' % otro.pid)                # el PID es de otro proceso: nacio a otra hora
        anota('un PID apuntado que ya es de otro proceso no se toca', motor.apaga() is False and otro.poll() is None, otro.poll())
        corto = motor.arranca([sys.executable, '-I', '-c', 'import sys; sys.exit(3)'], plazo=20, log=os.path.join(BASE, 'corto.log'))
        anota('si el motor se para al arrancar, arranca dice que no y no deja PID', corto is False and not os.path.exists(motor.PID), corto)

        print('== servicios protegidos')
        u401, s1 = sirve(401)
        u403, s2 = sirve(403)
        u200, s3 = sirve(200)
        cerrado = 'http://127.0.0.1:%d/control' % libre()
        ajustes.SERVICIOS_PROTEGIDOS[:] = []
        anota('sin servicios que proteger, la caja esta cerrada', caja.caja_cerrada())
        ajustes.SERVICIOS_PROTEGIDOS[:] = [u401, u403, cerrado]
        anota('401, 403 y un puerto sin nadie: cerrada', caja.abierto() == '', caja.abierto())
        ajustes.SERVICIOS_PROTEGIDOS.append(u200)
        anota('uno que contesta 200 sin clave: abierta, y dice cual', caja.abierto() == u200 and not caja.caja_cerrada(), caja.abierto())
        ajustes.SERVICIOS_PROTEGIDOS[:] = []
        for s in (s1, s2, s3):
            s.shutdown()

        print('== carpetas y red')
        datos = ajustes.DATOS
        anota('una carpeta de proyectos se puede abrir', caja.carpeta_permitida(os.path.join(datos, 'proyectos', 'x'))[0])
        anota('una de los bancos tambien', caja.carpeta_permitida(os.path.join(datos, 'bancos', 'encargos', 'x'))[0])
        for que, r in (('la carpeta de datos, que contiene las sesiones', datos), ('una sesion', os.path.join(datos, 'sesiones', 'x')),
                       ('la propia caja', AQUI), ('una carpeta de CAJA_PROTEGIDAS', os.path.join(BASE, 'secreto', 'y')),
                       ('la raiz de una unidad', os.path.splitdrive(AQUI)[0] + '\\')):
            ok, motivo = caja.carpeta_permitida(r)
            anota('no se abre sobre %s' % que, not ok, (r, motivo))
        anota('por defecto la caja busca el motor en host.wslc.internal', caja.motor_host('172.16.0.1') == 'host.wslc.internal')
        caja.MOTOR_HOST = 'switch'
        anota('con «switch», en la IP de la pasarela', caja.motor_host('172.16.0.1') == '172.16.0.1')
        caja.MOTOR_HOST = ajustes.MOTOR_HOST
        anota('la zona horaria de la caja es la local', caja.zona().startswith('LOCAL'), caja.zona())

        print('== wslc')
        llamadas = []
        era_run, era_cont = pasarela.subprocess.run, pasarela.contenedores
        pasarela.subprocess.run = lambda *a, **k: llamadas.append(a[0])
        pasarela.contenedores = lambda: ['otro-programa']
        anota('con otro contenedor vivo, no se cierra la sesion de wslc', pasarela.cierra_wslc() is False and not llamadas, llamadas)
        pasarela.contenedores = lambda: None
        anota('si wslc no contesta, tampoco', pasarela.cierra_wslc() is False and not llamadas, llamadas)
        pasarela.contenedores = lambda: []
        anota('sin ninguno, si', pasarela.cierra_wslc() is True and len(llamadas) == 2, llamadas)
        pasarela.subprocess.run, pasarela.contenedores = era_run, era_cont
    finally:
        for p in procesos:
            if p.poll() is None:
                p.kill()
                p.wait(10)
        motor.apaga()
    shutil.rmtree(BASE, ignore_errors=True)
    print('%d de %d' % (sum(CASOS), len(CASOS)))
    return 0 if all(CASOS) else 1


if __name__ == '__main__':
    sys.exit(main())
