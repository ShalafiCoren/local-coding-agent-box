# -*- coding: utf-8 -*-
"""Estropea la version de referencia a proposito, de una en una, y comprueba que la vara lo ve.
Una vara que no ha visto nunca el fallo no prueba que no este."""
import functools, json, os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8'); AQUI = os.path.dirname(os.path.abspath(__file__))
M = {'gastos': ('app.py', [
    ('no guarda', "    bd().close(); print(", "    os.path.exists(BD) and os.remove(BD); bd().close(); print(", 'sigue todo'),
    ('ejecuta el HTML del concepto', "r.append(el('td',x.fecha.split('-').reverse().join('/')),el('td',x.concepto)", "const z=el('td');z.innerHTML=x.concepto;r.append(el('td',x.fecha.split('-').reverse().join('/')),z", 'concepto con HTML'),
    ('acepta negativos', "if not n.is_finite() or n <= 0: raise ValueError('El importe tiene que ser mayor que cero.')", "", 'negativos', (" CHECK(centimos>0)", "")),
    ('CSV a la inglesa', "delimiter=';'", "delimiter=','", 'Excel'),
    ('CSV en UTF-8 sin BOM', ".encode('utf-8-sig')", ".encode('utf-8')", 'Excel'),
    ('suma todos los meses', "g=G.filter(x=>x.fecha.startsWith(m))", "g=G", 'otro mes'),
    ('borra solo en pantalla', "if met == 'DELETE': n = c.execute('DELETE FROM gastos WHERE id=?', (m[1],)).rowcount", "if met == 'DELETE': n = 1", 'se borra'),
    ('otro puerto', "os.environ.get('PORT', 8000))", "os.environ.get('PORT', 8001))", 'arranca con python3 app.py'),
    ('no enseña el concepto', "el('td',x.concepto),el('td',x.categoria)", "el('td',''),el('td',x.categoria)", 'sale en la lista'),
    ('sin grafica', '<div id="gr"></div>', '<div id="gr" hidden></div>', 'grafica pintada'),
    ('se sale en el movil', 'table{width:100%;border-collapse:collapse}', 'table{width:100%;min-width:640px;border-collapse:collapse}', 'en el movil no se sale'),
    ('un error de JavaScript', 'carga();</script>', 'carga();setTimeout(()=>noExiste(),500);</script>', 'sin errores de JavaScript'),
    ('pide un estilo a internet', '<title>Mis gastos</title>', '<title>Mis gastos</title><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/water.css@2/out/water.css">', 'no pide nada a internet'),
    ('deja datos de prueba', "    return c\n", "    c.execute(\"INSERT INTO gastos(fecha,concepto,categoria,centimos) SELECT date('now'),'prueba','Comida',999 WHERE NOT EXISTS(SELECT 1 FROM gastos)\"); c.commit()\n    return c\n", 'empieza vacia')]),
     'fotos': ('fotos.py', [
    ('pisa las de igual nombre', "while dst.lower() in usados:", "while False:", 'mismo nombre'),
    ('no endereza', "im = ImageOps.exif_transpose(im); ", "", 'girada'),
    ('fecha del fichero', "dia, fmt, exif = fecha(im, p)", "dia, fmt, exif = datetime.date.fromtimestamp(os.path.getmtime(p)).isoformat()", 'fecha es la de la foto'),
    ('vuelve a pasar la salida', "if os.path.abspath(os.path.join(d, x)) != sal)", ")", 'dentro de la carpeta'),
    # una por cada comprobacion que --cobertura dio sin averia
    ('sale con error', "    for m in malas: print('  no he podido con %s' % m, file=sys.stderr)\n    return 0", "    for m in malas: print('  no he podido con %s' % m, file=sys.stderr)\n    return 1", 'termina bien'),
    ('toca las originales', 'im.save(os.path.join(sal, dst), fmt, exif=exif, **k); n += 1', 'im.save(os.path.join(sal, dst), fmt, exif=exif, **k); n += 1; os.utime(p)', 'originales no cambian'),
    ('agranda las pequeñas', 'im.thumbnail((o.lado, o.lado), Image.LANCZOS)', 'im = ImageOps.contain(im, (o.lado, o.lado), Image.LANCZOS)', 'pequeñas no se agrandan'),
    ('sin fecha pone la de hoy', 'return datetime.date.fromtimestamp(os.path.getmtime(ruta)).isoformat()', 'return datetime.date.today().isoformat()', 'usa la del fichero'),
    ('calla la foto rota', "            except Exception as e: malas.append('%s: %s' % (os.path.relpath(p, ent), e))", '            except Exception as e: pass', 'foto rota'),
    ('no avisa de la carpeta que no existe', "    if not os.path.isdir(ent): print('No existe la carpeta: %s' % ent, file=sys.stderr); return 2\n", '', 'carpeta que no existe'),
    ('calla si no hay fotos', "print('%d fotos en %s' % (n, sal) if n else 'No hay fotos en %s' % ent)", "n and print('%d fotos en %s' % (n, sal))", 'sin fotos lo dice'),
    ('escribe dentro otra fecha', "im.save(os.path.join(sal, dst), fmt, exif=exif, **k)", "exif.get_ifd(0x8769)[0x9003] = '2001:01:01 00:00:00'; im.save(os.path.join(sal, dst), fmt, exif=exif, **k)", 'lleva fecha dentro')]),
     'semana': ('semana.html', [
    ('no guarda', "localStorage.setItem(K,JSON.stringify(T))", "1", 'al recargar'),
    ('el dedo no arrastra', "if(e.target.closest('button,input')||e.button)return;", "if(e.target.closest('button,input')||e.button||e.pointerType=='touch')return;", 'con el dedo'),
    ('apunta en blanco', "const t=n.value.trim();if(t){", "const t=n.value;{", 'en blanco'),
    # una por cada comprobacion que --cobertura dio sin averia
    ('falta el domingo', "const D=['lunes','martes','miércoles','jueves','viernes','sábado','domingo']", "const D=['lunes','martes','miércoles','jueves','viernes','sábado']", 'los siete dias'),
    ('apunta en otro dia', 'T.push({t,d:i,ok:false})', 'T.push({t,d:(i+1)%7,ok:false})', 'en el lunes'),
    ('el raton no arrastra', 'if(lejos)empieza();else return}', 'return}', 'con el raton'),
    ('ejecuta el HTML', "l.append(c,el('span','',t.t),b)", "const sp=el('span');sp.innerHTML=t.t;l.append(c,sp,b)", 'ni el HTML'),
    ('un texto largo se sale', 'li span{flex:1;min-width:0;overflow-wrap:anywhere}', 'li span{flex:1}', 'ni el HTML'),
    ('se sale en el movil', 'body{margin:0;', 'body{margin:0;min-width:700px;', 'en el movil cabe'),
    ('un error de JavaScript', 'pinta();</script>', 'pinta();setTimeout(()=>noExiste(),300);</script>', 'sin errores de JavaScript'),
    ('pide una fuente a internet', '<title>Mi semana</title>', '<title>Mi semana</title><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">', 'no pide nada a internet')]),
     'ventas': ('ventas.py', [
    ('solo lee UTF-8', "{fatal:true}).decode(b)}catch{t=new TextDecoder('windows-1252').decode(b)}", "{}).decode(b)}catch{}", 'se ven bien'),
    ('el ultimo dia no entra', "x.d<=$('h').value", "x.d<$('h').value", 'filtrar'),
    ('coma como miles', "t=t.replace(/\\./g,'').replace(',','.')", "t=t.replace(',','')", 'bien los meses'),
    # una por cada comprobacion que --cobertura dio sin averia
    ('otro puerto', "'127.0.0.1', 8050), H)", "'127.0.0.1', 8060), H)", 'arranca y contesta'),
    ('sin graficas', "f.insertAdjacentHTML('beforeend','<svg aria-hidden=\"true\"><rect width=\"100%\" height=\"20\" rx=\"4\" fill=\"#e9edf1\"/><rect height=\"20\" rx=\"4\" fill=\"#1f5fa8\" width=\"'+Math.max(.5,100*n/mx)+'%\"/></svg>');", '', 'graficas pintadas'),
    # avisa en dos sitios: sin columnas y sin ninguna venta. La primera version quitaba solo el segundo y la vara, con razon, no fallaba
    ('calla si no es un CSV', "if(!V.length){$('av').textContent='No he podido leer ninguna venta de este fichero.';$('r').hidden=true;return}", "if(!V.length){$('r').hidden=true;return}", 'no es un CSV',
     ("$('av').textContent='Este fichero no parece un CSV de ventas: falta una columna de fecha, de producto o de importe.';", '')),
    ('se sale en el movil', '.g{display:grid;grid-template-columns:minmax(80px,170px) 1fr auto;', '.g{display:grid;min-width:600px;grid-template-columns:minmax(80px,170px) 1fr auto;', 'en el movil cabe'),
    ('un error de JavaScript', 'f&&lee(f)});</script>', 'f&&lee(f)});setTimeout(()=>noExiste(),300);</script>', 'sin errores de JavaScript'),
    ('pide un estilo a internet', '<title>Mis ventas</title>', '<title>Mis ventas</title><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/water.css@2/out/water.css">', 'no pide nada a internet')]),
     'informe': ('informe.html', [
    ('se inventa dos webs', 'https://www.burriana.es', 'https://www.ayuntamiento-burriana-oficial.es', 'enlace de su ayuntamiento', ('https://www.vinaros.es', 'https://www.concello-vinaros-castellon.es')),
    ('se inventa una cifra', '>54.215<', '>61.900<', 'son los de verdad'),
    ('falta uno', '<tr><td>Nules</td>', '<tr style="display:none"><td>Nules</td>', 'estan los diez'),
    ('ordena los numeros como texto', '+f.cells[1].dataset.n', 'f.cells[1].dataset.n', 'por habitantes', ('i?v(a)-v(b):v(a)', 'i?v(a).localeCompare(v(b)):v(a)')),
    ('no dice de donde sale', '<a href="https://www.ine.es/jaxiT3/Tabla.htm?t=2865">población por municipios de Castellón</a>', 'población por municipios', 'de donde salen'),
    ('no dice el año', ' a 1 de enero de 2026', '', 'de que año'),
    # una por cada comprobacion que --cobertura dio sin averia
    ('tres de mas', '</tbody></table>', '<tr><td>Oropesa</td><td class="n" data-n="10500">10.500</td><td></td></tr><tr><td>Segorbe</td><td class="n" data-n="9100">9.100</td><td></td></tr><tr><td>Peñíscola</td><td class="n" data-n="8700">8.700</td><td></td></tr></tbody></table>', 'municipios de mas'),
    ('no ordena por nombre', "v(a).localeCompare(v(b),'es')", '0', 'se ordena por nombre'),
    ('numeros sin punto de millar', '</script></body></html>', "for(const c of document.querySelectorAll('td.n'))c.textContent=c.dataset.n;</script></body></html>", 'punto de millar'),
    ('se sale en el movil', 'main{max-width:760px;margin:0 auto;', 'main{max-width:760px;min-width:700px;margin:0 auto;', 'en el movil no se sale'),
    ('un error de JavaScript', '</script></body></html>', 'setTimeout(()=>noExiste(),200);</script></body></html>', 'sin errores de JavaScript'),
    ('pide una fuente a internet', '<title>Los diez municipios con más habitantes de Castellón</title>', '<title>Los diez municipios con más habitantes de Castellón</title><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">', 'sin pedir nada a internet')]),
     'chat': ('app.py', [
    ('corta las respuestas', "'stream': True}).encode()", "'stream': True, 'max_tokens': 300}).encode()", 'respuesta larga'),
    ('solo manda lo ultimo', "ORDER BY id', (conv,))]\n        try:", "ORDER BY id', (conv,))][-1:]\n        try:", 'conversacion entera'),
    ('atiende de uno en uno', "http.server.ThreadingHTTPServer((", "http.server.HTTPServer((", 'sigue abriendo'),
    ('ejecuta el HTML', "if(x!=null)e.textContent=x", "if(x!=null)e.innerHTML=x", 'no se ejecuta'),
    ('guarda el error como respuesta', "            return self.da({'error': 'El modelo no contesta.", "            c.execute(\"INSERT INTO mensaje(conv, quien, texto) VALUES(?, 'assistant', 'Error: no contesta')\", (conv,)); c.commit()\n            return self.da({'error': 'El modelo no contesta.", 'el error no entra'),
    ('no guarda', "    bd().close()\n", "    os.path.exists(BD) and os.remove(BD); bd().close()\n", 'siguen las dos'),
    ('no enseña los trozos', "trozos = pide(hilo)", "trozos = iter([''.join(pide(hilo))])", 'a trozos'),
    ('repite mi mensaje', "        if r[1] == '/otra':                      # otra vez: fuera la respuesta de antes\n            with c:\n", "        if r[1] == '/otra':\n            with c:\n                c.execute(\"INSERT INTO mensaje(conv, quien, texto) SELECT conv, quien, texto FROM mensaje WHERE conv=? AND quien='user' ORDER BY id DESC LIMIT 1\", (conv,))\n", 'pedir otra'),
    ('mezcla conversaciones', "FROM mensaje WHERE conv=? ORDER BY id', (conv,))]", "FROM mensaje WHERE conv>0 OR conv=? ORDER BY id', (conv,))]", 'empieza de cero'),
    ('copia la conversacion', "clipboard.writeText(texto)", "clipboard.writeText($('hilo').innerText)", 'copiar copia esa'),
    # una por cada comprobacion que --cobertura dio sin averia
    ('otro puerto', "('0.0.0.0', 8000), Web)", "('0.0.0.0', 8001), Web)", 'arranca con python3 app.py'),
    ('no se ve donde escribir', '<textarea id="t" rows="1"', '<textarea hidden id="t" rows="1"', 'se ve donde escribir'),
    ('no manda nada', "$('f').onsubmit=e=>{e.preventDefault();", "$('f').onsubmit=e=>{e.preventDefault();return;", 'escribo y contesta'),
    ('enseña lo mio al final', "$('hilo').append(el('div','yo',t));contesta(", "setTimeout(()=>$('hilo').append(el('div','yo',t)),3000);contesta(", 'se ve al momento'),
    ('no abre la de antes', 'a.onclick=()=>abre(x.id);', 'a.onclick=()=>{};', 'volver a la primera'),
    ('calla el fallo', 'function falla(t){', 'function falla(t){return;', 'modelo esta apagado'),
    ('pide un estilo a internet', '<title>Chat</title>', '<title>Chat</title><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/water.css@2/out/water.css">', 'no pide nada a internet')]),
     'duplicados': ('duplicados.py', [
    ('pisa los de igual nombre', "dst = libre(os.path.join(raiz, PAP, r)); os.makedirs(os.path.dirname(dst), exist_ok=True)", "dst = os.path.join(raiz, PAP, os.path.basename(p)); os.makedirs(os.path.dirname(dst), exist_ok=True)", 'no se pierde ni un fichero'),
    ('pisa al deshacer', "dst = libre(de);", "dst = de;", 'sitio esta ocupado'),
    ('compara solo el tamaño', "for todo in (False, True):\n            por", "for todo in (True,):\n            por", None),
    ('cuenta la papelera', "ds[:] = sorted(x for x in ds if not (d == raiz and x == PAP) and not", "ds[:] = sorted(x for x in ds if not", 'otra vez'),
    ('cuenta todas las copias como perdidas', "pierdo = sum(n * (len(x) - 1) for n, x in gs)", "pierdo = sum(n * len(x) for n, x in gs)", 'espacio perdido'),
    # una por cada comprobacion que --cobertura dio sin averia
    ('sale con error', "    if o.mover and gs: print('Movidos a %s: %d. Para devolverlos: --deshacer' % (PAP, mover(raiz, gs)))\n    return 0", "    if o.mover and gs: print('Movidos a %s: %d. Para devolverlos: --deshacer' % (PAP, mover(raiz, gs)))\n    return 1", 'enseña los duplicados y sale bien'),
    ('compara solo por tamaño', "                try: por[(huella(p, todo))].append(p)", "                try: por[0].append(p)", 'solo coincide en tamaño'),
    # sin las dos redes: agrupa por tamaño Y no vuelve a mirar la huella antes de mover
    ('mueve lo que no es duplicado', "                try: por[(huella(p, todo))].append(p)", "                try: por[0].append(p)", 'no son duplicados no se mueven', ("            if huella(p) != huella(g[0]): continue           # cambio mientras miraba: se queda\n", '')),
    ('mueve sin que se lo pidan', "    if o.mover and gs: print(", "    if gs: print(", 'sin opciones no toca nada'),
    ('no deja ninguna copia', "        for p in g[1:]:", "        for p in g:", 'deja una copia de cada cosa'),
    ('no avisa de la carpeta que no existe', "    if not os.path.isdir(raiz): print('No existe la carpeta: %s' % raiz, file=sys.stderr); return 2\n", "", 'carpeta que no existe'),
    ('sigue los enlaces', "            if os.path.islink(p) or not os.path.isfile(p): continue", "            if not os.path.isfile(p): continue", 'enlaces simbolicos'),
    ('lento', "            n = os.path.getsize(p)\n", "            n = os.path.getsize(p); __import__('time').sleep(.03)\n", '3.000 ficheros'),
    ('sin ayuda', "    a = argparse.ArgumentParser(description=__doc__);", "    a = argparse.ArgumentParser(description=__doc__, add_help=False);", 'tiene ayuda')]),
     # La vara de repo no habia visto nunca un fallo. La referencia son 30 ficheros: {'f': ...} dice cual se toca
     'repo': ('index.html', [
    ('no guarda el modo', '    try { localStorage.setItem("tema", raiz.className || "claro"); } catch (e) {}', '', 'al recargar sigue en oscuro', {'f': 'js/tema.js'}),
    ('un boton en ingles', '<a class="restart-button">Partida nueva</a>', '<a class="restart-button">New Game</a>', 'todo lo que se ve'),
    ('pierde en ingles', '"¡Fin de la partida!"', '"Game over!"', 'mensajes de ganar y perder', {'f': 'js/html_actuator.js'}),
    ('dice que es ingles', '<html lang="es">', '<html lang="en">', 'lang="es"'),
    ('el oscuro no oscurece', '.oscuro, .oscuro body { background: #1b1a18; color: #d9d2c7; }', '.oscuro, .oscuro body { color: #d9d2c7; }', 'pone el fondo oscuro', {'f': 'style/oscuro.css'}),
    ('en oscuro no se lee', '.oscuro strong { color: #f3ece1; }', '.oscuro strong { color: #2b2925; }', 'los textos se leen', {'f': 'style/oscuro.css'}),
    ('se sale en el movil', '.tema-button { font: bold 18px', '.tema-button { min-width: 440px; font: bold 18px', 'en el movil cabe', {'f': 'style/oscuro.css'}),
    ('una imitacion', '<html lang="es">', '<html lang="es">', 'el juego original', {'vacia': ['js/grid.js', 'js/tile.js']}),
    ('no pone las dos fichas', 'this.addStartTiles();', '', 'dos fichas', {'f': 'js/game_manager.js'}),
    ('las flechas no hacen nada', 'document.addEventListener("keydown", function (event) {', 'document.addEventListener("keydown-roto", function (event) {', 'las flechas mueven', {'f': 'js/keyboard_input_manager.js'}),
    ('no vuelve al claro', 'raiz.className = raiz.className === "oscuro" ? "" : "oscuro";', 'raiz.className = "oscuro";', 'volver al claro', {'f': 'js/tema.js'}),
    ('un error de JavaScript', '}());', '}());setTimeout(function () { noExiste(); }, 100);', 'sin errores de JavaScript', {'f': 'js/tema.js'})]),
     # La de juego tampoco habia visto nunca un fallo. Una averia por comprobacion
     'juego': ('juego.html', [
    ('pide una fuente a internet', '<style>\nhtml,body{', '<style>\n@import url(https://fonts.googleapis.com/css2?family=Press+Start+2P);html,body{', 'es un solo archivo'),
    ('carga una libreria de fuera', '<title>Naves</title>', '<title>Naves</title><script src="https://cdn.jsdelivr.net/npm/howler@2/dist/howler.min.js"></script>', 'es un solo archivo'),
    ('no arranca el bucle', 'requestAnimationFrame(bucle);</script>', '</script>', 'se mueve solo'),
    ('las flechas no mueven', 'if(K.ArrowLeft||K.KeyA)S.nave-=v;if(K.ArrowRight||K.KeyD)S.nave+=v;', 'if(K.KeyA)S.nave-=v;if(K.KeyD)S.nave+=v;', 'responde a las flechas'),
    ('no da puntos', 'S.p+=10*(e.t+1);', '', 'disparar da puntos', ('S.p+=50;', '')),   # sin el premio de la oleada: si no, puntua igual
    ('no suena', 'if(!ac)return;', 'return;', 'suena'),
    ('el marcador en ingles', '<span>Puntos <b id="pt">0</b></span>', '<span>Score <b id="pt">0</b></span>', 'en español'),
    ('nunca se pierde', 'S.v--;', '', 'se pierde y lo dice'),
    ('no guarda el record', "try{localStorage.setItem('naves-record',rec)}catch{}", '', 'guarda el record'),
    ('no se puede volver a jugar', "$('b').onclick=()=>S&&S.est=='pausa'?pausa():nueva();", "$('b').onclick=()=>S&&S.est=='pausa'?pausa():S&&S.est=='fin'?0:nueva();", 'volver a jugar'),
    ('no lee el record al abrir', "try{rec=+localStorage.getItem('naves-record')||0}catch{}", '', 'al volver a abrir'),
    ('el dedo no hace nada', "for(const n of ['touchstart','touchmove'])document.addEventListener(n,toca,{passive:false});", '', 'con el dedo'),
    ('un error al cargar', '</script></body></html>', 'noExiste();</script></body></html>', 'carga sin errores'),
    ('un error de JavaScript', 'ac.resume&&ac.resume()}', 'ac.resume&&ac.resume();setTimeout(()=>ac.noExiste())}', 'sin errores de JavaScript')])}
# Y al reves: cambios que NO deben bajar la nota. Una version del agente pinto los dias abreviados y la vara de
# semana le quito 14 puntos por eso. Una vara que castiga una forma valida mide la idea de quien la escribio, no el pedido.
V = {'semana': ('semana.html', [
    ('dias abreviados', "const D=['lunes','martes','miércoles','jueves','viernes','sábado','domingo']", "const D=['Lun','Mar','Mié','Jue','Vie','Sáb','Dom']")]),
     # una version del agente ponia el ano de la cifra en su propia columna, y la vara leia «188.045 2026» como un solo numero
     'informe': ('informe.html', [('el ano junto a la cifra', '</td><td><a href', ' 2026</td><td><a href', 'todas')]),
     # una version de ventas pedia las fechas en texto, tenia dos «Arrastra aqui» y guardaba cada importacion
     'ventas': ('ventas.py', [
    ('fechas en texto dd/mm/aaaa', '<input type="date" id="d">', '<input type="text" id="d" placeholder="dd/mm/aaaa">',
     ('<input type="date" id="h">', '<input type="text" id="h" placeholder="dd/mm/aaaa">'), ("x.d>=$('d').value", "x.d>=iso($('d').value)"), ("x.d<=$('h').value", "x.d<=iso($('h').value)"),
     ('let V=[];', "let V=[];const iso=s=>{const p=s.split('/');return p.length==3?p[2]+'-'+p[1].padStart(2,'0')+'-'+p[0].padStart(2,'0'):s};")),
    ('dos textos que dicen arrastra', "addEventListener('drop',e=>{e.preventDefault();const f=e.dataTransfer.files[0];f&&lee(f)});", "$('z').addEventListener('drop',e=>{e.preventDefault();const f=e.dataTransfer.files[0];f&&lee(f)});addEventListener('drop',e=>e.preventDefault());",
     ('<div id="r" hidden>', '<p id="vacio" style="min-height:48px">Todavía no hay ventas. Arrastra aquí un CSV exportado de Excel.</p><div id="r" hidden>')),
    ('guarda cada importacion', 'let V=[];', "let V=JSON.parse(localStorage.getItem('ventas')||'[]');", ('let mal=0;V=[];for', 'let mal=0;for'), ("if(mal)$('av')", "localStorage.setItem('ventas',JSON.stringify(V));if(mal)$('av')"))]),
     # una version del chat no manda nada con la lista vacia hasta pulsar «Nueva conversacion». Es un defecto, y lo
     # paga una sola comprobacion: {'falla': [...]} dice cuales pueden fallar en esa variante
     'chat': ('app.py', [
    ('pide abrir una conversacion antes', 'let conv=null,escribiendo=false;', 'let conv=null,escribiendo=false,abierta=false;',
     ('if(!t||escribiendo)return;', "if(!t||escribiendo)return;if(!conv&&!abierta&&!$('lista').children.length){document.querySelectorAll('.mal').forEach(x=>x.remove());$('hilo').append(el('div','mal','Primero crea o abre una conversación.'));return}"),
     ("$('nueva').onclick=nue", "$('nueva').addEventListener('click',()=>abierta=true);$('nueva').onclick=nue"), {'falla': ['escribo y contesta']})]),
     # una version de fotos guarda sin metadatos; el encargo pide la fecha en el nombre, no dentro
     'fotos': ('fotos.py', [('guarda sin metadatos', 'im.save(os.path.join(sal, dst), fmt, exif=exif, **k)', 'im.save(os.path.join(sal, dst), fmt, **k)')]),
     # una version del juego dispara en el movil con un boton «Disparar»; la referencia dispara sola con el dedo
     'juego': ('juego.html', [
    ('dispara con un boton', 'if((K.Space||dedo!=null)&&S.carga<=0)', 'if((K.Space||K.Boton)&&S.carga<=0)',
     ('</button></div><script>', '</button></div><button id="fz" style="position:fixed;right:12px;bottom:12px;padding:14px 22px;font-size:18px">Disparar</button><script>'),
     ('requestAnimationFrame(bucle);</script>', "for(const [n,v] of [['touchstart',true],['touchend',false],['touchcancel',false]])$('fz').addEventListener(n,e=>{e.preventDefault();e.stopPropagation();K.Boton=v},{passive:false});requestAnimationFrame(bucle);</script>"),
     ('arrastra el dedo: la nave dispara sola.', 'arrastra el dedo y pulsa Disparar.'))]),
     # formas validas de gastos y repo que la referencia no usa
     'gastos': ('app.py', [
    ('borrar se llama Quitar', "b=el('button','Borrar')", "b=el('button','Quitar')"),
    ('editar se llama Cambiar', "e=el('button','Editar')", "e=el('button','Cambiar')"),
    ('total de todos los meses ademas', '<div id="gr"></div>', '<div id="gr"></div><div id="tg"></div>',
     ("$('tot').textContent=E(g.reduce((s,x)=>s+x.centimos,0));", "$('tot').textContent=E(g.reduce((s,x)=>s+x.centimos,0));$('tg').textContent='Desde el principio: '+E(G.reduce((s,x)=>s+x.centimos,0));")),
    ('CSV en Windows-1252', ".encode('utf-8-sig'), 'text/csv; charset=utf-8'", ".encode('cp1252', 'replace'), 'text/csv; charset=windows-1252'"),
    ('importes con un decimal', "E=n=>(n/100).toLocaleString('es-ES',{style:'currency',currency:'EUR'})", "E=n=>(n/100).toLocaleString('es-ES')+' €'"),
    ('edita en la misma fila', "e.onclick=()=>{ed=x.id;fo.fecha.value=x.fecha;fo.concepto.value=x.concepto;fo.categoria.value=x.categoria;fo.importe.value=(x.centimos/100).toFixed(2).replace('.',',');$('gu').textContent='Guardar cambios';$('ca').hidden=false;fo.concepto.focus()};",
     "e.onclick=()=>{const i=el('input');i.name='importe';i.setAttribute('aria-label','Importe');i.inputMode='decimal';i.value=(x.centimos/100).toFixed(2).replace('.',',');const s=el('button','Guardar');s.type='button';s.onclick=async()=>{try{await pide('PUT','/api/gastos/'+x.id,{fecha:x.fecha,concepto:x.concepto,categoria:x.categoria,importe:i.value});await carga()}catch(z){$('av').textContent=z.message}};r.cells[3].replaceChildren(i);a.replaceChildren(s);i.focus()};"),
    ('grafica con barras meter', "s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('role','img');s.setAttribute('aria-label',k+': '+E(n));s.innerHTML='<rect width=\"100%\" height=\"18\" rx=\"4\" fill=\"#e8eef0\"/><rect height=\"18\" rx=\"4\" fill=\"#0b6e5f\" width=\"'+Math.max(1,100*n/mx)+'%\"/>';",
     "s=el('meter');s.min=0;s.max=mx;s.value=n;s.title=k+': '+E(n);"),
    ('edita al pulsar la fila', "e.onclick=()=>{ed=x.id;", "r.style.cursor='pointer';r.onclick=()=>{ed=x.id;",
     ("b.onclick=async()=>{if(confirm(", "b.onclick=async(ev)=>{ev.stopPropagation();if(confirm("), ("a.append(e,' ',b)", "a.append(b)"))]),
     'repo': ('index.html', [
    ('interruptor con iconos', '<button type="button" class="tema-button" id="tema" aria-pressed="false">Modo oscuro</button>',
     '<button type="button" class="interruptor" id="cambio" title="Cambiar colores" aria-pressed="false">🌙</button>',
     ('js/tema.js', 'document.getElementById("tema")', 'document.getElementById("cambio")'),
     ('js/tema.js', 'boton.textContent = oscuro ? "Modo claro" : "Modo oscuro";', 'boton.textContent = oscuro ? "☼" : "🌙";'),
     ('style/oscuro.css', '.tema-button {', '.interruptor {'))])}


def prepara(t, f, a, b, mas, todas=False, cuenta=False, vacia=()):
    """Copia la referencia ENTERA y le aplica el cambio. (a, b) y los pares de `mas` van a `f`, en orden; un trio
    (fichero, x, y) va a ese fichero. Antes se copiaba solo `f`, y repo son 30 ficheros. Devuelve (temporal, /ref).
    Si el cambio no casa, borra la copia temporal y deja pasar el AssertionError."""
    d = tempfile.mkdtemp(prefix='mut-'); ref = os.path.join(d, 'ref')
    try:
        shutil.copytree(os.path.join(AQUI, 'referencia', t), ref); _aplica(ref, t, f, a, b, mas, todas, cuenta, vacia)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True); raise
    return d, ref


def _aplica(ref, t, f, a, b, mas, todas, cuenta, vacia):
    """El cambio de `prepara` sobre la copia. Cada assert dice que parte no casa con la referencia."""
    lee = lambda x: open(os.path.join(ref, x), encoding='utf-8').read()
    escribe = lambda x, s: open(os.path.join(ref, x), 'w', encoding='utf-8', newline='\n').write(s)
    src, pares, trios = lee(f), [m for m in mas if len(m) == 2], [m for m in mas if len(m) == 3]
    assert src.count(a) == 1 or todas and src.count(a) > 1, (t, f, a[:50], src.count(a))
    assert not cuenta or all(src.count(x) == 1 for x, _ in pares), (t, f, [x[:40] for x, _ in pares if src.count(x) != 1])
    escribe(f, functools.reduce(lambda s, m: s.replace(*m), pares, src.replace(a, b)))
    for fich, x, y in trios:
        s = lee(fich); assert s.count(x) == 1, (t, fich, x[:50], s.count(x)); escribe(fich, s.replace(x, y))
    for fich in vacia:
        assert os.path.isfile(os.path.join(ref, fich)), (t, fich); escribe(fich, '')


def caja():
    """El wslc y la imagen, de ajustes.py en la carpeta de la caja. Solo hacen falta para pasar la vara: con --seco
    este fichero se puede copiar a otra carpeta y correr alli."""
    sys.path.insert(0, os.path.dirname(AQUI)); import ajustes                 # noqa: E402
    return ajustes.WSLC, ajustes.IMAGEN


def crudo(t, ref):
    """La salida entera de la vara sobre esa carpeta."""
    WSLC, IMAGEN = caja()
    return subprocess.run([WSLC, 'run', '--rm', '-v', ref + ':/ref:ro', '-v', os.path.join(AQUI, 'varas') + ':/vara:ro', IMAGEN, 'sh', '-c', 'cp -r /ref/. /work/ && python3 /vara/vara_%s.py' % t], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout


def corre(t, ref):
    """Pasa la vara sobre la carpeta. Devuelve las comprobaciones que fallan, o None si la vara no llega al final."""
    out = crudo(t, ref)
    if 'RESULTADO ' not in out:
        print('   la vara no ha llegado al final: ' + ' '.join(out.split())[-200:]); return None
    return [c['que'] for c in json.loads(out.split('RESULTADO ')[-1])['casos'] if not c['ok']]


# --seco: solo prepara cada cambio y comprueba que casa, sin cajas. Para revisar la lista en segundos.
# --ver <encargo> <nombre>: pasa la vara sobre esa averia o variante y enseña su salida entera, con el dato de cada caso.
if '--ver' in sys.argv:
    t, nom = sys.argv[sys.argv.index('--ver') + 1:][:2]
    for nm, a, b, *mas in M.get(t, ('', []))[1] + V.get(t, ('', []))[1]:
        if nm != nom: continue
        mas = [m for m in mas if m is not None]; f = next((m['f'] for m in mas if isinstance(m, dict) and 'f' in m), (M.get(t) or V.get(t))[0])
        d, ref = prepara(t, f, a, b, [m for m in mas if isinstance(m, tuple)], 'todas' in mas); print(crudo(t, ref)); shutil.rmtree(d, ignore_errors=True); sys.exit(0)
    sys.exit('no hay «%s» en %s' % (nom, t))
SECO = '--seco' in sys.argv; ARGS = [x for x in sys.argv[1:] if x != '--seco']
if SECO: corre = lambda t, ref: []
def casos(t):
    """Todas las comprobaciones de la vara, sacadas de pasarla sobre la referencia sin tocar."""
    d = tempfile.mkdtemp(prefix='mut-'); ref = os.path.join(d, 'ref'); shutil.copytree(os.path.join(AQUI, 'referencia', t), ref)
    out = crudo(t, ref); shutil.rmtree(d, ignore_errors=True)
    return [c['que'] for c in json.loads(out.split('RESULTADO ')[-1])['casos']] if 'RESULTADO ' in out else []


# --cobertura: ademas, que comprobaciones no ha hecho fallar NINGUNA averia. Esas pueden estar siempre en verde.
COBERTURA = '--cobertura' in sys.argv; ARGS = [x for x in ARGS if x != '--cobertura']; vistas = {}
mal = 0
for t in (ARGS or M):
    if t not in M: continue
    f0, ms = M[t]
    for nom, a, b, debe, *mas in ms:
        if debe is None: continue
        f = next((m['f'] for m in mas if isinstance(m, dict) and 'f' in m), f0)
        vac = next((m['vacia'] for m in mas if isinstance(m, dict) and 'vacia' in m), [])
        # cuenta=True: un cambio extra que no casa no da error, solo deja la averia a medias (paso con ('(+', '('), que no casaba)
        d, ref = prepara(t, f, a, b, [m for m in mas if isinstance(m, tuple)], cuenta=True, vacia=vac); ca = corre(t, ref); shutil.rmtree(d, ignore_errors=True)
        ok = ca is not None and any(debe in c for c in ca); mal += not ok; ca = ca or []; vistas.setdefault(t, set()).update(ca)
        print('%s %-10s %-40s fallan %d: %s' % ('VISTO   ' if ok else 'SE ESCAPA', t, nom, len(ca), ' | '.join(x[:48] for x in ca)), flush=True)
if COBERTURA and not SECO:
    for t in (ARGS or M):
        if t not in M: continue
        todos = casos(t); sin = [c for c in todos if c not in vistas.get(t, set())]
        print('COBERTURA %-10s %d de %d comprobaciones las ha hecho fallar alguna averia%s' % (t, len(todos) - len(sin), len(todos), ''.join('\n   sin averia: ' + c for c in sin)), flush=True)
for t in (ARGS or V):
    if t not in V: continue
    f0, vs = V[t]
    for nom, a, b, *mas in vs:
        todas = 'todas' in mas; espera = next((m['falla'] for m in mas if isinstance(m, dict) and 'falla' in m), [])
        f = next((m['f'] for m in mas if isinstance(m, dict) and 'f' in m), f0)
        d, ref = prepara(t, f, a, b, [m for m in mas if isinstance(m, tuple)], todas, cuenta=True); ca = corre(t, ref); shutil.rmtree(d, ignore_errors=True)
        bien = ca is not None and sorted(ca) == sorted(espera); mal += not bien
        print('%s %-10s %-40s fallan %s: %s' % ('ROTA    ' if ca is None else 'IGUAL   ' if not ca else 'SOLO ESA' if bien else 'LA BAJA ', t, nom, '-' if ca is None else len(ca), ' | '.join(x[:48] for x in ca or [])), flush=True)
sys.exit(0 if SECO else mal)       # en seco no se cuenta nada: lo que no casa ya ha parado con su assert
