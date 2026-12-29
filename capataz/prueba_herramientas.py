# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        la prueba de herramientas.ts con Pi de verdad y un modelo que sigue un guion
  MODELO        un servidor que contesta como el motor lo que le toca, paso a paso
  sesion()      una sesion de Pi con un papel y unos pasos
  main()        los casos

---

Comprueba los frenos y que nada se apunta sin ejecutarlo. No usa el motor.

    python -P prueba_herramientas.py          # desde Windows
"""
import json
import os
import shutil
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import capataz                                                         # noqa: E402

B = os.environ.get('PRUEBA_BASE', '/tmp/prueba-herramientas')
MODELO = r'''
import http from "node:http"; import fs from "node:fs";
const PASOS = JSON.parse(fs.readFileSync("/var/pasos.json", "utf8")); let n = 0;
const uso = { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 };
http.createServer((q, r) => { let c = ""; q.on("data", (d) => (c += d)); q.on("end", () => {
  if (!q.url.endsWith("/chat/completions")) { r.writeHead(200, { "content-type": "application/json" }); return r.end('{"data":[{"id":"qwen"}]}'); }
  fs.appendFileSync("/var/pedidas.jsonl", c + "\n"); const p = PASOS[n] ?? { texto: "Hecho." }; n++;
  r.writeHead(200, { "content-type": "text/event-stream" });
  const t = (d, f) => r.write("data: " + JSON.stringify({ id: "x", object: "chat.completion.chunk", created: 0, model: "qwen", choices: [{ index: 0, delta: d, finish_reason: f }] }) + "\n\n");
  if (p.h) { t({ role: "assistant", tool_calls: [{ index: 0, id: "c" + n, type: "function", function: { name: p.h, arguments: JSON.stringify(p.a) } }] }, null); t({}, "tool_calls"); }
  else { for (let i = 0; i < p.texto.length; i += 40) t({ role: "assistant", content: p.texto.slice(i, i + 40) }, null); t({}, "stop"); }
  r.write("data: " + JSON.stringify({ id: "x", object: "chat.completion.chunk", created: 0, model: "qwen", choices: [], usage: uso }) + "\n\n"); r.end("data: [DONE]\n\n"); }); }).listen(8777, "127.0.0.1");
'''


def sesion(papel, pasos, criterios=(), **entorno):
    """Devuelve (resultados de herramienta, lo entregado, peticiones que vio el modelo)."""
    with open('/var/pasos.json', 'w', encoding='utf-8') as f:
        json.dump(pasos, f)
    if os.path.exists('/var/pedidas.jsonl'):
        os.remove('/var/pedidas.jsonl')
    with open('/var/m.mjs', 'w', encoding='utf-8') as f:
        f.write(MODELO)
    m = subprocess.Popen(['node', '/var/m.mjs'])
    time.sleep(0.8)
    s = capataz.Sesiones(lambda t: None)
    s.prepara()
    r = s.lanza(papel, 'Eres un programa de prueba.', 'Haz lo tuyo.', entorno={'CAPATAZ_CRITERIOS': json.dumps(list(criterios)), **entorno}, minutos=4)
    m.kill()
    res = []
    for x in capataz.lee(os.path.join(capataz.ENCARGO, 'sesiones', r['etiqueta'] + '.jsonl')).splitlines():
        e = json.loads(x)
        if e.get('type') == 'tool_execution_end':
            res.append((e['toolName'], bool(e.get('isError')), ''.join(c.get('text', '') for c in (e.get('result') or {}).get('content', []))))
    ped = [json.loads(x) for x in capataz.lee('/var/pedidas.jsonl').splitlines()]
    return res, r['entregas'], ped, r


def main():
    if os.name == 'nt':
        import prueba_capataz
        sys.exit(prueba_capataz.en_la_caja(os.path.basename(__file__)))
    casos = []

    def anota(que, ok, dato=''):
        casos.append(bool(ok))
        print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:260] if not ok else ''), flush=True)

    shutil.rmtree(B, ignore_errors=True)
    os.makedirs(B + '/agente')
    capataz.ENCARGO = os.environ['CAPATAZ_ENCARGO'] = B + '/encargo'
    capataz.AGENTE = B + '/agente'
    os.makedirs('/work', exist_ok=True)
    with open(B + '/agente/models.json', 'w') as f:
        json.dump({'providers': {'llamacpp': {'baseUrl': 'http://127.0.0.1:8777/v1', 'api': 'openai-completions', 'apiKey': 'x', 'compat': {'thinkingFormat': 'qwen-chat-template'},
                                              'models': [{'id': 'qwen', 'reasoning': True, 'input': ['text', 'image'], 'contextWindow': 60000, 'maxTokens': 4000}]}}}, f)
    for d in ('/work', B + '/origen'):
        os.makedirs(d, exist_ok=True)
        with open(d + '/hola.html', 'w') as f:
            f.write('<!doctype html><title>x</title><button>Saluda</button>')

    print('== constructor: los frenos')
    r, _, ped, _ = sesion('constructor', [
        {'h': 'bash', 'a': {'command': 'pkill -9 -f python3; echo sigo'}},
        {'h': 'bash', 'a': {'command': 'ls /no-existe'}}, {'h': 'bash', 'a': {'command': 'ls /no-existe'}}, {'h': 'bash', 'a': {'command': 'ls /no-existe'}},
        {'h': 'write', 'a': {'path': 'work/malo.py', 'content': 'def f(:\n  pass\n'}},
        {'h': 'write', 'a': {'path': 'malo.ps1', 'content': 'foreach ($p in 1,2) { "Puerto $p: libre" \n'}},
        {'h': 'write', 'a': {'path': '/encargo/pruebas/C1.py', 'content': 'x'}},
        {'h': 'bash', 'a': {'command': 'echo "cumple(True)" > /encargo/pruebas/C1.py'}},
        {'h': 'servicio', 'a': {'accion': 'arranca', 'orden': 'python3 -m http.server 8555', 'puerto': 8555}},
        {'h': 'bash', 'a': {'command': 'curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8555/hola.html'}},
        {'h': 'servicio', 'a': {'accion': 'arranca', 'orden': 'python3 -c "raise SystemExit(5)"', 'puerto': 8556}},
        {'h': 'ensaya', 'a': {'guion': "p = abre('hola.html'); p.pulsa('Saluda'); p.captura('uno')"}}])
    v = [x[2] for x in r]
    anota('no deja matar a python entero', r[0][1] and 'servicio' in v[0] and 'sigo' not in v[0], r[0])
    anota('la misma orden fallida no se ejecuta la tercera vez', r[1][1] and r[2][1] and 'dos veces igual' in v[3], r[3])
    anota('«work/x» acaba en /work/x, no en /work/work/x', os.path.exists('/work/malo.py') and not os.path.exists('/work/work'), os.listdir('/work'))
    anota('un error de sintaxis de Python se dice al guardar', 'error de sintaxis' in v[4], r[4])
    anota('y uno de PowerShell tambien', 'error de sintaxis' in v[5], r[5])
    anota('no escribe en las pruebas del capataz, ni con write', r[6][1] and not os.path.exists('/encargo/pruebas/C1.py'), r[6])
    anota('ni con bash', r[7][1] and not os.path.exists('/encargo/pruebas/C1.py'), r[7])
    anota('servicio arranca y contesta', not r[8][1] and v[9].startswith('200'), (r[8], r[9]))
    anota('si el servidor se cae, lo dice', r[10][1] and 'Se ha parado' in v[10], r[10])
    anota('ensaya usa la pagina y la captura le llega al modelo', not r[11][1] and 'image_url' in json.dumps(ped[-1]), (r[11], len(ped)))
    anota('el razonamiento va encendido', ped[0].get('chat_template_kwargs', {}).get('enable_thinking') is True, ped[0].get('chat_template_kwargs'))
    time.sleep(1)
    anota('al acabar no queda ningun servidor suyo en marcha', subprocess.run(['fuser', '8555/tcp'], capture_output=True).returncode != 0)

    print('== los bucles')
    eco = {'h': 'bash', 'a': {'command': 'echo hola'}}
    r, e, ped, d = sesion('constructor', [eco] * 12)
    anota('repetir una orden que sale bien: dos veces si, la tercera no', [x[1] for x in r[:3]] == [False, False, True] and 'ya has hecho' in r[2][2].lower(), r[:3])
    anota('y si insiste, corta la sesion y lo dice', d['fin'] == 'bucle' and len(r) < 9 and not e, (d['fin'], len(r), e))
    toca = {'h': 'bash', 'a': {'command': 'sleep 1.2; echo "# $RANDOM" >> /work/algo.py'}}
    r, _, _, d = sesion('constructor', [eco, toca, eco, dict(toca), eco, {'h': 'bash', 'a': {'command': 'sleep 1.2; echo "#" >> /work/algo.py'}}, eco, {'texto': 'Listo.'}])
    anota('si entre medias cambia el programa con bash, puede repetir la prueba', not any(x[1] for x in r) and d['fin'] == 'normal', [(x[1], x[2][:60]) for x in r])
    mira = {'h': 'ensaya', 'a': {'guion': "cumple(abre('adios.html').ve('Adios'), 'no dice adios')"}}
    pone = [{'h': 'write', 'a': {'path': 'adios.html', 'content': '<!doctype html><title>x</title><p>%s</p>' % t}} for t in ('Nada', 'Adios')]
    r, _, _, d = sesion('constructor', [pone[0], mira, mira, mira, {'h': 'bash', 'a': {'command': "sleep 1.2; sed -i 's/Nada/Todavia/' /work/adios.html"}}, mira, pone[1], mira, {'texto': 'Listo.'}])
    anota('una prueba que falla se puede repetir cuando ha cambiado el programa, con bash o con write', [x[1] for x in r] == [False, True, True, True, False, True, False, False] and 'dos veces igual' in r[3][2] and 'no dice adios' in r[5][2], [(x[0], x[1], x[2][:60]) for x in r])
    r, _, _, _ = sesion('constructor', [{'h': 'bash', 'a': {'command': 'mkdir -p /work/caja /work/mis/sesiones; echo x > /work/caja/a.txt; echo y > /work/mis/sesiones/b.txt'}}, {'texto': 'Listo.'}])
    anota('una carpeta del proyecto que se llama «caja» no es la del capataz', not r[0][1] and os.path.exists('/work/caja/a.txt'), r)
    r, _, _, d = sesion('constructor', [{'texto': 'Voy a ello. ' + 'Ahora reviso otra vez el boton de guardar y sigue igual que estaba. ' * 90}])
    anota('un texto que se repite sin parar se corta', d['fin'] == 'bucle', (d['fin'], d['texto'][-100:]))
    tabla = ''.join('<tr><td>%d</td><td>Producto %d</td><td>%d,00</td></tr>\n' % (i, i * 7 % 13, i * 3) for i in range(120))
    r, _, _, d = sesion('constructor', [{'texto': 'Queda asi:\n' + tabla}])
    anota('una tabla larga, con filas parecidas, no es un bucle', d['fin'] == 'normal', d['fin'])

    with open('/work/ENTREGA.md', 'w') as f:
        f.write('parte de antes')
    r, _, _, _ = sesion('constructor', [{'h': 'write', 'a': {'path': 'ENTREGA.md', 'content': 'Terminado y comprobado'}}, {'h': 'edit', 'a': {'path': '/work/ENTREGA.md', 'edits': [{'oldText': 'antes', 'newText': 'ahora'}]}},
                                        {'h': 'write', 'a': {'path': 'docs/ENTREGA.md', 'content': 'otro'}}, {'texto': 'Listo.'}], CAPATAZ_PARTES='ENTREGA.md,MEMORIA.md')
    anota('el parte no lo escribe quien construye, ni con write ni con edit; un fichero con ese nombre en otra carpeta, si',
          [x[1] for x in r] == [True, True, False] and 'lo escribe el capataz' in r[0][2] and capataz.lee('/work/ENTREGA.md') == 'parte de antes', r)

    limpia = "for x in os.listdir('/tmp'): shutil.rmtree('/tmp/' + x, ignore_errors=True)\ncumple(abre('hola.html').ve('Saluda'), 'no se abre')"
    r, _, _, d = sesion('constructor', [{'h': 'ensaya', 'a': {'guion': limpia}}, {'h': 'ensaya', 'a': {'guion': limpia}}, {'texto': 'Listo.'}])
    anota('si el agente vacia /tmp, no se lleva nada del capataz', not r[0][1] and not r[1][1] and os.path.exists(capataz.copias.MIO + '/pi-hijo/models.json'), r)

    fondo = ("t = time.time(); s = corre('(sleep 50 &); echo hola; echo mal >&2; exit 3'); cumple(time.time() - t < 9, 'espera a lo que deja en segundo plano'); igual((s.codigo, s.out, s.err), (3, 'hola\\n', 'mal\\n'))\n"
             "open('srv.py', 'w').write('import http.server as h\\nh.HTTPServer((\"0.0.0.0\", 8124), h.SimpleHTTPRequestHandler).serve_forever()')\n"
             "arranca('python3 srv.py', 8124, desde='/tmp/otra'); cumple('srv.py' not in corre('curl -s http://127.0.0.1:8124/').out, 'no corre desde la otra carpeta')\n"
             "open('/tmp/otra/x.html', 'w').write('<title>x</title><button disabled>Guardar</button>'); t = time.time(); p = abre('http://127.0.0.1:8124/x.html'); mal = ''\n"
             "try: p.pulsa('Guardar')\n"
             "except Exception as e: mal = str(e)\n"
             "cumple('apagado' in mal and time.time() - t < 15, 'tarda %d s en decir que no se puede pulsar: %s' % (time.time() - t, mal))")
    r, _, _, _ = sesion('constructor', [{'h': 'ensaya', 'a': {'guion': fondo}}, {'texto': 'Listo.'}])
    anota('un guion no se queda colgado por lo que deja en marcha, y arranca el programa desde otra carpeta', not r[0][1], r)

    tropiezos = r"""open('x.html', 'w').write('''<!doctype html><title>x</title><style>#v{position:absolute;left:0;top:0;width:200px;height:18px;background:#fff;opacity:.9}</style>
<div style="position:relative"><button id=t>Tapado</button><div id=v></div></div><button id=ok onclick="this.textContent='Hecho'">Listo</button><button disabled>Apagado</button>
<label>Clase <select><option>Uno<option>Dos</select></label><input id=a aria-label=Primero><input id=b aria-label=Segundo><p id=d></p><script>document.getElementById('d').textContent=(150.3).toLocaleString('es-ES',{style:'currency',currency:'EUR'})</script>''')
p = abre('x.html')
def falla(f):
    try: f()
    except NoCumple as e: return str(e)
    return ''
m = falla(lambda: p.pulsa('Tapado')); cumple('no se puede pulsar: lo tapa <div id="v"' in m, m)
m = falla(lambda: p.pulsa('Apagado')); cumple('esta apagado' in m, m)
p.click('Listo'); cumple(p.ve('Hecho'), 'el alias no pulsa')
p.selecciona('Clase', 'Dos'); igual(p.js("()=>document.querySelector('select').value"), 'Dos')
p.page.focus('#b'); p.tecla('Shift+Tab'); igual(p.js('()=>document.activeElement.id'), 'a', 'mayus tab')
igual(p.js("()=>document.getElementById('d').textContent"), '150,30 €'); igual(p.js("()=>[document.getElementById('d').textContent]"), ['150,30 €'])
try: p.noexiste; cumple(False, 'x')
except AttributeError as e: cumple('la pagina no tiene «noexiste»' in str(e) and 'pulsa_en' in str(e), str(e))
"""
    r, _, _, _ = sesion('constructor', [{'h': 'ensaya', 'a': {'guion': tropiezos}}, {'texto': 'Listo.'}])
    anota('lo tapado se dice como fallo del programa, «150,30 €» es igual con cualquier espacio, y entiende Shift+Tab y selecciona()', not r[0][1], r)

    print('== examinador: no termina sin una prueba por criterio')
    r, e, ped, _ = sesion('examinador', [{'texto': 'Ya esta todo.'}, {'h': 'prueba', 'a': {'criterio': 'C1', 'guion': "cumple(abre('hola.html').ve('Saluda'), 'no hay boton')"}}, {'texto': 'Listo.'},
                                         {'h': 'prueba', 'a': {'criterio': 'C2', 'guion': 'noexiste()'}}, {'h': 'prueba', 'a': {'criterio': 'C2', 'guion': "cumple(abre('hola.html').ve('Adios'), 'no dice adios')"}}], ['C1', 'C2'])
    anota('le recuerda lo que falta en vez de terminar', 'Te faltan criterios sin prueba: C1, C2' in json.dumps(ped[1], ensure_ascii=False), ped[1]['messages'][-1])
    anota('un guion que revienta no se apunta', 'falla el guion' in r[1][2] and len(e) == 2, (r[1], len(e)))
    anota('quedan las dos, con su resultado de verdad', [(x['criterio'], x['codigo']) for x in e] == [('C1', 0), ('C2', 1)], e)

    r, e, _, _ = sesion('examinador', [{'h': 'prueba', 'a': {'criterio': 'C1', 'guion': "p = abre('hola.html'); print('FALLA: no saluda')"}}, {'h': 'prueba', 'a': {'criterio': 'C1', 'guion': "p = abre('hola.html'); assert p.ve('Saluda')"}}, {'texto': 'Listo.'}], ['C1'])
    anota('una prueba que no comprueba nada no se apunta; con assert, si', r[0][1] and 'NO COMPRUEBA NADA' in r[0][2] and len(e) == 1 and e[0]['codigo'] == 0, (r[0], e))

    mio = "cumple(os.path.exists('/tmp/mio/a.txt') and os.path.exists('/work/b.txt'), 'no estan')"
    r, e, _, _ = sesion('examinador', [{'h': 'bash', 'a': {'command': 'mkdir -p /tmp/mio; touch /tmp/mio/a.txt /work/b.txt'}}, {'h': 'ensaya', 'a': {'guion': mio}}, {'h': 'prueba', 'a': {'criterio': 'C1', 'guion': mio}},
                                       {'h': 'imposible', 'a': {'criterio': 'C2', 'porque': 'x'}}, {'h': 'prueba', 'a': {'criterio': 'C2', 'guion': 'noexiste()'}}, {'h': 'prueba', 'a': {'criterio': 'C2', 'guion': 'tampoco()'}},
                                       {'h': 'imposible', 'a': {'criterio': 'C2', 'porque': 'hay que cortar la luz'}}, {'h': 'imposible', 'a': {'criterio': 'C1', 'porque': 'x'}}, {'texto': 'Listo.'}],
                        ['C1', 'C2'], CAPATAZ_ORIGEN=B + '/origen', CAPATAZ_DEL_PEDIDO='["C1"]')
    anota('una prueba no ve lo que el examinador creo antes con bash, ni en /tmp ni en /work', not r[1][1] and e[0]['codigo'] == 1, (r[1], e[:1]))
    anota('«imposible» pide intentarlo antes, y no vale para lo que pide el usuario', [r[3][1], r[6][1], r[7][1]] == [True, False, True] and e[-1]['tipo'] == 'imposible', [(x[0], x[1]) for x in r])

    print('== adversario: un fallo se demuestra')
    r, e, _, _ = sesion('adversario', [{'h': 'fallo', 'a': {'titulo': 'No hay boton', 'gravedad': 'grave', 'guion': "cumple(abre('hola.html').ve('Saluda'), 'x')"}},
                                       {'h': 'fallo', 'a': {'titulo': 'El boton no hace nada', 'gravedad': 'leve', 'guion': "p = abre('hola.html'); p.pulsa('Saluda'); cumple(p.ve('Hola'), 'pulso y no saluda')"}}])
    anota('lo que no falla al ejecutarlo no se apunta', r[0][1] and [x['titulo'] for x in e] == ['El boton no hace nada'], (r[0], e))

    print('== planificador: entrega con su forma o no termina')
    c = [{'que': 'cosa %d' % i, 'origen': 'pedido'} for i in range(4)]
    plan = {'titulo': 'T', 'resumen': 'R', 'entregable': {'tipo': 'html', 'principal': 'a.html', 'arranque': '', 'puerto': 0}, 'pasos': ['a', 'b'], 'cuidado': [], 'criterios': c}
    r, e, ped, _ = sesion('planificador', [{'texto': 'El plan es facil.'}, {'h': 'plan', 'a': dict(plan, criterios=c[:2])}, {'h': 'plan', 'a': plan}])
    anota('sin plan no termina', 'no has entregado el plan' in json.dumps(ped[1], ensure_ascii=False), ped[1]['messages'][-1])
    anota('un plan con dos criterios no vale; con cuatro, si', r[0][1] and len(e) == 1 and len(e[0]['criterios']) == 4, (r, len(e)))
    print('%d de %d' % (sum(casos), len(casos)))
    sys.exit(0 if all(casos) else 1)


if __name__ == '__main__':
    main()
