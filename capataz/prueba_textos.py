# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        lo que el capataz decide leyendo texto, sin contenedor ni motor: un segundo
  main()        la hora del pedido, la prisa, el identificador, las frases cortas y el veredicto

---

    python -P prueba_textos.py
"""
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
os.environ['CAPATAZ_ENCARGO'] = tempfile.gettempdir() + os.sep + 'capataz-sin-encargo'
import capataz                                                          # noqa: E402


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')          # type: ignore
    casos = []

    def mira(que, da, debe, ok=None):
        bien = da == debe if ok is None else ok
        casos.append(bool(bien))
        if not bien:
            print('  FALLA %s: %r, y era %r' % (que, da, debe))

    ah = time.mktime((2026, 12, 12, 17, 0, 0, 0, 0, 0))
    for t, m in (('hasta las 19:30', 150), ('hasta las 8 de la tarde', 180), ('trabaja hasta las 8:00', 900), ('dedicale 2 horas', 120), ('1,5 horas', 90), ('20 min', 20), ('una web de gastos', 0), ('una hora', 60), ('media hora', 30), ('dos horas', 120), ('hora y media', 90), ('dos horas y media', 150),
                 ('un par de horas', 120), ('tres cuartos de hora', 45), ('toda la noche', 900), ('cinco minutos', 5), ('un minuto', 1), ('3 horas y media', 210), ('una horda de gente', 0)):
        fin, _ = capataz.limite_de(t, ah)
        mira('limite_de(%s)' % t, round((fin - ah) / 60) if fin else 0, m)
    for t, m in (('hazme un conversor. dedicale 15 minutos', 15), ('hazme un pomodoro de 25 minutos con sonido', 0), ('ok haz un speedrun hasta las 8:00 utc, el trabajo es estudiar', 960), ('hazme una web de gastos, tienes 2 horas', 120),
                 ('un juego de cartas, trabaja hasta las 19:30 y que tenga sonido', 150), ('una alarma que avise a las 8:00', 0), ('hazme un cronometro que llegue a 60 minutos. dedícale 1 hora como mucho', 60), ('haz un resumen en menos de 10 minutos', 10), ('hazme un juego y dedícale hora y media', 90), ('tienes media hora para hacerme una web', 30)):
        r = capataz.prisa_de(t, ah)
        mira('prisa_de(%s)' % t, round(r), m, abs(r - m) < 1.1)
    for t, m in (('hazme un programa de consola que pase grados centigrados a fahrenheit y al reves. dedicale 20 minutos', 20), ('ok haz un speedrun hasta las 8:00 utc, el trabajo es estudiar', 960), ('hazme una web, tienes media hora para hacerla', 30),
                 ('un juego de cartas. trabaja hasta las 19:30', 150), ('dedícale hora y media', 90), ('hazme un pomodoro que trabaja 25 minutos y descansa 5', 0), ('un juego donde tienes 3 minutos para escapar', 0), ('una agenda que dedica 2 horas a cada tarea', 0),
                 ('un bot que trabaja hasta las 8:00', 0), ('Mi peluqueria trabaja hasta las 20:00 de lunes a viernes. Hazme una web', 0), ('un juego de sumas: tienes 1 minuto para hacer 10 sumas', 0),
                 ('un temporizador pomodoro de 25 minutos y dedícale cariño al diseño', 0), ('un pomodoro de 25 minutos. dedícale 2 horas', 120), ('ponlo en azul\n\n(Lo dice despues de este mensaje tuyo: «Hecho. Dedicale 5 minutos a probarlo»)', 0), ('hazme una web de gastos', 0)):
        fin, _ = capataz.tiempo_claro(t, ah)
        mira('tiempo_claro(%s)' % t[:50], round((fin - ah) / 60) if fin else 0, m)
    for t, d in (('C3: Se abre la web', 'Se abre la web'), ('C2.4) Se abre', 'Se abre'), ('C3 (oficio): Se abre', 'Se abre'), ('(oficio) Con python3 x', 'Con python3 x'), ('Con C3: nada', 'Con C3: nada'),
                 ('C convierte grados', 'C convierte grados'), ('(sin argumentos) entra', '(sin argumentos) entra'), ('C4 - El total', 'El total')):
        mira('sin_id', capataz.sin_id(t), d)
    for t, d in (('cd /work && python3 app.py', 'python3 app.py'), ('python3 /work/app.py --puerto 8000', 'python3 app.py --puerto 8000'), ('cd /work; ./corre.sh', './corre.sh'), ('/work/juego.html', 'juego.html'),
                 ('python3 app.py', 'python3 app.py'), ('python3 otro/work/app.py', 'python3 otro/work/app.py'), (None, '')):
        mira('sin_work', capataz.sin_work(t), d)
    largo = 'Se apunta un gasto y sale en la lista con su importe; ' + 'despues se edita y cambia el total del mes sin recargar la pagina ' * 4
    for t, d in (('corta', 'corta'), (largo, 'Se apunta un gasto y sale en la lista con su importe; despues se edita'), ('palabra ' * 60, 'palabra palabra')):
        r = capataz.corto(t)
        mira('corto', r, d, r.startswith(d) and len(r) <= 171 and not r.endswith((' …', ',…')))
    mira('motivo', capataz.motivo({'salida': 'NO CUMPLE: no sale el total Errores en la pagina: consola: x'}), 'no sale el total')
    mira('motivo sin marca', capataz.motivo({'salida': '\nse para al arrancar\nTraceback'}), 'se para al arrancar')
    k = capataz.Capataz()
    k.di = lambda _t: None
    k.e['pruebas'] = [{'id': 'C1', 'ok': True}]

    def p(w):
        return {'id': 'C1', 'peso': w}

    def q(o):
        return {'origen': o}

    for a, d in ((([], [], []), 'Todo lo que'), (([p('leve')], [], []), 'Hace lo que pediste. Queda un detalle'), (([p('leve'), p('leve')], [], []), 'Hace lo que pediste. Quedan 2'), (([p('leve'), p('oficio')], [], []), 'Hace lo que pediste, pero falla una cosa'), (([], ['en la pagina, a 1280: x'], []), 'Hace lo que pediste. Queda un detalle'), (([p('grave')], [], []), 'No todo funciona'),
                 (([p('pedido')], [], [q('pedido')]), 'No todo funciona'), (([], ['x'], []), 'No todo funciona'), (([], [], [q('pedido')]), 'Lo que se ha comprobado funciona, pero falta una'),
                 (([p('leve')], [], [q('pedido')] * 3), 'Lo que se ha comprobado funciona, pero faltan 3'), (([], [], [q('oficio')]), 'Todo lo que')):
        r = k.veredicto(*a)
        mira('veredicto', r, d, r.startswith(d))
    for t, d in (('en la pagina, con datos, a 1280 y en el movil: la palabra «movil» sale partida', 'en la página, con datos, a 1280 y en el móvil: la palabra «movil» sale partida'), ('x.py esta vacio (0 bytes)', 'x.py está vacío (0 bytes)'), ('pagina.html tiene errores en src/movil/codigo.js', 'pagina.html tiene errores en src/movil/codigo.js'), ('en `mas = 3` la pagina', 'en `mas = 3` la página')):
        mira('con_tildes', capataz.con_tildes(t), d)
    for como, va in (('20 minutos', 3600), ('hasta las 8:00', 0), ('', 3600)):      # una hora suspendido
        k.e.update(inicio=1000.0, limite=9000.0, obligado=como)
        a = k.ses.ahora()
        k.ses.suspendido(3600)
        mira('suspendido (%s)' % (como or 'sin tiempo'), (k.e['inicio'], k.e['limite'], round(a - k.ses.ahora())), (4600.0, 9000.0 + va, 3600))
    k.e['plan'] = {'criterios': []}
    k.e['pruebas'] = [{'id': 'C1', 'ok': True, 'visto': {'a 1280': ['la palabra «x» sale partida en dos', '«y» sale con el aspecto de fabrica'], 'en el movil': ['la palabra «z» sale partida en dos']}}]
    mira('vistas: una por clase, con los dos anchos', [x[:2] for x in k.vistas()], [('partida', 'en la pagina, con datos, a 1280 y en el movil: la palabra «x» sale partida en dos; la palabra «z» sale partida en dos'),
                                                                                    ('fabrica', 'en la pagina, con datos, a 1280: «y» sale con el aspecto de fabrica')])
    k.originales = {'index.html': 'h'}
    mira('vistas: en un proyecto clonado, los enlaces son de su autor', [x[0] for x in k.vistas()], ['partida'])
    k.e['plan']['tamano'], k.e['vistas_viejas'] = 'retoque', ['partida']
    mira('vistas: en un cambio pequeño no cuenta lo que ya se veia mal', k.vistas(), [])
    for t, d in (('hazme un informe de los pueblos de castellon', True), ('busca por internet ejemplos y hazme una lista', True), ('investiga que motor me conviene', True), ('una pagina para apuntar gastos', False), ('una web para mi estudio de tatuajes', False), ('una app de gastos que saque un informe mensual', False),
                 ('un juego de investigar un asesinato', False), ('una tabla comparativa de mis tarifas', False),
                 ('un buscador para mis notas', False), ('que busque en la carpeta las repetidas', False)):
        k.e = {'pedidos': [t], 'plan': {'entregable': {'tipo': 'html'}}}
        mira('de datos (%s)' % t, 'hondo' in k.lentes() and 'de dónde sale' in k.guias('oficio') and 'codigo' in k.lentes(), d)
    import collections
    import ensayo
    P = collections.namedtuple('P', 'a b')
    mira('normal con namedtuple', ensayo.normal(P('1\xa0€', 2)), P('1\xa0€', 2))
    mira('normal con listas', ensayo.normal(['1\xa0€', ('2\u202f€',)]), ['1 €', ('2 €',)])
    k.e = {'pedidos': ['x'], 'plan': {'criterios': []}, 'pruebas': [{'id': 'C1', 'ok': True, 'visto': {'total': 3}}, {'id': 'C2', 'ok': True, 'visto': {'a 1280': [None, 7, 'la palabra «x» sale partida']}}]}
    k.originales = {}
    mira('vistas con datos raros no revientan', [x[0] for x in k.vistas()], ['partida'])
    k.e = {'pruebas': []}
    mira('veredicto sin pruebas', k.veredicto([], [], [q('pedido')]), 'sin comprobar', 'sin comprobar: no ha dado tiempo' in k.veredicto([], [], [q('pedido')]))
    print('%d de %d' % (sum(casos), len(casos)))
    return 0 if all(casos) else 1


if __name__ == '__main__':
    sys.exit(main())
