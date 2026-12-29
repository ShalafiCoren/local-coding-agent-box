# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES            el motor de la caja: un llama-server en 127.0.0.1:PUERTO del host
  BASE, PID         su direccion, y el fichero donde queda el PID del que arranca la caja
  vivo()            ¿contesta /health? -> (bool, id del modelo o None)
  capacidades()     lo que declara el servidor; 'multimodal' si tiene ojos
  props()           /props del servidor, o {}
  fichas()          la configuracion de modelos (modelos.json), o la vacia
  carpeta_modelos()  donde estan los .gguf
  en_carpeta()      una ruta de una ficha (motor, ojos), absoluta o relativa a esa carpeta
  elegido()         la ruta del modelo que se va a servir, o ''
  ficha()           los datos de un modelo en la configuracion
  arranca()         lanza el motor con una orden, apunta su PID y espera a que conteste
  apunta()          deja el PID y la hora en que nacio ese proceso
  apaga()           cierra el motor apuntado, con su arbol

---

**EL MOTOR SE APAGA POR SU PID, NO POR EL PUERTO.** La pasarela escucha en el mismo numero de
puerto en otra direccion: cerrar «lo que escuche en el puerto» se la llevaria tambien. El PID se
apunta en cuanto el proceso existe, antes de que conteste: si la ventana se cierra durante la
carga, la pasarela sabe a quien apagar.

**Y SE COMPRUEBA QUE SIGUE SIENDO EL MISMO.** Junto al PID va la hora en que nacio el proceso. Si
el motor murio y Windows dio ese numero a otro programa, la hora no casa y no se toca nada.

**UN FICHERO DE MODELOS ROTO DA ERROR.** Si no existe, no hay modelos configurados; si existe y no
se puede leer, se dice. Convertirlo en «no hay modelos» callado es un fallo que no da error.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:                                  # con `-P` no entra sola
    sys.path.insert(0, AQUI)
import ajustes                                                         # noqa: E402

BASE = 'http://127.0.0.1:%d' % ajustes.PUERTO
PID = os.path.join(ajustes.DATOS, 'motor.pid')
NOWIN = 0x08000000                                        # CREATE_NO_WINDOW
FUERA_DEL_JOB = 0x01000000                                # CREATE_BREAKAWAY_FROM_JOB


def _json(ruta, timeout=5, base=None):
    with urllib.request.urlopen((base or BASE) + ruta, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def vivo(base=None):
    """(True, id) si /health contesta 200. Mientras carga, llama-server da 503: eso es (False, None)."""
    try:
        urllib.request.urlopen((base or BASE) + '/health', timeout=3).read()
    except (urllib.error.URLError, OSError, ValueError):
        return False, None
    try:
        d = _json('/v1/models', base=base).get('data') or []
        return True, (d[0].get('id') if d else None)
    except Exception:                                                  # noqa: BLE001
        return True, None                                              # el nombre es un dato de mas


def capacidades(base=None):
    """Lo que declara el servidor en /v1/models y /props. Vacio si no contesta."""
    out = set()
    try:
        d = _json('/v1/models', base=base)
        for m in (d.get('models') or []) + (d.get('data') or []):
            out.update(m.get('capabilities') or [])
    except Exception:                                                  # noqa: BLE001
        return out
    if (props(base).get('modalities') or {}).get('vision'):
        out.add('multimodal')
    return out


def props(base=None):
    try:
        return _json('/props', base=base)
    except Exception:                                                  # noqa: BLE001
        return {}


def fichas():
    """{'carpeta', 'preferidos', 'modelos'} de ajustes.MODELOS. Sin fichero, vacia."""
    try:
        with open(ajustes.MODELOS, encoding='utf-8') as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError) as e:
        raise RuntimeError('no se puede leer %s: %s' % (ajustes.MODELOS, e)) from None
    for k, v in (('carpeta', ''), ('preferidos', []), ('modelos', {})):
        d.setdefault(k, v)
    return d


def carpeta_modelos(f=None):
    """CAJA_MODELOS_DIR, o la `carpeta` del fichero de modelos (relativa a ese fichero)."""
    f = fichas() if f is None else f
    c = os.path.expanduser(ajustes.MODELOS_DIR or f.get('carpeta') or '')
    if c and not os.path.isabs(c):
        c = os.path.join(os.path.dirname(os.path.abspath(ajustes.MODELOS)), c)
    return c


def en_carpeta(rel, f=None):
    if not rel:
        return ''
    rel = os.path.expanduser(rel)
    return rel if os.path.isabs(rel) else os.path.join(carpeta_modelos(f), rel)


def elegido():
    """El modelo que se sirve: CAJA_MODELO, o el primero de `preferidos` que este en el disco."""
    f = fichas()
    for m in [os.environ.get('CAJA_MODELO', '')] + list(f.get('preferidos') or []):
        p = en_carpeta(m, f)
        if p and os.path.isfile(p):
            return os.path.abspath(p)
    return ''


def ficha(nombre=None):
    """Los datos de un modelo, por el nombre de su fichero. {} si no esta en la configuracion."""
    nombre = nombre if nombre is not None else elegido()
    base = os.path.basename(str(nombre or '').replace('\\', '/'))
    return (fichas().get('modelos') or {}).get(base, {})


def _nacido(pid):
    """La hora de creacion del proceso, como numero; None si no existe o no se puede mirar."""
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    h = k.OpenProcess(0x1000, False, int(pid))                # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        t = [w.FILETIME() for _ in range(4)]
        if not k.GetProcessTimes(h, *(ctypes.byref(x) for x in t)):
            return None
        return (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime
    finally:
        k.CloseHandle(h)


def apunta(pid):
    os.makedirs(os.path.dirname(PID), exist_ok=True)
    with open(PID + '.tmp', 'w', encoding='utf-8') as f:
        f.write('%d %s\n' % (pid, _nacido(pid) or 0))
    os.replace(PID + '.tmp', PID)


def _olvida():
    try:
        os.remove(PID)
    except OSError:
        pass


def apaga():
    """Cierra el motor apuntado y todo lo que cuelgue de el. True si habia uno y era el mismo."""
    try:
        with open(PID, encoding='utf-8') as f:
            pid, nacido = (int(x) for x in f.read().split()[:2])
    except (OSError, ValueError):
        return False
    mismo = nacido and _nacido(pid) == nacido
    if mismo:
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True, creationflags=NOWIN)
    _olvida()
    return bool(mismo)


def arranca(orden, plazo=420, log=None):
    """Lanza el motor, apunta su PID y espera a que conteste. True si contesta a tiempo. Si no, lo
    cierra: un motor mudo no se queda con la tarjeta. Lo que dice queda en `log`."""
    if log:
        os.makedirs(os.path.dirname(log), exist_ok=True)
    p = None
    with open(log or os.devnull, 'w', encoding='utf-8') as f:
        f.write('%s  %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), subprocess.list2cmdline(orden)))
        f.flush()
        for banderas in (NOWIN | FUERA_DEL_JOB, NOWIN):          # fuera de un posible Job object de la ventana
            try:
                p = subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                                     creationflags=banderas)
                break
            except OSError as e:
                p, error = None, e
        if p is None:
            f.write('no se puede lanzar: %s\n' % error)
            return False
    apunta(p.pid)
    fin = time.time() + plazo
    while p.poll() is None and time.time() < fin:
        time.sleep(1)
        if vivo()[0]:
            return True
    if p.poll() is None:
        apaga()                                           # vivo y mudo: un plazo agotado no prueba que este roto
    else:
        _olvida()
    return False
