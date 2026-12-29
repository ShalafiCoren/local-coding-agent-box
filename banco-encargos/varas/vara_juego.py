# -*- coding: utf-8 -*-
"""Vara de «juego»: juega de verdad con teclado y dedo, con el reloj acelerado y sin internet."""
import io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, busca
from PIL import Image, ImageChops, ImageFilter
from playwright.sync_api import sync_playwright
v = Vara('juego'); J = busca('juego.html')
if not v.mira('existe juego.html', lambda: (J is not None, J)): v.fin()
SRC = open(J, encoding='utf-8', errors='replace').read(); R = {'err': [], 'fuera': []}
# Cuenta los sonidos y guarda el texto que se escribe en el canvas: es donde estan los puntos y las vidas.
ESPIA = """window.__son=0;window.__txt={};(()=>{for(const n of ['OscillatorNode','AudioBufferSourceNode']){const C=window[n];if(!C)continue;const s=C.prototype.start;C.prototype.start=function(){window.__son++;return s.apply(this,arguments)}}
const p=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){window.__son++;return p.apply(this,arguments)};const f=CanvasRenderingContext2D.prototype.fillText;CanvasRenderingContext2D.prototype.fillText=function(t){window.__txt[String(t)]=performance.now();return f.apply(this,arguments)}})()"""


def nueva(b, **k):
    cx = b.new_context(locale='es-ES', **k); cx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(('file:', 'data:', 'blob:')) else (R['fuera'].append(r.request.url), r.abort()))
    cx.add_init_script(ESPIA); pg = cx.new_page(); pg.on('pageerror', lambda e: R['err'].append(str(e))); pg.on('dialog', lambda d: d.accept()); pg.clock.install(); pg.goto('file://' + J); reloj(pg, 800); return cx, pg


def reloj(pg, ms):
    """Avanza el reloj falso. Con el reloj falso, un error dentro del bucle del juego o de un temporizador no
    llega a `pageerror`: sale como excepcion de run_for. Se apunta como error de la pagina y la prueba sigue."""
    try: pg.clock.run_for(ms)
    except Exception as e:                                         # noqa: BLE001
        if 'Clock.run_for' not in str(e): raise
        R['err'].append(' '.join(str(e).split())[:200])


def tiro(pg): return Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
def cambio(a, b, zona=None):
    if zona: a, b = a.crop(zona), b.crop(zona)
    d = ImageChops.difference(a, b).convert('L').point(lambda x: 255 if x > 24 else 0); return (d.width * d.height - d.histogram()[0]) / (d.width * d.height)
def picos(a, b, zona):
    """Los dos mayores bultos de cambio entre dos fotos, en ventanas de 40 columnas separadas al menos 60. Antes se quita
    lo que tenga menos de 5 px de ancho o de alto (MinFilter): balas, estrellas y chispas. Una nave que se desplaza deja
    DOS bultos, donde estaba y donde esta; una nave que parpadea por un impacto, uno. Medido: sin el filtro,
    con la nave moviendose 661 a 828 px y sin tocar 106 a 240; con el filtro, 341 contra 18 a 40, y un parpadeo 370."""
    d = ImageChops.difference(a.crop(zona), b.crop(zona)).convert('L').point(lambda x: 255 if x > 24 else 0).filter(ImageFilter.MinFilter(5))
    col = [v * d.height / 255 for v in d.resize((d.width, 1), Image.Resampling.BOX).getdata()]
    ven = [sum(col[k:k + 40]) for k in range(max(1, len(col) - 39))]
    i1 = max(range(len(ven)), key=ven.__getitem__); lejos = [v if abs(k - i1) >= 60 else 0 for k, v in enumerate(ven)]
    return int(ven[i1]), int(max(lejos))
def letras(pg): return pg.evaluate("()=>{const n=performance.now();return document.body.innerText+' '+Object.entries(window.__txt).filter(([k,t])=>n-t<1500).map(([k])=>k).join(' ')}")
def numeros(pg): return [int(x.replace('.', '')) for x in re.findall(r'\d[\d.]*', letras(pg))]


def empieza(pg):
    for s in pg.query_selector_all('button,[role=button],a'):
        if s.is_visible() and re.search(r'jugar|empezar|comenzar|iniciar|start|play', s.inner_text() or '', re.I): s.click(); reloj(pg, 600); return
    for t in ('Enter', 'Space'): pg.keyboard.press(t); reloj(pg, 500)


def juega(pg, seg):
    """Barre de lado a lado disparando. Reloj acelerado: `seg` son segundos de juego."""
    for k in range(int(seg / 2)):
        t = 'ArrowRight' if k % 2 else 'ArrowLeft'; pg.keyboard.down(t)
        for _ in range(8): pg.keyboard.down('Space'); reloj(pg, 130); pg.keyboard.up('Space'); reloj(pg, 120)
        pg.keyboard.up(t)


with sync_playwright() as pw:
    b = pw.chromium.launch(); cx, pg = nueva(b, viewport={'width': 1200, 'height': 800})
    v.mira('carga sin errores y enseña algo', lambda: (not R['err'] and cambio(tiro(pg), Image.new('RGB', (1200, 800), tiro(pg).getpixel((2, 2)))) > .003, '; '.join(R['err'])[:120]))
    empieza(pg); a = tiro(pg); reloj(pg, 1500); c = tiro(pg)
    v.mira('empieza y se mueve solo', lambda: (cambio(a, c) > .0008, '%.4f' % cambio(a, c)), 2)
    def teclado():
        # Antes bastaba que cambiara algo abajo, y las estrellas ya lo cambiaban: con las flechas rotas daba 0,0013
        # contra un corte de 0,0005. Ahora compara el bulto que deja moverse con el de un tramo igual sin tocar nada.
        # Dos intentos: una foto puede caer con la nave apagada por el parpadeo de un impacto. Un falso «pasa» pediria dos
        # bultos anchos y separados sin que la nave se mueva.
        z = (0, 400, 1200, 800); r = []
        for _ in range(2):
            pg.keyboard.down('ArrowLeft'); reloj(pg, 900); pg.keyboard.up('ArrowLeft'); reloj(pg, 600); x = tiro(pg)
            reloj(pg, 900); y = tiro(pg); pg.keyboard.down('ArrowRight'); reloj(pg, 900); pg.keyboard.up('ArrowRight'); w = tiro(pg)
            (q1, q2), (m1, m2) = picos(x, y, z), picos(y, w, z); r.append('con flechas %d y %d px, sin tocar %d y %d px' % (m1, m2, q1, q2))
            if m2 > 3 * max(q2, 20): return True, r[-1]
        return False, ' · '.join(r)
    v.mira('la nave responde a las flechas', teclado, 2)
    def puntos():
        n0 = numeros(pg); t0 = letras(pg); juega(pg, 30); R['n'] = numeros(pg); return (max(R['n'] or [0]) > max(n0 or [0]) or letras(pg) != t0) and max(R['n'] or [0]) >= 10, '%s -> %s' % (n0[:6], R['n'][:6])
    v.mira('disparar da puntos', puntos, 3)
    v.mira('suena', lambda: (pg.evaluate('()=>window.__son') > 3, '%d sonidos' % pg.evaluate('()=>window.__son')), 2)
    v.mira('se ven puntos, vidas y nivel en español', lambda: (lambda t: (bool(re.search(r'punt', t, re.I)) and bool(re.search(r'vida|♥|❤|🚀', t, re.I)) and bool(re.search(r'nivel|oleada', t, re.I)), ' '.join(t.split())[:140]))(letras(pg)))
    def fin():
        for _ in range(16):
            reloj(pg, 20000)
            if re.search(r'fin|game over|has perdido|derrota|otra vez|reintentar|volver a jugar|de nuevo', letras(pg), re.I): return True, ' '.join(letras(pg).split())[:120]
        return False, 'en 320 s sin tocar nada no se acaba: ' + ' '.join(letras(pg).split())[:90]
    v.mira('si no haces nada, se pierde y lo dice', fin, 2)
    v.mira('guarda el record', lambda: (lambda s: (bool(re.search(r'[1-9]\d*', s)), s[:100]))(pg.evaluate('()=>JSON.stringify(localStorage)')), 2)
    def otra():
        n = len(R['err']); empieza(pg); reloj(pg, 1200); x = tiro(pg); reloj(pg, 1500); y = tiro(pg); return cambio(x, y) > .0005 and len(R['err']) == n and not re.search(r'game over|fin del juego|has perdido', letras(pg), re.I), ' '.join(letras(pg).split())[:100]
    v.mira('se puede volver a jugar', otra, 2)
    def recarga():
        s = pg.evaluate('()=>JSON.stringify(localStorage)'); pg.goto('file://' + J); reloj(pg, 900); rec = max([int(x) for x in re.findall(r'\d+', s)] or [0]); t = letras(pg); empieza(pg); reloj(pg, 500); return rec > 0 and str(rec) in re.sub(r'[.,\s]', '', t + letras(pg)), 'record %d' % rec
    v.mira('el record se ve al volver a abrir', recarga)
    cx.close(); cx, pg = nueva(b, viewport={'width': 390, 'height': 780}, has_touch=True, is_mobile=True, device_scale_factor=2)
    def dedo():
        w = pg.evaluate('()=>[document.documentElement.scrollWidth,document.documentElement.scrollHeight]'); cdp = cx.new_cdp_session(pg)
        for s in pg.query_selector_all('button,[role=button],a'):
            if s.is_visible() and re.search(r'jugar|empezar|comenzar|iniciar|start|play', s.inner_text() or '', re.I): s.tap(); break
        else: pg.touchscreen.tap(195, 420)
        reloj(pg, 700); n0 = numeros(pg)
        def toca(t, x, y): cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [] if t == 'touchEnd' else [{'x': x, 'y': y}]})
        x0 = tiro(pg); toca('touchStart', 60, 640)
        for k in range(12): toca('touchMove', 60 + k * 24, 640); reloj(pg, 60)
        x1 = tiro(pg)
        # Si hay un boton de disparar, se mueve la nave y se mantiene pulsado, como haria una persona, y
        # desde el principio. La referencia dispara sola mientras el dedo esta en la pantalla, y la vara solo sabia jugar a
        # eso: una version del agente tenia «Disparar» y suspendia. Probarlo al final no valia: tras 23 s arrastrando sin disparar, la nave
        # ya habia perdido. Y un toque no vale: con el reloj parado, suelta el boton antes de que corra un fotograma.
        sin = max([x for x in n0 if x < 10 ** 6] or [0]); con = ''
        fuego = next((s for s in pg.query_selector_all('button,[role=button]') if s.is_visible() and re.search(r'dispar|fuego|fire|shoot', ' '.join(x or '' for x in (s.inner_text(), s.get_attribute('aria-label'), s.get_attribute('title'))), re.I)), None)
        if fuego:
            toca('touchEnd', 0, 0); f = fuego.bounding_box(); fx, fy = f['x'] + f['width'] / 2, f['y'] + f['height'] / 2; con = ' (manteniendo «%s»)' % ' '.join((fuego.inner_text() or '').split())[:20]
            for r_ in range(12):
                toca('touchStart', 40 + (r_ * 29) % 310, 640); reloj(pg, 300); toca('touchEnd', 0, 0)
                toca('touchStart', fx, fy); reloj(pg, 1200); toca('touchEnd', 0, 0); reloj(pg, 100)
        else:
            for r_ in range(14):
                for k in range(13): toca('touchMove', (40 + k * 25) if r_ % 2 else (345 - k * 25), 640); reloj(pg, 110)
            toca('touchEnd', 0, 0)
            for q in range(6): pg.touchscreen.tap(60 + q * 50, 660); reloj(pg, 300)
        n1 = numeros(pg); return w[0] <= 392 and cambio(x0, x1, (0, 780, 780, 1560)) > .0005 and max(n1 or [0]) > sin, 'ancho %d · %s -> %s%s' % (w[0], n0[:5], n1[:5], con)
    v.mira('en el movil se juega con el dedo y cabe en la pantalla', dedo, 3)
    # Antes solo leia el codigo, y un @import o un fetch a internet no se veia. Ahora tambien lo que se pidio.
    v.mira('es un solo archivo: no carga nada de fuera', lambda: (not re.search(r'<(script|img|audio|link|source)[^>]+(src|href)\s*=\s*["\'](?!data:|#|blob:)[^"\']+', SRC, re.I) and not R['fuera'], '; '.join(sorted(set(R['fuera'])))[:120]))
    v.mira('sin errores de JavaScript en toda la prueba', lambda: (not R['err'], '; '.join(R['err'])[:150]))
    b.close()
v.fin()
