import base64
import json
import os
import tempfile

os.environ.setdefault("PLUGIN_SECRET", "test-secret")
os.environ.setdefault("PLUGIN_DATA_DIR", tempfile.mkdtemp())
os.environ["PLUGIN_REGISTER_ON_READY"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.tickets import RateLimiter, TicketError, make_ticket, read_ticket

client = TestClient(app)
SP = "/pluginpage"

CONFIG = {
    "title": "Test",
    "feedback": {"mode": "on", "level": "solution"},
    "questions": [
        {"id": "c", "type": "choice", "points": 1, "options": [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}],
         "solution": {"correct": ["b"]}, "explain": "GEHEIM-ERKLÄRUNG"},
        {"id": "n", "type": "number", "points": 1, "solution": {"value": "{{=U/R}}", "tol": 0.01}},
    ],
}


def load_dto(config, variables=None):
    body = {"typ": "Page", "name": "p", "config": json.dumps(config), "nr": 0,
            "q": {"id": 7, "dsNr": 3, "vars": {"vars": variables or {}}}}
    response = client.post("/open/loadplugindto", json=body)
    assert response.status_code == 200
    dto = response.json()
    boot = json.loads(base64.b64decode(dto["jsonData"]))
    return dto, boot


def var(value):
    return {"calcErgebnisDto": {"string": str(value), "json": json.dumps({"d": value})}, "ze": ""}


def test_loadplugindto_hides_solutions():
    dto, boot = load_dto(CONFIG)
    text = json.dumps(boot["config"]["questions"])
    assert dto["tagName"] == "7_p_0"
    assert "GEHEIM" not in text and '"solution"' not in text and '"correct"' not in text
    assert boot["ticket"] and boot["canCheck"] is True and boot["seed"] == 3


def test_check_with_ticket_and_variables():
    _, boot = load_dto(CONFIG, {"U": var(12.0), "R": var(24.0)})
    answers = {"c": "b", "n": "0.5"}
    response = client.post(f"{SP}/check", json={"ticket": boot["ticket"], "answers": answers})
    assert response.status_code == 200
    data = response.json()
    assert data["fraction"] == 1.0
    by_id = {r["id"]: r for r in data["results"]}
    assert by_id["c"]["state"] == "correct" and by_id["c"]["explain"] == "GEHEIM-ERKLÄRUNG"
    wrong = client.post(f"{SP}/check", json={"ticket": boot["ticket"], "answers": {"c": "a"}, "ids": ["c"]}).json()
    assert wrong["results"][0]["state"] == "wrong" and wrong["results"][0]["reveal"] == {"correct": ["b"]}


def test_check_forbidden_when_feedback_off():
    config = dict(CONFIG, feedback={"mode": "off"})
    _, boot = load_dto(config)
    assert boot["canCheck"] is False and "ticket" not in boot
    forged = make_ticket({"c": config, "v": {}, "chk": True})
    assert client.post(f"{SP}/check", json={"ticket": forged, "answers": {}}).status_code == 403


def test_tampered_ticket_rejected():
    _, boot = load_dto(CONFIG)
    broken = boot["ticket"][:-6] + "AAAAAA"
    assert client.post(f"{SP}/check", json={"ticket": broken, "answers": {}}).status_code == 410
    with pytest.raises(TicketError):
        read_ticket("nonsense")


def test_max_checks_enforced():
    config = dict(CONFIG, feedback={"mode": "on", "level": "verdict", "maxChecks": 2})
    _, boot = load_dto(config, {"U": var(1.0), "R": var(2.0)})
    codes = [client.post(f"{SP}/check", json={"ticket": boot["ticket"], "answers": {}}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_score_endpoint():
    answer = json.dumps({"v": 1, "a": {"c": "b", "n": 0.5}, "m": {"t": 125, "blur": 2, "paste": 1}})
    body = {"typ": "Page", "name": "p", "config": json.dumps(CONFIG), "antwort": answer, "grade": 4,
            "varsQuestion": {"vars": {"U": var(12.0), "R": var(24.0)}}}
    data = client.post("/open/score", json=body).json()
    assert data["punkteIst"] == 4 and data["punkteSoll"] == 4 and data["status"] == "OK"
    assert "2:05" in data["htmlScoreInfo"] and "Fokusverluste: 2" in data["htmlScoreInfo"]
    half = client.post("/open/score", json=dict(body, antwort=json.dumps({"a": {"c": "b"}}))).json()
    assert half["punkteIst"] == 2 and half["status"] == "TEILWEISE_OK"
    empty = client.post("/open/score", json=dict(body, antwort="")).json()
    assert empty["punkteIst"] == 0 and empty["status"] == "FALSCH"
    broken = client.post("/open/score", json=dict(body, config="{kaputt")).json()
    assert broken["status"] == "FALSCH" and "Konfigurationsfehler" in broken["feedback"]


def test_score_html_escapes_teacher_and_student_text():
    config = {"title": "<script>x</script>", "questions": [{"id": "t", "type": "text", "prompt": "<img src=x onerror=1>",
                                                            "solution": {"exact": ["a"]}}]}
    body = {"typ": "Page", "config": json.dumps(config), "antwort": json.dumps({"a": {"t": "<b>"}}), "grade": 1}
    html = client.post("/open/score", json=body).json()["htmlScoreInfo"]
    assert "<script>" not in html and "<img" not in html


def test_previewcheck_and_validate():
    data = client.post(f"{SP}/previewcheck", json={"config": json.dumps(CONFIG), "answers": {"c": "b"}, "vars": {"U": 1, "R": 2}}).json()
    assert {r["id"]: r["state"] for r in data["results"]} == {"c": "correct", "n": "empty"}
    bad = client.post(f"{SP}/validate", json={"config": json.dumps({"questions": [{"id": "x", "type": "choice"}]})}).json()
    assert bad["ok"] is False


def test_general_info_embeds_scripts_and_runtime():
    info = client.post("/open/generalinfo", json="Page").json()
    assert info["initPluginJS"] == "initPluginPage" and info["inputElement"] == "JAVASCRIPT"
    names = [lib["name"] for lib in info["javascriptLibrariesLocal"]]
    assert names[0].endswith("PageRuntimeBundle.js") and any(n.endswith("PageScript.js") for n in names)
    bundle = info["javascriptLibrariesLocal"][0]["js_code"]
    assert bundle.startswith("window.LettoPageRuntime = ") and "</script" not in bundle.lower()
    assert all("@ERROR" not in lib["js_code"] for lib in info["javascriptLibrariesLocal"])


def test_preview_and_letto_ship_the_matching_logic_script():
    info = client.post("/open/generalinfo", json="Page").json()
    bundle = client.get(f"{SP}/static/PageRuntimeBundle.js")
    assert bundle.status_code == 200 and bundle.headers["cache-control"] == "no-cache"
    assert bundle.text == info["javascriptLibrariesLocal"][0]["js_code"]
    runtime = json.loads(bundle.text.removeprefix("window.LettoPageRuntime = ").removesuffix(";\n"))
    logic = client.get(f"{SP}/static/libs/lp-logic.js")
    assert logic.headers["cache-control"] == "no-cache"
    assert runtime["logic"] == logic.text.replace("\r\n", "\n")
    assert "function kmap(" in runtime["logic"] and "function formula(" in runtime["logic"]


def test_configuration_flow():
    cid = "cfg-1"
    info = client.post("/open/configurationinfo", json={"typ": "Page", "name": "p", "config": "", "configurationID": cid}).json()
    assert info["configurationMode"] == 2 and info["javaScriptMethode"] == "configPluginPage"
    cfg = client.post("/open/setconfigurationdata", json={
        "typ": "Page", "configurationID": cid, "configuration": json.dumps(CONFIG),
        "questionDto": {"id": 5, "vars": {"vars": {"U": var(3.0)}}}}).json()
    assert cfg["params"]["serviceBase"] == SP and json.loads(cfg["params"]["datasetVariables"])[0]["name"] == "U"
    assert client.post("/open/getconfiguration", json={"typ": "Page", "configurationID": cid}).text == json.dumps(CONFIG)
    reloaded = client.post(f"{SP}/api/open/reloadplugindto", json={"typ": "Page", "name": "p", "configurationID": cid}).json()
    assert json.loads(base64.b64decode(reloaded["jsonData"]))["config"]["title"] == "Test"
    gone = client.post("/open/setconfigurationdata", json={"typ": "Page", "configurationID": "nope", "configuration": "{}"}).json()
    assert gone["errorMsg"]


def test_invalid_config_yields_error_for_browser():
    body = {"typ": "Page", "name": "p", "config": "{kaputt", "nr": 0}
    boot = json.loads(base64.b64decode(client.post("/open/loadplugindto", json=body).json()["jsonData"]))
    assert "error" in boot


def test_static_resources_and_cors_for_libs():
    assert client.get(f"{SP}/static/PageScript.js").status_code == 200
    assert client.get(f"{SP}/examples").json()
    assert client.get("/ping").text == "pong"


def test_var_defaults_apply_only_when_letto_gives_none():
    config = {"varDefaults": {"U": 12, "R": 24}, "questions": [{"id": "n", "type": "number", "solution": {"value": "{{=U/R}}"}}]}
    _, boot = load_dto(config)
    assert boot["vars"]["U"]["value"] == 12
    assert client.post(f"{SP}/check", json={"ticket": boot["ticket"], "answers": {"n": "0.5"}}).json()["fraction"] == 1
    _, boot = load_dto(config, {"U": var(6.0)})
    assert boot["vars"]["U"]["value"] == 6.0
    assert client.post(f"{SP}/check", json={"ticket": boot["ticket"], "answers": {"n": "0.25"}}).json()["fraction"] == 1
    body = {"typ": "Page", "config": json.dumps(config), "antwort": json.dumps({"a": {"n": 0.5}}), "grade": 1}
    assert client.post("/open/score", json=body).json()["punkteIst"] == 1


def test_derived_secret_values_stay_server_side_but_grade_correctly():
    example = json.load(open(os.path.join(os.path.dirname(__file__), "..", "resources", "examples", "21_gatter_formel_tabelle_zuordnen.json"), encoding="utf-8"))
    _, boot = load_dto(example, {"seed": var(42)})
    assert {"gt", "fp", "tp", "seed"} <= set(boot["vars"]) and not {"map", "i1", "i2", "p1", "p2", "fs", "tts"} & set(boot["vars"])
    assert "derive" not in boot["config"]
    from app.derive import resolve_variables
    env = resolve_variables(example, {"seed": {"value": 42, "unit": ""}})[1]
    answer = {"map": env["map"]}
    checked = client.post(f"{SP}/check", json={"ticket": boot["ticket"], "answers": answer}).json()
    assert checked["fraction"] == 1.0 and checked["results"][0]["detail"]["flags"] == {"0": True, "1": True, "2": True, "3": True}
    body = {"typ": "Page", "config": json.dumps(example), "antwort": json.dumps({"a": answer}), "grade": 2, "varsQuestion": {"vars": {"seed": var(42)}}}
    assert client.post("/open/score", json=body).json()["punkteIst"] == 2
    other = dict(body, varsQuestion={"vars": {"seed": var(43)}})
    assert client.post("/open/score", json=other).json()["punkteIst"] < 2


def test_rate_limiter_window():
    limiter = RateLimiter(per_minute=2)
    assert [limiter.allow("k") for _ in range(3)] == [True, True, False]
    assert limiter.allow("other")
