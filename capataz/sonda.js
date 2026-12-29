() => {
  const parse = (s) => {
    const m = String(s).match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x));
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  // fg con alpha sobre bg opaco
  const sobre = (fg, bg) => ({
    r: fg.r * fg.a + bg.r * (1 - fg.a),
    g: fg.g * fg.a + bg.g * (1 - fg.a),
    b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1
  });
  // El fondo efectivo se compone de FUERA hacia dentro: el blanco del lienzo primero
  // y encima cada capa. Hacerlo al reves da colores que no existen en pantalla.
  // AFINADO: si por medio hay un degradado o una foto, el color de detras no se sabe y
  // se devuelve null. Antes se seguia hacia fuera y una cabecera con degradado oscuro y letra
  // blanca salia con contraste 1. Lo que no se mide se cuenta en `contraste_sin_medir`.
  const fondoDe = (el) => {
    const capas = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const bi = getComputedStyle(n).backgroundImage;
      if (bi && bi !== 'none') return null;
      const c = parse(getComputedStyle(n).backgroundColor);
      if (c && c.a > 0) { capas.push(c); if (c.a >= 1) break; }
    }
    let acc = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = capas.length - 1; i >= 0; i--) acc = sobre(capas[i], acc);
    return acc;
  };
  const ratio = (a, b) => {
    const l1 = lum(a), l2 = lum(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  };
  const visible = (el) => {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return false;
    // AFINADO, y es un falso positivo con nombre propio: lo que va dentro de
    // un <details> CERRADO conserva su caja —medi 350x69 en un textarea— pero no se
    // pinta. Chrome lo apaga con `content-visibility`, no con `display:none`, asi que
    // las tres comprobaciones de arriba lo daban por visible. Entonces elementFromPoint
    // devuelve lo que SI se pinta en ese punto, y sale «tapado» un elemento que nadie ve
    // y nadie puede pulsar. `checkVisibility` si lo sabe.
    // No pierde señal: un elemento tapado de verdad sigue siendo visible y sigue
    // saltando — lo comprueba `control_fija.html` en cada pasada.
    if (el.checkVisibility && !el.checkVisibility({
          checkVisibilityCSS: true, contentVisibilityAuto: true,
          opacityProperty: true })) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  // --- contraste, un aviso por elemento con texto propio ---
  const malos = [];
  let sin_medir = 0;
  document.querySelectorAll('body *').forEach((el) => {
    const propio = Array.from(el.childNodes)
      .filter((n) => n.nodeType === 3 && n.textContent.trim().length > 1)
      .map((n) => n.textContent.trim()).join(' ');
    if (!propio || !visible(el)) return;
    const st = getComputedStyle(el);
    const fg = parse(st.color); if (!fg) return;
    const bg = fondoDe(el);
    if (!bg) { sin_medir++; return; }
    const color = fg.a < 1 ? sobre(fg, bg) : fg;
    const px = parseFloat(st.fontSize);
    const peso = parseInt(st.fontWeight, 10) || 400;
    const grande = px >= 24 || (px >= 18.66 && peso >= 700);
    const r = ratio(color, bg);
    const pide = grande ? 3.0 : 4.5;
    if (r < pide) {
      malos.push({ texto: propio.slice(0, 60), etiqueta: el.tagName.toLowerCase(),
                   ratio: Math.round(r * 100) / 100, pide: pide, px: px });
    }
  });

  // --- elementos que se pueden pulsar y estan tapados ---
  //
  // DOS AFINADOS. Los dos quitan falsos positivos y ninguno pierde el caso
  // real.
  //
  // 1. NO SE RECORTA EL PUNTO AL BORDE DE LA VENTANA. Antes se hacia
  //    `Math.min(Math.max(centro, 1), innerWidth - 1)`, asi que con el elemento fuera
  //    de vista se medía un punto que NO era suyo y salia «tapado» por el vecino. Un
  //    panel dio 54 avisos a 390 px teniendo CERO a 1920. Ahora se lleva a la vista con
  //    scrollIntoView y se mide su centro de verdad.
  // 2. FUERA LOS CONTENEDORES GRANDES, y con ellos el selector `[onclick]`. Una tarjeta
  //    entera clicable no es «un boton tapado»: es una zona, y su centro cae sobre su
  //    propio contenido con toda la razon.
  // 3. Y SE RECORRE LA PAGINA POR PANTALLAS, no llevando cada elemento al centro.
  //    Mi primer intento hacia `scrollIntoView({block:'center'})`, y eso BORRABA el
  //    hallazgo mas importante: una franja `position:fixed` abajo tapa lo que hay al
  //    pie, pero si centro el boton en la ventana deja de estar debajo de la franja.
  //    Paso de 5 tapados reales a 0. Lo cace comparando contra lo que yo habia visto a
  //    ojo en la captura, no con el control — por eso ese caso es ahora
  //    `control_fija.html` y se comprueba en cada pasada.
  const tapados = [];
  const vistos = new Set();
  const limite = innerWidth * innerHeight / 3;
  const paso = Math.max(120, innerHeight * 0.9);
  const alto = document.documentElement.scrollHeight;
  for (let arriba = 0; arriba <= alto; arriba += paso) {
    scrollTo(0, arriba);
    document.querySelectorAll('a[href], button, input, select, textarea, [role=button]').forEach((el, i) => {
      if (vistos.has(el) || !visible(el)) return;
      const r = el.getBoundingClientRect();
      if (r.width * r.height > limite) return;
      const x = r.left + r.width / 2, y = r.top + r.height / 2;
      if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) return;
      vistos.add(el);
      const encima = document.elementFromPoint(x, y);
      if (!encima) return;
      if (encima !== el && !el.contains(encima) && !encima.contains(el)) {
        tapados.push({ etiqueta: el.tagName.toLowerCase(),
                       texto: (el.textContent || '').trim().slice(0, 40),
                       lo_tapa: encima.tagName.toLowerCase() + '.' + (encima.className || '') });
      }
    });
    if (alto <= innerHeight) break;
  }
  scrollTo(0, 0);

  // --- imagenes deformadas o sin alt ---
  const imgs = [];
  document.querySelectorAll('img').forEach((im) => {
    if (!visible(im)) return;
    const r = im.getBoundingClientRect();
    const st = getComputedStyle(im);
    const fit = st.objectFit;
    let deforme = false, desvio = 0;
    if (im.naturalWidth > 0 && im.naturalHeight > 0 && r.width > 0 && r.height > 0
        && fit !== 'cover' && fit !== 'contain') {
      const real = im.naturalWidth / im.naturalHeight;
      const puesta = r.width / r.height;
      desvio = Math.abs(puesta - real) / real;
      deforme = desvio > 0.05;
    }
    imgs.push({ src: (im.getAttribute('src') || '').slice(0, 40),
                natural: [im.naturalWidth, im.naturalHeight],
                puesta: [Math.round(r.width), Math.round(r.height)],
                deforme: deforme, desvio: Math.round(desvio * 100) / 100,
                sin_alt: !im.hasAttribute('alt') });
  });

  // --- inventario, para saber si entregaron lo que se pedia ---
  const cuenta = (s) => document.querySelectorAll(s).length;
  return {
    contraste_malos: malos,
    contraste_sin_medir: sin_medir,
    tapados: tapados,
    imagenes: imgs,
    desborde: {
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
      hay: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1
    },
    inventario: {
      img: cuenta('img'), svg: cuenta('svg'), boton: cuenta('button'),
      enlace: cuenta('a[href]'), entrada: cuenta('input'), rango: cuenta('input[type=range]'),
      select: cuenta('select'), textarea: cuenta('textarea'),
      progress: cuenta('progress') + cuenta('[role=progressbar]'),
      texto_total: (document.body.innerText || '').length,
      familias: Array.from(new Set(Array.from(document.querySelectorAll('body *'))
        .map((e) => getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/["']/g, '').toLowerCase())
        .filter((f) => f && f !== 'inherit'))).slice(0, 12)
    }
  };
}
