# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES         copiar un proyecto entero sin que falle en una carpeta de Windows montada
  CACHES         lo que dejan las herramientas y nadie quiere copiar
  MIO            donde el capataz guarda lo suyo dentro de la caja; /tmp es del agente
  copia_arbol()  ficheros, carpetas y enlaces; devuelve lo que no ha podido copiar
  sustituye()    pone un fichero en el sitio de otro de golpe, o no lo pone

---

`shutil.copytree` falla entre dos carpetas de Windows montadas en la caja: copia
todos los ficheros y despues da «Permission denied» al copiar los atributos de las carpetas.
Medido: de /tmp al montaje va bien, y del montaje al montaje no. Paro el segundo encargo real
a los 22 minutos. Mis pruebas no lo vieron porque copiaban dentro del contenedor.

Y `MIO` no es /tmp: ese mismo dia el constructor limpio /tmp entero entre prueba y prueba, con todo
el derecho, y se llevo la copia en la que estaba corriendo y la configuracion de las sesiones.
"""
import os
import shutil

MIO = os.environ.get('CAPATAZ_TMP', '/var/capataz')
if os.name == 'posix':
    os.makedirs(MIO, exist_ok=True)
CACHES = ('__pycache__', '.pytest_cache', '.ruff_cache', '.mypy_cache', '.cache')


def copia_arbol(de, a, fuera=(), fuera_arriba=(), salta=(), _ruta=''):
    """`fuera` no se copia en ninguna carpeta; `fuera_arriba`, solo en la primera; `salta`, rutas
    enteras desde `de` («datos/gastos.db»)."""
    os.makedirs(a, exist_ok=True)
    fallos = []
    with os.scandir(de) as xs:
        for x in sorted(xs, key=lambda y: y.name):
            r = _ruta + x.name
            if x.name in fuera or x.name in fuera_arriba or r in salta:
                continue
            p = os.path.join(a, x.name)
            try:
                if x.is_symlink():
                    if os.path.lexists(p):
                        os.remove(p)
                    os.symlink(os.readlink(x.path), p)
                elif x.is_dir():
                    fallos += copia_arbol(x.path, p, fuera, (), salta, r + '/')
                elif x.is_file():
                    shutil.copyfile(x.path, p)
                    try:
                        s = x.stat()
                        os.chmod(p, s.st_mode & 0o777)
                        os.utime(p, (s.st_atime, s.st_mtime))
                    except OSError:
                        pass                     # el contenido es lo que importa
            except OSError as e:
                fallos.append('%s: %s' % (x.path, e.strerror or e))
    return fallos


def sustituye(de, a):
    """Copia al lado y cambia de golpe: si se corta a mitad, `a` sigue entero. '' o el motivo."""
    t = a + '.capataz-tmp'
    try:
        os.makedirs(os.path.dirname(a), exist_ok=True)
        if os.path.islink(de):
            if os.path.lexists(a):
                os.remove(a)
            os.symlink(os.readlink(de), a)
            return ''
        shutil.copyfile(de, t)
        s = os.stat(de)
        os.replace(t, a)
        try:
            os.chmod(a, s.st_mode & 0o777)
            os.utime(a, (s.st_atime, s.st_mtime))
        except OSError:
            pass
        return ''
    except OSError as e:
        try:
            os.remove(t)
        except OSError:
            pass
        return e.strerror or str(e)


