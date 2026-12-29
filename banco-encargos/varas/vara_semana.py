# -*- coding: utf-8 -*-
"""Vara de «semana» (examen): se apunta, se arrastra con raton y con dedo, se marca, se borra, se guarda.

Los dias se reconocen enteros o en tres letras («lunes» o «Lun»). Una version del agente los pintaba abreviados, sin
errores, y la vara no encontraba ni el lunes: le quito 14 de 27 puntos por una forma valida de escribirlos. El control
es `mutaciones.py`: la referencia con los dias abreviados tiene que sacar la nota entera."""
import os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, busca
from playwright.sync_api import sync_playwright
v = Vara('semana'); F = busca('semana.html'); R = {'err': [], 'fuera': []}
PAT = [r'\b(lunes|lun)\b', r'\b(martes|mar)\b', r'\b(miercoles|mie)\b', r'\b(jueves|jue)\b', r'\b(viernes|vie)\b', r'\b(sabado|sab)\b', r'\b(domingo|dom)\b']
def norm(s): return unicodedata.normalize('NFD', s or '').encode('ascii', 'ignore').decode().lower()
if not v.mira('existe semana.html', lambda: (F is not None, F)): v.fin()
# el dia al que pertenece una tarea: el titulo de dia mas cercano subiendo por la pagina
DIA = r"""t=>{const L=s=>(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();const D=['lunes','martes','miercoles','jueves','viernes','sabado','domingo'],A=['lun','mar','mie','jue','vie','sab','dom'],R=D.map((d,i)=>new RegExp('\\b('+d+'|'+A[i]+')\\b'));let e=[...document.querySelectorAll('body *')].filter(x=>(!x.children.length&&(x.textContent||'').trim()==t)||(x.value==t&&x.tagName!='OPTION')).pop();if(!e)return '';
for(let p=e.parentElement;p&&p!=document.documentElement;p=p.parentElement){const s=L(p.innerText+' '+[...p.querySelectorAll('[aria-label]')].map(x=>x.getAttribute('aria-label')).join(' '));const h=D.filter((d,i)=>R[i].test(s.replace(/mover a[^\n]*/g,'')));const sel=[...p.querySelectorAll('select')].length;if(h.length==1)return h[0];if(h.length>1&&!sel)return h.length+' dias'}return ''}"""


def nueva(b, **k):
    cx = b.new_context(locale='es-ES', **k); cx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(('file:', 'data:', 'blob:')) else (R['fuera'].append(r.request.url), r.abort()))
    pg = cx.new_page(); pg.on('pageerror', lambda e: R['err'].append(str(e))); pg.on('dialog', lambda d: d.accept()); pg.goto('file://' + F); pg.wait_for_timeout(600); return cx, pg
def texto(pg): return pg.evaluate("()=>document.body.innerText+' '+[...document.querySelectorAll('input,textarea')].filter(e=>!['checkbox','radio','hidden'].includes(e.type)).map(e=>e.value).join(' ')")
def columna(pg, d):
    """El bloque de un dia: el mas pequeño que tiene su nombre y ningun otro, y que es grande."""
    return pg.evaluate_handle(r"""d=>{const L=s=>(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();const D=['lunes','martes','miercoles','jueves','viernes','sabado','domingo'],A=['lun','mar','mie','jue','vie','sab','dom'],R=D.map((d,i)=>new RegExp('\\b('+d+'|'+A[i]+')\\b'));const w=D.indexOf(L(d));const c=[...document.querySelectorAll('body *')].filter(e=>{if(/OPTION|SELECT|SCRIPT|STYLE/.test(e.tagName))return false;const s=L([...e.childNodes].length?e.innerText:'').replace(/mover a[^\n]*/g,'');return R[w].test(s)&&R.filter(r=>r.test(s)).length==1});return c.map(e=>[e,e.getBoundingClientRect()]).sort((a,b)=>b[1].width*b[1].height-a[1].width*a[1].height)[0]?.[0]||null}""", d).as_element()
def apunta(pg, t, d):
    c = columna(pg, d); i = c and c.query_selector('input:not([type=checkbox]):not([type=hidden]),textarea'); 
    if not (i and i.is_visible()):
        b = c and next((x for x in c.query_selector_all('button,a,[role=button]') if x.is_visible() and re.search(r'\+|añad|nueva|apunt|agreg', (x.inner_text() or '') + (x.get_attribute('aria-label') or '') + (x.get_attribute('title') or ''), re.I)), None)
        if b: b.click(); pg.wait_for_timeout(300); i = next((x for x in pg.query_selector_all('input:not([type=checkbox]):not([type=hidden]),textarea') if x.is_visible()), None)
        else:
            i = next((x for x in pg.query_selector_all('input:not([type=checkbox]):not([type=hidden]):not([type=date]),textarea') if x.is_visible()), None)
            for s in pg.query_selector_all('select'):
                o = s.evaluate('e=>[...e.options].map(o=>[o.value,o.text])'); k = [x for x in o if norm(d)[:3] in norm(x[1])]
                if s.is_visible() and k: s.select_option(value=k[0][0])
    i.fill(t); i.press('Enter'); pg.wait_for_timeout(350)
    if t not in texto(pg) or (i.is_visible() if i.evaluate('e=>e.isConnected') else False) and i.input_value() == t:
        for x in pg.query_selector_all('button'):
            if x.is_visible() and re.search(r'añad|agreg|guard|apunt|crear|^\+', x.inner_text() or '', re.I): x.click(); break
        pg.wait_for_timeout(350)
def tarea(pg, t): return pg.evaluate_handle("t=>[...document.querySelectorAll('body *')].filter(x=>(!x.children.length&&(x.textContent||'').trim()==t)||(x.value==t&&x.tagName!='OPTION')).pop()||null", t).as_element()
def ficha(pg, t): return pg.evaluate_handle("t=>{let e=[...document.querySelectorAll('body *')].filter(x=>(!x.children.length&&(x.textContent||'').trim()==t)||(x.value==t&&x.tagName!='OPTION')).pop();const d=e&&e.closest('[draggable=true],li,[class*=tarea],[class*=task],[class*=item]');return d||e||null}", t).as_element()
def hecha(pg, t): return pg.evaluate("t=>{let e=[...document.querySelectorAll('body *')].filter(x=>(!x.children.length&&(x.textContent||'').trim()==t)||(x.value==t&&x.tagName!='OPTION')).pop();let o='';for(let k=0;k<4&&e&&e!=document.body;k++,e=e.parentElement){const s=getComputedStyle(e);o+=s.textDecorationLine+'|'+s.opacity+'|'+s.color+'|'+e.className+'|'+[...e.querySelectorAll('input[type=checkbox]')].slice(0,1).map(c=>c.checked)+';'}return o}", t)
def boton(pg, t, pat):
    e = tarea(pg, t)
    for _ in range(5):
        for b in e.query_selector_all('button,a,input[type=checkbox],[role=button],[role=checkbox]'):
            s = ' '.join(str(x) for x in (b.inner_text() if b.evaluate('e=>e.tagName') != 'INPUT' else '', b.get_attribute('aria-label'), b.get_attribute('title'), b.get_attribute('class'), b.get_attribute('type')))
            if re.search(pat, s, re.I): return b
        e = e.evaluate_handle('e=>e.parentElement').as_element()


with sync_playwright() as pw:
    b = pw.chromium.launch(); cx, pg = nueva(b, viewport={'width': 1300, 'height': 850})
    v.mira('abre sin errores y estan los siete dias', lambda: (not R['err'] and all(re.search(p, norm(texto(pg))) for p in PAT), '; '.join(R['err'])[:120] or [p for p in PAT if not re.search(p, norm(texto(pg)))]), 2)
    v.mira('se apunta una tarea en el lunes', lambda: (apunta(pg, 'Comprar peñas', 'Lunes'), (pg.evaluate(DIA, 'Comprar peñas') == 'lunes', pg.evaluate(DIA, 'Comprar peñas')))[1], 3)
    def arrastra():
        # Se coge por donde se lee su nombre, como una persona (en una version del agente el centro de la tarjeta era un boton «←»);
        # si asi no se mueve, por el centro de la tarjeta.
        for agarre, coge in (('el texto', tarea), ('la tarjeta', ficha)):
            a = coge(pg, 'Comprar peñas').bounding_box(); z = columna(pg, 'Jueves').bounding_box(); pg.mouse.move(a['x'] + a['width'] / 2, a['y'] + a['height'] / 2); pg.mouse.down(); x1, y1 = z['x'] + z['width'] / 2, z['y'] + min(z['height'] - 15, max(60, z['height'] / 2))
            for k in range(1, 16): pg.mouse.move(a['x'] + a['width'] / 2 + (x1 - a['x'] - a['width'] / 2) * k / 15, a['y'] + a['height'] / 2 + (y1 - a['y'] - a['height'] / 2) * k / 15); pg.wait_for_timeout(25)
            pg.mouse.up(); pg.wait_for_timeout(500)
            if pg.evaluate(DIA, 'Comprar peñas') == 'jueves': return True, 'cogida por ' + agarre
        return False, 'acaba en: ' + pg.evaluate(DIA, 'Comprar peñas')
    v.mira('se arrastra del lunes al jueves con el raton', arrastra, 3)
    v.mira('al recargar sigue en el jueves', lambda: (pg.reload(), pg.wait_for_timeout(500), (pg.evaluate(DIA, 'Comprar peñas') == 'jueves', pg.evaluate(DIA, 'Comprar peñas')))[2], 3)
    def marca(): a = hecha(pg, 'Comprar peñas'); boton(pg, 'Comprar peñas', r'hech|complet|check|marc|done|✓').click(); pg.wait_for_timeout(400); c = hecha(pg, 'Comprar peñas'); pg.reload(); pg.wait_for_timeout(500); return a != c and hecha(pg, 'Comprar peñas') == c, 'cambia: %s, se guarda: %s' % (a != c, hecha(pg, 'Comprar peñas') == c)
    v.mira('se marca como hecha, se nota y se guarda', marca, 3)
    def borra(): boton(pg, 'Comprar peñas', r'borr|elimin|quit|delete|remove|×|✕|🗑').click(); pg.wait_for_timeout(500); a = 'Comprar peñas' not in texto(pg); pg.reload(); pg.wait_for_timeout(500); return a and 'Comprar peñas' not in texto(pg)
    v.mira('se borra y no vuelve', borra, 3)
    def vacia(): n = len(pg.query_selector_all('li,[draggable=true],[class*=tarea]')); apunta(pg, '   ', 'Martes'); pg.reload(); pg.wait_for_timeout(400); return len(pg.query_selector_all('li,[draggable=true],[class*=tarea]')) == n
    v.mira('una tarea en blanco no se apunta', vacia)
    def raro(): apunta(pg, '<img src=x onerror=window.__x=1>', 'Martes'); L = 'Llamar al ' + 'fontaneropesadisimo' * 9; apunta(pg, L, 'Martes'); w = pg.evaluate('()=>document.documentElement.scrollWidth'); pg.reload(); pg.wait_for_timeout(400); return not pg.evaluate('()=>window.__x') and w <= 1302, 'ancho %d' % w
    v.mira('ni el HTML ni un texto larguisimo rompen la pagina', raro, 2)
    cx.close(); cx, pg = nueva(b, viewport={'width': 390, 'height': 780}, has_touch=True, is_mobile=True)
    v.mira('en el movil cabe de ancho', lambda: (pg.evaluate('()=>document.documentElement.scrollWidth') <= 392 or pg.evaluate("()=>getComputedStyle(document.documentElement).overflowX") == 'hidden', pg.evaluate('()=>document.documentElement.scrollWidth')))
    def dedo():
        apunta(pg, 'Regar', 'Lunes'); c = cx.new_cdp_session(pg); f = ficha(pg, 'Regar'); f.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        for intento in range(2):                           # arrastrar con el dedo, manteniendo pulsado
            a = (tarea if intento == 0 else ficha)(pg, 'Regar').bounding_box(); z = columna(pg, 'Martes').bounding_box(); x0, y0 = a['x'] + min(a['width'] / 2, 120), a['y'] + a['height'] / 2; x1, y1 = min(370, max(20, z['x'] + z['width'] / 2)), min(760, max(20, z['y'] + min(z['height'] / 2, 60)))
            T = lambda t, x=0, y=0: c.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [] if t == 'touchEnd' else [{'x': x, 'y': y}]}); T('touchStart', x0, y0); pg.wait_for_timeout(700 if intento == 0 else 60)
            for k in range(1, 16): T('touchMove', x0 + (x1 - x0) * k / 15, y0 + (y1 - y0) * k / 15); pg.wait_for_timeout(30)
            T('touchEnd'); pg.wait_for_timeout(500)
            if pg.evaluate(DIA, 'Regar') == 'martes': return True, 'arrastrando con el dedo'
        e = tarea(pg, 'Regar')                             # o con un boton o una lista para mover
        for _ in range(5):
            for s in e.query_selector_all('select'):
                k = [x for x in s.evaluate('e=>[...e.options].map(o=>[o.value,o.text])') if re.search(PAT[1], norm(x[1]))]
                if k and s.is_visible(): s.select_option(value=k[0][0]); pg.wait_for_timeout(500); return pg.evaluate(DIA, 'Regar') == 'martes', 'con una lista'
            e = e.evaluate_handle('e=>e.parentElement').as_element()
        x = boton(pg, 'Regar', r'mover|siguiente|→|▶|›|»|abajo|↓')
        if x: x.click(); pg.wait_for_timeout(400); t = [y for y in pg.query_selector_all('button,[role=menuitem],li') if y.is_visible() and re.match(r'(martes|mar)\b', norm(y.inner_text()).strip())]; t and t[0].click(); pg.wait_for_timeout(400)
        return pg.evaluate(DIA, 'Regar') == 'martes', 'sigue en: ' + pg.evaluate(DIA, 'Regar')
    v.mira('en el movil se puede mover de dia con el dedo', dedo, 3)
    v.mira('sin errores de JavaScript', lambda: (not R['err'], '; '.join(R['err'])[:150])); v.mira('no pide nada a internet', lambda: (not R['fuera'], R['fuera'][:2])); b.close()
v.fin()
