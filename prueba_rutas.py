# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES             prueba de extensiones\rutas.ts SIN el motor: Pi dentro de una caja, con
                     un modelo simulado que le pide escribir por una ruta de Windows
  MODELO             el servidor simulado (Node): contesta como el motor, siempre lo mismo
  CASOS_NUEVOS       los casos que solo pasan con CAJA_WINDOWS; el control los quiere en rojo
  CASOS_EXTENSION    los que solo pasan con rutas.ts; --sin-extension los quiere en rojo
  corre()            Pi en modo RPC: arranca la caja, manda la tarea y recoge lo que sale
  comprueba()        los casos R, sobre lo recogido y sobre la carpeta
  en_pantalla()      Pi en modo pantalla, en un terminal simulado: lo que se pinta
  comprueba_pantalla()  los casos P, sobre lo pintado
  main()             linea de comandos

---

El agente da las rutas de dentro de la caja: con «/work/INFORME_SPEEDRUN.md», quien lo usa
no sabe donde esta eso en Windows. `rutas.ts` lo
arregla en codigo, no con una norma al modelo: enseña la ruta de Windows en el pie de Pi y en
cada fichero que escribe, y entiende las rutas de Windows que le den.

La prueba no toca el motor de verdad, que puede estar en uso. Un servidor simulado,
dentro de la misma caja, contesta como el motor y pide cinco cosas en orden: escribir con
la ruta de Windows de la carpeta, escribir en una subcarpeta con la ruta de siempre,
escribir en «work/tres.md», escribir en /agente y terminar. Las dos penultimas son las
reglas de antes, que el arreglo reescribio. En modo RPC, lo que en pantalla es el pie y los
avisos sale como JSON por la
salida estandar. En modo pantalla (`--pantalla`) se teclea como una persona dentro de `script`,
que hace de terminal, y se busca lo pintado.

Medido reproduciendo lo pintado con `pyte` (160x40): el pie «/work = C:\...» se
queda abajo toda la sesion. Cada aviso «En Windows: ...» sale encima del pie al escribir el
fichero, y el siguiente lo sustituye. Sin la pausa del modelo simulado, dos escrituras en el
mismo instante solo dejan pintar el segundo aviso.

    python -P prueba_rutas.py                       # R1-R9 deben pasar (unos 3 s)
    python -P prueba_rutas.py --control             # sin CAJA_WINDOWS: R1-R4 en rojo
    python -P prueba_rutas.py --sin-extension       # sin rutas.ts: R1-R4, R8 y R9 en rojo
    python -P prueba_rutas.py --pantalla            # P1-P4 deben pasar (unos 40 s)
    python -P prueba_rutas.py --pantalla --control  # sin CAJA_WINDOWS: P1-P3 en rojo
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)
import caja                                                            # noqa: E402

BASE = os.path.join(tempfile.gettempdir(), 'prueba-rutas-agente')
caja.ENCARGOS = os.path.join(BASE, 'encargos')       # que la prueba no deje carpetas en las suyas
caja.MOTOR_HOST = '127.0.0.1'                      # el modelo simulado esta en la propia caja

# El servidor escucha en el 8099 de la PROPIA caja: Pi lo alcanza en 127.0.0.1, con la misma
# configuracion que hace caja.py. Dentro de la caja, 127.0.0.1 es la caja: no hay choque
# con el motor de verdad. Cuenta los resultados de herramienta que ya lleva la
# conversacion y da el paso siguiente.
MODELO = r"""
import http from "node:http";
const W = process.env.MODELO_WINDOWS;
const PASOS = [
  { tool: "write", args: { path: W + "\\informe.md", content: "uno\n" } },
  { tool: "write", args: { path: "notas/dos.md", content: "dos\n" } },
  { tool: "write", args: { path: "work/tres.md", content: "tres\n" } },
  { tool: "write", args: { path: "/agente/cuatro.md", content: "cuatro\n" } },
  { text: "Hecho." },
];
const USO = { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 };
// La pausa hace de tiempo de pensar: sin ella, dos escrituras caen en el mismo instante.
const PAUSA = Number(process.env.MODELO_PAUSA_MS || 0);
function trozo(res, delta, fin) {
  res.write("data: " + JSON.stringify({ id: "simulado", object: "chat.completion.chunk",
    created: 0, model: "qwen", choices: [{ index: 0, delta, finish_reason: fin }] }) + "\n\n");
}
function llamada(paso, n) {
  return [{ index: 0, id: "call_" + n, type: "function",
            function: { name: paso.tool, arguments: JSON.stringify(paso.args) } }];
}
http.createServer((req, res) => {
  let cuerpo = "";
  req.on("data", (d) => (cuerpo += d));
  req.on("end", () => setTimeout(() => {
    if (!req.url.endsWith("/chat/completions")) {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ data: [{ id: "qwen" }] }));
      return;
    }
    const pet = JSON.parse(cuerpo);
    const n = pet.messages.filter((m) => m.role === "tool").length;
    const paso = PASOS[Math.min(n, PASOS.length - 1)];
    process.stderr.write("simulado: " + n + " resultados -> " + (paso.tool || "texto") + "\n");
    if (!pet.stream) {
      const msg = paso.tool ? { role: "assistant", content: null, tool_calls: llamada(paso, n) }
                            : { role: "assistant", content: paso.text };
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ id: "simulado", object: "chat.completion", created: 0,
        model: "qwen", choices: [{ index: 0, message: msg,
        finish_reason: paso.tool ? "tool_calls" : "stop" }], usage: USO }));
      return;
    }
    res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache" });
    if (paso.tool) {
      trozo(res, { role: "assistant", tool_calls: llamada(paso, n) }, null);
      trozo(res, {}, "tool_calls");
    } else {
      trozo(res, { role: "assistant", content: paso.text }, null);
      trozo(res, {}, "stop");
    }
    res.write("data: " + JSON.stringify({ id: "simulado", object: "chat.completion.chunk",
      created: 0, model: "qwen", choices: [], usage: USO }) + "\n\n");
    res.end("data: [DONE]\n\n");
  }, PAUSA));
}).listen(8099, "127.0.0.1", () => process.stderr.write("simulado: escucha en el 8099\n"));
"""

CASOS_NUEVOS = ('R1', 'R2', 'R3', 'R4', 'P1', 'P2', 'P3')
CASOS_EXTENSION = CASOS_NUEVOS + ('R8', 'R9')
DIALOGOS = ('select', 'confirm', 'input', 'editor')
# Secuencias de control del terminal: color, cursor, titulo y retorno de carro.
ANSI = re.compile(r'\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)'
                  r'|\x1b[()][0-9A-B]|\x1b[78=>]|\r')


def _lee(ruta):
    try:
        return io.open(ruta, encoding='utf-8', errors='replace').read()
    except OSError:
        return None


def _prepara(control, sin_extension=False):
    """Carpeta limpia, modelo simulado y montajes de caja.py. Devuelve (carpeta, modelo,
    montajes). Con `control`, sin CAJA_WINDOWS; con `sin_extension`, sin rutas.ts.

    Todo se borra al EMPEZAR, no al terminar: si la corrida anterior se corto, su carpeta
    sigue ahi."""
    shutil.rmtree(BASE, ignore_errors=True)
    carpeta = os.path.join(BASE, 'carpeta')
    modelo = os.path.join(BASE, 'modelo')
    for d in (carpeta, modelo):
        os.makedirs(d)
    io.open(os.path.join(modelo, 'm.mjs'), 'w', encoding='utf-8', newline='\n').write(MODELO)
    # contexto_motor() le pregunta al motor de verdad; aqui no se toca.
    caja.contexto_motor = lambda defecto=32768: 32768
    _cfg, _ses, montajes = caja._monta('pi', carpeta, '127.0.0.1',
                                       config=os.path.join(BASE, 'config'),
                                       sesiones=os.path.join(BASE, 'sesiones'))
    if control:
        sin = []
        for i, m in enumerate(montajes):
            if m.startswith('CAJA_WINDOWS=') or (m == '-e' and i + 1 < len(montajes)
                                                 and montajes[i + 1].startswith('CAJA_WINDOWS=')):
                continue
            sin.append(m)
        montajes = sin
    if sin_extension:
        os.remove(os.path.join(BASE, 'config', 'extensions', 'rutas.ts'))
    return carpeta, modelo, montajes


def corre(control=False, tope=120, sin_extension=False):
    """Pi en modo RPC. Devuelve (registros, carpeta, salida_de_error)."""
    carpeta, modelo, montajes = _prepara(control, sin_extension)
    nombre = 'prueba-rutas-%d-%s' % (os.getpid(), time.strftime('%H%M%S'))
    orden = ([caja.WSLC, 'run', '--rm', '-i', '--name', nombre] + montajes
             + ['-v', '%s:/modelo' % modelo, '-e', 'MODELO_WINDOWS=%s' % carpeta, caja.IMAGEN,
                'sh', '-c', 'node /modelo/m.mjs & sleep 1; exec %s --mode rpc'
                % ' '.join(caja._PI)])
    p = subprocess.Popen(orden, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)
    registros, errores = [], []
    fin = threading.Event()

    def lee_salida():
        for linea in p.stdout:
            try:
                r = json.loads(linea.decode('utf-8', 'replace').strip())
            except ValueError:
                continue
            registros.append(r)
            if r.get('type') == 'extension_ui_request' and r.get('method') in DIALOGOS:
                try:          # un dialogo bloquearia la corrida: se cancela y se apunta
                    p.stdin.write((json.dumps({'type': 'extension_ui_response',
                                               'id': r.get('id'), 'cancelled': True})
                                   + '\n').encode('utf-8'))
                    p.stdin.flush()
                except OSError:
                    pass
            if r.get('type') == 'agent_settled':
                fin.set()

    def lee_errores():
        for linea in p.stderr:
            errores.append(linea.decode('utf-8', 'replace').rstrip())

    hilos = [threading.Thread(target=lee_salida, daemon=True),
             threading.Thread(target=lee_errores, daemon=True)]
    for h in hilos:
        h.start()
    time.sleep(3)
    p.stdin.write((json.dumps({'id': 'p1', 'type': 'prompt',
                               'message': 'Escribe el informe.'}) + '\n').encode('utf-8'))
    p.stdin.flush()
    fin.wait(tope)
    try:
        p.stdin.close()
    except OSError:
        pass
    try:
        p.wait(timeout=15)
    except subprocess.TimeoutExpired:
        subprocess.run([caja.WSLC, 'kill', nombre], capture_output=True)
        p.wait(timeout=15)
    for h in hilos:
        h.join(timeout=5)
    return registros, carpeta, errores


def comprueba(registros, carpeta):
    """[(caso, bien, detalle)]."""
    ui = [r for r in registros if r.get('type') == 'extension_ui_request']
    pies = [r.get('statusText') or '' for r in ui if r.get('method') == 'setStatus']
    avisos = [r.get('message') or '' for r in ui if r.get('method') == 'notify']
    dialogos = [r.get('method') for r in ui if r.get('method') in DIALOGOS]
    informe = os.path.join(carpeta, 'informe.md')
    dos = os.path.join(carpeta, 'notas', 'dos.md')
    texto = json.dumps(registros, ensure_ascii=False)
    return [
        ('R1', any(carpeta in s and '/work' in s for s in pies),
         'el pie dice que /work es %s · pie: %r' % (carpeta, pies)),
        ('R2', any(informe in a for a in avisos), 'aviso con %s' % informe),
        ('R3', any(dos in a for a in avisos), 'aviso con %s · avisos: %r' % (dos, avisos)),
        ('R4', _lee(informe) == 'uno\n',
         'la ruta de Windows escribio en la carpeta: informe.md = %r' % _lee(informe)),
        ('R5', _lee(dos) == 'dos\n', 'la ruta de siempre sigue igual: %r' % _lee(dos)),
        ('R6', 'Hecho.' in texto and any(r.get('type') == 'agent_settled' for r in registros),
         'el agente termino'),
        ('R7', not dialogos, 'ningun dialogo pidio respuesta: %r' % dialogos),
        # Las reglas de antes, que el arreglo reescribio (corrige()).
        ('R8', _lee(os.path.join(carpeta, 'tres.md')) == 'tres\n'
         and not os.path.exists(os.path.join(carpeta, 'work')),
         '«work/tres.md» va a la raiz de la carpeta: %r' % _lee(os.path.join(carpeta, 'tres.md'))),
        ('R9', not os.path.exists(os.path.join(BASE, 'config', 'cuatro.md'))
         and any(r.get('type') == 'tool_execution_end' and 'configuracion de la caja'
                 in json.dumps(r, ensure_ascii=False) for r in registros),
         '«/agente/cuatro.md» se bloquea y no se escribe'),
    ]


def en_pantalla(control=False, tope=120):
    """Pi en modo pantalla (el de la conversacion), dentro de `script`, que hace de terminal de
    160x40. Se teclea como una persona: la tarea, Intro, y /quit cuando ha terminado. El modelo
    simulado piensa 3 s por paso. Devuelve (lo pintado sin secuencias de control, carpeta)."""
    carpeta, modelo, montajes = _prepara(control)
    pi = ' '.join(caja.ARNESES['pi']['interactivo'])
    dentro = ("node /modelo/m.mjs & sleep 1; "
              "(sleep 5; printf 'Escribe el informe.'; sleep 1; printf '\\r'; sleep 24; "
              "printf '/quit'; sleep 1; printf '\\r'; sleep 3) | "
              "script -qfec 'stty cols 160 rows 40; %s' /dev/null > /modelo/pantalla.txt 2>&1"
              % pi)
    nombre = 'prueba-pantalla-%d-%s' % (os.getpid(), time.strftime('%H%M%S'))
    orden = ([caja.WSLC, 'run', '--rm', '--name', nombre] + montajes
             + ['-v', '%s:/modelo' % modelo, '-e', 'MODELO_WINDOWS=%s' % carpeta,
                '-e', 'MODELO_PAUSA_MS=3000', '-e', 'TERM=xterm-256color', caja.IMAGEN,
                'sh', '-c', dentro])
    try:
        subprocess.run(orden, capture_output=True, timeout=tope)
    except subprocess.TimeoutExpired:
        subprocess.run([caja.WSLC, 'kill', nombre], capture_output=True)
    return ANSI.sub('', _lee(os.path.join(modelo, 'pantalla.txt')) or ''), carpeta


def comprueba_pantalla(pintado, carpeta):
    """[(caso, bien, detalle)] sobre lo que pinto Pi."""
    informe = os.path.join(carpeta, 'informe.md')
    dos = os.path.join(carpeta, 'notas', 'dos.md')
    return [
        ('P1', ('/work = ' + carpeta) in pintado, 'el pie dice /work = %s' % carpeta),
        ('P2', ('En Windows: ' + informe) in pintado, 'se pinta el aviso de %s' % informe),
        ('P3', ('En Windows: ' + dos) in pintado, 'se pinta el aviso de %s' % dos),
        ('P4', 'Hecho.' in pintado, 'se pinta la respuesta final · %d caracteres' % len(pintado)),
    ]


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')     # type: ignore
    except Exception:                                                  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--control', action='store_true',
                    help='sin CAJA_WINDOWS: los casos nuevos deben fallar y los demas pasar')
    ap.add_argument('--sin-extension', action='store_true',
                    help='sin rutas.ts: R1-R4, R8 y R9 deben fallar y los demas pasar')
    ap.add_argument('--pantalla', action='store_true',
                    help='Pi en modo pantalla, en un terminal simulado (unos 40 s)')
    a = ap.parse_args()
    t0 = time.time()
    errores = []
    if a.pantalla:
        pintado, carpeta = en_pantalla(control=a.control)
        casos = comprueba_pantalla(pintado, carpeta)
    else:
        registros, carpeta, errores = corre(control=a.control, sin_extension=a.sin_extension)
        casos = comprueba(registros, carpeta)
    for caso, bien, detalle in casos:
        print('%s %s  %s' % ('PASA ' if bien else 'FALLA', caso, detalle))
    print('--- %.1f s' % (time.time() - t0))
    if a.control or a.sin_extension:
        rojos = CASOS_EXTENSION if a.sin_extension else CASOS_NUEVOS
        nuevos = [c for c, _b, _d in casos if c in rojos]
        esperado = all(bien != (caso in rojos) for caso, bien, _ in casos)
        print('CONTROL %s: %s, fallan %s y pasan los demas'
              % ('OK' if esperado else 'MAL',
                 'sin rutas.ts' if a.sin_extension else 'sin CAJA_WINDOWS', '-'.join(nuevos)))
        return 0 if esperado else 1
    bien = sum(1 for _c, b, _d in casos if b)
    print('%d de %d' % (bien, len(casos)))
    if bien < len(casos):
        print('\n'.join(errores[-30:]))
    return 0 if bien == len(casos) else 1


if __name__ == '__main__':
    sys.exit(main())
