#!/usr/bin/env bash
# Richtet den Forschungs-Bot (Omega mit dem Plugin research_ledger) auf einem Ubuntu-Server ein.
#
#   curl -fsSL https://raw.githubusercontent.com/Erikiss/omega-default/main/scripts/research-server-einrichten.sh -o einrichten.sh
#   sudo bash einrichten.sh
#
# Was das Skript tut:
#   1. Docker und git installieren (falls nötig), Docker beim Systemstart einschalten
#   2. diesen Fork nach /opt/omega-research holen bzw. aktualisieren
#   3. das Image omega-research bauen (dauert beim ersten Mal 20–40 Minuten)
#   4. die drei Schlüssel verdeckt abfragen (werden nicht angezeigt und nicht im Verlauf gespeichert)
#   5. den Bot als Container "omega" starten, mit automatischem Neustart nach einem Server-Neustart
# Erneut ausführen = aktualisieren und neu starten (Gedächtnis bleibt erhalten).
#
# Der Container heißt "omega" und nutzt die Volumes omega-memory und omega-state. Ein Bot mit
# anderem Containernamen auf demselben Server bleibt davon unberührt.

set -euo pipefail

ZIEL="${OMEGA_ZIEL:-/opt/omega-research}"
REPO=https://github.com/Erikiss/omega-default.git
IMAGE=omega-research
NAME=omega

if [[ "$(id -u)" -ne 0 ]]; then
    echo "Bitte mit sudo starten: sudo bash $0" >&2
    exit 1
fi

echo "== 1/5 Docker und git"
if ! command -v docker >/dev/null || ! command -v git >/dev/null; then
    apt-get update -q
    DEBIAN_FRONTEND=noninteractive apt-get install -y -q docker.io git
fi
systemctl enable --now docker >/dev/null 2>&1 || echo "Hinweis: Docker-Dienst nicht über systemctl eingeschaltet." >&2

echo "== 2/5 Fork nach ${ZIEL}"
if [[ -d "${ZIEL}/.git" ]]; then
    git -C "${ZIEL}" fetch -q origin main
    git -C "${ZIEL}" checkout -q main
    git -C "${ZIEL}" reset -q --hard origin/main
else
    git clone -q --depth 1 "${REPO}" "${ZIEL}"
fi
cd "${ZIEL}"
git log --oneline -1

echo "== 3/5 Image ${IMAGE} bauen (beim ersten Mal 20–40 Minuten, Ausgabe in /var/log/omega-research-build.log)"
if ! docker build -t "${IMAGE}" . >/var/log/omega-research-build.log 2>&1; then
    echo "Bau fehlgeschlagen. Letzte Zeilen:" >&2
    tail -30 /var/log/omega-research-build.log >&2
    exit 1
fi

echo "== 4/5 Schlüssel (Eingabe bleibt unsichtbar, danach Enter)"
frage() {
    local var="$1" text="$2"
    if [[ -z "${!var:-}" ]]; then
        read -r -s -p "${text}: " "${var?}"
        echo
    fi
    if [[ -z "${!var}" ]]; then
        echo "${var} fehlt." >&2
        exit 1
    fi
    export "${var?}"
}
frage TG_BOT_TOKEN          "Telegram-Token des Forschungs-Bots (von @BotFather)"
frage RESEARCH_LEDGER_TOKEN "GitHub-Schlüssel, nur Lesen von Erikiss/research-ledger (beginnt mit github_pat_)"
frage ANTHROPIC_API_KEY     "Claude-API-Schlüssel (beginnt mit sk-ant-)"

echo "== 5/5 Bot starten"
./scripts/omega start -p Anthropic -t telegram -d "${IMAGE}"
docker update --restart unless-stopped "${NAME}" >/dev/null

sleep "${OMEGA_WARTEN:-20}"
if [[ "$(docker inspect -f '{{.State.Running}}' "${NAME}")" != "true" ]]; then
    echo "Der Container läuft nicht. Log:" >&2
    docker logs --tail 40 "${NAME}" >&2
    exit 1
fi

cat <<EOF

Fertig. Der Bot läuft als Container ${NAME} und startet nach einem Server-Neustart von selbst.

Anmeldecode für Telegram (dem Bot privat schreiben: /auth <Code>):
  $(docker exec "${NAME}" printenv OMEGA_AUTH_SECRET)

Nützlich:
  sudo docker logs -f ${NAME}            Log ansehen (Strg+C beendet nur die Anzeige)
  sudo docker restart ${NAME}            neu starten
  sudo bash $0                           aktualisieren (nach Änderungen im Fork)
EOF
