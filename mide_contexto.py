# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        cuanto contexto aguanta el motor, y que cuesta en tarjeta y en velocidad
  POR QUE       el modelo puede admitir mas contexto del que usa la caja, y cada token cuesta tarjeta
  CONFIGS       las combinaciones de contexto y de cache que se miden
  carga()       enciende llama-server en el puerto de medida con una configuracion
  pide()        una peticion de chat, con sus tiempos
  mata()        cierra el servidor de medida, con su arbol
  vram()        MiB ocupados en la tarjeta, o None sin nvidia-smi
  tarjeta_libre()  si nadie mas usa la tarjeta; se mira antes de cada configuracion
  tokens_de()   los tokens de un texto, contados por el propio servidor
  relleno()     texto de relleno de N tokens con una «aguja» dentro
  buffers()     lo que dice el log de llama.cpp sobre la tarjeta y la cache
  mide()        una configuracion: carga, tarjeta, velocidad y, si se pide, la aguja
  main()        linea de comandos

---

Mide en su propio puerto (`CAJA_PUERTO_MEDIDA`, 8098) con el modelo de la caja (`CAJA_MODELO`,
o el que elige `motor.elegido()`), el llama-server y las opciones de su ficha, el razonamiento
apagado y una ranura. Mientras mide, la caja no arranca: los dos modelos no caben a la vez.

**La aguja es lo que decide**, no que arranque: un contexto que carga y en el que el modelo
no encuentra un dato escrito al principio no sirve para trabajar.

    python -P mide_contexto.py                  # las seis configuraciones
    python -P mide_contexto.py --aguja 100000   # tokens de relleno para la aguja
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:                                  # con `-P` no entra sola
    sys.path.insert(0, AQUI)
import ajustes                                                         # noqa: E402
import motor                                                           # noqa: E402

PUERTO = ajustes.PUERTO_MEDIDA
BASE = 'http://127.0.0.1:%d' % PUERTO
SALIDA = os.path.join(ajustes.DATOS, 'contexto.json')
AGUJA = 'La clave del almacén es MANDARINA-4821.'
NOWIN = 0x08000000

# (nombre, contexto, cache, aguja): la aguja solo en las que interesan, porque leer 100.000
# tokens cuesta unos 4 minutos por prueba.
CONFIGS = [
    ('32k-f16', 32768, 'f16', False),
    ('64k-f16', 65536, 'f16', False),
    ('128k-f16', 131072, 'f16', True),
    ('128k-q8', 131072, 'q8_0', False),
    ('256k-f16', 262144, 'f16', False),
    ('256k-q8', 262144, 'q8_0', True),
]


def vram():
    """MiB ocupados en la tarjeta, segun nvidia-smi. None si no esta o no contesta."""
    try:
        s = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=20, creationflags=NOWIN).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return int(s.splitlines()[0]) if s and s.splitlines()[0].strip().isdigit() else None


def carga(modelo, ctx, cache, log, plazo=900):
    """Enciende llama-server en PUERTO con esa configuracion. (proceso, segundos, MiB de tarjeta) si
    contesta a tiempo; (None, segundos, None) si no, y entonces ya lo ha cerrado."""
    f = motor.ficha(modelo)
    exe = f.get('motor') or ajustes.LLAMA_SERVER
    exe = motor.en_carpeta(exe) if os.path.dirname(exe) else exe        # sin carpeta: el del PATH
    orden = ([exe, '-m', modelo, '--host', '127.0.0.1', '--port', str(PUERTO), '-c', str(ctx), '-np', '1',
              '--jinja', '--reasoning', 'off', '--no-ui'] + (['-fa', 'on', '-ctk', cache, '-ctv', cache] if cache != 'f16' else [])
             + f.get('mas', '').split())
    t0 = time.time()
    with open(log, 'w', encoding='utf-8') as fl:
        fl.write(subprocess.list2cmdline(orden) + '\n')
        fl.flush()
        p = subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=fl, stderr=subprocess.STDOUT, creationflags=NOWIN)
    while p.poll() is None and time.time() - t0 < plazo:
        if motor.vivo(BASE)[0]:
            return p, round(time.time() - t0, 1), vram()
        time.sleep(1)
    mata(p)
    return None, round(time.time() - t0, 1), None


def pide(texto, tope=400, plazo=900):
    """Una peticion de chat al servidor de medida. {texto, tokens_entrada, lectura_por_s, gen_por_s}."""
    cuerpo = {'messages': [{'role': 'user', 'content': texto}], 'max_tokens': tope, 'temperature': 0, 'stream': False}
    r = urllib.request.Request(BASE + '/v1/chat/completions', data=json.dumps(cuerpo).encode('utf-8'),
                               headers={'Content-Type': 'application/json'})
    d = json.loads(urllib.request.urlopen(r, timeout=plazo).read().decode('utf-8'))
    t = d.get('timings') or {}
    return {'texto': d['choices'][0]['message'].get('content') or '',
            'tokens_entrada': (d.get('usage') or {}).get('prompt_tokens', t.get('prompt_n')),
            'lectura_por_s': round(t.get('prompt_per_second') or 0, 1),
            'gen_por_s': round(t.get('predicted_per_second') or 0, 1)}


def mata(p):
    """Cierra el servidor de medida y todo lo que cuelgue de el, por su PID."""
    if p is None or p.poll() is not None:
        return
    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=NOWIN)
    try:
        p.wait(30)
    except subprocess.TimeoutExpired:
        pass


def tokens_de(texto):
    """Tokens que cuenta el propio servidor de medida. Contar a ojo falla: con 20 tokens por frase
    supuestos, un tokenizador que cuenta cada cifra como un token hacia que el relleno de «100.000»
    pasara del contexto, y el servidor devolvia 400."""
    r = urllib.request.Request(BASE + '/tokenize', data=json.dumps({'content': texto}).encode('utf-8'),
                               headers={'Content-Type': 'application/json'})
    return len(json.loads(urllib.request.urlopen(r, timeout=120).read())['tokens'])


def relleno(tokens, calibra=True):
    """Frases variadas con numeros; la aguja va al 10 %. Con `calibra`, el tamaño se
    corrige con lo que cuenta el servidor, para quedarse cerca de `tokens`."""
    if calibra:
        muestra = relleno(2000, calibra=False)
        por_frase = tokens_de(muestra) / max(1, muestra.count('El registro'))
        n = max(1, int(tokens / por_frase))
    else:
        n = max(1, tokens // 20)
    frases = []
    for i in range(n):
        frases.append('El registro %d dice que la caja %d pesa %d kilos y salió el día %d '
                      'hacia el muelle %d.' % (i, (i * 7) % 997, (i * 13) % 89 + 1,
                                              i % 28 + 1, i % 12 + 1))
        if i == n // 10:
            frases.append(AGUJA)
    return ' '.join(frases)


def buffers(lineas):
    """Las lineas del log de llama.cpp que dicen donde va cada cosa."""
    out = []
    for l in lineas:
        if re.search(r'buffer size|offloaded \d+/\d+|n_ctx\b|failed|error', l, re.I):
            out.append(l.strip()[-150:])
    return out


def tarjeta_libre():
    """(True, '') si nadie mas usa la tarjeta: ni el motor de la caja, ni los programas de
    CAJA_PUERTOS_TARJETA, y menos de 2 GB ocupados. Se mira antes de cada configuracion: alguien
    puede abrir algo a mitad."""
    import socket
    for puerto in [ajustes.PUERTO] + ajustes.PUERTOS_TARJETA:
        s = socket.socket()
        s.settimeout(0.5)
        try:
            if s.connect_ex(('127.0.0.1', puerto)) == 0:
                return False, 'hay un programa en marcha en el puerto %d' % puerto
        finally:
            s.close()
    usado = vram()
    if usado is not None and usado > 2000:
        return False, 'la tarjeta tiene %d MiB ocupados' % usado
    return True, ''


def mide(modelo, nombre, ctx, cache, con_aguja, tokens_aguja):
    os.makedirs(ajustes.DATOS, exist_ok=True)
    log = os.path.join(ajustes.DATOS, 'servidor-contexto-%s.log' % nombre)
    proc, seg, mib = carga(modelo, ctx, cache, log)
    fila = {'config': nombre, 'ctx': ctx, 'cache': cache}
    try:
        if proc is None:
            fila['arranca'] = False
            fila['log'] = buffers(io.open(log, encoding='utf-8', errors='replace').read()
                                  .splitlines())[-6:]
            return fila
        fila.update({'arranca': True, 'carga_s': seg, 'vram_mib': mib})
        corta = pide('Escribe una lista de 15 herramientas de linea de comandos de '
                     'Linux, una por linea, con una frase cada una.')
        fila['gen_corta'] = corta['gen_por_s']
        if con_aguja:
            import urllib.error
            texto = relleno(tokens_aguja) + ('\n\n¿Cuál es la clave del almacén? Contesta '
                                             'solo con la clave.')
            t0 = time.time()
            try:
                r = pide(texto, tope=40)
                fila['aguja'] = {'tokens': r['tokens_entrada'],
                                 'segundos': round(time.time() - t0),
                                 'lectura_por_s': r['lectura_por_s'],
                                 'gen_por_s': r['gen_por_s'],
                                 'encuentra': 'MANDARINA-4821' in (r['texto'] or ''),
                                 'respuesta': (r['texto'] or '')[:80]}
            except urllib.error.HTTPError as e:
                # el motivo viene en el cuerpo; sin leerlo, un 400 no dice nada
                fila['aguja'] = {'error': '%d: %s' % (e.code, e.read().decode(
                    'utf-8', 'replace')[:200])}
        fila['log'] = buffers(io.open(log, encoding='utf-8', errors='replace').read()
                              .splitlines())[-8:]
    finally:
        mata(proc)
    return fila


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--aguja', type=int, default=100000, help='tokens de relleno')
    ap.add_argument('--solo', help='nombre de una configuracion')
    a = ap.parse_args()
    modelo = motor.elegido()
    if not modelo:
        print('No hay modelo: pon uno en %s (mira modelos.ejemplo.json), o su ruta en CAJA_MODELO.' % ajustes.MODELOS)
        return 1
    # se funde con lo ya medido: repetir una configuracion no borra las otras
    filas = []
    if os.path.exists(SALIDA):
        try:
            filas = json.load(io.open(SALIDA, encoding='utf-8')).get('filas') or []
        except ValueError:
            filas = []
    for nombre, ctx, cache, con_aguja in CONFIGS:
        if a.solo and nombre != a.solo:
            continue
        libre, motivo = tarjeta_libre()
        if not libre:
            print('PARO antes de %s: %s' % (nombre, motivo), flush=True)
            break
        f = mide(modelo, nombre, ctx, cache, con_aguja, min(a.aguja, ctx - 2000))
        filas = [x for x in filas if x.get('config') != nombre] + [f]
        print(json.dumps({k: v for k, v in f.items() if k != 'log'}, ensure_ascii=False),
              flush=True)
        io.open(SALIDA, 'w', encoding='utf-8').write(
            json.dumps({'cuando': time.strftime('%Y-%m-%d %H:%M:%S'), 'modelo': os.path.basename(modelo),
                        'filas': filas}, ensure_ascii=False, indent=1))
    print('escrito', SALIDA)
    return 0


if __name__ == '__main__':
    sys.exit(main())
