"""LeTTo-Plugin 'Page': frei gestaltbare, interaktive Lernseiten mit serverseitig geprüften Eingaben."""

import asyncio
import base64
import hashlib
import html
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import settings as S
from app.dataset import extract_variables
from app.derive import DeriveError, resolve_variables
from app.dto import (
    AdminInfoDto, CalcErgebnisDto, ConfigurationMode, ImageBase64Dto, ImageInfoDto, JavascriptLibrary,
    LoadPluginRequestDto, PluginAngabeRequestDto, PluginConfigDto, PluginConfigurationInfoDto,
    PluginConfigurationInfoRequestDto, PluginConfigurationRequestDto, PluginDatasetListDto, PluginDto,
    PluginGeneralInfo, PluginGeneralInfoList, PluginQuestionDto, PluginRenderDto, PluginRenderLatexRequestDto,
    PluginRenderResultRequestDto, PluginRequestDto, PluginScoreInfoDto, PluginScoreRequestDto,
    PluginSetConfigurationDataRequestDto, PluginUpdateJavascriptRequestDto, ServiceInfoDTO,
)
from app.grading import ConfigError, grade_all, parse_config, public_config, validate_config
from app.registration import register_plugin_in_setup
from app.tickets import RateLimiter, TicketError, make_ticket, read_ticket

logging.basicConfig(level=os.getenv("PluginPageLogLevel", "INFO").upper(),
                    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
logger = logging.getLogger("plugin-page")

SP = S.SERVICEPATH
RESOURCES = Path(S.RESOURCE_DIR)
limiter = RateLimiter(per_minute=S.CHECK_RATE_PER_MINUTE)
_registration_task: Optional[asyncio.Task] = None


# --------------------------------------------------------------------------------------------
# Ressourcen
# --------------------------------------------------------------------------------------------
def read_resource_text(rel_path: str) -> str:
    try:
        return (RESOURCES / rel_path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return f"@ERROR: resource not found: {rel_path}"


def runtime_bundle_js() -> str:
    """Liefert Runtime, CSS und die dazu passenden Logik-Bausteine in einem Abruf."""
    payload = {"js": read_resource_text("plugins/Page/runtime.js"),
               "css": read_resource_text("plugins/Page/runtime.css"),
               "logic": read_resource_text("vendor/libs/lp-logic.js"),
               "version": S.CONF_VERSION}
    text = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return f"window.LettoPageRuntime = {text};\n"


def load_examples() -> list[dict]:
    result = []
    for path in sorted((RESOURCES / "examples").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            result.append({"name": data.get("title") or path.stem, "file": path.stem, "config": data})
        except (OSError, json.JSONDecodeError):
            logger.exception("Beispiel %s nicht lesbar", path)
    return result


# --------------------------------------------------------------------------------------------
# Plugin
# --------------------------------------------------------------------------------------------
def encode_json_b64(data: Any) -> str:
    return base64.b64encode(json.dumps(data, ensure_ascii=False).encode("utf-8")).decode("ascii")


def apply_var_defaults(config: dict, variables: dict) -> dict:
    """Standardwerte (config.varDefaults) gelten, wenn LeTTo eine Datensatz-Variable nicht liefert."""
    for name, value in (config.get("varDefaults") or {}).items():
        variables.setdefault(str(name), {"value": value, "unit": ""})
    return variables


def build_plugin_dto(config_text: Optional[str], name: str, nr: int, question: Optional[PluginQuestionDto],
                     extra_params: Optional[dict] = None) -> PluginDto:
    qid = question.id if question else 0
    variables = extract_variables(question.vars) if question else {}
    boot: Dict[str, Any] = {"v": 1, "serviceBase": SP, "vars": variables, "seed": question.dsNr if question else 0}
    try:
        config = parse_config(config_text or "")
        if not config["questions"] and not config["page"].get("html"):
            examples = load_examples()
            if examples:
                config = parse_config(examples[0]["config"])
        apply_var_defaults(config, variables)
        browser_vars, all_values = resolve_variables(config, variables)
        boot["vars"] = browser_vars
        boot["config"] = public_config(config)
        feedback_mode = config["feedback"].get("mode", "auto")
        boot["canCheck"] = feedback_mode != "off"
        if boot["canCheck"]:
            boot["ticket"] = make_ticket({"c": config, "v": all_values, "chk": True})
    except (ConfigError, DeriveError) as error:
        boot["error"] = str(error)
    params = {"serviceBase": SP}
    params.update(extra_params or {})
    return PluginDto(tagName=f"{qid}_{name}_{nr}", imageUrl="", width=S.CONF_WIDTH, height=S.CONF_HEIGHT,
                     params=params, jsonData=encode_json_b64(boot))


def general_info(typ: str) -> PluginGeneralInfo:
    libs = [JavascriptLibrary(name="plugins/Page/PageRuntimeBundle.js", local="JAVASCRIPT", js_code=runtime_bundle_js())]
    libs += [JavascriptLibrary(name=lib, local="JAVASCRIPT", js_code=read_resource_text(lib)) for lib in S.CONF_JSLIBS]
    help_text = "".join(read_resource_text(f) for f in S.CONF_HELPFILES).strip()
    return PluginGeneralInfo(typ=typ, version=S.CONF_VERSION, wikiHelp="Plugins", help=help_text,
                             pluginType="page.PluginPage", initPluginJS=S.CONF_INIT_JS, javaScript=True,
                             javascriptLibrariesLocal=libs)


def score_answer(config_text: str, answer_text: str, grade: float, variables: dict) -> PluginScoreInfoDto:
    info = PluginScoreInfoDto(schuelerErgebnis=CalcErgebnisDto(string=""), punkteSoll=float(grade), status="FALSCH")
    try:
        config = parse_config(config_text or "")
    except ConfigError as error:
        info.feedback = f"Konfigurationsfehler: {error}"
        info.htmlScoreInfo = f"<pre>{html.escape(info.feedback)}</pre>"
        return info
    try:
        payload = json.loads(answer_text) if answer_text and answer_text.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    payload = payload if isinstance(payload, dict) else {}
    apply_var_defaults(config, variables)
    try:
        _, all_values = resolve_variables(config, variables)
    except DeriveError as error:
        info.feedback = f"Konfigurationsfehler: {error}"
        info.htmlScoreInfo = f"<pre>{html.escape(info.feedback)}</pre>"
        return info
    results, earned, maximum = grade_all(config, payload.get("a"), all_values)
    fraction = earned / maximum if maximum > 0 else 0.0
    info.punkteIst = float(grade) * fraction
    info.status = "OK" if fraction >= 0.999 else ("TEILWEISE_OK" if fraction > 0 else "FALSCH")
    info.feedback = f"{earned:g} von {maximum:g} Punkten"
    info.schuelerErgebnis = CalcErgebnisDto(string=info.feedback)
    info.htmlScoreInfo = _score_html(config, results, earned, maximum, payload.get("m"))
    for result in results:
        if result.error:
            logger.warning(result.error)
    return info


def _score_html(config: dict, results: list, earned: float, maximum: float, meta: Any) -> str:
    labels = {"correct": "richtig", "partial": "teilweise", "wrong": "falsch", "empty": "nicht beantwortet"}
    prompts = {q["id"]: str(q.get("prompt", q["id"])) for q in config["questions"]}
    rows = []
    for r in results:
        prompt = prompts.get(r.id, r.id)
        prompt = prompt if len(prompt) <= 80 else prompt[:77] + "..."
        rows.append(f"<tr><td>{html.escape(r.id)}</td><td>{html.escape(prompt)}</td>"
                    f"<td>{r.score * r.points:g}/{r.points:g}</td><td>{labels.get(r.state, r.state)}</td></tr>")
    text = (f"<div class='letto-plugin-page-score'><b>{html.escape(config.get('title') or 'Lernseite')}</b>: "
            f"{earned:g} / {maximum:g} Punkte<table border='1' cellpadding='3'>"
            f"<tr><th>Frage</th><th>Aufgabe</th><th>Punkte</th><th>Ergebnis</th></tr>{''.join(rows)}</table>")
    if isinstance(meta, dict):
        parts = []
        if isinstance(meta.get("t"), (int, float)):
            parts.append(f"Bearbeitungszeit {int(meta['t']) // 60}:{int(meta['t']) % 60:02d}")
        for key, label in (("blur", "Fokusverluste"), ("paste", "Einfügen"), ("copy", "Kopierversuche"),
                           ("fs", "Vollbild verlassen"), ("pr", "Druck-/Screenshot-Taste")):
            if isinstance(meta.get(key), (int, float)) and meta[key]:
                parts.append(f"{label}: {int(meta[key])}")
        if parts:
            text += "<small>" + html.escape(" · ".join(parts)) + "</small>"
    return text + "</div>"


# --------------------------------------------------------------------------------------------
# Konfigurationszustand (Dialog im Editor)
# --------------------------------------------------------------------------------------------
CONFIG_STATES: Dict[str, dict] = {}


def _cleanup_states() -> None:
    now = time.time()
    for cid in [c for c, s in CONFIG_STATES.items() if now - s["touched"] > s["timeout"]]:
        del CONFIG_STATES[cid]


def get_state(cid: Optional[str]) -> Optional[dict]:
    _cleanup_states()
    state = CONFIG_STATES.get(cid or "")
    if state:
        state["touched"] = time.time()
    return state


def update_state(cid: str, **values: Any) -> dict:
    _cleanup_states()
    state = CONFIG_STATES.setdefault(cid, {"typ": S.CONF_PLUGIN, "name": "", "config": "", "question": None,
                                           "timeout": 300, "touched": time.time(), "dto": None})
    for key, value in values.items():
        if value is not None:
            state[key] = value
    state["touched"] = time.time()
    return state


def state_to_config_dto(cid: str, state: dict) -> PluginConfigDto:
    question: Optional[PluginQuestionDto] = state["question"]
    variables = extract_variables(question.vars) if question else {}
    params = {"config": state["config"], "serviceBase": SP,
              "help": read_resource_text(S.CONF_DETAILED_HELPFILE),
              "datasetVariables": json.dumps([{"name": n, **v} for n, v in variables.items()])}
    return PluginConfigDto(
        typ=state["typ"], name=state["name"], config=state["config"], tagName=state["name"] or "plugintag",
        width=S.CONF_WIDTH, height=S.CONF_HEIGHT, configurationID=cid,
        pluginDto=build_plugin_dto(state["config"], state["name"], 0, question),
        pluginDtoUri=f"{S.LETTO_PLUGIN_URI_EXTERN}{SP}/api/open/reloadplugindto", pluginDtoToken="", params=params)


# --------------------------------------------------------------------------------------------
# FastAPI
# --------------------------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _registration_task
    if S.PLUGIN_REGISTER_ON_READY:
        _registration_task = asyncio.create_task(register_plugin_in_setup())
    yield


app = FastAPI(title="PagePlugin", version=S.CONF_VERSION, lifespan=lifespan)


@app.get(f"{SP}/static/PageRuntimeBundle.js", include_in_schema=False)
def runtime_bundle():
    return PlainTextResponse(runtime_bundle_js(), media_type="application/javascript",
                             headers={"Cache-Control": "no-cache"})


@app.middleware("http")
async def cors_for_libs(request: Request, call_next):
    """Bibliotheken werden aus der Sandbox der Seite (Origin 'null') geladen und brauchen CORS."""
    response = await call_next(request)
    if "/static/libs/" in request.url.path:
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Cache-Control"] = "no-cache" if request.url.path.endswith("/lp-logic.js") else "public, max-age=86400"
    return response


def mount_static(prefix: str, index: int) -> None:
    for sub, directory in (("help", "help"), ("ace", "vendor/ace"), ("libs", "vendor/libs"),
                           ("examples", "examples"), ("", "plugins/Page")):
        path = RESOURCES / directory
        app.mount(f"{prefix}/static{'/' + sub if sub else ''}", StaticFiles(directory=path, check_dir=False),
                  name=f"page-{sub or 'root'}-{index}")


mount_static(SP, 0)
mount_static("", 1)


def make_open_router(prefix: str) -> APIRouter:
    r = APIRouter(prefix=prefix)

    @r.get("/pluginlist")
    def plugin_list():
        return [S.CONF_PLUGIN]

    @r.get("/generalinfolist", response_model=PluginGeneralInfoList)
    def general_info_list():
        return PluginGeneralInfoList(pluginInfos=[general_info(S.CONF_PLUGIN)])

    @r.post("/generalinfo", response_model=PluginGeneralInfo)
    def general_info_endpoint(plugintyp: str = Body(..., embed=False)):
        return general_info(plugintyp) if plugintyp == S.CONF_PLUGIN else PluginGeneralInfo(typ=plugintyp)

    @r.post("/gethtml", response_class=PlainTextResponse)
    def get_html(req: PluginRequestDto):
        return '<div class="letto-plugin-page">Interaktive Lernseite</div>'

    @r.post("/angabe", response_class=PlainTextResponse)
    def get_angabe(req: PluginRequestDto):
        return "Interaktive Lernseite"

    @r.post("/generatedatasets", response_model=PluginDatasetListDto)
    def generate_datasets(req: PluginRequestDto):
        return PluginDatasetListDto(datasets=[])

    @r.post("/image", response_model=ImageBase64Dto)
    def image(req: PluginRequestDto):
        return ImageBase64Dto(imageInfoDto=ImageInfoDto(), error="")

    @r.post("/imagetemplates")
    def image_templates(req: PluginRequestDto):
        return [["Lernseite", f'[PIG {req.name} ""]', "Frei gestaltbare interaktive Seite"]]

    @r.post("/score", response_model=PluginScoreInfoDto)
    def score(req: PluginScoreRequestDto):
        return score_answer(req.config or "", req.antwort or "", req.grade, extract_variables(req.varsQuestion))

    @r.post("/modifyangabe", response_class=PlainTextResponse)
    def modify_angabe(req: PluginAngabeRequestDto):
        return req.text

    @r.post("/modifyangabetextkomplett", response_class=PlainTextResponse)
    def modify_angabe_textkomplett(req: PluginAngabeRequestDto):
        return req.text

    @r.post("/updatepluginstringjavascript", response_class=PlainTextResponse)
    def update_pluginstring_javascript(req: PluginUpdateJavascriptRequestDto):
        return req.pluginDef

    @r.post("/loadplugindto", response_model=PluginDto)
    def load_plugin_dto(req: LoadPluginRequestDto):
        return build_plugin_dto(req.config, req.name or "", req.nr, req.q)

    @r.post("/renderlatex", response_model=PluginRenderDto)
    def render_latex(req: PluginRenderLatexRequestDto):
        return PluginRenderDto()

    @r.post("/renderpluginresult", response_model=PluginRenderDto)
    def render_plugin_result(req: PluginRenderResultRequestDto):
        return PluginRenderDto(source="" if req.tex else '<div class="letto-plugin-page">Interaktive Lernseite</div>')

    @r.post("/configurationinfo", response_model=PluginConfigurationInfoDto)
    def configuration_info(req: PluginConfigurationInfoRequestDto):
        cid = req.configurationID or ""
        if cid:
            update_state(cid, typ=req.typ or S.CONF_PLUGIN, name=req.name or "", config=req.config or "",
                         timeout=req.timeout or 300)
        return PluginConfigurationInfoDto(
            configurationID=cid, configurationMode=ConfigurationMode.JAVASCRIPT, useQuestion=True, useVars=True,
            useCVars=True, useMaximaVars=True, useMVars=True, addDataSet=True, calcMaxima=True, externUrl=False,
            javaScriptMethode=S.CONF_CONFIG_JS, configurationUrl="")

    @r.post("/setconfigurationdata", response_model=PluginConfigDto)
    def set_configuration_data(req: PluginSetConfigurationDataRequestDto):
        state = get_state(req.configurationID)
        if state is None:
            return PluginConfigDto(configurationID=req.configurationID or "", typ=req.typ or "",
                                   errorMsg="configurationID unknown or expired")
        state = update_state(req.configurationID, typ=req.typ or None, config=req.configuration,
                             question=req.questionDto)
        return state_to_config_dto(req.configurationID, state)

    @r.post("/getconfiguration", response_class=PlainTextResponse)
    def get_configuration(req: PluginConfigurationRequestDto):
        state = get_state(req.configurationID)
        return state["config"] if state else ""

    @r.post("/reloadplugindto", response_model=PluginDto)
    def reload_plugin_dto(req: LoadPluginRequestDto):
        config, name, question = req.config, req.name or "", req.q
        state = get_state(req.configurationID) if req.configurationID else None
        if state:
            config, name, question = state["config"] or config, state["name"] or name, state["question"] or question
        return build_plugin_dto(config, name, req.nr or 0, question, {"config": config or ""})

    return r


app.include_router(make_open_router("/open"))
app.include_router(make_open_router(f"{SP}/open"))

extern = APIRouter(prefix=f"{SP}/api/open")


@extern.get("/pluginlist")
def extern_pluginlist():
    return [S.CONF_PLUGIN]


@extern.get("/generalinfolist", response_model=PluginGeneralInfoList)
def extern_generalinfolist():
    return PluginGeneralInfoList(pluginInfos=[general_info(S.CONF_PLUGIN)])


@extern.post("/generalinfo", response_model=PluginGeneralInfo)
def extern_generalinfo(plugintyp: str = Body(..., embed=False)):
    return general_info(plugintyp) if plugintyp == S.CONF_PLUGIN else PluginGeneralInfo(typ=plugintyp)


@extern.post("/reloadplugindto", response_model=PluginDto)
def extern_reload(req: LoadPluginRequestDto):
    state = get_state(req.configurationID) if req.configurationID else None
    config = (state["config"] if state else None) or req.config
    return build_plugin_dto(config, (state["name"] if state else None) or req.name or "", req.nr or 0,
                            (state["question"] if state else None) or req.q, {"config": config or ""})


app.include_router(extern)


# --------------------------------------------------------------------------------------------
# Endpoints für den Browser (Prüfen, Validieren, Beispiele)
# --------------------------------------------------------------------------------------------
class CheckRequest(BaseModel):
    ticket: str
    answers: Dict[str, Any] = Field(default_factory=dict)
    ids: Optional[List[str]] = None


class PreviewCheckRequest(BaseModel):
    config: str
    answers: Dict[str, Any] = Field(default_factory=dict)
    vars: Dict[str, Any] = Field(default_factory=dict)
    ids: Optional[List[str]] = None


def _client_key(request: Request, extra: str) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "")
    return f"{ip}:{extra}"


def _check_response(config: dict, answers: dict, variables: dict, ids: Optional[List[str]], attempt: int = 0) -> dict:
    results, earned, maximum = grade_all(config, answers, variables)
    level = config["feedback"].get("level", "detail")
    selected = [r for r in results if not ids or r.id in ids]
    return {"results": [r.public(level) for r in selected], "earned": round(earned, 4), "max": maximum,
            "fraction": round(earned / maximum, 4) if maximum else 0.0, "level": level, "attempt": attempt,
            "errors": [r.error for r in results if r.error]}


@app.post(f"{SP}/check")
@app.post(f"{SP}/api/open/check")
def check(req: CheckRequest, request: Request):
    try:
        ticket = read_ticket(req.ticket)
    except TicketError as error:
        raise HTTPException(status_code=410, detail=str(error)) from error
    config = parse_config(ticket["c"])
    if not ticket.get("chk") or config["feedback"].get("mode") == "off":
        raise HTTPException(status_code=403, detail="Prüfen ist für diese Aufgabe nicht erlaubt")
    config_hash = hashlib.sha1(json.dumps(ticket["c"], sort_keys=True).encode()).hexdigest()[:12]
    if not limiter.allow(_client_key(request, config_hash)):
        raise HTTPException(status_code=429, detail="Zu viele Prüf-Anfragen - bitte kurz warten")
    attempt = limiter.count_attempt(ticket["n"])
    max_checks = int(config["feedback"].get("maxChecks", 0) or 0)
    if max_checks and attempt > max_checks:
        raise HTTPException(status_code=429, detail="Maximale Anzahl an Prüfungen erreicht")
    return _check_response(config, req.answers, ticket.get("v", {}), req.ids, attempt)


@app.post(f"{SP}/previewcheck")
def preview_check(req: PreviewCheckRequest, request: Request):
    """Prüfen in der Vorschau des Konfigurationsdialogs (Lehrer kennt die Konfiguration ohnehin)."""
    if not limiter.allow(_client_key(request, "preview")):
        raise HTTPException(status_code=429, detail="Zu viele Anfragen")
    try:
        config = parse_config(req.config)
    except ConfigError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    variables = {k: {"value": v, "unit": ""} for k, v in (config.get("varDefaults") or {}).items()}
    variables.update({k: {"value": v, "unit": ""} for k, v in req.vars.items()})
    try:
        _, all_values = resolve_variables(config, variables)
    except DeriveError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return _check_response(config, req.answers, all_values, req.ids)


@app.post(f"{SP}/resolve")
def resolve(request: Request, req: PreviewCheckRequest):
    """Variablen für die Vorschau im Konfigurationsdialog (Datensatzwerte + öffentliche abgeleitete Werte)."""
    if not limiter.allow(_client_key(request, "resolve")):
        raise HTTPException(status_code=429, detail="Zu viele Anfragen")
    try:
        config = parse_config(req.config)
        variables = {k: {"value": v, "unit": ""} for k, v in (config.get("varDefaults") or {}).items()}
        variables.update({k: {"value": v, "unit": ""} for k, v in req.vars.items()})
        browser_vars, _ = resolve_variables(config, variables)
    except (ConfigError, DeriveError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"vars": browser_vars}


@app.post(f"{SP}/validate")
def validate(request: Request, req: Dict[str, Any] = Body(...)):
    if not limiter.allow(_client_key(request, "validate")):
        raise HTTPException(status_code=429, detail="Zu viele Anfragen")
    try:
        config = parse_config(req.get("config", ""))
    except ConfigError as error:
        return {"ok": False, "problems": [str(error)]}
    problems = validate_config(config)
    try:
        variables = {k: {"value": v, "unit": ""} for k, v in (config.get("varDefaults") or {}).items()}
        resolve_variables(config, variables)
    except DeriveError as error:
        problems.append(f"derive: {error} (fehlt eine Variable? Standardwerte unter Einstellungen setzen)")
    return {"ok": not problems, "problems": problems}


@app.get(f"{SP}/examples")
def examples():
    return load_examples()


@app.get("/help", response_class=FileResponse)
@app.get(f"{SP}/help", response_class=FileResponse)
def detailed_help():
    return FileResponse(RESOURCES / S.CONF_DETAILED_HELPFILE, media_type="text/html")


@app.get("/ping", response_class=PlainTextResponse)
@app.get(f"{SP}/ping", response_class=PlainTextResponse)
@app.get(f"{SP}/open/ping", response_class=PlainTextResponse)
def ping() -> str:
    return "pong"


@app.get("/version", response_class=PlainTextResponse)
def version() -> str:
    return f"{S.CONF_VERSION} ({os.getenv('PLUGIN_BUILD_HASH', 'unknown')})"


@app.get("/info", response_model=ServiceInfoDTO)
@app.get(f"{SP}/open/info", response_model=ServiceInfoDTO)
def info():
    return ServiceInfoDTO(serviceName=S.CONF_APPLICATION_NAME, version=S.CONF_VERSION, author=S.CONF_PLUGIN_AUTHOR,
                          license=S.CONF_PLUGIN_LICENSE, starttime=datetime.now().isoformat(),
                          adminInfoDto=AdminInfoDto(applicationname=S.CONF_APPLICATION_NAME))


if S.PLUGIN_DEV_UI:
    from app.dev_ui import install_dev_ui
    install_dev_ui(app, SP)
