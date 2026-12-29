# -*- coding: utf-8 -*-
r"""INDICE

  QUE ES             la configuracion de la caja, en un solo sitio
  POR QUE            las rutas, el puerto y las imagenes se usan en muchos ficheros; escritos en
                     cada uno, se separan solos
  DATOS              la carpeta de trabajo de la caja: CAJA_DATOS, o ~/agente-local
  SESIONES, CONFIG, ENCARGOS, LECCIONES, PROYECTOS, BANCOS   sus subcarpetas
  WSLC               el ejecutable de wslc
  IMAGEN, IMAGEN_SEGURIDAD   las imagenes de contenedor de los perfiles
  PUERTO             el puerto del motor en el host
  PUERTO_MEDIDA      el de `mide_contexto.py`: mientras mide, la caja no arranca
  MOTOR_HOST         donde busca la caja al motor: host.wslc.internal, o «switch»
  CONTEXTO           el contexto del motor si la ficha del modelo no dice otro
  MODELOS, MODELOS_DIR, LLAMA_SERVER   donde estan los modelos y con que se sirven
  PUERTOS_TARJETA    puertos de otros programas que usan la tarjeta: si contestan, se les cede
  SERVICIOS_PROTEGIDOS   servicios del host que tienen que pedir clave antes de abrir la caja
  PROTEGIDAS         carpetas donde la caja no se abre, ademas de las de siempre

---

Todo sale de una variable de entorno con un valor por defecto. Nada se crea al importar: cada
programa crea la carpeta que necesita cuando la usa.

    CAJA_DATOS                 carpeta de trabajo                    ~/agente-local
    CAJA_WSLC                  ruta de wslc.exe                      la del PATH, o %ProgramFiles%\WSL
    CAJA_IMAGEN                imagen del perfil general            agentes-locales:2
    CAJA_IMAGEN_SEGURIDAD      imagen de los perfiles ciber y reversing   agentes-seguridad:1
    CAJA_PUERTO                puerto del motor                      8099
    CAJA_PUERTO_MEDIDA         puerto de mide_contexto.py            8098
    CAJA_CONTEXTO              tokens de contexto por defecto        65536
    CAJA_MODELOS               fichero de modelos                    modelos.json junto a este fichero
    CAJA_MODELOS_DIR           carpeta de los .gguf                  la que diga ese fichero
    CAJA_MODELO                el modelo que se sirve                el primero de «preferidos» que exista
    CAJA_LLAMA_SERVER          el llama-server por defecto           llama-server (del PATH)
    CAJA_MOTOR_HOST            como llega la caja al motor           host.wslc.internal
    CAJA_PUERTOS_TARJETA       puertos separados por comas           8188 (ComfyUI)
    CAJA_SERVICIOS_PROTEGIDOS  URLs separadas por comas              ninguna
    CAJA_PROTEGIDAS            carpetas separadas por «;»            ninguna

`CAJA_MOTOR_HOST=switch` hace que la caja use la IP del Default Switch, donde escucha la
pasarela: es lo que hace falta con `session.hostLoopback: none` en los ajustes de wslc.
"""
import os
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))


def _lista(nombre, defecto='', separador=','):
    return [x.strip() for x in os.environ.get(nombre, defecto).split(separador) if x.strip()]


DATOS = os.path.abspath(os.path.expanduser(os.environ.get('CAJA_DATOS') or os.path.join('~', 'agente-local')))
SESIONES = os.path.join(DATOS, 'sesiones')        # los registros de cada sesion: llevan lo que se hablo
CONFIG = os.path.join(DATOS, 'config')            # la configuracion de cada harness, una por carpeta
ENCARGOS = os.path.join(DATOS, 'encargos')        # el estado del capataz, uno por carpeta
LECCIONES = os.path.join(DATOS, 'lecciones')      # lo aprendido, para todos los encargos
PROYECTOS = os.path.join(DATOS, 'proyectos')      # donde el menu crea las carpetas nuevas
BANCOS = os.path.join(DATOS, 'bancos')            # lo que dejan los bancos de pruebas

WSLC = (os.environ.get('CAJA_WSLC') or shutil.which('wslc')
        or os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), 'WSL', 'wslc.exe'))
IMAGEN = os.environ.get('CAJA_IMAGEN', 'agentes-locales:2')
IMAGEN_SEGURIDAD = os.environ.get('CAJA_IMAGEN_SEGURIDAD', 'agentes-seguridad:1')

PUERTO = int(os.environ.get('CAJA_PUERTO', '8099'))
PUERTO_MEDIDA = int(os.environ.get('CAJA_PUERTO_MEDIDA', '8098'))
MOTOR_HOST = os.environ.get('CAJA_MOTOR_HOST', 'host.wslc.internal')
CONTEXTO = int(os.environ.get('CAJA_CONTEXTO', '65536'))
MODELOS = os.environ.get('CAJA_MODELOS') or os.path.join(AQUI, 'modelos.json')
MODELOS_DIR = os.environ.get('CAJA_MODELOS_DIR', '')
LLAMA_SERVER = os.environ.get('CAJA_LLAMA_SERVER', 'llama-server')

PUERTOS_TARJETA = [int(x) for x in _lista('CAJA_PUERTOS_TARJETA', '8188')]
SERVICIOS_PROTEGIDOS = _lista('CAJA_SERVICIOS_PROTEGIDOS')
PROTEGIDAS = _lista('CAJA_PROTEGIDAS', separador=';')
