# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        la prueba del capataz con un modelo de mentira que se equivoca a proposito
  PI            el programa que hace de Pi: segun el papel, entrega lo que toca
  en_la_caja()  desde Windows: se lanza a si misma en la caja, con una carpeta de Windows montada
  corre()       un encargo entero con una historia
  main()        las historias y lo que tiene que pasar en cada una

---

No usa el motor. Corre en la caja, con `ensayo.py` y Chromium de verdad: lo unico falso es el
modelo. Cada historia es algo que hizo el agente en sus primeras sesiones o que podria hacer:

  normal      la primera version pierde los datos, deja una base de datos suya y un adversario
              encuentra un fallo: tiene que acabar todo bien y limpio
  arbitro     una prueba mal escrita que el programa no puede pasar: la corrige un tercero
  empeora     el ultimo arreglo rompe lo que iba: se entrega la version buena, no la ultima
  imposible   algo que no sale nunca: termina, y el parte lo dice
  corte       se corta a la mitad y se retoma
  tropiezo    el capataz mismo falla dos veces: sigue desde donde iba, sin volver a planificar
  retoque     con el programa ya entregado, pide un cambio pequeño: sin analista ni critico, y lo
              de antes tiene que seguir yendo. El adversario siempre encuentra algo grave: son dos
              revisiones y no mas. Y quien construye escribe «Terminado y comprobado» en el parte:
              mientras se trabaja, el parte dice que hay un cambio en marcha
  prisa       «dedicale 1 minuto», y construirlo lleva mas: no se entrega sin probar lo pedido
  fea         todo funciona, pero con una nota apuntada la palabra sale partida: se arregla sin que
              lo diga ningun adversario
  feisima     lo mismo, y no hay forma de arreglarlo: tres intentos, y sale como detalle
  paralelo    como «normal», con tres sesiones a la vez: examinadores y adversarios se solapan, y acaba igual
  detalle     como «imposible», pero el fallo es leve: el parte dice que hace lo pedido y que
              queda un detalle
  queda       se entrega sin tiempo para los adversarios: el parte dice que falta, y al retomarlo
              se buscan los fallos y se arreglan
  nota        mientras se construye, el usuario escribe «quita el titulo»: su criterio y su prueba se van,
              y el cierre no vuelve a la version que lo tenia
  cortada     la primera revision se corta por dar vueltas: no cuenta como hecha, y se repite
  para        para el encargo a medias y escribe otra cosa: es el mismo encargo, corregido

Trabaja sobre una carpeta de Windows montada, como en un encargo real. Con todo dentro del
contenedor, las cinco primeras salian bien y el primer encargo de verdad se paro al copiar.

    python -P prueba_capataz.py [historia ...]          # desde Windows
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap

AQUI = os.path.dirname(os.path.abspath(__file__))
B = os.environ.get('PRUEBA_BASE', '/tmp/prueba-capataz')

PI = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
papel, sal, casa = os.environ['CAPATAZ_PAPEL'], os.environ['CAPATAZ_SALIDA'], os.environ['CAPATAZ_CASA']
H, W = os.environ['HISTORIA'], os.environ['CAPATAZ_TRABAJO']; enc = sys.argv[-1]
cuenta = os.path.join(os.environ['CAPATAZ_ENCARGO'], 'veces.json')
v = json.load(open(cuenta)) if os.path.exists(cuenta) else {}
v[papel] = n = v.get(papel, 0) + 1; json.dump(v, open(cuenta, 'w'))
def ev(**k): print(json.dumps(k), flush=True)
def entrega(**k): open(sal, 'a').write(json.dumps(k) + '\n')
def escribe(f, t):
    ev(type='tool_execution_start', toolCallId='1', toolName='write', args={'path': W + '/' + f}); open(W + '/' + f, 'w').write(t); ev(type='tool_execution_end', toolCallId='1', toolName='write', isError=False)
def ensaya(g):
    open('/tmp/g.py', 'w').write(g); r = subprocess.run(['python3', casa + '/ensayo.py', '/tmp/g.py'], capture_output=True, text=True); return r.returncode, (r.stdout + r.stderr)[-900:]
APP = """import http.server, json, os, html
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'notas.db'); N = %s
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def sal(self, b):
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.end_headers(); self.wfile.write(b.encode())
    def do_GET(self):
        self.sal('<!doctype html><html lang="es"><head><title>Notas</title><meta name="viewport" content="width=device-width"></head><body><h1>Notas</h1><form method="post"><label>Nota <input name="n"></label><button style="border:1px solid #333;background:#eee;color:#111">Guardar</button></form><ul>' + ''.join('<li>' + %s + '</li>' for x in N) + '</ul></body></html>')
    def do_POST(self):
        import urllib.parse; t = urllib.parse.parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode())['n'][0]; N.append(t); %s; self.do_GET()
http.server.ThreadingHTTPServer(('0.0.0.0', 8123), H).serve_forever()
"""
LEE, GUARDA = "json.load(open(F)) if os.path.exists(F) else []", "json.dump(N, open(F, 'w'))"
G = {'C1': "arranca(); p = abre('/'); p.escribe('Nota', 'pan'); p.pulsa('Guardar'); cumple(p.ve('pan'), 'no sale')",
     'C2': "arranca(); p = abre('/'); p.escribe('Nota', 'pan'); p.pulsa('Guardar'); reinicia(True); p = abre('/'); cumple(p.ve('pan'), 'se pierde al cerrar')",
     'C3': "arranca(); p = abre('/'); cumple(p.ve('Notas'), 'no hay titulo')"}
HTMLG = "arranca(); p = abre('/'); p.escribe('Nota', '<b>hola</b>'); p.pulsa('Guardar'); cumple(p.ve('<b>hola</b>'), 'el HTML se ejecuta en vez de verse')"
NOTAS = os.path.join(os.environ['CAPATAZ_ENCARGO'], 'notas.md')
if H in ('fea', 'feisima'):
    G = {k: x.replace('pan', 'Gimnasio') for k, x in G.items()}
    LISTA = os.path.join(os.environ['CAPATAZ_ENCARGO'], 'arreglada')
    if H == 'fea' and papel == 'constructor' and 'sale partida' in enc: open(LISTA, 'w').close()
    if not os.path.exists(LISTA): APP = APP.replace('<body>', '<style>li{width:44px;overflow-wrap:anywhere}</style><body>')
G['C4'] = "arranca(); p = abre('/'); cumple(not p.ve('Notas', 700), 'sigue el titulo')" if H == 'nota' else "arranca(); p = abre('/'); cumple(p.ve('Hecho en casa'), 'no esta el pie')"
if H == 'nota' and os.path.exists(NOTAS): APP = APP.replace('<h1>Notas</h1>', '')
G['C2.1'] = "arranca(); p = abre('/'); cumple(p.ve('Hecho en casa'), 'no esta el pie')"
if H == 'prisa' and papel == 'constructor' and n == 1: time.sleep(65)
if H == 'retoque' and papel == 'examinador' and 'C2.1' in os.environ['CAPATAZ_CRITERIOS']:
    open(os.path.join(os.environ['CAPATAZ_ENCARGO'], 'visto.md'), 'w').write(open(W + '/ENTREGA.md').read())
if papel == 'planificador' and 'ya esta hecho y entregado' in enc:
    entrega(tipo='plan', tamano='retoque', titulo='Notas', resumen='Un pie de pagina.', entregable={'tipo': 'web', 'principal': 'app.py', 'arranque': 'python3 app.py', 'puerto': 8123}, criterios=[{'que': 'Abajo pone Hecho en casa', 'origen': 'pedido'}], pasos=['a', 'b'], cuidado=[])
elif papel == 'constructor' and 'Hecho en casa' in enc:
    marcas = ' '.join(sorted(set(re.findall(r'marca\d+', enc + open(W + '/app.py').read()))))
    escribe('app.py', (APP % (LEE, 'html.escape(x)', GUARDA)).replace('</form>', '</form><footer>Hecho en casa ' + marcas + '</footer>'))
    if H == 'retoque': escribe('ENTREGA.md', '# Notas\n\n**Terminado y comprobado.**\n')
elif papel == 'planificador':
    entrega(tipo='plan', tiempo='1 minuto' if H == 'prisa' else '', titulo='Notas', resumen='Una pagina para apuntar notas.', entregable={'tipo': 'web', 'principal': 'app.py', 'arranque': 'python3 app.py', 'puerto': 8123}, criterios=[{'que': 'Se apunta una nota y sale en la lista', 'origen': 'pedido'}, {'que': 'Las notas siguen al cerrar y abrir', 'origen': 'pedido'}], pasos=['a', 'b'], cuidado=[])
elif papel == 'critico' and 'acaba de añadir esto' in enc:
    if H == 'nota': entrega(tipo='objecion', anade=[{'que': 'Ya no hay titulo en la pagina', 'porque': 'x'}], cambia=[], quita=['C3'])
    else: entrega(tipo='objecion', anade=[{'que': 'Abajo pone Hecho en casa', 'porque': 'x'}], cambia=[], quita=[])
elif papel == 'critico': entrega(tipo='objecion', anade=[{'que': 'La pagina tiene titulo', 'porque': 'x'}], cambia=[], quita=[])
elif papel == 'constructor':
    if H in ('corte', 'para') and n == 2 and not os.path.exists('/tmp/cortado'): open('/tmp/cortado', 'w').close(); os.kill(os.getppid(), 9); time.sleep(1); sys.exit()
    if n == 1:
        escribe('app.py', APP % ('[]', 'x', 'pass')); open(W + '/notas.db', 'w').write('["nota de prueba"]')
        if H == 'nota': open(NOTAS, 'w').write('- quita el titulo')
    elif H == 'empeora' and n >= 3: escribe('app.py', (APP % (LEE, 'x', GUARDA)).replace('<h1>Notas</h1>', '<h1>Nada</h1>').replace("N.append(t)", "pass"))
    elif H in ('imposible', 'detalle') or n == 2: escribe('app.py', APP % (LEE, 'x', GUARDA))
    else: escribe('app.py', APP % (LEE, 'html.escape(x)', GUARDA))
elif papel == 'examinador':
    open(os.path.join(os.environ['CAPATAZ_ENCARGO'], 'solapes.txt'), 'a').write('%s %.2f\n' % (os.environ['CAPATAZ_SESION'], time.time())); time.sleep(1.5 if H == 'paralelo' else 0)
    for c in json.loads(os.environ['CAPATAZ_CRITERIOS']):
        g = G[c] if not (H == 'arbitro' and c == 'C3') else G[c].replace("p.ve('Notas')", "p.ve('Mis apuntes')"); cod, s = ensaya(g); entrega(tipo='prueba', criterio=c, guion=g, codigo=cod, salida=s)
    open(os.path.join(os.environ['CAPATAZ_ENCARGO'], 'solapes.txt'), 'a').write('%s %.2f fin\n' % (os.environ['CAPATAZ_SESION'], time.time()))
elif papel == 'adversario':
    if 'cambio pequeño' in enc:
        g = "arranca(); p = abre('/'); cumple(p.ve('marca%d'), 'falta la marca')" % n; cod, s = ensaya(g); entrega(tipo='fallo', titulo='Falta la marca %d' % n, gravedad='grave', guion=g, salida=s)
    elif H == 'cortada' and n == 1: entrega(tipo='bucle', porque='repite bash sin cambiar nada')
    elif n == 1 + (H == 'cortada'): cod, s = ensaya(HTMLG); entrega(tipo='fallo', titulo='Una nota con HTML se ejecuta', gravedad='leve' if H == 'detalle' else 'grave', guion=HTMLG, salida=s)
elif papel == 'arbitro':
    if H == 'arbitro': cod, s = ensaya(G['C3']); entrega(tipo='dictamen', culpable='prueba', porque='el titulo es Notas', pista='', guion=G['C3'], codigo=cod, salida=s)
    else: entrega(tipo='dictamen', culpable='programa', porque='escapa mal', pista='usa html.escape')
elif papel == 'cronista': entrega(tipo='leccion', lecciones=['Escapa el texto de las personas antes de pintarlo en la pagina: si no, se ejecuta.'])
ev(type='message_end', message={'role': 'assistant', 'content': [{'type': 'text', 'text': papel + ' hecho %d' % n}], 'stopReason': 'stop', 'usage': {'output': 10}})
'''


# En «tropiezo», la segunda y la tercera vez que guarda una version, el capataz falla.
TROPIEZO = """
import sys; sys.path.insert(0, %r)
import capataz
bien, n = capataz.Capataz.copia, [0]
def copia(self, nombre):
    n[0] += 1
    if n[0] in (2, 3): raise OSError(13, 'Permission denied')
    return bien(self, nombre)
capataz.Capataz.copia = copia
capataz.main()
"""


def en_la_caja(fichero):
    """La prueba, dentro de la caja y con una carpeta temporal de Windows montada. El wslc y la imagen
    salen de `ajustes.py`, que solo esta en Windows: dentro de la caja no hace falta."""
    sys.path.insert(0, os.path.dirname(AQUI))
    import ajustes                                                     # noqa: E402
    base = os.path.join(tempfile.gettempdir(), 'prueba-capataz')
    os.makedirs(base, exist_ok=True)
    mia = '%s-%d' % (os.path.splitext(fichero)[0], os.getpid())      # dos a la vez sobre la misma carpeta se estropean
    cod = subprocess.call([ajustes.WSLC, 'run', '--rm', '--name', 'caja-9-' + mia.replace('_', '-'),
                            '-v', AQUI + ':/caja/capataz:ro', '-v', os.path.join(os.path.dirname(AQUI), 'extensiones') + ':/caja/extensiones:ro',
                            '-v', base + ':/m', '-e', 'PRUEBA_BASE=/m/' + mia, '-e', 'VERLO=' + os.environ.get('VERLO', ''),
                            ajustes.IMAGEN, 'python3', '-u', '/caja/capataz/' + fichero] + sys.argv[1:])
    shutil.rmtree(os.path.join(base, mia), ignore_errors=True)
    return cod


def corre(historia, veces=1):
    shutil.rmtree(B, ignore_errors=True)
    for d in ('work', 'encargo', 'agente', 'lecciones', 'bin'):
        os.makedirs(os.path.join(B, d))
    if os.path.exists('/tmp/cortado'):
        os.remove('/tmp/cortado')
    pi = os.path.join(B, 'bin', 'pi')
    with open(pi, 'w', encoding='utf-8') as f:
        f.write(PI)
    os.chmod(pi, 0o755)
    with open(os.path.join(B, 'pedido.md'), 'w', encoding='utf-8') as f:
        f.write('hazme una pagina para apuntar notas y que no se pierdan' + ('. dedicale 1 minuto' if historia == 'prisa' else ''))
    env = dict(os.environ, HISTORIA=historia, CAPATAZ_PARALELO='3' if historia == 'paralelo' else '1', CAPATAZ_PI=pi, CAPATAZ_ENCARGO=B + '/encargo', CAPATAZ_TRABAJO=B + '/work',
               CAPATAZ_AGENTE=B + '/agente', CAPATAZ_LECCIONES=B + '/lecciones/lecciones.md')
    out, medio = '', {}
    for k in range(veces):
        orden = [sys.executable] + (['-c', TROPIEZO % AQUI] if historia == 'tropiezo' else [os.path.join(AQUI, 'capataz.py')])
        # 14 minutos: da para construir y examinar, no para un adversario y sus arreglos
        if historia == 'para' and k:
            with open(os.path.join(B, 'pedido.md'), 'w', encoding='utf-8') as f:
                f.write('no, mejor que abajo ponga Hecho en casa')
        orden += ['--tope', '840' if historia == 'queda' and not k else '3600'] + (['--sigue'] if k and historia != 'para' else ['--pedido-de', B + '/pedido.md'])
        out += subprocess.run(orden, capture_output=True, text=True, env=env, timeout=1500).stdout
        if historia == 'queda' and not k:
            with open(B + '/encargo/estado.json', encoding='utf-8') as f, open(B + '/work/ENTREGA.md', encoding='utf-8') as g:
                medio = {'completo': json.load(f).get('completo'), 'parte': g.read()}
    if historia == 'retoque':
        with open(os.path.join(B, 'pedido.md'), 'w', encoding='utf-8') as f:
            f.write('pon abajo: Hecho en casa')
        out += subprocess.run([sys.executable, os.path.join(AQUI, 'capataz.py'), '--pedido-de', B + '/pedido.md'], capture_output=True, text=True, env=env, timeout=1500).stdout
    with open(B + '/encargo/estado.json', encoding='utf-8') as f:
        e = json.load(f)
    return out, dict(e, medio=medio)


def main():
    if os.name == 'nt':
        sys.exit(en_la_caja(os.path.basename(__file__)))
    casos = []

    def anota(que, ok, dato=''):
        casos.append(bool(ok))
        print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:160] if not ok else ''), flush=True)

    def texto(f):
        p = os.path.join(B, 'work', f)
        return open(p, encoding='utf-8').read() if os.path.exists(p) else ''

    pedidas = sys.argv[1:] or ['normal', 'arbitro', 'empeora', 'imposible', 'corte', 'tropiezo', 'retoque', 'detalle', 'queda', 'nota', 'cortada', 'para', 'prisa', 'fea', 'feisima', 'paralelo']
    for h in pedidas:
        print('== ' + h)
        out, e = corre(h, 2 if h in ('corte', 'queda', 'para') else 1)
        if os.environ.get('VERLO'):
            print(textwrap.indent(out, '      '))
        bien = [p['id'] for p in e['pruebas'] if p.get('ok')]
        ent, app = texto('ENTREGA.md'), texto('app.py')
        anota('termina y escribe el parte', e.get('terminado') and ent.startswith('# Notas'), out[-300:])
        anota('la base de datos de las pruebas no se entrega', not os.path.exists(B + '/work/notas.db'), os.listdir(B + '/work'))
        if h == 'paralelo':
            s = [x.split() for x in open(B + '/encargo/solapes.txt').read().splitlines()]
            ini = {x[0]: float(x[1]) for x in s if len(x) == 2}; fin = {x[0]: float(x[1]) for x in s if len(x) == 3}
            juntas = any(ini[a] < fin.get(b, 0) and ini[b] < fin.get(a, 0) for a in ini for b in ini if a < b)
            anota('dos examinadores trabajan a la vez', juntas, s)
            anota('y varios adversarios tambien', 'BUSCA FALLOS (uso, raro, vista)' in out, [x for x in out.splitlines() if 'BUSCA' in x][:3])
            anota('acaba con todo bien, como de uno en uno', e.get('terminado') and all(p.get('ok') for p in e['pruebas']) and {'C1', 'C2', 'C3'} <= set(bien) and any(x.startswith('F') for x in bien) and 'Todo lo que se ha comprobado funciona' in ent, (bien, ent[:200]))
        if h in ('normal', 'arbitro', 'corte', 'tropiezo', 'queda', 'nota', 'cortada', 'para'):
            # en «arbitro» y en «corte» hay un arreglo mas y ya escapa el HTML: el adversario no ve fallo
            debe = ['C1', 'C2'] + (['C3'] if h != 'nota' else []) + (['C4'] if h in ('nota', 'para') else []) + (['F1'] if h in ('normal', 'tropiezo', 'queda', 'nota', 'cortada') else [])
            anota('acaba con todo bien: los criterios y el fallo del adversario', sorted(bien) == debe, bien)
            anota('el parte dice que funciona', 'Todo lo que se ha comprobado funciona' in ent, ent[:200])
            anota('el programa entregado es el arreglado', 'html.escape(x)' in app and 'json.load' in app)
            if h != 'para':                      # ahi no falla nada: no hay de que aprender
                anota('la leccion queda para otros encargos', 'Escapa el texto' in open(B + '/lecciones/lecciones.md', encoding='utf-8').read())
            anota('la memoria lleva lo medido', '%d de %d pruebas bien' % (len(debe), len(debe)) in texto('MEMORIA.md'), texto('MEMORIA.md')[-300:])
        if h == 'arbitro':
            anota('la prueba mal escrita la cambio el arbitro, no el constructor', any(p['id'] == 'C3' and p.get('guiones') for p in e['pruebas']))
        if h == 'empeora':
            anota('entrega la version buena, no la ultima', sorted(bien) == ['C1', 'C2', 'C3'] and '<h1>Notas</h1>' in app, bien)
            anota('el parte dice lo que falla', 'No todo funciona' in ent and 'HTML' in ent, ent[:300])
            anota('no insiste en la version rota: vuelve a la buena', 'vuelvo a ella' in out and out.count('ARREGLA') <= 12, out.count('ARREGLA'))
        if h == 'imposible':
            p = next(p for p in e['pruebas'] if p['id'] == 'F1')
            anota('deja lo que no sale, despues de 7 intentos y 2 arbitrajes', p.get('imposible') and p['intentos'] == 7 and p['arbitrajes'] == 2, (p['intentos'], p.get('arbitrajes')))
            anota('y el parte no dice que todo funciona', 'No todo funciona' in ent, ent[:200])
        if h == 'detalle':
            anota('el parte separa lo pedido del detalle', 'Hace lo que pediste. Queda un detalle' in ent and 'No todo funciona' not in ent and e.get('completo') is False, ent[:200])
        if h == 'queda':
            m = e['medio']
            anota('sin tiempo, el parte dice que faltan revisiones', m['completo'] is False and 'No se ha podido terminar esto: usarlo' in m['parte'] and '/retoma' in m['parte'], m['parte'][:300])
            anota('y al retomarlo queda completo', e.get('completo') is True and 'No se ha podido terminar' not in ent and 'ya no están' in ent, ent[:300])
        if h == 'nota':
            anota('el titulo no esta, ni su criterio', '<h1>Notas</h1>' not in app and 'C3' not in [c['id'] for c in e['plan']['criterios']] and e.get('completo') is True, app[:300])
        if h == 'cortada':
            anota('la revision cortada se repite y las cinco quedan hechas', e['cortes'] == {'uso': 1} and len([x for x in e['miradas'].values() if x]) == 5, (e['cortes'], e['miradas']))
        if h == 'para':
            v = json.load(open(B + '/encargo/veces.json'))
            anota('es el mismo encargo, corregido: no planifica otra vez ni da por hecho lo de antes', v['planificador'] == 1 and len(e['pedidos']) == 1 and 'Hecho en casa' in app, (v, e['pedidos']))
        if h == 'retoque':
            v = json.load(open(B + '/encargo/veces.json'))
            anota('el cambio esta, y lo de antes sigue yendo', sorted(bien) == ['C1', 'C2', 'C2.1', 'C3', 'F1', 'F2', 'F3'] and 'Hecho en casa' in app and 'html.escape(x)' in app, bien)
            anota('son dos revisiones del cambio, aunque siempre encuentre algo', out.count('BUSCA FALLOS (cambio)') == 2, out.count('BUSCA FALLOS (cambio)'))
            with open(B + '/encargo/visto.md', encoding='utf-8') as f:
                visto = f.read()
            anota('mientras se trabaja, el parte dice que hay un cambio en marcha', visto.startswith('> **Cambio en marcha** desde') and 'Terminado y comprobado' not in visto, visto[:200])
            anota('y al acabar ya no lo dice', 'Cambio en marcha' not in ent and 'Terminado y comprobado' not in ent, ent[:200])
            anota('sin volver a pasar por el analista ni el critico', v['analista'] <= 2 and v['critico'] == 1 and v['planificador'] == 2, v)
        if h in ('fea', 'feisima'):
            n = out.count('ARREGLA: como se ve con datos')
            anota('ve la palabra partida al acabar las pruebas, y la manda arreglar %s' % ('una vez' if h == 'fea' else 'tres'), 'se ve mal: en la pagina, con datos' in out and n == (1 if h == 'fea' else 3), n)
            anota('arreglado, el parte no la nombra' if h == 'fea' else 'sin arreglar, el parte la cuenta como detalle',
                  ('sale partida' not in ent and 'Todo lo que se ha comprobado funciona' in ent) if h == 'fea' else ('Hace lo que pediste. Queda un detalle' in ent and 'en la página, con datos, a 1280 y en el móvil: la palabra «Gimnasio» sale partida' in ent), ent[:400])
        if h == 'prisa':
            anota('se pasa de la hora antes que entregar sin probar lo pedido', 'es la hora, y lo que pidio esta sin comprobar' in out and {'C1', 'C2'} <= set(bien) and 'más de lo que dijiste' in ent, (bien, ent[:300]))
        if h == 'tropiezo':
            anota('los dos fallos del capataz quedan escritos', open(B + '/encargo/error.txt').read().count('Permission denied') == 2)
        if h in ('corte', 'tropiezo'):
            anota('retoma sin volver a planificar', json.load(open(B + '/encargo/veces.json'))['planificador'] == 1)
    print('%d de %d' % (sum(casos), len(casos)))
    sys.exit(0 if all(casos) else 1)


if __name__ == '__main__':
    main()
