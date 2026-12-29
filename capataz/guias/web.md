## Programas con servidor y página

- Un solo `app.py` con `http.server.ThreadingHTTPServer` o Flask, escuchando en `0.0.0.0`. Nunca el servidor de un solo hilo: se queda parado con dos peticiones.
- Datos en SQLite, en un fichero al lado de `app.py`, que se crea solo la primera vez. Consultas con `?`, nunca pegando texto. La ruta del fichero sale de `__file__`, no de la carpeta desde la que se arranca.
- Todo funciona sin internet: nada de CDN, ni fuentes ni librerías de fuera. Las gráficas se dibujan con SVG o canvas.
- Un SVG con `viewBox` encoge también su letra: en el móvil sale a 7 px y no se lee. Los nombres y los importes van en HTML y solo la barra se dibuja; o el SVG se pinta al ancho que tiene de verdad.
- Lo que escribe una persona se enseña con `textContent`, nunca con `innerHTML`.
- El servidor valida todo y contesta con un mensaje que se entiende; la página lo enseña junto al formulario y no borra lo escrito.
- Después de guardar, editar o borrar, la lista, los totales y las gráficas se actualizan solos, y el formulario se vacía.
- Antes de borrar se pregunta. Lo que se edita vuelve al formulario con sus datos.
- Números en español: se admite `12,50`, `12.50` y `1.234,56`; se enseña `1.234,56 €` (en JavaScript, `toLocaleString('es-ES', {style: 'currency', currency: 'EUR', useGrouping: 'always'})`). El dinero se guarda en céntimos enteros.
- Fechas: dentro, `2026-12-31`; en pantalla, `31/12/2026`. «Hoy» es la fecha local, no la UTC.
- Un CSV para Excel en español lleva `;` entre columnas, coma decimal, y empieza por la marca UTF-8 (`utf-8-sig` en Python).
- La primera vez está vacío y lo dice («Todavía no hay…»), sin datos de ejemplo.
- Si la página espera algo lento, se ve que está trabajando. Y la acción de la persona aparece en cuanto la hace, sin esperar a que el servidor conteste: lo que acaba de escribir o enviar se ve ya, y solo la respuesta llega después. La página nunca se queda quieta hasta que el servidor responde.
- La acción principal se puede hacer desde que se abre, sin un paso previo obligatorio. Si hace falta crear algo antes (una conversación, una lista), la página lo crea sola o lo deja a un clic bien visible, no escondido.
