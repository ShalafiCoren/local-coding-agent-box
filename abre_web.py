# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES           abre una web escrita por el agente: motor, caja y ventana. Al cerrar la
                   ventana lo apaga todo
  POR QUE          la web la escribe un modelo con internet: corre DENTRO de la caja
  Web              el guion en un contenedor, publicado solo en 127.0.0.1
  SoloCaja         lo mismo que caja.Entorno, pero sin encender el modelo
  cerrojo()        un doble clic repetido no levanta dos motores
  ventana()        Chrome o Brave con perfil propio; vuelve cuando se cierra
  abre()           el recorrido entero
  con_aviso()      la ventanita «arrancando» mientras sube el motor
  prueba()         el recorrido con Chrome sin ventana, y los casos que tienen que fallar
  main()           linea de comandos

---

El agente vive en una caja Linux y no puede probar un `.bat` ni un `.ps1`: los que escribia no
arrancaban. El agente hace la web y la prueba en su caja; abrirla y cerrarla en Windows lo
hace esto.

**LA WEB NO CORRE EN WINDOWS.** La escribe un modelo que lee paginas de internet. Con
`python chat.py` en el host, cualquier cosa que escriba mañana en ese fichero tendria todo el
disco. Aqui corre en el mismo contenedor que el agente: ve su carpeta, el motor e internet, y
nada mas.

**DENTRO DE LA CAJA EL GUION ESCUCHA EN 0.0.0.0, Y ESO ES LO CORRECTO.** Si escuchara en el
127.0.0.1 del contenedor, Windows no llegaria. Quien cierra la puerta es `wslc run -p
127.0.0.1:puerto:puerto`. Medido: netstat enseña solo 127.0.0.1, y por la IP de la
red no contesta. El mismo `chat.py` lanzado a pelo en Windows escuchaba en 0.0.0.0, y el
cortafuegos deja entrar a python.exe en las redes privadas.

Lo del motor, la pasarela y el apagado es `caja.Entorno`, sin copiar nada. Si a este proceso
lo matan, la pasarela lo vigila y recoge (el contenedor se llama `caja-<PID>-…`).

**SI HAY OTRA CAJA ABIERTA, NO LE QUITA EL MOTOR**, y tampoco al reves: lo apaga la ultima que
sale. Se encarga la pasarela. Una web abierta sin motor no cuenta.

Lo usan los «Abrir ….lnk» que `caja.acceso` deja en cada carpeta cuando el
capataz entrega. Un `.html` suelto se sirve desde la caja con el servidor de Python: asi lo que
guarda en el navegador (un record) sigue ahi la proxima vez. Con `--sin-motor` no enciende el
modelo: un juego no lo necesita, y arranca en 3 s en vez de 20.

    pythonw -P abre_web.py <carpeta> <guion.py> --puerto 19270 --titulo "Mi chat"
    pythonw -P abre_web.py <carpeta> juego.html --sin-motor --titulo Naves
    python  -P abre_web.py <carpeta> <guion.py> --puerto 19270 --prueba
"""
import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zlib

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:                                  # con `-P` no entra solo
    sys.path.insert(0, AQUI)
import caja                                                            # noqa: E402
import pasarela                                                        # noqa: E402

NOWIN = 0x08000000
IMAGEN = caja.PERFILES['general']['imagen']
NAVEGADORES = [os.path.join(os.environ.get(v, ''), *r) for v, r in (
    ('ProgramFiles', ('Google', 'Chrome', 'Application', 'chrome.exe')),
    ('ProgramFiles(x86)', ('Google', 'Chrome', 'Application', 'chrome.exe')),
    ('ProgramFiles', ('BraveSoftware', 'Brave-Browser', 'Application', 'brave.exe')))]


class Web:
    """El guion del agente en un contenedor. Entra cuando la pagina contesta."""

    def __init__(self, carpeta, guion, puerto, ip, plazo=30, orden=None, solo=False):
        self.carpeta, self.guion, self.puerto, self.ip = carpeta, guion, puerto, ip
        self.plazo = plazo
        suelto = guion.lower().endswith(('.html', '.htm'))
        self.url = 'http://127.0.0.1:%d/%s' % (puerto, urllib.parse.quote(guion.replace('\\', '/')) if suelto and not orden else '')
        self.orden = (['bash', '-c', orden] if orden else ['python3', '-m', 'http.server', str(puerto), '--bind', '0.0.0.0']
                      if suelto else ['python3', '-u', '/work/' + guion])
        self.nombre = 'caja-%d-%s-%s' % (os.getpid(), 'solo' if solo else 'web', time.strftime('%H%M%S'))     # `solo`: no usa el motor
        self.log = os.path.join(caja.SESIONES, 'web-%d.log' % puerto)
        self.p = None

    def __enter__(self):
        os.makedirs(caja.SESIONES, exist_ok=True)
        with open(self.log, 'wb') as f:
            self.p = subprocess.Popen(
                [caja.WSLC, 'run', '--rm', '--name', self.nombre,
                 '-p', '127.0.0.1:%d:%d' % (self.puerto, self.puerto),
                 '-v', '%s:/work' % self.carpeta, '-w', '/work',
                 '-e', 'MOTOR=http://%s:%d/v1' % (self.ip, caja.PUERTO), '-e', 'PYTHONUSERBASE=/work/.py', '-e', 'TZ=' + caja.zona(),
                 IMAGEN, *self.orden],
                stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                creationflags=NOWIN)
        try:
            self._espera()
        except BaseException:
            self._para()
            raise
        return self

    def _espera(self):
        fin = time.time() + self.plazo
        while time.time() < fin:
            if self.p.poll() is not None:
                with open(self.log, encoding='utf-8', errors='replace') as f:
                    raise RuntimeError('%s se ha parado al arrancar:\n\n%s'
                                       % (self.guion, f.read().strip()[-700:] or '(sin mensaje)'))
            try:
                urllib.request.urlopen(self.url, timeout=2).read()
                return
            except Exception:                                          # noqa: BLE001
                time.sleep(0.4)
        raise RuntimeError('%s no contesta en el puerto %d a los %d s.\n\nDentro de la caja '
                           'tiene que escuchar en 0.0.0.0, no en 127.0.0.1.'
                           % (self.guion, self.puerto, self.plazo))

    def _para(self):
        subprocess.run([caja.WSLC, 'kill', self.nombre], capture_output=True,
                       creationflags=NOWIN)
        try:
            self.p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.p.kill()

    def __exit__(self, *_):
        self._para()
        try:                      # lo que escriba la web puede llevar la conversacion: no se guarda
            os.remove(self.log)
        except OSError:
            pass


class SoloCaja:
    """Sin motor ni pasarela: al salir cierra `wslc` si no queda otra caja."""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pasarela.cierra_wslc()


def cerrojo(puerto):
    """Un asa si soy el unico abriendo ese puerto; None si ya hay otro. Sin esto, dos dobles
    clics seguidos levantan dos motores: el puerto aun no esta ocupado mientras arranca."""
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    asa = k.CreateMutexW(None, False, 'Local\\abre_web_%d' % puerto)
    if ctypes.get_last_error() == 183:                                 # ERROR_ALREADY_EXISTS
        k.CloseHandle(ctypes.c_void_p(asa))
        return None
    return lambda: k.CloseHandle(ctypes.c_void_p(asa))


def ventana(url, titulo, extra=()):
    """El perfil propio hace que el proceso dure lo que la ventana. Sin `--disable-extensions`,
    una extension instalada por directiva puede abrir su propia pagina en la ventana."""
    exe = next((n for n in NAVEGADORES if os.path.isfile(n)), None)
    if not exe:
        raise RuntimeError('no encuentro Chrome ni Brave')
    perfil = os.path.join(caja.CONFIG, 'navegador', titulo)
    p = subprocess.Popen([exe, '--app=' + url, '--user-data-dir=' + perfil,
                          '--window-size=1100,900', '--disable-extensions', '--no-first-run',
                          '--no-default-browser-check', '--disable-background-mode', *extra])
    p.wait()
    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True,
                   creationflags=NOWIN)


def abre(carpeta, guion, puerto, titulo, durante=ventana, listo=lambda: None, orden=None, motor=True):
    """Motor, caja y ventana. `durante(url, titulo)` vuelve cuando se cierra la ventana."""
    carpeta = os.path.abspath(carpeta)
    ok, motivo = caja.carpeta_permitida(carpeta)
    if not ok:
        raise RuntimeError('la carpeta %s' % motivo)
    fuera = caja.abierto()
    if fuera:
        raise RuntimeError(caja.NO_CERRADA % (fuera, caja.AJUSTES_WSLC))
    if not os.path.isfile(os.path.join(carpeta, guion)):
        raise RuntimeError('no existe %s' % os.path.join(carpeta, guion))
    if pasarela.soy_admin():
        raise RuntimeError('esta ventana es de administrador, y desde ella no se ven las cajas. Ábrelo con su icono.')
    if caja.trabaja(carpeta):
        raise RuntimeError('el agente está cambiando %s ahora mismo. Ábrelo cuando termine: lo que guardes mientras tanto se podría perder.' % titulo)
    suelta = cerrojo(puerto)
    if suelta is None:
        raise RuntimeError('%s ya está abierto, o arrancando.' % titulo)
    try:
        if pasarela.ocupado('127.0.0.1', puerto):
            raise RuntimeError('otro programa usa ya el puerto %d' % puerto)
        with caja.Entorno(log=os.path.join(caja.SESIONES, 'pasarela.log')) if motor else SoloCaja():
            with Web(carpeta, guion, puerto, pasarela.ip_del_switch(), orden=orden, solo=not motor) as w:
                listo()
                durante(w.url, titulo)
    finally:
        if suelta:
            suelta()


def con_aviso(titulo, trabajo, sitio=None, motor=True):
    """Enseña «arrancando» hasta que `trabajo(listo)` llama a `listo`. Devuelve su error."""
    import tkinter as tk
    from tkinter import ttk
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)                 # letra nitida
    except Exception:                                                  # noqa: BLE001
        pass
    ya, fallo = threading.Event(), []

    def hilo():
        try:
            trabajo(ya.set)
        except Exception as e:                                         # noqa: BLE001
            fallo.append(e)
        finally:
            ya.set()
    t = threading.Thread(target=hilo)
    t.start()
    r = tk.Tk()
    r.title(titulo)
    r.resizable(False, False)
    r.protocol('WM_DELETE_WINDOW', lambda: None)
    m = ttk.Frame(r, padding=24)
    m.pack()
    ttk.Label(m, text=titulo, font=('Segoe UI', 14)).pack(anchor='w')
    ttk.Label(m, text='Arrancando el motor y la caja. Tarda unos 20 segundos.' if motor else 'Abriendo. Tarda unos 3 segundos.',
              font=('Segoe UI', 10)).pack(anchor='w', pady=(4, 12))
    b = ttk.Progressbar(m, mode='indeterminate', length=360)
    b.pack()
    b.start(12)
    r.update_idletasks()
    x, y = sitio or ((r.winfo_screenwidth() - r.winfo_reqwidth()) // 2,
                     (r.winfo_screenheight() - r.winfo_reqheight()) // 2)
    r.geometry('+%d+%d' % (x, y))

    def mira():
        if ya.is_set():
            r.destroy()
        else:
            r.after(200, mira)
    mira()
    r.mainloop()
    t.join()
    return fallo[0] if fallo else None


def _escuchan(puerto):
    out = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True,
                         creationflags=NOWIN).stdout
    return sorted({x.split()[1] for x in out.splitlines()
                   if 'LISTENING' in x and x.split()[1].endswith(':%d' % puerto)})


def prueba(carpeta, guion, puerto, orden=None, motor=True):
    """Con el motor de verdad (salvo `--sin-motor`) y Chrome sin ventana. Al acabar, todo como estaba."""
    casos = []
    antes = caja.motor.vivo()[0]

    def anota(que, ok, dato=''):
        casos.append(bool(ok))
        print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % dato if dato else ''))

    def falla_con(trozo, carpeta_, guion_, plazo=8):
        try:
            with Web(carpeta_, guion_, puerto, '0.0.0.0', plazo=plazo, solo=not motor):
                return False, 'ha arrancado'
        except RuntimeError as e:
            return trozo in str(e), ' '.join(str(e).split())[:90]

    # LOS QUE TIENEN QUE FALLAR, sin motor. Si estos salieran bien, la prueba no mediria nada.
    with tempfile.TemporaryDirectory(dir=caja.CONFIG) as d:
        with open(os.path.join(d, 'roto.py'), 'w', encoding='utf-8') as f:
            f.write('import no_existe_este_modulo\n')
        with open(os.path.join(d, 'solo_dentro.py'), 'w', encoding='utf-8') as f:
            f.write('import http.server as h\n'
                    'h.HTTPServer(("127.0.0.1", %d), h.SimpleHTTPRequestHandler)'
                    '.serve_forever()\n' % puerto)
        anota('un guion roto da su error', *falla_con('no_existe_este_modulo', d, 'roto.py'))
        anota('uno que escucha en 127.0.0.1 dentro de la caja avisa de 0.0.0.0',
              *falla_con('0.0.0.0', d, 'solo_dentro.py'))
    uno = cerrojo(puerto)
    anota('un segundo doble clic no pasa', uno and cerrojo(puerto) is None)
    if uno:
        uno()

    def mira(url, titulo):
        pag = urllib.request.urlopen(url, timeout=10).read().decode('utf-8', 'replace')
        anota('la pagina abre y tiene algo dentro', len(pag) > 200 and '<' in pag, '%d bytes' % len(pag))
        anota('escucha solo en 127.0.0.1', _escuchan(puerto) == ['127.0.0.1:%d' % puerto],
              ' '.join(_escuchan(puerto)))
        if os.path.basename(guion) == 'chat.py':         # un chat con la ruta /chat
            pet = urllib.request.Request(
                url + 'chat', data=json.dumps({'message': '¿Cuánto es 17 por 23?'}).encode('utf-8'),
                headers={'Content-Type': 'application/json'})
            t0 = time.time()
            r = json.loads(urllib.request.urlopen(pet, timeout=120).read().decode('utf-8'))
            anota('el modelo contesta 391', '391' in r.get('response', ''),
                  '%.1f s' % (time.time() - t0))
        # Chrome sin ventana: se comprueba que `ventana` espera, y que al morir se sigue.
        fuera = threading.Timer(6, lambda: subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "
             "'navegador.prueba-abre-web' -and $_.Name -match 'chrome|brave' } | "
             "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -EA SilentlyContinue }"],
            capture_output=True, creationflags=NOWIN))
        fuera.start()
        t0 = time.time()
        ventana(url, 'prueba-abre-web', extra=('--headless=new',))
        fuera.join()
        anota('la ventana dura hasta que se cierra', 5 < time.time() - t0 < 25,
              '%.1f s' % (time.time() - t0))

    t0 = time.time()
    e = con_aviso('Prueba', lambda listo: abre(carpeta, guion, puerto, 'prueba-abre-web',
                                               durante=mira, listo=listo, orden=orden, motor=motor), motor=motor, sitio=(-4000, -4000))
    anota('el recorrido entero acaba sin error', e is None, str(e or '%.0f s' % (time.time() - t0)))
    anota('el puerto de la web queda libre', not _escuchan(puerto))
    anota('el motor queda como estaba', caja.motor.vivo()[0] == antes, 'vivo' if antes else 'apagado')
    anota('no queda ningun contenedor mio',
          not [n for n in pasarela.cajas() if n.startswith('caja-%d-' % os.getpid())])
    pasarela.cierra_wslc()
    shutil.rmtree(os.path.join(caja.CONFIG, 'navegador', 'prueba-abre-web'), ignore_errors=True)
    print('%d de %d' % (sum(casos), len(casos)))
    return 0 if all(casos) else 1


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('carpeta', help='la carpeta del agente')
    ap.add_argument('guion', help='el .py de la web, desde esa carpeta')
    ap.add_argument('--puerto', type=int, default=0, help='sin el, uno fijo por carpeta')
    ap.add_argument('--orden', help='como arranca; por defecto, python3 <guion>')
    ap.add_argument('--sin-motor', action='store_true', help='no enciende el modelo de lenguaje')
    ap.add_argument('--titulo', default='Web del agente')
    ap.add_argument('--prueba', action='store_true')
    a = ap.parse_args()
    a.puerto = a.puerto or 20000 + zlib.crc32(os.path.abspath(a.carpeta).lower().encode()) % 10000
    if a.prueba:
        return prueba(a.carpeta, a.guion, a.puerto, a.orden, not a.sin_motor)
    e = con_aviso(a.titulo, lambda listo: abre(a.carpeta, a.guion, a.puerto, a.titulo, listo=listo,
                                               orden=a.orden, motor=not a.sin_motor), motor=not a.sin_motor)
    if e:
        ctypes.windll.user32.MessageBoxW(0, str(e), a.titulo, 0x10 | 0x10000)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
