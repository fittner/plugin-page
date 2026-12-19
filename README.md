# LeTTo Plugin „Page“ – interaktive Lernseiten

Ein LeTTo-Plugin, bei dem die Aufgabe eine **komplette, frei gestaltbare Webseite** ist (HTML + CSS + JavaScript statt der
eingeschränkten Fragenvorlage). Die Eingaben der Schüler (Auswahl, Zuordnung, Reihenfolge, Freitext mit Regex, Zahl,
Lückentext, eigene Steuerelemente) werden **vom Server validiert** – ähnlich wie beim Python-Plugin, aber mit einer
vollständigen Seite statt eines Editors. Gebaut für Chrome am PC und am Handy (Android).

Gleiche Architektur wie `plugin-python` (FastAPI, Docker, Registrierung am LeTTo-Setup-Service, JS wird mit dem Plugin
in LeTTo geladen), aber ohne Jobe/Code-Ausführung – der Container ist klein (~300 MB RAM-Limit) und startet in Sekunden.

## Schnellstart (ohne Docker, ohne LeTTo)

```powershell
.\run_dev.bat          # legt .venv an, installiert Pakete, startet http://localhost:9210
```

* [Konfigurationsdialog](http://localhost:9210/pluginpage/dev/config)
* [Schüleransicht der Beispiele](http://localhost:9210/pluginpage/dev/student) und [KV-Diagramm](http://localhost:9210/pluginpage/dev/student?example=22_kv_diagramm)
* Tests: `.venv\Scripts\python.exe -m pytest tests -q`

Die Dev-Seiten gibt es nur mit `PLUGIN_DEV_UI=true` (Standard in `run_dev.bat`, in Produktion aus).

## Installation in LeTTo

Wie bei `plugin-python`: Image bauen, auf Docker Hub veröffentlichen, auf dem LeTTo-Server per Compose starten.

1. **Bauen/Veröffentlichen** (auf dem Entwicklungsrechner, Docker muss laufen):
   `set PLUGIN_IMAGE=fittner/letto-plugin-page` und `build.bat` (Linux: `PLUGIN_IMAGE=… bash build.sh`).
   Mit `--no-push` nur lokal bauen. Git-Tags auf `HEAD` werden zusätzlich als Image-Tags hochgeladen (dann muss alles committet sein).
   Vor dem Hochladen einmal `docker login`.
2. **Lokal als Container testen:** `.env.docker-local.example` nach `.env.docker-local` kopieren, `build.bat --no-push`, `start_development.bat`
   (Dev-Vorschau unter <http://localhost:8210/pluginpage/dev/config>, keine LeTTo-Registrierung).
3. **Auf dem LeTTo-Server:** Projektordner (oder nur `yml/`, `proxy/`, `install.sh`) kopieren und
   `sudo PLUGIN_IMAGE=fittner/letto-plugin-page bash install.sh` (`--dry-run` zeigt vorher nur die Schritte).
   Das Skript legt die Ordner an, kopiert `docker-service-pluginpage.yml` und `pluginpage.conf`, zieht das Image, startet den Container
   und lädt nginx neu. `SERVICE_USER_PASSWORD` und `SERVER_NAME` kommen aus der bestehenden LeTTo-`.env`.
4. Das Plugin registriert sich beim Start selbst am Setup-Service (Typ **`Page`**). Danach in LeTTo die Seite neu laden und das Plugin per PIG-Tag einbauen.
5. Volume `/data` (Schlüssel `secret.key` für die Prüf-Tickets) beibehalten. Bei mehreren Instanzen `PLUGIN_SECRET` setzen.

Umgebungsvariablen: siehe `yml/docker-service-pluginpage.yml` und `app/settings.py`
(`SERVICEPATH`, `PLUGIN_SECRET`, `PLUGIN_DATA_DIR`, `PLUGIN_DEV_UI`, `PLUGIN_CHECK_RATE_PER_MINUTE`, `PLUGIN_TICKET_TTL`, …).

## Aufbau

| Pfad | Inhalt |
|---|---|
| `app/main.py` | FastAPI: LeTTo-Plugin-Schnittstelle (`/open/*`), Prüfen (`/pluginpage/check`), Vorschau-Prüfen, Validieren, Beispiele |
| `app/grading.py` | Validierung aller Fragetypen (Regex mit Zeitlimit, Toleranzen, Teilpunkte), Konfiguration säubern (`public_config`) |
| `app/tickets.py` | verschlüsselte Tickets (Fernet) + Rate-Limit; der Browser bekommt nie Lösungen |
| `app/expr.py` | sicherer Ausdrucksrechner für `{{=U/R}}` (AST-Whitelist, keine `eval`) |
| `app/derive.py` | berechnete Werte je Schüler (`derive`): Zahlensysteme, Zufall aus `seed`, Logik (Formeln, Schaltungen, KV, MUX) |
| `app/logic.py` | Formel-Parser, Wahrheitstabellen, Netzlisten, Quine-McCluskey (Blöcke im KV-Diagramm) |
| `resources/plugins/Page/PageScript.js` | Host in LeTTo: `initPluginPage`, sandboxed iframe, Antwortfeld, Schutz, Vollbild |
| `resources/plugins/Page/runtime.js/.css` | läuft im iframe: API `Page`, Fragekomponenten (Touch/Maus), `<lp-question>` … |
| `resources/plugins/Page/PageConfigScript.js` | Konfigurationsdialog (`configPluginPage`): Aufgaben, Seite (Ace), Einstellungen, Vorschau PC/Handy, JSON |
| `resources/examples/` | Beispiele (`python scripts/build_examples.py` erzeugt sie aus dem Python-Quelltext) |
| `resources/vendor/` | Ace-Editor, Matter.js, Chart.js, three.js (offline, mit CORS ausgeliefert) |

### Datenfluss

1. LeTTo ruft `loadplugindto` → der Server liefert die Konfiguration **ohne `solution`/`explain`**, die Datensatz-Variablen des
   Schülers und ein verschlüsseltes **Ticket** (komplette Konfiguration + Variablen).
2. `initPluginPage` baut eine `sandbox`-iframe (kein same-origin: kein Zugriff auf LeTTo, Cookies oder localStorage) und lädt
   Runtime + Seite. Jede Eingabe wandert per `postMessage` in das Antwortfeld `.<tag>_inp` (JSON: Antworten `a`, Zustand `s`,
   Protokoll `m`). LeTTo übernimmt es wie bei jedem Plugin – deshalb funktioniert der Wechsel PC ↔ Handy.
3. „Prüfen“ im Browser → `POST /pluginpage/check` mit Ticket + Antworten (nur wenn die Aufgabe es erlaubt).
4. Beim Abgeben ruft LeTTo `/open/score` mit der Konfiguration und der Antwort auf; das Ergebnis (`punkteIst`, Status,
   `htmlScoreInfo` mit Bearbeitungszeit/Fokusverlusten) ist die **maßgebliche Bewertung**.

### Datensatz-Varianten

Variablen des LeTTo-Datensatzes (`{{n}}`) werden im Browser angezeigt und serverseitig für die Lösung verwendet (`"{{=n}}"`,
`equalsVar`). Für aufwendige Varianten (Schaltungen, KV-Diagramme, Zuordnungen) legt man nur die Variable `seed` im
Datensatz an; `derive` erzeugt daraus je Schüler alle Werte, geheime Lösungswerte liegen nur im verschlüsselten Ticket
bzw. werden bei `/open/score` neu berechnet. Beispiele: `resources/examples/02, 11, 12, 20–24` (Quelle: `scripts/examples_digital.py`).

### Logische Formeln

Für UND steht ∧, für ODER ∨ und für NICHT ein Überstrich. XOR wird als `(A ∧ B̅) ∨ (A̅ ∧ B)` dargestellt.
In Fragen vom Typ `formula` setzt oder entfernt die Taste A̅ den Überstrich über der letzten Variablen oder einem markierten Ausdruck.
Der Server akzeptiert auch die bisherigen Eingaben.

Mit `element.append(LpLogic.formula(Page.vars.f))` zeichnet die Bibliothek „Logik-Bausteine“ durchgehende Überstriche über
ganzen Variablennamen und Klammern. `LpLogic.pretty(f)` gibt Text mit kombinierenden Überstrichen (U+0305) zurück.
Die Schaltungen verwenden weiterhin IEC-Gattersymbole.

## Schutz – ehrlich

Gebaut ist Abschreckung + Nachvollziehbarkeit (Kopier-/Druck-/Einfügen-Sperre, Fokus-/Tabwechsel-Protokoll, Unscharf-Schalten,
Wasserzeichen, Vollbild-Pflicht, „Text nicht als DOM-Text“) und vor allem **individuelle Werte** über LeTTo-Datensätze.
Screenshots/Handyfotos kann keine Webseite verhindern. Auf verwaltetem Chrome hilft die Richtlinie `DisableScreenshots`
(Tastenkürzel/Erweiterungs-APIs; Betriebssystem-Tools auf dem PC nicht). Details in `resources/help/Page.html`.

## Abhängigkeiten / Aktualisierung

`requirements.txt` (FastAPI, Pydantic, httpx, regex, cryptography, tzdata unter Windows), Basis-Image `python:3.14.8-slim-trixie`
(wie `plugin-python`), Ace 1.44.0, Matter.js 0.20.0, Chart.js 4.4.7, three.js r170. Nach Änderungen an Abhängigkeiten
`resources/help/Page.html` und diese Datei nachziehen.
