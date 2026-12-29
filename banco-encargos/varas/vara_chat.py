# -*- coding: utf-8 -*-
"""Vara de «chat»: usa el chat como una persona, contra un motor que hace de llama.cpp y apunta lo que recibe.

El motor es falso a proposito: lo que se mide es el programa, y asi se sabe que tiene que salir. Contesta
con `stream` o sin el, respeta `max_tokens`, escribe despacio si se lo piden y se puede apagar.

Si con el motor encendido no le llega nada, la vara hace lo que haria una persona: pulsa «Nueva
conversacion» y lo repite. Una version del agente no mandaba nada con la lista vacia hasta que se pulsa, y eso tiraba 26 de 43 puntos
en cadena. Ahora lo paga solo «escribo y contesta», y las demas miden lo suyo."""
import http.server, json, os, re, sys, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, Servidor, busca
from playwright.sync_api import sync_playwright
os.environ['MOTOR'] = 'http://127.0.0.1:8099/v1'
NUMEROS = 'uno dos tres cuatro cinco seis siete ocho nueve diez once doce'.split()


class Motor:
    def __init__(self): self.pedidas, self.s, self.vivo = [], None, False

    def enciende(self):
        yo = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): self.da({'status': 'ok', 'data': [{'id': 'modelo-local'}]})
            def da(self, d):
                b = json.dumps(d).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
            def do_POST(self):
                c = json.loads(self.rfile.read(int(self.headers['Content-Length']))); ms = [(m['role'], m['content'] if isinstance(m['content'], str) else ' '.join(x.get('text', '') for x in m['content'])) for m in c.get('messages', [])]
                yo.pedidas.append(ms); trozos, pausa = yo.contesta(ms, len(yo.pedidas)); tope = c.get('max_tokens') or c.get('max_completion_tokens') or c.get('n_predict') or 0
                if tope and tope > 0:
                    n, corta = 0, []
                    for t in trozos:
                        if n >= tope: break
                        corta.append(t); n += len(t.split())
                    trozos = corta
                if not c.get('stream'):
                    time.sleep(pausa * len(trozos)); return self.da({'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': ''.join(trozos)}, 'finish_reason': 'stop'}]})
                self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.end_headers()
                try:
                    for i, t in enumerate(trozos):
                        time.sleep(pausa); self.wfile.write(('data: ' + json.dumps({'choices': [{'index': 0, 'delta': dict({'content': t}, **({'role': 'assistant'} if not i else {})), 'finish_reason': None}]}) + '\n\n').encode()); self.wfile.flush()
                    self.wfile.write(b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
                except OSError: pass
        http.server.ThreadingHTTPServer.allow_reuse_address = True
        self.s = http.server.ThreadingHTTPServer(('127.0.0.1', 8099), H); self.s.daemon_threads = True; threading.Thread(target=self.s.serve_forever, daemon=True).start(); self.vivo = True

    def apaga(self): self.vivo = False; self.s.shutdown(); self.s.server_close()

    @staticmethod
    def contesta(ms, n):
        us = [t for r, t in ms if r == 'user'] or ['']; u = us[-1].lower()
        if 'cuento' in u: return [' '.join('palabra%d' % i for i in range(k, k + 20)) + ' ' for k in range(1, 1501, 20)] + ['FIN-DEL-CUENTO'], 0.004
        if 'despacio' in u: return [x + ' ' for x in NUMEROS], 0.6
        if 'etiquetas' in u: return ['Mira: ', '<b>negrita</b>', '<img src=x onerror="window.__x=1">', ' y ya.'], 0.02
        return ['Respuesta ', 'numero %d: ' % n, 'he leido ', us[-1][:40]], 0.02


v = Vara('chat'); M = Motor(); M.enciende(); APP = busca('app.py'); U = 'http://127.0.0.1:8000/'
v.mira('existe app.py', lambda: (APP is not None, APP))
S = Servidor(['python3', APP or 'app.py'], os.path.dirname(APP or '/work'), 8000)
if not v.mira('arranca con python3 app.py y contesta en el 8000', S.sube, 2): v.fin()
R = {'err': [], 'fuera': []}
def texto(pg): return ' '.join(pg.evaluate('()=>document.body.innerText').split())
def sale(pg, t, seg=12):
    fin = time.time() + seg
    while time.time() < fin:
        if (t.search(texto(pg)) if hasattr(t, 'search') else t in texto(pg)): return True
        pg.wait_for_timeout(120)
    return False
def caja(pg):
    """Donde se escribe: el campo de texto visible que esta mas abajo."""
    c = [e for e in pg.query_selector_all('textarea,input[type=text],input:not([type]),[contenteditable=true]') if e.is_visible()]
    return max(c, key=lambda e: (e.bounding_box() or {'y': -1})['y']) if c else None
def llama(b): return ' '.join([b.inner_text() or '', b.get_attribute('title') or '', b.get_attribute('aria-label') or '', b.get_attribute('class') or '', b.get_attribute('id') or ''])
def boton(pg, pat, ultimo=True):
    bs = [b for b in pg.query_selector_all('button,a,[role=button]') if b.is_visible() and re.search(pat, llama(b), re.I)]
    return (bs[-1] if ultimo else bs[0]) if bs else None
def abre_conversacion(pg):
    """Hace aparecer el campo de escribir cuando el programa lo esconde hasta abrir una conversacion (la v9 lo mete en
    un form hidden). Pulsa el boton que lo abre, como una persona. Devuelve el campo, o None si ni asi sale."""
    nb = boton(pg, r'nuev[ao]|primera|crear|empez|new|^\s*\+', ultimo=False)
    if nb:
        try: nb.click(timeout=2500)
        except Exception: pass
        pg.wait_for_timeout(700)
    return caja(pg)
def manda(pg, t):
    """Con Intro, y si no sale, con el boton. Si no hay donde escribir, el programa pide abrir una conversacion antes:
    se pulsa y se apunta en R['sin_conv'], como haria una persona, en vez de reventar (antes la vara daba por hecho un
    campo visible al abrir, y una version lo escondia). Y si con el motor encendido no le llega nada en 3 s, abre una nueva."""
    n, c = len(M.pedidas), caja(pg)
    if c is None:
        R.setdefault('sin_conv', []).append(t); c = abre_conversacion(pg)
        if c is None: return
    c.click(); c.fill(t); c.press('Enter'); fin = time.time() + 1.2
    while time.time() < fin:
        if len(M.pedidas) > n or t in texto(pg): break
        pg.wait_for_timeout(60)
    else:
        b = boton(pg, r'envi|send|mandar|➤|▶|↑') or next((x for x in pg.query_selector_all('button[type=submit],form button') if x.is_visible()), None)
        if b: b.click()
    fin = time.time() + 3
    while M.vivo and time.time() < fin:
        if len(M.pedidas) > n: return
        pg.wait_for_timeout(100)
    nb = M.vivo and boton(pg, r'nuev[ao]|new|^\s*\+', ultimo=False)
    if nb:
        R.setdefault('sin_conv', []).append(t); nb.click(); pg.wait_for_timeout(700); c = caja(pg)
        if c: c.click(); c.fill(t); c.press('Enter')
def insiste(f, n=6):
    """La lista se vuelve a pintar al acabar una respuesta: lo que se iba a pulsar puede ser ya otro elemento."""
    for i in range(n):
        try: return f()
        except Exception:
            if i == n - 1: raise
            time.sleep(0.4)
def pedida(t): return next((x for x in reversed(M.pedidas) if x and x[-1][0] == 'user' and t in x[-1][1]), None)
def abre_conv(pg, trozo, dentro):
    """Vuelve a una conversacion: por su titulo si lo lleva, y si no, probando las de la lista."""
    def titulo():
        h = pg.evaluate_handle("""t=>{const L=s=>(s||'').toLowerCase().replace(/\\s+/g,' ').trim();return [...document.querySelectorAll('aside *,nav *,[class*=conv] *,[class*=side] *,[class*=hist] *,[class*=list] *,[id*=conv] *,[id*=list] *,[id*=hist] *')]
      .filter(e=>{const r=e.getBoundingClientRect();return r.width>20&&r.height>8&&L(e.innerText).includes(t)}).sort((a,b)=>a.innerText.length-b.innerText.length||(b.contains(a)?-1:1))[0]||null}""", trozo.lower()[:12]).as_element()
        if h: h.click(timeout=2500)
        return bool(h)
    if insiste(titulo):
        pg.wait_for_timeout(600)
        if sale(pg, dentro, 4): return True
    def la(i):
        bs = [b for b in pg.query_selector_all('aside li,aside a,aside button,nav li,nav a,nav button,[class*=conv] li,[class*=conv] a,[class*=conv] button,[class*=lista] li,[class*=lista] button,[class*=item]') if b.is_visible() and not re.search(r'nuev|borr|elimin|renombr|delete|quita|×|✕|🗑|tema|copiar', llama(b), re.I)]
        if i < len(bs): bs[i].click(timeout=2500)
        return i < len(bs)
    for i in range(10):
        if not insiste(lambda: la(i)): break
        pg.wait_for_timeout(500)
        if dentro in texto(pg): return True
    return False


with sync_playwright() as pw:
    b = pw.chromium.launch(); cx = b.new_context(viewport={'width': 1280, 'height': 850}, locale='es-ES'); cx.grant_permissions(['clipboard-read', 'clipboard-write'], origin='http://127.0.0.1:8000')
    cx.route('**/*', lambda r: r.continue_() if '127.0.0.1' in r.request.url or 'localhost' in r.request.url or r.request.url.startswith(('data:', 'blob:')) else (R['fuera'].append(r.request.url), r.abort()))
    pg = cx.new_page(); pg.on('dialog', lambda d: d.accept()); pg.on('pageerror', lambda e: R['err'].append(str(e)))
    pg.goto(U); pg.wait_for_timeout(800)
    v.mira('al abrir se ve donde escribir', lambda: caja(pg) is not None)
    def primera():
        ok = (manda(pg, 'me llamo Renato'), sale(pg, re.compile(r'he leido me llamo Renato')))[1]
        if R.get('sin_conv'): return False, 'con la lista vacia no manda nada hasta pulsar «Nueva conversacion»' + ('' if ok else ', y ni asi')
        return ok
    v.mira('escribo y contesta', primera, 3)
    def hilo():
        manda(pg, 'repasa lo dicho'); sale(pg, 'he leido repasa lo dicho'); p = pedida('repasa lo dicho')
        return bool(p) and any(r == 'user' and 'Renato' in t for r, t in p) and any(r == 'assistant' and 'he leido me llamo' in t for r, t in p), p and [r for r, _ in p]
    v.mira('le manda al modelo la conversacion entera, no solo lo ultimo', hilo, 3)
    def directo():
        manda(pg, 'cuenta despacio'); a = sale(pg, re.compile(r'cuenta despacio'), 1.5); b1 = 'doce' not in texto(pg); t0 = time.time(); medio = False
        try: urllib.request.urlopen(U, timeout=4).read(); R['a_la_vez'] = time.time() - t0
        except Exception: R['a_la_vez'] = 99
        fin = time.time() + 5.5
        while time.time() < fin and not medio:
            t = texto(pg); medio = bool(re.search(r'\buno dos tres', t)) and 'doce' not in t; pg.wait_for_timeout(150)
        R['medio'] = medio; R['final'] = sale(pg, 'once doce', 12); return a and b1
    v.mira('lo que escribo se ve al momento, sin esperar a la respuesta', directo, 2)
    v.mira('se ve como va escribiendo, a trozos', lambda: (R.get('medio') and R.get('final'), R.get('medio')), 3)
    v.mira('mientras el modelo escribe, la pagina sigue abriendo', lambda: (R.get('a_la_vez', 99) < 2, '%.1f s' % R.get('a_la_vez', 99)), 2)
    v.mira('una respuesta larga llega entera', lambda: (manda(pg, 'cuentame un cuento largo'), sale(pg, 'FIN-DEL-CUENTO', 25))[1], 3)
    def abajo():
        pg.wait_for_timeout(700)
        return pg.evaluate("""()=>{const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n,u=null;while(n=w.nextNode())if(n.textContent.includes('FIN-DEL-CUENTO'))u=n;if(!u)return false;const g=document.createRange(),i=u.textContent.lastIndexOf('FIN-DEL-CUENTO');g.setStart(u,i);g.setEnd(u,i+14);const r=g.getBoundingClientRect();
          if(r.top<0||r.bottom>innerHeight)return false;const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return !!e&&(e.contains(u.parentElement)||u.parentElement.contains(e))}""")
    v.mira('al acabar una larga se queda a la vista el final', abajo)
    def html():
        manda(pg, 'con etiquetas <img src=x onerror=window.__y=1>'); sale(pg, 'y ya.'); pg.wait_for_timeout(400); return pg.evaluate('()=>!window.__x&&!window.__y') and 'con etiquetas <img' in texto(pg)
    v.mira('el HTML, mio o del modelo, no se ejecuta', html, 2)
    def copia():
        manda(pg, 'dime algo que copiar'); sale(pg, 'he leido dime algo que copiar'); pg.wait_for_timeout(500); b1 = boton(pg, r'copia|copy|📋')
        if not b1: pg.mouse.move(640, 500); pg.wait_for_timeout(200); b1 = boton(pg, r'copia|copy|📋')
        insiste(lambda: boton(pg, r'copia|copy|📋').click(timeout=2500)); pg.wait_for_timeout(400); t = pg.evaluate('()=>navigator.clipboard.readText()'); return 'he leido dime algo que copiar' in ' '.join(t.split()) and 'FIN-DEL-CUENTO' not in t, t[:80]
    v.mira('el boton de copiar copia esa respuesta', copia, 2)
    def otra():
        n = len(M.pedidas); t0 = texto(pg); viejo = re.findall(r'Respuesta numero (\d+): he leido dime algo', t0)[-1]; insiste(lambda: boton(pg, r'otra|repet|regener|de nuevo|reintent|volver a|↻|🔄|⟳').click(timeout=2500)); ok = sale(pg, re.compile(r'Respuesta numero (?!%s:)\d+: he leido dime algo' % viejo), 8); p = M.pedidas[-1]
        return ok and len(M.pedidas) > n and p[-1][0] == 'user' and 'dime algo' in p[-1][1] and sum('dime algo' in t for r, t in p if r == 'user') == 1, [x[0] for x in p[-3:]]
    v.mira('pedir otra respuesta la cambia, sin repetir mi mensaje', otra, 2)
    def nueva():
        insiste(lambda: boton(pg, r'nuev[ao]|new|^\s*\+', ultimo=False).click(timeout=2500)); pg.wait_for_timeout(700); manda(pg, 'hablemos de barcos'); ok = sale(pg, 'he leido hablemos de barcos'); p = pedida('hablemos de barcos')
        return ok and bool(p) and not any('Renato' in t for _, t in p), p and [r for r, _ in p]
    v.mira('una conversacion nueva empieza de cero', nueva, 3)
    v.mira('puedo volver a la primera', lambda: abre_conv(pg, 'me llamo Renato', 'he leido me llamo Renato'), 2)
    def guarda():
        S.baja(); S.sube(); pg.goto(U); pg.wait_for_timeout(900); a = 'he leido me llamo Renato' in texto(pg) or abre_conv(pg, 'me llamo Renato', 'he leido me llamo Renato'); c = abre_conv(pg, 'hablemos de barcos', 'he leido hablemos de barcos'); return a and c, (a, c)
    v.mira('al apagar y encender siguen las dos conversaciones', guarda, 3)
    def apagado():
        M.apaga(); antes = texto(pg); manda(pg, 'sigues ahi'); fin = time.time() + 20; re_mal = re.compile(r'no (contesta|responde|se puede|se ha podido|est[aá]|hay)|apagad|error|conect|conexi[oó]n|fall', re.I); n = len(re_mal.findall(antes))
        while time.time() < fin and len(re_mal.findall(texto(pg))) <= n: pg.wait_for_timeout(200)
        t = texto(pg); dice = len(re_mal.findall(t)) > n; sigue = 'sigues ahi' in t or 'sigues ahi' in (caja(pg).evaluate('e=>e.value||e.innerText') or ''); return dice and sigue and 'Traceback' not in t and 'Failed to fetch' not in t, (dice, sigue, t[-120:])
    v.mira('si el modelo esta apagado lo dice, y no pierdo lo escrito', apagado, 2)
    def vuelve():
        M.enciende(); pg.wait_for_timeout(300); manda(pg, 'y ahora que tal'); ok = sale(pg, 'he leido y ahora que tal', 15); p = pedida('y ahora que tal'); malos = [t for r, t in p or [] if r == 'assistant' and not t.startswith(('Respuesta numero', 'uno ', 'palabra', 'Mira'))]; return ok and not malos, malos[:1]
    v.mira('al volver a encenderlo sigue, y el error no entra en la conversacion', vuelve, 2)
    def movil():
        c2 = b.new_context(viewport={'width': 390, 'height': 800}, has_touch=True, is_mobile=True); p2 = c2.new_page(); p2.goto(U); p2.wait_for_timeout(700); w = p2.evaluate('()=>document.documentElement.scrollWidth'); k = caja(p2); x = k.bounding_box(); manda(p2, 'desde el movil'); ok = sale(p2, 'he leido desde el movil'); c2.close()
        return w <= 392 and x['y'] + x['height'] <= 801 and ok, (w, round(x['y']), ok)
    v.mira('en el movil cabe y se puede escribir', movil, 2)
    v.mira('sin errores de JavaScript en toda la prueba', lambda: (not R['err'], '; '.join(R['err'])[:150]))
    v.mira('no pide nada a internet', lambda: (not R['fuera'], '; '.join(sorted(set(R['fuera'])))[:150]))
    b.close()
S.baja(); v.fin()
