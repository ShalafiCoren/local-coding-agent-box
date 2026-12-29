# Notas de la copia limpia

Origen: la herramienta del agente local de la máquina de origen. Se ha copiado a esta carpeta y se
ha limpiado. El original no se ha modificado.

## Recuento

| | ficheros |
|---|---|
| en el original, sin `__pycache__` | 152 |
| copiados | 148 |
| copiados sin cambios | 84 |
| copiados con cambios | 64 |
| nuevos | 8 |
| en esta carpeta | 156 |
| excluidos | 4, y 20 `.pyc` |

## Ficheros incluidos

| ficheros | estado |
|---|---|
| `caja.py` | reescrito en parte: la configuración sale de `ajustes.py`, los modelos de `modelos.json` y el motor de `motor.py` |
| `mide_contexto.py` | reescrito en parte: lleva dentro sus funciones de carga y medida; el modelo sale de la configuración |
| `ajustes.py` | nuevo: toda la configuración, de variables de entorno con valor por defecto |
| `motor.py` | nuevo: consulta, arranca y apaga `llama-server`; sustituye a un módulo interno de la máquina |
| `modelos.ejemplo.json` | nuevo: ejemplo del fichero de modelos |
| `prueba_sin_modelo.py` | nuevo: 37 comprobaciones sin caja ni modelo |
| `pasarela.py`, `abre_web.py`, `agente.py` | cambiados: ver «Qué cambió» |
| 8 pruebas de la raíz (`prueba_*.py`, `prueba_*.mjs`) | cambiadas: carpetas temporales, configuración de `ajustes.py` y comentarios |
| `banco-encargos/`: `banco.py`, `banco.vbs`, `calibra.sh`, `galeria.py`, `revara.py`, `mutaciones.py`, `prueba_banco.py` | cambiados: rutas de `ajustes.py`, sin lista de modelos |
| `banco-encargos/varas/` (10) | 9 con cambios solo en comentarios; `vara_duplicados.py` sin cambios |
| `banco-encargos/referencia/` (44) | sin cambios, salvo una línea del prompt de sistema de `chat/app.py` |
| `banco-encargos/encargos/` (9) | sin cambios |
| `capataz/` (19) | `capataz.py` y `herramientas.ts` cambiados; 14 con cambios en comentarios o en la carpeta de sus pruebas; 3 sin cambios |
| `capataz/guias/` (9) | 5 con textos cambiados, 4 sin cambios |
| `capataz/roles/` (10) | 8 con textos cambiados, 2 sin cambios |
| `extensiones/rutas.ts`, `extensiones/encargo.ts` | cambiados |
| `imagen/Dockerfile`, `imagen-seguridad/Dockerfile` | comentarios; la imagen de seguridad parte ahora de `agentes-locales:2` |
| `plantillas/` (23) | sin cambios, salvo una línea de `ciber/escanea.md` |
| `README.md`, `LICENSE`, `.gitignore`, `NOTAS.md` | nuevos |

## Ficheros excluidos

| fichero | motivo |
|---|---|
| `LEEME.md` | documento interno de 49.000 caracteres, con fechas, citas y rutas de la máquina; el `README.md` nuevo lo sustituye |
| `reenciende_motor.py` | solo lo usaba el puente a herramientas del host, que no está en esta copia |
| una guía de `capataz/guias/` | la tarea pedía dejarla fuera; es de una herramienta interna de la máquina |
| `plantillas/relato.md` | la tarea pedía dejarla fuera |
| `__pycache__/` (20 `.pyc`) | ficheros compilados, se generan solos |

## Qué cambió

### Configuración

- Las rutas fijas de la máquina salen ahora de `ajustes.py`. Cada valor viene de una variable de
  entorno con valor por defecto. La tabla está en el `README.md`.
- Los datos de la caja van a `CAJA_DATOS`, por defecto `~/agente-local`. Ahí van las sesiones, la
  configuración de Pi, el estado del capataz, las lecciones, los proyectos y los resultados del
  banco.
- `wslc` se busca en `CAJA_WSLC`, después en el `PATH` y después en `%ProgramFiles%\WSL`.

### Modelos y motor

- `caja.py` llevaba escrita la lista de modelos de la máquina y su orden de preferencia. Ahora la
  lista sale de `modelos.json`, y `CAJA_MODELO` elige uno.
- Fuera los nombres de esos modelos y una mención a un uso privado de la máquina.
- El original arrancaba y paraba el motor con un módulo interno de la máquina. `motor.py` lo
  sustituye.
- La orden del motor sale de la ficha del modelo: el `llama-server`, sus opciones, el contexto,
  las ranuras, el proyector de visión y el muestreo.
- `motor.py` apaga solo el proceso que apuntó al encenderlo, por su PID. Antes de matarlo,
  comprueba por la hora de creación que el PID es del mismo proceso.
- El original mataba todo lo que escuchaba en el puerto del motor. Ahora, si el motor lo encendió
  otro, la caja lo usa y no lo apaga.
- `agente.py` enciende el motor con `caja.levanta_motor()` y solo apaga el que ha encendido él.
- Fuera la opción de 16 expertos por token. Pedía una copia del motor con un parche de la
  máquina.
- `banco.py`: fuera la lista de modelos. `--modelo` recibe el nombre de un fichero y lo pasa en
  `CAJA_MODELO`. `--modo viejo` lee la copia vieja de `caja.py` de `BANCO_CAJA_VIEJA`.

### Red y seguridad

- La caja comprobaba que un servicio de control de la máquina rechazara una petición sin clave.
  Ahora comprueba cada URL de `CAJA_SERVICIOS_PROTEGIDOS`.
- Un 401, un 403 o un puerto sin nadie cuentan como cerrado. Cualquier otra respuesta impide
  abrir la caja. Sin la variable no hay nada que comprobar.
- Nuevo `CAJA_MOTOR_HOST=switch`. Con él, la caja busca el motor en la IP de la pasarela, para
  usarla con `hostLoopback: none`.
- La lista de carpetas protegidas cambió. Antes llevaba las carpetas de modelos y de otros
  programas de la máquina.
- Ahora lleva la carpeta de la caja, sus carpetas de datos, `~/.ssh`, `~/.claude` y las de
  `CAJA_PROTEGIDAS`. Las carpetas de datos son sesiones, configuración, encargos y lecciones.
- Las carpetas de proyectos y de resultados del banco se pueden abrir, a propósito: ahí trabaja
  la caja.
- `pasarela.cierra_wslc()` no cierra la sesión de wslc si queda otro contenedor vivo, aunque no
  sea de la caja. Tampoco la cierra si wslc no contesta.
- Fuera el puente a herramientas del host, la sonda visual de comparativa y el puerto de un
  generador de imágenes interno. Los puertos de otros programas de la tarjeta salen de
  `CAJA_PUERTOS_TARJETA`.

### Capataz

- Fuera el tipo de entrega `galeria`, su guía y todo lo que lo usaba. Servía para galerías de
  imágenes de un generador interno de la máquina.
- Los papeles y las guías ya no nombran a una persona: dicen «el usuario».
- La marca que escribe el capataz cuando el usuario añade algo es ahora «EL USUARIO AÑADE».
  `prueba_ventana.py` busca esa marca nueva.

### Textos y comentarios

- Una norma del agente cambió de sentido. Decía «No suavices ni añadas avisos: haz lo que se
  pide.».
- Ahora dice «Ve al grano: haz lo que se pide, sin rodeos ni relleno.». La original servía a un
  uso privado de la máquina.
- El prompt de `extensiones/encargo.ts` que distingue una pregunta de un encargo dice ahora «el
  usuario».
- `zona()` daba a la zona horaria de la caja el nombre de la máquina. Ahora se llama `LOCAL`. El
  desfase sigue saliendo del equipo.
- La ayuda del chat ya no cita la máquina ni medidas de su motor.
- Fuera las citas, las fechas, los nombres internos y las notas que no explican el código. Los
  comentarios siguen en español.

### Pruebas

- Las pruebas que escribían en carpetas de la máquina usan ahora carpetas temporales. Fijan
  `CAJA_DATOS` antes de importar la caja.
- `agente.py --prueba` borra su carpeta temporal al terminar. El original la dejaba en `%TEMP%`.
- `mutaciones.py` borra su copia temporal cuando un cambio no casa con la referencia. El control
  de `prueba_banco.py` provoca ese caso, y el original dejaba una carpeta en `%TEMP%` en cada
  pasada.
- `prueba_windows.py` borra su carpeta temporal al terminar, si todo pasa.
- `prueba_windows.py --solo-carpetas` es nuevo: prueba las carpetas sin wslc ni pasarela.
- `prueba_rutas.py` fija `caja.MOTOR_HOST`, porque la caja ya no busca el motor en una dirección
  fija.
- `prueba_programa.mjs` importa `encargo.ts` con una ruta relativa, y así corre también en
  Windows. En la caja, `prueba_encargo.py` monta la carpeta entera en `/p`, y la ruta sigue
  valiendo.

## Pruebas pasadas

Las ocho pruebas sin caja ni modelo, dos veces seguidas, con prioridad baja y cuatro procesadores
como mucho. Python 3.12.10 y Node 24.18.0. `CAJA_DATOS` apuntaba a una carpeta que no existía, y
siguió sin existir al terminar.

| prueba | pasada 1 | pasada 2 |
|---|---|---|
| `python -P pasarela.py --prueba` | eco correcto | eco correcto |
| `python -P agente.py --prueba` | `CONTROL OK` | `CONTROL OK` |
| `python -P prueba_arnes.py control` | `CONTROL OK` | `CONTROL OK` |
| `python -P prueba_textos.py`, en `capataz/` | 99 de 99 | 99 de 99 |
| `python -P prueba_banco.py`, en `banco-encargos/` | 24 de 24 | 24 de 24 |
| `python -P prueba_windows.py --solo-carpetas` | 13 de 13 | 13 de 13 |
| `node --no-warnings prueba_programa.mjs` | 17 de 17 | 17 de 17 |
| `python -P prueba_sin_modelo.py` | 37 de 37 | 37 de 37 |

Después de las dos pasadas no queda ningún proceso de las pruebas ni ninguna carpeta suya en
`%TEMP%`. Los 48 `.py` se compilan sin error. Los 7 ficheros `.ts`, `.mjs` y `.js` propios pasan
`node --check`. `calibra.sh` pasa `bash -n`.

No se han lanzado las pruebas que necesitan wslc o el modelo. La norma de esta tarea prohíbe
arrancar contenedores y el modelo. Son estas:

- con wslc: `prueba_windows.py` entera, `prueba_rutas.py`, `prueba_encargo.py`,
  `abre_web.py --prueba`, `capataz/prueba_capataz.py`, `capataz/prueba_suyo.py`,
  `capataz/prueba_herramientas.py` y `capataz/prueba_mata_prueba.py`;
- con el modelo: `prueba_motor.py`, `prueba_clasifica.mjs`, `prueba_ventana.py` y
  `mide_contexto.py`;
- el banco de verdad: `banco.py`, `galeria.py`, `revara.py`, `calibra.sh` y `mutaciones.py` sin
  `--seco`.

## Dudas abiertas

1. Lo que corre en la caja no está probado tras los cambios. Faltan `caja.py` con wslc de verdad,
   la pasarela, el modo `switch`, `abre_web.py`, el capataz y el banco.
2. `prueba_rutas.py` cambió y no se ha podido pasar. Necesita wslc.
3. El prompt de `encargo.ts` cambió y `prueba_clasifica.mjs` no se ha podido pasar. Necesita el
   modelo. Ese prompt decide si un mensaje es una pregunta o un encargo.
4. El cambio de la norma «No suavices…» puede cambiar cómo contesta el modelo. Si se quiere la
   original, es una línea de `NORMAS` en `caja.py`.
5. El encargo `informe` del banco usa los diez municipios más poblados de la provincia de
   Castellón, con sus webs. Son datos públicos, pero dicen de qué zona es el autor. Van en
   `encargos/informe.md`, `referencia/informe/`, `varas/vara_informe.py` y `mutaciones.py`.
6. `banco-encargos/referencia/repo/` es una copia de 2048 (MIT, con su `LICENSE.txt`). Trae las
   fuentes Clear Sans, que son Apache 2.0. El texto de esa licencia ya está, en
   `style/fonts/LICENSE-ClearSans.txt`: es el oficial, de 11.357 bytes, el mismo que trae OpenWALDO.
7. `pasarela.cierra_wslc()` cierra `wslcsession.exe` por nombre de imagen, con `taskkill /IM`. Lo
   hace solo si no queda ningún contenedor vivo. Así estaba en el original: el proceso no sale
   solo.
8. Las plantillas de los perfiles `ciber` y `reversing` piden pentest, CTF, análisis de binarios y
   de firmware. Son herramientas de seguridad corrientes. Quien publique decide si van.
9. La interfaz, los prompts, los papeles y las plantillas están en español. Traducirlos cambia lo
   que hace el agente, y no lo he hecho.
10. La imagen general parte de `node:24`, una etiqueta que cambia con el tiempo. Las demás
    versiones van fijadas.

## Resultado del verificador

`python -I -X utf8 verifica.py` sobre esta carpeta da `LIMPIA`, con código de salida 0. El
verificador lee todos los ficheros, también `LICENSE`, los `Dockerfile` y los binarios.
