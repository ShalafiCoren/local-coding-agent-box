# -*- coding: utf-8 -*-
r"""Vuelve a pasar la vara de HOY de un encargo sobre lo que ya se midio, y lo apunta en `revaras.jsonl`.

    python -P revara.py semana informe                       # todas las carpetas de esos encargos
    python -P revara.py semana --de viejo nuevov1 nuevov2    # solo esas medidas (modo + version)

La vara de `semana` llego a castigar dos formas validas de hacerlo (los dias abreviados y una tarjeta con un
boton en el centro), y la de `informe` leia «188.045 2026» como un solo numero. Arreglada una vara, todas las medidas
de ese encargo se puntuan otra vez con ella: una nota de la vara vieja contra una de la nueva mide dos cosas.

`banco.py --resumen` usa la ultima nota de aqui para cada carpeta, y marca con ! la que salio de otra version de su
vara. `resultados.jsonl` no se toca: lo escribe solo el banco. La carpeta que el banco tiene en marcha no se puntua.
Se lanza desde una consola normal, no de administrador: las cajas de wslc son por usuario.
"""
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banco                                                            # noqa: E402

REVARAS = os.path.join(banco.SALE, 'revaras.jsonl')


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    a = sys.argv[1:]
    de = a[a.index('--de') + 1:] if '--de' in a else None
    quiero = a[:a.index('--de')] if '--de' in a else a
    if not quiero:
        sys.exit(__doc__)
    va = banco.leido().get('carpeta')
    with io.open(os.path.join(banco.SALE, 'resultados.jsonl'), encoding='utf-8') as f:
        L = [json.loads(x) for x in f]
    hechas = 0
    for x in L:
        quien = x['modo'] + x.get('version', '')
        if x['encargo'] not in quiero or (de and quien not in de):
            continue
        if not os.path.isdir(x.get('carpeta') or '') or x['carpeta'] == va:
            print('%-10s %-10s no se puntua: %s' % (quien, x['encargo'], 'esta en marcha' if x.get('carpeta') == va else 'no esta la carpeta'))
            continue
        h = banco.huella(x['encargo'])
        r = banco.vara(x['carpeta'], x['encargo'])
        v1 = os.path.join(banco.ENCARGOS, os.path.basename(x['carpeta']), 'versiones', 'primera')
        p = banco.vara(v1, x['encargo'])['bien'] if x.get('primera') is not None and os.path.isdir(v1) else None
        if banco.huella(x['encargo']) != h:
            sys.exit('la vara de %s cambio mientras puntuaba: no apunto nada' % x['encargo'])
        fila = {'cuando': time.strftime('%Y-%m-%d %H:%M:%S'), 'carpeta': x['carpeta'], 'encargo': x['encargo'], 'modo': x['modo'],
                'version': x.get('version', ''), 'huella': h, 'antes': [x['bien'], x['total'], x.get('primera')],
                'bien': r['bien'], 'total': r['total'], 'primera': p, 'casos': r['casos']}
        with io.open(REVARAS, 'a', encoding='utf-8') as f:
            f.write(json.dumps(fila, ensure_ascii=False) + '\n')
        hechas += 1
        print('%-10s %-10s antes %2d de %2d (primera %s)   ahora %2d de %2d (primera %s)   falla: %s' % (
            quien, x['encargo'], x['bien'], x['total'], x.get('primera'), r['bien'], r['total'], p,
            ' | '.join(c['que'][:45] for c in r['casos'] if not c['ok']) or 'nada'))
    print('%d puntuadas; en %s' % (hechas, REVARAS))


if __name__ == '__main__':
    main()
