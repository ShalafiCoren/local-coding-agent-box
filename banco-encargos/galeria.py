# -*- coding: utf-8 -*-
r"""Galeria: lo que se ve de cada programa de una version, para juzgarlo a ojo.

    python -P galeria.py --de nuevov2                    # los nueve encargos
    python -P galeria.py --de nuevov2 semana informe     # solo esos
    ->  CAJA_DATOS\bancos\galeria\<de>\galeria.html

Las pruebas ocultas dicen si un programa hace lo pedido, no si esta bien hecho, y la calidad visual la tiene que
juzgar una persona. Esto pasa la prueba oculta de cada encargo sobre la carpeta de una
medida guardada, con VARA_CAPTURAS: una captura despues de cada comprobacion. El HTML pone las capturas en orden, con
el resultado de cada comprobacion, y tres casillas por programa para quien lo juzga. La nota NO cambia: es la del banco.

Los programas de terminal (fotos, duplicados) no tienen pagina: salen solo con sus comprobaciones y su dato.
Se lanza desde una consola normal, no de administrador, porque las cajas de wslc son por usuario. Necesita Pillow.
"""
import glob
import hashlib
import html
import io
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import banco                                                            # noqa: E402

GALERIA = os.path.join(banco.ajustes.BANCOS, 'galeria')
ANCHO = 900                                                             # ancho de las capturas guardadas


def carpeta_de(de, encargo):
    """La medida mas reciente de esa version y ese encargo. La que el banco tiene en marcha no cuenta."""
    try:
        viva = json.load(io.open(banco.EN_MARCHA, encoding='utf-8')).get('carpeta')
    except (OSError, ValueError):
        viva = None
    cs = sorted(c for c in glob.glob(os.path.join(banco.SALE, '%s-%s-*' % (de, encargo))) if os.path.isdir(c) and c != viva)
    return cs[-1] if cs else None


def pasa(carpeta, encargo, crudas):
    """La vara de ese encargo sobre la carpeta, con una captura por comprobacion en `crudas`. Devuelve (casos, cola)."""
    shutil.rmtree(crudas, ignore_errors=True); os.makedirs(crudas)
    p = subprocess.run([banco.WSLC, 'run', '--rm', '-v', carpeta + ':/ref:ro', '-v', os.path.join(AQUI, 'varas') + ':/vara:ro',
                        '-v', crudas + ':/capturas', '-e', 'VARA_CAPTURAS=/capturas', '-e', 'PYTHONUSERBASE=/work/.py',
                        banco.IMAGEN, 'sh', '-c', 'cp -r /ref/. /work/ && timeout 900 python3 /vara/vara_%s.py' % encargo],
                       capture_output=True, creationflags=banco.NOWIN)
    s = p.stdout.decode('utf-8', 'replace')
    if 'RESULTADO ' not in s:
        return None, (s + p.stderr.decode('utf-8', 'replace'))[-400:]
    return json.loads(s.split('RESULTADO ')[-1].splitlines()[0])['casos'], ''


def fotos(crudas, destino):
    """Las capturas en JPEG de ANCHO px. Si una se ve igual que la anterior, no se guarda otra vez: {n: (fichero, igual_a)}."""
    shutil.rmtree(destino, ignore_errors=True); os.makedirs(destino)
    out, antes = {}, None
    for f in sorted(os.listdir(crudas)):
        n = int(f.split('-')[0])
        im = Image.open(os.path.join(crudas, f)).convert('RGB')
        h = hashlib.sha256(im.resize((96, 64)).tobytes()).hexdigest()
        if antes and h == antes[1]:
            out[n] = (antes[0], True); continue
        if im.width > ANCHO:
            im = im.resize((ANCHO, round(im.height * ANCHO / im.width)), Image.Resampling.LANCZOS)
        nombre = '%02d.jpg' % n; im.save(os.path.join(destino, nombre), quality=78)
        out[n] = (nombre, False); antes = (nombre, h)
    return out


CSS = """
:root{--fondo:#f3f4f6;--tinta:#1d2430;--gris:#5f6b78;--raya:#d9dde3;--ok:#2f7d4f;--mal:#b3261e;--marca:#2d5fa8}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,sans-serif;color:var(--tinta);background:var(--fondo)}
header,section,footer{max-width:1200px;margin:0 auto;padding:0 20px}h1{font-size:1.5rem;margin:28px 0 6px}
header p{color:var(--gris);margin:0 0 6px;max-width:75ch}section{margin-top:30px;padding-top:20px;border-top:1px solid var(--raya)}
h2{font-size:1.2rem;margin:0}.nota{font-family:ui-monospace,Consolas,monospace;font-size:1rem;margin-left:10px}
.cab{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 14px}blockquote{margin:8px 0 12px;color:var(--gris);max-width:85ch}
.juicio{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:14px}
.juicio label{border:1px solid var(--raya);background:#fff;border-radius:6px;padding:7px 12px;cursor:pointer}
.juicio input{margin-right:6px}.juicio label:has(input:checked){border-color:var(--marca);box-shadow:inset 0 0 0 1px var(--marca)}
textarea{width:min(100%,560px);font:inherit;padding:7px 9px;border:1px solid var(--raya);border-radius:6px;min-height:38px}
.tira{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px;align-items:start}
figure{margin:0;background:#fff;border:1px solid var(--raya);border-radius:8px;overflow:hidden}
figure img{display:block;width:100%;height:210px;object-fit:cover;object-position:top;cursor:zoom-in;border-bottom:1px solid var(--raya)}
figcaption{padding:8px 10px;font-size:.85rem}.n{font-family:ui-monospace,Consolas,monospace;color:var(--gris)}
.ok{color:var(--ok);font-weight:600}.mal{color:var(--mal);font-weight:600}.dato{display:block;color:var(--gris);overflow-wrap:anywhere;margin-top:3px}
.igual{display:block;color:var(--gris);font-size:.8rem;margin-top:3px}
.texto figure{grid-column:1/-1}footer{margin:36px auto 60px;display:flex;gap:10px;flex-wrap:wrap}
button{font:inherit;padding:9px 16px;border-radius:6px;border:1px solid var(--marca);background:var(--marca);color:#fff;cursor:pointer}
button.otro{background:#fff;color:var(--marca)}#grande{position:fixed;inset:0;background:#000c;display:none;align-items:center;justify-content:center;padding:20px}
#grande img{max-width:100%;max-height:100%}#grande.si{display:flex}
@media(max-width:600px){header,section,footer{padding:0 12px}.tira{grid-template-columns:1fr}}
"""

JS = """
const datos=JSON.parse(document.getElementById('base').textContent);
function junta(){return datos.map(d=>{const s=document.getElementById('p-'+d.encargo);const j=s.querySelector('input:checked');return Object.assign({},d,{juicio:j?j.value:null,comentario:s.querySelector('textarea').value.trim()})})}
document.getElementById('copia').onclick=async()=>{const t=JSON.stringify(junta(),null,1);try{await navigator.clipboard.writeText(t);document.getElementById('copia').textContent='Copiado'}catch(e){prompt('Copia esto:',t)}};
document.getElementById('baja').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(junta(),null,1)],{type:'application/json'}));a.download='juicio-galeria.json';a.click()};
const g=document.getElementById('grande');document.querySelectorAll('figure img').forEach(i=>i.onclick=()=>{g.firstChild.src=i.src;g.classList.add('si')});g.onclick=()=>g.classList.remove('si');
"""


def pagina(de, filas):
    e = html.escape
    base = [{'encargo': f['encargo'], 'carpeta': os.path.basename(f['carpeta'] or ''), 'nota': f['nota']} for f in filas]
    p = ['<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         '<title>Galería del agente local, %s</title><style>%s</style></head><body>' % (e(de), CSS),
         '<header><h1>Lo que ha hecho el agente local, versión %s</h1>' % e(de),
         '<p>Cada programa pasa su prueba oculta, y después de cada comprobación queda una captura. La nota es la del banco. '
         'Las capturas son para que juzgues cómo se ve, que eso no lo mide ninguna prueba. Pulsa una captura para verla grande.</p>',
         '<p>Al acabar, «Copiar lo marcado» o «Descargar JSON».</p></header>']
    for f in filas:
        cab = '<div class="cab"><h2>%s</h2><span class="nota">%s</span></div>' % (e(f['encargo'].capitalize()), e(f['nota']))
        p.append('<section id="p-%s"%s>%s<blockquote>%s</blockquote>' % (e(f['encargo']), '' if f['fotos'] else ' class="texto"', cab, e(f['pedido'])))
        p.append('<div class="juicio">' + ''.join('<label><input type="radio" name="j-%s" value="%s">%s</label>' % (e(f['encargo']), v, t)
                 for v, t in (('vale', 'Vale'), ('falta', 'Le falta algo'), ('no vale', 'No vale'))) + '<textarea placeholder="Qué le falta o qué está mal (opcional)"></textarea></div>')
        if f['error']:
            p.append('<p class="mal">La prueba no llegó al final: %s</p>' % e(f['error']))
        p.append('<div class="tira">')
        for i, c in enumerate(f['casos'] or [], 1):
            ft = f['fotos'].get(i)
            # una vista igual a la anterior no se repite: la tarjeta queda solo con su texto
            arriba = '<img loading="lazy" alt="" src="%s/%s">' % (e(f['encargo']), e(ft[0])) if ft and not ft[1] else ''
            dato = (c.get('dato') or '').strip(); dato = '' if dato in ('[]', '()', '{}', 'None') else dato
            p.append('<figure>%s<figcaption><span class="n">%02d</span> <span class="%s">%s</span> %s<span class="dato">%s</span>%s</figcaption></figure>'
                     % (arriba, i, 'ok' if c['ok'] else 'mal', 'OK' if c['ok'] else 'FALLA', e(c['que']), e(dato), '<span class="igual">la pantalla no cambia</span>' if ft and ft[1] else ''))
        p.append('</div></section>')
    p.append('<footer><button id="copia">Copiar lo marcado</button><button id="baja" class="otro">Descargar JSON</button></footer>')
    p.append('<div id="grande"><img alt=""></div><script type="application/json" id="base">%s</script><script>%s</script></body></html>'
             % (json.dumps(base, ensure_ascii=False).replace('</', '<\\/'), JS))
    return ''.join(p)


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    a = sys.argv[1:]
    if '--de' not in a:
        sys.exit(__doc__)
    i = a.index('--de'); de = a[i + 1]; pedidos = [x for x in a[:i] + a[i + 2:]] or banco.EXAMEN + banco.TODOS
    sale = os.path.join(GALERIA, de); os.makedirs(sale, exist_ok=True); filas = []
    for enc in pedidos:
        c = carpeta_de(de, enc)
        pedido = io.open(os.path.join(AQUI, 'encargos', enc + '.md'), encoding='utf-8').read().strip()
        if not c:
            print('%-10s sin medida de %s' % (enc, de), flush=True); continue
        crudas = os.path.join(sale, '_crudas', enc)
        casos, error = pasa(c, enc, crudas)
        fs = fotos(crudas, os.path.join(sale, enc)) if casos else {}
        bien = sum(x['peso'] for x in casos or [] if x['ok']); total = sum(x['peso'] for x in casos or [])
        fila = {'encargo': enc, 'carpeta': c, 'pedido': pedido, 'casos': casos, 'fotos': fs, 'error': error, 'nota': '%d de %d' % (bien, total) if casos else 'sin nota'}
        # Cada encargo se guarda aparte, y el HTML junta todos los que haya. Pasar solo «repo» ya no borra los demas.
        os.makedirs(os.path.join(sale, enc), exist_ok=True)
        json.dump(fila, io.open(os.path.join(sale, enc, 'fila.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        print('%-10s %-10s %d capturas (%d distintas)  %s' % (enc, fila['nota'], len(fs), sum(1 for x in fs.values() if not x[1]), os.path.basename(c)), flush=True)
    shutil.rmtree(os.path.join(sale, '_crudas'), ignore_errors=True)
    for enc in banco.EXAMEN + banco.TODOS:
        f = os.path.join(sale, enc, 'fila.json')
        if os.path.exists(f):
            fila = json.load(io.open(f, encoding='utf-8')); fila['fotos'] = {int(k): v for k, v in fila['fotos'].items()}; filas.append(fila)
    io.open(os.path.join(sale, 'galeria.html'), 'w', encoding='utf-8').write(pagina(de, filas))
    print('file:///' + os.path.join(sale, 'galeria.html').replace('\\', '/'))


if __name__ == '__main__':
    main()
