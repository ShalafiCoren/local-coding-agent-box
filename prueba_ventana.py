# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES      la prueba entera, como lo usa una persona: el menu, con el modelo de verdad
  Consola     una consola oculta: teclea en ella y lee lo que se ve, sin tocar su teclado ni su pantalla
  lee()       un fichero de texto, o nada si no esta
  main()      el recorrido y lo que tiene que pasar

---

Abre `caja.py --menu` en una consola de Windows que no se ve, crea una carpeta, hace una pregunta,
pide un programa con un tiempo puesto, añade algo mientras trabaja, espera el parte, pregunta por el
y sale. Todo lo demas se prueba por trozos; esto comprueba que los trozos juntos funcionan.

Tarda lo que diga el pedido mas unos diez minutos. El banco de encargos le cede la tarjeta.

    python -P prueba_ventana.py [minutos] [--cambio]       20 por defecto; con --cambio, pide otra cosa despues

`--cambio` pide algo que contradice lo anterior («con tres decimales», cuando las pruebas de antes miran
dos). Las pruebas viejas tienen que dejar paso, y lo demas seguir yendo. Son unos 30 minutos mas.
"""
import ctypes
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes as w

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import ajustes                                                          # noqa: E402
CASA = ajustes.DATOS
APARTE = os.path.join(tempfile.gettempdir(), 'prueba-ventana')          # lo de probar se aparta aqui al acabar
ULTIMA = os.path.join(APARTE, 'ultima-carpeta.txt')      # no la del usuario: si la prueba se corta, su menu abriria esta
k = ctypes.WinDLL('kernel32', use_last_error=True)
k.CreateFileW.restype = w.HANDLE
k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]


class _Tecla(ctypes.Structure):
    _fields_ = [('baja', w.BOOL), ('veces', w.WORD), ('vk', w.WORD), ('sc', w.WORD), ('car', w.WCHAR), ('ctrl', w.DWORD)]


class _Suceso(ctypes.Structure):
    _fields_ = [('tipo', w.WORD), ('tecla', _Tecla)]


class _Info(ctypes.Structure):
    _fields_ = [('tam', w._COORD), ('cursor', w._COORD), ('attr', w.WORD), ('ven', w.SMALL_RECT), ('max', w._COORD)]


class Consola:
    def __init__(self, orden, env):
        si = subprocess.STARTUPINFO()
        si.dwFlags, si.wShowWindow = subprocess.STARTF_USESHOWWINDOW, 0
        self.p = subprocess.Popen(orden, creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si, env=env)
        time.sleep(2)
        k.FreeConsole()
        if not k.AttachConsole(self.p.pid):
            raise ctypes.WinError(ctypes.get_last_error())
        self.ent, self.sal = (k.CreateFileW(n, 0xC0000000, 3, None, 3, 0, None) for n in ('CONIN$', 'CONOUT$'))

    def teclea(self, t, intro=True):
        for c in t + ('\r' if intro else ''):
            for baja in (1, 0):
                s = _Suceso(1, _Tecla(baja, 1, 13 if c == '\r' else 0, 28 if c == '\r' else 0, c, 0))
                n = w.DWORD()
                if not k.WriteConsoleInputW(w.HANDLE(self.ent), ctypes.byref(s), 1, ctypes.byref(n)):
                    raise ctypes.WinError(ctypes.get_last_error())
            time.sleep(.6 if c == '\r' else .02)

    def ve(self):
        i = _Info()
        # El identificador de pantalla se pide cada vez: el programa puede cambiar a otra.
        sal = k.CreateFileW('CONOUT$', 0xC0000000, 3, None, 3, 0, None)
        k.GetConsoleScreenBufferInfo(w.HANDLE(sal), ctypes.byref(i))
        out, ancho = [], i.tam.X
        for y in range(i.ven.Top, i.ven.Bottom + 1):
            b, n = ctypes.create_unicode_buffer(ancho + 1), w.DWORD()
            k.ReadConsoleOutputCharacterW(w.HANDLE(sal), b, ancho, w._COORD(0, y), ctypes.byref(n))
            out.append(b.value.rstrip())
        k.CloseHandle(w.HANDLE(sal))
        return '\n'.join(out)

    def espera(self, patron, seg):
        fin = time.time() + seg
        while time.time() < fin:
            if re.search(patron, self.ve()):
                return True
            if self.p.poll() is not None:
                return False
            time.sleep(1)
        return False


def lee(p):
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')          # type: ignore
    mins = next((int(x) for x in sys.argv[1:] if x.isdigit()), 20)
    nombre = 'prueba-ventana-' + time.strftime('%m%d%H%M')
    carpeta, enc = os.path.join(CASA, 'proyectos', nombre), os.path.join(CASA, 'encargos', nombre)
    casos = []
    os.makedirs(os.path.dirname(ULTIMA), exist_ok=True)

    def anota(que, ok, dato: object = ''):
        casos.append(bool(ok))
        print('%s  %s %s%s' % (time.strftime('%H:%M:%S'), 'OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:300] if not ok else ''), flush=True)

    c = Consola([sys.executable, '-P', os.path.join(AQUI, 'caja.py'), '--menu'], dict(os.environ, CAJA_SIN_AVISO='1', CAJA_ULTIMA=ULTIMA))
    try:
        anota('sale el menu', c.espera(r'0\s+Salir', 20), c.ve())
        c.teclea('1')
        c.espera('Nombre de la carpeta', 10)
        c.teclea(nombre)
        anota('arranca el motor y la conversacion', c.espera(r'/work = C:', 150), c.ve()[-600:])
        time.sleep(3)
        c.teclea('que puedes hacer?')
        time.sleep(4)
        c.espera(r'(?s)que puedes hacer\?.*\w{4,}.*\w{4,}', 60)
        time.sleep(15)
        print('--- lo que se ve tras la pregunta\n' + c.ve()[-1500:] + '\n---', flush=True)
        anota('una pregunta no lanza un encargo', not os.path.exists(os.path.join(enc, 'progreso.log')))
        c.teclea('hazme un programa de consola que pase grados centigrados a fahrenheit y al reves. dedicale %d minutos' % mins)
        t0 = time.time()
        while time.time() - t0 < 90 and 'PLAN' not in lee(enc + r'\progreso.log'):
            time.sleep(1)
        anota('el pedido se lo lleva el capataz', 'PLAN' in lee(enc + r'\progreso.log'), c.ve()[-600:])
        while time.time() - t0 < 900 and 'CONSTRUYE' not in lee(enc + r'\progreso.log'):
            time.sleep(2)
        anota('se ve por donde va', 'CONSTRUYE' in c.ve() or 'criterios' in c.ve(), c.ve()[-600:])
        plan = json.loads(lee(enc + r'\plan.json') or '{}')
        anota('coge el tiempo que pone el pedido', 'el pedido pone tiempo' in lee(enc + r'\progreso.log'), plan.get('tiempo'))
        suyo = carpeta + '\\lista del usuario ñ.txt'
        with open(suyo, 'w', encoding='utf-8') as f:          # lo que el deja en la carpeta mientras se trabaja
            f.write('pan, leche')
        c.teclea('que tambien admita kelvin')
        time.sleep(4)
        anota('lo que escribe mientras trabaja queda apuntado', 'kelvin' in lee(enc + r'\notas.md'))
        while time.time() - t0 < (mins + 25) * 60 and not os.path.exists(enc + r'\entrega.json') and c.p.poll() is None:
            time.sleep(3)
        dura = (time.time() - t0) / 60
        pro = lee(enc + r'\progreso.log')
        anota('entrega', os.path.exists(enc + r'\entrega.json'), pro[-500:])
        anota('lo añadido entra como criterio', 'EL USUARIO AÑADE' in pro and 'elvin' in lee(enc + r'\plan.json').lower().replace('kelvin', 'Kelvin'), pro[-300:])
        # A su hora, si lo pedido esta comprobado; si no, hasta la mitad mas (`_prorroga` en capataz.py).
        mas = max(10, mins / 2) + 4 if 'es la hora, y' in pro else 0
        anota('usa el tiempo que se le dio, y solo se pasa para comprobar lo pedido', mins - 6 <= dura <= mins + 6 + mas, '%.1f min' % dura)
        anota('lo que el usuario dejo en la carpeta sigue como estaba', lee(suyo) == 'pan, leche', os.listdir(carpeta))
        time.sleep(100)                          # las lecciones
        print('--- el parte en pantalla\n' + c.ve()[-1800:] + '\n---', flush=True)
        ent = lee(carpeta + r'\ENTREGA.md')
        anota('el parte sale en la conversacion', re.search(r'Encargo terminado', c.ve()), c.ve()[-400:])
        n = len(glob.glob(CASA + r'\encargos\%s\pruebas\*.py' % nombre))
        anota('hay parte y pruebas, y lo pedido funciona', ent.startswith('# ') and n >= 3 and 'No todo funciona' not in ent, '%d pruebas; %s' % (n, ent[:200]))
        c.teclea('como se usa?')
        time.sleep(30)
        print('--- lo que contesta\n' + c.ve()[-1500:] + '\n---', flush=True)
        anota('sabe contestar por lo que hizo', re.search(r'python3?\s+\S+\.py', c.ve()), c.ve()[-600:])
        if '--cambio' in sys.argv:
            c.teclea('ahora que el resultado salga con tres decimales')
            t0 = time.time()
            while time.time() - t0 < 3600 and len(json.loads(lee(enc + r'\estado.json') or '{}').get('entregables', [])) < 2 and c.p.poll() is None:
                time.sleep(5)
            e = json.loads(lee(enc + r'\estado.json') or '{}')
            print('--- el cambio, en %.0f min\n%s\n---' % ((time.time() - t0) / 60, lee(enc + r'\progreso.log').split('ENCARGO:')[-1][-2500:]), flush=True)
            anota('un cambio sobre lo entregado se entrega tambien', len(e.get('entregables', [])) == 2, lee(enc + r'\progreso.log')[-300:])
            o = subprocess.run([ajustes.WSLC, 'run', '--rm', '--name', 'caja-9-solo-mira', '-v', carpeta + ':/work:ro', '-w', '/work', ajustes.IMAGEN, 'sh', '-c', "printf '100 C\\nc\\nsalir\\nsalir\\n' | timeout 20 python3 %s" % ((e.get('entregables') or [{}])[-1].get('principal') or 'x.py')],
                               capture_output=True).stdout.decode('utf-8', 'replace')
            anota('y sale con tres decimales', re.search(r'\d,\d{3}\b', o), o)
            ent2 = lee(carpeta + r'\ENTREGA.md')
            anota('lo de antes sigue yendo, y el parte no dice que falle', 'No todo funciona' not in ent2 and lee(suyo) == 'pan, leche', ent2[:300])
            time.sleep(90)
            ent += '\n\n================ tras el cambio\n\n' + ent2
        c.teclea('/quit')
        try:
            c.p.wait(60)
        except subprocess.TimeoutExpired:
            pass
        if c.p.poll() is None:                   # «Intro para cerrar» de la despedida
            c.teclea('')
        try:
            c.p.wait(40)
        except subprocess.TimeoutExpired:
            pass
        anota('al salir se cierra', c.p.poll() is not None, c.ve()[-300:] if c.p.poll() is None else '')
        print('\n' + ent)
    finally:
        if c.p.poll() is None:
            subprocess.run(['taskkill', '/PID', str(c.p.pid), '/T', '/F'], capture_output=True)
        for q in ('proyectos', 'encargos', r'config\pi', 'sesiones'):      # lo de probar no se queda entre lo del usuario
            de, a = os.path.join(CASA, q, nombre), os.path.join(APARTE, nombre, q.replace('\\', '-'))
            if os.path.isdir(de):
                os.makedirs(os.path.dirname(a), exist_ok=True)
                try:
                    shutil.move(de, a)
                except OSError as e:
                    print('no he podido apartar %s: %s' % (de, e))
    print('%d de %d · queda en %s' % (sum(casos), len(casos), os.path.join(APARTE, nombre)))
    return 0 if all(casos) else 1


if __name__ == '__main__':
    sys.exit(main())
