"""Beispiele zur Digitaltechnik mit Datensatz-Varianz (werden von build_examples.py eingebunden).

Variation: Zahlen kommen aus LeTTo-Datensatz-Variablen (n, a, b, ...), komplexere Aufgaben (Funktionen, Schaltungen, KV-Diagramme)
werden mit "derive" aus der Variable `seed` erzeugt. Ergebnisse werden auf dem Server aus den Variablen berechnet.
"""

CSS = r"""
:root { --lp-bg: transparent; }
.page { max-width: 940px; margin: 0 auto; padding: clamp(10px, 3vw, 26px); display: grid; gap: 16px; }
h1 { margin: 0; font-size: clamp(1.4rem, 5vw, 2.1rem); }
h2 { margin: 0; font-size: 1.1rem; }
.card { background: var(--lp-card); border: 1px solid var(--lp-border); border-radius: var(--lp-radius); padding: clamp(10px, 2.5vw, 18px); display: grid; gap: 12px; min-width: 0; }
.formula { font: 700 clamp(1.1rem, 4.2vw, 1.7rem) var(--lp-mono); overflow-wrap: anywhere; }
.actions { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
.tts { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
.tt-card { display: grid; gap: 6px; justify-items: center; padding: 8px; border: 1px solid var(--lp-border); border-radius: 12px; background: var(--lp-card2); }
.pairs { display: grid; gap: 12px; }
.pair { display: grid; grid-template-columns: auto 1fr; gap: 10px 16px; align-items: center; padding: 10px; border: 2px solid var(--lp-border); border-radius: 14px; background: var(--lp-card2); }
.pair[data-ok="1"] { border-color: var(--lp-ok); background: var(--lp-ok-bg); }
.pair[data-ok="0"] { border-color: var(--lp-bad); background: var(--lp-bad-bg); }
.pair .sel { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.pair .sel label { display: grid; gap: 2px; font-size: .8rem; color: var(--lp-muted); }
.list { margin: 0; padding-left: 1.2em; display: grid; gap: 4px; font: 600 1rem var(--lp-mono); }
.chips { display: grid; grid-template-columns: repeat(auto-fit, minmax(62px, 1fr)); gap: 8px; }
.toggle { appearance: none; border: 2px solid var(--lp-border); background: var(--lp-card2); color: var(--lp-fg); border-radius: 12px; min-height: 54px; cursor: pointer; font: 700 .95rem var(--lp-mono); display: grid; place-items: center; line-height: 1.15; }
.toggle[aria-pressed="true"] { background: linear-gradient(160deg, var(--lp-primary), var(--lp-accent)); color: var(--lp-primary-fg); border-color: transparent; }
.toggle.is-ok { outline: 3px solid var(--lp-ok); } .toggle.is-bad { outline: 3px solid var(--lp-bad); }
.small { color: var(--lp-muted); font-size: .9rem; }
"""

HEAD = '<div class="page"><h1>{title}</h1>\n'
FOOT = '<div class="actions"><lp-check></lp-check><lp-score></lp-score></div></div>'
FB = {"mode": "on", "level": "detail"}


def qtag(*ids):
    return "\n".join(f'<lp-question q="{i}"></lp-question>' for i in ids)


# ---------------------------------------------------------------------------------------------
# 11  Binär rechnen
# ---------------------------------------------------------------------------------------------
BIN_RECHNEN = {
    "v": 1, "title": "Binär rechnen (Datensatz: a, b)", "feedback": FB,
    # Datensatz in LeTTo: a = ganze Zahl 50..120, b = ganze Zahl 5..49
    "varDefaults": {"a": 93, "b": 38},
    "derive": [
        {"name": "abin", "fn": "bin", "args": ["a", 8], "public": True},
        {"name": "bbin", "fn": "bin", "args": ["b", 8], "public": True},
        {"name": "sumbin", "fn": "bin", "args": ["=a+b"]},
        {"name": "diffbin", "fn": "bin", "args": ["=a-b"]},
        {"name": "negbin", "fn": "twos", "args": ["=0-b", 8]},
        {"name": "shlbin", "fn": "bin", "args": ["=(a*4)%256", 8]},
        {"name": "pc", "fn": "popcount", "args": ["a"]},
    ],
    "questions": [
        {"id": "dec", "type": "number", "points": 1, "prompt": "Welchen Dezimalwert hat `{{abin}}`?", "solution": {"value": "{{=a}}"},
         "explain": "{{abin}} = {{a}}"},
        {"id": "pc", "type": "number", "points": 1, "prompt": "Wie viele Einsen enthält `{{abin}}`?", "solution": {"value": "{{=pc}}"}},
        {"id": "add", "type": "text", "points": 2, "mono": True, "placeholder": "Binärzahl",
         "prompt": "Addiere binär: `{{abin}}` + `{{bbin}}`", "solution": {"patterns": ["0*{{sumbin}}"]},
         "explain": "{{a}} + {{b}} = {{=a+b}} = {{sumbin}}"},
        {"id": "sub", "type": "text", "points": 2, "mono": True, "placeholder": "Binärzahl",
         "prompt": "Subtrahiere binär: `{{abin}}` − `{{bbin}}`", "solution": {"patterns": ["0*{{diffbin}}"]},
         "explain": "{{a}} − {{b}} = {{=a-b}} = {{diffbin}}"},
        {"id": "neg", "type": "text", "points": 2, "mono": True, "placeholder": "8 Bit",
         "prompt": "Stelle **−{{b}}** im 8-Bit-**Zweierkomplement** dar.", "solution": {"exact": ["{{negbin}}"]},
         "explain": "Zweierkomplement von {{b}}: Bits invertieren und 1 addieren → {{negbin}}"},
        {"id": "shl", "type": "text", "points": 2, "mono": True, "placeholder": "8 Bit",
         "prompt": "Schiebe `{{abin}}` um **2 Stellen nach links** (8 Bit, links fällt weg, rechts Nullen).",
         "solution": {"exact": ["{{shlbin}}"]}, "explain": "Ergebnis: {{shlbin}}"},
    ],
}

# ---------------------------------------------------------------------------------------------
# 12  Hexadezimal
# ---------------------------------------------------------------------------------------------
HEX = {
    "v": 1, "title": "Hexadezimal (Datensatz: x, h1, h2, y, z, r, g, b)", "feedback": FB,
    # Datensatz in LeTTo: x 256..4095, h1 16..127, h2 16..127, y 16..255, z 16..255, r g b je 0..255 (alle ganzzahlig)
    "varDefaults": {"x": 2748, "h1": 74, "h2": 91, "y": 181, "z": 202, "r": 255, "g": 140, "b": 0},
    "derive": [
        {"name": "xhex", "fn": "hex", "args": ["x"]},
        {"name": "h1hex", "fn": "hex", "args": ["h1", 2], "public": True},
        {"name": "h2hex", "fn": "hex", "args": ["h2", 2], "public": True},
        {"name": "sumhex", "fn": "hex", "args": ["=h1+h2"]},
        {"name": "ybin", "fn": "bin", "args": ["y", 8], "public": True},
        {"name": "yhex", "fn": "hex", "args": ["y", 2]},
        {"name": "zhex", "fn": "hex", "args": ["z", 2], "public": True},
        {"name": "zbin", "fn": "bin", "args": ["z", 8]},
        {"name": "rh", "fn": "hex", "args": ["r", 2]}, {"name": "gh", "fn": "hex", "args": ["g", 2]}, {"name": "bh", "fn": "hex", "args": ["b", 2]},
        {"name": "rgb", "fn": "concat", "args": ["rh", "gh", "bh"]},
    ],
    "questions": [
        {"id": "d2h", "type": "text", "points": 2, "mono": True, "prompt": "Wandle **{{x}}** (dezimal) ins Hexadezimalsystem um.",
         "solution": {"patterns": ["(0x)?0*{{xhex}}"], "flags": "i"}, "explain": "{{x}} = {{xhex}} (hex)"},
        {"id": "h2d", "type": "number", "points": 1, "prompt": "Wandle `{{h1hex}}` (hexadezimal) ins Dezimalsystem um.",
         "solution": {"value": "{{=h1}}"}, "explain": "{{h1hex}}₁₆ = {{h1}}"},
        {"id": "hadd", "type": "text", "points": 2, "mono": True, "prompt": "Addiere hexadezimal: `{{h1hex}}` + `{{h2hex}}`",
         "solution": {"patterns": ["(0x)?0*{{sumhex}}"], "flags": "i"}, "explain": "{{h1}} + {{h2}} = {{=h1+h2}} = {{sumhex}}₁₆"},
        {"id": "b2h", "type": "text", "points": 2, "mono": True, "prompt": "Schreibe `{{ybin}}` hexadezimal (2 Nibbles).",
         "solution": {"patterns": ["(0x)?{{yhex}}"], "flags": "i"}, "explain": "{{ybin}} → {{yhex}}"},
        {"id": "h2b", "type": "text", "points": 2, "mono": True, "prompt": "Schreibe `{{zhex}}` (hex) als 8-stellige Binärzahl.",
         "solution": {"exact": ["{{zbin}}"]}, "explain": "{{zhex}} → {{zbin}}"},
        {"id": "rgb", "type": "text", "points": 2, "mono": True, "prompt": "Wie lautet der HTML-Farbcode `#RRGGBB` für rgb({{r}}, {{g}}, {{b}})?",
         "solution": {"patterns": ["#?{{rgb}}"], "flags": "i"}, "explain": "#{{rgb}}"},
    ],
}
HEX["page"] = {"html": HEAD.format(title="Hexadezimalsystem") + qtag("d2h", "h2d", "hadd", "b2h", "h2b", "rgb") + FOOT, "css": CSS, "js": "", "libs": []}
BIN_RECHNEN["page"] = {"html": HEAD.format(title="Binär rechnen") + qtag("dec", "pc", "add", "sub", "neg", "shl") + FOOT, "css": CSS, "js": "", "libs": []}

SEED = {"varDefaults": {"seed": 7}}
NAMES3 = ["A", "B", "C"]

# ---------------------------------------------------------------------------------------------
# 20  Wahrheitstabelle ausfüllen (Schaltung + Formel gegeben)
# ---------------------------------------------------------------------------------------------
WT_HTML = HEAD.format(title="Wahrheitstabelle ausfüllen") + """
<div class="card"><h2>Schaltung und Formel</h2><div id="circ"></div><div class="formula" id="formula"></div></div>
<div class="card"><h2>Fülle die Spalte Y aus</h2><p class="small">Tippe auf ein Feld: ? → 0 → 1</p><div id="tt"></div></div>
""" + qtag("tt") + FOOT
WT_JS = r"""
const names = ['A', 'B', 'C'];
LpLogic.circuit('#circ', Page.vars.net, { outLabel: 'Y' });
document.getElementById('formula').append('Y = ', LpLogic.formula(Page.vars.f));
const saved = Page.getAnswer('tt');
const table = LpLogic.truthTable('#tt', { inputs: names, allowX: false,
  columns: [{ id: 'y', name: 'Y', editable: true, values: Array.isArray(saved) ? saved : undefined }],
  onChange: (id, values) => Page.setAnswer('tt', values) });
Page.on('results', d => { const r = d.results.find(x => x.id === 'tt'); if (r && r.detail && r.detail.flags) table.mark('y', r.detail.flags); });
"""
WT = {
    "v": 1, "title": "Wahrheitstabelle ausfüllen (Datensatz: seed)", "feedback": FB, **SEED,
    "derive": [
        {"name": "f", "fn": "randformula", "args": [NAMES3, 3], "public": True},
        {"name": "net", "fn": "netlist", "args": ["f"], "public": True},
        {"name": "tt", "fn": "ttvals", "args": ["f", NAMES3]},
    ],
    "page": {"html": WT_HTML, "css": CSS, "js": WT_JS, "libs": ["logic"]},
    "questions": [{"id": "tt", "type": "value", "points": 4, "prompt": "Bestimme Y für alle 8 Eingangskombinationen.",
                   "solution": {"equalsVar": "tt", "fraction": True}, "explain": "Y = {{f}}"}],
}

# ---------------------------------------------------------------------------------------------
# 21  Formel <-> IEC-Symbol <-> Wahrheitstabelle zuordnen
# ---------------------------------------------------------------------------------------------
ZU_HTML = HEAD.format(title="Symbol, Formel und Wahrheitstabelle zuordnen") + """
<div class="card"><h2>Formeln</h2><ol class="list" id="formulas" style="list-style:none;padding:0"></ol></div>
<div class="card"><h2>Wahrheitstabellen (Eingänge A, B)</h2><div class="tts" id="tables"></div></div>
<div class="card"><h2>Ordne jedem Gattersymbol seine Formel und seine Tabelle zu</h2><div class="pairs" id="pairs"></div></div>
""" + qtag("map") + FOOT
ZU_JS = r"""
const types = Page.vars.gt, formulas = Page.vars.fp, tables = Page.vars.tp;
const answer = Object.assign({}, Page.getAnswer('map') || {});
const fbox = document.getElementById('formulas');
formulas.forEach((f, k) => fbox.append(Page.el('li', {}, 'F' + (k + 1) + ': Y = ', LpLogic.formula(f))));
tables.forEach((col, k) => {
  const holder = Page.el('div', { class: 'tt-card' }, Page.el('b', { text: 'T' + (k + 1) }));
  document.getElementById('tables').append(holder);
  LpLogic.truthTable(holder, { inputs: ['A', 'B'], columns: [{ id: 'y', name: 'Y', values: col }] });
});
function pick(prefix, value, cb) {
  const s = Page.el('select', { class: 'lp-input', 'aria-label': prefix }, Page.el('option', { value: '', text: '?' }),
    ...formulas.map((_, k) => Page.el('option', { value: String(k), text: prefix + (k + 1) })));
  s.value = value == null ? '' : String(value); s.disabled = !Page.active;
  s.onchange = () => cb(s.value === '' ? null : Number(s.value));
  return s;
}
const cards = types.map((type, i) => {
  const entry = answer[i] = Object.assign({ f: null, t: null }, answer[i]);
  const card = Page.el('div', { class: 'pair' }, LpLogic.gateSymbol(type, { width: 110, pins: ['A', 'B'] }),
    Page.el('div', { class: 'sel' },
      Page.el('label', {}, 'Formel', pick('F', entry.f, v => { entry.f = v; save(); })),
      Page.el('label', {}, 'Tabelle', pick('T', entry.t, v => { entry.t = v; save(); }))));
  document.getElementById('pairs').append(card);
  return card;
});
function save() { cards.forEach(c => delete c.dataset.ok); Page.setAnswer('map', JSON.parse(JSON.stringify(answer))); }
Page.on('results', d => {
  const r = d.results.find(x => x.id === 'map');
  if (r && r.detail && r.detail.flags) cards.forEach((c, i) => { c.dataset.ok = r.detail.flags[i] ? '1' : '0'; });
});
"""
ZUORDNUNG = {
    "v": 1, "title": "Formel, IEC-Symbol und Wahrheitstabelle zuordnen (Datensatz: seed)", "feedback": FB, **SEED,
    "derive": [
        {"name": "g", "fn": "gates2", "args": [4]},
        {"name": "p1", "fn": "perm", "args": [4]}, {"name": "p2", "fn": "perm", "args": [4]},
        {"name": "fs", "fn": "gate_formulas", "args": ["g"]}, {"name": "tts", "fn": "gate_tts", "args": ["g"]},
        {"name": "gt", "fn": "id", "args": ["g"], "public": True},
        {"name": "fp", "fn": "apply", "args": ["fs", "p1"], "public": True},
        {"name": "tp", "fn": "apply", "args": ["tts", "p2"], "public": True},
        {"name": "i1", "fn": "invperm", "args": ["p1"]}, {"name": "i2", "fn": "invperm", "args": ["p2"]},
        {"name": "map", "fn": "match3", "args": ["i1", "i2"]},
    ],
    "page": {"html": ZU_HTML, "css": CSS, "js": ZU_JS, "libs": ["logic"]},
    "questions": [{"id": "map", "type": "value", "points": 8, "prompt": "Jedes Symbol gehört zu genau einer Formel (F1–F4) und genau einer Tabelle (T1–T4).",
                   "solution": {"equalsVar": "map", "fraction": True}}],
}

# ---------------------------------------------------------------------------------------------
# 22  KV-Diagramm: aus Wahrheitstabelle ausfüllen, Blöcke einzeichnen, Minimalform
# ---------------------------------------------------------------------------------------------
KV_HTML = HEAD.format(title="KV-Diagramm") + """
<div class="card"><h2>Wahrheitstabelle</h2><div id="tt"></div></div>
<div class="card"><h2>1. Übertrage die Tabelle ins KV-Diagramm</h2><p class="small">Tippe auf ein Feld: leer → 0 → 1 → x (egal)</p><div id="kfill"></div></div>
""" + qtag("kv") + """
<div class="card"><h2>2. Zeichne die Blöcke ein</h2><p class="small">Felder antippen, dann „Auswahl als Block übernehmen“. Blöcke dürfen über den Rand laufen.</p><div id="kgroup"></div></div>
""" + qtag("cover", "f") + FOOT
KV_JS = r"""
const nv = Page.vars.nv, names = ['A', 'B', 'C', 'D'].slice(0, nv), tt = Page.vars.tt;
LpLogic.truthTable('#tt', { inputs: names, columns: [{ id: 'y', name: 'Y', values: tt }] });
const fill = LpLogic.kmap('#kfill', { vars: names, mode: 'fill', allowX: true, values: Array.isArray(Page.getAnswer('kv')) ? Page.getAnswer('kv') : undefined,
  onChange: v => Page.setAnswer('kv', v) });
const grp = LpLogic.kmap('#kgroup', { vars: names, mode: 'group', values: tt, onGroups: g => Page.setAnswer('cover', g) });
if (Array.isArray(Page.getAnswer('cover'))) grp.setGroups(Page.getAnswer('cover'));
Page.on('results', d => { const r = d.results.find(x => x.id === 'kv'); if (r && r.detail && r.detail.flags) fill.mark(r.detail.flags); });
"""
KV = {
    "v": 1, "title": "KV-Diagramm (Datensatz: seed)", "feedback": FB, **SEED,
    "derive": [
        {"name": "nv", "fn": "rand_int", "args": [3, 4], "public": True},
        {"name": "tt", "fn": "randtt_dc", "args": ["nv", "=2*nv-2", "=nv-2"], "public": True},
        {"name": "ml", "fn": "minlits", "args": ["tt"]},
    ],
    "page": {"html": KV_HTML, "css": CSS, "js": KV_JS, "libs": ["logic"]},
    "questions": [
        {"id": "kv", "type": "value", "points": 3, "prompt": "Trage die Funktionswerte (0, 1 oder x) in das KV-Diagramm ein.",
         "solution": {"equalsVar": "tt", "fraction": True}},
        {"id": "cover", "type": "kmapcover", "points": 4, "prompt": "Fasse alle Einsen mit möglichst wenigen, möglichst großen Blöcken zusammen (x darf mitverwendet werden).",
         "solution": {"tt": "tt"}},
        {"id": "f", "type": "formula", "points": 3, "prompt": "Gib die **minimale disjunktive Form** an, zum Beispiel `(A ∧ B) ∨ C̅`.",
         "solution": {"equivalentTo": "tt", "maxLiterals": "ml"}, "explain": "Eine kürzere Formel mit gleicher Wahrheitstabelle ist die Musterlösung."},
    ],
}

# ---------------------------------------------------------------------------------------------
# 23  Multiplexer / Demultiplexer
# ---------------------------------------------------------------------------------------------
MUX_HTML = HEAD.format(title="Multiplexer und Demultiplexer") + """
<div class="card"><h2>1. Funktion mit einem 4:1-Multiplexer</h2><div class="formula" id="formula"></div>
<p class="small">Die Auswahleingänge sind A (höherwertig) und B. Wähle für jeden Dateneingang 0, 1, C oder C̅.</p><div id="mux"></div></div>
""" + qtag("mux") + """
<div class="card"><h2>2. Multiplexer lesen</h2><p>Dateneingänge D0 D1 D2 D3 = <b class="formula" id="d4"></b></p></div>
""" + qtag("read") + """
<div class="card"><h2>3. Dekoder mit ODER-Gatter</h2><p>Ein 3:8-Dekoder (E = 1) hat die Ausgänge Y0 … Y7 (Y<sub>k</sub> ist aktiv, wenn ABC = k). Welche Ausgänge müssen an ein ODER-Gatter, damit es die obige Funktion bildet?</p>
<div class="chips" id="dec"></div></div>
""" + qtag("dec") + """
<div class="card"><h2>4. Demultiplexer 1:4</h2><p class="small">Die Ausgänge O1 … O4 sind so mit den Dekoderausgängen verbunden: <b id="wiring"></b>. Gib an, bei welcher Adresse (S1 S0) jeder Ausgang das Signal E führt.</p><div id="demux"></div></div>
""" + qtag("dm") + FOOT
MUX_JS = r"""
document.getElementById('formula').append('Y = ', LpLogic.formula(Page.vars.f), ' (Eingänge A, B, C)');
document.getElementById('d4').textContent = Page.vars.d4.join(' ');
// 1) Multiplexer konfigurieren
const mx = LpLogic.mux('#mux', { selects: ['A', 'B'], options: ['0', '1', 'C', 'C̅'], values: Array.isArray(Page.getAnswer('mux')) ? Page.getAnswer('mux') : undefined,
  onChange: v => Page.setAnswer('mux', v) });
// 3) Dekoder: Ausgänge auswählen
const saved = Array.isArray(Page.getAnswer('dec')) ? Page.getAnswer('dec') : Array(8).fill(0);
const toggles = saved.map((v, k) => Page.el('button', { type: 'button', class: 'toggle', 'aria-pressed': String(!!v),
  onclick(e) { if (!Page.active) return; saved[k] = saved[k] ? 0 : 1; e.currentTarget.setAttribute('aria-pressed', String(!!saved[k])); e.currentTarget.classList.remove('is-ok', 'is-bad'); Page.setAnswer('dec', saved.slice()); } },
  'Y' + k, Page.el('small', { text: LpLogic.bitsOf(k, 3).join('') })));
document.getElementById('dec').append(...toggles);
// 4) Demultiplexer
const wiring = Page.vars.dw;
document.getElementById('wiring').textContent = wiring.map((y, k) => 'O' + (k + 1) + ' = Y' + y).join(', ');
const dm = LpLogic.demux('#demux', { addrBits: 2, outputs: ['O1', 'O2', 'O3', 'O4'], values: Page.getAnswer('dm') || {}, onChange: v => Page.setAnswer('dm', v) });
Page.on('results', d => {
  const flags = id => { const r = d.results.find(x => x.id === id); return r && r.detail && r.detail.flags; };
  if (flags('mux')) mx.mark(flags('mux'));
  if (flags('dec')) toggles.forEach((t, k) => t.classList.add(flags('dec')[k] ? 'is-ok' : 'is-bad'));
  if (flags('dm')) dm.mark(flags('dm'));
});
"""
MUX = {
    "v": 1, "title": "Multiplexer und Demultiplexer (Datensatz: seed)", "feedback": FB, **SEED,
    "derive": [
        {"name": "f", "fn": "randformula", "args": [NAMES3, 3], "public": True},
        {"name": "tt", "fn": "ttvals", "args": ["f", NAMES3]},
        {"name": "mc", "fn": "mux_cofactors", "args": ["tt", NAMES3, 2]},
        {"name": "d4", "fn": "randtt", "args": [2, 1, 3], "public": True},
        {"name": "sel", "fn": "rand_int", "args": [0, 3], "public": True},
        {"name": "selbin", "fn": "bin", "args": ["sel", 2], "public": True},
        {"name": "ans", "fn": "index", "args": ["d4", "sel"]},
        {"name": "dw", "fn": "perm", "args": [4], "public": True},
        {"name": "dsol", "fn": "labelmap", "args": ["dw", 2]},
    ],
    "page": {"html": MUX_HTML, "css": CSS, "js": MUX_JS, "libs": ["logic"]},
    "questions": [
        {"id": "mux", "type": "value", "points": 4, "prompt": "Konfiguriere die Dateneingänge D0 … D3 so, dass der Multiplexer die Funktion Y bildet.",
         "solution": {"equalsVar": "mc", "fraction": True}},
        {"id": "read", "type": "number", "points": 1, "prompt": "Welchen Wert hat Y, wenn S1 S0 = `{{selbin}}` anliegt?",
         "solution": {"value": "{{=ans}}"}, "explain": "S1 S0 = {{selbin}} wählt D{{sel}}."},
        {"id": "dec", "type": "value", "points": 4, "prompt": "Markiere die Dekoderausgänge, die an das ODER-Gatter gehören.",
         "solution": {"equalsVar": "tt", "fraction": True}},
        {"id": "dm", "type": "value", "points": 4, "prompt": "Adresse je Ausgang des Demultiplexers.",
         "solution": {"equalsVar": "dsol", "fraction": True}},
    ],
}

# ---------------------------------------------------------------------------------------------
# 24  Gatterschaltungen <-> Formeln
# ---------------------------------------------------------------------------------------------
SC_HTML = HEAD.format(title="Gatterschaltungen und Formeln") + """
<div class="card"><h2>Formeln</h2><ol class="list" id="formulas" style="list-style:none;padding:0"></ol></div>
<div class="card"><h2>Welche Formel gehört zu welcher Schaltung?</h2><div class="pairs" id="pairs"></div></div>
""" + qtag("pairs") + """
<div class="card"><h2>Schaltung → Formel</h2><div id="circ4"></div></div>
""" + qtag("f4") + FOOT
SC_JS = r"""
const formulas = Page.vars.fp, nets = Page.vars.nets;
const answer = Array.isArray(Page.getAnswer('pairs')) ? Page.getAnswer('pairs').slice() : nets.map(() => null);
const fbox = document.getElementById('formulas');
formulas.forEach((f, k) => fbox.append(Page.el('li', {}, 'F' + (k + 1) + ': Y = ', LpLogic.formula(f))));
const cards = nets.map((net, i) => {
  const holder = Page.el('div');
  const s = Page.el('select', { class: 'lp-input', 'aria-label': 'Formel für Schaltung ' + (i + 1), disabled: !Page.active }, Page.el('option', { value: '', text: '?' }),
    ...formulas.map((_, k) => Page.el('option', { value: String(k), text: 'F' + (k + 1) })));
  s.value = answer[i] == null ? '' : String(answer[i]);
  s.onchange = () => { answer[i] = s.value === '' ? null : Number(s.value); cards.forEach(c => delete c.dataset.ok); Page.setAnswer('pairs', answer.slice()); };
  const card = Page.el('div', { class: 'pair' }, Page.el('b', { text: 'Schaltung ' + (i + 1) }), Page.el('div', { class: 'sel' }, s), holder);
  card.lastChild.style.gridColumn = '1 / -1';
  document.getElementById('pairs').append(card);
  LpLogic.circuit(holder, net, { outLabel: 'Y', width: 520 });
  return card;
});
LpLogic.circuit('#circ4', Page.vars.net4, { outLabel: 'Y', width: 560 });
Page.on('results', d => { const r = d.results.find(x => x.id === 'pairs'); if (r && r.detail && r.detail.flags) cards.forEach((c, i) => { c.dataset.ok = r.detail.flags[i] ? '1' : '0'; }); });
"""
SCHALTUNG = {
    "v": 1, "title": "Gatterschaltungen und Formeln (Datensatz: seed)", "feedback": FB, **SEED,
    "derive": [
        {"name": "fx", "fn": "randformulas", "args": [3, NAMES3, 3]},
        {"name": "p", "fn": "perm", "args": [3]},
        {"name": "nets", "fn": "netlists", "args": ["fx"], "public": True},
        {"name": "fp", "fn": "apply", "args": ["fx", "p"], "public": True},
        {"name": "ip", "fn": "invperm", "args": ["p"]},
        {"name": "f4", "fn": "randformula", "args": [NAMES3, 4]},
        {"name": "net4", "fn": "netlist", "args": ["f4"], "public": True},
        {"name": "tt4", "fn": "ttvals", "args": ["f4", NAMES3]},
    ],
    "page": {"html": SC_HTML, "css": CSS, "js": SC_JS, "libs": ["logic"]},
    "questions": [
        {"id": "pairs", "type": "value", "points": 6, "prompt": "Ordne jeder Schaltung die passende Formel zu.",
         "solution": {"equalsVar": "ip", "fraction": True}},
        {"id": "f4", "type": "formula", "points": 4, "prompt": "Gib die Formel zur unteren Schaltung an, zum Beispiel `(A ∧ B) ∨ C̅`.",
         "solution": {"equivalentTo": "tt4"}, "explain": "Y = {{f4}}"},
    ],
}

EXAMPLES_DIGITAL = {
    "11_binaer_rechnen": BIN_RECHNEN, "12_hexadezimal": HEX, "20_wahrheitstabelle_ausfuellen": WT,
    "21_gatter_formel_tabelle_zuordnen": ZUORDNUNG, "22_kv_diagramm": KV, "23_multiplexer_demultiplexer": MUX,
    "24_gatterschaltung_formel": SCHALTUNG,
}
