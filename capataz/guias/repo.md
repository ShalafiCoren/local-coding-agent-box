## Partir de un proyecto que ya existe

- Se trae con `git clone --depth 1 URL`, y se trabaja sobre esos ficheros. Nunca se reescribe de memoria. `lee_web` con la dirección del repositorio te dice la rama, los ficheros y el README.
- Si el usuario dice cómo se abre (por ejemplo, con `index.html`), ese fichero queda en la raíz de `/work`.
- Antes de cambiar nada, ábrelo y úsalo tal cual: así sabes qué funcionaba.
- Se cambia lo justo. Los ficheros que no hace falta tocar se quedan igual. Se conserva la licencia y el autor.
- Traducir es traducir todo lo que se ve: el HTML, los textos dentro del JavaScript, los `content:` del CSS, los `title`, los mensajes que solo salen a veces (ganar, perder, error) y `lang="es"`. Busca con `grep -rn` las palabras en inglés que veas en pantalla y las que no.
- Si hay CSS generado (`.scss` y `.css`), se cambian los dos, o se vuelve a generar.
- Para que algo se pueda ver en claro y oscuro: colores con variables o una clase en `<html>`, todos los textos legibles en los dos, y la elección guardada y aplicada antes de pintar para que no parpadee.
