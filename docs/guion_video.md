# Demo video script (90 seconds)

> The video is already generated automatically, with no voice and with captions: it's in [docs/video](video/README.md).
> This script is for recording it yourself one day, with your own voice.

Idea: show **a single story from start to finish**, Marta's. There's no need to explain the code;
the README already does that. Speak calmly: 90 seconds is about 200 words.

## Before recording (5 minutes)

1. Start the web app: `.venv\Scripts\python -m uvicorn app.main:app`.
2. Open `http://127.0.0.1:8000/panel/llamada_01`. If you approved it before, scroll down to
   **Replay the demo** and press it: that clears the page, the questions and the booking.
3. Get **two tabs** ready in the browser, in this order:
   - Tab 1: `http://127.0.0.1:8000/panel/llamada_01` (Laura, the expert).
   - Tab 2: `http://127.0.0.1:8000/decision/llamada_01` (Marta, the client).
   The pages are in English. To record in Spanish, add `?lang=es` to the first URL you open: the
   choice is remembered.
4. Make the browser full screen (`F11`) and set the zoom to 110% (`Ctrl` and `+`).
5. Optional, for the end: Claude desktop open with the “hilo” connector already tested
   (the “Connector for the AI assistant” section of the README).
6. To record on Windows: **Win + Alt + R** (Xbox Game Bar) records the active window. Press Win + Alt + R
   again to stop. The video ends up in *Videos → Captures*. To record several windows
   (browser and Claude), use [OBS Studio](https://obsproject.com/) with “Display Capture”.

Tip: do a rehearsal without recording. If you stumble, cut and record that scene again; you can
join the clips afterwards with the Windows video editor (Clipchamp).

## Scenes

| Time | On screen (what you do) | What you say |
|---|---|---|
| **0:00 – 0:10** | Tab 1, the panel before starting. | “Hi, I'm Maura. When you buy something like a car, you talk to an expert and three days later you don't remember a thing. This is Hilo.” |
| **0:10 – 0:30** | Press **Fast** and then **Start**. Let it run for a few seconds. Point with the mouse at how “What the client needs” fills in and how the finalists change. | “During the video call, Hilo notes what Marta needs, in her own words and with the minute she said it, and narrows the cars down to the ones that really suit her.” |
| **0:30 – 0:40** | Press **Skip to the end**. Scroll down to “Review and send to the client” and press **Approve and send**. | “After the call, Laura reviews her recommendation and approves it with one click. Nothing reaches the client without the expert's OK.” |
| **0:40 – 0:55** | Tab 2 (reload it with `F5`). Scroll down slowly: recommendation, “What you told us”, the comparison table. | “Marta gets her page: Laura's recommendation in Laura's own words and her finalists compared with what she asked for. Every figure comes from the official sheets, never from the AI.” |
| **0:55 – 1:05** | In Laura's card type *Will the baby's pushchair fit in the boot?* and press **Ask Laura**. The answer appears instantly. | “If a question comes up, she asks here. If it's on the sheets, Hilo answers right away; if not, it goes to Laura.” |
| **1:05 – 1:15** | Press **Book a test drive**, pick a day and a time, and **Request**. Switch to tab 1 and press **Confirm**. | “And she books the test drive. Laura confirms it from her panel.” |
| **1:15 – 1:25** | *(If Claude desktop is ready)* Ask: *What if there were seven of us at home?* Let the answer show. *(If not, go back to tab 2 and show “✓ Confirmed by Laura”.)* | “And since the page is hers, she can also go over it with her AI assistant through an MCP connector.” |
| **1:25 – 1:30** | Go back to the home page (`http://127.0.0.1:8000`). | “The expert helps you decide; Hilo makes sure nothing is forgotten. Thank you.” |

## If you have too much or too little time

- **Over 90 s**: drop the Claude desktop scene (1:15) and just show “Confirmed”.
- **Time to spare**: in the comparison table, point at the recommended car's column and the “Meets” row at the bottom.

## When you're done

- Upload the video to YouTube as **“Unlisted”** (only people with the link can see it) or share it
  from Google Drive.
- Put the link at the top of the README, under the title: `▶️ [Watch the 90-second demo](LINK)`.
- Remember the video must say or show that it's a **personal project with no official relationship
  with Onlive.ai**. The footer of every page already says so; if you like, mention it in your first sentence.
