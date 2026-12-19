/* LeTTo Page-Runtime - läuft im sandboxed iframe der Lernseite.
 * Stellt die API `Page` für eigenes JavaScript bereit und die Elemente <lp-question>, <lp-check>, <lp-score>,
 * <lp-progress>, <lp-var>. Eingaben werden per postMessage an das Plugin-Skript (Host) gegeben, das sie an LeTTo
 * weiterreicht und serverseitig prüfen lässt. Lösungen sind hier nie vorhanden.
 */
(() => {
'use strict';
const bootEl = document.getElementById('lp-boot');
const boot = JSON.parse(bootEl.textContent);
const cfg = boot.config || {};
const protect = cfg.protect || {};
const questions = Array.isArray(cfg.questions) ? cfg.questions : [];
const qMap = new Map(questions.map(q => [String(q.id), q]));
const active = boot.active !== false;
const root = document.documentElement;
const post = (t, data) => { try { parent.postMessage(Object.assign({lp: 1, t}, data), '*'); } catch (e) { /* kein Host */ } };

// ------------------------------------------------------------------------------------------------
// Hilfsfunktionen
// ------------------------------------------------------------------------------------------------
function el(tag, props, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
        if (v == null || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k === 'text') node.textContent = v;
        else if (k === 'html') node.innerHTML = v;
        else if (k === 'style' && typeof v === 'object') Object.assign(node.style, v);
        else if (k === 'dataset') Object.assign(node.dataset, v);
        else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return node;
}
let uidCounter = 0;
const uid = () => 'lp' + (++uidCounter);

const vars = {}, units = {};
for (const [k, v] of Object.entries(boot.vars || {})) { vars[k] = v ? v.value : null; units[k] = v ? v.unit : ''; }
function fmt(n) {
    if (typeof n === 'number') return Number.isInteger(n) ? String(n) : String(parseFloat(n.toPrecision(12)));
    return String(n);
}
function evalExpr(expr) {
    const names = Object.keys(vars).filter(k => /^[A-Za-z_$][\w$]*$/.test(k) && typeof vars[k] === 'number');
    return new Function(...names, 'with (Math) { return (' + expr + '); }')(...names.map(k => vars[k]));
}
function t(text) {
    return String(text ?? '').replace(/\{\{\s*(=?)\s*([^{}]+?)\s*\}\}/g, (m, eq, body) => {
        try {
            if (eq) return fmt(evalExpr(body));
            if (body in vars && vars[body] != null) return fmt(vars[body]);
        } catch (e) { /* Platzhalter bleibt stehen */ }
        return m;
    });
}
function hashStr(s) { let h = 2166136261 >>> 0; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
function rng(key) {
    let a = hashStr(String(boot.seed || 0) + ':' + key);
    return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let x = Math.imul(a ^ a >>> 15, 1 | a); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
}
function shuffled(arr, key) {
    const r = rng(key), a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
}
// Kombinierende Zeichen bleiben im gespeicherten Text. Im DOM bestimmt der Operand die Strichbreite.
const displayText = text => window.LpLogic?.overlinedText && text.includes('\u0305')
    ? LpLogic.overlinedText(text) : document.createTextNode(text);
/** Text mit **fett** und `code`; bei antiScrape als CSS-Inhalt (nicht im DOM-Text, nicht markierbar). */
function setText(node, text) {
    text = t(text);
    if (protect.antiScrape) { node.classList.add('lp-ghost'); node.dataset.t = text; return node; }
    const parts = text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/);
    node.replaceChildren(...parts.filter(p => p !== '').map(p =>
        p.startsWith('**') ? el('strong', {}, displayText(p.slice(2, -2))) : p.startsWith('`') ? el('code', {}, displayText(p.slice(1, -1))) : displayText(p)));
    return node;
}
function toast(message) {
    const old = document.querySelector('.lp-toast');
    if (old) old.remove();
    const node = el('div', {class: 'lp-toast', role: 'status', text: message});
    document.body.append(node);
    setTimeout(() => node.remove(), 3500);
}
const reduceMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

// ------------------------------------------------------------------------------------------------
// Zustand: Antworten, Ergebnisse, Ereignisse
// ------------------------------------------------------------------------------------------------
let answers = boot.answers && typeof boot.answers === 'object' ? boot.answers : {};
let state = boot.state === undefined ? null : boot.state;
let uiCheck = !!boot.uiCheck;
const instances = new Map();     // qid -> Set({comp, host})
const lastResults = new Map();
const listeners = new Map();
function on(event, fn) {
    if (!listeners.has(event)) listeners.set(event, new Set());
    listeners.get(event).add(fn);
    return () => listeners.get(event).delete(fn);
}
function emit(event, data) { (listeners.get(event) || []).forEach(fn => { try { fn(data); } catch (e) { reportError(e); } }); }
function reportError(e) {
    const message = (e && e.message) || String(e);
    if (/ResizeObserver loop/.test(message)) return;
    post('log', {level: 'error', message});
    if (boot.preview && document.body) {
        let box = document.querySelector('.lp-js-error');
        if (!box) { box = el('div', {class: 'lp-error lp-js-error'}); document.body.prepend(box); }
        box.textContent = 'JavaScript-Fehler: ' + message;
    }
}
window.addEventListener('error', e => reportError(e.error || e));
window.addEventListener('unhandledrejection', e => reportError(e.reason));

let sendTimer = 0;
function flush() { clearTimeout(sendTimer); post('answers', {answers, state}); }
function scheduleSend() { clearTimeout(sendTimer); sendTimer = setTimeout(flush, 150); }
const isEmpty = v => v == null || v === '' || (Array.isArray(v) && !v.length) || (typeof v === 'object' && !Array.isArray(v) && !Object.values(v).some(x => x != null && x !== ''));

function clearResult(id) {
    if (!lastResults.has(id)) return;
    lastResults.delete(id);
    (instances.get(id) || []).forEach(i => i.comp.clear && i.comp.clear());
}
function setAnswer(id, value, source) {
    id = String(id);
    answers[id] = value;
    clearResult(id);
    (instances.get(id) || []).forEach(i => { if (i.comp !== source && i.comp.setValue) i.comp.setValue(value); });
    emit('answer', {id, value});
    scheduleSend();
}

let pending = [];
function check(ids) {
    return new Promise((resolve, reject) => {
        pending.push({resolve, reject});
        post('check', {ids: ids && ids.length ? ids.map(String) : null, answers});
    });
}
function applyResults(data) {
    const list = Array.isArray(data.results) ? data.results : [];
    for (const r of list) {
        lastResults.set(r.id, r);
        (instances.get(r.id) || []).forEach(i => i.comp.mark && i.comp.mark(r));
    }
    Page.lastScore = {earned: data.earned, max: data.max, fraction: data.fraction, attempt: data.attempt};
    emit('results', data);
    if (data.fraction >= 0.999 && data.max > 0 && !data.silent) celebrate();
}

// ------------------------------------------------------------------------------------------------
// Gesten: Ziehen (Maus + Touch) und Zeiger in Elementkoordinaten
// ------------------------------------------------------------------------------------------------
function dragGesture(node, h) {
    node.style.touchAction = 'none';
    node.addEventListener('pointerdown', e => {
        if (e.pointerType === 'mouse' && e.button !== 0) return;
        const sx = e.clientX, sy = e.clientY, id = e.pointerId;
        let dragging = false;
        try { node.setPointerCapture(id); } catch (err) { /* ignorieren */ }
        const move = ev => {
            if (ev.pointerId !== id) return;
            if (!dragging && Math.hypot(ev.clientX - sx, ev.clientY - sy) > (h.threshold ?? 6)) { dragging = true; h.start && h.start(ev); }
            if (dragging) { ev.preventDefault(); h.move && h.move(ev); }
        };
        const finish = cancel => ev => {
            if (ev.pointerId !== id) return;
            node.removeEventListener('pointermove', move);
            node.removeEventListener('pointerup', up);
            node.removeEventListener('pointercancel', cancelH);
            if (dragging) { node._dragged = true; setTimeout(() => { node._dragged = false; }, 0); h.end && h.end(ev, cancel); }
        };
        const up = finish(false), cancelH = finish(true);
        node.addEventListener('pointermove', move);
        node.addEventListener('pointerup', up);
        node.addEventListener('pointercancel', cancelH);
    });
}
function pointer(node, h) {
    node = typeof node === 'string' ? document.querySelector(node) : node;
    node.style.touchAction = 'none';
    const loc = e => { const r = node.getBoundingClientRect(); return {x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height, event: e}; };
    let down = false;
    node.addEventListener('pointerdown', e => { down = true; try { node.setPointerCapture(e.pointerId); } catch (err) { /* ignorieren */ } e.preventDefault(); h.down && h.down(loc(e)); });
    node.addEventListener('pointermove', e => { if (down) { e.preventDefault(); h.move && h.move(loc(e)); } else h.hover && h.hover(loc(e)); });
    const end = e => { if (down) { down = false; h.up && h.up(loc(e)); } };
    node.addEventListener('pointerup', end);
    node.addEventListener('pointercancel', end);
    return node;
}
function canvas(parent, opts = {}) {
    parent = typeof parent === 'string' ? document.querySelector(parent) : parent;
    const c = el('canvas', {class: 'lp-canvas'});
    parent.append(c);
    const ctx = c.getContext('2d');
    const api = {canvas: c, ctx, w: 0, h: 0, redraw, resize};
    function redraw() { ctx.save(); ctx.clearRect(0, 0, api.w, api.h); opts.draw && opts.draw(ctx, api.w, api.h, api); ctx.restore(); }
    function resize() {
        const w = Math.max(50, Math.floor(parent.clientWidth || c.clientWidth));
        const h = opts.height || Math.round(w * (opts.aspect || 0.6));
        const dpr = Math.min(window.devicePixelRatio || 1, 3);
        c.style.height = h + 'px';
        c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        api.w = w; api.h = h;
        redraw();
    }
    new ResizeObserver(() => { if (Math.abs(parent.clientWidth - api.w) > 1) resize(); }).observe(parent);
    resize();
    return api;
}

function celebrate() {
    if (reduceMotion() || document.querySelector('.lp-confetti')) return;
    const c = el('canvas', {class: 'lp-confetti'});
    document.body.append(c);
    const ctx = c.getContext('2d');
    c.width = innerWidth; c.height = innerHeight;
    const colors = ['#2563eb', '#7c3aed', '#16a34a', '#f59e0b', '#ef4444', '#06b6d4'];
    const parts = Array.from({length: 90}, () => ({x: innerWidth / 2, y: innerHeight * 0.7, vx: (Math.random() - 0.5) * 14, vy: -Math.random() * 14 - 4,
        s: 4 + Math.random() * 6, r: Math.random() * 6, c: colors[Math.floor(Math.random() * colors.length)]}));
    let frame = 0;
    (function step() {
        ctx.clearRect(0, 0, c.width, c.height);
        parts.forEach(p => { p.vy += 0.45; p.x += p.vx; p.y += p.vy; p.r += 0.2; ctx.fillStyle = p.c; ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r); ctx.fillRect(-p.s / 2, -p.s / 2, p.s, p.s * 0.6); ctx.restore(); });
        if (++frame < 110) requestAnimationFrame(step); else c.remove();
    })();
}

// ------------------------------------------------------------------------------------------------
// Fragekomponenten
// ------------------------------------------------------------------------------------------------
const COMPONENTS = {};
const STATE_LABEL = {correct: '✔ Richtig', wrong: '✘ Falsch', partial: '◐ Teilweise richtig', empty: '… Noch nicht beantwortet'};

function frame(host, q, extra) {
    host.classList.add('lp-q', 'lp-type-' + q.type);
    if (extra) host.classList.add(extra);
    if (!active) host.classList.add('lp-readonly');
    host.dataset.q = q.id;
    const prompt = el('div', {class: 'lp-prompt', id: uid()});
    if (q.promptHtml) prompt.innerHTML = t(q.promptHtml); else setText(prompt, q.prompt || '');
    const body = el('div', {class: 'lp-body'});
    const fb = el('div', {class: 'lp-feedback', 'aria-live': 'polite'});
    host.replaceChildren(...(q.prompt || q.promptHtml ? [prompt] : []), body, fb);
    return {prompt, body, fb, host, q};
}
function textOf(list, id) { const f = (list || []).find((x, i) => String(x.id ?? i) === String(id)); return f ? t(f.text) : String(id); }
function formatReveal(q, rev) {
    switch (q.type) {
        case 'choice': return (rev.correct || []).map(id => textOf(q.options, id)).join(', ');
        case 'match': return Object.entries(rev).map(([i, tg]) => textOf(q.items, i) + ' → ' + (tg ? textOf(q.targets, tg) : '(nicht zuordnen)')).join('; ');
        case 'order': return rev.map(id => textOf(q.items, id)).join(' → ');
        case 'numbers': case 'gaps': return Object.entries(rev).map(([k, v]) => k + ' = ' + v).join(', ');
        case 'kmapcover': return rev.map(g => '{' + g.join(', ') + '}').join('  ');
        case 'value': return JSON.stringify(rev);
        default: return String(rev);
    }
}
function paint(fr, res) {
    const {host, fb, q} = fr;
    host.dataset.state = res.state;
    fb.replaceChildren(el('span', {class: 'lp-badge', 'data-state': res.state, text: STATE_LABEL[res.state] || res.state}));
    const d = res.detail || {};
    const note = text => fb.append(el('div', {class: 'lp-explain'}, displayText(text)));
    if (d.hint) note(d.hint === 'high' ? 'Dein Wert ist zu groß.' : 'Dein Wert ist zu klein.');
    if (d.invalid) {
        if (typeof d.invalid === 'string') note(d.invalid);
        else if (Array.isArray(d.invalid)) note('Ein Block enthält Nullen oder ist kein Rechteck aus 1, 2, 4, 8 … Feldern.');
        else note('Das ist keine gültige Zahl.');
    }
    if (d.tooLong) note('Richtig, aber nicht minimal – es geht mit weniger Variablen.');
    if (q.type === 'kmapcover' && d.ones !== undefined && !d.invalid) {
        if (d.covered < d.ones) note(`Erst ${d.covered} von ${d.ones} Einsen abgedeckt.`);
        else if (!d.optimal) note('Alle Einsen sind abgedeckt, aber nicht mit möglichst wenigen, möglichst großen Blöcken.');
    }
    if (res.explain) {
        const equation = res.explain.match(/^([\w]+\s*=\s*)(.+)$/);
        if (equation && window.LpLogic?.formula && (q.type === 'formula' || /[∧∨\u0305]/.test(equation[2]))) {
            fb.append(el('div', {class: 'lp-explain'}, equation[1], LpLogic.formula(equation[2])));
        } else note(res.explain);
    }
    if (res.reveal != null && res.reveal !== '') {
        const solution = formatReveal(q, res.reveal);
        fb.append(el('div', {class: 'lp-reveal'}, el('b', {text: 'Lösung: '}),
            q.type === 'formula' && window.LpLogic?.formula ? LpLogic.formula(solution) : displayText(solution)));
    }
}
function unpaint(fr) { delete fr.host.dataset.state; fr.fb.replaceChildren(); }

COMPONENTS.choice = (host, q, ctx) => {
    const fr = frame(host, q, q.multiple ? 'lp-multi' : '');
    const multiple = !!q.multiple, name = uid();
    const opts = (q.options || []).map((o, i) => ({id: String(o.id ?? i), text: o.text ?? ''}));
    const group = el('div', {class: 'lp-options', role: multiple ? 'group' : 'radiogroup', 'aria-labelledby': fr.prompt.id});
    const inputs = new Map(), labels = new Map();
    const read = () => { const sel = [...inputs].filter(([, i]) => i.checked).map(([id]) => id); return multiple ? sel : (sel[0] ?? null); };
    for (const o of q.shuffle ? shuffled(opts, q.id) : opts) {
        const input = el('input', {type: multiple ? 'checkbox' : 'radio', name, value: o.id, disabled: !ctx.active});
        const text = setText(el('span', {class: 'lp-opt-text'}), o.text);
        const label = el('label', {class: 'lp-opt'}, input, el('span', {class: 'lp-opt-mark'}), text);
        input.addEventListener('change', () => ctx.set(read()));
        inputs.set(o.id, input); labels.set(o.id, label); group.append(label);
    }
    fr.body.append(group);
    const reset = () => labels.forEach(l => l.classList.remove('is-wrong', 'is-correct', 'is-answer'));
    return {
        setValue(v) { const sel = new Set([].concat(v ?? []).map(String)); inputs.forEach((i, id) => { i.checked = sel.has(id); }); },
        mark(res) {
            reset(); paint(fr, res);
            const wrong = res.detail && res.detail.wrong;
            inputs.forEach((i, id) => {
                if (!i.checked) return;
                if (wrong ? wrong.includes(id) : res.state === 'wrong') labels.get(id).classList.add('is-wrong');
                else if (res.state !== 'empty' && (wrong || res.state === 'correct')) labels.get(id).classList.add('is-correct');
            });
            if (res.reveal && res.reveal.correct) res.reveal.correct.forEach(id => labels.get(id) && labels.get(id).classList.add('is-answer'));
        },
        clear() { reset(); unpaint(fr); },
    };
};

COMPONENTS.match = (host, q, ctx) => {
    const fr = frame(host, q);
    const items = (q.items || []).map((i, n) => ({id: String(i.id ?? n), text: i.text ?? ''}));
    const targets = (q.targets || []).map((i, n) => ({id: String(i.id ?? n), text: i.text ?? ''}));
    const capacity = q.capacity === 'many' ? Infinity : 1;
    const ordered = q.shuffle === false ? items : shuffled(items, q.id);
    let placed = {}, selected = null;
    const chips = new Map(), zones = new Map();
    const pool = el('div', {class: 'lp-pool', 'data-pool': ''});
    const bins = el('div', {class: 'lp-bins'});
    for (const tg of targets) {
        const zone = el('div', {class: 'lp-zone'});
        const bin = el('div', {class: 'lp-bin', 'data-target': tg.id}, setText(el('div', {class: 'lp-bin-label'}), tg.text), zone);
        zones.set(tg.id, zone); bins.append(bin);
    }
    const commit = () => ctx.set(Object.assign({}, placed));
    function layout() {
        for (const it of ordered) { const tg = placed[it.id]; (tg && zones.get(tg) ? zones.get(tg) : pool).append(chips.get(it.id)); }
        chips.forEach((chip, id) => chip.classList.toggle('is-selected', id === selected));
    }
    function place(id, target) {
        if (target && capacity !== Infinity) for (const k of Object.keys(placed)) if (placed[k] === target && k !== id) delete placed[k];
        if (target) placed[id] = target; else delete placed[id];
        selected = null; layout(); commit();
    }
    function destAt(x, y) { const n = document.elementFromPoint(x, y); return n ? n.closest('[data-target],[data-pool]') : null; }
    for (const it of ordered) {
        const chip = setText(el('button', {type: 'button', class: 'lp-chip', 'data-id': it.id, disabled: !ctx.active}), it.text);
        chips.set(it.id, chip);
        let ghost = null, hot = null;
        if (ctx.active) dragGesture(chip, {
            start(e) { ghost = chip.cloneNode(true); ghost.classList.add('lp-drag-ghost'); document.body.append(ghost); chip.classList.add('is-dragging'); },
            move(e) {
                ghost.style.left = e.clientX + 'px'; ghost.style.top = e.clientY + 'px';
                const d = destAt(e.clientX, e.clientY);
                if (hot !== d) { hot && hot.classList.remove('lp-hot'); hot = d; hot && hot.classList.add('lp-hot'); }
            },
            end(e, cancel) {
                const d = cancel ? null : destAt(e.clientX, e.clientY);
                ghost.remove(); chip.classList.remove('is-dragging'); hot && hot.classList.remove('lp-hot'); hot = null;
                if (d) place(it.id, d.dataset.target || null);
            },
        });
    }
    layout();
    fr.body.append(el('div', {class: 'lp-match'}, bins, pool));
    if (ctx.active) fr.body.addEventListener('click', e => {
        const chip = e.target.closest('.lp-chip'), dest = e.target.closest('[data-target],[data-pool]');
        if (chip && chip._dragged) return;
        if (chip) {
            const id = chip.dataset.id;
            if (selected && selected !== id) { place(selected, dest && dest.dataset.target ? dest.dataset.target : null); return; }
            selected = selected === id ? null : id; layout(); return;
        }
        if (dest && selected) place(selected, dest.dataset.target || null);
    });
    const reset = () => chips.forEach(c => c.classList.remove('is-correct', 'is-wrong'));
    return {
        setValue(v) { placed = {}; for (const [k, val] of Object.entries(v && typeof v === 'object' ? v : {})) if (chips.has(k) && zones.has(String(val))) placed[k] = String(val); layout(); },
        mark(res) {
            reset(); paint(fr, res);
            const detail = res.detail && res.detail.items;
            chips.forEach((chip, id) => {
                if (!placed[id]) return;
                const ok = detail ? detail[id] : (res.state === 'correct' ? true : res.state === 'wrong' ? false : undefined);
                if (ok === true) chip.classList.add('is-correct'); else if (ok === false) chip.classList.add('is-wrong');
            });
        },
        clear() { reset(); unpaint(fr); },
    };
};

COMPONENTS.order = (host, q, ctx) => {
    const fr = frame(host, q);
    const items = (q.items || []).map((i, n) => ({id: String(i.id ?? n), text: i.text ?? ''}));
    let order = shuffled(items, q.id).map(i => i.id);
    const list = el('ol', {class: 'lp-order'});
    const rows = new Map();
    const commit = () => ctx.set(order.slice());
    function render() {
        order.forEach((id, i) => {
            const r = rows.get(id);
            list.append(r);
            r.querySelector('[data-up]').disabled = i === 0;
            r.querySelector('[data-down]').disabled = i === order.length - 1;
        });
    }
    function move(id, delta) {
        const i = order.indexOf(id), j = i + delta;
        if (j < 0 || j >= order.length) return;
        [order[i], order[j]] = [order[j], order[i]];
        render(); commit();
    }
    for (const it of items) {
        const handle = el('span', {class: 'lp-handle', 'aria-hidden': 'true', text: '⠿'});
        const row = el('li', {class: 'lp-row-item', 'data-id': it.id}, handle, setText(el('span', {class: 'lp-row-text'}), it.text),
            ctx.active && el('button', {type: 'button', class: 'lp-move', 'data-up': '', 'aria-label': 'nach oben', text: '▲', onclick: () => move(it.id, -1)}),
            ctx.active && el('button', {type: 'button', class: 'lp-move', 'data-down': '', 'aria-label': 'nach unten', text: '▼', onclick: () => move(it.id, 1)}));
        if (!ctx.active) { handle.remove(); }
        rows.set(it.id, row);
        let rects = [], from = 0, h = 0;
        if (ctx.active) dragGesture(handle, {
            start() { rects = order.map(id => rows.get(id).getBoundingClientRect()); from = order.indexOf(it.id); h = rects[from].height + 8; row.classList.add('is-dragging'); },
            move(e) {
                const dy = e.clientY - (rects[from].top + rects[from].height / 2);
                row.style.transform = `translateY(${dy}px)`;
                let to = from;
                rects.forEach((r, i) => { if (e.clientY > r.top + r.height / 2 && i > from) to = Math.max(to, i); if (e.clientY < r.top + r.height / 2 && i < from) to = Math.min(to, i); });
                order.forEach((id, i) => { if (id === it.id) return; rows.get(id).style.transform = (from < to && i > from && i <= to) ? `translateY(${-h}px)` : (from > to && i < from && i >= to) ? `translateY(${h}px)` : ''; });
                row._to = to;
            },
            end(e, cancel) {
                row.classList.remove('is-dragging'); rows.forEach(r => { r.style.transform = ''; });
                const to = cancel ? from : (row._to ?? from);
                if (to !== from) { order.splice(from, 1); order.splice(to, 0, it.id); commit(); }
                render();
            },
        });
    }
    render();
    fr.body.append(list);
    if (ctx.active && ctx.get() == null) commit();
    const reset = () => rows.forEach(r => r.classList.remove('is-correct', 'is-wrong'));
    return {
        setValue(v) { if (Array.isArray(v) && v.length === items.length && v.every(id => rows.has(String(id)))) { order = v.map(String); render(); } },
        mark(res) {
            reset(); paint(fr, res);
            const pos = res.detail && res.detail.positions;
            order.forEach((id, i) => { const ok = pos ? pos[i] : (res.state === 'correct' ? true : undefined); if (ok === true) rows.get(id).classList.add('is-correct'); else if (ok === false) rows.get(id).classList.add('is-wrong'); });
        },
        clear() { reset(); unpaint(fr); },
    };
};

function inputOf(q, ctx, extra) {
    const multi = !!q.multiline;
    const input = el(multi ? 'textarea' : 'input', Object.assign({
        class: 'lp-input' + (q.mono ? ' mono' : ''), type: multi ? null : 'text', placeholder: t(q.placeholder || ''), maxlength: q.maxLength || 2000,
        autocomplete: 'off', autocapitalize: 'off', autocorrect: 'off', spellcheck: 'false', disabled: !ctx.active, 'aria-label': t(q.prompt || q.id),
    }, extra));
    if (protect.noPaste) input.addEventListener('paste', e => { e.preventDefault(); post('meta', {k: 'paste'}); toast('Einfügen ist bei dieser Aufgabe nicht erlaubt.'); });
    return input;
}
function simpleMark(fr, input) {
    return {
        mark(res) { paint(fr, res); input.dataset.state = res.state; },
        clear() { unpaint(fr); delete input.dataset.state; },
    };
}
COMPONENTS.text = (host, q, ctx) => {
    const fr = frame(host, q);
    const input = inputOf(q, ctx);
    input.addEventListener('input', () => ctx.set(input.value));
    fr.body.append(input);
    return Object.assign({setValue(v) { input.value = v == null ? '' : String(v); }}, simpleMark(fr, input));
};

COMPONENTS.number = (host, q, ctx) => {
    const fr = frame(host, q);
    if (q.ui === 'none') return {mark(res) { paint(fr, res); }, clear() { unpaint(fr); }};   // eigene Oberfläche über Page.setAnswer
    const unit = q.unit ? el('span', {class: 'lp-unit', text: t(q.unit)}) : null;
    if (q.ui === 'slider') {
        const min = q.min ?? 0, max = q.max ?? 100, step = q.step ?? 1;
        const range = el('input', {type: 'range', class: 'lp-range', min, max, step, disabled: !ctx.active, 'aria-label': t(q.prompt || q.id)});
        const out = el('span', {class: 'lp-range-out', text: '–'});
        range.addEventListener('input', () => { out.textContent = range.value + (q.unit ? ' ' + t(q.unit) : ''); ctx.set(range.value); });
        fr.body.append(el('div', {class: 'lp-row'}, range, out));
        return Object.assign({setValue(v) { if (v == null || v === '') { out.textContent = '–'; return; } range.value = v; out.textContent = v + (q.unit ? ' ' + t(q.unit) : ''); }}, simpleMark(fr, range));
    }
    const input = inputOf(Object.assign({}, q, {multiline: false}), ctx, {inputmode: q.base && q.base !== 10 ? 'text' : 'decimal'});
    input.addEventListener('input', () => ctx.set(input.value));
    fr.body.append(el('div', {class: 'lp-row'}, input, unit));
    return Object.assign({setValue(v) { input.value = v == null ? '' : String(v); }}, simpleMark(fr, input));
};

COMPONENTS.numbers = (host, q, ctx) => {
    const fr = frame(host, q);
    const fields = q.fields || [], current = {}, inputs = new Map();
    const wrap = el('div', {class: 'lp-fields'});
    for (const f of fields) {
        const input = inputOf(Object.assign({}, q, {multiline: false, prompt: f.label || f.key}), ctx, {inputmode: 'decimal'});
        input.addEventListener('input', () => { current[f.key] = input.value; ctx.set(Object.assign({}, current)); });
        inputs.set(String(f.key), input);
        wrap.append(el('label', {class: 'lp-field'}, setText(el('span'), (f.label || f.key) + (f.unit ? ' [' + f.unit + ']' : '')), input));
    }
    fr.body.append(wrap);
    return {
        setValue(v) { Object.keys(current).forEach(k => delete current[k]); if (v && typeof v === 'object') Object.assign(current, v); inputs.forEach((i, k) => { i.value = current[k] ?? ''; }); },
        mark(res) { paint(fr, res); const keys = res.detail && res.detail.keys; inputs.forEach((i, k) => { i.dataset.state = keys ? (keys[k] ? 'correct' : 'wrong') : res.state; }); },
        clear() { unpaint(fr); inputs.forEach(i => delete i.dataset.state); },
    };
};

COMPONENTS.gaps = (host, q, ctx) => {
    const fr = frame(host, q);
    const current = {}, inputs = new Map();
    const box = el('div', {class: 'lp-gaps'});
    String(q.text || '').split(/(\[\[\w+\]\])/).forEach(part => {
        const m = /^\[\[(\w+)\]\]$/.exec(part);
        if (!m) { box.append(document.createTextNode(t(part))); return; }
        const id = m[1], def = (q.gaps && q.gaps[id]) || {};
        const input = Array.isArray(def.options)
            ? el('select', {class: 'lp-input lp-gap', disabled: !ctx.active, 'aria-label': id}, el('option', {value: '', text: '…'}), def.options.map(o => el('option', {value: o, text: t(o)})))
            : el('input', {class: 'lp-input lp-gap', type: 'text', size: def.size || 8, autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', disabled: !ctx.active, 'aria-label': id});
        if (protect.noPaste) input.addEventListener('paste', e => { e.preventDefault(); post('meta', {k: 'paste'}); });
        input.addEventListener('input', () => { current[id] = input.value; ctx.set(Object.assign({}, current)); });
        inputs.set(id, input); box.append(input);
    });
    fr.body.append(box);
    return {
        setValue(v) { Object.keys(current).forEach(k => delete current[k]); if (v && typeof v === 'object') Object.assign(current, v); inputs.forEach((i, k) => { i.value = current[k] ?? ''; }); },
        mark(res) { paint(fr, res); const gaps = res.detail && res.detail.gaps; inputs.forEach((i, k) => { i.dataset.state = gaps ? (gaps[k] ? 'correct' : 'wrong') : res.state; }); },
        clear() { unpaint(fr); inputs.forEach(i => delete i.dataset.state); },
    };
};

// Typ 'value' und 'kmapcover': eigene Oberfläche per Page-API (Page.setAnswer), die Komponente zeigt nur Aufgabe und Rückmeldung
COMPONENTS.value = (host, q, ctx) => {
    const fr = frame(host, q);
    return {mark(res) { paint(fr, res); }, clear() { unpaint(fr); }};
};
COMPONENTS.kmapcover = COMPONENTS.value;
// Typ 'formula': Eingabe einer logischen Formel; der Server vergleicht die Wahrheitstabellen
COMPONENTS.formula = (host, q, ctx) => {
    const fr = frame(host, q);
    const input = inputOf(Object.assign({}, q, {multiline: false, mono: false, placeholder: q.placeholder || 'Formel eingeben …'}), ctx);
    const ink = el('div', {class: 'lp-formula-ink', 'aria-hidden': 'true'});
    const field = el('div', {class: 'lp-formula-field'}, input, ink);
    input.addEventListener('scroll', () => { ink.scrollLeft = input.scrollLeft; });
    const preview = el('div', {class: 'lp-formula-preview', 'aria-label': 'Formelvorschau'});
    const formatted = value => window.LpLogic?.formula ? LpLogic.pretty(value) : value;
    function update() {
        // Die Eingabe behält Cursor und Auswahl, die Deckschicht folgt dem horizontalen Scrollen.
        ink.replaceChildren();
        field.style.removeProperty('--lp-bar-space');
        if (window.LpLogic?.overlinedText && input.value.includes('\u0305')) {
            const text = LpLogic.overlinedText(input.value);
            const levels = Number(text.dataset.levels);
            if (levels > 1) field.style.setProperty('--lp-bar-space', (levels - 1) * .2 + 'em');
            ink.append(text);
            ink.scrollLeft = input.scrollLeft;
        }
        input.classList.toggle('lp-drawn', ink.hasChildNodes());
        preview.replaceChildren();
        if (input.value.trim() && window.LpLogic?.formula) preview.append(LpLogic.formula(input.value));
    }
    input.addEventListener('input', () => { update(); ctx.set(input.value); });
    input.addEventListener('change', () => {
        const text = formatted(input.value);
        if (text !== input.value && text.length <= input.maxLength) {
            input.value = text;
            update();
            ctx.set(text);
        }
    });
    fr.body.append(field);
    if (ctx.active) {
        const tools = el('div', {class: 'lp-row lp-formula-tools', role: 'group', 'aria-label': 'Formelzeichen'});
        function insert(symbol) {
            input.focus();
            const {value, selectionStart: start, selectionEnd: end} = input;
            let from = start, to = end, replacement = symbol;
            if (symbol === 'A̅') {
                if (start === end) {
                    const last = value.slice(0, end).match(/[\w\u0305]+\s*$/);
                    if (!last) { toast('Markiere zuerst eine Variable oder einen Ausdruck.'); return; }
                    from -= last[0].length;
                    to = from + last[0].trimEnd().length;
                }
                let part = formatted(value.slice(from, to).trim());
                if (!part) return;
                if (/^(?:[^\u0305]\u0305+)+$/.test(part)) {
                    replacement = part.replace(/([^\u0305])\u0305/g, '$1');
                } else {
                    if (!/^[\w\u0305]+$/.test(part)) part = '(' + part + ')';
                    replacement = part.replace(/[^\u0305]/g, '$&\u0305');
                }
            }
            if (value.length - (to - from) + replacement.length > input.maxLength) { toast('Formel zu lang.'); return; }
            input.setRangeText(replacement, from, to, 'end');
            input.dispatchEvent(new Event('input', {bubbles: true}));
        }
        for (const [symbol, label] of [[' ∧ ', 'UND'], [' ∨ ', 'ODER'], ['A̅', 'Überstrich'], ['(', 'Klammer auf'], [')', 'Klammer zu']]) {
            tools.append(el('button', {type: 'button', class: 'lp-btn secondary', 'aria-label': label, title: label,
                onmousedown: e => e.preventDefault(), onclick: () => insert(symbol)}, displayText(symbol.trim())));
        }
        fr.body.append(tools, el('small', {class: 'lp-unit'}, displayText('∧ für UND, ∨ für ODER. Mit A̅ setzt oder entfernst du den Überstrich über der letzten Variablen oder der Auswahl.')));
    }
    fr.body.append(preview);
    return Object.assign({setValue(v) {
        input.value = v == null ? '' : formatted(String(v));
        update();
    }}, simpleMark(fr, input));
};

function mountQuestion(host, id) {
    id = String(id);
    const q = qMap.get(id);
    if (!q) { host.replaceChildren(el('div', {class: 'lp-error', text: 'Unbekannte Frage: ' + id})); return null; }
    let comp = null;
    const ctx = {q, active, get: () => answers[id], set: v => { if (active) setAnswer(id, v, comp); }};
    comp = (COMPONENTS[q.type] || COMPONENTS.value)(host, q, ctx);
    if (!instances.has(id)) instances.set(id, new Set());
    instances.get(id).add({comp, host});
    if (answers[id] !== undefined && comp.setValue) comp.setValue(answers[id]);
    if (lastResults.has(id) && comp.mark) comp.mark(lastResults.get(id));
    return comp;
}

// ------------------------------------------------------------------------------------------------
// Elemente für das Seiten-HTML
// ------------------------------------------------------------------------------------------------
const define = (name, cls) => { if (!customElements.get(name)) customElements.define(name, cls); };
define('lp-question', class extends HTMLElement {
    connectedCallback() { if (this._lp) return; this._lp = true; mountQuestion(this, this.getAttribute('q')); }
});
define('lp-check', class extends HTMLElement {
    connectedCallback() {
        if (this._lp) return; this._lp = true;
        const ids = (this.getAttribute('ids') || this.getAttribute('q') || '').split(/[,\s]+/).filter(Boolean);
        const button = el('button', {type: 'button', text: this.getAttribute('label') || 'Prüfen'});
        const info = el('small');
        this.replaceChildren(button, info);
        const maxChecks = Number((cfg.feedback || {}).maxChecks || 0);
        const refresh = () => { this.hidden = !uiCheck || !active; };
        refresh(); on('ui', refresh);
        button.addEventListener('click', async () => {
            button.disabled = true; info.textContent = '';
            try {
                const data = await check(ids);
                info.textContent = maxChecks ? `Prüfung ${data.attempt} von ${maxChecks}` : '';
            } catch (e) { info.textContent = e.message || 'Prüfen nicht möglich'; toast(info.textContent); }
            button.disabled = false;
        });
    }
});
define('lp-score', class extends HTMLElement {
    connectedCallback() {
        if (this._lp) return; this._lp = true;
        on('results', d => {
            this.textContent = (this.getAttribute('format') === 'percent') ? Math.round(d.fraction * 100) + ' %' : `${fmt(d.earned)} von ${fmt(d.max)} Punkten`;
            this.dataset.all = d.fraction >= 0.999 ? '1' : '0';
        });
    }
});
define('lp-progress', class extends HTMLElement {
    connectedCallback() {
        if (this._lp) return; this._lp = true;
        const bar = el('i'); this.append(bar);
        const update = () => { const n = questions.filter(q => !isEmpty(answers[q.id])).length; bar.style.width = (questions.length ? 100 * n / questions.length : 0) + '%'; this.setAttribute('aria-valuenow', n); };
        this.setAttribute('role', 'progressbar'); this.setAttribute('aria-valuemax', questions.length);
        on('answer', update); update();
    }
});
define('lp-var', class extends HTMLElement {
    connectedCallback() {
        const name = this.getAttribute('name');
        this.textContent = name in vars && vars[name] != null ? fmt(vars[name]) + (this.hasAttribute('unit') && units[name] ? ' ' + units[name] : '') : '{{' + name + '}}';
    }
});

// ------------------------------------------------------------------------------------------------
// Umgebung (Design) und Schutz
// ------------------------------------------------------------------------------------------------
const theme = {dark: false, colors: {}};
function applyEnv(env) {
    env = env || {};
    theme.dark = !!env.dark; theme.colors = env.colors || {};
    root.toggleAttribute('data-dark', theme.dark);
    if (env.colors && env.colors.primary && cfg.view && cfg.view.useLettoColors) root.style.setProperty('--lp-primary', env.colors.primary);
    if (env.uiCheck !== undefined) { uiCheck = !!env.uiCheck; emit('ui', uiCheck); }
    emit('theme', theme);
}
applyEnv(boot.env);
if (protect.noCopy) root.setAttribute('data-noselect', '');
if (protect.noPrint) root.setAttribute('data-noprint', '');
if (protect.noContextMenu) document.addEventListener('contextmenu', e => { e.preventDefault(); post('meta', {k: 'ctx'}); });
const inField = e => e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
if (protect.noCopy) {
    ['copy', 'cut', 'dragstart'].forEach(ev => document.addEventListener(ev, e => { if (ev !== 'dragstart' && inField(e)) return; e.preventDefault(); post('meta', {k: 'copy'}); }));
}
document.addEventListener('paste', () => post('meta', {k: 'paste'}));
document.addEventListener('keydown', e => {
    const key = String(e.key || '');
    if (key === 'PrintScreen' || (key.toLowerCase() === 's' && e.shiftKey && e.metaKey)) post('meta', {k: 'pr'});
});
window.addEventListener('pagehide', flush);

// ------------------------------------------------------------------------------------------------
// Öffentliche API
// ------------------------------------------------------------------------------------------------
const Page = window.Page = {
    config: cfg, questions, vars, units, seed: boot.seed || 0, active, theme, lastScore: null,
    el, t, toast, canvas, pointer, celebrate,
    rand: key => rng(key || 'rand'), shuffle: (arr, key) => shuffled(arr, key || 'shuffle'),
    on, check, mount: (target, id) => mountQuestion(typeof target === 'string' ? document.querySelector(target) : target, id),
    getAnswer: id => answers[String(id)],
    answers: () => JSON.parse(JSON.stringify(answers)),
    setAnswer: (id, value) => setAnswer(id, value),
    get state() { return state; },
    saveState(value) { state = value; scheduleSend(); },
    isEmpty,
};

window.addEventListener('message', e => {
    if (e.source !== parent) return;
    const d = e.data;
    if (!d || d.lp !== 1) return;
    if (d.t === 'results') {
        const waiting = pending; pending = [];
        if (d.error) { waiting.forEach(p => p.reject(new Error(d.error))); return; }
        applyResults(d); waiting.forEach(p => p.resolve(d));
    } else if (d.t === 'env') applyEnv(d.env);
});

// ------------------------------------------------------------------------------------------------
// Start
// ------------------------------------------------------------------------------------------------
function defaultLayout() {
    const children = [];
    if (cfg.title) children.push(el('header', {}, el('h1', {text: t(cfg.title)})));
    children.push(el('lp-progress'));
    children.push(el('div', {class: 'lp-list'}, questions.map(q => el('lp-question', {q: q.id}))));
    children.push(el('div', {class: 'lp-footer'}, el('lp-check'), el('lp-score')));
    return el('main', {class: 'lp-page'}, children);
}
function substituteDom() {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
        acceptNode: n => n.nodeType === 1 ? (/^(SCRIPT|STYLE|TEXTAREA|LP-QUESTION)$/.test(n.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP) : NodeFilter.FILTER_ACCEPT,
    });
    const texts = [];
    for (let n = walker.nextNode(); n; n = walker.nextNode()) if (/\{\{|\u0305/.test(n.nodeValue)) texts.push(n);
    texts.forEach(n => {
        const text = t(n.nodeValue);
        if (text.includes('\u0305') && n.parentElement instanceof HTMLElement && !n.parentElement.closest('select')) n.replaceWith(displayText(text));
        else n.nodeValue = text;
    });
    document.querySelectorAll('[title],[alt],[placeholder],[aria-label]').forEach(n => ['title', 'alt', 'placeholder', 'aria-label'].forEach(a => { if (n.hasAttribute(a)) n.setAttribute(a, t(n.getAttribute(a))); }));
}
function start() {
    if (boot.error) { document.body.replaceChildren(el('div', {class: 'lp-error', text: boot.error})); post('ready'); return; }
    if (!document.body.children.length || !(cfg.page && String(cfg.page.html || '').trim())) document.body.replaceChildren(defaultLayout());
    substituteDom();
    new ResizeObserver(() => post('height', {h: Math.ceil(document.body.getBoundingClientRect().height)})).observe(document.body);
    post('ready');
    emit('ready');
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
