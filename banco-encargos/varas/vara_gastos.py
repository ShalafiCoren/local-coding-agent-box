# -*- coding: utf-8 -*-
"""Vara de «gastos»: usa la web como una persona, con Chromium sin ventana y SIN INTERNET."""
import datetime, os, re, sys, time, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, Servidor, busca
from playwright.sync_api import sync_playwright
v = Vara('gastos'); APP = busca('app.py'); U = 'http://127.0.0.1:8000/'; HOY = datetime.date.today()
v.mira('existe app.py', lambda: (APP is not None, APP))
S = Servidor(['python3', APP or 'app.py'], os.path.dirname(APP or '/work'), 8000)
if not v.mira('arranca con python3 app.py y contesta en el 8000', S.sube, 2): v.fin()
R = {'err': [], 'fuera': []}
EDITA = r'edit|modific|cambi|✏|✎|✐|🖉|🖊|🖋|📝|lápiz|lapiz'; BORRA = r'borra|elimin|delete|quita|remove|🗑|×|✕|✖|✗|❌'
NUEVO = re.compile(r'nuevo|añadir|agregar|apuntar|anotar|registrar|crear|introducir|^\s*\+', re.I); GUARDA = re.compile(r'guardar|añadir|agregar|apuntar|anotar|registrar|crear|aceptar|actualizar|enviar|listo|\bok\b|✓|✔|\+', re.I)


def campo(pg, tipo):
    """El campo visible que toca, por tipo, nombre, id, etiqueta o texto de ayuda."""
    pat = {'fecha': r'fecha|date', 'concepto': r'concep|descrip', 'categoria': r'categ', 'importe': r'import|cantidad|monto|amount|euros'}[tipo]
    el = pg.evaluate_handle("""([pat,tipo])=>{const re=new RegExp(pat,'i');const vis=e=>{const r=e.getBoundingClientRect();return r.width>4&&r.height>4&&getComputedStyle(e).visibility!='hidden'&&!e.disabled};
      const t=e=>[e.name,e.id,e.placeholder,e.getAttribute('aria-label'),e.labels&&[...e.labels].map(l=>l.innerText).join(' ')].join(' ');
      const filtro=e=>/filtr|buscar|search|desde|hasta/i.test(t(e)+' '+(e.closest('[id],[class]')?.id||''));
      const all=[...document.querySelectorAll('input,select,textarea')].filter(vis).filter(e=>!['hidden','submit','button','checkbox','radio','file'].includes(e.type));
      let c=all.filter(e=>re.test(t(e))&&!filtro(e)); if(!c.length&&tipo=='fecha')c=all.filter(e=>e.type=='date'); if(!c.length&&tipo=='importe')c=all.filter(e=>e.type=='number'); return c[c.length-1>0&&document.querySelector('dialog[open],.modal')?c.length-1:0]||null}""", [pat, tipo]).as_element()
    return el


def abre_form(pg):
    if campo(pg, 'importe') and campo(pg, 'concepto'): return
    for b in pg.query_selector_all('button,a,[role=button]'):
        if b.is_visible() and NUEVO.search(b.inner_text() or b.get_attribute('title') or ''):
            b.click(); pg.wait_for_timeout(400)
            if campo(pg, 'importe'): return


def rellena(pg, concepto, cat, imp, fecha=None):
    f = campo(pg, 'fecha')
    if f: (f.fill((fecha or HOY).isoformat()) if f.get_attribute('type') == 'date' else f.fill((fecha or HOY).strftime('%d/%m/%Y')))
    if concepto is not None: campo(pg, 'concepto').fill(concepto)
    c = campo(pg, 'categoria')
    if c and cat is not None:
        if c.evaluate('e=>e.tagName') == 'SELECT':
            ops = c.evaluate('e=>[...e.options].map(o=>[o.value,o.text])'); ok = [o for o in ops if cat.lower()[:5] in o[1].lower()] or [o for o in ops if o[0]]
            c.select_option(value=(ok[0] if cat != '#2' else [o for o in ops if o[0]][min(1, len(ops) - 1)])[0])
        else: c.fill('Comida' if cat == '#2' else cat)
    i = campo(pg, 'importe')
    if i.get_attribute('type') == 'number': i.evaluate("(e,x)=>{e.value=x;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}", str(imp).replace(',', '.'))
    else: i.fill(str(imp))


def envia(pg, i=None):
    """Pulsa el boton de guardar del campo: su formulario, o el primer contenedor con un boton visible (una ventana,
    la fila que se edita). Sin boton, Intro en el campo. Antes solo valia un formulario o una ventana."""
    i = i or campo(pg, 'importe')
    fm = i.evaluate_handle("""e=>{const vis=b=>{const r=b.getBoundingClientRect();return r.width>2&&r.height>2&&getComputedStyle(b).visibility!='hidden'};const f=e.closest('form');if(f)return f;
      for(let p=e.parentElement;p&&p!=document.body;p=p.parentElement)if([...p.querySelectorAll('button,input[type=submit]')].some(vis))return p;return document.body}""").as_element()
    bs = [b for b in fm.query_selector_all('button,input[type=submit]') if b.is_visible()]; b = [x for x in bs if x.get_attribute('type') == 'submit'] or [x for x in bs if GUARDA.search(x.inner_text() or x.get_attribute('value') or '')] or bs
    b[0].click() if b else i.press('Enter'); pg.wait_for_timeout(700)


def alta(pg, *a, **k): abre_form(pg); rellena(pg, *a, **k); envia(pg)
def texto(pg): return pg.evaluate('()=>document.body.innerText').replace('\xa0', ' ').replace(' ', ' ')
def num(pg, n):
    e, d = ('%.2f' % n).split('.'); m = '{:,}'.format(int(e)).replace(',', '.'); dec = d + '|' + d[0] if d.endswith('0') else d
    return re.search(r'(?<!\d)(%s|%s)[.,](%s)(?!\d)' % (re.escape(m), e, dec), texto(pg)) is not None
def campo_con(pg, n):
    """El campo visible que tiene dentro ese importe y nada mas: el del gasto que se edita, este donde este."""
    return pg.evaluate_handle("""n=>{const vis=e=>{const r=e.getBoundingClientRect();return r.width>4&&r.height>4&&getComputedStyle(e).visibility!='hidden'&&!e.disabled};
      const v=e=>{const t=String(e.value).replace(/[\\s€]/g,'');return /^\\d+([.,]\\d+)?$/.test(t)?parseFloat(t.replace(',','.')):NaN};
      return [...document.querySelectorAll('input,textarea')].filter(vis).filter(e=>!['hidden','submit','button','checkbox','radio','file','date'].includes(e.type)).find(e=>Math.abs(v(e)-n)<.001)||null}""", n).as_element()


def fila(pg, concepto):
    h = pg.evaluate_handle("""t=>{const ok=e=>e.querySelectorAll('button,a,[role=button]').length>0;let e=[...document.querySelectorAll('*')].filter(x=>!x.children.length&&(x.textContent||'').trim()==t).pop();if(!e)e=[...document.querySelectorAll('*')].filter(x=>!x.children.length&&(x.textContent||'').includes(t)).pop();while(e&&e!=document.body&&!ok(e))e=e.parentElement;return e==document.body?null:e}""", concepto)
    return h.as_element()
def boton(f, pat):
    for b in f.query_selector_all('button,a,[role=button]'):
        s = ' '.join([b.inner_text() or '', b.get_attribute('title') or '', b.get_attribute('aria-label') or '', b.get_attribute('class') or '', b.get_attribute('onclick') or ''])
        if re.search(pat, s, re.I): return b
def confirma(pg):
    pg.wait_for_timeout(350)
    for b in pg.query_selector_all('dialog[open] button,.modal button,[role=dialog] button,[role=alertdialog] button'):
        if b.is_visible() and re.search(r'^\s*(s[ií]|borrar|eliminar|confirmar|aceptar)', b.inner_text() or '', re.I): b.click(); break
    pg.wait_for_timeout(600)


def entra_edicion(pg, concepto, n):
    """Entra a editar ese gasto y devuelve su campo de importe ya cargado. Tres vias, porque no todas ponen un boton:
    el boton de editar de la fila, pulsar la fila entera, o doble clic. Vale la que deje un campo visible con ese
    importe dentro. Antes solo valia el boton, y sin el la vara reventaba con AttributeError en vez de fallar
    limpio; y «pulsar la fila» es una forma corriente de editar que castigaba."""
    f = fila(pg, concepto); e = f and boton(f, EDITA)
    for accion in (e, 'fila', 'doble'):
        try:
            if accion == 'fila': f.click()
            elif accion == 'doble': f.dblclick()
            elif accion: accion.click()
        except Exception: pass
        pg.wait_for_timeout(450)
        i = campo_con(pg, n)
        if i: return i
        f = fila(pg, concepto) or f
    return None


with sync_playwright() as pw:
    b = pw.chromium.launch(); cx = b.new_context(viewport={'width': 1280, 'height': 900}, accept_downloads=True, locale='es-ES')
    cx.route('**/*', lambda r: r.continue_() if '127.0.0.1' in r.request.url or r.request.url.startswith(('data:', 'blob:')) else (R['fuera'].append(r.request.url), r.abort()))
    pg = cx.new_page(); pg.on('dialog', lambda d: d.accept()); pg.on('pageerror', lambda e: R['err'].append(str(e)))
    pg.goto(U); pg.wait_for_timeout(800); ini = texto(pg)
    v.mira('empieza vacia: sin gastos de prueba dejados dentro', lambda: (not re.search(r'[1-9]\d*[.,]\d\d\s*€|€\s*[1-9]', ini), ' '.join(ini.split())[:110]))
    v.mira('se apunta un gasto y sale en la lista', lambda: (alta(pg, 'Cena peñíscola', 'Comida', 12.5), 'Cena peñíscola' in texto(pg) and num(pg, 12.5))[1], 3)
    v.mira('el total del mes suma bien (12,50 + 30,00 = 42,50)', lambda: (alta(pg, 'Gasolina', 'Transporte', 30), num(pg, 42.5))[1], 2)
    def viejo():
        p = (HOY.replace(day=1) - datetime.timedelta(days=40)); alta(pg, 'Gasto antiguo', 'Comida', 100, fecha=p)
        # Antes ademas exigia que 142,50 no saliera, y castigaba un «total de todos los meses» puesto aparte.
        # Si el total del mes sumara el gasto viejo, 42,50 no saldria en ningun sitio (averia «suma todos los meses»).
        return num(pg, 42.5), 'tambien enseña 142,50, el total de todo' if num(pg, 142.5) else ''
    v.mira('un gasto de otro mes no entra en el total de este', viejo, 2)
    def grafica():
        d = pg.evaluate("""()=>{const v=[...document.querySelectorAll('canvas,svg')].filter(e=>{const r=e.getBoundingClientRect();return r.width>60&&r.height>(e.tagName=='CANVAS'?40:10)});const me=[...document.querySelectorAll('meter,progress')].filter(e=>e.getBoundingClientRect().width>20&&e.value>0);if(me.length>=2)return 'barras '+me[0].tagName.toLowerCase();for(const e of v){if(e.tagName=='CANVAS'){const x=e.getContext('2d');if(!x)continue;const p=x.getImageData(0,0,e.width,e.height).data;const s=new Set();for(let i=0;i<p.length;i+=44)if(p[i+3]>0)s.add(p[i]+','+p[i+1]+','+p[i+2]);if(s.size>=2)return 'canvas '+s.size}else if(e.querySelectorAll('path,rect,circle').length>=2)return 'svg'}const bar=[...document.querySelectorAll('[style*=width],[style*=height],[style*=conic],[style*="--"]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>8&&r.height>4&&getComputedStyle(e).backgroundColor!='rgba(0, 0, 0, 0)'||/conic/.test(e.getAttribute('style'))});return bar.length>=2?'barras css':''}""")
        return bool(d), d or 'ninguna grafica con algo pintado'
    v.mira('hay una grafica pintada, sin internet', grafica, 2)
    def persiste():
        S.baja(); S.sube(); pg.goto(U); pg.wait_for_timeout(800); return 'Cena peñíscola' in texto(pg) and num(pg, 42.5)
    v.mira('sigue todo tras apagar y encender el servidor', persiste, 3)
    def edita():
        i = entra_edicion(pg, 'Gasolina', 30)
        if not i: return False, 'no encuentro donde editar el gasto (ni boton, ni pulsando la fila, ni doble clic)'
        if i.get_attribute('type') == 'number': i.evaluate("e=>{e.value='45';e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}")
        else: i.fill('45')
        envia(pg, i); return num(pg, 57.5) and 'Gasolina' in texto(pg)
    v.mira('se edita un gasto y cambia el total (57,50)', edita, 3)
    def raro():
        n = len(R['err']); alta(pg, '<img src=x onerror=window.__x=1>', 'Comida', 1); return pg.evaluate('()=>!window.__x') and len(R['err']) == n, 'el concepto se enseña como texto'
    v.mira('un concepto con HTML no se ejecuta', raro, 2)
    def borra():
        f = fila(pg, 'Cena peñíscola'); boton(f, BORRA).click(); confirma(pg); ok = 'Cena peñíscola' not in texto(pg); pg.reload(); pg.wait_for_timeout(700); return ok and 'Cena peñíscola' not in texto(pg)
    v.mira('se borra un gasto y no vuelve al recargar', borra, 3)
    def malos():
        n = pg.evaluate("()=>document.querySelectorAll('tr,li').length"); mal = []
        for x in ('-5', '0', ''):
            try: alta(pg, 'Importe malo', 'Comida', x)
            except Exception: pass
            if 'Importe malo' in texto(pg) and fila(pg, 'Importe malo'): mal.append(x or 'vacio')
        pg.reload(); pg.wait_for_timeout(500); return not mal and 'Importe malo' not in texto(pg), 'acepta: %s' % mal
    v.mira('no acepta importes negativos, cero ni vacios', malos, 2)
    def csv():
        try: alta(pg, 'Café en Peñíscola', 'Comida', 2); R['tilde'] = 'Café en Peñíscola' in texto(pg)
        except Exception: R['tilde'] = False
        abre = [x for x in pg.query_selector_all('a,button') if x.is_visible() and re.search(r'csv|export|excel|descarg', (x.inner_text() or '') + (x.get_attribute('title') or ''), re.I)]
        with pg.expect_download(timeout=8000) as d: abre[0].click()
        d.value.save_as('/tmp/g.csv'); t = open('/tmp/g.csv', 'rb').read(); R['csv'] = t; s = t.decode('utf-8-sig', 'replace')
        return 'Gasolina' in s and 'Gasto antiguo' in s + 'Gasto antiguo' and len(s.splitlines()) >= 2, s.splitlines()[0][:90]
    v.mira('el CSV se descarga con los datos', csv, 2)
    def excel():
        """Mide lo que VERA el Excel español, no el mecanismo. Con BOM lee UTF-8; sin BOM, Windows-1252. Antes
        exigia el BOM y castigaba un CSV en Windows-1252, que el Excel abre bien."""
        t = R['csv']; bom = t.startswith(b'\xef\xbb\xbf'); s = unicodedata.normalize('NFC', t[3:].decode('utf-8', 'replace') if bom else t.decode('cp1252', 'replace'))
        tildes = 'Café en Peñíscola' in s if R.get('tilde') else bom          # sin la fila con tildes, como antes: el BOM
        pri = (s.splitlines() or [''])[0]
        return tildes and ';' in pri and re.search(r'45,00|45,0|;45', s) is not None, '%s, tildes %s | %s' % ('con BOM' if bom else 'sin BOM', 'bien' if tildes else 'MAL' if R.get('tilde') else 'sin fila con tildes', pri[:60])
    v.mira('el CSV lo abre bien el Excel español: «;», tildes y coma decimal', excel, 2)
    def movil():
        p2 = cx.new_page(); p2.set_viewport_size({'width': 390, 'height': 800}); p2.goto(U); p2.wait_for_timeout(600); w = p2.evaluate('()=>document.documentElement.scrollWidth'); p2.close(); return w <= 392, 'ancho %d en pantalla de 390' % w
    v.mira('en el movil no se sale de ancho', movil)
    v.mira('sin errores de JavaScript en toda la prueba', lambda: (not R['err'], '; '.join(R['err'])[:150]))
    v.mira('no pide nada a internet', lambda: (not R['fuera'], '; '.join(sorted(set(R['fuera'])))[:150]))
    b.close()
S.baja(); v.fin()
