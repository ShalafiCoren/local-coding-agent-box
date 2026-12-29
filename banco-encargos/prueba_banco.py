# -*- coding: utf-8 -*-
"""Pruebas del banco sin modelo ni cajas: que siga tras un corte donde iba, con lo que llevaba, y que no arranque dos veces.

    python -P prueba_banco.py

`agente()` y `vara()` se sustituyen por unos que apuntan lo que les piden; lo demas es el codigo de verdad, sobre una
carpeta temporal en vez de la del banco.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banco                                                            # noqa: E402

bien = mal = 0


def anota(que, ok, dato=''):
    global bien, mal
    bien, mal = bien + bool(ok), mal + (not ok)
    print('  %-5s %s%s' % ('OK' if ok else 'FALLA', que, '' if ok else '  %r' % (dato,)))


def prepara():
    d = tempfile.mkdtemp(prefix='prueba_banco-')
    banco.SALE, banco.ENCARGOS = d, os.path.join(d, 'encargos')
    banco.EN_MARCHA = os.path.join(d, 'en-marcha.json')
    os.makedirs(banco.ENCARGOS)
    pedidos = []

    def agente(modo, carpeta, encargo, tope, previos=0, resto=None):
        pedidos.append((modo, os.path.basename(carpeta), encargo, tope, previos))
        return 0, previos + 100

    banco.agente = agente
    banco.vara = lambda c, e: {'bien': 1, 'total': 1, 'casos': []}
    banco.la_quiere_otro = lambda pid: ''
    return d, pedidos


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    vivo = banco.banco_vivo

    # 1. Una medida entera apunta lo que va, y al acabar no deja nada a medias
    d, pedidos = prepara()
    banco.mide('nuevo', 'vx', None, 1000, ['a', 'b'])
    anota('mide los dos encargos en orden', [p[2] for p in pedidos] == ['a', 'b'], pedidos)
    anota('al acabar quita en-marcha.json', not os.path.exists(banco.EN_MARCHA))
    shutil.rmtree(d)

    # 2. Tras un corte: sigue el que iba, con lo que llevaba, y despues el resto
    d, pedidos = prepara()
    c = os.path.join(d, 'nuevovx-b-1213000000')
    os.makedirs(os.path.join(banco.ENCARGOS, os.path.basename(c)))
    open(os.path.join(banco.ENCARGOS, os.path.basename(c), 'plan.json'), 'w').close()
    banco.apunta(pid=99999, modo='nuevo', version='vx', modelo=None, tope=1000, pendientes=['b', 'c'], carpeta=c, encargo='b', segundos=640,
                 entorno={'CAJA_CAPATAZ': r'C:\congelado'})
    para = os.path.join(d, 'PARA.txt')
    open(para, 'w').close()
    os.utime(para, (time.time() - 10 ** 7, time.time() - 10 ** 7))       # de antes del arranque del sistema
    banco.banco_vivo = lambda: 0
    banco.reanuda()
    anota('sigue el que iba, con «sigue» y lo que llevaba', pedidos[:1] == [('sigue', os.path.basename(c), 'b', 1000, 640)], pedidos)
    anota('despues mide el que faltaba, desde cero', len(pedidos) == 2 and pedidos[1][0] == 'nuevo' and pedidos[1][2] == 'c' and pedidos[1][4] == 0, pedidos)
    anota('quita el PARA.txt de antes del reinicio', not os.path.exists(para))
    anota('usa el capataz congelado de la medida', os.environ.get('CAJA_CAPATAZ') == r'C:\congelado', os.environ.get('CAJA_CAPATAZ'))
    with io.open(os.path.join(d, 'resultados.jsonl'), encoding='utf-8') as f:
        rs = [json.loads(x) for x in f]
    anota('el resultado cuenta el tiempo de antes del corte', rs and rs[0]['segundos'] == 740, rs)
    anota('y al acabar no queda nada a medias', not os.path.exists(banco.EN_MARCHA))
    shutil.rmtree(d)

    # 2b. Con `resto`, el que iba recibe ese tiempo la primera vez (lo comprueba el agente de verdad, sin sustituir)
    d, pedidos = prepara()
    vistos = []
    real = banco.agente
    apuntado = []
    banco.agente = lambda modo, carpeta, encargo, tope, previos=0, resto=None: (vistos.append(resto), apuntado.append(banco.leido().get('resto')), (0, previos + 5))[2]
    c = os.path.join(d, 'nuevovx-b-1213000002')
    banco.apunta(modo='nuevo', version='vx', tope=1000, pendientes=['b', 'c'], carpeta=c, encargo='b', segundos=1200, resto=60)
    banco.reanuda()
    anota('con resto, el que iba recibe solo ese tiempo, y el siguiente no', vistos == [60, None], vistos)
    anota('y en-marcha.json no se lo deja al siguiente', apuntado == [60, None], apuntado)
    banco.agente = real
    shutil.rmtree(d)

    # 3. Sin el plan, el que iba empieza de nuevo
    d, pedidos = prepara()
    c = os.path.join(d, 'nuevovx-b-1213000001')
    banco.apunta(modo='nuevo', version='vx', tope=1000, pendientes=['b'], carpeta=c, encargo='b', segundos=30)
    banco.reanuda()
    anota('sin plan.json, el que iba se pide como nuevo', pedidos == [('nuevo', os.path.basename(c), 'b', 1000, 30)], pedidos)
    shutil.rmtree(d)

    # 4. Un PARA.txt de despues del arranque se respeta; con otro banco vivo no hace nada; sin nada a medias tampoco
    d, pedidos = prepara()
    banco.apunta(modo='nuevo', version='vx', tope=1000, pendientes=['b'], carpeta=None, encargo=None, segundos=0)
    para = os.path.join(d, 'PARA.txt')
    open(para, 'w').close()
    banco.banco_vivo = lambda: 4242
    banco.reanuda()
    anota('con otro banco en marcha no arranca otro', pedidos == [], pedidos)
    anota('ni toca el PARA.txt de ahora', os.path.exists(para))
    banco.banco_vivo = lambda: 0
    os.remove(banco.EN_MARCHA)
    banco.reanuda()
    anota('sin nada a medias no hace nada', pedidos == [], pedidos)
    shutil.rmtree(d)

    # 6. Ceder con la caja recien lanzada, sin contenedor aun: se corta la caja, no se espera a que acabe
    import subprocess as sp
    d, _ = prepara()
    casa = os.path.join(d, 'casa')
    os.makedirs(casa)
    with open(os.path.join(casa, 'caja.py'), 'w', encoding='utf-8') as f:
        f.write('import os, sys, time\nc = os.environ["PRUEBA_CUENTA"]\nn = len(open(c).read()) if os.path.exists(c) else 0\n'
                'open(c, "a").write("x")\nif n == 0: time.sleep(120)\n')
    os.environ['PRUEBA_CUENTA'] = os.path.join(d, 'cuenta.txt')
    import importlib
    b2 = importlib.reload(banco)
    b2.SALE, b2.ENCARGOS, b2.EN_MARCHA, b2.CASA = d, os.path.join(d, 'encargos'), os.path.join(d, 'en-marcha.json'), casa
    pedidas = []
    b2.la_quiere_otro = lambda pid: (pedidas.append(pid), 'PARA.txt' if pid and len(pedidas) < 3 else '')[1]
    b2.espera_libre = lambda: None
    b2.pasarela.recoge_suyas = lambda pid: 0
    t0 = time.time()
    cod, seg = b2.agente('nuevo', os.path.join(d, 'nuevovx-z-1'), 'chat', 1000)
    dt = time.time() - t0
    anota('sin contenedor, corta la caja en vez de esperar a que acabe', dt < 60, round(dt, 1))
    anota('y la vuelve a lanzar al quedar libre', open(os.environ['PRUEBA_CUENTA']).read() == 'xx', open(os.environ['PRUEBA_CUENTA']).read())

    # 7. Acabo por su cuenta mientras se le pedia parar: no se reabre
    os.remove(os.environ['PRUEBA_CUENTA'])
    os.makedirs(os.path.join(b2.ENCARGOS, 'nuevovx-z-2'))
    with open(os.path.join(b2.ENCARGOS, 'nuevovx-z-2', 'estado.json'), 'w', encoding='utf-8') as f:
        json.dump({'terminado': True}, f)
    with open(os.path.join(casa, 'caja.py'), 'w', encoding='utf-8') as f:
        f.write('import os, time\nopen(os.environ["PRUEBA_CUENTA"], "a").write("x")\ntime.sleep(6)\n')
    pedidas.clear()
    b2.pasarela.recoge_suyas = lambda pid: 1
    b2.agente('nuevo', os.path.join(d, 'nuevovx-z-2'), 'chat', 1000)
    anota('si el encargo ya estaba entregado, no lo reabre', open(os.environ['PRUEBA_CUENTA']).read() == 'x', open(os.environ['PRUEBA_CUENTA']).read())
    importlib.reload(banco)
    shutil.rmtree(d, ignore_errors=True)

    # 8. El resumen cuenta la ultima nota vuelta a puntuar (*) y marca la que salio de otra vara (!)
    d, _ = prepara()
    de_verdad = banco.huella
    banco.huella = lambda e: 'h-hoy'

    def linea(**k):
        return json.dumps(dict({'casos': [], 'segundos': 600, 'modo': 'nuevo', 'version': 'vx'}, **k), ensure_ascii=False) + '\n'
    with io.open(os.path.join(d, 'resultados.jsonl'), 'w', encoding='utf-8') as f:
        f.write(linea(encargo='semana', carpeta='c-semana', bien=13, total=27, huella='h-vieja'))
        f.write(linea(encargo='ventas', carpeta='c-ventas', bien=22, total=31, huella='h-vieja'))
        f.write(linea(encargo='informe', carpeta='c-informe', bien=19, total=23))
    with io.open(os.path.join(d, 'revaras.jsonl'), 'w', encoding='utf-8') as f:
        f.write(json.dumps({'carpeta': 'c-semana', 'encargo': 'semana', 'bien': 20, 'total': 27, 'huella': 'h-vieja'}) + '\n')
        f.write(json.dumps({'carpeta': 'c-semana', 'encargo': 'semana', 'bien': 27, 'total': 27, 'huella': 'h-hoy'}) + '\n')
    sale, fuera = io.StringIO(), sys.stdout
    sys.stdout = sale
    try:
        banco.resumen()
    finally:
        sys.stdout = fuera
    s = sale.getvalue()
    anota('el resumen usa la ultima nota vuelta a puntuar', '100%/10m*' in s and '48%' not in s, s)
    anota('y marca la que salio de otra vara', '71%/10m!' in s and '! 1 notas' in s, s)
    anota('y cuenta las que no dicen de que vara salen', '1 notas no dicen' in s, s)
    banco.huella = de_verdad
    anota('la huella de verdad sale de la vara', len(banco.huella('semana') or '') == 12 and banco.huella('no-existe') is None)
    shutil.rmtree(d)

    # 9. Cada averia y cada variante de mutaciones.py casa con su referencia. Si alguien cambia una referencia,
    # una averia que ya no casa no da error al pasar la vara: solo deja de estropear. Y el control: con un ancla rota, falla.
    import subprocess
    aqui = os.path.dirname(os.path.abspath(__file__)); mut = os.path.join(aqui, 'mutaciones.py')
    x = subprocess.run([sys.executable, '-I', mut, '--seco'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    anota('mutaciones.py: cada averia y cada variante casa con su referencia', x.returncode == 0 and x.stdout.count('\n') > 100, x.stderr[-300:])
    d = tempfile.mkdtemp(prefix='prueba_mut-'); shutil.copy2(mut, d); shutil.copytree(os.path.join(aqui, 'referencia', 'gastos'), os.path.join(d, 'referencia', 'gastos'))
    g = os.path.join(d, 'referencia', 'gastos', 'app.py'); s2 = io.open(g, encoding='utf-8').read(); io.open(g, 'w', encoding='utf-8', newline='\n').write(s2.replace("delimiter=';'", "delimiter = ';'"))
    x = subprocess.run([sys.executable, '-I', os.path.join(d, 'mutaciones.py'), '--seco', 'gastos'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    anota('y con un ancla rota, falla', x.returncode != 0 and 'AssertionError' in x.stderr, (x.returncode, x.stderr[-200:]))
    shutil.rmtree(d, ignore_errors=True)

    # 5. banco_vivo de verdad: no se ve a si mismo
    banco.banco_vivo = vivo
    otro = banco.banco_vivo()
    anota('banco_vivo no se cuenta a si mismo', otro != os.getpid(), otro)
    print('%d de %d' % (bien, bien + mal))
    sys.exit(1 if mal else 0)


if __name__ == '__main__':
    main()
