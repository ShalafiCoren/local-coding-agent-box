## Páginas sueltas, sin servidor

- Se abren con doble clic: `file://`. Ahí no funcionan `fetch` de ficheros ni los módulos `import`. CSS y JavaScript van dentro del HTML, o en ficheros al lado con `<script src>` normal.
- Nada de fuera: ni CDN, ni fuentes, ni imágenes de internet. Los iconos, en SVG dentro del fichero.
- Lo que tiene que recordar va en `localStorage`, con `try/catch`: si está bloqueado, el programa sigue.
- Se usa igual con teclado, ratón y dedo. `<meta name="viewport" content="width=device-width, initial-scale=1">`.
