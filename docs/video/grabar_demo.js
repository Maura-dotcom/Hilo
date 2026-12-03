// Graba el vídeo de la demo de Hilo (historia de Marta) con Playwright, sin voz y con rótulos.
//
//   1. Arranca la web con una base de datos vacía:
//        HILO_DB=/tmp/demo.sqlite3 uv run uvicorn app.main:app --port 8000
//   2. node docs/video/grabar_demo.js [carpeta_salida] [url_base]
//   3. ffmpeg convierte el .webm en MP4 y GIF (ver docs/video/README.md).
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const SALIDA = process.argv[2] || "salida/video";
const BASE = process.argv[3] || "http://127.0.0.1:8000";
const ANCHO = 1280, ALTO = 720;
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

// Rótulo inferior y puntero falso (Playwright no graba el ratón).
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
  return `<!doctype html><html><head><meta charset="utf-8">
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
  const p = await contexto.newPage();
  const AVISO = "Proyecto personal · Marca, personas y datos ficticios · Sin relación oficial con Onlive.ai";

  // 0 · Cartela
  await p.setContent(cartela("El experto ayuda a decidir. <em>Hilo se encarga de que nada se olvide.</em>",
    "La videollamada de venta, convertida en una ficha de decisión que el cliente se lleva.", AVISO));
  await espera(4500);

  // Inicio
  await p.goto(`${BASE}/`); await espera(3200);
  await bajar(p, "#llamadas", "start"); await espera(1600);
  await pulsar(p, '.llamada a[href="/panel/llamada_01"]'); await espera(300);

  // 1 · Panel del experto en directo
  await p.waitForURL(`${BASE}/panel/llamada_01`); await espera(800);
  await rotulo(p, "1", "Durante la videollamada, Hilo anota lo que necesita Marta");
  await pulsar(p, '.velocidad button[data-ms="250"]');
  await pulsar(p, "#reproducir");
  await espera(6000);
  await rotulo(p, "1", "…con sus palabras, y reduce el catálogo a los finalistas que de verdad le sirven");
  await espera(7000);

  // 2 · Aprobar
  await pulsar(p, "#final"); await espera(1200);
  await rotulo(p, "2", "Al colgar, Laura revisa su recomendación y la aprueba con un clic");
  await apuntar(p, "#motivo"); await espera(1500);
  await pulsar(p, "#aprobar"); await espera(2200);

  // 3 · Tu decisión
  await p.goto(`${BASE}/decision/llamada_01`); await espera(800);
  await rotulo(p, "3", "Marta recibe «Tu decisión»: la recomendación de Laura, con sus palabras");
  await espera(3500);
  await bajar(p, "#titulo-finalistas");
  await rotulo(p, "3", "Sus finalistas, comparados con lo que pidió. Las cifras salen de las fichas, nunca de la IA");
  await espera(4500);
  await bajar(p, "#titulo-ysi", "start");
  await rotulo(p, "3", "¿Y si un día fueran siete? Hilo lo recalcula con las mismas reglas, sin tocar la ficha");
  await pulsar(p, ".opciones-ysi .boton"); await espera(3800);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await espera(900);

  // 4 · Preguntar a Laura
  await rotulo(p, "4", "¿Una duda días después? Si está en las fichas, Hilo responde al momento");
  await escribir(p, "#texto-pregunta", "¿Cabe el carrito del bebé en el maletero?");
  await pulsar(p, "#enviar-pregunta"); await espera(3000);
  await rotulo(p, "4", "Si no, se la pasa a Laura");
  await escribir(p, "#texto-pregunta", "¿Me podéis ayudar con el seguro?");
  await pulsar(p, "#enviar-pregunta"); await espera(2000);

  await p.goto(`${BASE}/panel/llamada_01`); await espera(1800);
  await rotulo(p, "4", "Laura la ve en su panel y contesta");
  await escribir(p, ".pregunta textarea", "Claro. Mañana te mando tres presupuestos de seguro para el Brisa.");
  await pulsar(p, "[data-responder]"); await espera(1500);

  await p.goto(`${BASE}/decision/llamada_01`); await espera(800);
  await rotulo(p, "4", "…y Marta lo tiene en su página, sin volver a contar nada");
  await bajar(p, ".burbuja.experto"); await espera(3000);

  // 5 · Reservar prueba
  await rotulo(p, "5", "Reserva la prueba de conducción");
  await pulsar(p, ".tarjeta.paso .js-reservar"); await espera(800);
  await pulsar(p, "label.opcion:has(input[name=fecha]) >> nth=1");
  await pulsar(p, 'label.opcion:has(input[value="17:00"])');
  await pulsar(p, "#enviar-reserva"); await espera(1500);
  await rotulo(p, "5", "Solicitada: los pasos de arriba avanzan solos"); await espera(2500);

  await p.goto(`${BASE}/panel/llamada_01`); await espera(1800);
  await rotulo(p, "5", "Laura la confirma desde su panel");
  await escribir(p, "#nota-solicitud", "Te espero en el concesionario. Trae el carné.");
  await pulsar(p, "#confirmar-solicitud"); await espera(1500);

  await p.goto(`${BASE}/decision/llamada_01`); await espera(800);
  await rotulo(p, "✓", "Prueba confirmada por Laura. Marta solo tiene que decidir");
  await apuntar(p, ".pasos li:nth-child(3)"); await espera(2500);

  // 6 · Hasta que decide: novedades, coste, familia y «Ya he decidido»
  await bajar(p, "#titulo-novedades", "start");
  await rotulo(p, "6", "Hilo vigila sus finalistas: si baja un precio, se lo cuenta (avisos simulados)"); await espera(3200);
  await bajar(p, "#titulo-coste", "start");
  await rotulo(p, "6", "Lo que le costaría de verdad en 5 años, con sus kilómetros");
  await p.fill("#km-coste", "25000"); await p.dispatchEvent("#km-coste", "input"); await espera(3200);
  await fetch(`${BASE}/api/familia/llamada_01`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nombre: "Andrés", modelo: "aurea_terra", comentario: "Voy a conducir yo hasta Asturias: quiero probar los dos." }) });
  await bajar(p, "#titulo-familia", "start");
  await rotulo(p, "6", "Lo deciden en familia: su marido no estuvo en la llamada y vota desde su móvil"); await espera(1800);
  await escribir(p, "#voto-comentario", "Entra en presupuesto y el día a día sale más barato.");
  await pulsar(p, '#form-voto label.opcion:has(input[value="aurea_brisa_lr"])');
  await pulsar(p, "#enviar-voto"); await espera(2400);
  await bajar(p, "#titulo-prueba", "start");
  await rotulo(p, "6", "Y una lista para la prueba, hecha con lo que contó"); await espera(3000);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await espera(900);
  await rotulo(p, "✓", "Cuando lo tiene claro: «Ya he decidido»");
  await pulsar(p, "#decidir .js-decidir"); await espera(700);
  await pulsar(p, "#confirmar-decidir"); await espera(3200);
  await rotulo(p, "✓", "Laura lo ve en su panel y prepara la oferta. Y su asistente de IA puede consultar la ficha con un conector MCP");
  await espera(3500);

  // Cartela final
  await p.setContent(cartela("El experto ayuda a decidir. <em>Hilo se encarga de que nada se olvide.</em>",
    "Python · FastAPI · Pydantic · SQLite · MCP · más de 100 tests", AVISO));
  await espera(4500);

  const video = p.video();
  await contexto.close();
  const destino = path.join(SALIDA, "demo.webm");
  fs.renameSync(await video.path(), destino);
  await navegador.close();
  await fetch(`${BASE}/api/fichas/llamada_01/reiniciar`, { method: "POST", redirect: "manual" });
  console.log(destino);
})();
