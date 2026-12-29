# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES       buscar en internet y leer paginas, para el agente
  trae()       una URL, con su tipo y su texto
  a_texto()    una pagina sin menus, anuncios ni codigo
  busca()      resultados de un buscador sin clave: titulo, direccion y resumen
  lee()        una pagina, un README de GitHub o un JSON, en texto

---

Sin buscador, el agente se inventaba las direcciones: pidio cinco veces un
repositorio que no existe y siete un fichero en la rama que no era.

    python3 red.py busca "servidor http python websockets"
    python3 red.py lee https://github.com/usuario/proyecto
"""
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

CABECERAS = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0',
             'Accept-Language': 'es-ES,es;q=0.9,en;q=0.7'}


def trae(url, datos=None, limite=25):
    r = urllib.request.Request(url, data=datos, headers=CABECERAS)
    with urllib.request.urlopen(r, timeout=limite) as f:
        b = f.read(6_000_000)
        return f.headers.get_content_type(), b.decode(f.headers.get_content_charset() or 'utf-8', 'replace')


def a_texto(h):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(h, 'lxml')
    for e in s(['script', 'style', 'noscript', 'svg', 'nav', 'footer', 'form', 'iframe', 'aside']):
        e.decompose()
    raiz = s.find('main') or s.find('article') or s.body or s
    for p in raiz('pre'):
        p.replace_with('\n```\n%s\n```\n' % p.get_text())
    for e in raiz(['p', 'div', 'li', 'tr', 'br', 'section', 'dt', 'dd', 'blockquote'] + ['h%d' % i for i in range(1, 7)]):
        e.append('\n')             # el salto va en los bloques; una palabra en negrita no parte la frase
    t = re.sub(r'[ \t]+', ' ', raiz.get_text(''))
    return (s.title.get_text(strip=True) + '\n\n' if s.title else '') + re.sub(r'\n\s*\n\s*\n+', '\n\n', t).strip()


def _duck(q):
    from bs4 import BeautifulSoup
    _, h = trae('https://html.duckduckgo.com/html/', urllib.parse.urlencode({'q': q, 'kl': 'es-es'}).encode())
    out = []
    for r in BeautifulSoup(h, 'lxml').select('.result'):
        a, s = r.select_one('.result__a'), r.select_one('.result__snippet')
        if not a or 'result--ad' in (r.get('class') or []):
            continue
        u = a.get('href', '')
        m = re.search(r'[?&]uddg=([^&]+)', u)
        out.append((a.get_text(' ', strip=True), urllib.parse.unquote(m[1]) if m else u, s.get_text(' ', strip=True) if s else ''))
    return out


def _bing(q):
    from bs4 import BeautifulSoup
    _, h = trae('https://www.bing.com/search?setlang=es&q=' + urllib.parse.quote(q))
    out = []
    for r in BeautifulSoup(h, 'lxml').select('li.b_algo'):
        a, s = r.select_one('h2 a'), r.select_one('.b_caption p')
        if a:
            out.append((a.get_text(' ', strip=True), a.get('href', ''), s.get_text(' ', strip=True) if s else ''))
    return out


def busca(q):
    quejas = []
    for motor in (_duck, _bing):
        try:
            r = motor(q)
            if r:
                return '\n\n'.join('%d. %s\n   %s\n   %s' % (i, t, u, html.unescape(s)[:300]) for i, (t, u, s) in enumerate(r[:8], 1))
            quejas.append(motor.__name__[1:] + ': sin resultados')
        except Exception as e:                                         # noqa: BLE001
            quejas.append('%s: %s' % (motor.__name__[1:], e))
    raise SystemExit('No he podido buscar (%s). Si sabes la direccion, usa lee_web; para un repositorio, '
                     '«git ls-remote https://github.com/usuario/proyecto».' % '; '.join(quejas))


def lee(url, desde=0):
    m = re.match(r'https?://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$', url)
    if m:                      # un repositorio: su ficha, sus ficheros y su README, con la rama buena
        api = 'https://api.github.com/repos/%s/%s' % m.groups()
        d = json.loads(trae(api)[1])
        rama = d['default_branch']
        arbol = json.loads(trae('%s/git/trees/%s?recursive=1' % (api, rama))[1]).get('tree', [])
        fs = [x['path'] for x in arbol if x['type'] == 'blob']
        leeme = next((x for x in fs if re.match(r'readme(\.\w+)?$', x, re.I)), None)
        t = trae('https://raw.githubusercontent.com/%s/%s/%s/%s' % (*m.groups(), rama, leeme))[1] if leeme else '(sin README)'
        t = 'Repositorio %s · rama «%s» · %d ficheros · %d KB\n%s\nPara traerlo: git clone %s\n\nFicheros: %s\n\n%s' % (
            d['full_name'], rama, len(fs), d['size'], d.get('description') or '', d['clone_url'], ', '.join(fs[:80]), t)
    else:
        tipo, t = trae(url)
        if 'html' in tipo:
            t = a_texto(t)
    n = 13000
    trozo = t[desde:desde + n]
    return trozo + ('\n\n[Sigue. Van %d de %d caracteres: llama otra vez con desde=%d]' % (desde + n, len(t), desde + n) if len(t) > desde + n else '')


if __name__ == '__main__':
    try:
        print(busca(sys.argv[2]) if sys.argv[1] == 'busca' else lee(sys.argv[2], int(float((sys.argv + ['0'])[3]))))
    except urllib.error.HTTPError as e:
        raise SystemExit('%s contesta %d (%s). Esa direccion no vale: busca la buena, no la adivines.' % (sys.argv[2], e.code, e.reason))
    except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
        raise SystemExit('No se puede leer %s: %s' % (sys.argv[2], e))
