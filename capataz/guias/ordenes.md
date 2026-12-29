## Programas que se usan con una orden, sobre ficheros

- Python con la biblioteca estándar. `argparse`, con `--help` que explica cada opción en español.
- Por defecto enseña lo que haría y no toca nada. Cambiar ficheros pide una opción expresa.
- Los ficheros del usuario no se pierden nunca. Se mueven, no se borran. Antes de escribir en una ruta se mira si ya hay algo: si lo hay, se usa otro nombre. Vale al hacer y al deshacer.
- Si se puede deshacer, cada paso se apunta en un registro ANTES de hacerlo, con la ruta de origen y la de destino. Varias pasadas seguidas se deshacen todas. Al deshacer, si el sitio original está ocupado, no se pisa.
- Las carpetas que crea el propio programa no entran en su búsqueda.
- Los enlaces simbólicos no se siguen. Los ficheros vacíos, los ocultos y los que no se pueden leer no rompen nada: se avisa y se sigue.
- Lo que el programa deja fuera lo dice en el resumen, con su número y el motivo: ficheros que no entiende, subcarpetas, límites. «Saltados: 0» con algo sin mirar es mentira.
- Nombres con tildes, eñes, espacios y paréntesis. Subcarpetas a cualquier profundidad, sin que haya que pedirlo. Dos ficheros distintos con el mismo nombre en carpetas distintas.
- Comparar por contenido (hash), no por nombre ni solo por tamaño. Ficheros grandes: se leen a trozos.
- Los tamaños se enseñan para personas y exactos: `205,0 KB (205000 bytes)`.
- Que una letra no se pueda escribir no puede parar el programa: al empezar, `for s in (sys.stdout, sys.stderr): s.reconfigure(errors='replace')`.
- Errores en una línea que se entiende, por la salida de error y con código distinto de 0. Nunca un Traceback.
- Sin emojis ni dibujos en lo que escribe: en la consola de Windows salen como cuadros. Al enseñar un fichero, su ruta desde la carpeta, no solo el nombre: con el mismo nombre en dos sitios no se sabría cuál es. Números en español, con coma decimal.
