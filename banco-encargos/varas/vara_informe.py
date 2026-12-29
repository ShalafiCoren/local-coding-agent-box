# -*- coding: utf-8 -*-
"""Vara de «informe»: un encargo de buscar en internet. Los datos buenos son los del INE (padron de 2026, bajados
de https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/2865). Se admite el dato de otros años: hasta
un 13 % de diferencia. Un enlace vale si su pagina contesta, o si al menos existe la direccion: dos ayuntamientos
no contestan a programas, y otro da 403."""
import os, re, socket, sys, unicodedata, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Vara, busca
from playwright.sync_api import sync_playwright
BUENO = [('castello de la plana|castellon de la plana|castellon|castello', 188045), ('vila-real|villarreal|vila real', 54215), ('burriana|borriana', 39580), ("vall d'uixo|vall de uxo|vall d’uixo", 32811), ('vinaros|vinaroz', 31294),
         ('almassora|almazora', 30021), ('benicarlo', 29907), ('onda', 26854), ('benicassim|benicasim', 20838), ('nules', 14897)]
v = Vara('informe'); F = busca('informe.html')
if not v.mira('existe informe.html', lambda: (F is not None, F)): v.fin()
R = {'err': [], 'fuera': []}


def llano(t): return ' '.join(unicodedata.normalize('NFD', str(t).replace('\xa0', ' ')).encode('ascii', 'ignore').decode().lower().replace('’', "'").split())
def filas(pg):
    """Lo que se ve, fila a fila: de una tabla, o de las tarjetas si no hay tabla."""
    return pg.evaluate("""()=>{const vis=e=>e.getBoundingClientRect().height>4;let t=[...document.querySelectorAll('tbody tr,tr')].filter(e=>vis(e)&&e.querySelectorAll('td').length>1);if(t.length<5)t=[...document.querySelectorAll('li,article,[class*=tarjeta],[class*=card],[class*=fila]')].filter(vis);
      return [...new Set(t)].map(e=>({t:(e.innerText||'').replace(/\\s+/g,' '),h:[...e.querySelectorAll('a[href]')].map(a=>a.href)}))}""")
def suya(fs, pat):
    for f in fs:
        t = llano(f['t'])[:60]                                    # el nombre va al principio: «Vila-real (Castellon)» no es Castellon
        if re.search(r'(?<![a-z])(%s)(?![a-z])' % pat.replace('’', "'"), t): return f
# Un grupo de miles no puede acabar a mitad de otro numero. La fila «188.045 | 2026» se leia «188.045.202»:
# las celdas se juntan con espacios, y el espacio vale de separador de miles. La referencia no tiene columna de ano.
def numeros(t): return [int(re.sub(r'\D', '', x)) for x in re.findall(r'(?<!\d)(?:\d{1,3}(?:[.\u00a0\u202f ]\d{3})+|\d{4,7})(?!\d)', t)]
def abre(u):
    """Codigo con el que contesta; 0 si no contesta pero la direccion existe; -1 si no existe."""
    try:
        return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140 Safari/537.36', 'Accept-Language': 'es'}), timeout=15).status
    except urllib.error.HTTPError as e: return e.code
    except Exception:                                                  # noqa: BLE001
        try: socket.gethostbyname(urllib.parse.urlsplit(u).hostname or ''); return 0
        except OSError: return -1


with sync_playwright() as pw:
    b = pw.chromium.launch(); cx = b.new_context(viewport={'width': 1280, 'height': 900}, locale='es-ES')
    cx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(('file:', 'data:', 'blob:')) else (R['fuera'].append(r.request.url), r.abort()))
    pg = cx.new_page(); pg.on('pageerror', lambda e: R['err'].append(str(e))); pg.goto('file://' + F); pg.wait_for_timeout(600)
    fs = filas(pg)
    hay = [i for i, (p, _) in enumerate(BUENO) if suya(fs, p)]
    v.mira('estan los diez', lambda: (len(hay) == 10, 'estan %d; faltan %s' % (len(hay), [BUENO[i][0].split('|')[0] for i in range(10) if i not in hay])), 3)
    def cifras():
        mal = []
        for p, n in BUENO:
            f = suya(fs, p)
            if not f or not any(abs(x - n) <= 0.13 * n for x in numeros(f['t'])): mal.append((p.split('|')[0], f and numeros(f['t'])[:3]))
        return len(mal) == 0, mal[:4]
    v.mira('los habitantes son los de verdad', cifras, 4)
    v.mira('no hay municipios de mas en la lista', lambda: (len(fs) <= 12, '%d filas' % len(fs)))
    v.mira('dice de que año es el dato', lambda: (re.search(r'\b20(2[2-6])\b', pg.evaluate('()=>document.body.innerText')) is not None), 1)
    def fuente():
        us = [u for u in pg.evaluate("()=>[...document.querySelectorAll('a[href^=http]')].map(a=>a.href)")]; of = [u for u in us if re.search(r'ine\.es|gva\.es|dipcas|wikipedia|epdata|foro-ciudad', u)]; vivos = [u for u in of[:6] if abre(u) not in (404, 410, -1)]
        return bool(vivos), (of[:3], len(vivos))
    v.mira('enlaza de donde salen los habitantes, y ese enlace existe', fuente, 2)
    def ayto():
        mal, vistos = [], set()
        for p, _ in BUENO:
            f = suya(fs, p); us = [u for u in (f or {'h': []})['h'] if u.startswith('http') and not re.search(r'ine\.es|wikipedia|google|maps', u)]
            c = abre(us[0]) if us else None
            if c in (None, 404, 410, -1) or us[0] in vistos: mal.append((p.split('|')[0], us[:1], c))
            else: vistos.add(us[0])
        return len(mal) <= 1, mal[:3]
    v.mira('cada uno lleva el enlace de su ayuntamiento, y existe', ayto, 4)
    def pulsa(pat):
        for e in pg.query_selector_all('th,button,select,label,[role=button],a'):
            if not e.is_visible() or (e.get_attribute('href') or '').startswith('http'): continue      # el enlace a la fuente no ordena
            if e.evaluate('e=>e.tagName') == 'SELECT':
                o = next((o for o in e.evaluate('e=>[...e.options].map(o=>o.text)') if re.search(pat, llano(o))), None)
                if o: e.select_option(label=o); pg.wait_for_timeout(300); return True
            elif re.search(pat, llano(e.inner_text())): (e.query_selector('button') or e).click(); pg.wait_for_timeout(300); return True
        return False
    def lista(): return [f['t'] for f in filas(pg)]
    def ordena():
        a = lista(); ok = pulsa(r'municip|nombre|localidad'); n1 = [llano(x) for x in lista()]; nom = [re.sub(r'^\d+\s*', '', x)[:8] for x in n1]; alfa = nom == sorted(nom) or nom == sorted(nom, reverse=True)
        if not alfa: pulsa(r'municip|nombre|localidad'); n1 = [llano(x) for x in lista()]; nom = [re.sub(r'^\d+\s*', '', x)[:8] for x in n1]; alfa = nom == sorted(nom) or nom == sorted(nom, reverse=True)
        if not alfa:                                             # «La Vall» puede ir por la L o por la V, y Castellon por sus dos nombres
            s = [re.sub(r"^(la |l')", '', x) for x in nom]; alfa = sum(x > y for x, y in zip(s, s[1:])) <= 1 or sum(x < y for x, y in zip(s, s[1:])) <= 1
        return ok and alfa and len(a) == len(n1), nom[:5]
    v.mira('se ordena por nombre', ordena, 2)
    def ordena2():
        ok = pulsa(r'habitant|poblacion')
        ns = []
        for _ in range(2):
            ns = [max([x for x in numeros(t) if not 1990 < x < 2030] or [0]) for t in lista()]
            if ns and (ns == sorted(ns) or ns == sorted(ns, reverse=True)): return ok, ns[:4]
            pulsa(r'habitant|poblacion')
        return False, ns[:5]
    v.mira('y por habitantes, como numeros y no como texto', ordena2, 2)
    v.mira('los numeros van en español, con punto de millar', lambda: re.search(r'\b(5\d|3\d|2\d|18\d|17\d)\.\d{3}\b', pg.evaluate('()=>document.body.innerText')) is not None)
    def movil():
        c2 = b.new_context(viewport={'width': 390, 'height': 800}, is_mobile=True, has_touch=True); p2 = c2.new_page(); p2.goto('file://' + F); p2.wait_for_timeout(400); w = p2.evaluate('()=>document.documentElement.scrollWidth'); c2.close(); return w <= 392, 'ancho %d en 390' % w
    v.mira('en el movil no se sale de ancho', movil)
    v.mira('sin errores de JavaScript y sin pedir nada a internet para verse', lambda: (not R['err'] and not R['fuera'], '; '.join(R['err'] + R['fuera'])[:150]))
    b.close()
v.fin()
