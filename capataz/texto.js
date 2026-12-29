// QUE ES. Lo que `sonda.js` no mira: texto tapado a medias, dos textos uno encima del otro y letra
// que de verdad sale diminuta, palabras partidas por la mitad y controles sin vestir. Se ejecuta
// dentro de la pagina; lo llama `Pagina.defectos()`.
//
// POR QUE. En la web de gastos del agente, en el movil, el desplegable de categorias tapaba
// un tercio del enlace «Descargar CSV», y la letra de la grafica salia a 7 px porque el SVG encoge
// entero. `defectos()` daba [], el constructor lo dio por bueno y las tres cosas se veian a simple
// vista en la captura. `sonda.js` solo prueba el CENTRO de lo que se puede pulsar. Y la de la semana
// escribia «Gimnasi/o» y «Peñíscol/a»: cuatro botones al lado no dejaban sitio al texto.
//
// Lo que se salta, a proposito: lo fijo o pegajoso (una cabecera pasa por encima del texto al bajar),
// los dialogos y los menus abiertos, y lo que no pinta nada aunque este encima.
() => {
  const FUERA = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'TITLE', 'DESC', 'OPTION', 'OPTGROUP', 'TEXTAREA']);
  const alfa = (c) => { const m = String(c).match(/rgba?\(([^)]+)\)/); if (!m) return 0; const p = m[1].split(/[,/ ]+/).filter(Boolean); return p.length > 3 ? parseFloat(p[3]) : 1; };
  const ve = (el) => !el.checkVisibility || el.checkVisibility({ checkOpacity: true, opacityProperty: true, checkVisibilityCSS: true, visibilityProperty: true, contentVisibilityAuto: true });
  const nombre = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : el.classList && el.classList.length ? '.' + el.classList[0] : '');

  // Flota: pasa por encima porque es lo suyo.
  const flota = (el) => {
    for (let n = el; n && n.nodeType === 1 && n !== document.body; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.position === 'fixed' || s.position === 'sticky' || n.tagName === 'DIALOG') return true;
      if (/^(dialog|alertdialog|menu|listbox|tooltip|alert|status)$/.test(n.getAttribute('role') || '')) return true;
      if (s.position === 'absolute' && parseInt(s.zIndex, 10) >= 10) return true;
    }
    return false;
  };
  const comun = (a, b) => { let n = a; while (n && !n.contains(b)) n = n.parentElement; return n; };
  // Un degradado que se va a transparente (el velo de una foto) no tapa el texto de debajo.
  const macizo = (f) => /url\(/.test(f) || /gradient/.test(f) && (f.match(/rgba?\([^)]+\)|transparent/g) || []).every((c) => alfa(c) > 0.5);
  // ¿Se ve algo macizo en el elemento de encima, o es transparente?
  const pinta = (e, hasta) => {
    let hay = false;
    for (let n = e; n && n !== hasta && n.nodeType === 1; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (parseFloat(s.opacity) < 0.2) return false;
      if (n instanceof SVGGeometryElement) hay = hay || (s.fill !== 'none' && alfa(s.fill) * parseFloat(s.fillOpacity || 1) > 0.5);
      else if (/^(IMG|VIDEO|IFRAME|CANVAS)$/i.test(n.tagName)) hay = hay || n.tagName !== 'CANVAS';
      else if (alfa(s.backgroundColor) > 0.5 || macizo(s.backgroundImage)) hay = true;
    }
    return hay;
  };
  // Lo que se ve de una caja despues de lo que recortan sus padres.
  const recorta = (el, r) => {
    let a = { l: r.left, t: r.top, r: r.right, b: r.bottom };
    for (let n = el; n && n.nodeType === 1 && n !== document.documentElement; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.overflow !== 'visible' && s.display !== 'inline' && n !== document.body) {
        const c = n.getBoundingClientRect();
        a = { l: Math.max(a.l, c.left), t: Math.max(a.t, c.top), r: Math.min(a.r, c.right), b: Math.min(a.b, c.bottom) };
      }
    }
    return a.r - a.l > 3 && a.b - a.t > 3 ? a : null;
  };

  // Los renglones de texto que se ven, con su caja.
  const nudos = [];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; nudos.length < 2500 && (n = w.nextNode());) {
    const t = n.textContent.replace(/\s+/g, ' ').trim(), el = n.parentElement;
    if (t.length < 2 || !el || FUERA.has(el.tagName.toUpperCase()) || !ve(el)) continue;
    nudos.push({ n, el, t });
  }
  const cajas = (x) => {
    const g = document.createRange(); g.selectNodeContents(x.n);
    return Array.from(g.getClientRects()).filter((r) => r.width > 4 && r.height > 4).map((r) => recorta(x.el, r)).filter(Boolean);
  };

  // --- letra diminuta: lo que mide en pantalla, no lo que dice el CSS ---
  const zoom = (window.visualViewport && visualViewport.scale) || 1;
  const chica = new Map();
  for (const x of nudos) {
    let px = parseFloat(getComputedStyle(x.el).fontSize);
    if (x.el instanceof SVGElement && x.el.getScreenCTM) { const m = x.el.getScreenCTM(); if (m) px *= Math.hypot(m.a, m.b); }
    if (px > 0 && px < 9.5 && cajas(x).length) { const k = px.toFixed(1); if (!chica.has(k)) chica.set(k, []); chica.get(k).push(x.t.slice(0, 30)); }
  }

  // --- palabras partidas por la mitad: lo de al lado no les deja sitio ---
  // Hasta 13 letras, que caben en cualquier columna. Las mas largas, las direcciones y los nombres de fichero se parten con razon.
  const partida = [];
  for (const x of nudos) {
    if (partida.length >= 6) break;
    const s = getComputedStyle(x.el);
    if (!/anywhere|break-word/.test(s.overflowWrap) && !/break-all|break-word/.test(s.wordBreak)) continue;
    if (s.hyphens === 'auto' || !/^horizontal/.test(s.writingMode) || x.el.closest('pre,code,kbd,samp') || !cajas(x).length) continue;
    const t = x.n.textContent, re = /\p{L}{4,13}/gu;
    for (let m; (m = re.exec(t));) {
      if (!/[\s«»"'(¿¡]/.test(t[m.index - 1] || ' ') || !/[\s«»"'),.;:!?…]/.test(t[m.index + m[0].length] || ' ')) continue;
      const g = document.createRange(); g.setStart(x.n, m.index); g.setEnd(x.n, m.index + m[0].length);
      const ys = Array.from(g.getClientRects()).filter((r) => r.width > 1).map((r) => r.top);
      if (ys.length > 1 && Math.max(...ys) - Math.min(...ys) > 6) { partida.push(m[0]); break; }
    }
  }

  // --- enlaces y botones con el aspecto de fabrica del navegador ---
  const fabrica = [];
  for (const e of document.querySelectorAll('a[href],button,input[type=button],input[type=submit]')) {
    const t = (e.innerText || e.value || '').replace(/\s+/g, ' ').trim(), r = e.getBoundingClientRect();
    if (fabrica.length >= 4 || !t || r.width < 4 || !ve(e)) continue;
    const s = getComputedStyle(e);
    if (e.tagName === 'A' ? s.color === 'rgb(0, 0, 238)' : s.borderTopStyle === 'outset' && s.backgroundColor === 'rgb(239, 239, 239)') fabrica.push(t.slice(0, 40));
  }

  // --- dos textos, uno encima del otro ---
  const encima = [], lineas = [];
  for (const x of nudos) {
    if (flota(x.el)) continue;
    for (const c of cajas(x)) { const q = (c.b - c.t) * 0.15; lineas.push({ el: x.el, t: x.t, l: c.l, r: c.r, t0: c.t + q + scrollY, b: c.b - q + scrollY }); }
  }
  lineas.sort((a, b) => a.t0 - b.t0);
  const juntos = [];
  for (let i = 0; i < lineas.length && juntos.length < 60; i++) {
    for (let j = i + 1; j < lineas.length && lineas[j].t0 < lineas[i].b; j++) {
      const a = lineas[i], b = lineas[j];
      if (a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const an = Math.min(a.r, b.r) - Math.max(a.l, b.l), al = Math.min(a.b, b.b) - Math.max(a.t0, b.t0);
      if (an < 5 || al < 0.25 * Math.min(a.b - a.t0, b.b - b.t0)) continue;
      if (an < 0.12 * Math.min(a.r - a.l, b.r - b.l)) continue;
      juntos.push({ a, b, x: (Math.max(a.l, b.l) + Math.min(a.r, b.r)) / 2, y: (Math.max(a.t0, b.t0) + Math.min(a.b, b.b)) / 2 });
    }
  }

  // --- un renglon cruzado por el borde de la caja de otro: un boton, un campo o una etiqueta con su texto ---
  // Salio en una entrega de otro: el titulo de cada foto se montaba en el numero «#01». Los dos
  // textos casi no se tocan; lo que se pisa es la caja.
  const cajitas = [];
  for (const x of new Set([...nudos.map((x) => x.el), ...document.querySelectorAll('button,input,select,textarea')])) {
    if (x instanceof SVGElement || !ve(x) || flota(x)) continue;
    const s = getComputedStyle(x), borde = parseFloat(s.borderTopWidth) >= 1 && alfa(s.borderTopColor) > 0.2 && parseFloat(s.borderLeftWidth) >= 1;
    if (!borde && alfa(s.backgroundColor) < 0.3) continue;
    const r = recorta(x, x.getBoundingClientRect());
    if (r && (r.r - r.l) * (r.b - r.t) < innerWidth * innerHeight / 3) cajitas.push({ el: x, l: r.l, r: r.r, t0: r.t + scrollY, b: r.b + scrollY, t: ((x.selectedOptions ? (x.selectedOptions[0] || {}).text : x.textContent) || x.value || x.placeholder || x.tagName).trim() });
  }
  for (const a of lineas) {
    if (juntos.length >= 120) break;
    for (const b of cajitas) {
      if (a.t0 >= b.b || a.b <= b.t0 || a.l >= b.r || a.r <= b.l || a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const an = Math.min(a.r, b.r) - Math.max(a.l, b.l), al = Math.min(a.b, b.b) - Math.max(a.t0, b.t0);
      if (an < Math.max(5, 0.12 * Math.min(a.r - a.l, b.r - b.l)) || al < 0.2 * (a.b - a.t0)) continue;
      if (an > 0.95 * (a.r - a.l) && al > 0.95 * (a.b - a.t0)) continue;
      juntos.push({ a, b, x: (Math.max(a.l, b.l) + Math.min(a.r, b.r)) / 2, y: (Math.max(a.t0, b.t0) + Math.min(a.b, b.b)) / 2 });
    }
  }

  // --- texto tapado, entero o un trozo. Se baja la pagina por pantallas: elementFromPoint solo ve la ventana ---
  const tapado = [], hechos = new Set();
  const hoja = new CSSStyleSheet(); hoja.replaceSync('*{pointer-events:auto!important}');
  const antes = document.adoptedStyleSheets, x0 = scrollX, y0 = scrollY;
  document.adoptedStyleSheets = [...antes, hoja];
  try {
    // ¿Se ven los dos a la vez? En unas diapositivas apiladas, la de abajo esta y no se ve.
    for (const { a, b, x, y } of juntos) {
      if (encima.length >= 6) break;
      scrollTo({ left: 0, top: Math.max(0, y - innerHeight / 2), behavior: 'instant' });
      const pila = document.elementsFromPoint(x, y - scrollY), ia = pila.indexOf(a.el), ib = pila.indexOf(b.el);
      if (ia < 0 || ib < 0) continue;
      const abajo = Math.max(ia, ib), suyo = pila[abajo];
      if (pila.slice(0, abajo).some((e) => !e.contains(suyo) && !suyo.contains(e) && pila[Math.min(ia, ib)] !== e && pinta(e, comun(e, suyo)))) continue;
      if (encima.some((z) => z.a === a.t.slice(0, 40) || z.b === a.t.slice(0, 40))) continue;
      encima.push({ a: a.t.slice(0, 40), b: b.t.slice(0, 40) });
    }
    const alto = document.documentElement.scrollHeight, paso = Math.max(120, innerHeight * 0.8);
    for (let y = 0; y <= alto && tapado.length < 6; y += paso) {
      scrollTo({ left: 0, top: y, behavior: 'instant' });
      for (const x of nudos) {
        if (hechos.has(x) || tapado.length >= 6) continue;
        const cs = cajas(x).slice(0, 4);
        if (!cs.length || cs.some((c) => c.t < 0 || c.b > innerHeight)) continue;
        hechos.add(x);
        for (const c of cs) {
          let n = 0, quien = null;
          for (let i = 0; i < 9; i++) {
            const px = c.l + (i + 0.5) * (c.r - c.l) / 9, py = (c.t + c.b) / 2;
            if (px < 0 || px >= innerWidth) continue;
            const e = document.elementFromPoint(px, py);
            if (!e || e === x.el || e.contains(x.el) || x.el.contains(e)) continue;
            const raiz = comun(e, x.el);
            if (flota(e) || !pinta(e, raiz)) continue;
            n++; quien = e;
          }
          if (n >= 2) { tapado.push({ t: x.t.slice(0, 40), quien: nombre(quien), parte: Math.round(n / 9 * 100) }); break; }
        }
      }
      if (alto <= innerHeight) break;
    }
  } finally {
    document.adoptedStyleSheets = antes;
    scrollTo({ left: x0, top: y0, behavior: 'instant' });
  }
  return { tapado, encima, partida, fabrica, encogida: zoom < 0.9 ? Math.round(zoom * 100) : 0, chica: Array.from(chica, ([px, t]) => ({ px: +px, cuantos: t.length, t: t[0] })).sort((a, b) => a.px - b.px) };
}
