## Juegos

- Bucle con `requestAnimationFrame` y tiempo real: `dt = min(0.05, (t - anterior)/1000)`. Todo se mueve por segundo, no por fotograma.
- Estados claros: inicio, jugando, pausa, fin. Cada uno se ve y tiene su botón. Se puede volver a jugar sin recargar, y al volver todo empieza de cero.
- Teclado: se guarda qué teclas están pulsadas; `preventDefault` en flechas y espacio para que no se mueva la página. Al perder el foco se sueltan todas y se pausa.
- Dedo: se puede tocar en cualquier parte de la pantalla, no solo en el tablero. `touch-action: none` y `{passive: false}`. Todo lo que se hace con el teclado se puede hacer con el dedo.
- El tablero cabe entero en la pantalla, en vertical y en horizontal, sin barras. Se calcula con el alto y el ancho disponibles.
- Puntos, vidas, nivel y récord siempre a la vista. El récord se guarda en `localStorage` en cuanto se supera, y se enseña al volver a abrir.
- La dificultad sube de forma que se nota: velocidad, cantidad, comportamiento. El primer nivel es fácil.
- Sonido con WebAudio: el `AudioContext` se crea en el primer toque o tecla. Sonidos cortos y bajos, distintos para cada cosa, y un botón para quitarlos.
- Que dé gusto: explosiones, parpadeo al recibir un golpe, fondo con movimiento, transiciones entre niveles.
- Se puede perder: si no haces nada, la partida se acaba. Pero no enseguida: mide cuánto dura el primer nivel sin tocar nada, a 1280 y en el móvil. Menos de 30 segundos es injugable, y en los dos tiene que durar parecido. Lo que rebota en los bordes rebota mucho más en una pantalla estrecha.
