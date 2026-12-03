# Vídeo de la demo

- `demo.mp4`: la demo completa en 90 segundos, sin voz y con rótulos (historia de Marta).
- `demo.gif`: la misma historia acelerada (unos 30 segundos), para el README.

Empieza en la página de inicio y sigue la historia de Marta. Las fotos de coches y personas están generadas con IA (ficticias).

Se graba sola con Playwright siguiendo [el guion](../guion_video.md). Para volver a grabarla
después de cambiar algo (necesita Node.js con Playwright y ffmpeg):

```bash
HILO_DB=/tmp/demo.sqlite3 uv run uvicorn app.main:app --port 8000 &
node docs/video/grabar_demo.js /tmp/video http://127.0.0.1:8000
ffmpeg -i /tmp/video/demo.webm -vf "setpts=PTS/1.12" -an -c:v libx264 -crf 26 -pix_fmt yuv420p -movflags +faststart docs/video/demo.mp4
ffmpeg -i /tmp/video/demo.webm -vf "setpts=PTS/3.3,fps=6,scale=560:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" docs/video/demo.gif
```

Usa una base de datos aparte (`HILO_DB`) para no tocar tus datos, y deja la llamada 1 como al principio.
