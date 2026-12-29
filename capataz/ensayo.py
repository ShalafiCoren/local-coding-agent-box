# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES          lo que usa un guion del agente para probar su programa como una persona
  NoCumple        lo que se lanza cuando algo no es como tiene que ser
  cumple()        si no se cumple, NoCumple con el motivo; el guion sale con 1
  igual()         lo mismo, comparando lo que hay con lo que tiene que haber
  normal()        los espacios que no se parten cuentan como espacios
  llano()         un texto sin tildes ni mayusculas, para comparar lo que se lee
  Salida          codigo, out, err y texto de una orden
  corre()         una orden, con limite de tiempo. Devuelve una Salida
  arranca()       el programa como dice el plan; espera a que conteste
  para()          lo para; a lo bruto, como un corte de luz
  reinicia()      lo para y lo vuelve a arrancar
  registro()      lo ultimo que escribio el programa
  abre()          una pagina de Chromium sin ventana. Devuelve Pagina
  Pagina          escribe, pulsa, tecla, arrastra, lleva, ve, recarga, captura, descarga, errores, defectos
  como_queda()    lo que se ve mal al acabar una prueba: con datos, a 1280 y a 390
  copia_limpia()  el proyecto tal como se entregaria, en otra carpeta
  main()          ejecuta un guion sobre esa copia limpia

---

El agente «probaba» mirando si los ficheros existian, o contra un motor que se
habia inventado el (36 llamadas con mock, simulate o placeholder en cinco sesiones). Aqui la
prueba facil es la buena: usar el programa. Los nombres van en castellano y los campos se
buscan por lo que se ve (etiqueta, texto), no por selectores que hay que adivinar.

El guion corre en una copia limpia: lo que ensucie no llega a la entrega, y lo que solo
funciona por un fichero que se quedo de una prueba anterior, aqui falla.

    python3 ensayo.py guion.py            corre el guion; sale con su codigo
    python3 ensayo.py --fijo guion.py     igual, y sin nada heredado: es como corre una prueba fija

**`--fijo` parte de cero siempre.** El examinador creaba ficheros con bash y su prueba los
usaba: salia bien en su sesion y habria fallado despues, sin culpa del programa. Con `--fijo`, el
proyecto sale de la copia que se hizo antes de examinar, y /tmp es una carpeta vacia de esa vez.
"""
import atexit
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copias                                                          # noqa: E402

ENCARGO = os.environ.get('CAPATAZ_ENCARGO', '/encargo')
TRABAJO = os.environ.get('CAPATAZ_TRABAJO', '/work')
ORIGEN = os.environ.get('CAPATAZ_ORIGEN')             # la copia de antes de examinar
PESADAS = ('node_modules', '.venv', 'venv')           # se enlazan, no se copian
CAPTURAS = os.environ.get('CAPATAZ_CAPTURAS', copias.MIO + '/capturas')
NO_COPIA = ('.git', 'viejo', '.encargo') + copias.CACHES


class NoCumple(Exception):
    pass


_MIRADO = [0]                                         # cuantas cosas ha comprobado el guion


def cumple(condicion, motivo='no se cumple'):
    """cumple(p.ve('Cena'), 'el gasto no sale en la lista')"""
    _MIRADO[0] += 1
    if not condicion:
        raise NoCumple(motivo)


def normal(x):
    """Los espacios que no se parten («150,30 €» en la pagina) son espacios. Cinco pruebas fallaron solo por eso."""
    if isinstance(x, str):
        return x.replace('\xa0', ' ').replace('\u202f', ' ')
    if type(x) in (list, tuple):                 # una namedtuple, como venga
        return type(x)(normal(y) for y in x)
    return {k: normal(v) for k, v in x.items()} if type(x) is dict else x


def igual(tengo, quiero, motivo=''):
    """igual(s.codigo, 0, 'sale con error')"""
    _MIRADO[0] += 1
    if isinstance(tengo, bool) and isinstance(quiero, str) and not motivo:
        return cumple(tengo, quiero)             # igual(condicion, 'motivo'): se entiende como cumple()
    tengo, quiero = normal(tengo), normal(quiero)
    if tengo != quiero:
        def corto(x):
            t = repr(x)
            return t if len(t) < 400 else t[:250] + ' ... ' + t[-120:]
        raise NoCumple('%sesperaba %s y hay %s' % (motivo + ': ' if motivo else '', corto(quiero), corto(tengo)))


def llano(t):
    """Sin tildes, sin mayusculas y con los espacios juntos: para comparar lo que se lee."""
    t = unicodedata.normalize('NFD', str(t)).encode('ascii', 'ignore').decode()
    return ' '.join(t.lower().split())


# ---------------------------------------------------------------- ordenes y programa
class Salida:
    def __init__(self, codigo, out, err):
        self.codigo, self.out, self.err = codigo, out, err
        self.texto = out + err

    def __repr__(self):
        return 'codigo %s\n%s' % (self.codigo, self.texto[-1500:])


_SUELTOS = []                                         # grupos de procesos de cada orden, por si deja algo en marcha


def corre(orden, entrada=None, limite=60, carpeta=None):
    """Ejecuta una orden de bash y devuelve .codigo, .out, .err y .texto. Lo que deje en segundo plano (`&`) sigue, y
    se recoge al acabar el guion. La salida va a ficheros: con tuberias esperaba a que se cerrasen, y un examinador
    perdio diez minutos en ocho intentos de arrancar el programa desde otra carpeta."""
    with tempfile.TemporaryFile() as so, tempfile.TemporaryFile() as se:
        p = subprocess.Popen(['bash', '-c', orden], cwd=carpeta or os.getcwd(), stdin=subprocess.PIPE, stdout=so, stderr=se, start_new_session=True)
        _SUELTOS.append(p.pid)
        try:
            p.communicate((entrada or '').encode() if isinstance(entrada or '', str) else entrada, timeout=limite)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            raise NoCumple('«%s» no termina en %d s' % (orden[:80], limite)) from None
        out = []
        for f in (so, se):
            f.seek(0)
            out.append(f.read().decode('utf-8', 'replace').replace('\r\n', '\n'))
    return Salida(p.returncode, *out)


_APP = {'p': None, 'orden': None, 'puerto': None}
LOG = copias.MIO + '/ensayo-app-%d.log' % os.getpid()       # uno por guion: el de otro confundia


def _plan():
    import json
    try:
        with open(os.path.join(ENCARGO, 'plan.json'), encoding='utf-8') as f:
            return json.load(f).get('entregable') or {}
    except (OSError, ValueError):
        return {}


def _libera(puerto):
    """Para lo que ocupe ese puerto. Un servidor viejo contestaria por el nuevo."""
    subprocess.run(['fuser', '-k', '-KILL', '%d/tcp' % puerto], capture_output=True)
    fin = time.time() + 5
    while time.time() < fin and subprocess.run(['fuser', '%d/tcp' % puerto], capture_output=True).returncode == 0:
        time.sleep(0.2)


def arranca(orden=None, puerto=None, limite=30, desde=None):
    """Arranca el programa (por defecto, como dice el plan) y espera a que conteste. `desde`: la carpeta desde la que
    se lanza, para ver si encuentra sus ficheros aunque no sea la suya."""
    e = _plan()
    if not orden and not puerto and not _APP['orden'] and not int(e.get('puerto') or 0) and e.get('tipo') not in (None, 'web', 'otro'):
        pr = e.get('principal') or ''
        raise RuntimeError("este programa no se queda en marcha. " + ("Es una pagina suelta: p = abre('%s')" % pr if pr.endswith(('.html', '.htm'))
                           else "Se usa con una orden: s = corre('python3 %s ...'), y miras s.codigo, s.out y s.err" % pr))
    orden = orden or _APP['orden'] or e.get('arranque')
    puerto = int(puerto or _APP['puerto'] or e.get('puerto') or 0)
    if not orden:
        raise NoCumple('el plan no dice con que orden arranca el programa')
    para()
    if puerto:
        _libera(puerto)
    suya = orden
    if desde:                                # «python3 app.py» solo existe en su carpeta: con la ruta entera
        os.makedirs(desde, exist_ok=True)
        suya = ' '.join(os.path.join(os.getcwd(), x) if os.path.exists(x) else x for x in orden.split(' '))
    log = open(LOG, 'ab')
    p = subprocess.Popen(['bash', '-c', 'exec env ' + suya if not re.search('[&;|]', suya) else suya],      # `env`: la orden puede llevar «PORT=8000» delante
                         cwd=desde or os.getcwd(), stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    _APP.update(p=p, orden=orden, puerto=puerto)
    if not puerto:
        time.sleep(1)
        return p
    fin = time.time() + limite
    while time.time() < fin:
        if p.poll() is not None:
            raise NoCumple('«%s» se para al arrancar:\n%s' % (orden, registro()))
        try:
            urllib.request.urlopen('http://127.0.0.1:%d/' % puerto, timeout=3).read()
            return p
        except urllib.error.HTTPError:
            return p
        except Exception:                                              # noqa: BLE001
            time.sleep(0.25)
    raise NoCumple('«%s» no contesta en el puerto %d a los %d s:\n%s' % (orden, puerto, limite, registro()))


def registro(n=1500):
    """Lo ultimo que ha escrito el programa."""
    try:
        with open(LOG, encoding='utf-8', errors='replace') as f:
            return f.read()[-n:]
    except OSError:
        return ''


def para(a_lo_bruto=False):
    """Para el programa. `a_lo_bruto=True` lo mata sin avisar, como un corte de luz."""
    p = _APP['p']
    if p is not None and p.poll() is None:
        try:
            os.killpg(p.pid, signal.SIGKILL if a_lo_bruto else signal.SIGTERM)
            p.wait(6)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        except ProcessLookupError:
            pass
    _APP['p'] = None


def reinicia(a_lo_bruto=False):
    para(a_lo_bruto)
    arranca()


# ---------------------------------------------------------------- el navegador
_NAV = {'pw': None, 'b': None, 'paginas': []}

# Busca un control por lo que ve una persona. Devuelve el mejor, no el primero.
_JS_CAMPO = r"""(q)=>{const L=t=>(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();const w=L(q);
const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!='hidden'&&s.display!='none'&&!e.disabled};
const c=[...document.querySelectorAll('input,select,textarea,[contenteditable=true]')].filter(e=>!['hidden','submit','button','reset','image'].includes(e.type)&&vis(e));
let best=null,bp=0;for(const e of c){const lab=e.labels?[...e.labels].map(l=>l.innerText).join(' '):'';let cerca='';if(!lab){const p=e.previousElementSibling||e.parentElement?.previousElementSibling;if(p&&p.innerText&&p.innerText.length<60)cerca=p.innerText}
const t=[[lab,10],[e.getAttribute('aria-label'),10],[e.placeholder,8],[e.name,7],[e.id,7],[cerca,5],[e.title,5],[e.className&&String(e.className),2],[e.type,1]];
for(const [s,p] of t){const x=L(s);if(!x)continue;const v=x==w?p+5:x.includes(w)?p:(x.length>2&&w.includes(x))?p/2:0;if(v>bp){bp=v;best=e}}}return best}"""
_JS_BOTON = r"""(q)=>{const L=t=>(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();const w=L(q);
const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!='hidden'&&s.display!='none'};
const c=[...document.querySelectorAll('button,a,[role=button],[role=tab],[role=switch],[role=menuitem],summary,label,input[type=submit],input[type=button],input[type=checkbox],input[type=radio],[onclick],[tabindex]')].filter(vis);
let best=null,bp=0;for(const e of c){const t=[[e.innerText,10],[e.value,9],[e.getAttribute('aria-label'),9],[e.title,8],[e.id,6],[e.name,5],[String(e.className||''),3]];
for(const [s,p] of t){const x=L(s);if(!x)continue;const v=x==w?p+6:x.startsWith(w)?p+2:x.includes(w)?p-Math.min(3,x.length/60):0;if(v>bp){bp=v;best=e}}}return best}"""
# De donde a donde: el centro del texto que se coge, y el centro de la zona que encabeza el otro texto. La
# zona es lo mas grande que tiene ese titulo y ningun otro como el (la columna del miercoles, no el tablero).
_JS_LLEVA = r"""([q,a])=>{const L=t=>(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();
const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!='hidden'&&s.display!='none'};
const busca=(w,sin)=>{const c=[...document.querySelectorAll('body *')].filter(e=>e!=sin&&!/OPTION|SELECT|SCRIPT|STYLE/.test(e.tagName)&&vis(e)&&[...e.childNodes].some(n=>n.nodeType==3&&L(n.textContent)));
const p=e=>{const t=L(e.textContent);return t==w?3:t.startsWith(w)?2:t.includes(w)?1:0};return c.filter(p).sort((x,y)=>p(y)-p(x)||x.textContent.length-y.textContent.length)[0]};
const o=busca(L(q));if(!o)return 'no se ve «'+q+'» en la pagina';const t=busca(L(a),o);if(!t)return 'no se ve «'+a+'» en la pagina';
let z=t;const otros=[...document.querySelectorAll(t.tagName)].filter(e=>e!=t&&e.className==t.className&&vis(e));while(z.parentElement&&z.parentElement!=document.body&&!otros.some(e=>z.parentElement.contains(e))&&!z.parentElement.contains(o))z=z.parentElement;
const caja=()=>{const g=document.createRange();g.selectNodeContents(o);const r=g.getBoundingClientRect(),d=z.getBoundingClientRect();return [r,d]};
let [r,d]=caja();const arriba=Math.min(r.top,d.top),abajo=Math.max(r.bottom,Math.min(d.bottom,d.top+80));if(arriba<0||abajo>innerHeight){scrollBy({top:arriba-40,behavior:'instant'});[r,d]=caja()}
const x1=r.left+Math.min(r.width/2,90),y1=r.top+r.height/2,x2=Math.max(8,Math.min(innerWidth-8,d.left+d.width/2)),y2=Math.max(d.top+4,Math.min(innerHeight-8,d.top+Math.min(d.height/2,120)));
if(y1<0||y1>innerHeight||y2>innerHeight||y2<0)return '«'+q+'» y «'+a+'» no caben a la vez en la pantalla: elige un destino mas cerca';return [x1,y1,x2,y2]}"""
_JS_LISTA = r"""()=>{const vis=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&getComputedStyle(e).visibility!='hidden'};const o=[];
for(const e of document.querySelectorAll('button,a,[role=button],input,select,textarea,summary,[onclick]')){if(!vis(e)||e.type=='hidden')continue;const n=(e.labels&&e.labels[0]?e.labels[0].innerText:'')||e.innerText||e.getAttribute('aria-label')||e.placeholder||e.title||e.value||e.name||e.id||'';
o.push((/INPUT|SELECT|TEXTAREA/.test(e.tagName)?'campo ':'boton ')+'«'+n.replace(/\s+/g,' ').trim().slice(0,40)+'»'+(e.disabled?' (apagado)':''))}return [...new Set(o)].slice(0,60)}"""


def _es_selector(q):
    return bool(re.match(r'^(#|\.|\[)|^[a-z]+[\[#.>:]', q)) and ' ' not in q.strip()[:2]


def _pulsa(e, que):
    """Pulsa. Si esta tapado, es un fallo del programa. Si no se ve, del guion: a lo mejor sale al abrir algo antes. Si esta
    apagado, lo dice tal cual, y decide quien lo lea."""
    if not e.is_visible():
        raise RuntimeError('«%s» esta en la pagina pero no se ve: si sale al abrir un menu o una pestaña, abrela antes' % que)
    if not e.is_enabled():
        raise NoCumple('«%s» esta apagado (disabled): no se puede pulsar' % que)
    try:
        e.click(timeout=5000)
    except Exception as x:                                             # noqa: BLE001
        t = str(x)
        m = re.search(r'(<[^>]{1,120}>)[^\n]*intercepts pointer events', t)
        if 'imeout' not in t or not m and 'not stable' not in t:
            raise
        raise NoCumple('se ve «%s» pero no se puede pulsar: %s' % (que, 'lo tapa %s' % m[1] if m else 'se mueve sin parar')) from None


class Pagina:
    # como lo llama el modelo cuando no se acuerda
    ALIAS = {'selecciona': 'escribe', 'elige': 'escribe', 'rellena': 'escribe', 'pon': 'escribe', 'marca': 'pulsa', 'click': 'pulsa', 'clic': 'pulsa', 'haz_clic': 'pulsa',
             'screenshot': 'captura', 'lee': 'texto', 'evalua': 'js', 'evaluate': 'js', 'espera_ms': 'espera', 'presiona': 'tecla'}

    def __getattr__(self, n):
        if n in Pagina.ALIAS:
            return getattr(self, Pagina.ALIAS[n])
        raise AttributeError('la pagina no tiene «%s». Tiene: %s. Y p.page es la de Playwright' % (n, ', '.join(x for x in dir(Pagina) if x[0].islower())))

    def __init__(self, cx, url):
        self.page, self.url, self._err, self.fuera, self.avisos = cx.new_page(), url, [], [], []
        self.page.on('pageerror', lambda e: self._err.append('JavaScript: %s' % str(e)[:300]))
        self.page.on('console', lambda m: self._err.append('consola: %s' % m.text[:300])
                     if m.type == 'error' and 'favicon' not in m.text and 'ERR_FAILED' not in m.text
                     and 'ERR_BLOCKED' not in m.text and 'favicon' not in str(m.location) else None)
        self.page.on('dialog', self._dialogo)
        self.page.goto(url, timeout=30000)
        self.espera(500)

    def _dialogo(self, d):
        self.avisos.append(d.message)
        d.accept()

    def espera(self, ms):
        """Deja pasar el tiempo. No uses time.sleep: la pagina se queda parada."""
        self.page.wait_for_timeout(ms)
        return self

    def _campo(self, q):
        e = self.page.query_selector(q) if _es_selector(q) else self.page.evaluate_handle(_JS_CAMPO, q).as_element()
        if e is None:
            raise NoCumple('no encuentro el campo «%s». Se ven: %s' % (q, ', '.join(self.elementos())))
        return e

    def escribe(self, campo, valor):
        """Rellena un campo por su etiqueta: texto, numero, fecha, lista, casilla o zona de texto."""
        e, v = self._campo(campo), str(valor)
        etiqueta, tipo = e.evaluate('e=>e.tagName'), (e.get_attribute('type') or 'text').lower()
        if etiqueta == 'SELECT':
            ops = e.evaluate('e=>[...e.options].map(o=>[o.value,o.text])')
            ok = [o for o in ops if llano(o[1]) == llano(v)] or [o for o in ops if llano(v) in llano(o[1]) or o[0] == v]
            if not ok:
                raise NoCumple('en «%s» no esta la opcion «%s». Hay: %s' % (campo, v, [o[1] for o in ops]))
            e.select_option(value=ok[0][0], timeout=8000)
        elif tipo in ('checkbox', 'radio'):
            e.set_checked(bool(valor), timeout=8000)
        elif tipo == 'date':
            m = re.match(r'^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$', v)
            e.fill('%s-%02d-%02d' % (m[3], int(m[2]), int(m[1])) if m else v)
        elif tipo == 'number' and not re.match(r'^-?\d*\.?\d*$', v):
            # En un campo numerico el navegador admite la coma decimal segun el idioma.
            e.click(timeout=8000)
            e.fill('', timeout=8000)
            self.page.keyboard.type(v.replace(',', '.'))
        elif tipo == 'file':
            e.set_input_files(v, timeout=8000)
        else:
            e.fill(v, timeout=8000)         # de fabrica son 30 s por cada campo que no se puede escribir
        return self

    def pulsa(self, que):
        """Pulsa un boton, enlace o pestaña por su texto (o por su title o aria-label)."""
        e = self.page.query_selector(que) if _es_selector(que) else self.page.evaluate_handle(_JS_BOTON, que).as_element()
        if e is None:
            try:
                e = self.page.get_by_text(que, exact=False).first.element_handle(timeout=800)
            except Exception:                                          # noqa: BLE001
                e = None
        if e is None:
            raise NoCumple('no encuentro nada que pulsar llamado «%s». Se ven: %s' % (que, ', '.join(self.elementos())))
        _pulsa(e, que)
        return self.espera(450)

    def pulsa_en(self, fila, que):
        """En la fila o tarjeta donde sale el texto `fila`, pulsa `que`: pulsa_en('Cena', 'Borrar')."""
        e = self.page.evaluate_handle(r"""([t,q])=>{const L=s=>(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();const T=L(t),Q=L(q);
          const h=[...document.querySelectorAll('body *')].filter(e=>!e.children.length&&L(e.textContent).includes(T)||e.value&&L(e.value)==T);for(let e of h.reverse()){for(let k=0;k<7&&e&&e!=document.body;k++,e=e.parentElement){const b=[...e.querySelectorAll('button,a,[role=button],input[type=checkbox],[onclick]')].find(x=>[x.innerText,x.title,x.getAttribute('aria-label'),x.value,x.className].some(s=>L(s).includes(Q)));if(b)return b}}return null}""",
                                      [fila, que]).as_element()
        if e is None:
            raise NoCumple('no encuentro «%s» junto a «%s». Se ve: %s' % (que, fila, self.texto()[:400]))
        _pulsa(e, que)
        return self.espera(450)

    def tecla(self, t, veces=1, mantiene=0):
        """tecla('Enter'), tecla('ArrowLeft', veces=3), tecla('Space', mantiene=500) en ms, tecla('Shift+Tab')."""
        t = re.sub(r'\b(Ctrl|Control)\b', 'Control', t)
        for _ in range(veces):
            if '+' in t[:-1]:
                self.page.keyboard.press(t)
                self.espera(30)
                continue
            self.page.keyboard.down(t)
            self.espera(mantiene or 30)
            self.page.keyboard.up(t)
            self.espera(30)
        return self

    def teclea(self, texto):
        self.page.keyboard.type(texto)
        return self

    def toca(self, x, y):
        (self.page.touchscreen.tap if self.movil else self.page.mouse.click)(x, y)
        return self.espera(150)

    def arrastra(self, x1, y1, x2, y2, pasos=12):
        """Con el dedo en el movil y con el raton en el ordenador."""
        pts = [(x1 + (x2 - x1) * i / pasos, y1 + (y2 - y1) * i / pasos) for i in range(pasos + 1)]
        if self.movil:
            c = self.page.context.new_cdp_session(self.page)
            for i, (x, y) in enumerate(pts):
                c.send('Input.dispatchTouchEvent', {'type': 'touchMove' if i else 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
                self.espera(25)
            c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        else:
            self.page.mouse.move(x1, y1)
            self.page.mouse.down()
            for x, y in pts:
                self.page.mouse.move(x, y)
                self.espera(15)
            self.page.mouse.up()
        return self.espera(150)

    def lleva(self, que, a):
        """Coge lo que pone `que` por su texto y lo suelta donde pone `a`: lleva('Comprar pan', 'miércoles'). En el
        movil, manteniendo pulsado. Es como lo hace quien no ha visto el codigo: si solo se mueve cogiendolo
        de un icono, aqui no se mueve."""
        r = self.page.evaluate(_JS_LLEVA, [que, a])
        if isinstance(r, str):
            raise NoCumple(r)
        x1, y1, x2, y2 = r
        if not self.movil:
            return self.arrastra(x1, y1, x2, y2, 16).espera(300)
        c = self.page.context.new_cdp_session(self.page)
        c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x1, 'y': y1}]})
        self.espera(700)
        for i in range(1, 17):
            c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x1 + (x2 - x1) * i / 16, 'y': y1 + (y2 - y1) * i / 16}]})
            self.espera(30)
        c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        return self.espera(500)

    def texto(self):
        """Todo lo que se lee en la pagina, incluido lo que pone el CSS."""
        return ' '.join(self.page.evaluate(
            "()=>{let t=document.body.innerText;for(const e of document.querySelectorAll('body *'))for(const s of ['::before','::after']){const c=getComputedStyle(e,s).content;"
            "if(c&&/^\"./.test(c)&&c.length>3)t+=' '+c.slice(1,-1)}return t}").replace('\xa0', ' ').replace('\u202f', ' ').split())

    def ve(self, t, espera=3000):
        """True si se lee `t`. Espera hasta 3 s y no mira tildes ni mayusculas."""
        fin = time.time() + espera / 1000
        while True:
            if llano(t) in llano(self.texto()):
                return True
            if time.time() > fin:
                return False
            self.espera(150)

    def no_ve(self, t, espera=3000):
        fin = time.time() + espera / 1000
        while llano(t) in llano(self.texto()):
            if time.time() > fin:
                return False
            self.espera(150)
        return True

    def recarga(self):
        self.page.reload()
        return self.espera(500)

    def js(self, codigo):
        """js('document.title') o js('() => localStorage.length')"""
        return normal(self.page.evaluate(codigo))

    def descarga(self, boton):
        """Pulsa y devuelve la ruta del fichero que se baja."""
        with self.page.expect_download(timeout=10000) as d:
            self.pulsa(boton)
        r = os.path.join(copias.MIO, d.value.suggested_filename or 'descarga')
        d.value.save_as(r)
        return r

    def captura(self, nombre='pantalla', entera=False):
        os.makedirs(CAPTURAS, exist_ok=True)
        r = os.path.join(CAPTURAS, re.sub(r'\W+', '-', nombre) + '.png')
        self.page.screenshot(path=r, full_page=entera)
        print('CAPTURA: ' + r, flush=True)
        return r

    def cambia(self, ms=800):
        """True si lo que se ve cambia solo en ese rato. Para juegos y animaciones."""
        a = self.page.screenshot()
        self.espera(ms)
        return a != self.page.screenshot()

    def errores(self):
        return list(self._err) + ['pide fuera de la maquina: ' + u for u in self.fuera]

    def elementos(self):
        return self.page.evaluate(_JS_LISTA)

    def defectos(self):
        """Lo que se ve mal y se puede medir: letra que no se lee, textos y botones tapados, imagenes
        deformadas, pagina que se sale. [] es lo bueno. Mide `comparativa\\mide_web.py` y `texto.js`."""
        r, t = {}, {}
        for que, n in ((r, 'sonda.js'), (t, 'texto.js')):
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), n), encoding='utf-8') as f:
                que.update(self.page.evaluate(f.read()))
        out = ['«%s» no se lee bien: contraste %.1f y hacen falta %.1f' % (m['texto'][:40], m['ratio'], m['pide'])
               for m in sorted(r['contraste_malos'], key=lambda m: m['ratio'])[:8]]
        out += ['«%s» (%s) esta tapado por %s' % (t['texto'][:40], t['etiqueta'], t['lo_tapa'][:60]) for t in r['tapados'][:6]]
        out += ['la imagen %s sale deformada' % (i['src'] or 'sin src') for i in r['imagenes'] if i['deforme']][:4]
        out += ['«%s» esta tapado en parte (%d %%) por %s' % (x['t'], x['parte'], x['quien'][:50]) for x in t['tapado']
                if not any('«%s»' % x['t'] in y and 'tapado' in y for y in out)][:5]
        out += ['dos textos uno encima del otro: «%s» y «%s»' % (x['a'], x['b']) for x in t['encima']
                if not any('«%s»' % x['a'] in y and 'tapado' in y for y in out)][:4]
        out += ['letra de %.1f px, no se lee: %d textos, por ejemplo «%s»' % (x['px'], x['cuantos'], x['t']) for x in t['chica']][:3]
        out += ['la palabra «%s» sale partida en dos renglones: lo de al lado no le deja sitio' % x for x in t['partida']][:3]
        out += ['«%s» sale con el aspecto de fabrica del navegador, sin vestir' % x for x in t['fabrica']][:3]
        if t['encogida']:
            out.append('la pagina sale encogida al %d %%: falta <meta name="viewport" content="width=device-width, initial-scale=1">' % t['encogida'])
        if r['desborde']['hay']:
            out.append('la pagina se sale %d px por la derecha' % (r['desborde']['scrollWidth'] - r['desborde']['clientWidth']))
        return out

    def desborda(self):
        """Pixeles que la pagina se sale por la derecha. 0 es lo bueno."""
        return max(0, self.page.evaluate('()=>document.documentElement.scrollWidth-document.documentElement.clientWidth'))


def abre(ruta='/', ancho=1280, alto=850, movil=False, internet=False, limpio=False):
    """Abre una pagina del programa, un .html del proyecto o una URL. Sin internet salvo que lo pidas.

    `movil=True` usa 390x800 con pantalla tactil. `limpio=True`, un navegador sin nada guardado."""
    from playwright.sync_api import sync_playwright
    e = _plan()
    if not ruta.startswith('http') and not _APP['puerto'] and not int(e.get('puerto') or 0):
        pr = e.get('principal') or ''
        if ruta == '/' and pr.endswith(('.html', '.htm')):
            ruta = pr
        elif not ruta.split('?')[0].endswith(('.html', '.htm')):
            raise RuntimeError("este programa no tiene pagina: es de consola. Se usa con corre('python3 %s ...')" % pr)
    if _NAV['pw'] is None:
        _NAV['pw'] = sync_playwright().start()
        _NAV['b'] = _NAV['pw'].chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    if ruta.startswith('http'):
        url = ruta
    elif ruta.split('?')[0].endswith(('.html', '.htm')) and not _APP['puerto']:
        url = 'file://' + os.path.abspath(ruta.lstrip('/') if not os.path.exists(ruta) else ruta)
    else:
        url = 'http://127.0.0.1:%d/%s' % (_APP['puerto'] or int(_plan().get('puerto') or 0), ruta.lstrip('/'))
    clave = 'movil' if movil else 'mesa'
    cx = None if limpio else _NAV.get(clave)
    if cx is None:
        cx = _NAV['b'].new_context(locale='es-ES', timezone_id='Europe/Madrid', accept_downloads=True, **(
            dict(viewport={'width': 390, 'height': 800}, has_touch=True, is_mobile=True, device_scale_factor=2)
            if movil else dict(viewport={'width': ancho, 'height': alto})))
        if not limpio:
            _NAV[clave] = cx
    fuera = []

    def paso(r):
        u = r.request.url
        if internet or u.startswith(('file:', 'data:', 'blob:', 'about:')) or re.match(r'https?://(127\.0\.0\.1|localhost|0\.0\.0\.0)[:/]', u):
            return r.continue_()
        fuera.append(u)
        r.abort()
    cx.unroute_all()
    cx.route('**/*', paso)
    p = Pagina.__new__(Pagina)
    p.movil = movil
    Pagina.__init__(p, cx, url)
    p.fuera = fuera
    _NAV['paginas'].append(p)
    return p


@atexit.register
def _recoge():
    para()
    for g in _SUELTOS:
        try:
            os.killpg(g, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        if _NAV['b']:
            _NAV['b'].close()
            _NAV['pw'].stop()
    except Exception:                                                  # noqa: BLE001
        pass


# ---------------------------------------------------------------- correr un guion
def como_queda():
    """Lo que se ve mal en la pagina al acabar una prueba que ha ido bien. Antes `defectos()` solo se miraba con la pagina
    recien abierta, vacia: con tareas apuntadas partia las palabras, y nadie lo vio. Cada prueba la deja llena de otra manera."""
    ps = [p for p in _NAV['paginas'] if not p.page.is_closed() and not p.page.url.startswith('about:')]
    if not ps:
        return {}
    p = ps[-1]
    ancho = (p.page.viewport_size or {}).get('width') or 1280
    out = {'en el movil' if ancho < 500 else 'a %d' % ancho: p.defectos()}
    if ancho >= 500:
        p.page.set_viewport_size({'width': 390, 'height': 800})
        out['en el movil'] = p.espera(400).defectos()
    return out


def copia_limpia(destino, de=None):
    """El proyecto tal como se entregaria, en otra carpeta. Sin los datos que el usuario haya guardado usandolo
    (`CAPATAZ_SIN`): si entraran, «la primera vez esta vacio» fallaria sin que nada este roto."""
    import json
    shutil.rmtree(destino, ignore_errors=True)
    copias.copia_arbol(de or TRABAJO, destino, NO_COPIA, ('ENTREGA.md', 'MEMORIA.md', 'AGENTS.md') + PESADAS, set(json.loads(os.environ.get('CAPATAZ_SIN') or '[]')))
    for x in PESADAS:
        if os.path.isdir(os.path.join(TRABAJO, x)):
            os.symlink(os.path.join(TRABAJO, x), os.path.join(destino, x))


def _turno():
    """Un guion cada vez con el programa: con varias sesiones a la vez, dos arrancarian el mismo servidor en el mismo puerto.
    Se espera hasta 290 s; el guion tiene despues sus 300 s."""
    import fcntl
    os.makedirs(copias.MIO, exist_ok=True)
    f, t0 = open(copias.MIO + '/ensayo.turno', 'w'), time.time()
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() - t0 > 290:
                print('EL GUION FALLA: otra prueba lleva 290 s usando el programa; repitelo')
                sys.stdout.flush()
                os._exit(3)
            time.sleep(0.25)
    _NAV['turno'] = f                          # se suelta al acabar el proceso

    def _tarde(*_):
        raise TimeoutError('el guion lleva 300 s')
    signal.signal(signal.SIGALRM, _tarde)
    signal.alarm(300)


def main():
    fijo = '--fijo' in sys.argv
    _turno()
    guion = os.path.abspath([x for x in sys.argv[1:] if x != '--fijo'][0])
    with open(guion, encoding='utf-8') as f:
        codigo = f.read()
    d = copias.MIO + '/ensayo-%d/proyecto' % os.getpid()
    copia_limpia(d, ORIGEN if fijo and ORIGEN and os.path.isdir(ORIGEN) else None)
    if fijo:
        os.makedirs(os.path.dirname(d) + '/tmp', exist_ok=True)
        codigo = re.sub(r'(?<![\w/.-])/tmp(?=[/\'"\s);:,]|$)', os.path.dirname(d) + '/tmp', codigo)
    # Un guion que nombre /work habla del proyecto: aqui es la copia. Sin esto, las pruebas creaban
    # sus ficheros en la carpeta de verdad (/work/c1_test, c2_test...).
    codigo = re.sub(r'(?<![\w/.-])(%s|/work)(?=[/\'"\s);:,]|$)' % re.escape(TRABAJO), d, codigo)
    os.chdir(d)
    sys.path.insert(0, d)
    g = dict(globals(), __name__='__guion__', __file__=guion)
    cod = 0
    try:
        import ast
        arbol = ast.parse(codigo, 'guion')
        exec(compile(arbol, 'guion', 'exec'), g)                       # noqa: S102
        if fijo and not _MIRADO[0] and not any(isinstance(x, ast.Assert) for x in ast.walk(arbol)):
            print('EL GUION NO COMPRUEBA NADA: usa el programa, pero no hay ningun cumple() ni igual(). Asi saldria bien siempre.')
            cod = 3
        else:
            print('BIEN: se cumple')
            if os.environ.get('CAPATAZ_VISTO'):
                import json
                try:
                    print('VISTO: ' + json.dumps(como_queda(), ensure_ascii=False))
                except Exception as e:                                 # noqa: BLE001
                    print('VISTO: {}  ' + type(e).__name__)
    except NoCumple as e:
        print('NO CUMPLE: %s' % e)
        cod = 1
    except SystemExit as e:
        cod = e.code if isinstance(e.code, int) else (1 if e.code else 0)
    except AssertionError as e:
        print('NO CUMPLE: %s' % (e or 'assert'))
        cod = 1
    except BaseException as e:                                         # noqa: BLE001
        import traceback
        tb = [x for x in traceback.extract_tb(e.__traceback__) if x.filename == 'guion']
        print('EL GUION FALLA en la linea %s: %s: %s' % (tb[-1].lineno if tb else '?', type(e).__name__, str(e)[:700]))
        cod = 3
    finally:
        for p in _NAV['paginas']:
            if cod and p.errores():
                print('Errores en la pagina: ' + ' | '.join(p.errores()[:5]))
        if cod and _NAV['paginas']:               # que se veia: sin esto hay que adivinar el motivo
            try:
                print('En la pagina se leia: ' + _NAV['paginas'][-1].texto()[:500])
            except Exception:                                          # noqa: BLE001
                pass
        if cod and registro(600).strip():
            print('Lo ultimo que escribio el programa:\n' + registro(600).strip())
        _recoge()
        atexit.unregister(_recoge)
        os.chdir('/')
        shutil.rmtree(os.path.dirname(d), ignore_errors=True)
        if os.path.exists(LOG):
            os.remove(LOG)
    sys.stdout.flush()
    os._exit(cod)


if __name__ == '__main__':
    main()
