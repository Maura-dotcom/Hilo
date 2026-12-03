# Demo video

- `demo.mp4`: the full demo in about 2 minutes, with captions and the call's AI voices (Marta's story).
- `demo.gif`: the same story sped up (about 40 seconds, no sound), for the README.

It starts on the home page and follows Marta's story, in English (the default language). The photos of
the cars and the people are AI-generated (fictional).

It is recorded automatically with Playwright, following [the script](../guion_video.md). Playwright
doesn't record sound, so the script notes when each AI voice played and `mezclar_voces.py` rebuilds the audio track. To record it
again after changing something (you need Node.js with Playwright, and ffmpeg):

```bash
HILO_DB=/tmp/demo.sqlite3 uv run uvicorn app.main:app --port 8000 &
node docs/video/grabar_demo.js /tmp/video http://127.0.0.1:8000
python docs/video/mezclar_voces.py /tmp/video
ffmpeg -i /tmp/video/demo.webm -i /tmp/video/voces.m4a -vf "setpts=PTS/1.12" -af "atempo=1.12" -c:v libx264 -crf 26 -pix_fmt yuv420p -c:a aac -b:a 64k -shortest -movflags +faststart docs/video/demo.mp4
ffmpeg -i /tmp/video/demo.webm -vf "setpts=PTS/3.3,fps=6,scale=560:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" docs/video/demo.gif
```

Use a separate database (`HILO_DB`) so your own data isn't touched, and leave call 1 as it was at the start.
