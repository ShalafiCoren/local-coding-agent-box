#!/usr/bin/env python3
"""Mis gastos: web local con SQLite, sin dependencias. python3 app.py -> http://127.0.0.1:8000"""
import csv, datetime, io, json, os, re, sqlite3
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AQUI = os.path.dirname(os.path.abspath(__file__)); BD = os.path.join(AQUI, 'gastos.db'); PUERTO = int(os.environ.get('PORT', 8000))


def bd():
    c = sqlite3.connect(BD); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE IF NOT EXISTS gastos(id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, concepto TEXT NOT NULL, categoria TEXT NOT NULL, centimos INTEGER NOT NULL CHECK(centimos>0))')
    return c


def valida(d):
    try: f = datetime.date.fromisoformat(str(d.get('fecha', ''))).isoformat()
    except ValueError: raise ValueError('La fecha no es válida.')
    con, cat = str(d.get('concepto', '')).strip()[:200], str(d.get('categoria', '')).strip()[:60]
    if not con: raise ValueError('Falta el concepto.')
    if not cat: raise ValueError('Falta la categoría.')
    t = str(d.get('importe', '')).strip().replace('€', '').replace(' ', '')
    if ',' in t: t = t.replace('.', '').replace(',', '.')
    try: n = Decimal(t)
    except InvalidOperation: raise ValueError('El importe no es un número.')
    if not n.is_finite() or n <= 0: raise ValueError('El importe tiene que ser mayor que cero.')
    if n > 10 ** 9 or n != n.quantize(Decimal('0.01')): raise ValueError('El importe admite dos decimales como mucho.')
    return f, con, cat, int(n * 100)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def manda(self, cod, cuerpo, tipo='application/json; charset=utf-8', **cab):
        b = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(cod); self.send_header('Content-Type', tipo); self.send_header('Content-Length', str(len(b)))
        for k, x in cab.items(): self.send_header(k.replace('_', '-'), x)
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path == '/': return self.manda(200, PAGINA.encode(), 'text/html; charset=utf-8')
        with bd() as c: g = [dict(r) for r in c.execute('SELECT * FROM gastos ORDER BY fecha DESC, id DESC')]
        if self.path == '/api/gastos': return self.manda(200, g)
        if self.path == '/gastos.csv':
            s = io.StringIO(); w = csv.writer(s, delimiter=';', lineterminator='\r\n'); w.writerow(['Fecha', 'Concepto', 'Categoría', 'Importe'])
            for r in g:
                con = r['concepto']; con = "'" + con if con[:1] in '=+-@' else con
                w.writerow([datetime.date.fromisoformat(r['fecha']).strftime('%d/%m/%Y'), con, r['categoria'], ('%.2f' % (r['centimos'] / 100)).replace('.', ',')])
            return self.manda(200, s.getvalue().encode('utf-8-sig'), 'text/csv; charset=utf-8', Content_Disposition='attachment; filename="gastos.csv"')
        self.manda(404, {'error': 'No existe.'})

    def escribe(self, met):
        m = re.fullmatch(r'/api/gastos(?:/(\d+))?', self.path)
        if not m or (met == 'POST') == bool(m[1]): return self.manda(404, {'error': 'No existe.'})
        try:
            with bd() as c:
                if met == 'DELETE': n = c.execute('DELETE FROM gastos WHERE id=?', (m[1],)).rowcount
                else:
                    d = valida(json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or '{}'))
                    n = c.execute('INSERT INTO gastos(fecha,concepto,categoria,centimos) VALUES(?,?,?,?)', d).rowcount if met == 'POST' else c.execute('UPDATE gastos SET fecha=?,concepto=?,categoria=?,centimos=? WHERE id=?', (*d, m[1])).rowcount
            return self.manda(200 if n else 404, {'ok': bool(n)} if n else {'error': 'Ese gasto ya no existe.'})
        except (ValueError, AttributeError) as e: self.manda(400, {'error': str(e)})

    def do_POST(self): self.escribe('POST')
    def do_PUT(self): self.escribe('PUT')
    def do_DELETE(self): self.escribe('DELETE')


PAGINA = r'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mis gastos</title><style>
:root{--t:#1d2733;--s:#5b6b7b;--l:#dfe5ea;--a:#0b6e5f;--f:#f4f6f7}*{box-sizing:border-box}body{margin:0;font:16px/1.45 system-ui,sans-serif;color:var(--t);background:var(--f)}main{max-width:960px;margin:auto;padding:20px 16px 60px}
header{display:flex;gap:12px;align-items:center;flex-wrap:wrap}h1{font-size:1.4rem;margin:0;flex:1}section,form{background:#fff;border:1px solid var(--l);border-radius:8px;padding:16px;margin-top:16px}.r{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;align-items:end}label{display:block;font-size:.85rem;color:var(--s)}input{width:100%;font:inherit;padding:9px;border:1px solid #b9c4ce;border-radius:6px;margin-top:4px;color:var(--t)}
button,.b{font:inherit;padding:9px 14px;border-radius:6px;border:1px solid #b9c4ce;background:#fff;color:var(--t);cursor:pointer;text-decoration:none}button.p{background:var(--a);border-color:var(--a);color:#fff}:focus-visible{outline:3px solid #7cc5b9}.tot{font-size:2rem;font-weight:700}#av{color:#a3211b;min-height:1.4em;margin:8px 0 0}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:9px 6px;border-bottom:1px solid var(--l);overflow-wrap:anywhere}.n{text-align:right;white-space:nowrap}.g{display:grid;grid-template-columns:minmax(70px,140px) 1fr auto;gap:8px;align-items:center;margin:6px 0}svg{display:block;width:100%;height:18px}@media(max-width:560px){td:nth-child(3),th:nth-child(3){display:none}td button{padding:6px 8px;font-size:.85rem}}</style></head><body><main>
<header><h1>Mis gastos</h1><label>Mes <input type="month" id="mes"></label><a class="b" href="/gastos.csv" download>Descargar CSV</a></header>
<section><div>Total de <span id="nm"></span></div><div class="tot" id="tot"></div><div id="gr"></div></section>
<form id="fo"><div class="r"><label>Fecha<input type="date" name="fecha" required></label><label>Concepto<input name="concepto" maxlength="200" required></label><label>Categoría<input name="categoria" list="cs" maxlength="60" required></label><label>Importe (€)<input name="importe" inputmode="decimal" placeholder="12,50" required></label></div><datalist id="cs"></datalist><p id="av" role="alert"></p><button class="p" id="gu">Añadir gasto</button> <button type="button" id="ca" hidden>Cancelar</button></form>
<section><table><thead><tr><th>Fecha</th><th>Concepto</th><th>Categoría</th><th class="n">Importe</th><th></th></tr></thead><tbody id="tb"></tbody></table><p id="va">Todavía no hay gastos en este mes.</p></section></main><script>
const $=i=>document.getElementById(i),E=n=>(n/100).toLocaleString('es-ES',{style:'currency',currency:'EUR'}),fo=$('fo');let G=[],ed=null;const hoy=()=>{const d=new Date();d.setMinutes(d.getMinutes()-d.getTimezoneOffset());return d.toISOString().slice(0,10)};
const el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};
async function pide(m,u,d){const r=await fetch(u,{method:m,headers:{'Content-Type':'application/json'},body:d&&JSON.stringify(d)}),j=await r.json();if(!r.ok)throw Error(j.error||'No se ha podido guardar.');return j}
async function carga(){G=await pide('GET','/api/gastos');pinta()}
function pinta(){const m=$('mes').value,g=G.filter(x=>x.fecha.startsWith(m)),c={};g.forEach(x=>c[x.categoria]=(c[x.categoria]||0)+x.centimos);$('nm').textContent=new Date(m+'-15').toLocaleDateString('es-ES',{month:'long',year:'numeric'});$('tot').textContent=E(g.reduce((s,x)=>s+x.centimos,0));
const mx=Math.max(1,...Object.values(c));$('gr').replaceChildren(...Object.entries(c).sort((a,b)=>b[1]-a[1]).map(([k,n])=>{const f=el('div',null,'g'),s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('role','img');s.setAttribute('aria-label',k+': '+E(n));s.innerHTML='<rect width="100%" height="18" rx="4" fill="#e8eef0"/><rect height="18" rx="4" fill="#0b6e5f" width="'+Math.max(1,100*n/mx)+'%"/>';f.append(el('span',k),s,el('span',E(n)));return f}));
$('cs').replaceChildren(...[...new Set(['Comida','Transporte','Casa','Ocio','Salud',...G.map(x=>x.categoria)])].map(x=>{const o=el('option');o.value=x;return o}));$('va').hidden=g.length>0;
$('tb').replaceChildren(...g.map(x=>{const r=el('tr'),a=el('td',null,'n'),e=el('button','Editar'),b=el('button','Borrar');e.onclick=()=>{ed=x.id;fo.fecha.value=x.fecha;fo.concepto.value=x.concepto;fo.categoria.value=x.categoria;fo.importe.value=(x.centimos/100).toFixed(2).replace('.',',');$('gu').textContent='Guardar cambios';$('ca').hidden=false;fo.concepto.focus()};b.onclick=async()=>{if(confirm('¿Borrar «'+x.concepto+'»?')){await pide('DELETE','/api/gastos/'+x.id);if(ed==x.id)limpia();carga()}};a.append(e,' ',b);r.append(el('td',x.fecha.split('-').reverse().join('/')),el('td',x.concepto),el('td',x.categoria),el('td',E(x.centimos),'n'),a);return r}))}
function limpia(){ed=null;const f=fo.fecha.value;fo.reset();fo.fecha.value=f||hoy();$('gu').textContent='Añadir gasto';$('ca').hidden=true;$('av').textContent=''}
fo.onsubmit=async e=>{e.preventDefault();try{await pide(ed?'PUT':'POST','/api/gastos'+(ed?'/'+ed:''),Object.fromEntries(new FormData(fo)));limpia();await carga()}catch(x){$('av').textContent=x.message}};$('ca').onclick=limpia;$('mes').onchange=pinta;$('mes').value=hoy().slice(0,7);fo.fecha.value=hoy();carga();</script></body></html>'''

if __name__ == '__main__':
    bd().close(); print('Mis gastos en http://127.0.0.1:%d' % PUERTO, flush=True)
    try: ThreadingHTTPServer(('0.0.0.0' if os.path.exists('/.dockerenv') or os.environ.get('CAJA_WINDOWS') else '127.0.0.1', PUERTO), H).serve_forever()
    except KeyboardInterrupt: pass
