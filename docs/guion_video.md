# Guion del vídeo de la demo (90 segundos)

> El vídeo ya se genera solo, sin voz y con rótulos: está en [docs/video](video/README.md). Este guion
> sirve si algún día quieres grabarlo tú, con tu voz.

Idea: enseñar **una sola historia de principio a fin**, la de Marta. No hace falta explicar
el código; el README ya lo cuenta. Habla con calma: 90 segundos dan para unas 200 palabras.

## Antes de grabar (5 minutos)

1. Arranca la web: `.venv\Scripts\python -m uvicorn app.main:app`.
2. Abre `http://127.0.0.1:8000/panel/llamada_01`. Si ya la aprobaste antes, baja hasta
   **Repetir la demo** y púlsalo: así borras la ficha, las preguntas y la reserva.
3. Prepara **dos pestañas** en el navegador, en este orden:
   - Pestaña 1: `http://127.0.0.1:8000/panel/llamada_01` (Laura, la experta).
   - Pestaña 2: `http://127.0.0.1:8000/decision/llamada_01` (Marta, la clienta).
4. Pon el navegador a pantalla completa (`F11`) y el zoom al 110 % (`Ctrl` y `+`).
5. Opcional, para el final: Claude escritorio abierto con el conector «hilo» ya probado
   (sección «Conector para el asistente de IA» del README).
6. Para grabar en Windows: **Win + Alt + R** (Xbox Game Bar) graba la ventana activa. Win + Alt + R
   otra vez para parar. El vídeo queda en *Vídeos → Capturas*. Si quieres grabar varias ventanas
   (navegador y Claude), usa [OBS Studio](https://obsproject.com/) con «Captura de pantalla».

Consejo: haz un ensayo sin grabar. Si te trabas, corta y graba esa escena otra vez; se puede
unir después con el editor de vídeo de Windows (Clipchamp).

## Escenas

| Tiempo | En pantalla (lo que haces) | Lo que dices |
|---|---|---|
| **0:00 – 0:10** | Pestaña 1, el panel antes de empezar. | «Hola, soy Maura. En una compra como un coche, el cliente habla con un experto y a los tres días ya no recuerda nada. Esto es Hilo.» |
| **0:10 – 0:30** | Pulsa **Rápida** y luego **Empezar**. Deja que avance unos segundos. Señala con el ratón cómo aparecen «Lo que necesita el cliente» y cómo cambian los finalistas. | «Durante la videollamada, Hilo anota lo que necesita Marta, con sus palabras y el minuto en que lo dijo, y va reduciendo los coches a los que de verdad le sirven.» |
| **0:30 – 0:40** | Pulsa **Saltar al final**. Baja a «Revisar y enviar al cliente» y pulsa **Aprobar y enviar**. | «Al colgar, Laura revisa su recomendación y la aprueba con un clic. Nada le llega al cliente sin el visto bueno del experto.» |
| **0:40 – 0:55** | Pestaña 2 (recárgala con `F5`). Baja despacio: recomendación, «Lo que necesitas», la tabla comparativa. | «Marta recibe su página: la recomendación de Laura con sus palabras y sus finalistas comparados con lo que pidió. Todas las cifras salen de las fichas oficiales, nunca de la IA.» |
| **0:55 – 1:05** | En la tarjeta de Laura escribe *¿Cabe el carrito del bebé en el maletero?* y pulsa **Preguntar a Laura**. Sale la respuesta al instante. | «Si le surge una duda, pregunta aquí. Si está en las fichas, Hilo responde al momento; si no, le llega a Laura.» |
| **1:05 – 1:15** | Pulsa **Reservar prueba**, elige un día y una hora, y **Solicitar**. Cambia a la pestaña 1 y pulsa **Confirmar**. | «Y reserva la prueba de conducción. Laura la confirma desde su panel.» |
| **1:15 – 1:25** | *(Si tienes Claude escritorio listo)* Pregunta: *¿Y si fuéramos siete en casa?* Deja ver la respuesta. *(Si no, vuelve a la pestaña 2 y enseña «✓ Confirmada por Laura».)* | «Y como la ficha es suya, también puede consultarla con su asistente de IA gracias a un conector MCP.» |
| **1:25 – 1:30** | Vuelve a la página de inicio (`http://127.0.0.1:8000`). | «El experto ayuda a decidir; Hilo se encarga de que nada se olvide. Gracias.» |

## Si te sobra o te falta tiempo

- **Te pasas de 90 s**: quita la escena de Claude escritorio (1:15) y deja solo «Confirmada».
- **Te sobra tiempo**: en la tabla comparativa, señala la columna del recomendado y la fila «Cumple» de abajo.

## Al terminar

- Sube el vídeo a YouTube como **«No listado»** (solo lo ve quien tenga el enlace) o compártelo
  desde Google Drive.
- Pon el enlace al principio del README, debajo del título: `▶️ [Ver la demo en 90 segundos](ENLACE)`.
- Recuerda que el vídeo debe decir o mostrar que es un **proyecto personal sin relación oficial
  con Onlive.ai**. El pie de todas las páginas ya lo dice; si quieres, menciónalo en la primera frase.
