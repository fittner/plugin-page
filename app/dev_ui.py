"""Standalone-Vorschau ohne LeTTo (nur mit PLUGIN_DEV_UI=true): Schüleransicht und Konfigurationsdialog."""

import json
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from app import settings as S


def _json_for_script(data) -> str:
    return json.dumps(data).replace("<", "\\u003c")


def install_dev_ui(app: FastAPI, service_path: str) -> None:
    prefix = f"{service_path}/dev"
    static = f"{service_path}/static"

    @app.get(f"{prefix}/runtime.js", response_class=PlainTextResponse, include_in_schema=False)
    def runtime_js():
        from app.main import runtime_bundle_js
        return PlainTextResponse(runtime_bundle_js(), media_type="application/javascript")

    def head(title: str) -> str:
        return (f'<!doctype html><html lang="de"><head><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<title>{title}</title><style>body{{font-family:system-ui,sans-serif;margin:0;padding:8px}}'
                f'body.dark{{background:#1b1d23;color:#eee}}pre{{white-space:pre-wrap;word-break:break-all;'
                f'font-size:12px;max-height:12em;overflow:auto;background:#8881;padding:6px}}'
                f'.dev-bar{{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px;font-size:13px}}</style>'
                f'<script src="{prefix}/runtime.js"></script></head>')

    mock_env = """
    const q = new URLSearchParams(location.search);
    const theme = q.get('theme') || 'default';
    window.LeTTo = {theme, dunkel: theme.includes('dark'), kontrast: theme.includes('contrast'),
        farben: {text: theme.includes('dark') ? '#f0f0f0' : '#222', hintergrund: theme.includes('dark') ? '#1b1d23' : '#fff',
                 primary: '#0b6bcb', rahmen: '#8886'},
        pruefen: q.get('pruefen') === null ? true : q.get('pruefen') === '1', pruefenButtons: ['check'], modus: q.get('modus') || 'bp'};
    if (window.LeTTo.dunkel) document.body.classList.add('dark');
    """

    @app.get(f"{prefix}/student", response_class=HTMLResponse, include_in_schema=False)
    def student(request: Request, example: Optional[str] = None, active: int = 1):
        from app.main import build_plugin_dto, load_examples
        from app.dto import PluginQuestionDto
        examples = load_examples()
        chosen = next((e for e in examples if e["file"] == example), examples[0] if examples else None)
        config = json.dumps(chosen["config"]) if chosen else ""
        question = PluginQuestionDto(id=1, dsNr=int(request.query_params.get("ds", "1")))
        dto = build_plugin_dto(config, "dev", 0, question)
        options = "".join(f'<option value="{e["file"]}"{" selected" if chosen and e["file"] == chosen["file"] else ""}>'
                          f'{e["name"]}</option>' for e in examples)
        return (head("Page-Plugin: Schüleransicht") + f"""<body>
<div class="dev-bar"><b>Dev: Schüleransicht</b>
 <select onchange="location.href='?example='+this.value">{options}</select>
 <a href="?example={chosen['file'] if chosen else ''}&theme=dark">dunkel</a>
 <a href="?example={chosen['file'] if chosen else ''}&modus=test&pruefen=0">Test ohne Prüfen</a>
 <a href="?example={chosen['file'] if chosen else ''}&active=0">nur Ansicht</a></div>
<input type="hidden" class="{dto.tagName}_inp" value="">
<div id="{dto.tagName}_div"></div>
<h4>Antwort-Feld (wird von LeTTo abgeholt)</h4><pre id="devanswer"></pre>
<button id="devscore">Auswerten (/open/score)</button><pre id="devscoreout"></pre>
<script>{mock_env}</script>
<script src="{static}/PageScript.js"></script>
<script>
const dto = {_json_for_script(dto.model_dump())};
const config = {_json_for_script(config)};
initPluginPage(JSON.stringify(dto), {'true' if active else 'false'});
const field = document.getElementsByClassName(dto.tagName + '_inp')[0];
setInterval(() => document.getElementById('devanswer').textContent = field.value, 500);
document.getElementById('devscore').onclick = async () => {{
  const r = await fetch('{service_path}/open/score', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
     body: JSON.stringify({{typ: 'Page', name: 'dev', config, antwort: field.value, grade: 1}})}});
  document.getElementById('devscoreout').textContent = JSON.stringify(await r.json(), null, 1);
}};
</script></body></html>""")

    @app.get(f"{prefix}/config", response_class=HTMLResponse, include_in_schema=False)
    def config_dialog():
        dto = {"tagName": "dev", "serviceBase": service_path, "params": {"serviceBase": service_path}}
        return (head("Page-Plugin: Konfiguration") + f"""<body>
<div class="dev-bar"><b>Dev: Konfigurationsdialog</b> <a href="?theme=dark">dunkel</a></div>
<input type="hidden" class="configform_config" value="">
<div id="configform_div"></div>
<h4>Konfigurationsfeld (wird von LeTTo gespeichert)</h4><pre id="devconfig"></pre>
<script>{mock_env}</script>
<script src="{static}/PageScript.js"></script><script src="{static}/PageConfigScript.js"></script>
<script>
configPluginPage(JSON.stringify({_json_for_script(dto)}));
const field = document.querySelector('.configform_config');
setInterval(() => document.getElementById('devconfig').textContent = field.value, 700);
</script></body></html>""")
