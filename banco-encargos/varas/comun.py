# -*- coding: utf-8 -*-
"""Lo comun de las varas. Corren en la caja, con el proyecto copiado en /work y /vara de solo
lectura. El agente no las ve nunca."""
import json, os, signal, subprocess, sys, time, urllib.request


# Con VARA_CAPTURAS=<carpeta>, despues de cada comprobacion se guarda una captura de la ultima pagina abierta.
# Es para la galeria (galeria.py): poner delante de una persona lo que se ve. La nota no cambia. Sin la variable, nada.
CAPTURAS = os.environ.get('VARA_CAPTURAS')
_PAGINAS = []
if CAPTURAS:
    try:
        from playwright.sync_api import Page as _Pagina
        _goto = _Pagina.goto

        def _apunta(self, *a, **k):
            if self not in _PAGINAS: _PAGINAS.append(self)
            return _goto(self, *a, **k)
        _Pagina.goto = _apunta
    except Exception:                                          # noqa: BLE001
        CAPTURAS = None


class Vara:
    def __init__(self, nombre):
        self.nombre, self.casos = nombre, []

    def mira(self, que, f, peso=1):
        """Pasa si `f` devuelve algo cierto. Una excepcion es un fallo, con su motivo."""
        try:
            r = f() if callable(f) else f
            ok, dato = (bool(r[0]), str(r[1])) if isinstance(r, tuple) else (bool(r), '')
        except Exception as e:                                         # noqa: BLE001
            ok, dato = False, '%s: %s' % (type(e).__name__, ' '.join(str(e).split())[:160])
        self.casos.append({'que': que, 'ok': ok, 'peso': peso, 'dato': dato[:220]})
        if CAPTURAS: self.foto(ok)
        print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % dato[:150] if dato else ''), flush=True)
        return ok

    def foto(self, ok):
        """Captura de la ultima pagina abierta que siga viva, con el numero de la comprobacion."""
        for pg in reversed(_PAGINAS):
            try:
                if pg.is_closed(): continue
                pg.screenshot(path=os.path.join(CAPTURAS, '%02d-%s.png' % (len(self.casos), 'ok' if ok else 'falla')), timeout=8000); return
            except Exception:                                  # noqa: BLE001
                continue

    def fin(self):
        t = sum(c['peso'] for c in self.casos); b = sum(c['peso'] for c in self.casos if c['ok'])
        print('RESULTADO ' + json.dumps({'vara': self.nombre, 'bien': b, 'total': t, 'casos': self.casos}, ensure_ascii=False))
        sys.exit(0 if b == t else 1)


def busca(nombre, raiz='/work'):
    """La ruta menos profunda de un fichero con ese nombre. Ignora lo apartado y lo interno."""
    mejor = None
    for d, ds, fs in os.walk(raiz):
        ds[:] = [x for x in ds if x not in ('node_modules', '.git', '.encargo', 'viejo', '.py', '__pycache__')]
        if nombre in fs:
            p = os.path.join(d, nombre)
            if mejor is None or p.count('/') < mejor.count('/'):
                mejor = p
    return mejor


class Servidor:
    def __init__(self, orden, cwd, puerto):
        self.orden, self.cwd, self.puerto, self.p = orden, cwd, puerto, None

    def sube(self, plazo=25):
        self.p = subprocess.Popen(self.orden, cwd=self.cwd, stdout=open('/tmp/servidor.log', 'ab'),
                                  stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        fin = time.time() + plazo
        while time.time() < fin:
            if self.p.poll() is not None:
                raise RuntimeError('se ha parado al arrancar: ' + open('/tmp/servidor.log', errors='replace').read()[-300:])
            try:
                urllib.request.urlopen('http://127.0.0.1:%d/' % self.puerto, timeout=3).read(); return True
            except Exception:                                          # noqa: BLE001
                time.sleep(0.3)
        raise RuntimeError('no contesta en %d s' % plazo)

    def baja(self):
        if self.p and self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGTERM)
            try:
                self.p.wait(6)
            except subprocess.TimeoutExpired:
                os.killpg(self.p.pid, signal.SIGKILL)
        time.sleep(0.5)
