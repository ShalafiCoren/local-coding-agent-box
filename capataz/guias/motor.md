## Usar el modelo de lenguaje local

- Dirección: `os.environ.get('MOTOR', 'http://127.0.0.1:8099/v1')`. `POST {MOTOR}/chat/completions` con `{"messages": [...], "stream": true}`. No pide clave ni nombre de modelo.
- Usa `stream`: la respuesta llega a trozos (`data: {...}`, y al final `data: [DONE]`) y se enseña según sale. Una respuesta larga tarda; sin `stream` parece colgado.
- El carácter y las instrucciones van en un primer mensaje `system`, en todas las peticiones. Sin él, el modelo contesta como el asistente de fábrica.
- El modelo no recuerda nada: se le manda la conversación entera cada vez. Para que recuerde entre sesiones se guarda en disco y se vuelve a cargar.
- No pongas `max_tokens` bajo: corta las respuestas. Límite de espera, 600 s.
- Si el motor está apagado, la página lo dice y deja volver a intentarlo; el error no entra en la conversación.
- Solo atiende una petición a la vez: la segunda espera.
