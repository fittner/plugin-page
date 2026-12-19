/* LpLogic - Bausteine für Digitaltechnik-Seiten (Plugin "Page"). Einbinden: Seite -> Bibliotheken -> "Logik-Bausteine".
 *   LpLogic.gateSymbol(typ, {inputs})                  IEC-60617-Symbol (SVG): AND OR NAND NOR XOR XNOR NOT BUF
 *   LpLogic.pretty(formel)                             Formel als Text mit ∧, ∨ und Überstrichen
 *   LpLogic.formula(formel)                            DOM-Element mit durchgehenden Überstrichen
 *   LpLogic.truthTable(parent, {inputs, columns, allowX, onChange})
 *   LpLogic.kmap(parent, {vars, values, mode: 'view'|'fill'|'group', allowX, onChange, onGroups})
 *   LpLogic.circuit(parent, netlist, {outLabel})       Schaltung aus der Netzliste (derive: netlist)
 *   LpLogic.mux(parent, {selects, options, values, onChange})      Multiplexer mit wählbaren Dateneingängen
 *   LpLogic.demux(parent, {addrBits, outputs, values, onChange})   Demultiplexer: Adresse je Ausgang wählen
 * Alle Bausteine reagieren auf Page.active (nur lesen) und geben Controller mit get/set/mark zurück.
 */
(() => {
'use strict';
const SVGNS = 'http://www.w3.org/2000/svg';
const el = (tag, props, ...kids) => window.Page ? Page.el(tag, props, ...kids) : (() => { const n = document.createElement(tag); Object.assign(n, props); n.append(...kids); return n; })();
function svg(tag, attrs, ...kids) {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) n.setAttribute(k, v);
    n.append(...kids.flat().filter(k => k != null).map(k => k.nodeType ? k : document.createTextNode(String(k))));
    return n;
}
const active = () => !window.Page || Page.active !== false;

const CSS = `
.lpl-wrap{display:grid;gap:10px;justify-items:start;max-width:100%;overflow-x:auto}
.lpl-formula{overflow-wrap:anywhere;font:400 1.15em/1.65 "Times New Roman",serif}
.lpl-neg{border-top:.07em solid currentColor;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.lpl-atom{display:inline-block;vertical-align:baseline;line-height:1;white-space:nowrap}
.lpl svg{max-width:100%;height:auto}
.lpl-sym .box{fill:var(--lp-card2);stroke:var(--lp-fg);stroke-width:2}
.lpl-sym line,.lpl-sym path,.lpl-sym circle.bub{stroke:var(--lp-fg);stroke-width:2;fill:var(--lp-bg)}
.lpl-sym text{fill:var(--lp-fg);font:700 15px var(--lp-font);text-anchor:middle}
.lpl-sym text.pin{font:600 11px var(--lp-font);fill:var(--lp-muted)}
.lpl-wire{fill:none;stroke:var(--lp-fg);stroke-width:2;stroke-linejoin:round}
.lpl-dot{fill:var(--lp-fg)}
.lpl-label{fill:var(--lp-fg);font:700 13px var(--lp-font)}
table.lpl-tt{border-collapse:collapse;font-variant-numeric:tabular-nums}
.lpl-tt th,.lpl-tt td{border:1px solid var(--lp-border);padding:0;min-width:44px;height:38px;text-align:center}
.lpl-tt th{background:var(--lp-card2);padding:0 10px;font-weight:700}
.lpl-tt th.out{background:color-mix(in srgb,var(--lp-primary) 18%,var(--lp-card2))}
.lpl-tt td.sep,.lpl-tt th.sep{border-left:3px solid var(--lp-fg)}
.lpl-cell{appearance:none;width:100%;height:100%;min-height:38px;border:0;background:transparent;font:700 1.05rem var(--lp-mono);color:inherit;cursor:pointer;touch-action:manipulation}
.lpl-cell:hover{background:color-mix(in srgb,var(--lp-primary) 14%,transparent)}
.lpl-cell[data-v="?"]{color:var(--lp-muted)}
.lpl-ok{background:var(--lp-ok-bg)!important}.lpl-bad{background:var(--lp-bad-bg)!important}
table.lpl-kv{border-collapse:separate;border-spacing:0;font-variant-numeric:tabular-nums}
.lpl-kv th{font:400 clamp(1rem,5vw,1.15rem)/1.5 "Times New Roman",serif;color:var(--lp-fg);padding:5px clamp(2px,calc(5vw - 13px),6px);text-align:center;white-space:nowrap;background:var(--lp-card2);border:1px solid var(--lp-border)}
.lpl-kv th.corner{min-width:clamp(46px,16vw,64px)}
.lpl-kv td{border:1px solid var(--lp-border);width:clamp(46px,11vw,70px);height:clamp(46px,11vw,70px);padding:0;position:relative;background:var(--lp-card2);text-align:center}
.lpl-kv td .idx{position:absolute;right:3px;bottom:1px;font:600 10px var(--lp-mono);color:var(--lp-muted);pointer-events:none}
.lpl-kv td .cell{appearance:none;border:0;background:transparent;width:100%;height:100%;font:800 1.3rem var(--lp-mono);color:inherit;cursor:pointer;touch-action:manipulation}
.lpl-kv td.sel{outline:3px dashed var(--lp-primary);outline-offset:-4px;background:color-mix(in srgb,var(--lp-primary) 20%,var(--lp-card2))}
.lpl-kv td.one .cell{color:var(--lp-primary)}
.lpl-tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.lpl-chips{display:flex;gap:6px;flex-wrap:wrap}
.lpl-chip{display:inline-flex;gap:6px;align-items:center;border-radius:999px;padding:2px 6px 2px 12px;font:700 .85rem var(--lp-mono);border:2px solid;color:var(--lp-fg)}
.lpl-chip button{appearance:none;border:0;background:transparent;color:inherit;cursor:pointer;font-size:1rem}
.lpl-mux{display:grid;grid-template-columns:auto 1fr auto;gap:0;align-items:stretch;min-width:min(100%,360px)}
.lpl-mux .ins{display:grid;gap:6px;padding:8px 0}
.lpl-mux .row{display:flex;gap:6px;align-items:center;justify-content:flex-end}
.lpl-mux .row span{font:700 .8rem var(--lp-mono);color:var(--lp-muted);min-width:5.2em;text-align:right}
.lpl-mux .trap{min-width:84px;background:linear-gradient(160deg,color-mix(in srgb,var(--lp-primary) 35%,var(--lp-card2)),color-mix(in srgb,var(--lp-accent) 30%,var(--lp-card2)));display:grid;place-items:center;font-weight:800;text-align:center;color:var(--lp-fg);border:2px solid var(--lp-fg)}
.lpl-mux.m .trap{clip-path:polygon(0 0,100% 14%,100% 86%,0 100%)}
.lpl-mux.d .trap{clip-path:polygon(0 14%,100% 0,100% 100%,0 86%)}
.lpl-mux .out{display:grid;align-content:center;padding-left:8px;font:800 1rem var(--lp-mono)}
.lpl-mux .sel{grid-column:1/-1;display:flex;gap:14px;justify-content:center;padding-top:6px;font:700 .85rem var(--lp-mono);color:var(--lp-muted)}
.lpl-mux.d .out{padding-left:14px}.lpl-mux.d .ins{padding-right:10px}
.lpl select{min-width:4.2em}
`;
function ensureStyle() {
    if (document.getElementById('lpl-style')) return;
    const style = document.createElement('style');
    style.id = 'lpl-style';
    style.textContent = CSS;
    document.head.append(style);
}
const holder = parent => { ensureStyle(); parent = typeof parent === 'string' ? document.querySelector(parent) : parent; const w = el('div', {class: 'lpl lpl-wrap'}); parent.append(w); return w; };

// ------------------------------------------------------------------------------------------------
// Gattersymbole (IEC 60617 rechteckig)
// ------------------------------------------------------------------------------------------------
const GATE = {AND: ['&', 0], NAND: ['&', 1], OR: ['≥1', 0], NOR: ['≥1', 1], XOR: ['=1', 0], XNOR: ['=1', 1], NOT: ['1', 1], BUF: ['1', 0]};
const SYM = {w: 72, h: 52, bx: 16, bw: 36};
/** Zeichnet ein Gatter in Gruppe g an (x,y); liefert Anschlusspunkte. */
function drawGate(type, x, y, inputs = 2, pins) {
    const [label, negated] = GATE[type] || ['?', 0];
    const {w, h, bx, bw} = SYM;
    const ys = inputs === 1 ? [h / 2] : [15, 37];
    const g = svg('g', {class: 'lpl-sym', transform: `translate(${x},${y})`});
    g.append(svg('rect', {class: 'box', x: bx, y: 2, width: bw, height: h - 4, rx: 2}));
    g.append(svg('text', {x: bx + bw / 2, y: h / 2 + 5}, label));
    ys.forEach((yy, i) => {
        g.append(svg('line', {x1: 0, y1: yy, x2: bx, y2: yy}));
        if (pins && pins[i]) g.append(svg('text', {class: 'pin', x: 6, y: yy - 4}, pins[i]));
    });
    const outX = bx + bw;
    if (negated) {
        g.append(svg('circle', {class: 'bub', cx: outX + 4, cy: h / 2, r: 4}));
        g.append(svg('line', {x1: outX + 8, y1: h / 2, x2: w, y2: h / 2}));
    } else g.append(svg('line', {x1: outX, y1: h / 2, x2: w, y2: h / 2}));
    return {g, ins: ys.map(yy => ({x: x, y: y + yy})), out: {x: x + w, y: y + h / 2}};
}
function gateSymbol(type, opts = {}) {
    ensureStyle();
    const inputs = opts.inputs || (type === 'NOT' || type === 'BUF' ? 1 : 2);
    const pad = 4, {w, h} = SYM;
    const s = svg('svg', {viewBox: `0 0 ${w + 2 * pad} ${h + 2 * pad}`, width: opts.width || 96, role: 'img', 'aria-label': 'Gatter ' + type, class: 'lpl'});
    s.append(drawGate(type, pad, pad, inputs, opts.pins).g);
    return s;
}

// Auch ältere Aufgaben können in der Eingabe noch andere Schreibweisen verwenden.
const bar = text => text.replace(/[^\u0305]/g, '$&\u0305');
const barred = /(?:[^\u0305]\u0305+)+/g;
const unbar = term => term.replace(/([^\u0305])\u0305/g, '$1');
const operators = new Map([
    ...['|', '+', '∨', 'OR', 'NOR'].map(k => [k, 1]),
    ...['^', '⊕', 'XOR', 'XNOR'].map(k => [k, 2]),
    ...['&', '·', '*', '.', '∧', 'AND', 'NAND'].map(k => [k, 3]),
]);
function pretty(value) {
    const raw = String(value);
    if (raw.length > 2000) return raw;
    let text = raw.replace(/\u0304/g, '\u0305');
    for (let d = 0; d < 64 && text.includes('\u0305'); d++) {
        text = text.replace(barred, part => {
            const term = unbar(part);
            return (/[∧∨]/.test(term) ? '(' + term + ')' : term) + "'";
        });
    }
    const tokens = text.match(/[A-Za-z_]\w*|[^\s]/g) || [];
    if (!tokens.length || tokens.length > 480) return raw;
    let pos = 0;
    const peek = () => (tokens[pos] || '').toUpperCase();
    // Zwischenergebnisse sind geklammert, damit die Negation immer den ganzen Operanden erfasst.
    function operand() {
        const token = peek();
        pos++;
        if (['!', '¬', '~', 'NOT'].includes(token)) return bar(operand());
        let term = token;
        if (token === '(') {
            term = expression(1);
            if (tokens[pos++] !== ')') throw new SyntaxError();
        } else if (operators.has(token) || !/^(?:[A-Z_]\w*|[01])$/.test(token)) throw new SyntaxError();
        while (peek() === "'" || peek() === '′') { pos++; term = bar(term); }
        return term;
    }
    function expression(min) {
        let a = operand();
        while (operators.get(peek()) >= min) {
            const op = peek(), precedence = operators.get(op);
            pos++;
            const b = expression(precedence + 1);
            if (op === 'XNOR') a = `((${a} ∧ ${b}) ∨ (${bar(a)} ∧ ${bar(b)}))`;
            else if (precedence === 2) a = `((${a} ∧ ${bar(b)}) ∨ (${bar(a)} ∧ ${b}))`;
            else {
                a = `(${a} ${precedence === 3 ? '∧' : '∨'} ${b})`;
                if (op === 'NAND' || op === 'NOR') a = bar(a);
            }
            if (a.length > 2002) throw new RangeError();
        }
        return a;
    }
    try {
        const result = expression(1);
        if (pos !== tokens.length) return raw;
        return result.startsWith('(') && !result.startsWith('(\u0305') ? result.slice(1, -1) : result;
    } catch { return raw; } // Unvollständige Eingabe beim Tippen
}

// Pro Ebene genau eine durchgehende Linie, auch über B2 und verschachtelten Klammern.
function overlinedText(text) {
    ensureStyle();
    const root = document.createElement('span');
    const spoken = [];
    function write(parent, part, depth) {
        let start = 0, levels = 0;
        if (depth < 64) for (const match of part.matchAll(barred)) {
            const neg = document.createElement('span');
            neg.className = 'lpl-neg';
            const preceding = part.slice(start, match.index);
            spoken.push(preceding, 'nicht ');
            const term = unbar(match[0]);
            if (/^\w+$/.test(term)) neg.classList.add('lpl-atom');
            const inner = write(neg, term, depth + 1);
            neg.style.paddingTop = (inner * .18) + 'em';
            levels = Math.max(levels, inner + 1);
            parent.append(preceding, neg);
            start = match.index + match[0].length;
        }
        parent.append(part.slice(start));
        spoken.push(part.slice(start));
        return levels;
    }
    const levels = write(root, text, 0);
    root.dataset.levels = levels;
    if (levels > 1) root.style.lineHeight = String(1.65 + .35 * (levels - 1));
    root.setAttribute('aria-label', spoken.join('').replace(/∧/g, 'und').replace(/∨/g, 'oder'));
    return root;
}

function formula(value) {
    const root = overlinedText(pretty(value));
    root.className = 'lpl-formula';
    root.setAttribute('role', 'math');
    return root;
}

const nameOf = i => String.fromCharCode(65 + i);
const bitsOf = (index, n) => Array.from({length: n}, (_, k) => (index >> (n - 1 - k)) & 1);

// ------------------------------------------------------------------------------------------------
// Wahrheitstabelle
// ------------------------------------------------------------------------------------------------
function truthTable(parent, cfg) {
    const w = holder(parent);
    const inputs = cfg.inputs || ['A', 'B'];
    const n = inputs.length, rows = 2 ** n;
    const cols = (cfg.columns || []).map(c => Object.assign({}, c, {values: (c.values || Array(rows).fill(null)).slice()}));
    const table = el('table', {class: 'lpl-tt'});
    table.append(el('thead', {}, el('tr', {}, inputs.map(v => el('th', {text: v})),
        cols.map((c, k) => el('th', {class: 'out' + (k === 0 ? ' sep' : ''), text: c.name || 'Y'})))));
    const cells = {};
    const body = el('tbody');
    for (let r = 0; r < rows; r++) {
        const tr = el('tr', {}, bitsOf(r, n).map(b => el('td', {text: b})));
        cols.forEach((c, k) => {
            const td = el('td', {class: k === 0 ? 'sep' : ''});
            if (c.editable && active()) {
                const b = el('button', {type: 'button', class: 'lpl-cell', 'aria-label': `${c.name || 'Y'} in Zeile ${r}`, onclick() {
                    const order = cfg.allowX ? [null, 0, 1, 'x'] : [null, 0, 1];
                    c.values[r] = order[(order.indexOf(c.values[r]) + 1) % order.length];
                    show(c, r); clearMarks(c.id); cfg.onChange && cfg.onChange(c.id, c.values.slice());
                }});
                td.append(b); cells[c.id + ':' + r] = b;
            } else { cells[c.id + ':' + r] = td; }
            tr.append(td);
        });
        body.append(tr);
    }
    table.append(body);
    w.append(el('div', {style: {overflowX: 'auto', maxWidth: '100%'}}, table));
    function show(c, r) {
        const node = cells[c.id + ':' + r], v = c.values[r];
        node.textContent = v == null ? '?' : String(v);
        node.dataset.v = v == null ? '?' : String(v);
    }
    const clearMarks = id => rows && Array.from({length: rows}, (_, r) => { const n = cells[id + ':' + r]; (n.parentElement || n).classList.remove('lpl-ok', 'lpl-bad'); });
    cols.forEach(c => { for (let r = 0; r < rows; r++) show(c, r); });
    return {
        get: id => cols.find(c => c.id === id).values.slice(),
        set(id, values) { const c = cols.find(x => x.id === id); c.values = values.slice(); for (let r = 0; r < rows; r++) show(c, r); },
        mark(id, flags) { flags.forEach((f, r) => { const n = cells[id + ':' + r]; const t = n.parentElement || n; t.classList.remove('lpl-ok', 'lpl-bad'); if (f === true) t.classList.add('lpl-ok'); if (f === false) t.classList.add('lpl-bad'); }); },
        clearMarks,
    };
}

// ------------------------------------------------------------------------------------------------
// KV-Diagramm
// ------------------------------------------------------------------------------------------------
const GRAY = {0: [0], 1: [1, 0], 2: [3, 1, 0, 2]};
const COLORS = ['#e11d48', '#2563eb', '#16a34a', '#d97706', '#7c3aed', '#0891b2', '#db2777', '#65a30d'];
function kmap(parent, cfg) {
    const w = holder(parent);
    const vars = cfg.vars || ['A', 'B', 'C'];
    const n = vars.length;
    const rb = Math.floor(n / 2), cb = n - rb;
    const rowCodes = GRAY[rb], colCodes = GRAY[cb];
    const mode = cfg.mode || 'view';
    let values = cfg.values ? cfg.values.slice() : Array(2 ** n).fill(null);
    let groups = [], selection = new Set();
    const editable = active() && mode !== 'view';
    const cellEl = new Map(), tdEl = new Map();
    function heading(names, code, scope) {
        const bits = bitsOf(code, names.length);
        const terms = names.flatMap((name, i) => [
            ...(i ? [' ∧ '] : []),
            el('span', {class: bits[i] ? '' : 'lpl-neg lpl-atom', text: name}),
        ]);
        return el('th', {scope, 'aria-label': names.map((name, i) => (bits[i] ? '' : 'nicht ') + name).join(' und ')}, terms);
    }
    const head = el('tr', {}, el('th', {class: 'corner'}),
        colCodes.map(c => heading(vars.slice(0, cb), c, 'col')));
    const body = el('tbody');
    rowCodes.forEach(rc => {
        const tr = el('tr', {}, heading(vars.slice(cb), rc, 'row'));
        colCodes.forEach(cc => {
            const m = (cc << rb) | rc;
            const td = el('td', {}, el('span', {class: 'idx', text: m}));
            const content = (mode === 'fill' && editable) ? el('button', {type: 'button', class: 'cell', 'aria-label': 'Feld ' + m, onclick() {
                const order = cfg.allowX ? [null, 0, 1, 'x'] : [null, 0, 1];
                values[m] = order[(order.indexOf(values[m]) + 1) % order.length];
                paintCell(m); clearMarks(); cfg.onChange && cfg.onChange(values.slice());
            }}) : mode === 'group' && editable ? el('button', {type: 'button', class: 'cell', 'aria-label': 'Feld ' + m + ' auswählen', onclick() {
                if (selection.has(m)) selection.delete(m); else selection.add(m);
                paintSel();
            }}) : el('div', {class: 'cell'});
            td.append(content); tr.append(td); cellEl.set(m, content); tdEl.set(m, td);
        });
        body.append(tr);
    });
    const table = el('table', {class: 'lpl-kv'}, el('thead', {}, head), body);
    w.append(el('div', {style: {overflowX: 'auto', maxWidth: '100%'}}, table));
    function paintCell(m) {
        const v = values[m], c = cellEl.get(m);
        c.textContent = v == null ? '' : String(v);
        tdEl.get(m).classList.toggle('one', v === 1);
    }
    function paintGroups() {
        tdEl.forEach((td, m) => {
            const shadows = [];
            groups.forEach((g, i) => { if (g.includes(m)) shadows.push(`inset 0 0 0 ${3 + shadows.length * 4}px ${COLORS[i % COLORS.length]}`); });
            td.style.boxShadow = shadows.join(',');
        });
        chips.replaceChildren(...groups.map((g, i) => el('span', {class: 'lpl-chip', style: {borderColor: COLORS[i % COLORS.length]}}, `{${g.join(',')}}`,
            editable && el('button', {type: 'button', 'aria-label': 'Block entfernen', text: '✕', onclick() { groups.splice(i, 1); paintGroups(); emit(); }}))));
    }
    function paintSel() { tdEl.forEach((td, m) => td.classList.toggle('sel', selection.has(m))); addBtn && (addBtn.disabled = !selection.size); }
    function emit() { cfg.onGroups && cfg.onGroups(groups.map(g => g.slice())); }
    function clearMarks() { tdEl.forEach(td => td.classList.remove('lpl-ok', 'lpl-bad')); }
    const chips = el('div', {class: 'lpl-chips'});
    let addBtn = null;
    if (mode === 'group' && editable) {
        addBtn = el('button', {type: 'button', class: 'lp-btn secondary', text: 'Auswahl als Block übernehmen', disabled: true, onclick() {
            const g = [...selection].sort((a, b) => a - b);
            const key = g.join(',');
            if (!groups.some(x => x.join(',') === key)) groups.push(g);
            selection = new Set(); paintSel(); paintGroups(); emit();
        }});
        w.append(el('div', {class: 'lpl-tools'}, addBtn, el('button', {type: 'button', class: 'lp-btn secondary', text: 'Auswahl löschen', onclick() { selection = new Set(); paintSel(); }}),
            el('button', {type: 'button', class: 'lp-btn secondary', text: 'Alle Blöcke löschen', onclick() { groups = []; paintGroups(); emit(); }})));
    }
    if (mode === 'group') w.append(chips);
    for (let m = 0; m < 2 ** n; m++) paintCell(m);
    return {
        getValues: () => values.slice(),
        setValues(v) { values = v.slice(); for (let m = 0; m < 2 ** n; m++) paintCell(m); },
        getGroups: () => groups.map(g => g.slice()),
        setGroups(g) { groups = (g || []).map(x => x.slice()); paintGroups(); },
        mark(flags) { flags.forEach((f, m) => { const td = tdEl.get(m); td.classList.remove('lpl-ok', 'lpl-bad'); if (f === true) td.classList.add('lpl-ok'); if (f === false) td.classList.add('lpl-bad'); }); },
        clearMarks,
    };
}

// ------------------------------------------------------------------------------------------------
// Schaltung aus Netzliste
// ------------------------------------------------------------------------------------------------
function circuit(parent, net, opts = {}) {
    // Kanal-Routing: jedes Gatter hat eine eigene Zeile, jede Gatter-zu-Gatter-Leitung eine eigene senkrechte Spur im
    // Kanal vor der Gatter-Spalte. Waagrechte Leitungen liegen nur in der Zeile ihres Quell- bzw. Zielgatters,
    // senkrechte Leitungen nur in Kanälen -> Leitungen laufen nie übereinander, sie kreuzen sich höchstens senkrecht.
    const w = holder(parent);
    const inputs = net.inputs, nodes = net.nodes;
    const byId = Object.fromEntries(nodes.map(nd => [nd.id, nd]));
    const level = {};
    const lv = id => id in byId ? (level[id] ??= 1 + Math.max(0, ...byId[id].in.map(lv))) : 0;
    nodes.forEach(nd => lv(nd.id));
    const maxLevel = Math.max(1, ...nodes.map(nd => level[nd.id]));
    const GY = SYM.h + 20, LANE = 11, busX0 = 30, busStep = 16, top = 34;
    const left = busX0 + inputs.length * busStep + 8;
    const lanesIn = {};
    nodes.forEach(nd => nd.in.forEach(src => { if (src in byId) lanesIn[nd.id] = (lanesIn[nd.id] || 0) + 1; }));
    const lanesPerLevel = {};
    nodes.forEach(nd => { lanesPerLevel[level[nd.id]] = (lanesPerLevel[level[nd.id]] || 0) + (lanesIn[nd.id] || 0); });
    const colX = {};
    let x = left;
    const chanStart = {};
    for (let l = 1; l <= maxLevel; l++) {
        chanStart[l] = x;
        x += 22 + (lanesPerLevel[l] || 0) * LANE;
        colX[l] = x;
        x += SYM.w;
    }
    const width = x + 70, height = top + nodes.length * GY + 6;
    const s = svg('svg', {viewBox: `0 0 ${width} ${height}`, width: Math.min(width, opts.width || 620), role: 'img', 'aria-label': 'Schaltung', class: 'lpl'});
    const wires = svg('g'), pos = {};
    nodes.forEach((nd, i) => {
        pos[nd.id] = drawGate(nd.type, colX[level[nd.id]], top + i * GY, nd.in.length, null);
        s.append(pos[nd.id].g);
    });
    // Leitungen als Segmente mit Netz-Kennung sammeln; Verbindungen und Beschriftungen getrennt
    const segs = [], marks = [];
    const seg = (net, x1, y1, x2, y2) => segs.push({net, x1, y1, x2, y2});
    inputs.forEach((v, i) => {
        const bx = busX0 + i * busStep;
        seg('in:' + v, bx, top - 14, bx, height - 4);
        marks.push(svg('text', {class: 'lpl-label', x: bx, y: 14, 'text-anchor': 'middle'}, v));
    });
    const nextLane = {};
    nodes.forEach(nd => nd.in.forEach((src, k) => {
        const target = pos[nd.id].ins[k];
        if (src in byId) {
            const l = level[nd.id], n = nextLane[l] = (nextLane[l] || 0) + 1;
            const lx = chanStart[l] + 6 + (n - 1) * LANE, from = pos[src].out;
            seg(src, from.x, from.y, lx, from.y);
            seg(src, lx, from.y, lx, target.y);
            seg(src, lx, target.y, target.x, target.y);
        } else if (inputs.includes(src)) {
            const bx = busX0 + inputs.indexOf(src) * busStep;
            seg('in:' + src, bx, target.y, target.x, target.y);
            marks.push(svg('circle', {class: 'lpl-dot', cx: bx, cy: target.y, r: 3.5}));
        } else {
            marks.push(svg('text', {class: 'lpl-label', x: target.x - 6, y: target.y + 4, 'text-anchor': 'end'}, src));
        }
    }));
    const out = pos[net.out];
    if (out) {
        seg(net.out, out.out.x, out.out.y, out.out.x + 22, out.out.y);
        marks.push(svg('text', {class: 'lpl-label', x: out.out.x + 28, y: out.out.y + 5}, opts.outLabel || 'Y'));
    }
    // Sprungbögen: waagrechte Leitungen springen über senkrechte Leitungen anderer Netze (Kreuzung ohne Verbindung)
    const R = 5, verticals = segs.filter(g => g.x1 === g.x2);
    for (const g of segs) {
        const attrs = {class: 'lpl-wire', 'stroke-linecap': 'square'};
        if (g.y1 !== g.y2) { wires.append(svg('line', Object.assign({x1: g.x1, y1: g.y1, x2: g.x2, y2: g.y2}, attrs))); continue; }
        const dir = Math.sign(g.x2 - g.x1), lo = Math.min(g.x1, g.x2), hi = Math.max(g.x1, g.x2);
        const hops = verticals.filter(v => v.net !== g.net && v.x1 > lo + R + 1 && v.x1 < hi - R - 1 && g.y1 > Math.min(v.y1, v.y2) && g.y1 < Math.max(v.y1, v.y2))
            .map(v => v.x1).sort((a, b) => dir * (a - b)).filter((x, i, a) => i === 0 || Math.abs(x - a[i - 1]) > 2 * R + 2);
        let d = `M${g.x1},${g.y1}`;
        for (const x of hops) d += ` L${x - dir * R},${g.y1} A${R},${R} 0 0 ${dir > 0 ? 1 : 0} ${x + dir * R},${g.y1}`;
        wires.append(svg('path', Object.assign({d: d + ` L${g.x2},${g.y2}`}, attrs)));
    }
    wires.append(...marks);
    s.prepend(wires);
    w.append(s);
    return {svg: s};
}
// ------------------------------------------------------------------------------------------------
// Multiplexer / Demultiplexer
// ------------------------------------------------------------------------------------------------
function select(options, value, onChange, disabled, labels = options) {
    const s = el('select', {class: 'lp-input', disabled}, el('option', {value: '', text: '?'}), options.map((o, i) => el('option', {value: o, text: labels[i]})));
    s.value = value ?? '';
    s.addEventListener('change', () => onChange(s.value || null));
    return s;
}
function mux(parent, cfg) {
    const w = holder(parent);
    const sels = cfg.selects || ['A', 'B'];
    const inputsN = 2 ** sels.length;
    const options = cfg.options || ['0', '1'];
    const labels = options.map(o => /^![A-Za-z_]\w*$/.test(o) ? bar(o.slice(1)) : o);
    const restore = v => v == null || options.includes(v) ? v : options[labels.indexOf(pretty(v))] ?? null;
    const values = cfg.values ? cfg.values.map(restore) : Array(inputsN).fill(null);
    const rows = [], selects = [];
    const ins = el('div', {class: 'ins'});
    for (let i = 0; i < inputsN; i++) {
        const sel = select(options, values[i], v => { values[i] = v; selects[i].classList.remove('lpl-ok', 'lpl-bad'); cfg.onChange && cfg.onChange(values.slice()); }, !active(), labels);
        selects.push(sel);
        ins.append(el('div', {class: 'row'}, el('span', {text: `D${i} (${i.toString(2).padStart(sels.length, '0')})`}), sel));
    }
    w.append(el('div', {class: 'lpl-mux m'}, ins, el('div', {class: 'trap', html: `MUX<br>${inputsN}:1`}), el('div', {class: 'out', text: cfg.outLabel || 'Y'}),
        el('div', {class: 'sel', text: 'Auswahl: ' + sels.map((s, i) => `${s}=S${sels.length - 1 - i}`).join('  ')})));
    return {
        get: () => values.slice(),
        set(v) { v.forEach((x, i) => { values[i] = restore(x); selects[i].value = values[i] ?? ''; }); },
        mark(flags) { flags.forEach((f, i) => { selects[i].classList.remove('lpl-ok', 'lpl-bad'); if (f === true) selects[i].classList.add('lpl-ok'); if (f === false) selects[i].classList.add('lpl-bad'); }); },
    };
}
function demux(parent, cfg) {
    const w = holder(parent);
    const bits = cfg.addrBits || 2;
    const outs = cfg.outputs || Array.from({length: 2 ** bits}, (_, i) => 'O' + (i + 1));
    const codes = Array.from({length: 2 ** bits}, (_, i) => i.toString(2).padStart(bits, '0'));
    const values = Object.assign({}, cfg.values || {});
    const selects = {};
    const ins = el('div', {class: 'ins'}, el('div', {class: 'row'}, el('span', {text: cfg.inLabel || 'E'})));
    const out = el('div', {class: 'ins'});
    outs.forEach(o => {
        const sel = select(codes, values[o], v => { values[o] = v; sel.classList.remove('lpl-ok', 'lpl-bad'); cfg.onChange && cfg.onChange(Object.assign({}, values)); }, !active());
        selects[o] = sel;
        out.append(el('div', {class: 'row'}, el('span', {style: {textAlign: 'left'}, text: o}), el('span', {text: 'aktiv bei'}), sel));
    });
    w.append(el('div', {class: 'lpl-mux d'}, ins, el('div', {class: 'trap', html: `DEMUX<br>1:${outs.length}`}), out,
        el('div', {class: 'sel', text: 'Adresse: ' + Array.from({length: bits}, (_, i) => `S${bits - 1 - i}`).join(' ')})));
    return {
        get: () => Object.assign({}, values),
        set(v) { Object.assign(values, v); Object.entries(v).forEach(([k, x]) => { if (selects[k]) selects[k].value = x ?? ''; }); },
        mark(flags) { Object.entries(flags).forEach(([k, f]) => { selects[k].classList.remove('lpl-ok', 'lpl-bad'); if (f === true) selects[k].classList.add('lpl-ok'); if (f === false) selects[k].classList.add('lpl-bad'); }); },
    };
}

window.LpLogic = {gateSymbol, pretty, formula, overlinedText, truthTable, kmap, circuit, mux, demux, select, bitsOf, GATES: Object.keys(GATE)};
})();
