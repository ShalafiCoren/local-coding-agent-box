# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES      lo del usuario no se toca: el y el agente cambian la misma carpeta a la vez
  escribe(), lee()  un fichero de texto
  DESDE_WINDOWS  lo que hace el usuario en cada turno, desde Windows, mientras la sesion trabaja
  dentro()    en la caja: el capataz de verdad con sesiones de mentira que ensucian a proposito
  fuera()     en Windows: prepara la carpeta, lanza la caja y hace los turnos

---

Una revision del codigo encontro que el capataz se llevaba ficheros del usuario al deshacer
lo que ensuciaba un examinador, y que trataba sus datos guardados como restos de pruebas. Aqui pasa
lo que no puede volver a pasar. Los cambios «del usuario» se hacen desde Windows de verdad: hechos desde
la caja no probarian nada, porque lo que se comprueba es que el capataz distingue unos de otros.

    python -P prueba_suyo.py                 # desde Windows
    python -P prueba_suyo.py --rompe todo    # el control: como si todo lo hubiera tocado el agente
    python -P prueba_suyo.py --rompe datos   # el control: sin saber cuales son sus datos
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(tempfile.gettempdir(), 'prueba-suyo')       # en Windows: la carpeta que se monta en la caja


def escribe(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(t)


def lee(p):
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None


DESDE_WINDOWS = {
    'construye': lambda w: escribe(w + r'\factura.pdf', 'PDF del usuario'),
    'examina': lambda w: (escribe(w + r'\hoja.csv', 'cambiada por el usuario a mitad'), escribe(w + '\\foto nueva ñ (1).jpg', 'foto del usuario')),
    'empeora': lambda w: escribe(w + r'\hoja.csv', 'cambiada por el usuario otra vez'),
    'deja_entrada': lambda w: escribe(w + r'\entrada.csv', 'a;1'),
}


def fuera():
    sys.path.insert(0, os.path.dirname(AQUI))
    import ajustes                       # el wslc y la imagen; solo en Windows: dentro de la caja no esta
    shutil.rmtree(BASE, ignore_errors=True)
    w = BASE + r'\work'
    for r, t in (('informe.csv', 'informe del usuario'), ('hoja.csv', 'hoja del usuario'), ('viejo.py', 'print("programa del usuario")\n'), ('sub\\apuntes.txt', 'apuntes'),
                 ('proyecto\\main.py', 'print("main")\n'), ('proyecto\\.git\\HEAD', 'ref: refs/heads/main'), ('proyecto\\node_modules\\x.js', '1')):
        escribe(os.path.join(w, r), t)
    with open(w + r'\video.mp4', 'wb') as f:
        f.truncate(60 << 20)
    for d in ('encargo', 'm', 'agente'):
        os.makedirs(os.path.join(BASE, d))
    fin = threading.Event()

    def turnos():
        while not fin.wait(0.2):
            for x in os.listdir(BASE + r'\m'):
                if x.startswith('pide-'):
                    DESDE_WINDOWS[x[5:]](w)
                    os.rename(os.path.join(BASE, 'm', x), os.path.join(BASE, 'm', 'hecho-' + x[5:]))
    h = threading.Thread(target=turnos, daemon=True)
    h.start()
    r = subprocess.call([ajustes.WSLC, 'run', '--rm', '--name', 'caja-9-solo-suyo-%d' % os.getpid(), '-v', w + ':/work', '-v', BASE + r'\encargo:/encargo', '-v', BASE + r'\m:/m', '-v', BASE + r'\agente:/agente',
                         '-v', AQUI + ':/caja/capataz:ro', '-e', r'CAJA_ENCARGO=C:\donde\sea', ajustes.IMAGEN, 'python3', '-u', '/caja/capataz/prueba_suyo.py', '--dentro'] + sys.argv[1:])
    fin.set()
    h.join()
    return r


def dentro():
    sys.path.insert(0, AQUI)
    import capataz
    import testigo
    casos, W = [], '/work/'

    def anota(que, ok, dato: object = ''):
        casos.append(bool(ok))
        print('  %s %s%s' % ('OK   ' if ok else 'FALLA', que, '  [%s]' % str(dato)[:260] if not ok else ''), flush=True)

    def pesa(p):
        return os.path.getsize(p) if os.path.exists(p) else -1

    def turno(n):
        """El usuario hace lo suyo, desde Windows, ahora mismo."""
        open('/m/pide-' + n, 'w').close()
        t0 = time.time()
        while not os.path.exists('/m/hecho-' + n):
            assert time.time() - t0 < 30, 'Windows no contesta'
            time.sleep(0.1)

    class Ses(capataz.Sesiones):
        """Una sesion que hace lo que se le diga. Lo demas (el reloj, lo suspendido), como el de verdad."""
        hace = None

        def __init__(self):
            super().__init__(lambda _t: None)

        def prepara(self):
            pass

        def lanza(self, papel, sistema, encargo, **k):
            self.n += 1
            self.entorno = k.get('entorno')
            self.hace()
            return {'texto': 'hecho', 'entregas': [], 'fin': 'normal', 'llamadas': 1, 'queja': '', 'segundos': 1, 'etiqueta': 'x'}

    def nuevo_capataz():
        c = capataz.Capataz()
        c.ses = Ses()
        c.ses.n = c.e.get('sesiones', 0)
        c.testigo = testigo.Testigo('/work', capataz.NO_VERSION)
        if 'todo' in sys.argv:
            c.testigo.recoge = lambda: (lambda r: True)
        if 'datos' in sys.argv:
            c._busca_datos = lambda producto: []
        return c

    def sesion(c, papel, hace):
        c.ses.hace = hace
        return c.sesion(papel, 'x')

    def restos():
        return [f for _, _, fs in os.walk('/encargo/restos') for f in fs]

    c = nuevo_capataz()
    anota('el testigo ve', not c.testigo.ciego)
    c.nuevo('arregla este programa')
    c.e['plan'] = {'titulo': 'X', 'resumen': 'x', 'criterios': [], 'entregable': {'tipo': 'ordenes', 'principal': 'app.py', 'arranque': 'python3 app.py', 'puerto': 0}}
    est = '/encargo/versiones/como-estaba-1/'
    anota('antes de empezar hay copia de todo lo suyo, tambien del video', lee(est + 'viejo.py') and lee(est + 'proyecto/main.py') and pesa(est + 'video.mp4') == 60 << 20, os.listdir(est))

    def construye():
        escribe(W + 'app.py', 'v1')
        escribe(W + 'viejo.py', 'arreglado por el agente')
        os.remove(W + 'sub/apuntes.txt')
        turno('construye')
    sesion(c, 'constructor', construye)
    anota('sabe lo que ha hecho el agente', c.hechos() == {'app.py', 'viejo.py', 'sub/apuntes.txt'}, c.hechos())
    anota('lo que el usuario deja mientras se construye no es del agente', 'factura.pdf' not in c.hechos() and lee(W + 'factura.pdf') == 'PDF del usuario')

    # ---- un examinador que ensucia, y el usuario trabajando a la vez
    c.copia('antes-de-examinar')
    c.copia('mejor')

    def ensucia():
        escribe(W + 'app.py', 'roto por el examinador')
        escribe(W + 'proyecto/main.py', 'roto por el examinador')
        escribe(W + 'basura.txt', 'x')
        escribe(W + 'cosas/de/prueba.txt', 'x')
        os.remove(W + 'informe.csv')
        turno('examina')
    sesion(c, 'examinador', ensucia)
    c.limpia_examen()
    anota('el programa vuelve a como estaba', lee(W + 'app.py') == 'v1' and lee(W + 'proyecto/main.py') == 'print("main")\n', lee(W + 'app.py'))
    anota('lo que borro el examinador, tambien', lee(W + 'informe.csv') == 'informe del usuario')
    anota('su basura se aparta, no se borra', not os.path.exists(W + 'basura.txt') and not os.path.exists(W + 'cosas') and {'basura.txt', 'prueba.txt'} <= set(restos()), restos())
    anota('la hoja que el usuario estaba cambiando se queda como el la dejo', lee(W + 'hoja.csv') == 'cambiada por el usuario a mitad', lee(W + 'hoja.csv'))
    anota('la foto que dejo a mitad sigue ahi', lee(W + 'foto nueva ñ (1).jpg') == 'foto del usuario', os.listdir(W))
    anota('el .git y el node_modules de dentro no se tocan', lee(W + 'proyecto/.git/HEAD') and lee(W + 'proyecto/node_modules/x.js'))
    anota('el video pesado sigue, y no se copia en cada paso', pesa(W + 'video.mp4') == 60 << 20 and not os.path.exists('/encargo/versiones/antes-de-examinar/video.mp4'))

    # ---- el ultimo arreglo empeora y se vuelve a la mejor version
    def empeora():
        escribe(W + 'app.py', 'v2 peor')
        escribe(W + 'de_mas.py', 'x')
        turno('empeora')
    sesion(c, 'constructor', empeora)
    c.vuelve_a('mejor')
    anota('vuelve la mejor version del programa', lee(W + 'app.py') == 'v1' and not os.path.exists(W + 'de_mas.py'))
    anota('y la otra queda en restos', any(lee(os.path.join(d, f)) == 'v2 peor' for d, _, fs in os.walk('/encargo/restos') for f in fs))
    anota('sin tocar lo que el usuario cambio entre tanto', lee(W + 'hoja.csv') == 'cambiada por el usuario otra vez' and lee(W + 'factura.pdf') == 'PDF del usuario')
    parte = '\n'.join(c._lo_suyo())
    anota('el parte dice que falta un fichero suyo y donde esta la copia', 'apuntes.txt' in parte and r'C:\donde\sea\versiones\como-estaba-1' in parte and 'viejo.py' in parte and 'hoja.csv' not in parte, parte)

    # ---- se corta la luz construyendo, y se retoma
    def se_corta():
        escribe(W + 'app.py', 'v3')
        raise KeyboardInterrupt
    try:
        sesion(c, 'constructor', se_corta)
    except KeyboardInterrupt:
        pass
    with open('/encargo/estado.json', 'w') as f:
        f.write('{"pedidos": ["a med')
    c = nuevo_capataz()
    anota('con el estado roto usa el anterior', c.e.get('pedidos') == ['arregla este programa'], list(c.e))
    c.e['foto_sesion'] = dict(c.e.get('foto_sesion') or {}, **{'app.py': 'otra'})
    c.sigue()
    anota('y al seguir sabe que lo de la sesion cortada es del agente', 'app.py' in c.hechos(), c.hechos())

    # ---- entregado, el usuario lo usa una semana, y pide otra cosa
    escribe(W + 'app.py', "import sqlite3; BASE = 'gastos.db'; AJUSTES = 'ajustes.json'\n")
    c.e.update(terminado=True, producto=c.arbol(), entregables=[{'principal': 'app.py'}], fin=time.time())
    c.guarda()
    escribe(W + 'gastos.db', 'una semana de gastos')       # lo guarda el programa, desde su caja
    escribe(W + 'ajustes.json', '{"mes": 12}')
    escribe(W + 'compra.md', 'pan')                          # un texto que le pidio al agente en la conversacion
    turno('deja_entrada')
    c = nuevo_capataz()
    c.nuevo('que se pueda importar entrada.csv')
    anota('sabe que son datos guardados: la base y los ajustes', sorted(c.e['datos']) == ['ajustes.json', 'gastos.db'], c.e['datos'])

    def usa_la_base():
        escribe(W + 'gastos.db', 'machacada por el constructor')
        escribe(W + 'gastos.db-wal', 'x')
        escribe(W + 'app.py', "BASE = 'gastos.db'; AJUSTES = 'ajustes.json'  # v4\n")
        escribe(W + 'compra.md', 'pan y leche')
    sesion(c, 'constructor', usa_la_base)
    anota('los datos del usuario quedan como estaban', lee(W + 'gastos.db') == 'una semana de gastos' and not os.path.exists(W + 'gastos.db-wal'), lee(W + 'gastos.db'))
    anota('y lo que si tenia que cambiar, cambia', 'v4' in lee(W + 'app.py') and lee(W + 'compra.md') == 'pan y leche')
    c.fija = lambda: []
    c.quita_restos()
    anota('al quitar restos no se los lleva', lee(W + 'gastos.db') == 'una semana de gastos' and lee(W + 'ajustes.json'))
    c.copia('antes-de-examinar')
    p = {'id': 'C9', 'guion': "import os\ncumple(not os.path.exists('gastos.db'), 'la prueba ve los gastos del usuario')\ncumple(os.path.exists('entrada.csv'), 'falta el csv que dejo')\ncumple(os.path.exists('compra.md'), 'falta compra.md')"}
    anota('las pruebas corren sin sus datos y con lo que dejo para usar', c.pasa(p), p.get('salida'))
    p = {'id': 'C9', 'guion': "print('FALLA: no sale')"}
    anota('un guion que no comprueba nada no vale', not c.pasa(p) and 'NO COMPRUEBA NADA' in p['salida'], p)

    # ---- entregado con un fallo, lo usa, y escribe /retoma
    c.e.update(terminado=True, producto=[r for r in c.arbol() if r not in c.e['datos']], fin=time.time(), pruebas=[{'id': 'F1', 'titulo': 'x', 'ok': False, 'guion': '', 'imposible': True, 'intentos': 7}])
    escribe(W + 'gastos.db', 'dos semanas de gastos')
    c.guarda()
    c = nuevo_capataz()
    anota('/retoma reabre y sus datos siguen siendo suyos', c.reabre() and 'gastos.db' in c.e['datos'] and not c.e['pruebas'][0].get('imposible'), c.e.get('datos'))
    c.fija = lambda: []
    c.quita_restos()
    sesion(c, 'constructor', usa_la_base)
    anota('y no los pierde', lee(W + 'gastos.db') == 'dos semanas de gastos', lee(W + 'gastos.db'))
    print('%d de %d' % (sum(casos), len(casos)), flush=True)
    os._exit(0 if all(casos) else 1)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')          # type: ignore
    if '--dentro' in sys.argv:
        dentro()
    sys.exit(fuera())
