# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES        la prueba de extensiones\encargo.ts: Pi en pantalla, tecleando como una persona
  DENTRO        lo que corre en la caja: un modelo simulado, un capataz de mentira y un terminal
  main()        la lanza en la caja

---

Sin el motor. Comprueba que una pregunta la contesta el modelo, que un encargo se lo lleva el
capataz, que lo que se escribe mientras trabaja queda apuntado, que `/para` lo para y que el
parte sale en la conversacion. Y que si el modelo toma un encargo por charla y se pone a programar,
se lo lleva el capataz; un texto suelto, en cambio, lo escribe el.

    python -P prueba_encargo.py
"""
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import ajustes                                                          # noqa: E402
WSLC, IMAGEN = ajustes.WSLC, ajustes.IMAGEN

DENTRO = r'''
import json, os, pty, re, select, struct, fcntl, termios, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
vistas = []
class M(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.sal('{"data":[{"id":"qwen"}]}', 'application/json')
    def sal(self, t, tipo):
        b = t.encode(); self.send_response(200); self.send_header('Content-Type', tipo); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers['Content-Length']))); s = json.dumps(d['messages'], ensure_ascii=False); vistas.append(s)
        if 'Clasifica su ultimo mensaje' in s:
            t = 'encargo' if 'hazme' in d['messages'][-1]['content'] else 'charla'
            return self.sal(json.dumps({'choices': [{'message': {'role': 'assistant', 'content': json.dumps({'tipo': t})}}]}), 'application/json')
        c = lambda dl, f: 'data: ' + json.dumps({'id': 'x', 'object': 'chat.completion.chunk', 'created': 0, 'model': 'qwen', 'choices': [{'index': 0, 'delta': dl, 'finish_reason': f}]}) + '\n\n'
        u = [m for m in d['messages'] if m['role'] == 'user'][-1]['content']; u = u if isinstance(u, str) else json.dumps(u, ensure_ascii=False)
        f = '/work/horas.py' if 'programita' in u else '/work/compra.md' if 'la compra' in u else ''
        if f and d['messages'][-1]['role'] == 'user':
            return self.sal(c({'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 't1', 'type': 'function', 'function': {'name': 'write', 'arguments': json.dumps({'path': f, 'content': 'pan'})}}]}, None) + c({}, 'tool_calls') + 'data: [DONE]\n\n', 'text/event-stream')
        self.sal(c({'role': 'assistant', 'content': 'SON LAS CINCO'}, None) + c({}, 'stop') + 'data: [DONE]\n\n', 'text/event-stream')
threading.Thread(target=ThreadingHTTPServer(('127.0.0.1', 8777), M).serve_forever, daemon=True).start()
for d in ('/agente/extensions', '/caja/capataz', '/encargo', '/sesiones'): os.makedirs(d, exist_ok=True)
open('/agente/extensions/encargo.ts', 'w').write(open('/ext/encargo.ts').read())
open('/agente/models.json', 'w').write(json.dumps({'providers': {'llamacpp': {'baseUrl': 'http://127.0.0.1:8777/v1', 'api': 'openai-completions', 'apiKey': 'x', 'models': [{'id': 'qwen', 'contextWindow': 60000, 'maxTokens': 4000}]}}}))
open('/caja/capataz/capataz.py', 'w').write("""import sys, time
print('09:00 ENCARGO: ' + (open('/encargo/pedido-nuevo.md').read().strip() if '--pedido-de' in sys.argv else 'RETOMADO'), flush=True)
for i in range(12): print('09:0%d PASO %d del capataz' % (i, i), flush=True); time.sleep(1)
open('/work/ENTREGA.md', 'w').write('# La web\\n\\nPARTE FINAL: 4 de 4 pruebas bien')
""")
pid, fd = pty.fork()
if pid == 0:
    os.chdir('/work'); os.environ.update(MOTOR='http://127.0.0.1:8777/v1', TERM='xterm-256color')
    os.execvp('pi', ['pi', '--offline', '--agent-dir', '/agente', '--session-dir', '/sesiones', '--model', 'llamacpp/qwen', '--tui-mode', 'regular'])
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', 45, 150, 0, 0)); buf = ''
def lee(seg, hasta=None):
    global buf
    fin = time.time() + seg
    while time.time() < fin:
        if select.select([fd], [], [], .2)[0]:
            try: buf += os.read(fd, 65536).decode('utf-8', 'replace')
            except OSError: return False
        limpio = re.sub(r'\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][0-9A-B]|\x1b[78=>]|\r', '', buf)
        if hasta and hasta in limpio: return True
    return hasta is None
def teclea(t):
    global buf
    buf = ''
    for x in t: os.write(fd, x.encode()); time.sleep(.015)
    time.sleep(.3); os.write(fd, b'\r')
casos = []
def anota(q, ok): casos.append(bool(ok)); print('  %s %s' % ('OK   ' if ok else 'FALLA', q), flush=True); ok or print('      se veia:', re.sub(r'\x1b\[[0-9;?<>=]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\r', '', buf)[-900:])
lee(6)
teclea('que hora es ahora?'); anota('una pregunta la contesta el modelo', lee(15, 'SON LAS CINCO') and not os.path.exists('/encargo/pedido-nuevo.md'))
lee(1); teclea('hazme una web para apuntar cosas'); anota('un encargo se lo lleva el capataz, y se ve por donde va', lee(15, 'PASO 2 del capataz'))
anota('el pedido llega entero, con lo ultimo que se hablo', open('/encargo/pedido-nuevo.md').read().startswith('hazme una web para apuntar cosas') and 'SON LAS CINCO' in open('/encargo/pedido-nuevo.md').read())
teclea('y que sea azul'); lee(2); anota('lo que escribe mientras trabaja queda apuntado', os.path.exists('/encargo/notas.md') and 'y que sea azul' in open('/encargo/notas.md').read())
anota('al terminar sale el parte en la conversacion', lee(25, 'PARTE FINAL: 4 de 4'))
lee(1); teclea('como se abre?'); anota('y despues se puede preguntar por el', lee(15, 'SON LAS CINCO') and 'PARTE FINAL' in vistas[-1])
lee(1); teclea('/programa un reloj'); anota('/programa tambien va al capataz', lee(15, 'un reloj') and lee(10, 'PASO 1 del capataz') and open('/encargo/pedido-nuevo.md').read().strip() == 'un reloj')
teclea('/pagina otra cosa'); anota('con uno en marcha, otro no se cuela', lee(6, 'Ya hay un encargo en marcha') and 'otra cosa' not in open('/encargo/pedido-nuevo.md').read())
teclea('/para'); time.sleep(3); anota('/para lo para', lee(8, 'se ha parado') and subprocess.run(['pgrep', '-f', 'capataz.py'], capture_output=True).returncode != 0)
lee(1); teclea('/retoma'); anota('/retoma lo sigue', lee(12, 'RETOMADO')); lee(25, 'PARTE FINAL')
lee(1); teclea('apunta en un fichero la compra'); anota('un texto suelto lo escribe el modelo', lee(15, 'SON LAS CINCO') and os.path.exists('/work/compra.md') and 'la compra' not in open('/encargo/pedido-nuevo.md').read())
open('/encargo/estado.json', 'w').write('{"pedidos": ["x"], "terminado": true, "completo": false}')
lee(1); teclea('/sigue'); anota('/sigue retoma lo que quedo por arreglar', lee(12, 'RETOMADO')); lee(25, 'PARTE FINAL'); os.remove('/encargo/estado.json')
lee(1); teclea('me vendria bien un programita de horas'); anota('si se pone a programar en la charla, se lo lleva el capataz', lee(15, 'PASO 1 del capataz') and 'programita de horas' in open('/encargo/pedido-nuevo.md').read() and not os.path.exists('/work/horas.py'))
os.kill(pid, 9); print('%d de %d' % (sum(casos), len(casos))); sys.exit(0 if all(casos) else 1)
'''


def main():
    p = subprocess.run([WSLC, 'run', '--rm', '-i', '--name', 'caja-9-tecleo', '-v', os.path.join(AQUI, 'extensiones') + ':/ext:ro',
                        IMAGEN, 'python3', '-u', '-'], input=DENTRO.encode('utf-8'), capture_output=True, timeout=400)
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')         # type: ignore
    print(p.stdout.decode('utf-8', 'replace') + p.stderr.decode('utf-8', 'replace')[-1500:])
    q = subprocess.run([WSLC, 'run', '--rm', '--name', 'caja-9-programa', '-v', os.path.join(AQUI, 'extensiones') + ':/ext:ro', '-v', AQUI + ':/p:ro',
                        IMAGEN, 'node', '--no-warnings', '/p/prueba_programa.mjs'], capture_output=True, timeout=120)
    print(q.stdout.decode('utf-8', 'replace') + q.stderr.decode('utf-8', 'replace')[-600:])
    return p.returncode or q.returncode


if __name__ == '__main__':
    sys.exit(main())
