# -*- coding: utf-8 -*-
"""Chat con el modelo de este ordenador. Un solo fichero: las conversaciones en SQLite y las respuestas en directo."""
import http.server
import json
import os
import re
import sqlite3
import urllib.error
import urllib.request

BD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chat.db')
MOTOR = os.environ.get('MOTOR', 'http://127.0.0.1:8099/v1')
SISTEMA = 'Eres un asistente que vive en el ordenador del usuario. Hablas español y contestas con claridad, sin rodeos.'


def bd():
    c = sqlite3.connect(BD, timeout=20)
    c.execute('PRAGMA foreign_keys=ON')
    c.execute('CREATE TABLE IF NOT EXISTS conversacion(id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, cuando TEXT DEFAULT CURRENT_TIMESTAMP)')
    c.execute('CREATE TABLE IF NOT EXISTS mensaje(id INTEGER PRIMARY KEY, conv INTEGER NOT NULL REFERENCES conversacion(id) ON DELETE CASCADE, quien TEXT NOT NULL, texto TEXT NOT NULL)')
    return c


def pide(mensajes):
    """Los trozos de la respuesta, segun salen del motor."""
    cuerpo = json.dumps({'messages': [{'role': 'system', 'content': SISTEMA}] + mensajes, 'stream': True}).encode()
    r = urllib.request.urlopen(urllib.request.Request(MOTOR + '/chat/completions', cuerpo, {'Content-Type': 'application/json'}), timeout=600)
    for linea in r:
        x = linea.decode('utf-8', 'replace').strip()
        if x.startswith('data:') and x[5:].strip() != '[DONE]':
            t = (json.loads(x[5:])['choices'] or [{}])[0].get('delta', {}).get('content')
            if t:
                yield t


class Web(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def da(self, d, codigo=200, tipo='application/json'):
        b = d if isinstance(d, bytes) else json.dumps(d, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header('Content-Type', tipo + '; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def ruta(self):
        m = re.match(r'^/api/c(?:/(\d+))?(/m|/otra)?$', self.path)
        return m and (int(m[1]) if m[1] else None, m[2] or '')

    def do_GET(self):
        r, c = self.ruta(), bd()
        if self.path == '/':
            return self.da(PAGINA.encode(), tipo='text/html')
        if not r:
            return self.da({'error': 'No existe.'}, 404)
        if r[0] is None:
            return self.da([dict(id=i, titulo=t) for i, t in c.execute('SELECT id, titulo FROM conversacion ORDER BY cuando DESC, id DESC')])
        return self.da([dict(quien=q, texto=t) for q, t in c.execute('SELECT quien, texto FROM mensaje WHERE conv=? ORDER BY id', (r[0],))])

    def do_DELETE(self):
        r = self.ruta()
        with bd() as c:
            c.execute('DELETE FROM conversacion WHERE id=?', (r[0],))
        self.da({'ok': True})

    def do_POST(self):
        r, cuerpo = self.ruta(), json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        texto = str(cuerpo.get('texto') or '').strip()
        c = bd()
        conv = r[0]
        if r[1] == '/otra':                      # otra vez: fuera la respuesta de antes
            with c:
                c.execute("DELETE FROM mensaje WHERE conv=? AND quien='assistant' AND id>(SELECT max(id) FROM mensaje WHERE conv=? AND quien='user')", (conv, conv))
        elif not texto:
            return self.da({'error': 'Escribe algo antes de enviar.'}, 400)
        else:
            with c:
                if conv is None:
                    conv = c.execute('INSERT INTO conversacion(titulo) VALUES(?)', (' '.join(texto.split())[:60],)).lastrowid
                ult = c.execute('SELECT quien, texto FROM mensaje WHERE conv=? ORDER BY id DESC LIMIT 1', (conv,)).fetchone()
                if ult != ('user', texto):       # tras un fallo del motor, el mensaje ya esta
                    c.execute("INSERT INTO mensaje(conv, quien, texto) VALUES(?, 'user', ?)", (conv, texto))
                c.execute('UPDATE conversacion SET cuando=CURRENT_TIMESTAMP WHERE id=?', (conv,))
        hilo = [{'role': q, 'content': t} for q, t in c.execute('SELECT quien, texto FROM mensaje WHERE conv=? ORDER BY id', (conv,))]
        try:
            trozos = pide(hilo)
            primero = next(trozos, '')
        except (OSError, urllib.error.URLError, ValueError):
            return self.da({'error': 'El modelo no contesta. Puede que esté apagado: enciéndelo y pulsa «Reintentar».', 'conv': conv}, 502)
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('X-Conversacion', str(conv))
        self.send_header('Transfer-Encoding', 'chunked')
        self.end_headers()
        todo = ''
        try:
            for t in self._con(primero, trozos):
                todo += t
                b = t.encode()
                self.wfile.write(b'%x\r\n%s\r\n' % (len(b), b))
                self.wfile.flush()
            self.wfile.write(b'0\r\n\r\n')
        except (OSError, ValueError):            # se cerro la pagina, o el motor se paro a mitad: lo que hay se guarda
            self.close_connection = True
        if todo:
            with c:
                c.execute("INSERT INTO mensaje(conv, quien, texto) VALUES(?, 'assistant', ?)", (conv, todo))

    @staticmethod
    def _con(primero, resto):
        if primero:
            yield primero
        yield from resto


PAGINA = r'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Chat</title>
<style>
:root{--papel:#f3f4f1;--hoja:#fff;--tinta:#1d2321;--gris:#5b6460;--raya:#d5d9d4;--verde:#1f5a4a}
*{box-sizing:border-box}html,body{height:100%;margin:0}body{font:16px/1.55 system-ui,sans-serif;color:var(--tinta);background:var(--papel);display:grid;grid-template-columns:270px 1fr}
button{font:inherit;color:inherit;background:none;border:1px solid var(--raya);border-radius:8px;padding:8px 14px;min-height:40px;cursor:pointer}button:hover{border-color:var(--gris)}
aside{border-right:1px solid var(--raya);padding:16px;overflow:auto;display:flex;flex-direction:column;gap:12px}
#nueva{background:var(--hoja);text-align:left}
#lista{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:minmax(0,1fr);gap:2px}#lista li{display:flex;border-radius:8px}#lista li.ahora{background:var(--hoja)}
#lista button{border:0}#lista .abre{flex:1;min-width:0;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:8px 10px}#lista .quita{color:var(--gris);padding:8px 12px}
main{display:flex;flex-direction:column;min-width:0;height:100dvh}#menu{display:none}
#hilo{flex:1;overflow:auto;padding:28px 20px}#hilo>*{max-width:720px;margin:0 auto 22px}
.yo{background:var(--hoja);border:1px solid var(--raya);border-radius:12px;padding:10px 14px;white-space:pre-wrap;overflow-wrap:anywhere}
.el p{margin:0 0 4px;white-space:pre-wrap;overflow-wrap:anywhere}.el pre{background:var(--hoja);border:1px solid var(--raya);border-radius:8px;padding:12px;overflow:auto;font-size:14px}
.pie{display:flex;gap:8px;margin-top:8px}.pie button{font-size:14px;padding:4px 12px;min-height:34px;color:var(--gris)}
.vacio{color:var(--gris);padding-top:18vh;text-align:center}.mal{border-left:3px solid #a33;padding:4px 14px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
form{border-top:1px solid var(--raya);padding:14px 20px;display:flex;gap:10px;align-items:flex-end;justify-content:center}
textarea{flex:1;max-width:620px;font:inherit;color:inherit;border:1px solid var(--raya);border-radius:10px;padding:10px 12px;resize:none;max-height:180px;background:var(--hoja)}
#envia{background:var(--verde);border-color:var(--verde);color:#fff;min-height:46px}#envia:disabled{opacity:.5}
:focus-visible{outline:2px solid var(--verde);outline-offset:2px}
@media(max-width:700px){body{grid-template-columns:1fr}#menu{display:block;margin:10px 16px 0;align-self:flex-start}aside{display:none}body.ve aside{display:flex;position:fixed;inset:0;background:var(--papel);z-index:20}#hilo{padding:18px 16px}form{padding:10px 16px}}
</style></head><body>
<aside><button id="nueva">Nueva conversación</button><ul id="lista"></ul></aside>
<main><button id="menu">Conversaciones</button><div id="hilo"></div>
<form id="f"><textarea id="t" rows="1" placeholder="Escribe un mensaje" aria-label="Mensaje"></textarea><button id="envia">Enviar</button></form></main>
<script>
const $=s=>document.getElementById(s),el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
let conv=null,escribiendo=false;
const baja=()=>{$('hilo').scrollTop=$('hilo').scrollHeight};
async function lista(){const L=await(await fetch('/api/c')).json();$('lista').replaceChildren(...L.map(x=>{const li=el('li',x.id===conv?'ahora':''),a=el('button','abre',x.titulo),q=el('button','quita','×');
  a.title=x.titulo;a.onclick=()=>abre(x.id);q.title='Borrar';q.setAttribute('aria-label','Borrar '+x.titulo);q.onclick=async()=>{if(!confirm('¿Borrar «'+x.titulo+'»?'))return;await fetch('/api/c/'+x.id,{method:'DELETE'});if(conv===x.id)nueva();else lista()};li.append(a,q);return li}))}
function pinta(div,texto){div.replaceChildren(...texto.split(/```(?:\w*\n)?/).map((x,i)=>i%2?el('pre','',x.replace(/\n$/,'')):el('p','',x.replace(/^\n+|\n+$/g,''))).filter(e=>e.textContent))}
function suyo(texto){const d=el('div','el'),c=el('div');pinta(c,texto);d.append(c);d.cuerpo=c;return d}
function pie(d,texto){document.querySelectorAll('.otra').forEach(e=>e.remove());const p=el('div','pie'),c=el('button','','Copiar'),o=el('button','otra','Otra respuesta');c.type=o.type='button';
  c.onclick=async()=>{await navigator.clipboard.writeText(texto);c.textContent='Copiado';setTimeout(()=>c.textContent='Copiar',1500)};o.onclick=()=>{d.remove();contesta('/api/c/'+conv+'/otra',{})};p.append(c,o);d.append(p)}
async function abre(id){if(escribiendo)return;conv=id;document.body.classList.remove('ve');const M=await(await fetch('/api/c/'+id)).json();$('hilo').replaceChildren();
  for(const m of M){if(m.quien==='user')$('hilo').append(el('div','yo',m.texto));else{const d=suyo(m.texto);$('hilo').append(d);pie(d,m.texto)}}
  if(M.length&&M[M.length-1].quien==='user')falla('Este mensaje se quedó sin respuesta.');baja();lista()}
function nueva(){if(escribiendo)return;conv=null;document.body.classList.remove('ve');$('hilo').replaceChildren(el('div','vacio','Escribe abajo para empezar.'));lista();$('t').focus()}
function falla(t){const m=el('div','mal');m.append(el('span','',t));const b=el('button','','Reintentar');b.type='button';b.onclick=()=>{m.remove();contesta('/api/c/'+conv+'/otra',{})};m.append(b);$('hilo').append(m);baja()}
async function contesta(url,cuerpo){escribiendo=true;$('envia').disabled=true;const d=suyo('Escribiendo…');$('hilo').append(d);baja();let todo='';
  try{const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(cuerpo)});
    if(!r.ok){const e=await r.json();if(e.conv)conv=e.conv;throw new Error(e.error)}
    conv=+r.headers.get('X-Conversacion');const lee=r.body.getReader(),de=new TextDecoder();
    for(;;){const{done,value}=await lee.read();if(done)break;todo+=de.decode(value,{stream:true});const abajo=$('hilo').scrollHeight-$('hilo').scrollTop-$('hilo').clientHeight<80;pinta(d.cuerpo,todo);if(abajo)baja()}
    pie(d,todo);if($('hilo').scrollHeight-$('hilo').scrollTop-$('hilo').clientHeight<140)baja()}
  catch(e){if(todo)pie(d,todo);else{d.remove();falla(e.message.includes('modelo')?e.message:'Se ha cortado la conexión con el programa.')}}
  escribiendo=false;$('envia').disabled=false;lista()}
$('f').onsubmit=e=>{e.preventDefault();const t=$('t').value.trim();if(!t||escribiendo)return;$('t').value='';alto();document.querySelectorAll('.vacio,.mal').forEach(x=>x.remove());$('hilo').append(el('div','yo',t));contesta(conv?'/api/c/'+conv+'/m':'/api/c',{texto:t})};
const alto=()=>{$('t').style.height='auto';$('t').style.height=$('t').scrollHeight+2+'px'};$('t').oninput=alto;
$('t').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('f').requestSubmit()}};
$('nueva').onclick=nueva;$('menu').onclick=()=>document.body.classList.toggle('ve');nueva();
</script></body></html>'''


if __name__ == '__main__':
    bd().close()
    print('Chat en http://127.0.0.1:8000')
    http.server.ThreadingHTTPServer(('0.0.0.0', 8000), Web).serve_forever()
