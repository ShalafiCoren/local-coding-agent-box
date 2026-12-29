# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES      sabe quien ha tocado cada fichero de la carpeta: el agente, o el usuario desde Windows
  Testigo     un hilo que apunta lo que cambian los procesos de esta caja
              `limpia` empieza a contar de nuevo; `recoge` da una funcion toco(ruta)

---

La carpeta del proyecto es a la vez del agente y del usuario: este puede dejar un PDF o
guardar una hoja de calculo mientras el agente trabaja. Al deshacer lo que ensucia un examinador,
el capataz se llevaba tambien lo suyo, porque comparando el antes y el despues no se ve quien fue.

`inotify` si lo ve. Dentro de la caja, el nucleo avisa de cada fichero que cambia un proceso de
aqui; los cambios hechos en Windows llegan por fuera y no avisan. Medido ese dia con las dos cosas a
la vez: tres cambios de la caja, los tres vistos; dos de Windows, ninguno.

Si no hay inotify, o se llena, `recoge` devuelve None y decide quien llama.
"""
import ctypes
import os
import select
import struct
import threading
import time

CAMBIA, CIERRA, SALE, ENTRA, CREA, BORRA = 0x2, 0x8, 0x40, 0x80, 0x100, 0x200
LLENO, CARPETA = 0x4000, 0x40000000


class Testigo(threading.Thread):
    def __init__(self, raiz, fuera=()):
        super().__init__(daemon=True)
        self.raiz, self.fuera = raiz, set(fuera)
        self.fd, self.donde, self.seguro = -1, {}, threading.Lock()
        self.ficheros, self.carpetas, self.ciego = set(), set(), True
        try:
            self.lc = ctypes.CDLL('libc.so.6', use_errno=True)
            self.fd = self.lc.inotify_init1(0o4000)                    # sin bloquear
        except (OSError, AttributeError):
            return
        if self.fd >= 0:
            self.ciego = False
            self._mira('')
            self.start()

    def _mira(self, r, nueva=False):
        """Vigila esa carpeta y las de dentro. Si acaba de aparecer, lo que ya tiene tambien es de aqui."""
        for d, ds, fs in os.walk(os.path.join(self.raiz, r) if r else self.raiz):
            ds[:] = [x for x in ds if x not in self.fuera]
            rel = os.path.relpath(d, self.raiz)
            rel = '' if rel == '.' else rel
            w = self.lc.inotify_add_watch(self.fd, os.fsencode(d), CAMBIA | CIERRA | SALE | ENTRA | CREA | BORRA)
            if w < 0:
                self.ciego = True                  # sin sitio para mas: mejor no fiarse
                return
            self.donde[w] = rel
            if nueva:
                self.ficheros |= {os.path.join(rel, f) for f in fs}

    def run(self):
        while True:
            try:
                if not select.select([self.fd], [], [], 5)[0]:
                    continue
                b = os.read(self.fd, 1 << 16)
            except (OSError, ValueError):
                self.ciego = True
                return
            with self.seguro:
                self._lee(b)

    def _lee(self, b):
        i = 0
        while i + 16 <= len(b):
            w, que, _, n = struct.unpack_from('iIII', b, i)
            nombre = os.fsdecode(b[i + 16:i + 16 + n].split(b'\0')[0])
            i += 16 + n
            if que & LLENO:
                self.ciego = True
            if w not in self.donde or not nombre or nombre in self.fuera:
                continue
            r = os.path.join(self.donde[w], nombre)
            if not que & CARPETA:
                self.ficheros.add(r)
            else:
                self.carpetas.add(r + os.sep)      # si se va o se borra, se va con lo que tenga
                if que & (CREA | ENTRA):
                    self._mira(r, nueva=True)

    def limpia(self):
        time.sleep(0.2)                            # lo que acaba de hacer quien llama
        with self.seguro:
            self.ficheros, self.carpetas = set(), set()
            if self.fd >= 0 and self.is_alive():
                self.ciego = False

    def recoge(self):
        """toco(ruta), o None si no lo sabe."""
        time.sleep(0.4)
        with self.seguro:
            if self.ciego or not self.is_alive():
                return None
            fs, cs = set(self.ficheros), tuple(self.carpetas)
        return lambda r: r in fs or bool(cs) and r.startswith(cs)
