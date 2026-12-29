# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES         la vara fija: lo que tiene que cumplir cualquier entrega, se pida lo que se pida
  ficheros()     los del proyecto que son del agente (no lo instalado ni lo apartado)
  sintaxis()     el error de sintaxis de un fichero, o ''
  falsos()       ficheros vacios, paginas de error guardadas como si fueran datos, imitaciones
  en_frio()      arranca una copia limpia como la abriria el usuario y mira la pagina
  main()         linea de comandos

---

Cada punto viene de un fallo visto en las sesiones del agente:
tres `.gguf` de 0 bytes creados para que «existieran», un `start.ps1` que decia «404: Not
Found», un `.ps1` reescrito con los mismos 6 errores de sintaxis, y un simulador que
anunciaba «ALL SERVICES OPERATIONAL». Esto no lo juzga un modelo: se mide.

    python3 fija.py                    todo; una linea JSON por fallo
    python3 fija.py --fichero x.py     solo la sintaxis de ese fichero
"""
import json
import os
import re
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import ensayo                                                          # noqa: E402

SALTA = {'.git', 'node_modules', 'viejo', '__pycache__', '.pytest_cache', '.encargo', '.py', '.venv',
         'venv', 'dist', 'build'}
TEXTO = ('.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.html', '.htm', '.css', '.json', '.sh', '.ps1',
         '.bat', '.cmd', '.yaml', '.yml', '.toml', '.md', '.txt', '.sql', '.svg', '.xml', '.csv')
CODIGO = ('.py', '.js', '.mjs', '.ts', '.html', '.sh', '.ps1')
# «TODO» solo en mayusculas, al empezar un comentario y sin seguir como una frase en español:
# «Con --deshacer todo vuelve a su sitio» costo un arreglo entero de algo que estaba bien.
A_MEDIAS = re.compile(
    r'(#|//|/\*|<!--)\s*TODO\b(?!\s+(lo|el|la|los|las|esto|eso|se|va|a|en|es|est[aá]|queda|[A-ZÁÉÍÓÚÑ]{3,})\b)|(#|//|/\*|<!--)\s*(FIXME|XXX)\b|NotImplementedError'
    r'|(?i:lorem ipsum|\bnot implemented|sin implementar|por implementar'
    r'|implementar (m[aá]s tarde|despu[eé]s)|aqu[ií] ir[ií]a|your code here|\bmock(ed)?_?\b'
    r'|(datos?|respuestas?) (simulad|fals[oa]|de mentira)|simula(mos|r)? (la respuesta|el servidor|los datos))')
ERROR_GUARDADO = re.compile(r'^(404: Not Found|\{"message":\s*"Not Found"|<\?xml[^>]*><Error>|Not Found$|429: Too Many)')


def ficheros(raiz):
    for d, ds, fs in os.walk(raiz):
        ds[:] = sorted(x for x in ds if x not in SALTA)
        for f in sorted(fs):
            yield os.path.join(d, f)


def _ejecuta(orden, limite=40):
    try:
        p = subprocess.run(orden, capture_output=True, text=True, errors='replace', timeout=limite)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 0, ''


def _js(ruta, texto_error=None):
    c, o = _ejecuta(['node', '--check', ruta])
    if c == 0:
        return ''
    o = ' '.join(o.split('\n    at ')[0].split())
    return (o.replace(ruta, texto_error) if texto_error else o)[:300]


def _html(ruta, s):
    """Cada <script> escrito dentro se comprueba por separado, con sus lineas en su sitio."""
    malos = []
    for n, m in enumerate(re.finditer(r'<script(?![^>]*\bsrc\s*=)([^>]*)>(.*?)</script>', s, re.S | re.I)):
        if re.search(r'type\s*=\s*["\'](?!text/javascript|module|application/javascript)', m[1], re.I):
            continue
        if '{{' in m[2] or '{%' in m[2]:             # una plantilla: lo completa el servidor antes de enviarla
            continue
        t = ensayo.copias.MIO + '/fija-%d-%d.%s' % (os.getpid(), n, 'mjs' if 'module' in m[1] else 'js')
        with open(t, 'w', encoding='utf-8') as f:
            f.write('\n' * s[:m.start(2)].count('\n') + m[2])
        e = _js(t, os.path.basename(ruta))
        os.remove(t)
        if e:
            malos.append(e)
    if s.lower().count('<script') != s.lower().count('</script>'):
        malos.append('hay un <script> sin cerrar')
    return ' | '.join(malos)


def _powershell(ruta):
    g = ('$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($env:F,[ref]$t,[ref]$e);'
         "$e | Select-Object -First 6 | ForEach-Object { 'linea ' + $_.Extent.StartLineNumber + ': ' + $_.Message }")
    p = subprocess.run(['pwsh', '-NoProfile', '-NonInteractive', '-Command', g], capture_output=True, text=True,
                       env=dict(os.environ, F=ruta), timeout=60)
    return ' | '.join(p.stdout.strip().splitlines())[:500]


def sintaxis(ruta):
    """'' si el fichero se puede leer como lo que dice ser."""
    ext = os.path.splitext(ruta)[1].lower()
    try:
        with open(ruta, encoding='utf-8') as f:
            s = f.read()
    except UnicodeDecodeError as e:
        return 'no es UTF-8 (byte %d)' % e.start if ext in TEXTO else ''
    except OSError as e:
        return str(e)
    if ext == '.py':
        try:
            compile(s, ruta, 'exec')
        except SyntaxError as e:
            return 'linea %s: %s: %s' % (e.lineno, e.msg, (e.text or '').strip()[:120])
        c, o = _ejecuta(['ruff', 'check', '--isolated', '--no-cache', '--quiet', '--output-format', 'concise',
                         '--select', 'F821,F823,F632,E9', ruta])
        quejas = [x.partition(':')[2].strip() for x in o.splitlines()[:6]]
        return 'nombres sin definir: ' + ' | '.join(quejas) if c else ''
    if ext in ('.js', '.mjs', '.cjs'):
        return _js(ruta)
    if ext == '.json':
        try:
            json.loads(s)
        except ValueError as e:
            return str(e)
    if ext in ('.yaml', '.yml'):
        import yaml
        try:
            list(yaml.safe_load_all(s))
        except yaml.YAMLError as e:
            return ' '.join(str(e).split())[:250]
    if ext == '.sh':
        c, o = _ejecuta(['bash', '-n', ruta])
        return o[:250] if c else ''
    if ext == '.ps1':
        return _powershell(ruta)
    if ext in ('.html', '.htm'):
        return _html(ruta, s)
    return ''


def falsos(raiz, nuevos=None):
    """Lo que aparenta estar hecho y no lo esta."""
    out = []
    for p in ficheros(raiz):
        r = os.path.relpath(p, raiz)
        if os.path.islink(p) or (nuevos is not None and r not in nuevos) or r in ('ENTREGA.md', 'MEMORIA.md', 'AGENTS.md'):
            continue
        n, base = os.path.getsize(p), os.path.basename(p)
        if n == 0 and base not in ('__init__.py', '.gitkeep', '.nojekyll', 'py.typed'):
            out.append('%s esta vacio (0 bytes). Si hace falta de verdad, consiguelo; si no, quitalo.' % r)
            continue
        if n < 4000:
            with open(p, 'rb') as f:
                t = f.read().decode('utf-8', 'replace').strip()
            if ERROR_GUARDADO.match(t):
                out.append('%s no tiene su contenido: guardaste la pagina de error «%s».' % (r, t[:40]))
                continue
        de_prueba = re.search(r'(^|/)(test|prueba|spec)', r, re.I)
        if os.path.splitext(p)[1].lower() in CODIGO and n < 2_000_000 and not de_prueba:
            with open(p, encoding='utf-8', errors='replace') as f:
                for i, linea in enumerate(f, 1):
                    if A_MEDIAS.search(linea):
                        out.append('%s, linea %d, parece a medias o simulado: «%s»' % (r, i, linea.strip()[:110]))
                        break
    return out


def _mira_pagina(donde):
    out = []
    p = ensayo.abre(donde, limpio=True)
    p.espera(1200)
    if p.errores():
        out.append('al abrir la pagina hay errores: ' + ' | '.join(p.errores()[:5]))
    if len(p.texto()) < 3 and not p.js("()=>document.querySelectorAll('canvas,svg,img,video').length"):
        out.append('la pagina sale en blanco')
    GRAVE = re.compile(r'tapado|uno encima del otro|contraste [12][.]|sale partida')          # lo leve, al adversario
    feos = [x for x in p.defectos() if GRAVE.search(x)]
    if feos:
        out.append('en la pagina, a 1280: ' + '; '.join(feos[:4]))
    if p.desborda() > 2:
        out.append('a 1280 de ancho la pagina se sale %d px por la derecha' % p.desborda())
    m = ensayo.abre(donde, movil=True, limpio=True)
    m.espera(800)
    if m.desborda() > 2:
        out.append('en el movil (390 de ancho) la pagina se sale %d px por la derecha' % m.desborda())
    feos = [x for x in m.defectos() if GRAVE.search(x) and x not in feos]
    if feos:
        out.append('en la pagina, en el movil (390 de ancho): ' + '; '.join(feos[:4]))
    if not (p.js('()=>document.title') or '').strip():
        out.append('la pagina no tiene <title>')
    if not p.js("()=>!!document.querySelector('meta[name=viewport]')"):
        out.append('falta <meta name="viewport">: en el movil se vera en pequeño')
    return out


def en_frio(e):
    """Arranca una copia limpia, como haria el usuario el primer dia."""
    out = []
    prin, arr, puerto = e.get('principal') or '', e.get('arranque') or '', int(e.get('puerto') or 0)
    d = ensayo.copias.MIO + '/frio-%d/proyecto' % os.getpid()
    ensayo.copia_limpia(d)
    os.chdir(d)
    try:
        if prin and not os.path.exists(prin):
            return ['no existe el fichero principal, %s. En la carpeta hay: %s'
                    % (prin, ', '.join(sorted(os.listdir('.'))[:15]))]
        if puerto:
            ensayo.arranca(arr, puerto)
            out += _mira_pagina('/')
        elif prin.endswith(('.html', '.htm')):
            out += _mira_pagina(prin)
        elif arr:
            s = ensayo.corre(re.split(r'\s+[<\[A-Z]', arr)[0] + ' --help', limite=25)
            if 'Traceback (most recent call last)' in s.texto:
                out.append('«%s --help» acaba en un error de Python:\n%s' % (arr, s.texto[-500:]))
    except ensayo.NoCumple as x:
        out.append(str(x))
    except Exception as x:                                             # noqa: BLE001
        out.append('no se puede abrir: %s: %s' % (type(x).__name__, ' '.join(str(x).split())[:300]))
    finally:
        ensayo._recoge()
        os.chdir('/')
        ensayo.shutil.rmtree(os.path.dirname(d), ignore_errors=True)
    return out


def main():
    if len(sys.argv) > 2 and sys.argv[1] == '--fichero':
        e = sintaxis(sys.argv[2])
        print(e)
        sys.stdout.flush()
        os._exit(1 if e else 0)
    raiz, fallos, nuevos = ensayo.TRABAJO, [], None
    if os.environ.get('CAPATAZ_NUEVOS'):
        with open(os.environ['CAPATAZ_NUEVOS'], encoding='utf-8') as f:
            nuevos = set(json.load(f))
    for p in ficheros(raiz):
        r = os.path.relpath(p, raiz)
        if os.path.splitext(p)[1].lower() in TEXTO and not os.path.islink(p) and (nuevos is None or r in nuevos):
            s = sintaxis(p)
            if s:
                fallos.append('%s tiene errores de sintaxis: %s' % (r, s))
    fallos += falsos(raiz, nuevos)
    fallos += en_frio(ensayo._plan())
    for f in fallos:
        print(json.dumps(f, ensure_ascii=False))
    sys.stdout.flush()
    os._exit(1 if fallos else 0)


if __name__ == '__main__':
    main()
