"""Erzeugt die Beispiel-Konfigurationen in resources/examples/*.json.

Die Beispiele sind Python-Dicts, damit HTML/CSS/JS ohne JSON-Escaping lesbar bleiben.
Aufruf:  python scripts/build_examples.py
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "resources" / "examples"

# ---------------------------------------------------------------------------------------------
# 1. Alle Fragetypen mit dem automatischen Standard-Layout
# ---------------------------------------------------------------------------------------------
GRUNDLAGEN = {
    "v": 1,
    "title": "Digitaltechnik – alle Fragetypen im Überblick",
    "feedback": {"mode": "on", "level": "detail"},
    "questions": [
        {"id": "c1", "type": "choice", "points": 1, "prompt": "Wie viele Bit hat ein **Byte**?", "shuffle": True,
         "options": [{"id": "a", "text": "4"}, {"id": "b", "text": "8"}, {"id": "c", "text": "16"}, {"id": "d", "text": "32"}],
         "solution": {"correct": ["b"]}, "explain": "1 Byte = 8 Bit."},
        {"id": "c2", "type": "choice", "multiple": True, "points": 2, "shuffle": True,
         "prompt": "Welche Binärzahlen sind **gerade**? (mehrere Antworten möglich)",
         "options": [{"id": "a", "text": "1010"}, {"id": "b", "text": "1101"}, {"id": "c", "text": "1110"}, {"id": "d", "text": "0111"}],
         "solution": {"correct": ["a", "c"]}, "explain": "Gerade Zahlen enden im Binärsystem auf 0."},
        {"id": "m1", "type": "match", "points": 2, "prompt": "Ordne jeder Formel die passende Beschreibung zu. (Ziehen oder antippen)",
         "items": [{"id": "and", "text": "A ∧ B"}, {"id": "or", "text": "A ∨ B"}, {"id": "not", "text": "A̅"},
                   {"id": "xor", "text": "(A ∧ B̅) ∨ (A̅ ∧ B)"}],
         "targets": [{"id": "t_and", "text": "Ausgang ist 1, wenn beide Eingänge 1 sind"},
                     {"id": "t_or", "text": "Ausgang ist 1, wenn mindestens ein Eingang 1 ist"},
                     {"id": "t_not", "text": "Invertiert den Eingang"},
                     {"id": "t_xor", "text": "Ausgang ist 1, wenn die Eingänge verschieden sind"}],
         "solution": {"and": "t_and", "or": "t_or", "not": "t_not", "xor": "t_xor"}},
        {"id": "o1", "type": "order", "points": 2, "prompt": "Sortiere die Einheiten von **klein nach groß**.",
         "items": [{"id": "bit", "text": "Bit"}, {"id": "byte", "text": "Byte"}, {"id": "kb", "text": "Kilobyte"},
                   {"id": "mb", "text": "Megabyte"}, {"id": "gb", "text": "Gigabyte"}],
         "solution": ["bit", "byte", "kb", "mb", "gb"]},
        {"id": "t1", "type": "text", "points": 1, "prompt": "Welcher Dezimalzahl entspricht `1010`? (Zahl oder Wort)", "placeholder": "Antwort",
         "solution": {"patterns": ["\\s*(10|zehn)\\s*"], "flags": "i"}, "explain": "8 + 2 = 10"},
        {"id": "n1", "type": "number", "points": 1, "base": 2, "unit": "(binär)", "prompt": "Schreibe die Dezimalzahl **13** im Binärsystem.",
         "solution": {"value": 13, "base": 2}, "explain": "13 = 8 + 4 + 1 = 1101"},
        {"id": "g1", "type": "gaps", "points": 3, "prompt": "Ergänze die Lücken.",
         "text": "Ein [[g1]] besteht aus [[g2]] Bit. Der Hexadezimalwert [[g3]] entspricht dezimal 255.",
         "gaps": {"g1": {"options": ["Nibble", "Byte", "Word"]}, "g2": {"size": 3}, "g3": {"size": 3}},
         "solution": {"g1": "Byte", "g2": "8", "g3": {"patterns": ["(0x)?ff"], "flags": "i"}}},
    ],
}

# ---------------------------------------------------------------------------------------------
# 2. Eigene Oberfläche: Bit-Schalter (freies HTML/CSS/JS, Antwort per Page.setAnswer)
# ---------------------------------------------------------------------------------------------
BINAER_HTML = """
<div class="stage">
  <h1>Binär-Schalter</h1>
  <p class="lead">Tippe auf die Schalter, um Bits zu setzen. Der Dezimalwert wird live berechnet.</p>
  <div id="bits" class="bits" role="group" aria-label="8 Bit"></div>
  <div class="readout"><span id="bin">00000000</span><span class="eq">=</span><span id="dec">0</span></div>
  <lp-question q="target"></lp-question>
  <lp-question q="dec"></lp-question>
  <div class="actions"><lp-check label="Antworten prüfen"></lp-check><lp-score></lp-score></div>
</div>
"""
BINAER_CSS = """
:root { --lp-bg: transparent; --lp-fg: #eaf6ff; --lp-card: rgba(255,255,255,.08); --lp-card2: rgba(255,255,255,.12);
  --lp-border: rgba(255,255,255,.22); --lp-primary: #22d3ee; --lp-accent: #a78bfa; --lp-primary-fg: #06202a; --lp-muted: #b6c8d9; }
html { background: radial-gradient(1200px 700px at 15% -10%, #1e3a8a 0, transparent 60%), radial-gradient(900px 600px at 100% 10%, #6d28d9 0, transparent 55%), #0b1020; min-height: 100%; }
.stage { max-width: 860px; margin: 0 auto; padding: clamp(14px, 4vw, 36px); display: grid; gap: 18px; }
h1 { font-size: clamp(1.6rem, 6vw, 2.6rem); background: linear-gradient(90deg, #22d3ee, #a78bfa); -webkit-background-clip: text; background-clip: text; color: transparent; margin: 0; }
.lead { margin: 0; color: var(--lp-muted); }
.bits { display: grid; grid-template-columns: repeat(auto-fit, minmax(62px, 1fr)); gap: 10px; }
.bit { appearance: none; border: 1px solid var(--lp-border); border-radius: 16px; padding: 10px 4px 12px; color: var(--lp-fg); cursor: pointer;
  background: var(--lp-card); display: grid; gap: 6px; justify-items: center; transition: transform .1s, background .2s, box-shadow .2s; min-height: 92px; }
.bit:active { transform: scale(.95); }
.bit .w { font-size: .8rem; color: var(--lp-muted); }
.bit .v { font-size: 2rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.bit[aria-pressed="true"] { background: linear-gradient(160deg, #22d3ee, #6366f1); color: #04141c; box-shadow: 0 0 24px rgba(34,211,238,.55); }
.bit[aria-pressed="true"] .w { color: #04141ccc; }
.bits[data-state="correct"] .bit[aria-pressed="true"] { background: linear-gradient(160deg, #4ade80, #22c55e); box-shadow: 0 0 24px rgba(74,222,128,.6); }
.bits[data-state="wrong"] .bit[aria-pressed="true"] { background: linear-gradient(160deg, #fb7185, #ef4444); box-shadow: 0 0 24px rgba(248,113,113,.55); }
.readout { display: flex; gap: 14px; align-items: baseline; justify-content: center; font: 700 clamp(1.4rem, 7vw, 2.4rem) var(--lp-mono); flex-wrap: wrap; }
.readout .eq { color: var(--lp-muted); }
#dec { color: #22d3ee; min-width: 3ch; text-align: right; }
.actions { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
"""
BINAER_JS = """
const weights = [128, 64, 32, 16, 8, 4, 2, 1];
const holder = document.getElementById('bits');
let bits = Array.isArray(Page.getAnswer('target')) ? Page.getAnswer('target').slice() : Array(8).fill(0);

weights.forEach((w, i) => {
  holder.append(Page.el('button', { type: 'button', class: 'bit', 'data-i': i, 'aria-pressed': 'false', 'aria-label': 'Bit mit Wert ' + w,
    onclick() { if (!Page.active) return; bits[i] = bits[i] ? 0 : 1; save(); } },
    Page.el('span', { class: 'w', text: w }), Page.el('span', { class: 'v', text: '0' })));
});

function draw() {
  holder.querySelectorAll('.bit').forEach((b, i) => { b.setAttribute('aria-pressed', bits[i] ? 'true' : 'false'); b.querySelector('.v').textContent = bits[i]; });
  document.getElementById('bin').textContent = bits.join('');
  document.getElementById('dec').textContent = bits.reduce((s, b, i) => s + b * weights[i], 0);
}
function save() { holder.dataset.state = ''; Page.setAnswer('target', bits.slice()); draw(); }

// Wenn die Antwort von außen kommt (z. B. Wechsel PC <-> Handy), Anzeige aktualisieren
Page.on('results', d => { const r = d.results.find(x => x.id === 'target'); holder.dataset.state = r ? r.state : ''; });
draw();
"""
BINAER = {
    "v": 1, "title": "Binär-Schalter (eigene Oberfläche, Datensatz-Varianten)",
    "page": {"html": BINAER_HTML, "css": BINAER_CSS, "js": BINAER_JS, "libs": []},
    "view": {"height": "auto", "minHeight": 520, "theme": "dark", "background": "#0b1020"},
    "feedback": {"mode": "on", "level": "detail"},
    # Datensatz-Variablen in LeTTo anlegen: n und m als ganze Zahlen 1..255 (je Schüler zufällig)
    "varDefaults": {"n": 77, "m": 181},
    "derive": [
        {"name": "nbits", "fn": "bits", "args": ["n", 8]},
        {"name": "nbin", "fn": "bin", "args": ["n", 8]},
        {"name": "mbin", "fn": "bin", "args": ["m", 8], "public": True},
        {"name": "mhex", "fn": "hex", "args": ["m"]},
    ],
    "questions": [
        {"id": "target", "type": "value", "points": 2, "prompt": "Stelle die Zahl **{{n}}** im Binärsystem dar.",
         "solution": {"equalsVar": "nbits"}, "explain": "{{n}} = {{nbin}}"},
        {"id": "dec", "type": "number", "points": 1, "prompt": "Welchen Dezimalwert hat die Binärzahl `{{mbin}}`?",
         "inputmode": "numeric", "solution": {"value": "{{=m}}"}},
        {"id": "hex", "type": "text", "points": 1, "mono": True, "prompt": "Schreibe `{{mbin}}` hexadezimal (ohne Präfix).",
         "solution": {"patterns": ["(0x)?0*{{mhex}}"], "flags": "i"}, "explain": "{{mbin}} = {{mhex}} (hex)"},
    ],
}
BINAER["page"]["html"] = BINAER_HTML.replace('<lp-question q="dec"></lp-question>', '<lp-question q="dec"></lp-question>\n  <lp-question q="hex"></lp-question>')

# ---------------------------------------------------------------------------------------------
# 3. Simulation mit Canvas: Ohmsches Gesetz
# ---------------------------------------------------------------------------------------------
OHM_HTML = """
<div class="lab">
  <h1>Ohmsches Gesetz</h1>
  <div id="sim"></div>
  <label class="ctrl">Spannung U <input id="u" type="range" min="0" max="24" step="0.1" value="0"><output id="uout">0 V</output></label>
  <div class="grid">
    <lp-question q="u"></lp-question>
    <lp-question q="p"></lp-question>
    <lp-question q="x"></lp-question>
  </div>
  <div class="actions"><lp-check></lp-check><lp-score></lp-score></div>
</div>
"""
OHM_CSS = """
:root { --lp-bg: #f5f7fb; --lp-primary: #0ea5e9; --lp-accent: #6366f1; }
:root[data-dark] { --lp-bg: #0f172a; }
.lab { max-width: 900px; margin: 0 auto; padding: clamp(10px, 3vw, 28px); display: grid; gap: 14px; }
h1 { margin: 0; font-size: clamp(1.4rem, 5vw, 2.1rem); }
#sim { border-radius: 16px; overflow: hidden; background: #0b1220; box-shadow: var(--lp-shadow); }
.ctrl { display: grid; grid-template-columns: auto 1fr auto; gap: 12px; align-items: center; font-weight: 700; }
.ctrl input { width: 100%; height: 46px; accent-color: var(--lp-primary); }
.ctrl output { min-width: 5em; text-align: right; font-variant-numeric: tabular-nums; }
.grid { display: grid; gap: 12px; }
.actions { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
@media (min-width: 760px) { .grid { grid-template-columns: 1fr 1fr; } .grid lp-question:first-child { grid-column: 1 / -1; } }
"""
OHM_JS = """
const R = 24;                                    // fester Widerstand in Ohm
const slider = document.getElementById('u'), out = document.getElementById('uout');
let U = Number(Page.getAnswer('u')) || 0;
slider.value = U;
let phase = 0;

const sim = Page.canvas('#sim', { aspect: 0.42, draw(ctx, w, h) {
  const I = U / R, dark = '#0b1220';
  const m = Math.min(w, h) * 0.14, x0 = m * 1.2, y0 = m, x1 = w - m * 1.2, y1 = h - m;
  const path = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  ctx.fillStyle = dark; ctx.fillRect(0, 0, w, h);
  ctx.lineWidth = 6; ctx.strokeStyle = '#475569'; ctx.lineJoin = 'round';
  ctx.beginPath(); path.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.stroke();
  // Widerstand (oben) und Batterie (links)
  ctx.fillStyle = '#f59e0b'; ctx.fillRect(w / 2 - m * 1.2, y0 - m * 0.35, m * 2.4, m * 0.7);
  ctx.fillStyle = '#0b1220'; ctx.font = `700 ${Math.max(12, m * 0.4)}px system-ui`; ctx.textAlign = 'center';
  ctx.fillText(R + ' Ω', w / 2, y0 + m * 0.14);
  ctx.fillStyle = '#22d3ee'; ctx.fillRect(x0 - m * 0.5, (y0 + y1) / 2 - m * 0.9, m, m * 1.8);
  ctx.fillStyle = '#22d3ee'; ctx.textAlign = 'left'; ctx.font = `700 ${Math.max(12, m * 0.45)}px system-ui`;
  ctx.fillText(U.toFixed(1) + ' V', x0 + m * 0.7, (y0 + y1) / 2 + m * 0.16); ctx.textAlign = 'center';
  // Elektronen: Geschwindigkeit proportional zum Strom
  const len = 2 * ((x1 - x0) + (y1 - y0)), n = 26;
  ctx.fillStyle = '#38bdf8';
  for (let k = 0; k < n; k++) {
    let d = ((k / n) * len + phase) % len, x, y;
    const a = x1 - x0, b = y1 - y0;
    if (d < a) { x = x0 + d; y = y0; } else if ((d -= a) < b) { x = x1; y = y0 + d; } else if ((d -= b) < a) { x = x1 - d; y = y1; } else { d -= a; x = x0; y = y1 - d; }
    ctx.beginPath(); ctx.arc(x, y, Math.max(3, m * 0.1), 0, 7); ctx.fill();
  }
  // Amperemeter
  ctx.fillStyle = '#e2e8f0'; ctx.font = `800 ${Math.max(16, m * 0.6)}px ui-monospace, monospace`;
  ctx.fillText('I = ' + I.toFixed(2) + ' A', w / 2, h / 2 + m * 0.2);
} });

let last = performance.now();
(function tick(now) {
  const I = U / R;
  phase += I * 260 * Math.min(0.05, (now - last) / 1000); last = now;
  sim.redraw(); requestAnimationFrame(tick);
})(last);

slider.addEventListener('input', () => {
  if (!Page.active) return;
  U = Number(slider.value);
  out.textContent = U.toFixed(1) + ' V';
  Page.setAnswer('u', U);
});
out.textContent = U.toFixed(1) + ' V';
slider.disabled = !Page.active;
"""
OHM = {
    "v": 1, "title": "Ohmsches Gesetz (Simulation)",
    "page": {"html": OHM_HTML, "css": OHM_CSS, "js": OHM_JS, "libs": []},
    "view": {"height": "auto", "minHeight": 560, "theme": "auto"},
    "feedback": {"mode": "on", "level": "detail"},
    "questions": [
        {"id": "u", "type": "number", "ui": "none", "points": 2, "unit": "V",
         "prompt": "Stelle mit dem Regler die Spannung so ein, dass durch den Widerstand **0,25 A** fließen."},
        {"id": "p", "type": "number", "points": 1, "unit": "W", "prompt": "Welche Leistung wird bei **U = 12 V** und **R = 24 Ω** umgesetzt?"},
        {"id": "x", "type": "choice", "points": 1, "prompt": "Was passiert mit dem Strom, wenn die Spannung verdoppelt wird?",
         "options": [{"id": "a", "text": "Er verdoppelt sich."}, {"id": "b", "text": "Er halbiert sich."},
                     {"id": "c", "text": "Er bleibt gleich."}, {"id": "d", "text": "Er vervierfacht sich."}]},
    ],
}
OHM["questions"][0]["solution"] = {"value": 6, "tol": 0.2, "hints": True}
OHM["questions"][0]["explain"] = "I = U / R, also U = I · R = 0,25 A · 24 Ω = 6 V"
OHM["questions"][1]["solution"] = {"value": 6, "tol": 0.05}
OHM["questions"][1]["explain"] = "P = U² / R = 144 / 24 = 6 W"
OHM["questions"][2]["solution"] = {"correct": ["a"]}
OHM["questions"][2]["explain"] = "Bei konstantem Widerstand ist I proportional zu U."

EXAMPLES = {"01_grundlagen": GRUNDLAGEN, "02_binaer_schalter": BINAER, "03_ohmsches_gesetz": OHM}

# ---------------------------------------------------------------------------------------------
# 4. Datensatz-Variablen aus LeTTo ({{U}}, {{R}}) mit Standardwerten für die Vorschau
# ---------------------------------------------------------------------------------------------
DATASET = {
    "v": 1, "title": "Rechenaufgabe mit Datensatz-Variablen",
    "varDefaults": {"U": 12, "R": 24},
    "feedback": {"mode": "on", "level": "detail"},
    "questions": [
        {"id": "i", "type": "number", "points": 2, "unit": "A", "inputmode": "decimal",
         "prompt": "An einem Widerstand von **{{R}} Ω** liegt eine Spannung von **{{U}} V**. Berechne den Strom.",
         "solution": {"value": "{{=U/R}}", "tol": 1, "tolMode": "percent", "hints": True},
         "explain": "I = U / R = {{U}} V / {{R}} Ω = {{=U/R}} A"},
        {"id": "p", "type": "number", "points": 1, "unit": "W", "prompt": "Welche Leistung wird dabei umgesetzt?",
         "solution": {"value": "{{=U*U/R}}", "tol": 1, "tolMode": "percent"}, "explain": "P = U² / R = {{=U*U/R}} W"},
        {"id": "t", "type": "text", "points": 1, "prompt": "Wie heißt die Einheit des Widerstands? (Wort oder Symbol)",
         "solution": {"patterns": ["ohm", "Ω"], "flags": "i"}},
    ],
}

# ---------------------------------------------------------------------------------------------
# 5. Diagramm mit Chart.js (Bibliothek wird vom Plugin-Server ausgeliefert)
# ---------------------------------------------------------------------------------------------
KENNLINIE_HTML = """
<div class="wrap">
  <h1>Widerstandsgerade</h1>
  <div class="chartbox"><canvas id="chart"></canvas></div>
  <label class="ctrl">Widerstand R <input id="r" type="range" min="10" max="100" step="1" value="20"><output id="rout"></output></label>
  <lp-question q="r"></lp-question>
  <lp-question q="s"></lp-question>
  <div class="actions"><lp-check></lp-check><lp-score></lp-score></div>
</div>
"""
KENNLINIE_CSS = """
.wrap { max-width: 880px; margin: 0 auto; padding: clamp(10px, 3vw, 26px); display: grid; gap: 14px; }
h1 { margin: 0; font-size: clamp(1.4rem, 5vw, 2rem); }
.chartbox { position: relative; height: clamp(220px, 45vw, 360px); background: var(--lp-card); border-radius: 16px; padding: 10px; border: 1px solid var(--lp-border); }
.ctrl { display: grid; grid-template-columns: auto 1fr auto; gap: 12px; align-items: center; font-weight: 700; }
.ctrl input { width: 100%; height: 46px; accent-color: var(--lp-primary); }
.ctrl output { min-width: 5em; text-align: right; font-variant-numeric: tabular-nums; }
.actions { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
"""
KENNLINIE_JS = """
const slider = document.getElementById('r'), out = document.getElementById('rout');
let R = Number(Page.getAnswer('r')) || 20;
slider.value = R; slider.disabled = !Page.active;
const volts = Array.from({ length: 21 }, (_, i) => i);
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

const chart = new Chart(document.getElementById('chart'), {
  type: 'line',
  data: { labels: volts, datasets: [{ label: 'I in A', data: volts.map(u => u / R), borderWidth: 3, pointRadius: 0, tension: 0 }] },
  options: { responsive: true, maintainAspectRatio: false, animation: false,
    scales: { x: { title: { display: true, text: 'U in V' } }, y: { min: 0, max: 2, title: { display: true, text: 'I in A' } } },
    plugins: { legend: { display: false } } },
});
function paintTheme() {
  const fg = css('--lp-fg'), grid = css('--lp-border');
  chart.options.scales.x.ticks.color = chart.options.scales.y.ticks.color = fg;
  chart.options.scales.x.title.color = chart.options.scales.y.title.color = fg;
  chart.options.scales.x.grid.color = chart.options.scales.y.grid.color = grid;
  chart.data.datasets[0].borderColor = css('--lp-primary');
  chart.update();
}
function update() { chart.data.datasets[0].data = volts.map(u => u / R); out.textContent = R + ' Ω'; chart.update(); }
slider.addEventListener('input', () => { R = Number(slider.value); update(); Page.setAnswer('r', R); });
Page.on('theme', paintTheme);
paintTheme(); update();
"""
KENNLINIE = {
    "v": 1, "title": "Kennlinie mit Chart.js",
    "page": {"html": KENNLINIE_HTML, "css": KENNLINIE_CSS, "js": KENNLINIE_JS, "libs": ["chart"]},
    "view": {"height": "auto", "minHeight": 560},
    "feedback": {"mode": "on", "level": "detail"},
    "questions": [
        {"id": "r", "type": "number", "ui": "none", "points": 2, "unit": "Ω",
         "prompt": "Stelle R so ein, dass bei **10 V** genau **0,2 A** fließen.",
         "solution": {"value": 50, "tol": 1, "hints": True}, "explain": "R = U / I = 10 V / 0,2 A = 50 Ω"},
        {"id": "s", "type": "choice", "points": 1, "prompt": "Was passiert mit der Steigung der Geraden, wenn R größer wird?",
         "options": [{"id": "a", "text": "Sie wird flacher."}, {"id": "b", "text": "Sie wird steiler."}, {"id": "c", "text": "Sie bleibt gleich."}],
         "solution": {"correct": ["a"]}, "explain": "Die Steigung ist 1/R."},
    ],
}
EXAMPLES.update({"04_datensatz_variablen": DATASET, "05_kennlinie_chartjs": KENNLINIE})

from examples_digital import EXAMPLES_DIGITAL  # noqa: E402  (Beispiele zur Digitaltechnik)

EXAMPLES.update(EXAMPLES_DIGITAL)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, config in EXAMPLES.items():
        (OUT / f"{name}.json").write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
        print("geschrieben:", OUT / f"{name}.json")


if __name__ == "__main__":
    main()
