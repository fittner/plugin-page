/* LeTTo Plugin "Page" - Konfigurationsdialog (Lehrer).
 * Aufgaben visuell bearbeiten, Seite (HTML/CSS/JS) frei gestalten, Einstellungen/Schutz, Live-Vorschau (PC/Handy), JSON/Beispiele.
 * Die Konfiguration wird als JSON-String in das Feld .configform_config geschrieben.
 */
async function configPluginPage(dtoString) {
'use strict';
const dto = JSON.parse(dtoString || '{}');
const container = document.getElementById('configform_div');
if (!container) return;
const owner = {};
container._pageConfigOwner = owner;
const base = String(dto.serviceBase || (dto.params && dto.params.serviceBase) || (dto.pluginDto && dto.pluginDto.params && dto.pluginDto.params.serviceBase) || '/pluginpage').replace(/\/$/, '');
const field = document.querySelector('.configform_config');

function el(tag, props, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
        if (v == null || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k === 'text') node.textContent = v;
        else if (k === 'style' && typeof v === 'object') Object.assign(node.style, v);
        else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return node;
}
const loadScript = src => new Promise((resolve, reject) => {
    const s = el('script', {src}); s.onload = resolve; s.onerror = () => reject(new Error('Konnte ' + src + ' nicht laden')); document.head.append(s);
});

// ------------------------------------------------------------------------------------------------
// Unterstützung nachladen (falls LeTTo nur das Konfig-Skript geladen hat)
// ------------------------------------------------------------------------------------------------
try {
    if (!window.LettoPageHost) await loadScript(base + '/static/PageScript.js');
    if (!window.LettoPageRuntime) {
        const [js, css] = await Promise.all([fetch(base + '/static/runtime.js').then(r => r.text()), fetch(base + '/static/runtime.css').then(r => r.text())]);
        window.LettoPageRuntime = {js, css};
    }
} catch (error) { container.textContent = error.message; return; }
if (container._pageConfigOwner !== owner) return;
const Host = window.LettoPageHost;

// ------------------------------------------------------------------------------------------------
// Konfiguration
// ------------------------------------------------------------------------------------------------
const DEFAULTS = () => ({
    v: 1, title: 'Neue Lernseite', page: {html: '', css: '', js: '', libs: []},
    view: {height: 'auto', minHeight: 320, maxHeight: 0, background: '', fullscreenButton: true, theme: 'auto'},
    feedback: {mode: 'auto', level: 'detail', maxChecks: 0, review: 'verdict'},
    protect: {noCopy: true, noContextMenu: true, noPrint: true, watermark: false, focusLog: true, blurOnLeave: false, antiScrape: false,
        clearClipboardOnPrintScreen: true, fullscreenRequired: false, noPaste: false},
    questions: [{id: 'q1', type: 'choice', points: 1, prompt: 'Wie lautet die richtige Antwort?',
        options: [{id: 'a', text: 'Antwort A'}, {id: 'b', text: 'Antwort B'}], solution: {correct: ['a']}}],
});
function merge(defaults, value) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return defaults;
    const out = Object.assign({}, value);
    for (const [k, d] of Object.entries(defaults)) {
        if (d && typeof d === 'object' && !Array.isArray(d)) out[k] = merge(d, value[k]); else if (out[k] === undefined) out[k] = d;
    }
    return out;
}
let cfg = DEFAULTS();
(function loadInitial() {
    const raw = (field && field.value && field.value.trim()) || dto.config || (dto.params && dto.params.config) || '';
    if (!raw) return;
    try { cfg = merge(DEFAULTS(), JSON.parse(raw)); if (!Array.isArray(cfg.questions)) cfg.questions = []; } catch (e) { /* neu beginnen */ }
})();
let datasetVars = [];
try { datasetVars = JSON.parse((dto.params && dto.params.datasetVariables) || '[]'); } catch (e) { /* keine */ }

let saveTimer = 0, jsonArea = null, tab = 'tasks';
function commit() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
        if (field) { field.value = JSON.stringify(cfg); field.dispatchEvent(new Event('change', {bubbles: true})); }
        if (jsonArea && document.activeElement !== jsonArea) jsonArea.value = JSON.stringify(cfg, null, 1);
        if (tab === 'preview') renderPreview();
    }, 300);
}

// ------------------------------------------------------------------------------------------------
// Formular-Bausteine
// ------------------------------------------------------------------------------------------------
function fText(label, get, set, o = {}) {
    const input = el('input', {type: o.type || 'text', value: get() ?? '', placeholder: o.placeholder || '', class: o.mono ? 'mono' : ''});
    if (o.min !== undefined) input.min = o.min;
    if (o.step !== undefined) input.step = o.step;
    input.addEventListener('input', () => { set(o.type === 'number' ? (input.value === '' ? 0 : Number(input.value)) : input.value); commit(); });
    return el('label', {class: 'fld' + (o.wide ? ' wide' : '')}, el('span', {text: label}), input, o.hint && el('small', {text: o.hint}));
}
function fArea(label, get, set, o = {}) {
    const area = el('textarea', {rows: o.rows || 3, class: o.mono ? 'mono' : '', placeholder: o.placeholder || ''});
    area.value = get() ?? '';
    area.addEventListener('input', () => { set(area.value); commit(); });
    return el('label', {class: 'fld wide'}, el('span', {text: label}), area, o.hint && el('small', {text: o.hint}));
}
function fCheck(label, get, set, hint) {
    const input = el('input', {type: 'checkbox'});
    input.checked = !!get();
    input.addEventListener('change', () => { set(input.checked); commit(); });
    return el('label', {class: 'chk', title: hint || ''}, input, el('span', {text: label}));
}
function fSelect(label, options, get, set, o = {}) {
    const select = el('select', {}, options.map(([v, text]) => el('option', {value: v, text})));
    select.value = String(get() ?? options[0][0]);
    select.addEventListener('change', () => { set(select.value); commit(); if (o.rerender) o.rerender(); });
    return el('label', {class: 'fld'}, el('span', {text: label}), select);
}
function fLines(label, get, set, o = {}) {
    const area = el('textarea', {rows: o.rows || 3, class: 'mono', placeholder: o.placeholder || ''});
    area.value = (get() || []).join('\n');
    area.addEventListener('input', () => { set(area.value.split('\n').map(s => s.replace(/\r$/, '')).filter(s => s.trim() !== '')); commit(); });
    return el('label', {class: 'fld wide'}, el('span', {text: label}), area, o.hint && el('small', {text: o.hint}));
}
const btn = (text, onclick, cls = '') => el('button', {type: 'button', class: 'b ' + cls, text, onclick});
const section = (title, ...kids) => el('fieldset', {class: 'sec'}, el('legend', {text: title}), el('div', {class: 'grid'}, kids));

// ------------------------------------------------------------------------------------------------
// Typ-Editoren: schreiben direkt in das Fragen-Objekt
// ------------------------------------------------------------------------------------------------
const TYPES = [['choice', 'Auswahl (Multiple Choice)'], ['match', 'Zuordnung'], ['order', 'Reihenfolge'], ['text', 'Freitext (Regex)'],
    ['number', 'Zahl'], ['numbers', 'Mehrere Zahlen'], ['gaps', 'Lückentext'], ['value', 'Eigenes Element (JSON-Wert)'],
    ['formula', 'Logische Formel (Äquivalenz-Prüfung)'], ['kmapcover', 'KV-Diagramm: Blöcke']];
const newId = (list, prefix) => {
    let i = list.length + 1;
    while (list.some(x => String(x.id) === prefix + i)) i++;
    return prefix + i;
};

function listEditor(title, items, make, renderRow, rerender, o = {}) {
    const rows = el('div', {class: 'rows'});
    items.forEach((item, i) => rows.append(el('div', {class: 'row'}, renderRow(item, i),
        o.move && btn('▲', () => { if (i > 0) { [items[i - 1], items[i]] = [items[i], items[i - 1]]; commit(); rerender(); } }, 'sm'),
        o.move && btn('▼', () => { if (i < items.length - 1) { [items[i + 1], items[i]] = [items[i], items[i + 1]]; commit(); rerender(); } }, 'sm'),
        btn('✕', () => { items.splice(i, 1); if (o.onRemove) o.onRemove(item); commit(); rerender(); }, 'sm danger'))));
    return el('div', {class: 'fld wide'}, el('span', {text: title}), rows, btn('+ ' + (o.addLabel || 'Hinzufügen'), () => { items.push(make()); commit(); rerender(); }, 'sm'));
}
function textInline(item, key, placeholder) {
    const input = el('input', {type: 'text', value: item[key] ?? '', placeholder: placeholder || ''});
    input.addEventListener('input', () => { item[key] = input.value; commit(); });
    return input;
}

const EDITORS = {
    choice(q, rerender) {
        q.options = q.options || [];
        q.solution = q.solution || {correct: []};
        const correct = new Set((q.solution.correct || []).map(String));
        const sync = () => { q.solution.correct = q.options.map(o => String(o.id)).filter(id => correct.has(id)); };
        return [
            fCheck('Mehrere Antworten möglich', () => q.multiple, v => { q.multiple = v; }),
            fCheck('Reihenfolge mischen', () => q.shuffle, v => { q.shuffle = v; }),
            listEditor('Optionen (Haken = richtig)', q.options, () => ({id: newId(q.options, 'o'), text: ''}), o => {
                const c = el('input', {type: 'checkbox', title: 'richtig'});
                c.checked = correct.has(String(o.id));
                c.addEventListener('change', () => { if (c.checked) correct.add(String(o.id)); else correct.delete(String(o.id)); sync(); commit(); });
                return [c, textInline(o, 'text', 'Text der Option')];
            }, () => { sync(); rerender(); }, {addLabel: 'Option', onRemove: o => correct.delete(String(o.id))}),
            fSelect('Bewertung bei mehreren Antworten', [['partial', 'Teilpunkte'], ['all', 'nur alles richtig']], () => q.solution.scoring || 'partial', v => { q.solution.scoring = v; }),
        ];
    },
    match(q, rerender) {
        q.items = q.items || [];
        q.targets = q.targets || [];
        q.solution = q.solution || {};
        return [
            fSelect('Ziele nehmen auf', [['one', 'genau ein Element'], ['many', 'beliebig viele Elemente']], () => q.capacity || 'one', v => { q.capacity = v; }),
            fCheck('Elemente mischen', () => q.shuffle !== false, v => { q.shuffle = v; }),
            listEditor('Ziele (Felder)', q.targets, () => ({id: newId(q.targets, 't'), text: ''}), t => textInline(t, 'text', 'Ziel'), rerender,
                {addLabel: 'Ziel', onRemove: t => { Object.keys(q.solution).forEach(k => { if (q.solution[k] === t.id) q.solution[k] = null; }); }}),
            listEditor('Elemente und ihr richtiges Ziel', q.items, () => ({id: newId(q.items, 'i'), text: ''}), item => {
                const select = el('select', {}, el('option', {value: '', text: '(keinem Ziel)'}), q.targets.map(t => el('option', {value: t.id, text: t.text || t.id})));
                select.value = q.solution[item.id] ?? '';
                select.addEventListener('change', () => { q.solution[item.id] = select.value || null; commit(); });
                if (!(item.id in q.solution)) q.solution[item.id] = null;
                return [textInline(item, 'text', 'Element'), select];
            }, rerender, {addLabel: 'Element', onRemove: i => { delete q.solution[i.id]; }}),
        ];
    },
    order(q, rerender) {
        q.items = q.items || [];
        const sync = () => { q.solution = q.items.map(i => String(i.id)); };
        sync();
        return [
            fSelect('Bewertung', [['partial', 'Teilpunkte je richtiger Position'], ['all', 'nur alles richtig']], () => q.scoring || 'partial', v => { q.scoring = v; }),
            listEditor('Elemente in der RICHTIGEN Reihenfolge (Schüler sieht sie gemischt)', q.items, () => ({id: newId(q.items, 'i'), text: ''}),
                i => textInline(i, 'text', 'Element'), () => { sync(); rerender(); }, {move: true, addLabel: 'Element'}),
        ];
    },
    text(q) {
        q.solution = q.solution || {patterns: []};
        const s = q.solution, flags = () => String(s.flags || '');
        const setFlag = (ch, on) => { s.flags = flags().replace(ch, '') + (on ? ch : ''); };
        return [
            fText('Platzhalter', () => q.placeholder, v => { q.placeholder = v; }),
            fCheck('mehrzeilig', () => q.multiline, v => { q.multiline = v; }),
            fCheck('Schriftart Code', () => q.mono, v => { q.mono = v; }),
            fLines('Reguläre Ausdrücke (richtig, wenn einer passt)', () => s.patterns, v => { s.patterns = v; },
                {mono: true, placeholder: '\\s*(8|acht)\\s*bits?', hint: 'Python-Syntax (regex-Modul). Variablen: {{name}} wird als Text eingesetzt.'}),
            fLines('Exakte Antworten (optional)', () => s.exact, v => { s.exact = v; }),
            fLines('Verbotene Muster (Antwort ist dann falsch)', () => s.reject, v => { s.reject = v; }),
            fCheck('Groß-/Kleinschreibung ignorieren', () => flags().includes('i'), v => setFlag('i', v)),
            fSelect('Muster müssen passen auf', [['full', 'die ganze Antwort'], ['search', 'irgendeinen Teil der Antwort']], () => s.anchor || 'full', v => { s.anchor = v; }),
            fSelect('Mehrere Muster', [['any', 'eines genügt'], ['all', 'alle müssen passen']], () => s.mode || 'any', v => { s.mode = v; }),
            fCheck('Teilpunkte bei „alle müssen passen“', () => s.partial, v => { s.partial = v; }),
        ];
    },
    number(q, rerender) {
        q.solution = (q.solution && typeof q.solution === 'object') ? q.solution : {value: q.solution ?? 0};
        const s = q.solution;
        return [
            fSelect('Eingabe', [['input', 'Eingabefeld'], ['slider', 'Schieberegler'], ['none', 'eigene Oberfläche (Page.setAnswer)']], () => q.ui || 'input', v => { q.ui = v === 'input' ? undefined : v; }, {rerender}),
            fText('Einheit (Anzeige)', () => q.unit, v => { q.unit = v; }),
            q.ui === 'slider' && fText('Minimum', () => q.min ?? 0, v => { q.min = v; }, {type: 'number'}),
            q.ui === 'slider' && fText('Maximum', () => q.max ?? 100, v => { q.max = v; }, {type: 'number'}),
            q.ui === 'slider' && fText('Schrittweite', () => q.step ?? 1, v => { q.step = v; }, {type: 'number', step: 'any'}),
            fSelect('Zahlensystem der Eingabe', [['10', 'dezimal'], ['2', 'binär'], ['8', 'oktal'], ['16', 'hexadezimal']], () => String(s.base || 10),
                v => { s.base = Number(v); q.base = Number(v); }),
            fText('Richtiger Wert', () => s.value, v => { s.value = v === '' ? 0 : (isNaN(Number(v)) ? v : Number(v)); },
                {hint: 'Zahl oder Ausdruck, z. B. {{=U/R}} mit Datensatz-Variablen'}),
            fLines('Weitere richtige Werte (optional)', () => (s.alternatives || []).map(String), v => { s.alternatives = v; }),
            fText('Toleranz', () => s.tol ?? 0, v => { s.tol = v; }, {type: 'number', step: 'any', min: 0}),
            fSelect('Toleranz-Art', [['abs', 'absolut'], ['rel', 'relativ (0,01 = 1 %)'], ['percent', 'Prozent']], () => s.tolMode || 'abs', v => { s.tolMode = v; }),
            fCheck('Hinweis „zu groß/zu klein“ geben', () => s.hints, v => { s.hints = v; }),
        ];
    },
    numbers(q, rerender) {
        q.fields = q.fields || [];
        q.solution = q.solution || {values: {}, tol: 0};
        const s = q.solution;
        s.values = s.values || {};
        return [
            fText('Toleranz', () => s.tol ?? 0, v => { s.tol = v; }, {type: 'number', step: 'any', min: 0}),
            fSelect('Toleranz-Art', [['abs', 'absolut'], ['rel', 'relativ'], ['percent', 'Prozent']], () => s.tolMode || 'abs', v => { s.tolMode = v; }),
            fSelect('Bewertung', [['partial', 'Teilpunkte'], ['all', 'nur alles richtig']], () => s.scoring || 'partial', v => { s.scoring = v; }),
            listEditor('Felder (Schlüssel, Beschriftung, Einheit, richtiger Wert)', q.fields,
                () => ({key: newId(q.fields.map(f => ({id: f.key})), 'x'), label: '', unit: ''}), f => {
                    const val = el('input', {type: 'text', value: s.values[f.key] ?? '', placeholder: 'Wert / Ausdruck'});
                    val.addEventListener('input', () => { s.values[f.key] = isNaN(Number(val.value)) || val.value === '' ? val.value : Number(val.value); commit(); });
                    const key = el('input', {type: 'text', value: f.key, placeholder: 'Schlüssel', class: 'narrow'});
                    key.addEventListener('change', () => {
                        const old = f.key;
                        f.key = key.value.trim() || old;
                        if (old !== f.key) { s.values[f.key] = s.values[old]; delete s.values[old]; }
                        commit();
                    });
                    return [key, textInline(f, 'label', 'Beschriftung'), textInline(f, 'unit', 'Einheit'), val];
                }, rerender, {addLabel: 'Feld', onRemove: f => { delete s.values[f.key]; }}),
        ];
    },
    gaps(q, rerender) {
        q.gaps = q.gaps || {};
        q.solution = q.solution || {};
        const markers = [...new Set([...String(q.text || '').matchAll(/\[\[(\w+)\]\]/g)].map(m => m[1]))];
        const rows = markers.map(id => {
            const sol = q.solution[id] = (q.solution[id] && typeof q.solution[id] === 'object') ? q.solution[id] : {exact: q.solution[id] ? [String(q.solution[id])] : []};
            const def = q.gaps[id] = q.gaps[id] || {};
            const options = el('input', {type: 'text', value: (def.options || []).join('; '), placeholder: 'Auswahl (mit ; getrennt) – leer = Eingabefeld'});
            options.addEventListener('input', () => {
                const o = options.value.split(';').map(x => x.trim()).filter(Boolean);
                if (o.length) def.options = o; else delete def.options;
                commit();
            });
            return el('fieldset', {class: 'sub'}, el('legend', {text: 'Lücke [[' + id + ']]'}), options,
                fLines('Richtige Antworten (exakt)', () => sol.exact, v => { sol.exact = v; }, {rows: 2}),
                fLines('oder reguläre Ausdrücke', () => sol.patterns, v => { sol.patterns = v; }, {rows: 2}),
                fCheck('Groß-/Kleinschreibung ignorieren', () => String(sol.flags || '').includes('i'), v => { sol.flags = v ? 'i' : ''; }));
        });
        Object.keys(q.solution).forEach(k => { if (!markers.includes(k)) { delete q.solution[k]; delete q.gaps[k]; } });
        return [
            fArea('Text mit Lücken', () => q.text, v => { q.text = v; }, {rows: 3, hint: 'Lücken als [[g1]], [[g2]] … schreiben, danach „Lücken aktualisieren“'}),
            btn('Lücken aktualisieren', rerender, 'sm'), ...rows,
        ];
    },
    value(q) {
        q.solution = q.solution || {};
        const s = q.solution;
        return [
            fArea('Richtiger Wert (JSON)', () => s.equals === undefined ? '' : JSON.stringify(s.equals), v => { try { s.equals = JSON.parse(v); } catch (e) { /* ungültig, ignorieren */ } },
                {mono: true, rows: 2, hint: 'z. B. [0,1,0,1] oder {"x":3,"y":4}; wird in deinem JavaScript mit Page.setAnswer(id, wert) gesetzt'}),
            fText('… oder Name einer berechneten Variable (derive)', () => s.equalsVar, v => { if (v) s.equalsVar = v; else delete s.equalsVar; }, {mono: true, hint: 'z. B. tt – dann individuell je Schüler'}),
            fCheck('Teilpunkte nach Anteil richtiger Einträge (Listen/Objekte)', () => s.fraction, v => { s.fraction = v; }),
            fArea('Alternative richtige Werte (JSON-Liste, optional)', () => s.oneOf ? JSON.stringify(s.oneOf) : '', v => { try { s.oneOf = v.trim() ? JSON.parse(v) : undefined; } catch (e) { /* ungültig */ } }, {mono: true, rows: 2}),
            fText('Toleranz für Zahlen', () => s.tol ?? 0, v => { s.tol = v; }, {type: 'number', step: 'any', min: 0}),
        ];
    },
    formula(q) {
        q.solution = q.solution || {equivalentTo: ''};
        const s = q.solution;
        return [
            fText('Wahrheitstabelle (Name der Variable, z. B. tt)', () => s.equivalentTo, v => { s.equivalentTo = v; }, {mono: true, hint: 'Jede gleichwertige Formel des Schülers ist richtig (x = egal).'}),
            fText('Variablen (mit Komma)', () => (s.vars || []).join(','), v => { const l = v.split(',').map(x => x.trim()).filter(Boolean); if (l.length) s.vars = l; else delete s.vars; }, {placeholder: 'A,B,C'}),
            fText('Höchstzahl Variablen-Vorkommen (Zahl oder Variable, optional)', () => s.maxLiterals, v => { if (v === '') delete s.maxLiterals; else s.maxLiterals = isNaN(Number(v)) ? v : Number(v); },
                {hint: 'Längere, aber richtige Formeln bekommen 50 %. Minimalform: Variable minlits aus derive.'}),
        ];
    },
    kmapcover(q) {
        q.solution = q.solution || {tt: ''};
        return [
            fText('Wahrheitstabelle (Name der Variable, z. B. tt)', () => q.solution.tt, v => { q.solution.tt = v; }, {mono: true,
                hint: 'Antwort = Liste von Blöcken (je Liste der Feldnummern); bewertet: gültige Rechtecke, alle Einsen, möglichst wenige Primblöcke.'}),
        ];
    },
};

function initialQuestion(type, id) {
    const q = {id, type, points: 1, prompt: ''};
    if (type === 'formula') q.solution = {equivalentTo: 'tt'};
    if (type === 'kmapcover') q.solution = {tt: 'tt'};
    if (type === 'choice') Object.assign(q, {options: [{id: 'a', text: ''}, {id: 'b', text: ''}], solution: {correct: ['a']}});
    if (type === 'match') Object.assign(q, {items: [{id: 'i1', text: ''}], targets: [{id: 't1', text: ''}], solution: {i1: 't1'}});
    if (type === 'order') Object.assign(q, {items: [{id: 'i1', text: ''}, {id: 'i2', text: ''}], solution: ['i1', 'i2']});
    if (type === 'text') q.solution = {patterns: [''], flags: 'i'};
    if (type === 'number') q.solution = {value: 0, tol: 0};
    if (type === 'numbers') Object.assign(q, {fields: [{key: 'x', label: 'x', unit: ''}], solution: {values: {x: 0}, tol: 0}});
    if (type === 'gaps') Object.assign(q, {text: 'Ein [[g1]] besteht aus 8 Bit.', gaps: {g1: {}}, solution: {g1: {exact: ['Byte']}}});
    if (type === 'value') q.solution = {equals: null};
    return q;
}

// ------------------------------------------------------------------------------------------------
// Oberfläche
// ------------------------------------------------------------------------------------------------
const CSS = `
.lpc{--c-bg:#fff;--c-fg:#1b1f24;--c-card:#f4f6fa;--c-bd:#c9d1dc;--c-pri:#2563eb;--c-bad:#b91c1c;--c-mut:#5b6573;font:14px/1.4 system-ui,sans-serif;color:var(--c-fg);background:var(--c-bg);border:1px solid var(--c-bd);border-radius:10px;overflow:hidden}
.lpc[data-dark]{--c-bg:#1b1e25;--c-fg:#e8ebf0;--c-card:#262a33;--c-bd:#404756;--c-pri:#6b9bff;--c-bad:#f87171;--c-mut:#a0abbb}
.lpc *{box-sizing:border-box}
.lpc .bar{display:flex;gap:6px;flex-wrap:wrap;padding:8px;background:var(--c-card);border-bottom:1px solid var(--c-bd);align-items:center}
.lpc .tab{border:1px solid var(--c-bd);background:var(--c-bg);color:inherit;border-radius:8px;padding:7px 14px;cursor:pointer;font-weight:600}
.lpc .tab[aria-selected=true]{background:var(--c-pri);color:#fff;border-color:var(--c-pri)}
.lpc .panel{padding:12px;display:grid;gap:12px;max-height:78vh;overflow:auto;align-content:start}
.lpc .panel[hidden]{display:none}
.lpc .b{border:1px solid var(--c-bd);background:var(--c-bg);color:inherit;border-radius:8px;padding:6px 12px;cursor:pointer;font:inherit}
.lpc .b:hover{border-color:var(--c-pri)} .lpc .b.sm{padding:3px 9px} .lpc .b.danger{color:var(--c-bad)} .lpc .b.pri{background:var(--c-pri);color:#fff;border-color:var(--c-pri)}
.lpc .fld{display:grid;gap:3px;min-width:0} .lpc .fld>span,.lpc .chk span{font-size:12px;color:var(--c-mut);font-weight:600} .lpc .chk span{font-size:13px;color:inherit}
.lpc .fld small{color:var(--c-mut);font-size:11px} .lpc .wide{grid-column:1/-1}
.lpc input[type=text],.lpc input[type=number],.lpc select,.lpc textarea{width:100%;padding:6px 8px;border:1px solid var(--c-bd);border-radius:7px;background:var(--c-bg);color:inherit;font:inherit}
.lpc .mono,.lpc textarea.mono,.lpc input.mono{font-family:ui-monospace,Consolas,monospace;font-size:12.5px}
.lpc .chk{display:flex;gap:8px;align-items:center;cursor:pointer}
.lpc .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;align-items:start}
.lpc fieldset{border:1px solid var(--c-bd);border-radius:8px;margin:0;padding:8px 10px 10px;min-width:0} .lpc legend{font-weight:700;padding:0 6px}
.lpc .rows{display:grid;gap:6px} .lpc .row{display:flex;gap:6px;align-items:center} .lpc .row>input[type=text],.lpc .row>select{flex:1 1 8em;min-width:4em} .lpc .row .narrow{flex:0 0 5em}
.lpc .card{border:1px solid var(--c-bd);border-radius:10px;background:var(--c-card);overflow:hidden}
.lpc .card>.head{display:flex;gap:8px;align-items:center;padding:8px 10px;cursor:pointer;flex-wrap:wrap}
.lpc .card .tag{font-size:11px;border-radius:999px;padding:1px 9px;background:var(--c-pri);color:#fff;font-weight:700}
.lpc .card .title{flex:1;min-width:8em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}
.lpc .card .bodyc{padding:10px;border-top:1px solid var(--c-bd);display:grid;gap:10px;background:var(--c-bg)}
.lpc .tester{display:flex;gap:8px;align-items:center;flex-wrap:wrap} .lpc .tester input{flex:1 1 12em;width:auto}
.lpc .ok{color:#15803d;font-weight:700} .lpc .bad{color:var(--c-bad);font-weight:700}
.lpc .problems{border:1px solid var(--c-bad);color:var(--c-bad);border-radius:8px;padding:8px 12px;white-space:pre-wrap}
.lpc .devbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center} .lpc .devbar select{width:auto;max-width:100%}
.lpc .stage{margin:0 auto;width:100%;transition:max-width .25s;max-width:100%}
.lpc .stage[data-device=phone]{max-width:390px;border:10px solid #222;border-radius:30px;overflow:hidden}
.lpc .stage[data-device=tablet]{max-width:768px;border:8px solid #222;border-radius:20px;overflow:hidden}
.lpc .code{height:360px;border:1px solid var(--c-bd);border-radius:8px} .lpc textarea.code{height:360px}
.lpc pre{margin:0;max-height:10em;overflow:auto;background:var(--c-card);padding:6px 8px;border-radius:6px;font-size:12px;white-space:pre-wrap;word-break:break-all}
.lpc .hint{color:var(--c-mut)} .lpc .chips{display:flex;gap:6px;flex-wrap:wrap} .lpc .chip{font:12px ui-monospace,monospace;background:var(--c-card);border:1px solid var(--c-bd);border-radius:999px;padding:2px 10px}
.lpc .help{max-height:65vh;overflow:auto;padding:4px 8px}
`;
if (!document.getElementById('lpc-style')) document.head.append(el('style', {id: 'lpc-style', text: CSS}));

const root = el('div', {class: 'lpc'});
const dark = () => { try { return Host.lettoEnv().dunkel === true; } catch (e) { return false; } };
root.toggleAttribute('data-dark', dark());
const panels = {};
let aceLoaded = null;
const TABS = [['tasks', 'Aufgaben'], ['page', 'Seite'], ['settings', 'Einstellungen & Schutz'], ['preview', 'Vorschau'], ['json', 'JSON & Beispiele'], ['help', 'Hilfe']];
const bar = el('div', {class: 'bar'});
const tabButtons = {};
for (const [id, label] of TABS) {
    panels[id] = el('div', {class: 'panel', role: 'tabpanel', hidden: id !== 'tasks'});
    tabButtons[id] = el('button', {type: 'button', class: 'tab', role: 'tab', 'aria-selected': String(id === 'tasks'), text: label, onclick: () => showTab(id)});
    bar.append(tabButtons[id]);
}
root.append(bar, ...Object.values(panels));
container.replaceChildren(root);

function showTab(id) {
    tab = id;
    for (const k of Object.keys(panels)) { panels[k].hidden = k !== id; tabButtons[k].setAttribute('aria-selected', String(k === id)); }
    if (id === 'preview') renderPreview();
    if (id === 'page') renderPage();
    if (id === 'json') renderJson();
    if (id === 'help') renderHelp();
}

// ------------------------------------------------------------------------------------------------
// Tab Aufgaben
// ------------------------------------------------------------------------------------------------
const openCards = new Set();
function renderTasks() {
    const titleFld = fText('Titel der Seite', () => cfg.title, v => { cfg.title = v; }, {wide: true});
    const add = el('select', {}, el('option', {value: '', text: '+ Frage hinzufügen …'}), TYPES.map(([v, t]) => el('option', {value: v, text: t})));
    add.addEventListener('change', () => {
        if (!add.value) return;
        const q = initialQuestion(add.value, newId(cfg.questions, 'q'));
        cfg.questions.push(q);
        openCards.add(q.id);
        commit();
        renderTasks();
    });
    const vars = datasetVars.length ? el('div', {class: 'hint'}, 'Datensatz-Variablen (als {{name}} im Text, {{=ausdruck}} für Rechnungen): ',
        el('span', {class: 'chips'}, datasetVars.map(v => el('span', {class: 'chip', title: String(v.value) + ' ' + (v.unit || ''), text: '{{' + v.name + '}}'})))) : null;
    panels.tasks.replaceChildren(titleFld, vars, ...cfg.questions.map((q, i) => questionCard(q, i)), el('div', {class: 'devbar'}, add,
        el('span', {class: 'hint', text: 'Aufgaben werden mit <lp-question q="ID"> in die Seite eingebaut (oder automatisch im Standardlayout).'})));
}
function questionCard(q, index) {
    const stop = fn => e => { e.stopPropagation(); fn(); };
    const move = delta => {
        const j = index + delta;
        if (j < 0 || j >= cfg.questions.length) return;
        [cfg.questions[j], cfg.questions[index]] = [cfg.questions[index], cfg.questions[j]];
        commit();
        renderTasks();
    };
    const head = el('div', {class: 'head'}, el('span', {class: 'tag', text: (TYPES.find(t => t[0] === q.type) || [q.type, q.type])[1]}),
        el('span', {class: 'title', text: q.id + ' – ' + (String(q.prompt || q.text || '').slice(0, 70) || '(ohne Text)')}),
        btn('▲', stop(() => move(-1)), 'sm'), btn('▼', stop(() => move(1)), 'sm'),
        btn('⧉', stop(() => {
            const c = JSON.parse(JSON.stringify(q));
            c.id = newId(cfg.questions, 'q');
            cfg.questions.splice(index + 1, 0, c);
            openCards.add(c.id);
            commit();
            renderTasks();
        }), 'sm'),
        btn('✕', stop(() => { if (confirm('Frage „' + q.id + '“ löschen?')) { cfg.questions.splice(index, 1); commit(); renderTasks(); } }), 'sm danger'));
    const card = el('div', {class: 'card'}, head);
    head.addEventListener('click', () => { if (openCards.has(q.id)) openCards.delete(q.id); else openCards.add(q.id); renderTasks(); });
    if (!openCards.has(q.id)) return card;
    const idInput = el('input', {type: 'text', value: q.id, class: 'mono'});
    idInput.addEventListener('change', () => {
        const v = idInput.value.trim().replace(/[^\w]/g, '_');
        if (!v || cfg.questions.some(o => o !== q && o.id === v)) { idInput.value = q.id; return; }
        openCards.delete(q.id);
        q.id = v;
        openCards.add(v);
        commit();
        renderTasks();
    });
    card.append(el('div', {class: 'bodyc'}, el('div', {class: 'grid'},
        el('label', {class: 'fld'}, el('span', {text: 'ID (für <lp-question q="…">)'}), idInput),
        fText('Punkte', () => q.points, v => { q.points = v; }, {type: 'number', min: 0, step: 'any'}),
        fArea('Aufgabentext', () => q.prompt, v => { q.prompt = v; }, {rows: 2, hint: '**fett**, `code`, {{variable}}, {{=berechnung}}'}),
        ...(EDITORS[q.type] ? EDITORS[q.type](q, renderTasks).filter(Boolean) : []),
        fArea('Erklärung (nach dem Prüfen sichtbar)', () => q.explain, v => { q.explain = v; }, {rows: 2})), tester(q)));
    return card;
}
function tester(q) {
    if (!['text', 'number', 'formula'].includes(q.type)) return null;
    const input = el('input', {type: 'text', placeholder: q.type === 'formula' ? 'z. B. (A ∧ B) ∨ C̅' : 'Probe-Antwort eingeben …'});
    const out = el('span');
    const run = async () => {
        try {
            const r = await fetch(base + '/previewcheck', {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'include',
                body: JSON.stringify({config: JSON.stringify(cfg), answers: {[q.id]: input.value}, vars: previewVars(), ids: [q.id]})});
            const d = await r.json();
            if (!r.ok) throw new Error(d.detail || 'Fehler');
            const res = d.results[0] || {}, errs = (d.errors || []).join('; ');
            out.className = res.state === 'correct' ? 'ok' : res.state === 'partial' ? 'hint' : 'bad';
            out.textContent = errs ? '⚠ ' + errs : ({correct: '✔ richtig', wrong: '✘ falsch', partial: '◐ teilweise', empty: '… leer'}[res.state] || res.state) + ' (' + Math.round((res.score || 0) * 100) + ' %)';
        } catch (e) { out.className = 'bad'; out.textContent = e.message; }
    };
    input.addEventListener('keydown', e => { if (e.key === 'Enter') run(); });
    return el('div', {class: 'tester'}, el('b', {text: 'Testen:'}), input, btn('Prüfen', run, 'sm'), out);
}
let testVarsInput = null;
function previewVars() {
    const vars = Object.assign({}, cfg.varDefaults || {});
    datasetVars.forEach(v => { vars[v.name] = v.value; });
    String(testVarsInput ? testVarsInput.value : '').split('\n').forEach(line => {
        const m = /^\s*(\w+)\s*=\s*(.+?)\s*$/.exec(line);
        if (m) vars[m[1]] = isNaN(Number(m[2])) ? m[2] : Number(m[2]);
    });
    return vars;
}

// ------------------------------------------------------------------------------------------------
// Tab Seite (HTML / CSS / JS)
// ------------------------------------------------------------------------------------------------
const PRESETS = {
    'Neon (dunkel)': ':root{--lp-bg:transparent;--lp-fg:#eaf6ff;--lp-card:rgba(255,255,255,.08);--lp-card2:rgba(255,255,255,.12);--lp-border:rgba(255,255,255,.22);--lp-primary:#22d3ee;--lp-accent:#a78bfa;--lp-primary-fg:#06202a;--lp-muted:#b6c8d9}\nhtml{background:radial-gradient(1200px 700px at 15% -10%,#1e3a8a 0,transparent 60%),radial-gradient(900px 600px at 100% 10%,#6d28d9 0,transparent 55%),#0b1020;min-height:100%}\n',
    'Papier (Serif)': ':root{--lp-bg:#fbf7ef;--lp-fg:#2b2118;--lp-card:#fffdf8;--lp-card2:#ffffff;--lp-border:#dcd0bb;--lp-primary:#9a3412;--lp-accent:#b45309;--lp-primary-fg:#fff;--lp-muted:#7c6a55;--lp-radius:6px;--lp-font:Georgia,"Times New Roman",serif}\n',
    'Klar & modern': ':root{--lp-bg:#f8fafc;--lp-card:#ffffff;--lp-border:#e2e8f0;--lp-primary:#0ea5e9;--lp-accent:#6366f1;--lp-radius:20px}\n.lp-q{box-shadow:0 10px 30px rgba(15,23,42,.08)}\n',
    'Spiel (bunt)': ':root{--lp-bg:#fff7ed;--lp-card:#ffffff;--lp-border:#fdba74;--lp-primary:#f97316;--lp-accent:#ec4899;--lp-radius:24px;--lp-font:"Trebuchet MS",system-ui,sans-serif}\n.lp-prompt{font-size:1.15rem}\n',
};
function defaultHtml() {
    return '<main class="lp-page">\n  <header><h1>' + (cfg.title || 'Lernseite') + '</h1></header>\n  <lp-progress></lp-progress>\n' +
        cfg.questions.map(q => `  <lp-question q="${q.id}"></lp-question>`).join('\n') + '\n  <div class="lp-footer"><lp-check></lp-check><lp-score></lp-score></div>\n</main>';
}
const editors = {};
function ensureAce() {
    if (window.ace) return Promise.resolve(true);
    if (!aceLoaded) aceLoaded = loadScript(base + '/static/ace/1.44.0/ace.js').then(() => true).catch(() => false);
    return aceLoaded;
}
async function codeEditor(parent, key, mode, getValue, setValue) {
    const ok = await ensureAce();
    if (ok && window.ace) {
        const aceBase = base + '/static/ace/1.44.0';
        ['basePath', 'modePath', 'themePath', 'workerPath'].forEach(k => window.ace.config.set(k, aceBase));
        const holder = el('div', {class: 'code'});
        parent.append(holder);
        const ed = window.ace.edit(holder);
        ed.setTheme(dark() ? 'ace/theme/monokai' : 'ace/theme/chrome');
        ed.session.setMode('ace/mode/' + mode);
        ed.session.setUseWorker(false);
        ed.setOptions({fontSize: 13, tabSize: 2, useSoftTabs: true, showPrintMargin: false, wrap: true});
        ed.setValue(getValue() || '', -1);
        ed.session.on('change', () => { setValue(ed.getValue()); commit(); });
        editors[key] = {set: v => ed.setValue(v, -1), insert: t => ed.insert(t), resize: () => ed.resize()};
    } else {
        const area = el('textarea', {class: 'code mono', spellcheck: 'false'});
        area.value = getValue() || '';
        parent.append(area);
        area.addEventListener('input', () => { setValue(area.value); commit(); });
        area.addEventListener('keydown', e => {
            if (e.key === 'Tab') { e.preventDefault(); area.setRangeText('  ', area.selectionStart, area.selectionEnd, 'end'); area.dispatchEvent(new Event('input')); }
        });
        editors[key] = {set: v => { area.value = v; }, insert: t => { area.setRangeText(t, area.selectionStart, area.selectionEnd, 'end'); area.dispatchEvent(new Event('input')); }, resize() {}};
    }
}
let pageBuilt = false;
async function renderPage() {
    const p = panels.page;
    if (!pageBuilt) {
        pageBuilt = true;
        const subs = el('div', {class: 'devbar'});
        const holders = {};
        const labels = {html: 'HTML', css: 'CSS', js: 'JavaScript'};
        for (const key of ['html', 'css', 'js']) {
            holders[key] = el('div', {hidden: key !== 'html'});
            subs.append(el('button', {type: 'button', class: 'tab', 'data-sub': key, 'aria-selected': String(key === 'html'), text: labels[key], onclick: () => {
                subs.querySelectorAll('[data-sub]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.sub === key)));
                Object.entries(holders).forEach(([k, h]) => { h.hidden = k !== key; });
                if (editors[key]) editors[key].resize();
            }}));
        }
        const hint = el('div', {class: 'hint', text: 'Leeres HTML = automatisches Standardlayout. Eigene Seite: freies HTML/CSS/JS in einem isolierten Fenster. Elemente: <lp-question q="ID">, <lp-check>, <lp-score>, <lp-progress>, <lp-var name="x">. JavaScript-API: Page.* (siehe Hilfe). Lösungen niemals in HTML/JS schreiben – sie gehören in die Aufgaben.'});
        const tools = el('div', {class: 'devbar'},
            btn('Standardlayout einfügen', () => { editors.html.set(defaultHtml()); cfg.page.html = defaultHtml(); commit(); }, 'sm'),
            el('select', {onchange(e) { const css = PRESETS[e.target.value]; if (css) editors.css.insert(css); e.target.value = ''; }},
                el('option', {value: '', text: 'CSS-Vorlage einfügen …'}), Object.keys(PRESETS).map(k => el('option', {value: k, text: k}))),
            el('select', {onchange(e) { if (e.target.value) editors.html.insert(`<lp-question q="${e.target.value}"></lp-question>\n`); e.target.value = ''; }},
                el('option', {value: '', text: 'Frage ins HTML einfügen …'}), cfg.questions.map(q => el('option', {value: q.id, text: q.id}))));
        const libs = el('fieldset', {class: 'sec'}, el('legend', {text: 'Bibliotheken (offline vom Plugin-Server geladen)'}),
            el('div', {class: 'grid'}, Object.entries(Host.LIBS).map(([k, v]) => fCheck(v.name, () => (cfg.page.libs || []).includes(k), on => {
                cfg.page.libs = (cfg.page.libs || []).filter(x => x !== k);
                if (on) cfg.page.libs.push(k);
            })), fCheck('JavaScript als ES-Modul ausführen (import)', () => cfg.page.module, v => { cfg.page.module = v; })),
            fArea('Zusätzlicher <head>-Inhalt (Schriften, Meta …) – nur für Fortgeschrittene', () => cfg.page.head, v => { cfg.page.head = v; }, {rows: 2, mono: true}));
        p.replaceChildren(hint, tools, subs, holders.html, holders.css, holders.js, libs);
        await codeEditor(holders.html, 'html', 'html', () => cfg.page.html, v => { cfg.page.html = v; });
        await codeEditor(holders.css, 'css', 'css', () => cfg.page.css, v => { cfg.page.css = v; });
        await codeEditor(holders.js, 'js', 'javascript', () => cfg.page.js, v => { cfg.page.js = v; });
    }
    Object.values(editors).forEach(e => e.resize());
}

// ------------------------------------------------------------------------------------------------
// Tab Einstellungen & Schutz
// ------------------------------------------------------------------------------------------------
function renderSettings() {
    const v = cfg.view, f = cfg.feedback, pr = cfg.protect;
    const heightMode = ['auto', 'viewport'].includes(String(v.height)) ? v.height : 'fixed';
    panels.settings.replaceChildren(
        section('Darstellung',
            fSelect('Höhe', [['auto', 'automatisch (wächst mit dem Inhalt)'], ['viewport', 'Bildschirmhöhe (Vollbild-Designs)'], ['fixed', 'feste Pixelhöhe']], () => heightMode,
                x => { v.height = x === 'fixed' ? 600 : x; }, {rerender: renderSettings}),
            heightMode === 'fixed' && fText('Feste Höhe in Pixel', () => v.height, x => { v.height = Number(x) || 600; }, {type: 'number', min: 100}),
            fText('Mindesthöhe (px)', () => v.minHeight, x => { v.minHeight = x; }, {type: 'number', min: 0}),
            fText('Maximalhöhe (px, 0 = unbegrenzt)', () => v.maxHeight, x => { v.maxHeight = x; }, {type: 'number', min: 0}),
            fText('Hintergrund hinter der Seite (CSS)', () => v.background, x => { v.background = x; }, {placeholder: 'z. B. #0b1020 oder linear-gradient(...)'}),
            fSelect('Design', [['auto', 'folgt dem LeTTo-Design'], ['light', 'immer hell'], ['dark', 'immer dunkel']], () => v.theme, x => { v.theme = x; }),
            fCheck('Vollbild-Knopf anzeigen', () => v.fullscreenButton !== false, x => { v.fullscreenButton = x; }, 'Praktisch am Handy')),
        section('Rückmeldung (Prüfen im Browser)',
            fSelect('Prüfen durch den Schüler', [['auto', 'automatisch (nicht im Test ohne Prüfen-Button)'], ['on', 'immer erlaubt (Übung)'], ['off', 'nie (Test/Schularbeit)']], () => f.mode, x => { f.mode = x; }),
            fSelect('Detailgrad', [['verdict', 'nur richtig/falsch'], ['detail', '+ Hinweise & Erklärung'], ['solution', '+ Lösung anzeigen']], () => f.level, x => { f.level = x; }),
            fText('Max. Prüfungen je Seitenaufruf (0 = unbegrenzt)', () => f.maxChecks, x => { f.maxChecks = x; }, {type: 'number', min: 0}),
            el('p', {class: 'hint wide', text: 'Bewertet wird immer von LeTTo über den Plugin-Server. Für Prüfungen „nie“ wählen: dann kann der Browser keine Lösungen abfragen.'})),
        section('Datensatz-Variablen und berechnete Werte',
            fArea('Standardwerte (name=wert je Zeile) – gelten, wenn LeTTo die Variable nicht liefert', () => Object.entries(cfg.varDefaults || {}).map(([k, x]) => k + '=' + x).join('\n'), text => {
                cfg.varDefaults = {};
                text.split('\n').forEach(line => { const m = /^\s*(\w+)\s*=\s*(.+?)\s*$/.exec(line); if (m) cfg.varDefaults[m[1]] = isNaN(Number(m[2])) ? m[2] : Number(m[2]); });
            }, {rows: 3, mono: true, hint: 'In Texten {{U}}, in Lösungen {{=U/R}}. Mit LeTTo-Datensätzen bekommt jeder Schüler andere Werte. Für berechnete Aufgaben die Variable seed anlegen.'}),
            fArea('Berechnete Werte (derive, JSON-Liste)', () => JSON.stringify(cfg.derive || [], null, 1), text => {
                try { const v = JSON.parse(text || '[]'); if (Array.isArray(v)) cfg.derive = v; } catch (e) { /* noch unvollständig */ }
            }, {rows: 8, mono: true, hint: 'Je Eintrag {"name":"nbin","fn":"bin","args":["n",8],"public":true}. Ohne public sieht der Schüler den Wert nie (nur für Lösungen). Funktionen: siehe Hilfe.'})),
        section('Schutz (Abschreckung, kein Beweis!)',
            fCheck('Markieren/Kopieren sperren', () => pr.noCopy, x => { pr.noCopy = x; }),
            fCheck('Kontextmenü sperren', () => pr.noContextMenu, x => { pr.noContextMenu = x; }),
            fCheck('Drucken sperren', () => pr.noPrint, x => { pr.noPrint = x; }),
            fCheck('Einfügen in Textfelder sperren', () => pr.noPaste, x => { pr.noPaste = x; }),
            fCheck('Fokusverlust/Tabwechsel protokollieren', () => pr.focusLog !== false, x => { pr.focusLog = x; }),
            fCheck('Inhalt bei Fokusverlust unscharf stellen', () => pr.blurOnLeave, x => { pr.blurOnLeave = x; }),
            fCheck('Wasserzeichen (Zeit, Sitzungs-ID)', () => pr.watermark, x => { pr.watermark = x; }),
            fCheck('Zwischenablage bei Druck-Taste leeren', () => pr.clearClipboardOnPrintScreen !== false, x => { pr.clearClipboardOnPrintScreen = x; }),
            fCheck('Vollbild erzwingen', () => pr.fullscreenRequired, x => { pr.fullscreenRequired = x; }),
            fCheck('Texte nicht als DOM-Text (erschwert Auslesen durch KI-Tools)', () => pr.antiScrape, x => { pr.antiScrape = x; }, 'Eingeschränkte Barrierefreiheit'),
            el('p', {class: 'hint wide', text: 'Screenshots und Fotos vom Bildschirm kann eine Webseite nicht verhindern. Wirksam sind: zufällige Varianten über LeTTo-Datensätze, interaktive Aufgaben und die Protokollierung in der Auswertung. Android/Windows: Chrome-Richtlinie „DisableScreenshots“ (siehe Hilfe).'})));
}

// ------------------------------------------------------------------------------------------------
// Tab Vorschau
// ------------------------------------------------------------------------------------------------
let previewDark = false, previewInstance = null, previewBuilt = false, stage, problemsBox, logBox, answerBox;
function buildPreviewShell() {
    previewBuilt = true;
    testVarsInput = el('textarea', {rows: 2, class: 'mono', placeholder: 'Testwerte, z. B.\nU=12\nR=24'});
    problemsBox = el('div');
    logBox = el('pre', {hidden: true});
    answerBox = el('pre');
    stage = el('div', {class: 'stage', 'data-device': 'desktop'});
    const devBtn = (id, text) => btn(text, () => { stage.dataset.device = id; }, 'sm');
    panels.preview.replaceChildren(
        el('div', {class: 'devbar'}, devBtn('desktop', '🖥 PC'), devBtn('tablet', '▭ Tablet'), devBtn('phone', '📱 Handy'),
            btn('◐ hell/dunkel', () => { previewDark = !previewDark; renderPreview(); }, 'sm'),
            btn('🎲 Neue Variante', () => {
                const seed = 1 + Math.floor(Math.random() * 100000);
                const lines = testVarsInput.value.split('\n').filter(l => !/^\s*seed\s*=/.test(l));
                lines.push('seed=' + seed);
                testVarsInput.value = lines.filter(Boolean).join('\n');
                renderPreview();
            }, 'sm'), btn('↻ Neu laden', () => renderPreview(), 'sm pri')),
        problemsBox, stage,
        el('label', {class: 'fld wide'}, el('span', {text: 'Testwerte für Datensatz-Variablen (name=wert je Zeile)'}), testVarsInput),
        logBox, el('details', {}, el('summary', {text: 'Antwort-Feld (was LeTTo speichert)'}), answerBox));
}
async function validate() {
    try {
        const r = await fetch(base + '/validate', {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'include', body: JSON.stringify({config: JSON.stringify(cfg)})});
        const d = await r.json();
        problemsBox.className = d.ok ? 'ok' : 'problems';
        problemsBox.textContent = d.ok ? '✔ Konfiguration ist in Ordnung.' : '⚠ ' + d.problems.join('\n⚠ ');
    } catch (e) { problemsBox.className = 'problems'; problemsBox.textContent = 'Validierung nicht möglich: ' + e.message; }
}
async function renderPreview() {
    if (!previewBuilt) buildPreviewShell();
    if (previewInstance) previewInstance.destroy();
    logBox.hidden = true;
    logBox.textContent = '';
    answerBox.textContent = '';
    validate();
    let vars = previewVars();
    let shown = Object.fromEntries(Object.entries(vars).map(([k, v]) => [k, {value: v, unit: ''}]));
    try {
        const r = await fetch(base + '/resolve', {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'include', body: JSON.stringify({config: JSON.stringify(cfg), vars})});
        const d = await r.json();
        if (r.ok) shown = d.vars;
        else { logBox.hidden = false; logBox.textContent = 'Berechnete Werte: ' + (d.detail || 'Fehler') + '\n'; }
    } catch (e) { /* Vorschau ohne berechnete Werte */ }
    const boot = {v: 1, serviceBase: base, tag: 'preview', canCheck: true, seed: 1, vars: shown, config: Host.stripSecrets(cfg)};
    boot.config.view = boot.config.view || {};
    if (previewDark) boot.config.view.theme = 'dark';
    else if (boot.config.view.theme === 'auto') boot.config.view.theme = 'light';
    previewInstance = Host.mount(stage, boot, {
        active: true, preview: true,
        onAnswer: text => { answerBox.textContent = text; },
        onLog: d => { logBox.hidden = false; logBox.textContent += (d.level || 'log') + ': ' + d.message + '\n'; },
        check: async (_boot, ids, answers) => {
            const r = await fetch(base + '/previewcheck', {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'include',
                body: JSON.stringify({config: JSON.stringify(cfg), answers, vars: previewVars(), ids})});
            const d = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(d.detail || 'Prüfen nicht möglich');
            return d;
        },
    });
}

// ------------------------------------------------------------------------------------------------
// Tab JSON & Beispiele
// ------------------------------------------------------------------------------------------------
let jsonStatus;
function renderJson() {
    const p = panels.json;
    if (!jsonArea) {
        jsonArea = el('textarea', {class: 'mono', rows: 16, spellcheck: 'false'});
        jsonStatus = el('span', {class: 'hint'});
        const select = el('select', {}, el('option', {value: '', text: 'Beispiel auswählen …'}));
        fetch(base + '/examples', {credentials: 'include'}).then(r => r.json()).then(list => {
            list.forEach(e => select.append(el('option', {value: e.file, text: e.name})));
            select.onchange = () => {
                const ex = list.find(e => e.file === select.value);
                if (ex && confirm('Aktuelle Seite durch das Beispiel „' + ex.name + '“ ersetzen?')) setConfig(ex.config);
                select.value = '';
            };
        }).catch(() => select.append(el('option', {text: '(Beispiele nicht ladbar)'})));
        const fileInput = el('input', {type: 'file', accept: '.json,application/json', hidden: true});
        fileInput.addEventListener('change', async () => {
            const f = fileInput.files[0];
            if (!f) return;
            try { setConfig(JSON.parse(await f.text())); } catch (e) { jsonStatus.className = 'bad'; jsonStatus.textContent = 'Datei ungültig: ' + e.message; }
        });
        p.replaceChildren(el('div', {class: 'devbar'}, select, btn('Übernehmen', () => {
            try { setConfig(JSON.parse(jsonArea.value)); jsonStatus.className = 'ok'; jsonStatus.textContent = '✔ übernommen'; }
            catch (e) { jsonStatus.className = 'bad'; jsonStatus.textContent = 'Ungültiges JSON: ' + e.message; }
        }, 'sm pri'), btn('Datei laden', () => fileInput.click(), 'sm'), btn('Als Datei speichern', () => {
            const a = el('a', {href: URL.createObjectURL(new Blob([JSON.stringify(cfg, null, 1)], {type: 'application/json'})), download: (cfg.title || 'lernseite').replace(/\W+/g, '_') + '.json'});
            a.click();
            URL.revokeObjectURL(a.href);
        }, 'sm'), jsonStatus, fileInput), jsonArea);
    }
    jsonArea.value = JSON.stringify(cfg, null, 1);
}
function setConfig(next) {
    cfg = merge(DEFAULTS(), next);
    if (!Array.isArray(cfg.questions)) cfg.questions = [];
    openCards.clear();
    pageBuilt = false;
    Object.keys(editors).forEach(k => delete editors[k]);
    commit();
    renderTasks();
    renderSettings();
    if (tab === 'page') renderPage();
    if (tab === 'json') renderJson();
}

// ------------------------------------------------------------------------------------------------
// Tab Hilfe
// ------------------------------------------------------------------------------------------------
let helpLoaded = false;
async function renderHelp() {
    if (helpLoaded) return;
    helpLoaded = true;
    const box = el('div', {class: 'help'});
    panels.help.replaceChildren(box);
    try {
        let help = dto.params && dto.params.help;
        if (!help) { const r = await fetch(base + '/help', {credentials: 'include'}); help = await r.text(); }
        const doc = new DOMParser().parseFromString(help, 'text/html');
        doc.querySelectorAll('script, link[rel="stylesheet"], iframe, style').forEach(n => n.remove());
        box.replaceChildren(...doc.body.childNodes);
    } catch (e) { box.textContent = 'Hilfe nicht verfügbar.'; }
}

renderTasks();
renderSettings();
if (field && !field.value) field.value = JSON.stringify(cfg);
}
window.configPluginPage = configPluginPage;
