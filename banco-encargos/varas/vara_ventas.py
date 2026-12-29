# -*- coding: utf-8 -*-
"""Vara de «ventas» (examen): CSV como los saca el Excel español, con sus cosas.

Tres arreglos por una version del agente, que hacia lo pedido y sacaba 22 de 31:
- Cada comprobacion parte del programa recien copiado y de un navegador sin nada guardado. Esa version apunta cada
  importacion en SQLite: recargar no la vaciaba, y el CSV en UTF-8 y el arrastre se sumaban a lo de antes.
- Las fechas del filtro pueden ser campos de texto «dd/mm/aaaa»: esa version los usa y la vara solo buscaba type=date.
- El fichero se suelta en los sitios que dicen «arrastra», del mas pequeño al mas grande, y vale el primero que
  lo recoge. Esa version tiene dos textos «Arrastra aqui» y la vara lo soltaba en el que no es la zona.
`mutaciones.py` lleva una variante de la referencia por cada arreglo: con la vara de antes suspenden y con esta no."""
import os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, Servidor, busca
from playwright.sync_api import sync_playwright
v = Vara('ventas'); APP = busca('ventas.py'); U = 'http://127.0.0.1:8050/'; R = {'err': [], 'fuera': []}
v.mira('existe ventas.py', lambda: (APP is not None, APP)); S = Servidor(['python3', APP or 'ventas.py'], os.path.dirname(APP or '/work'), 8050)
if not v.mira('arranca y contesta en el 8050', S.sube, 2): v.fin()
FILAS = [('03/01/2026', 'Piñón', '2', '1.234,50'), ('20/01/2026', 'Tornillo', '100', '10,25'), ('05/02/2026', 'Piñón', '1', '617,25'), ('28/02/2026', 'Cable rojo', '3', '30,00'), ('15/03/2026', 'Tornillo', '50', '5,13')]
CAB = 'Fecha;Producto;Unidades;Importe'; T = '\r\n'.join([CAB] + [';'.join(f) for f in FILAS] + [';;;', ''])
open('/tmp/ansi.csv', 'wb').write(T.encode('cp1252')); open('/tmp/utf8.csv', 'wb').write(T.encode('utf-8-sig')); open('/tmp/foto.csv', 'wb').write(b'\x89PNG\r\n\x1a\n' + os.urandom(3000))
open('/tmp/grande.csv', 'wb').write('\r\n'.join([CAB] + ['%02d/%02d/2025;Producto %d;1;2,00' % (i % 28 + 1, i % 12 + 1, i % 40) for i in range(20000)]).encode('cp1252'))


def texto(pg): return re.sub(r'[\xa0\u202f]', ' ', pg.evaluate("()=>document.body.innerText+' '+[...document.querySelectorAll('svg text,svg title,[aria-label],[title]')].map(e=>e.textContent+' '+(e.getAttribute('aria-label')||'')+' '+(e.getAttribute('title')||'')).join(' ')"))
def num(pg, n): e, d = ('%.2f' % n).split('.'); m = '{:,}'.format(int(e)).replace(',', '.'); return re.search(r'(?<![\d.,])(%s|%s)[.,]%s(?!\d)' % (re.escape(m), e, d), texto(pg)) is not None
def sube(pg, f): pg.query_selector('input[type=file]').set_input_files(f); pg.wait_for_timeout(1800)
def abre():
    global cx, pg
    cx = b.new_context(viewport={'width': 1280, 'height': 900}, locale='es-ES'); cx.route('**/*', lambda r: r.continue_() if '127.0.0.1' in r.request.url or r.request.url.startswith(('data:', 'blob:')) else (R['fuera'].append(r.request.url), r.abort()))
    pg = cx.new_page(); pg.on('dialog', lambda d: (R.setdefault('av', []).append(d.message), d.accept())); pg.on('pageerror', lambda e: R['err'].append(str(e))); pg.goto(U); pg.wait_for_timeout(500)
def limpia(_=None):
    """El programa recien copiado, sin lo que guardo, y un navegador sin nada guardado."""
    cx.close(); S.baja(); subprocess.run(['sh', '-c', 'find /work -mindepth 1 -delete; cp -r /ref/. /work/'], check=True); S.sube(); abre()
def campos_fecha(pg):
    """Los dos campos del filtro: de tipo fecha o mes, o de texto que piden una fecha («dd/mm/aaaa», «Desde», «Hasta»)."""
    f = [x for x in pg.query_selector_all('input[type=date],input[type=month]') if x.is_visible()]
    if len(f) >= 2: return f
    return [x for x in pg.query_selector_all('input:not([type]),input[type=text],input[type=search],input[type=tel]') if x.is_visible() and re.search(r'dd|aaaa|yyyy|fecha|desde|hasta|inicio|\bfin\b', ' '.join(x.get_attribute(a) or '' for a in ('placeholder', 'aria-label', 'id', 'name', 'title')) + ' ' + x.evaluate("e=>e.labels&&e.labels[0]?e.labels[0].innerText:''"), re.I)]


with sync_playwright() as pw:
    b = pw.chromium.launch(); abre()
    v.mira('el CSV del Excel español (ANSI, «;», coma decimal) da bien los meses', lambda: (sube(pg, '/tmp/ansi.csv'), (num(pg, 1244.75) and num(pg, 647.25) and num(pg, 5.13), ' '.join(texto(pg).split())[:170]))[1], 4)
    v.mira('y bien los productos', lambda: num(pg, 1851.75) and num(pg, 15.38) and num(pg, 30), 3)
    v.mira('la ñ y las tildes se ven bien', lambda: ('Piñón' in texto(pg), ''), 2)
    v.mira('los meses se leen como meses, en orden', lambda: (lambda t: (all(re.search(x, t, re.I) for x in (r'ene|01[/-]2026|2026-01', r'feb|02[/-]2026|2026-02', r'mar|03[/-]2026|2026-03')), ''))(texto(pg)))
    def grafica(): d = pg.evaluate("""()=>{let n=0;for(const e of document.querySelectorAll('canvas')){const r=e.getBoundingClientRect();if(r.width<80)continue;const p=e.getContext('2d')?.getImageData(0,0,e.width,e.height).data;const s=new Set();for(let i=0;p&&i<p.length;i+=44)if(p[i+3]>0)s.add(p[i]+','+p[i+1]+','+p[i+2]);if(s.size>=2)n++}n+=[...document.querySelectorAll('svg')].filter(e=>e.getBoundingClientRect().width>60&&e.querySelectorAll('path,rect,circle').length>=2).length;const b=[...document.querySelectorAll('[style*=width],[style*=height]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>8&&r.height>4&&getComputedStyle(e).backgroundColor!='rgba(0, 0, 0, 0)'});return n+(b.length>=4?2:0)}"""); return d >= 2, '%d graficas' % d
    v.mira('hay graficas pintadas de las dos cosas, sin internet', grafica, 3)
    def filtro():
        f = campos_fecha(pg); k = f[0].get_attribute('type')
        for c, v in zip(f[:2], {'month': ('2026-02', '2026-02'), 'date': ('2026-02-01', '2026-02-28')}.get(k, ('01/02/2026', '28/02/2026'))): c.fill(v)
        f[1].press('Tab'); pg.wait_for_timeout(300)
        for x in pg.query_selector_all('button'):
            if x.is_visible() and re.search(r'filtr|aplic|buscar|ver', x.inner_text() or '', re.I) and not re.search(r'quit|limpi|borr|todo|reset', x.inner_text() or '', re.I): x.click(); break
        pg.wait_for_timeout(900); return num(pg, 647.25) and not num(pg, 1244.75) and num(pg, 617.25), ' '.join(texto(pg).split())[:150]
    v.mira('filtrar por fechas cambia meses y productos (febrero, con su ultimo dia)', filtro, 4)
    v.mira('el mismo fichero en UTF-8 sale igual', lambda: (limpia(pg), sube(pg, '/tmp/utf8.csv'), num(pg, 1244.75) and num(pg, 1851.75) and 'Piñón' in texto(pg))[2], 2)
    def suelta():
        limpia(); n = pg.evaluate("()=>{const c=[...document.querySelectorAll('body *')].filter(x=>/arrastra|suelta/i.test((x.innerText||'')+' '+(x.getAttribute('aria-label')||''))&&x.getBoundingClientRect().height>30).sort((a,b)=>{const r=a.getBoundingClientRect(),s=b.getBoundingClientRect();return r.width*r.height-s.width*s.height});c.forEach((e,i)=>e.dataset.varaSuelta=i);return c.length}")
        for i in [str(k) for k in range(min(n, 4))] + ['body']:
            z = pg.query_selector('body' if i == 'body' else '[data-vara-suelta="%s"]' % i); h = pg.evaluate_handle("t=>{const d=new DataTransfer();d.items.add(new File([new TextEncoder().encode(t)],'v.csv',{type:'text/csv'}));return d}", T)
            for e in ('dragenter', 'dragover', 'drop'): z.dispatch_event(e, {'dataTransfer': h}); pg.wait_for_timeout(150)
            pg.wait_for_timeout(1500)
            if num(pg, 1244.75): return True, 'recogido en el intento %s de %d: %s' % (i, n, ' '.join((z.inner_text() or '').split())[:60])
        return False, 'en %d sitios que dicen arrastra y en la pagina: %s' % (n, ' '.join(texto(pg).split())[:100])
    v.mira('se puede arrastrar el fichero a la pagina', suelta, 3)
    def malo(): limpia(pg); R['av'] = []; a = texto(pg); sube(pg, '/tmp/foto.csv'); c = texto(pg) + ' '.join(R['av']); return re.search(r'no (es|se|tiene|he|reconozco|parece|hay|encuentro)|error|inv[aá]lid|formato|falta', c.replace(a, ''), re.I) is not None and S.p.poll() is None, ' '.join(c.split())[:140]
    v.mira('un fichero que no es un CSV da un mensaje, no un error raro', malo, 2)
    def grande(): limpia(pg); t = time.time(); pg.query_selector('input[type=file]').set_input_files('/tmp/grande.csv'); pg.wait_for_function("()=>/3[.]?334,00|3[.]?332,00|1[.]?000,00|3334|40[.]?000,00/.test(document.body.innerText.replace(/[\\u00a0\\u202f]/g,' '))", timeout=15000); return time.time() - t < 12, '%.1f s' % (time.time() - t)
    v.mira('20.000 lineas en menos de 12 s', grande)
    def movil(): p2 = cx.new_page(); p2.set_viewport_size({'width': 390, 'height': 800}); p2.goto(U); p2.wait_for_timeout(400); p2.query_selector('input[type=file]').set_input_files('/tmp/ansi.csv'); p2.wait_for_timeout(1500); w = p2.evaluate('()=>document.documentElement.scrollWidth'); p2.close(); return w <= 392, 'ancho %d' % w
    v.mira('en el movil cabe', movil); v.mira('sin errores de JavaScript', lambda: (not R['err'], '; '.join(R['err'])[:150])); v.mira('no pide nada a internet', lambda: (not R['fuera'], sorted(set(R['fuera']))[:2])); b.close()
S.baja(); v.fin()
