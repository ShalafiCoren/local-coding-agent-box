# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        bucle agentico: el modelo local recibe un encargo y usa herramientas hasta acabar
  POR QUE       ver si el modelo local saca un proyecto real, no una tirada suelta
  escribe_fichero()  crea o reemplaza un fichero, en recinto cerrado al proyecto
  cambia_texto()     cambia un trozo exacto de un fichero; para corregir sin reescribir
  lee_fichero()      devuelve el contenido de un fichero
  lista_ficheros()   lista lo que hay en el proyecto
  ejecuta()          un comando de shell con el proyecto como cwd
  una_vuelta()  una peticion con tools; devuelve el mensaje del asistente
  corre()       el bucle: tool_call -> ejecuta -> devuelve el resultado -> repite
  asegura_motor()  arranca el motor si no responde; no se fia de que el puerto conteste
  prueba()      control sin modelo: el ciclo escribe y ejecuta en un dir temporal, que borra al terminar
  main()        la linea de comandos

---

**ESTO CORRE EN EL HOST, SIN CAJA.** Es el bucle mas sencillo, para ver si el modelo saca un
proyecto real. `ejecuta` lanza ordenes de shell con los permisos de quien lo arranca:
`_seguro` solo frena las rutas de los ficheros, no lo que haga una orden. Para trabajo de
verdad, `caja.py`.

**EL MOTOR PUEDE SER DE OTRO.** Este arnes enciende el motor con `caja.levanta_motor()` SOLO
si no hay nadie sirviendo, y lo apaga al salir SOLO si lo encendio el. Si ya sirve, se
reutiliza: no se arranca un segundo.

**EL REGISTRO ES TECNICO**: que herramienta, codigos de salida, tiempos. Va al fichero de
`--log`, para mirarlo si algo falla; `--charla` guarda ademas la conversacion entera.

**RECINTO PARA LOS FICHEROS.** escribe_fichero y lee_fichero no salen del dir del proyecto
(`_seguro`). `ejecuta` corre con el proyecto como directorio de trabajo. No hay herramienta
de red: una app local no la necesita.

    python -P agente.py --proy prueba-app --encargo "@encargo.md" --log registro.json
    python -P agente.py --prueba        # control: un ciclo escribe+ejecuta sin modelo
"""
import argparse
import io
import json
import os
import subprocess
import sys
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:                                  # con `-P` no entra sola
    sys.path.insert(0, AQUI)
import motor                                                           # noqa: E402

PROY = None                                      # lo fija main; las herramientas lo usan


def _seguro(ruta):
    """La ruta no sale del proyecto. Sin esto, el modelo escribe donde quiera."""
    base = os.path.abspath(PROY)
    full = os.path.abspath(os.path.join(base, ruta))
    if full != base and not full.startswith(base + os.sep):
        raise ValueError('ruta fuera del proyecto: %s' % ruta)
    return full


def escribe_fichero(ruta, contenido):
    full = _seguro(ruta)
    d = os.path.dirname(full)
    if d:
        os.makedirs(d, exist_ok=True)
    io.open(full, 'w', encoding='utf-8', newline='\n').write(contenido)
    return {'ok': True, 'ruta': ruta, 'bytes': len(contenido.encode('utf-8'))}


def cambia_texto(ruta, busca, pon):
    """Cambia un trozo exacto de un fichero. Para corregir sin reescribirlo entero.

    Medido: para arreglar dos caracteres, el modelo reescribia el fichero completo y tardaba
    144 s. A 6 tok/s, lo que cuesta es lo que escribe.
    """
    full = _seguro(ruta)
    if not os.path.exists(full):
        return {'ok': False, 'error': 'no existe'}
    txt = io.open(full, encoding='utf-8', errors='replace').read()
    n = txt.count(busca)
    if n == 0:
        return {'ok': False, 'error': 'el texto de "busca" no aparece tal cual en el fichero; '
                                      'copialo exacto, con sus espacios'}
    if n > 1:
        return {'ok': False, 'error': 'el texto de "busca" aparece %d veces; pon un trozo '
                                      'mas largo que solo aparezca una' % n}
    io.open(full, 'w', encoding='utf-8', newline='\n').write(txt.replace(busca, pon))
    return {'ok': True, 'ruta': ruta, 'cambios': 1}


def lee_fichero(ruta):
    full = _seguro(ruta)
    if not os.path.exists(full):
        return {'ok': False, 'error': 'no existe'}
    txt = io.open(full, encoding='utf-8', errors='replace').read()
    return {'ok': True, 'contenido': txt[:20000], 'cortado': len(txt) > 20000}


def lista_ficheros():
    out = []
    for r, _ds, fs in os.walk(PROY):
        for f in fs:
            out.append(os.path.relpath(os.path.join(r, f), PROY).replace('\\', '/'))
    return {'ok': True, 'ficheros': sorted(out)}


def ejecuta(comando, timeout=60):
    """Un comando de shell con el proyecto como cwd. Devuelve exit/stdout/stderr."""
    try:
        p = subprocess.run(comando, shell=True, cwd=PROY, capture_output=True,
                           text=True, timeout=timeout, encoding='utf-8', errors='replace')
        return {'ok': p.returncode == 0, 'exit': p.returncode,
                'stdout': (p.stdout or '')[-4000:], 'stderr': (p.stderr or '')[-4000:]}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error': 'timeout a los %d s' % timeout}


HERR = {
    'escribe_fichero': escribe_fichero,
    'cambia_texto': cambia_texto,
    'lee_fichero': lee_fichero,
    'lista_ficheros': lista_ficheros,
    'ejecuta': ejecuta,
}

TOOLS = [
    {'type': 'function', 'function': {
        'name': 'escribe_fichero',
        'description': 'Crea o reemplaza un fichero del proyecto con el contenido dado.',
        'parameters': {'type': 'object', 'properties': {
            'ruta': {'type': 'string', 'description': 'ruta relativa dentro del proyecto'},
            'contenido': {'type': 'string', 'description': 'el contenido completo del fichero'}},
            'required': ['ruta', 'contenido']}}},
    {'type': 'function', 'function': {
        'name': 'cambia_texto',
        'description': 'Cambia un trozo exacto de un fichero que ya existe. Usalo para '
                       'corregir: es mucho mas rapido que reescribir el fichero entero.',
        'parameters': {'type': 'object', 'properties': {
            'ruta': {'type': 'string', 'description': 'ruta relativa dentro del proyecto'},
            'busca': {'type': 'string', 'description': 'el trozo exacto que hay ahora; debe '
                                                       'aparecer una sola vez'},
            'pon': {'type': 'string', 'description': 'el texto que lo sustituye'}},
            'required': ['ruta', 'busca', 'pon']}}},
    {'type': 'function', 'function': {
        'name': 'lee_fichero',
        'description': 'Devuelve el contenido de un fichero del proyecto.',
        'parameters': {'type': 'object', 'properties': {
            'ruta': {'type': 'string'}}, 'required': ['ruta']}}},
    {'type': 'function', 'function': {
        'name': 'lista_ficheros',
        'description': 'Lista los ficheros que hay en el proyecto.',
        'parameters': {'type': 'object', 'properties': {}}}},
    {'type': 'function', 'function': {
        'name': 'ejecuta',
        'description': 'Ejecuta un comando de shell en la raiz del proyecto. Usalo para '
                       'comprobar lo que escribes: node, python, etc.',
        'parameters': {'type': 'object', 'properties': {
            'comando': {'type': 'string'}}, 'required': ['comando']}}},
]

SISTEMA = (
    'Eres un agente de programacion. Trabajas en un proyecto y tienes herramientas para '
    'escribir ficheros, leerlos, listarlos y ejecutar comandos de shell. Construye lo que '
    'te pidan paso a paso. Escribe el codigo con escribe_fichero y COMPRUEBALO con '
    'ejecuta antes de darlo por bueno; si un comando falla, lee el error y corrige. '
    'Para corregir un fichero que ya existe usa cambia_texto con el trozo exacto: no lo '
    'reescribas entero. '
    'Responde siempre en espanol. Cuando el proyecto este terminado y comprobado, escribe '
    'una ultima linea que empiece por "FIN:" con un resumen de que has hecho y como se '
    'abre o se ejecuta. No pidas permiso: actua con las herramientas.'
)


def una_vuelta(mensajes, timeout=900):
    cuerpo = {'messages': mensajes, 'tools': TOOLS, 'tool_choice': 'auto',
              'temperature': 0.3, 'max_tokens': 4096, 'stream': False}
    r = urllib.request.Request(motor.BASE + '/v1/chat/completions',
                               data=json.dumps(cuerpo).encode('utf-8'),
                               headers={'Content-Type': 'application/json'})
    d = json.loads(urllib.request.urlopen(r, timeout=timeout).read().decode('utf-8'))
    return d['choices'][0]['message']


def _corta(v):
    return v[:80] if isinstance(v, str) else v


def corre(encargo, tope=25, log=None, charla_log=None):
    mensajes = [{'role': 'system', 'content': SISTEMA},
                {'role': 'user', 'content': encargo}]
    reg = []
    firmas = []
    for i in range(tope):
        t0 = time.time()
        try:
            msg = una_vuelta(mensajes)
        except Exception as e:                                         # noqa: BLE001
            reg.append({'it': i, 'accion': 'ERROR', 'error': '%s: %s' % (type(e).__name__, e)})
            _vuelca(log, reg)
            return {'fin': 'ERROR: %s' % e, 'iteraciones': i, 'reg': reg}
        dt = round(time.time() - t0, 1)
        tcs = msg.get('tool_calls') or []
        am = {'role': 'assistant', 'content': msg.get('content') or ''}
        if tcs:
            am['tool_calls'] = tcs
        mensajes.append(am)
        if not tcs:
            texto = (msg.get('content') or '').strip()
            reg.append({'it': i, 's': dt, 'accion': 'texto', 'fin': texto[:300]})
            _vuelca(log, reg)
            _vuelca(charla_log, mensajes)
            return {'fin': texto, 'iteraciones': i + 1, 'reg': reg}
        firmas.append(json.dumps([[tc.get('function', {}).get('name'),
                                   tc.get('function', {}).get('arguments')] for tc in tcs]))
        for tc in tcs:
            nombre = tc.get('function', {}).get('name', '?')
            try:
                args = json.loads(tc.get('function', {}).get('arguments') or '{}')
            except Exception:                                          # noqa: BLE001
                args = {}
            fn = HERR.get(nombre)
            if fn is None:
                res = {'ok': False, 'error': 'herramienta desconocida: %s' % nombre}
            else:
                try:
                    res = fn(**args)
                except Exception as e:                                 # noqa: BLE001
                    res = {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)}
            reg.append({'it': i, 's': dt, 'accion': nombre,
                        'args': {k: _corta(v) for k, v in args.items()}, 'ok': res.get('ok')})
            mensajes.append({'role': 'tool', 'tool_call_id': tc.get('id') or nombre,
                             'content': json.dumps(res, ensure_ascii=False)[:8000]})
        _vuelca(log, reg)
        _vuelca(charla_log, mensajes)
        if len(firmas) >= 3 and firmas[-1] == firmas[-2] == firmas[-3]:
            reg.append({'it': i, 'accion': 'CORTE', 'fin': 'misma accion 3 veces seguidas'})
            _vuelca(log, reg)
            return {'fin': '(cortado: repitio la misma accion 3 veces sin cerrar; la app '
                           'puede estar ya terminada, revisa los ficheros)',
                    'iteraciones': i + 1, 'reg': reg}
    _vuelca(log, reg)
    return {'fin': '(tope de %d iteraciones alcanzado)' % tope, 'iteraciones': tope, 'reg': reg}


def _vuelca(ruta, obj):
    if not ruta:
        return
    try:
        d = os.path.dirname(ruta)
        if d:
            os.makedirs(d, exist_ok=True)
        io.open(ruta, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(obj, ensure_ascii=False, indent=2))
    except Exception:                                                  # noqa: BLE001
        pass


def prueba():
    """Control sin modelo: el ciclo escribe y ejecuta de verdad en un dir temporal. Al terminar lo borra."""
    global PROY
    import shutil
    import tempfile
    PROY = tempfile.mkdtemp(prefix='agente-prueba-')
    try:
        return _prueba()
    finally:
        shutil.rmtree(PROY, ignore_errors=True)


def _prueba():
    r1 = escribe_fichero('hola.py', 'print("OK-CONTROL")\n')
    r2 = ejecuta('python -P hola.py')
    r3 = lista_ficheros()
    # cambia_texto: cambia cuando el trozo es unico, y se niega si falta o si se repite
    c1 = cambia_texto('hola.py', 'OK-CONTROL', 'CAMBIADO')
    c2 = ejecuta('python -P hola.py')
    c3 = cambia_texto('hola.py', 'NO-ESTA', 'x')
    escribe_fichero('dos.txt', 'a a')
    c4 = cambia_texto('dos.txt', 'a', 'b')
    cambio = (c1['ok'] and 'CAMBIADO' in c2.get('stdout', '') and not c3['ok']
              and not c4['ok'] and io.open(_seguro('dos.txt')).read() == 'a a')
    print('cambia_texto:', 'OK' if cambio else 'FALLA')
    ok = (r1['ok'] and r2['ok'] and 'OK-CONTROL' in r2['stdout']
          and 'hola.py' in r3['ficheros'] and cambio)
    print('escribe:', r1['ok'], '| ejecuta:', r2['ok'], r2.get('stdout', '').strip(),
          '| lista:', r3['ficheros'])
    try:
        escribe_fichero('../fuera.txt', 'x')
        print('RECINTO ROTO: escribio fuera del proyecto')
        ok = False
    except ValueError:
        print('recinto: frena la escritura fuera  OK')
    print('CONTROL', 'OK' if ok else 'FALLA')
    return 0 if ok else 1


def _responde(timeout=12):
    """True solo si el motor contesta de verdad a una peticion de chat. Que el puerto conteste
    dio un falso positivo (socket abierto, API caida), asi que mido la capa que de verdad uso.
    """
    cuerpo = {'messages': [{'role': 'user', 'content': 'di ok'}], 'max_tokens': 1,
              'stream': False}
    try:
        r = urllib.request.Request(motor.BASE + '/v1/chat/completions',
                                   data=json.dumps(cuerpo).encode('utf-8'),
                                   headers={'Content-Type': 'application/json'})
        d = json.loads(urllib.request.urlopen(r, timeout=timeout).read().decode('utf-8'))
        return bool(d.get('choices'))
    except Exception:                                                  # noqa: BLE001
        return False


def asegura_motor(plazo=300):
    """True si levanto yo el motor (hay que apagarlo al salir), False si lo reutilizo.
    No se fia de que el puerto conteste: enciende el motor y espera a una RESPUESTA real."""
    if _responde():
        print('reutilizo el motor que ya responde en %s' % motor.BASE)
        return False
    print('%s no responde; enciendo el motor...' % motor.BASE)
    sys.stdout.flush()
    import caja                                                        # noqa: E402
    antes = motor.vivo()[0]                  # contesta /health pero no el chat: es de otro, no se apaga
    if not caja.levanta_motor(plazo):
        raise RuntimeError('el motor no arranca; mira %s' % os.path.join(caja.SESIONES, 'motor.log'))
    fin = time.time() + plazo
    while time.time() < fin:
        if _responde():
            return not antes
        time.sleep(4)
    if not antes:
        motor.apaga()
    raise RuntimeError('el motor no respondio tras %d s' % plazo)


def main():
    global PROY
    ap = argparse.ArgumentParser()
    ap.add_argument('--prueba', action='store_true')
    ap.add_argument('--proy')
    ap.add_argument('--encargo', help='texto, o @fichero')
    ap.add_argument('--tope', type=int, default=25)
    ap.add_argument('--log')
    ap.add_argument('--charla')
    a = ap.parse_args()
    if a.prueba:
        return prueba()
    if not a.proy or not a.encargo:
        ap.error('hacen falta --proy y --encargo')
    enc = a.encargo
    if enc.startswith('@'):
        enc = io.open(enc[1:], encoding='utf-8').read()
    PROY = a.proy
    os.makedirs(PROY, exist_ok=True)
    mio = asegura_motor()
    t0 = time.time()
    try:
        r = corre(enc, tope=a.tope, log=a.log, charla_log=a.charla)
    finally:
        if mio:
            print('apago el motor que encendi')
            motor.apaga()
    r['segundos_total'] = round(time.time() - t0, 1)
    print(json.dumps({'iteraciones': r['iteraciones'], 'segundos': r['segundos_total'],
                      'fin': r['fin'][:600]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    sys.exit(main())
