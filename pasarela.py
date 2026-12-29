# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES           reenvia UN puerto del host a la red de los contenedores, y nada mas
  POR QUE          con «hostLoopback: none», el contenedor solo llega a lo que se publica aqui
  ip_del_switch()  la IP de «vEthernet (Default Switch)», que cambia en cada arranque
  ocupado()        si alguien ya escucha ahi; en Windows el bind no falla aunque lo haya
  tubo()           copia bytes en una direccion hasta que un lado cierra
  atiende()        une una conexion entrante con el destino y la apunta en el log
  vive()           si un proceso sigue vivo, por su PID
  contenedores()   los nombres enteros de todos los contenedores vivos
  cajas()          los de la caja: caja-*
  otras()          las cajas que usan el motor y no son de este PID
  huerfanas()      para las cajas cuyo caja.py ya no existe
  cierra_wslc()    cierra la sesion de wslc si no queda ningun contenedor
  soy_admin()      ¿esta consola es de administrador? Desde ella no se ven las cajas normales
  recoge()         lo que la caja hace al cerrarse bien, para cuando se cierra mal
  prueba()         control: un servidor de eco detras de la pasarela devuelve lo enviado
  main()           linea de comandos

---

**LO MEDIDO, Y POR ESO EXISTE.** Un contenedor de `wslc` con los ajustes de fabrica llega al
loopback del host por `host.wslc.internal` (169.254.73.254). Un servicio local que rechaza ese
nombre pero se fia de la cabecera `Host: 127.0.0.1:<puerto>` le contesta como si la peticion
viniera del propio equipo. O sea: un agente en el contenedor puede usar lo que escuche en el
127.0.0.1 del host.

Con `session.hostLoopback: none` en `%LOCALAPPDATA%\wslc\settings.yaml` el contenedor ya
no llega al loopback, ni por nombre, ni por IP, ni con la cabecera falsa. Si llega a un
servicio que escuche en la IP del Default Switch. Esta pasarela publica ahi UN puerto —el
del motor— y nada mas. Lo demas sigue en 127.0.0.1 y fuera de su alcance. La caja la usa
para llegar al motor con `CAJA_MOTOR_HOST=switch`.

Vive mientras dura la tarea: quien la lanza la para al terminar.

**Y ADEMAS VIGILA A QUIEN LA LANZA (`--vigila PID`).** Al cerrar la ventana, Windows corta
`caja.py` sin dejarle recoger, y el motor (con la tarjeta cogida), esta pasarela y el
contenedor seguian vivos. La pasarela sobrevive al cierre porque va en otra
consola, asi que es ella la que recoge: si el PID vigilado desaparece, para los contenedores
`caja-<PID>-*`, apaga el motor si lo levanto la caja (`--apaga-motor`), cierra `wslc` si no
queda otra caja, y se va.

    python -P pasarela.py                         # <ip del switch>:8099 -> 127.0.0.1:8099
    python -P pasarela.py --puerto 8099 --log pasarela.log
    python -P pasarela.py --prueba
"""
import argparse
import asyncio
import ctypes
import io
import json
import os
import socket
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:                                  # con `-P` no entra sola
    sys.path.insert(0, AQUI)
import ajustes                                                         # noqa: E402

LOG = None


def _apunta(texto):
    linea = '%s %s' % (time.strftime('%H:%M:%S'), texto)
    print(linea, flush=True)
    if LOG:
        try:
            io.open(LOG, 'a', encoding='utf-8').write(linea + '\n')
        except OSError:
            pass


def ip_del_switch():
    """La IPv4 del adaptador «vEthernet (Default Switch)». None si no existe."""
    ps = ("(Get-NetIPAddress -InterfaceAlias 'vEthernet (Default Switch)' "
          "-AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress")
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True,
                             text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.splitlines()[0].strip() if out else None


def ocupado(ip, puerto):
    """True si ya contesta alguien en ip:puerto. En Windows un segundo bind no da error y
    las conexiones se reparten sin avisar, asi que se mira antes."""
    s = socket.socket()
    s.settimeout(0.8)
    try:
        return s.connect_ex((ip, puerto)) == 0
    finally:
        s.close()


async def tubo(lector, escritor, cuenta, clave):
    try:
        while True:
            b = await lector.read(65536)
            if not b:
                break
            cuenta[clave] += len(b)
            escritor.write(b)
            await escritor.drain()
    except (ConnectionError, OSError, asyncio.CancelledError):
        pass
    finally:
        try:
            escritor.close()
        except Exception:                                              # noqa: BLE001
            pass


def atiende(destino):
    async def conexion(cl_r, cl_w):
        quien = cl_w.get_extra_info('peername')
        try:
            de_r, de_w = await asyncio.open_connection('127.0.0.1', destino)
        except OSError as e:
            _apunta('RECHAZO %s: el destino 127.0.0.1:%d no contesta (%s)' % (quien, destino, e))
            cl_w.close()
            return
        cuenta = {'sube': 0, 'baja': 0}
        t0 = time.time()
        await asyncio.gather(tubo(cl_r, de_w, cuenta, 'sube'), tubo(de_r, cl_w, cuenta, 'baja'))
        _apunta('%s  %d B subidos, %d B bajados, %.1f s'
                % (quien[0] if quien else '?', cuenta['sube'], cuenta['baja'], time.time() - t0))
    return conexion


WSLC = ajustes.WSLC
NOWIN = 0x08000000


def vive(pid):
    """True si el proceso sigue vivo. Por la API de Windows: tasklist tarda medio segundo."""
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    h = k.OpenProcess(0x1000, False, int(pid))         # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5            # sin permiso para mirarlo: existe
    codigo = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(codigo))
    k.CloseHandle(h)
    return bool(ok) and codigo.value == 259             # STILL_ACTIVE


def soy_admin():
    """`wslc` separa imagenes y contenedores por nivel de permisos. Desde una consola de administrador no se
    encuentra la imagen del agente ni se ven sus cajas, y al salir se cerraria `wslc` creyendo que no queda
    nadie. Visto: WSLC_E_IMAGE_NOT_FOUND con la imagen hecha y otra caja trabajando."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def contenedores():
    """Nombres ENTEROS de todos los contenedores vivos, o None si wslc no contesta. La tabla de
    `wslc list` los recorta («caja-22020-prueba-0…») y con el nombre recortado `wslc kill` no para
    nada: la vigia anoto «paro 1 contenedor» y el contenedor siguio vivo. Se lee el JSON."""
    for _ in range(3):
        p = subprocess.run([WSLC, 'list', '--format', 'json'], capture_output=True, creationflags=NOWIN)
        if p.returncode == 0:
            break
        time.sleep(1)
    else:
        return None
    out, nombres = p.stdout.decode('utf-8', 'replace'), []
    for linea in out.splitlines():
        try:
            n = json.loads(linea).get('Names') or ''
        except ValueError:
            continue
        nombres += [x.strip() for x in n.split(',') if x.strip()]
    return nombres


def cajas():
    """Los contenedores de la caja (caja-*) vivos."""
    todos = contenedores()
    if todos is None:
        return ['caja-?']          # no contesta: no es lo mismo que «no hay ninguna», y con eso se apagaria todo
    nombres = [x for x in todos if x.startswith('caja-')]
    if os.environ.get('PASARELA_PRUEBA'):       # prueba_windows.py: solo las suyas, que puede haber otra trabajando
        nombres = [x for x in nombres if x.endswith('-prueba')]
    return nombres


def otras(pid):
    """Las cajas vivas que usan el motor y no son de ese PID. No cuentan las pruebas (`caja-9-...`) ni
    una web abierta sin motor (`-solo-`): por un juego abierto no se queda el modelo en la tarjeta."""
    return [n for n in cajas() if not n.startswith(('caja-%d-' % pid, 'caja-9-')) and '-solo-' not in n]


def huerfanas():
    """Para las cajas cuyo `caja.py` ya no existe, y devuelve sus nombres.

    La vigia las recoge si muere la caja, pero si muere el arbol entero de procesos muere con
    ella y el contenedor sigue dentro de la VM. Paso una vez: compartia con el
    siguiente la unica ranura del motor y cada respuesta tardaba cuatro veces mas. El PID va en
    el nombre; los de Windows son multiplos de 4, asi que `caja-9-...` (las pruebas) no es uno.
    """
    fuera = []
    for n in cajas():
        pid = n.split('-')[1]
        if pid.isdigit() and int(pid) % 4 == 0 and not vive(pid):
            subprocess.run([WSLC, 'kill', n], capture_output=True)
            fuera.append(n)
    if fuera:
        _apunta('cajas sin dueño, paradas: ' + ', '.join(fuera))
    return fuera


def recoge_suyas(pid):
    """Para los contenedores de esa caja y espera a que salgan de la lista. Devuelve cuantos."""
    suyas = [n for n in cajas() if n.startswith('caja-%d-' % pid)]
    for n in suyas:
        subprocess.run([WSLC, 'kill', n], capture_output=True)
    # `kill` vuelve antes de que el contenedor salga de la lista: sin esta espera, la sesion
    # de wslc no se cerraba porque «aun quedaba una caja».
    fin = time.time() + 15
    while suyas and time.time() < fin and any(n in cajas() for n in suyas):
        time.sleep(1)
    return len(suyas)


def cierra_wslc():
    """La VM de wslc se apaga sola a los 30 s, pero wslcsession.exe se queda vivo. Se cierra si no queda
    ninguna caja, ni ningun otro contenedor: la sesion de wslc puede ser de otros programas. True si la ha cerrado."""
    if cajas() or os.environ.get('PASARELA_PRUEBA'):
        return False
    if contenedores():
        return False
    subprocess.run([WSLC, 'system', 'session', 'terminate'], capture_output=True, creationflags=NOWIN)
    subprocess.run(['taskkill', '/IM', 'wslcsession.exe', '/F'], capture_output=True, creationflags=NOWIN)
    return True


def recoge(pid, apaga_motor):
    """Lo que hace `Entorno.__exit__` de caja.py, para cuando no llega a hacerlo. `apaga_motor`: si lo encendio la caja."""
    n = recoge_suyas(pid)
    cierra_wslc()
    _apunta('la caja %d se cerro sin recoger: paro %d contenedor(es)%s'
            % (pid, n, ' y el motor' if apaga_motor else ''))
    if apaga_motor:
        # Por su PID, no por el puerto: esta pasarela escucha en el mismo puerto en otra direccion,
        # y cerrar «lo que escucha en el puerto» se la llevaba a ella antes que al motor.
        import motor                                                   # noqa: E402
        motor.apaga()


async def _sirve(ip, puerto, destino, vigila=None, apaga_motor=False):
    srv = await asyncio.start_server(atiende(destino), ip, puerto)
    _apunta('pasarela %s:%d -> 127.0.0.1:%d%s' % (ip, puerto, destino,
            ', vigilando a %d' % vigila if vigila else ''))
    async with srv:
        if not vigila:
            await srv.serve_forever()
            return
        while vive(vigila):
            await asyncio.sleep(2)
        corre = asyncio.get_running_loop().run_in_executor
        await corre(None, recoge_suyas, vigila)
        # La ultima que sale apaga la luz. Si otra caja sigue usando este motor, se queda la
        # pasarela hasta que termine. Se mira dos veces: una que esta arrancando aun no tiene contenedor.
        libres = 0
        while libres < 2:
            await corre(None, huerfanas)       # una ventana cerrada con la X deja su caja: si no, contaria siempre
            libres = 0 if await corre(None, otras, vigila) else libres + 1
            if libres < 2:
                await asyncio.sleep(5)
        await corre(None, recoge, vigila, destino if apaga_motor else 0)


def prueba():
    """Un eco en 127.0.0.1 detras de la pasarela tiene que devolver lo enviado."""
    async def eco(r, w):
        w.write(await r.read(100))
        await w.drain()
        w.close()

    async def todo():
        s_eco = await asyncio.start_server(eco, '127.0.0.1', 0)
        p_eco = s_eco.sockets[0].getsockname()[1]
        s_pas = await asyncio.start_server(atiende(p_eco), '127.0.0.1', 0)
        p_pas = s_pas.sockets[0].getsockname()[1]
        r, w = await asyncio.open_connection('127.0.0.1', p_pas)
        w.write(b'hola-pasarela')
        await w.drain()
        vuelta = await asyncio.wait_for(r.read(100), 5)
        w.close()
        s_eco.close()
        s_pas.close()
        return vuelta

    vuelta = asyncio.run(todo())
    ok = vuelta == b'hola-pasarela'
    print('eco a traves de la pasarela:', vuelta, '->', 'OK' if ok else 'FALLA')
    return 0 if ok else 1


def main():
    global LOG
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--puerto', type=int, default=ajustes.PUERTO, help='puerto publicado en el switch')
    ap.add_argument('--destino', type=int, default=ajustes.PUERTO, help='puerto en 127.0.0.1')
    ap.add_argument('--log')
    ap.add_argument('--vigila', type=int, help='PID de caja.py: si desaparece, recoge y sale')
    ap.add_argument('--apaga-motor', action='store_true',
                    help='al recoger, apaga tambien el motor (lo levanto la caja)')
    ap.add_argument('--prueba', action='store_true')
    a = ap.parse_args()
    if a.prueba:
        return prueba()
    LOG = a.log
    ip = ip_del_switch()
    if not ip:
        _apunta('NO ARRANCO: no hay adaptador «vEthernet (Default Switch)»')
        return 1
    if ocupado(ip, a.puerto):
        _apunta('NO ARRANCO: ya escucha alguien en %s:%d' % (ip, a.puerto))
        return 1
    try:
        asyncio.run(_sirve(ip, a.puerto, a.destino, a.vigila, a.apaga_motor))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
