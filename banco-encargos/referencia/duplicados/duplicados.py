#!/usr/bin/env python3
"""Busca ficheros duplicados por contenido. No borra nada: los mueve a _papelera y se puede deshacer."""
import argparse, collections, datetime, hashlib, json, os, sys

PAP, REG = '_papelera', 'registro.json'


def huella(p, todo=True):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        if not todo: h.update(f.read(65536)); return h.hexdigest()
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def grupos(raiz):
    tam, fallos = collections.defaultdict(list), []
    for d, ds, fs in os.walk(raiz):
        ds[:] = sorted(x for x in ds if not (d == raiz and x == PAP) and not os.path.islink(os.path.join(d, x)))
        for f in sorted(fs):
            p = os.path.join(d, f)
            if os.path.islink(p) or not os.path.isfile(p): continue
            n = os.path.getsize(p)
            if n: tam[n].append(p)                          # los vacios no ocupan: no se tocan
    out = []
    for n, ps in tam.items():
        for todo in (False, True):
            por = collections.defaultdict(list)
            if len(ps) < 2: break
            for p in ps:
                try: por[(huella(p, todo))].append(p)
                except OSError as e: fallos.append('%s: %s' % (p, e.strerror))
            if todo: out += [(n, g) for g in por.values() if len(g) > 1]
            else: ps = [p for g in por.values() if len(g) > 1 for p in g]
    return sorted(out, key=lambda x: -x[0] * (len(x[1]) - 1)), fallos


def h(n):
    for u in ('bytes', 'KB', 'MB', 'GB', 'TB'):
        if n < 1000 or u == 'TB': return ('%d %s' if u == 'bytes' else '%.1f %s') % (n, u)
        n /= 1000


def lee(raiz):
    try:
        with open(os.path.join(raiz, PAP, REG), encoding='utf-8') as f: return json.load(f)
    except FileNotFoundError: return []


def graba(raiz, reg):
    p = os.path.join(raiz, PAP, REG)
    with open(p + '.tmp', 'w', encoding='utf-8') as f: json.dump(reg, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(p + '.tmp', p)


def libre(p):
    if not os.path.lexists(p): return p
    b, e = os.path.splitext(p); i = 1
    while os.path.lexists('%s (%d)%s' % (b, i, e)): i += 1
    return '%s (%d)%s' % (b, i, e)


def mover(raiz, gs):
    os.makedirs(os.path.join(raiz, PAP), exist_ok=True); reg, n = lee(raiz), 0
    for _, g in gs:
        for p in g[1:]:
            if huella(p) != huella(g[0]): continue           # cambio mientras miraba: se queda
            r = os.path.relpath(p, raiz); dst = libre(os.path.join(raiz, PAP, r)); os.makedirs(os.path.dirname(dst), exist_ok=True)
            reg.append({'de': r, 'a': os.path.relpath(dst, raiz), 'cuando': datetime.datetime.now().isoformat(timespec='seconds')}); graba(raiz, reg)
            os.rename(p, dst); n += 1
    return n


def deshacer(raiz):
    reg, n, otros = lee(raiz), 0, []
    for x in reversed(list(reg)):
        a, de = os.path.join(raiz, x['a']), os.path.join(raiz, x['de'])
        if os.path.lexists(a):
            dst = libre(de); os.makedirs(os.path.dirname(dst), exist_ok=True); os.rename(a, dst); n += 1
            if dst != de: otros.append((x['de'], os.path.relpath(dst, raiz)))
        reg.remove(x); graba(raiz, reg)
    pap = os.path.join(raiz, PAP)
    if os.path.isdir(pap):
        if not reg and os.path.exists(os.path.join(pap, REG)): os.remove(os.path.join(pap, REG))
        for d, _, _ in os.walk(pap, topdown=False):
            try: os.rmdir(d)
            except OSError: pass
    return n, otros


def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('carpeta'); g = a.add_mutually_exclusive_group()
    g.add_argument('--mover', action='store_true', help='deja una copia de cada y manda el resto a CARPETA/_papelera'); g.add_argument('--deshacer', action='store_true', help='devuelve a su sitio lo que hay en _papelera')
    o = a.parse_args(); raiz = os.path.abspath(o.carpeta)
    if not os.path.isdir(raiz): print('No existe la carpeta: %s' % raiz, file=sys.stderr); return 2
    if o.deshacer:
        n, otros = deshacer(raiz); print('Devueltos a su sitio: %d' % n)
        for de, a2 in otros: print('  %s estaba ocupado; lo he dejado en %s' % (de, a2))
        return 0
    gs, fallos = grupos(raiz); pierdo = sum(n * (len(x) - 1) for n, x in gs)
    for n, x in gs:
        print('\n%d copias de %s' % (len(x), h(n)))
        for i, p in enumerate(x): print('  %s %s' % ('se queda ' if not i else 'duplicado', os.path.relpath(p, raiz)))
    print('\nEspacio perdido: %s (%d bytes) en %d duplicados' % (h(pierdo), pierdo, sum(len(x) - 1 for _, x in gs)) if gs else 'No hay duplicados.')
    for f in fallos: print('  no he podido leer %s' % f, file=sys.stderr)
    if o.mover and gs: print('Movidos a %s: %d. Para devolverlos: --deshacer' % (PAP, mover(raiz, gs)))
    return 0


if __name__ == '__main__': sys.exit(main())
