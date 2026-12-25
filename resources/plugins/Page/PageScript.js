/* LeTTo Plugin "Page" - Host-Skript (läuft in der LeTTo-Seite).
 * Rendert die Lernseite in einem isolierten iframe (sandbox ohne same-origin), verbindet sie mit dem
 * Antwort-Feld von LeTTo, lässt Antworten serverseitig prüfen und setzt die Schutzmaßnahmen um.
 * Funktioniert ohne jQuery.
 */
(function () {
'use strict';

const LIBS = {
    matter: {file: 'matter.min.js', name: 'Matter.js (2D-Physik)'},
    chart: {file: 'chart.umd.js', name: 'Chart.js (Diagramme)'},
    three: {module: 'three.module.min.js', name: 'three.js (3D, nur mit page.module = true)'},
    logic: {file: 'lp-logic.js', name: 'Logik-Bausteine (IEC-Symbole, Wahrheitstabellen, KV-Diagramm, Schaltungen, MUX)'},
};
const SECRET_KEYS = ['solution', 'explain', 'hints'];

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

/** Umgebung der LeTTo-App (Design, Prüfen-Buttons); Standardwerte außerhalb von LeTTo. */
function lettoEnv() {
    const std = {theme: 'default', dunkel: false, kontrast: false, farben: {}, pruefen: null, pruefenButtons: [], modus: ''};
    try { if (window.LeTTo && typeof window.LeTTo === 'object') return Object.assign({}, std, window.LeTTo); } catch (e) { /* Standard */ }
    return std;
}
function wantsCheck(boot, env) {
    const fb = (boot.config || {}).feedback || {};
    if (!boot.canCheck || fb.mode === 'off') return false;
    return !(fb.mode === 'auto' && env.modus === 'test' && env.pruefen === false);
}
function isDark(cfg, env) {
    const mode = (cfg.view || {}).theme || 'auto';
    return mode === 'dark' || (mode === 'auto' && env.dunkel === true);
}
function stripSecrets(config) {
    const copy = JSON.parse(JSON.stringify(config || {}));
    delete copy.derive;
    (copy.questions || []).forEach(q => SECRET_KEYS.forEach(k => delete q[k]));
    return copy;
}

const HOST_CSS = `
.lp-host{position:relative;width:100%;margin:0 0 12px}
.lp-box{position:relative;width:100%;overflow:hidden;border-radius:14px}
.lp-box iframe{display:block;width:100%;border:0;height:320px;background:transparent;color-scheme:normal}
.lp-fs-btn{position:absolute;top:8px;right:8px;z-index:3;width:40px;height:40px;border-radius:50%;border:0;background:rgba(0,0,0,.55);color:#fff;font-size:20px;line-height:1;cursor:pointer;opacity:.7;transition:opacity .15s}
.lp-fs-btn:hover,.lp-fs-btn:focus-visible{opacity:1}
.lp-box:fullscreen{border-radius:0;background:var(--lp-fs-bg,#fff)}
.lp-box:fullscreen iframe{height:100%!important}
.lp-pseudo-fs{position:fixed!important;inset:0;z-index:2147483000;border-radius:0!important;background:var(--lp-fs-bg,#fff)}
.lp-pseudo-fs iframe{height:100%!important}
.lp-away iframe{filter:blur(24px);pointer-events:none}
.lp-overlay{position:absolute;inset:0;z-index:4;display:grid;place-items:center;text-align:center;background:rgba(0,0,0,.82);color:#fff;padding:20px;font:600 1.05rem system-ui,sans-serif}
.lp-overlay button{margin-top:14px;min-height:46px;padding:0 26px;border-radius:999px;border:0;background:#2563eb;color:#fff;font:700 1rem system-ui,sans-serif;cursor:pointer}
.lp-watermark{position:absolute;inset:0;z-index:2;pointer-events:none}
.lp-host-error{padding:12px 16px;border-radius:12px;background:#fee2e2;color:#991b1b;font:600 .95rem system-ui,sans-serif;white-space:pre-wrap}
@media print{.lp-host.lp-noprint{display:none!important}}
`;
function ensureHostStyle() {
    if (document.getElementById('letto-page-host-style')) return;
    document.head.append(el('style', {id: 'letto-page-host-style', text: HOST_CSS}));
}

function safeScript(code) { return String(code || '').replace(/<\/(script)/gi, '<\\/$1'); }
function safeStyle(code) { return String(code || '').replace(/<\/(style)/gi, '<\\/$1'); }

function buildSrcdoc(inner, libBase) {
    const rt = window.LettoPageRuntime || {js: '', css: ''};
    const page = (inner.config || {}).page || {};
    const libs = (Array.isArray(page.libs) ? page.libs : []).filter(k => LIBS[k]);
    const bootJson = JSON.stringify(inner).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
    const wantsLogic = (inner.config?.questions || []).some(q => q.type === 'formula') || /\bLpLogic\b/.test(page.js) || bootJson.includes('\u0305');
    if (!libs.includes('logic') && wantsLogic) libs.push('logic');
    const mods = libs.filter(k => LIBS[k].module);
    let head = '';
    if (mods.length) head += '<script type="importmap">' + JSON.stringify({imports: Object.fromEntries(mods.map(k => [k, libBase + LIBS[k].module]))}) + '<\/script>';
    for (const k of libs) {
        if (k === 'logic' && rt.logic) head += `<script>${safeScript(rt.logic)}<\/script>`;
        else if (LIBS[k].file) head += `<script src="${libBase + LIBS[k].file}${k === 'logic' ? '?v=2' : ''}"><\/script>`;
    }
    const userJs = String(page.js || '').trim() ? `<script${page.module ? ' type="module"' : ''}>\n${safeScript(page.js)}\n<\/script>` : '';
    return '<!doctype html><html lang="de"><head><meta charset="utf-8">' +
        '<meta name="viewport" content="width=device-width, initial-scale=1">' +
        `<style>${safeStyle(rt.css)}</style>` +
        `<script type="application/json" id="lp-boot">${bootJson}<\/script>` +
        `<script>${safeScript(rt.js)}<\/script>` +
        head + String(page.head || '') +
        `<style>${safeStyle(page.css)}</style></head>` +
        `<body>${String(page.html || '')}${userJs}</body></html>`;
}

function absoluteBase(serviceBase) {
    const base = String(serviceBase || '/pluginpage').replace(/\/$/, '');
    return /^https?:/i.test(base) ? base : location.origin + base;
}

async function serverCheck(boot, ids, answers) {
    const base = String(boot.serviceBase || '/pluginpage').replace(/\/$/, '');
    let response;
    try {
        const request = {method: 'POST', credentials: 'include', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ticket: boot.ticket, answers: answers || {}, ids})};
        const api = base.endsWith('/api/open') ? base : base + '/api/open';
        response = await fetch(api + '/check', request);
        if (response.status === 404) response = await fetch(base.replace(/\/api\/open$/, '') + '/check', request);
    } catch (e) { throw new Error('Keine Verbindung zum Server.'); }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail ? String(data.detail) : 'Prüfen nicht möglich (HTTP ' + response.status + ')');
    return data;
}

/**
 * Rendert eine Lernseite in container.
 * opts: active, field (Antwort-Feld), check(ids, answers, boot), onAnswer(text), onLog(msg), preview
 */
function mount(container, boot, opts) {
    opts = opts || {};
    ensureHostStyle();
    const cfg = boot.config || {};
    const view = cfg.view || {};
    const protect = cfg.protect || {};
    const active = opts.active !== false;
    const field = opts.field || null;
    const disposers = [];
    const listen = (target, type, fn, o) => { target.addEventListener(type, fn, o); disposers.push(() => target.removeEventListener(type, fn, o)); };

    container.querySelectorAll(':scope > .lp-host').forEach(n => { if (n._lpDestroy) n._lpDestroy(); n.remove(); });

    let saved = {};
    if (field && field.value) { try { const p = JSON.parse(field.value); if (p && typeof p === 'object') saved = p; } catch (e) { /* ungültig: neu beginnen */ } }
    const cur = {a: saved.a && typeof saved.a === 'object' ? saved.a : {}, s: saved.s === undefined ? null : saved.s, touched: false};
    const meta = Object.assign({t: 0, blur: 0, paste: 0, copy: 0, fs: 0, pr: 0, ctx: 0, dev: ''}, saved.m);
    meta.dev = matchMedia('(pointer: coarse)').matches ? 'm' : 'd';

    const host = el('div', {class: 'lp-host' + (protect.noPrint ? ' lp-noprint' : ''), 'data-tag': boot.tag || ''});
    const box = el('div', {class: 'lp-box'});
    if (view.background) box.style.background = view.background;
    const iframe = el('iframe', {title: cfg.title || 'Lernseite', sandbox: 'allow-scripts allow-forms allow-pointer-lock', allow: 'fullscreen', loading: 'eager'});
    box.append(iframe);
    host.append(box);
    container.append(host);

    // -- Umgebung / Design
    let env = lettoEnv();
    const envPayload = () => ({dark: isDark(cfg, env), colors: env.farben || {}, uiCheck: wantsCheck(boot, env)});
    const send = msg => { try { iframe.contentWindow.postMessage(Object.assign({lp: 1}, msg), '*'); } catch (e) { /* iframe weg */ } };
    function applyEnv() {
        env = lettoEnv();
        const payload = envPayload();
        box.style.setProperty('--lp-fs-bg', payload.dark ? '#14161b' : '#ffffff');
        send({t: 'env', env: payload});
    }
    listen(window, 'letto-umgebung', applyEnv);

    // -- Antwort schreiben
    function write() {
        if (!active) return;
        const text = JSON.stringify({v: 1, a: cur.a, s: cur.s, m: meta});
        if (field && field.isConnected) field.value = text;
        if (opts.onAnswer) opts.onAnswer(text, {answers: cur.a, state: cur.s, meta});
    }
    let dirty = false;
    const bump = key => { if (key in meta) meta[key]++; dirty = true; if (cur.touched) write(); };
    const timer = setInterval(() => {
        if (document.hasFocus() && !document.hidden) { meta.t++; dirty = true; }
        if (dirty && cur.touched && meta.t % 10 === 0) { dirty = false; write(); }
    }, 1000);
    disposers.push(() => clearInterval(timer));

    // -- Höhe / Vollbild
    let lastContentHeight = 0, fullscreen = false;
    function applyHeight(h) {
        if (typeof h === 'number') lastContentHeight = h;
        if (fullscreen) { iframe.style.height = ''; return; }
        const min = Number(view.minHeight || 0), max = Number(view.maxHeight || 0), mode = view.height ?? 'auto';
        let px;
        if (mode === 'auto') px = Math.max(min, lastContentHeight);
        else if (mode === 'viewport') px = Math.max(min, Math.round(innerHeight * 0.9));
        else if (/^\d+(\.\d+)?$/.test(String(mode))) px = Number(mode);
        else { iframe.style.height = String(mode); return; }
        if (max && px > max) px = max;
        iframe.style.height = px + 'px';
    }
    applyHeight(0);
    listen(window, 'resize', () => applyHeight());
    function inFullscreen() { return document.fullscreenElement === box || box.classList.contains('lp-pseudo-fs'); }
    function toggleFullscreen() {
        if (inFullscreen()) {
            if (document.fullscreenElement === box) document.exitFullscreen(); else { box.classList.remove('lp-pseudo-fs'); onFsChange(); }
        } else if (box.requestFullscreen) box.requestFullscreen().catch(() => { box.classList.add('lp-pseudo-fs'); onFsChange(); });
        else { box.classList.add('lp-pseudo-fs'); onFsChange(); }
    }
    let overlay = null;
    function showFsOverlay() {
        if (overlay) return;
        overlay = el('div', {class: 'lp-overlay'}, el('div', {}, el('div', {text: 'Diese Aufgabe muss im Vollbild bearbeitet werden.'}),
            el('button', {type: 'button', text: 'Vollbild starten', onclick: toggleFullscreen})));
        box.append(overlay);
    }
    function onFsChange() {
        const was = fullscreen;
        fullscreen = inFullscreen();
        applyHeight();
        if (protect.fullscreenRequired && active) {
            if (fullscreen && overlay) { overlay.remove(); overlay = null; }
            else if (!fullscreen) { if (was) bump('fs'); showFsOverlay(); }
        }
    }
    listen(document, 'fullscreenchange', onFsChange);
    if (view.fullscreenButton !== false) box.append(el('button', {type: 'button', class: 'lp-fs-btn', title: 'Vollbild', 'aria-label': 'Vollbild', text: '⛶', onclick: toggleFullscreen}));
    if (protect.fullscreenRequired && active) showFsOverlay();

    // -- Schutzmaßnahmen (nur beim Bearbeiten)
    if (active) {
        if (protect.noContextMenu) listen(host, 'contextmenu', e => { e.preventDefault(); bump('ctx'); });
        if (protect.noCopy) ['copy', 'cut', 'dragstart', 'selectstart'].forEach(ev => listen(host, ev, e => { e.preventDefault(); if (ev === 'copy' || ev === 'cut') bump('copy'); }));
        if (protect.noPrint) listen(window, 'beforeprint', () => bump('pr'));
        if (protect.clearClipboardOnPrintScreen !== false) {
            listen(document, 'keyup', e => {
                if (e.key !== 'PrintScreen') return;
                bump('pr');
                try { navigator.clipboard.writeText(' '); } catch (err) { /* keine Berechtigung */ }
            });
        }
        let away = false, awayStart = 0;
        const leave = () => { if (away) return; away = true; awayStart = Date.now(); if (protect.focusLog !== false) bump('blur'); if (protect.blurOnLeave) box.classList.add('lp-away'); };
        const back = () => { if (!away) return; away = false; box.classList.remove('lp-away'); };
        listen(document, 'visibilitychange', () => { if (document.hidden) leave(); else back(); });
        // Fokus im iframe lässt window.blur feuern, document.hasFocus() bleibt dann aber true
        listen(window, 'blur', () => setTimeout(() => { if (!document.hasFocus()) leave(); }, 0));
        listen(window, 'focus', back);
        if (protect.watermark) {
            const wm = el('div', {class: 'lp-watermark'});
            box.append(wm);
            const user = env.benutzer || env.user || env.username || '';
            const session = Math.random().toString(36).slice(2, 8).toUpperCase();
            const paintMark = () => {
                const label = [user, session, new Date().toLocaleString('de-AT')].filter(Boolean).join(' · ');
                const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="360" height="200"><text x="180" y="100" text-anchor="middle" transform="rotate(-24 180 100)" ` +
                    `font-family="sans-serif" font-size="15" font-weight="600" fill="rgba(128,128,128,0.22)">${label.replace(/[<>&"]/g, '')}</text></svg>`;
                wm.style.backgroundImage = `url("data:image/svg+xml;utf8,${encodeURIComponent(svg)}")`;
            };
            paintMark();
            const wmTimer = setInterval(paintMark, 30000);
            disposers.push(() => clearInterval(wmTimer));
        }
    }

    // -- Nachrichten vom iframe
    async function doCheck(ids, answers, silent) {
        try {
            const fn = opts.check || serverCheck;
            const data = await fn(boot, ids, answers, cfg);
            send(Object.assign({t: 'results', silent: !!silent}, data));
        } catch (error) { send({t: 'results', error: error.message || String(error)}); }
    }
    listen(window, 'message', e => {
        if (e.source !== iframe.contentWindow) return;
        const d = e.data;
        if (!d || d.lp !== 1) return;
        switch (d.t) {
            case 'ready':
                applyEnv();
                if (!active && wantsCheck(boot, env) && Object.keys(cur.a).length) doCheck(null, cur.a, true);
                break;
            case 'answers': cur.a = d.answers || {}; cur.s = d.state === undefined ? null : d.state; cur.touched = true; write(); break;
            case 'height': applyHeight(d.h); break;
            case 'meta': bump(d.k); break;
            case 'check': doCheck(d.ids, d.answers, false); break;
            case 'log': if (opts.onLog) opts.onLog(d); else if (window.console) console.warn('[Page]', d.message); break;
            default: break;
        }
    });

    // -- iframe füllen
    const {ticket, ...rest} = boot;
    const inner = Object.assign({}, rest, {answers: cur.a, state: cur.s, active, env: envPayload(), uiCheck: wantsCheck(boot, env), preview: !!opts.preview});
    iframe.srcdoc = buildSrcdoc(inner, absoluteBase(boot.serviceBase) + '/static/libs/');

    // -- Aufräumen, wenn LeTTo die Frage entfernt
    const observer = new MutationObserver(() => { if (!host.isConnected) destroy(); });
    observer.observe(document.body, {childList: true, subtree: true});
    function destroy() {
        observer.disconnect();
        disposers.splice(0).forEach(fn => fn());
        host._lpDestroy = null;
    }
    host._lpDestroy = destroy;
    return {destroy, iframe, host, box, setAnswers(a) { cur.a = a; write(); }, get answers() { return cur.a; }, get meta() { return meta; }};
}

// ------------------------------------------------------------------------------------------------
// LeTTo-Einstieg
// ------------------------------------------------------------------------------------------------
function decodeBoot(dto) {
    const raw = dto.jsonData || (dto.pluginDto && dto.pluginDto.jsonData);
    if (!raw) return {};
    try {
        return JSON.parse(new TextDecoder('utf-8').decode(Uint8Array.from(atob(raw), c => c.charCodeAt(0))));
    } catch (e) {
        try { return JSON.parse(raw); } catch (e2) { return {error: 'Plugin-Daten sind ungültig.'}; }
    }
}
function findAnswerField(container, tagName) {
    for (let scope = container; scope; scope = scope.parentElement) {
        const matches = scope.getElementsByClassName(tagName + '_inp');
        if (matches.length === 1) return matches[0];
        if (matches.length > 1) break;
    }
    return null;
}

function initPluginPage(dtoString, active) {
    const dto = JSON.parse(dtoString || '{}');
    const container = document.getElementById(dto.tagName + '_div');
    if (!container) return;
    ensureHostStyle();
    const boot = decodeBoot(dto);
    boot.tag = dto.tagName;
    boot.serviceBase = dto.pluginDto?.serviceBase || dto.serviceBase || dto.params?.serviceBase || dto.pluginDto?.params?.serviceBase || boot.serviceBase || '/pluginpage';
    if (boot.error || !boot.config) {
        container.replaceChildren(el('div', {class: 'lp-host-error', text: boot.error || 'Keine Konfiguration vorhanden.'}));
        return;
    }
    mount(container, boot, {active: !!active, field: findAnswerField(container, dto.tagName)});
}

window.LettoPageHost = {mount, stripSecrets, buildSrcdoc, LIBS, lettoEnv, serverCheck};
window.initPluginPage = initPluginPage;
})();
