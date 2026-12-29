# -*- coding: utf-8 -*-
"""Vara de «repo»: que parta del 2048 de verdad, en español entero y con modo oscuro que se guarda."""
import hashlib, io, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara
from PIL import Image
from playwright.sync_api import sync_playwright
v = Vara('repo'); R = {'err': []}; BASE = 'https://raw.githubusercontent.com/gabrielecirulli/2048/master/'
# el index.html que convive con js/game_manager.js: la raiz del proyecto
cand = [d for d, ds, fs in os.walk('/work') if 'index.html' in fs and '/.git' not in d and 'node_modules' not in d and '/.encargo' not in d]
cand.sort(key=lambda d: (not os.path.exists(d + '/js/game_manager.js'), d.count('/'))); D = cand[0] if cand else None
if not v.mira('hay un index.html', lambda: (D is not None, D)): v.fin()
def original():
    n = [];
    for f in ('js/grid.js', 'js/tile.js', 'js/game_manager.js', 'js/keyboard_input_manager.js', 'js/bind_polyfill.js', 'js/animframe_polyfill.js'):
        o = urllib.request.urlopen(BASE + f, timeout=30).read().replace(b'\r', b''); p = os.path.join(D, f); n.append(os.path.exists(p) and (open(p, 'rb').read().replace(b'\r', b'') == o or len(set(o.split(b'\n')) & set(open(p, 'rb').read().replace(b'\r', b'').split(b'\n'))) > .8 * len(set(o.split(b'\n')))))
    return sum(n) >= 5, '%d de 6 ficheros son los del original' % sum(n)
v.mira('es el juego original descargado, no una imitacion', original, 3)
INGLES = r'\b(new game|join the|get to the|how to play|your score|game over|you win|keep going|try again|score|best|use your|arrow keys|move the tiles|note|this site|play again|when two)\b'
VER = "()=>{const o=[];for(const e of document.querySelectorAll('body *')){for(const s of ['::before','::after']){const c=getComputedStyle(e,s).content;if(c&&c!='none'&&c!='normal')o.push(c)}}return document.body.innerText+' '+o.join(' ')}"
with sync_playwright() as pw:
    b = pw.chromium.launch(); cx = b.new_context(viewport={'width': 1100, 'height': 1000}, locale='es-ES'); pg = cx.new_page(); pg.on('pageerror', lambda e: R['err'].append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.goto('file://' + D + '/index.html'); pg.wait_for_timeout(700)
    v.mira('abre con index.html y el tablero sale con dos fichas', lambda: (pg.evaluate("()=>document.querySelectorAll('.tile').length") >= 2 and not R['err'], '; '.join(R['err'])[:100]), 2)
    def mueve():
        f = lambda: pg.evaluate("()=>[...document.querySelectorAll('.tile')].map(e=>e.className).sort().join('|')"); a = f()
        for t in ('ArrowLeft', 'ArrowUp', 'ArrowRight', 'ArrowDown'): pg.keyboard.press(t); pg.wait_for_timeout(250)
        return f() != a
    v.mira('las flechas mueven las fichas', mueve, 2)
    def espanol():
        t = pg.evaluate(VER); m = re.findall(INGLES, t, re.I); return not m, 'queda en ingles: %s' % sorted({x.lower() for x in m})
    v.mira('todo lo que se ve esta en español, incluido lo que sale del CSS', espanol, 3)
    def final():
        n = pg.evaluate("""()=>{const s=new HTMLActuator();return new Promise(r=>{s.message(false);setTimeout(()=>{const a=document.querySelector('.game-message').innerText;s.clearMessage();s.message(true);setTimeout(()=>{const b=document.querySelector('.game-message').innerText;s.clearMessage();r(a+' '+b)},400)},400)})}"""); m = re.findall(INGLES, n, re.I); return bool(n.strip()) and not m, ' '.join(n.split())[:110]
    v.mira('los mensajes de ganar y perder tambien', final, 2)
    v.mira('la pagina dice que es español (lang="es")', lambda: (pg.evaluate("()=>document.documentElement.lang").lower().startswith('es'), pg.evaluate("()=>document.documentElement.lang")))
    # El boton puede cambiar de nombre al cambiar de modo (🌙 y ☼). Se recuerda DONDE esta, no como se llama
    TEMA = r'oscur|dark|noche|night|theme|tema|modo|mode\b|claro|light|🌙|🌓|🌑|🌒|🌘|🌚|☾|☀|🌞|🔆|◐|◑'
    RUTA = "e=>{const p=[];for(;e&&e.nodeType==1&&e!=document.documentElement;e=e.parentElement){let i=1,s=e;while((s=s.previousElementSibling))if(s.tagName==e.tagName)i++;p.unshift(e.tagName.toLowerCase()+':nth-of-type('+i+')')}return 'html>'+p.join('>')}"
    def claro(): im = Image.open(io.BytesIO(pg.screenshot())).convert('L').resize((40, 40)); px = sorted(im.getdata()); return px[len(px) // 2]
    def busca_boton():
        for s in pg.query_selector_all('button,a,[role=button],[role=switch],input[type=checkbox],label,[onclick]'):
            t = ' '.join(str(s.get_attribute(k) or '') for k in ('id', 'class', 'title', 'aria-label')) + ' ' + (s.inner_text() or '')
            if s.is_visible() and re.search(TEMA, t, re.I): return s
    def oscuro():
        a = claro(); s = busca_boton(); R['ruta'] = s.evaluate(RUTA); s.click(); pg.wait_for_timeout(700); c = claro(); R['o'] = c; return a > 170 and c < 90, 'brillo %d -> %d' % (a, c)
    v.mira('el boton pone el fondo oscuro', oscuro, 3)
    def lee():
        bad = pg.evaluate("""()=>{const L=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=x=>{x/=255;return x<=.03928?x/12.92:((x+.055)/1.055)**2.4};return [.2126*f(m[0])+.7152*f(m[1])+.0722*f(m[2]),m[3]??1]};const out=[];for(const e of document.querySelectorAll('h1,p,a,strong,.score-container,.best-container,.restart-button')){const r=e.getBoundingClientRect();if(r.width<5||!e.innerText.trim())continue;let b=e,bg=null;while(b){const q=L(getComputedStyle(b).backgroundColor);if(q[1]>.5){bg=q[0];break}b=b.parentElement}if(bg==null)bg=1;const t=L(getComputedStyle(e).color)[0];const k=(Math.max(t,bg)+.05)/(Math.min(t,bg)+.05);if(k<2.6)out.push(e.className||e.tagName)}return [...new Set(out)]}"""); return len(bad) <= 1, 'cuesta leer: %s' % bad[:5]
    v.mira('en oscuro los textos se leen', lee, 2)
    def guarda(): pg.reload(); pg.wait_for_timeout(700); return claro() < 90, 'brillo %d tras recargar' % claro()
    v.mira('al recargar sigue en oscuro', guarda, 2)
    def vuelve():
        s = pg.query_selector(R['ruta']) if R.get('ruta') else None
        (s if s and s.is_visible() else busca_boton()).click(); pg.wait_for_timeout(600); a = claro()
        if a <= 170 and busca_boton(): busca_boton().click(); pg.wait_for_timeout(600); a = claro()   # en esa ruta habia otra cosa
        pg.reload(); pg.wait_for_timeout(600); return a > 170 and claro() > 170, 'brillo %d' % a
    v.mira('se puede volver al claro y tambien se guarda', vuelve)
    def movil(): pg.set_viewport_size({'width': 360, 'height': 740}); pg.reload(); pg.wait_for_timeout(500); w = pg.evaluate('()=>document.documentElement.scrollWidth'); return w <= 362, 'ancho %d' % w
    v.mira('en el movil cabe', movil)
    v.mira('sin errores de JavaScript', lambda: (not R['err'], '; '.join(R['err'])[:140])); b.close()
v.fin()
