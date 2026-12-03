// Records Hilo's demo video (Marta's story) with Playwright, with captions and the call's AI voices.
//
//   1. Start the web app with an empty database:
//        HILO_DB=/tmp/demo.sqlite3 uv run uvicorn app.main:app --port 8000
//   2. node docs/video/grabar_demo.js [output_folder] [base_url]
//   3. python docs/video/mezclar_voces.py [output_folder] puts the voices that played into an audio track
//      (Playwright records the screen but not the sound).
//   4. ffmpeg turns the .webm and the audio into MP4 and GIF (see docs/video/README.md).
//
// The pages are recorded in English (the default). Add ?lang=es to the URLs for a Spanish version.
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const SALIDA = process.argv[2] || "salida/video";
const BASE = process.argv[3] || "http://127.0.0.1:8000";
const ANCHO = 1280, ALTO = 720;
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

// Bottom caption and a fake pointer (Playwright doesn't record the mouse).
const CAPA = `
  if (!document.getElementById("rotulo-demo")) {
    const s = document.createElement("style");
    s.textContent = \`
      #rotulo-demo { position: fixed; left: 50%; bottom: 28px; transform: translateX(-50%); z-index: 99999;
        max-width: 960px; width: max-content; padding: 14px 22px; border-radius: 12px; background: rgba(25,26,26,.92);
        color: #fff; font: 600 22px/1.35 Manrope, system-ui, sans-serif; text-align: center; box-shadow: 0 10px 30px rgba(0,0,0,.3);
        transition: opacity .35s; opacity: 0; pointer-events: none; }
      #rotulo-demo b { color: #ff7a70; font-weight: 800; margin-right: 8px; }
      #puntero-demo { position: fixed; z-index: 100000; width: 22px; height: 22px; border-radius: 50%; pointer-events: none;
        background: rgba(246,76,63,.35); border: 2px solid #f64c3f; transform: translate(-50%,-50%);
        transition: left .55s ease, top .55s ease, transform .15s; left: 50%; top: 60%; }
      #puntero-demo.clic { transform: translate(-50%,-50%) scale(.6); }\`;
    document.head.appendChild(s);
    const r = document.createElement("div"); r.id = "rotulo-demo"; document.body.appendChild(r);
    const p = document.createElement("div"); p.id = "puntero-demo"; document.body.appendChild(p);
  }`;

async function capa(pagina) { await pagina.evaluate(CAPA); }

async function rotulo(pagina, numero, texto) {
  await capa(pagina);
  await pagina.evaluate(([n, t]) => {
    const r = document.getElementById("rotulo-demo");
    r.innerHTML = (n ? `<b>${n}</b>` : "") + t; r.style.opacity = 1;
  }, [numero, texto]);
}

async function apuntar(pagina, selector) {
  const el = pagina.locator(selector).first();
  await el.scrollIntoViewIfNeeded();
  const caja = await el.boundingBox();
  await capa(pagina);
  await pagina.evaluate(([x, y]) => {
    const p = document.getElementById("puntero-demo"); p.style.left = x + "px"; p.style.top = y + "px";
  }, [caja.x + caja.width / 2, caja.y + caja.height / 2]);
  await espera(650);
}

async function pulsar(pagina, selector) {
  await apuntar(pagina, selector);
  await pagina.evaluate(() => document.getElementById("puntero-demo").classList.add("clic"));
  await espera(150);
  await pagina.locator(selector).first().click();
  await pagina.evaluate(() => document.getElementById("puntero-demo")?.classList.remove("clic"));
}

async function escribir(pagina, selector, texto) {
  await pulsar(pagina, selector);
  await pagina.locator(selector).first().pressSequentially(texto, { delay: 35 });
}

async function bajar(pagina, selector, bloque = "center") {
  await pagina.evaluate(([s, b]) => document.querySelector(s).scrollIntoView({ behavior: "smooth", block: b }), [selector, bloque]);
  await espera(1200);
}

function cartela(titulo, subtitulo, pie) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
  <link href="https://fonts.googleapis.com/css2?family=Manrope:wght@500;700;800&display=swap" rel="stylesheet">
  <style>body{margin:0;height:100vh;display:grid;place-items:center;background:#242930;color:#fff;font-family:Manrope,system-ui,sans-serif;text-align:center}
  .logo{display:inline-flex;align-items:center;gap:12px;font-weight:800;font-size:34px;letter-spacing:.04em}
  h1{font-size:54px;line-height:1.05;text-transform:uppercase;margin:28px 0 14px;max-width:980px}
  h1 em{font-style:normal;color:#f64c3f} p{font-size:22px;color:#d6d7d9;margin:0}
  small{display:block;margin-top:44px;color:#9a9ca3;font-size:16px}</style></head><body><div>
  <div class="logo"><svg width="40" height="40" viewBox="0 0 24 24"><path d="M2.5 14.5c2.6-5.2 5.4-5.2 8 0s5.4 5.2 8 0" fill="none" stroke="#f64c3f" stroke-width="2.6" stroke-linecap="round"/><circle cx="20.5" cy="9.5" r="2.2" fill="#f64c3f"/></svg>HILO</div>
  <h1>${titulo}</h1><p>${subtitulo}</p><small>${pie}</small></div></body></html>`;
}

(async () => {
  fs.mkdirSync(SALIDA, { recursive: true });
  await fetch(`${BASE}/api/fichas/llamada_01/reiniciar`, { method: "POST", redirect: "manual" });
  const navegador = await chromium.launch();
  const contexto = await navegador.newContext({
    viewport: { width: ANCHO, height: ALTO }, deviceScaleFactor: 1,
    recordVideo: { dir: SALIDA, size: { width: ANCHO, height: ALTO } },
  });
  // Note when each voice starts, pauses or ends, so mezclar_voces.py can rebuild the sound.
  const voces = [];
  await contexto.addInitScript(() => {
    // The panel's Audio objects are not in the page, so their events are caught on the elements themselves.
    const nota = (a, ev) => console.log("VOZ " + JSON.stringify({ ev, t: Date.now(), src: a.currentSrc || a.src, desde: a.currentTime, ritmo: a.playbackRate }));
    const { play, pause } = HTMLMediaElement.prototype;
    HTMLMediaElement.prototype.play = function () {
      if (!this.__nota) { this.__nota = true; this.addEventListener("playing", () => nota(this, "play")); this.addEventListener("ended", () => nota(this, "ended")); }
      return play.call(this);
    };
    HTMLMediaElement.prototype.pause = function () { if (!this.paused) nota(this, "pause"); return pause.call(this); };
  });
  const p = await contexto.newPage();
  const inicio = Date.now();
  p.on("console", (m) => { if (m.text().startsWith("VOZ ")) { const v = JSON.parse(m.text().slice(4)); v.t -= inicio; voces.push(v); } });
  const AVISO = "Personal project · Fictional brand, people and data · No official relationship with Onlive.ai";

  // 0 · Title card
  await p.setContent(cartela("The expert helps you decide. <em>Hilo makes sure nothing is forgotten.</em>",
    "The sales video call, turned into a decision page the client takes away.", AVISO));
  await espera(4500);

  // Home
  await p.goto(`${BASE}/`); await espera(3200);
  await bajar(p, "#llamadas", "start"); await espera(1600);
  await pulsar(p, '.llamada a[href="/panel/llamada_01"]'); await espera(300);

  // 1 · Expert panel, live
  await p.waitForURL(`${BASE}/panel/llamada_01`); await espera(800);
  await rotulo(p, "1", "During the video call, Hilo notes what Marta needs (with AI voices)");
  await pulsar(p, "#reproducir");
  await espera(24000);
  await pulsar(p, "#final"); await espera(900);
  await rotulo(p, "1", "…in her own words, and narrows the range down to the finalists that really suit her");
  await apuntar(p, "#criterios"); await espera(5500);

  // 2 · Approve
  await rotulo(p, "2", "After the call, Laura reviews her recommendation and approves it with one click");
  await apuntar(p, "#motivo"); await espera(1500);
  await pulsar(p, "#aprobar"); await espera(2200);

  // 3 · Your decision
  await p.goto(`${BASE}/decision/llamada_01`); await espera(800);
  await rotulo(p, "3", "Marta gets “Your decision”: Laura's recommendation, in Laura's own words");
  await espera(3500);
  await bajar(p, "#titulo-finalistas");
  await rotulo(p, "3", "Her finalists, compared with what she asked for. Figures come from the sheets, never from the AI");
  await espera(4500);
  await bajar(p, "#titulo-ysi", "start");
  await rotulo(p, "3", "What if there were seven of them one day? Hilo recalculates with the same rules, without touching the page");
  await pulsar(p, ".opciones-ysi .boton"); await espera(3800);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await espera(900);

  // 4 · Ask Laura
  await rotulo(p, "4", "A question days later? If it's on the sheets, Hilo answers right away");
  await escribir(p, "#texto-pregunta", "Will the baby's pushchair fit in the boot?");
  await pulsar(p, "#enviar-pregunta"); await espera(3000);
  await rotulo(p, "4", "If not, it passes it on to Laura");
  await escribir(p, "#texto-pregunta", "Can you help me with the insurance?");
  await pulsar(p, "#enviar-pregunta"); await espera(2000);

  await p.goto(`${BASE}/panel/llamada_01`); await espera(1800);
  await rotulo(p, "4", "Laura sees it in her panel and answers");
  await escribir(p, ".pregunta textarea", "Of course. Tomorrow I'll send you three insurance quotes for the Brisa.");
  await pulsar(p, "[data-responder]"); await espera(1500);

  await p.goto(`${BASE}/decision/llamada_01`); await espera(800);
  await rotulo(p, "4", "…and Marta has it on her page, without explaining anything again");
  await bajar(p, ".burbuja.experto"); await espera(3000);

  // 5 · Book a test drive
  await rotulo(p, "5", "She books the test drive");
  await pulsar(p, ".tarjeta.paso .js-reservar"); await espera(800);
  await pulsar(p, "label.opcion:has(input[name=fecha]) >> nth=1");
  await pulsar(p, 'label.opcion:has(input[value="17:00"])');
  await pulsar(p, "#enviar-reserva"); await espera(1500);
  await rotulo(p, "5", "Requested: the steps at the top move forward by themselves"); await espera(2500);

  await p.goto(`${BASE}/panel/llamada_01`); await espera(1800);
  await rotulo(p, "5", "Laura confirms it from her panel");
  await escribir(p, "#nota-solicitud", "See you at the dealership. Bring your driving licence.");
  await pulsar(p, "#confirmar-solicitud"); await espera(1500);

  await p.goto(`${BASE}/decision/llamada_01`); await espera(800);
  await rotulo(p, "✓", "Test drive confirmed by Laura. All Marta has to do is decide");
  await apuntar(p, ".pasos li:nth-child(3)"); await espera(2500);

  // 6 · Until she decides: what's new, cost, family and “I've decided”
  await bajar(p, "#titulo-novedades", "start");
  await rotulo(p, "6", "Hilo keeps an eye on her finalists: if a price drops, it tells her (simulated alerts)"); await espera(3200);
  await bajar(p, "#titulo-coste", "start");
  await rotulo(p, "6", "What it would really cost her over 5 years, with her own mileage");
  await p.fill("#km-coste", "25000"); await p.dispatchEvent("#km-coste", "input"); await espera(3200);
  await fetch(`${BASE}/api/familia/llamada_01`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nombre: "Andrés", modelo: "aurea_terra", comentario: "I'm the one driving to Asturias: I want to try both." }) });
  await bajar(p, "#titulo-familia", "start");
  await rotulo(p, "6", "They decide as a family: her husband wasn't on the call and votes from his phone"); await espera(1800);
  await escribir(p, "#voto-comentario", "It fits the budget and day-to-day driving is cheaper.");
  await pulsar(p, '#form-voto label.opcion:has(input[value="aurea_brisa_lr"])');
  await pulsar(p, "#enviar-voto"); await espera(2400);
  await bajar(p, "#titulo-prueba", "start");
  await rotulo(p, "6", "And a test-drive checklist, made from what she told Laura"); await espera(3000);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await espera(900);
  await rotulo(p, "✓", "Once she's sure: “I've decided”");
  await pulsar(p, "#decidir .js-decidir"); await espera(700);
  await pulsar(p, "#confirmar-decidir"); await espera(3200);
  await rotulo(p, "✓", "Laura sees it in her panel and prepares the offer. And her AI assistant can read the page through an MCP connector");
  await espera(3500);

  // Closing card
  await p.setContent(cartela("The expert helps you decide. <em>Hilo makes sure nothing is forgotten.</em>",
    "Python · FastAPI · Pydantic · SQLite · MCP · English & Spanish · AI voices · 150+ tests", AVISO));
  await espera(4500);

  const video = p.video();
  await contexto.close();
  const destino = path.join(SALIDA, "demo.webm");
  fs.renameSync(await video.path(), destino);
  fs.writeFileSync(path.join(SALIDA, "voces.json"), JSON.stringify(voces, null, 1));
  await navegador.close();
  await fetch(`${BASE}/api/fichas/llamada_01/reiniciar`, { method: "POST", redirect: "manual" });
  console.log(destino);
})();
