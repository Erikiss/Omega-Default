# Omega-Plugin `research_ledger`

Bringt den Tagesauszug des Forschungs-Ledgers
([Erikiss/research-ledger](https://github.com/Erikiss/research-ledger), Datei `agent/research.json`) nach Telegram.

| Richtung | Was passiert |
|---|---|
| Ledger → Telegram | Der Herzschlag prüft höchstens einmal pro Stunde, ob der Auszug einen neuen Tag trägt, und schickt die Funde ab Relevanz 2 einmal: Titel, Link, Begründung, Versuchsvorschlag. Das Ledger schreibt den Auszug täglich gegen 09:20 UTC. |
| Du → Agent | Werkzeug `research-funde (auswahl)`: `top` (ab Relevanz 2), `alle` (ab Relevanz 1), `anker` (Ankerbefunde mit den Funden, die an sie anschließen), `zahlen`, die Nummer oder id eines Fundes, oder ein Suchwort. Im Chat reicht „mehr zu 3“ oder „was passt zu E228“. |

Das Plugin liest nur. In das Ledger schreibt es nichts.

## Einstellungen

In `config/config.yaml`, als Umgebungsvariable `OMEGA_<name>` oder beim Start als `name=wert`:

| Name | Standard | Bedeutung |
|---|---|---|
| `researchChat` | leer | Telegram-Gruppe für die Tagesmeldung, z. B. `-1001234567890`. Leer: privater Chat des Bot-Besitzers. Eine Gruppe muss mit `/bind` freigegeben sein. |
| `researchDaily` | `an` | `aus` schaltet die Tagesmeldung ab; das Werkzeug bleibt. |
| `researchMinRelevance` | `2` | Niedrigste Relevanz in der Tagesmeldung (1–3). |
| `researchDigestUrl` | leer | Andere Adresse des Auszugs, etwa zum Testen. Leer: `agent/research.json` aus `Erikiss/research-ledger`. |

Was zuletzt gesendet wurde, steht in `memory/research_ledger/state.json`. Löschen der Datei schickt den
aktuellen Auszug noch einmal.

## Zugriff auf das private Ledger

Das Ledger-Repo ist privat, der Bot braucht also einen Schlüssel:

1. GitHub → Settings → Developer settings → Fine-grained tokens → Generate new token. Repository access: nur
   `Erikiss/research-ledger`. Permissions: *Contents: Read-only*, sonst nichts.
2. Den Schlüssel beim Start als `RESEARCH_LEDGER_TOKEN` übergeben (das Einrichtungsskript fragt danach).

In Docker setzt der nginx-Gateway von Omega den Schlüssel ein (`proxy/nginx.conf.template`, Weg
`/research-ledger/agent/research.json`). Der Agentenprozess bekommt ihn nie zu sehen, wie bei
`ANTHROPIC_API_KEY`. Freigegeben ist genau diese eine Datei, nur lesend. Ohne Docker liest das Plugin
`RESEARCH_LEDGER_TOKEN` aus der Umgebung.

## Einrichtung auf einem Server

```sh
curl -fsSL https://raw.githubusercontent.com/Erikiss/omega-default/main/scripts/research-server-einrichten.sh -o einrichten.sh
sudo bash einrichten.sh
```

Das Skript baut das Image, fragt Telegram-Token, GitHub-Schlüssel und Claude-Schlüssel verdeckt ab und startet
den Bot als Container `omega`. Danach dem Bot privat `/auth <Code>` schreiben; der Code steht am Ende der Ausgabe.
Im Log steht beim Start `Forschungs-Ledger angebunden` und, wenn die Meldung rausgeht,
`Tagesauszug nach Telegram gesendet`.

Der Bot behält `shell` und Dateizugriff. Er ist für einen Besitzer gedacht; in einer Gruppe kann jeder
Teilnehmer dem Agenten schreiben.

## Tests

```sh
python3 -m pytest -q tests/test_research_ledger_plugin.py
```

Geprüft sind die Python-Hälfte (7 Tests, GitHub und Telegram nachgebildet) und der Gateway-Weg mit einem echten
nginx gegen einen Testserver. Die MeTTa-Hälfte folgt dem Muster der mitgelieferten Plugins `workflow` und
`openclaw`, ist aber noch nicht in einem laufenden Omega geprüft: beim ersten Start das Log ansehen.
