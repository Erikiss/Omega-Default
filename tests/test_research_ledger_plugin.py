import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN = REPO_ROOT / "plugins" / "research_ledger" / "research_ledger.py"

DIGEST = {
    "schema": "research-ledger.digest/2", "day": "2026-12-10", "window_days": 2,
    "head": "31b5a1488c429967", "records": 9201,
    "by_monitor": {"discord": 2, "journalwatch": 1},
    "by_relevance": {"3": 1, "2": 1, "1": 0, "0": 1, "unassessed": 1},
    "anchors": [{"id": "anchor:e228", "title": "L33/E228", "status": "repliziert"}],
    "items": [
        {"id": "arxiv:2211.00593", "title": "Interpretability in the Wild", "url": "https://arxiv.org/abs/2211.00593",
         "published": "2022-11-01", "monitors": ["discord"],
         "assessment": {"relevance": 3, "testable": True, "relates_to": [], "reason": "Schaltkreis in GPT-2 small.",
                        "experiment": "Name-Mover-Köpfe ablatieren."}},
        {"id": "doi:10.3390/make8120436", "title": "Constrained Neural Unit Editing", "url": "https://doi.org/10.3390/make8120436",
         "published": "", "monitors": ["journalwatch"],
         "assessment": {"relevance": 2, "testable": True, "relates_to": ["anchor:e228"], "reason": "Nah an Ablation."}},
        {"id": "arxiv:2612.00001", "title": "", "url": "https://arxiv.org/abs/2612.00001", "published": "",
         "monitors": ["discord"], "assessment": None},
        {"id": "doi:10.1/x", "title": "Coal mines", "url": "https://doi.org/10.1/x", "published": "",
         "monitors": ["journalwatch"], "assessment": {"relevance": 0, "testable": False, "relates_to": [], "reason": "Kein Bezug."}},
    ],
}


@pytest.fixture
def plugin(monkeypatch, tmp_path):
    config = types.ModuleType("config")
    settings = {"memoryDirectory": str(tmp_path)}
    config.config_get_by_key = lambda key, default="": settings.get(key, default)
    monkeypatch.setitem(sys.modules, "config", config)
    monkeypatch.delenv("RESEARCH_LEDGER_TOKEN", raising=False)
    spec = importlib.util.spec_from_file_location("research_ledger_under_test", PLUGIN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.settings = settings
    return module


def digest():
    return json.loads(json.dumps(DIGEST))


def test_source_prefers_gateway_and_keeps_token_out_of_it(plugin, monkeypatch):
    monkeypatch.setenv("RESEARCH_LEDGER_TOKEN", "secret")
    url, headers = plugin.source("")
    assert url == plugin.GITHUB_URL and headers["Authorization"] == "Bearer secret"
    plugin.settings["GATEWAY_URL"] = "http://localhost:8080"
    assert plugin.source("") == ("http://localhost:8080/research-ledger/agent/research.json", {})
    assert plugin.source('"https://example.org/d.json"') == ("https://example.org/d.json", {})


def test_load_caches_and_rejects_other_json(plugin):
    calls = []
    first = plugin.load("u", now=0, fetch=lambda url, headers: calls.append(url) or digest())
    assert [i["nr"] for i in first["items"]] == [1, 2, 3, 4]
    plugin.load("u", now=60, fetch=lambda url, headers: calls.append(url) or digest())
    plugin.load("u", now=plugin.CACHE_SECONDS + 1, fetch=lambda url, headers: calls.append(url) or digest())
    assert calls == ["u", "u"]
    with pytest.raises(ValueError):
        plugin.load("other", now=0, fetch=lambda url, headers: {"message": "Not Found"})


def test_answers(plugin):
    loaded = plugin.load("u", now=0, fetch=lambda url, headers: digest())
    top = plugin.answer(loaded, "top")
    assert "1. Interpretability in the Wild (R3, prüfbar)" in top
    assert "Versuch: Name-Mover-Köpfe ablatieren." in top
    assert "Coal mines" not in top
    assert "2. Constrained Neural Unit Editing (R2, prüfbar, anchor:e228)" in plugin.answer(loaded, "anker")
    assert "https://doi.org/10.3390/make8120436" in plugin.answer(loaded, "2")
    assert "Constrained" in plugin.answer(loaded, "unit editing")
    assert "Constrained" in plugin.answer(loaded, "doi:10.3390/make8120436")
    assert "Kein Fund passt" in plugin.answer(loaded, "quantum")
    assert "discord: 2" in plugin.answer(loaded, "zahlen")
    assert "Coal mines" not in plugin.answer(loaded, "alle")


def test_finds_reports_an_unreachable_digest(plugin, monkeypatch):
    def down(url, headers):
        raise OSError("no route")
    monkeypatch.setattr(plugin, "_fetch", down)
    assert "nicht erreichbar (OSError)" in plugin.finds("top", "u")


def test_daily_message_goes_out_once_per_day(plugin):
    sent = []
    args = dict(url="u", sender=lambda chat, text: sent.append((chat, text)) or True, fetch=lambda u, h: digest())
    assert plugin.check(now=10_000, **args) == "gesendet"
    assert sent[0][0] == "" and sent[0][1].startswith("Forschungsfunde 2026-12-10")
    assert "Coal mines" not in sent[0][1] and "Constrained Neural Unit Editing" in sent[0][1]
    assert plugin.check(now=10_001, **args) == "wartet"
    assert plugin.check(now=20_000, **args) == "schon gesendet"
    newer = digest()
    newer["day"] = "2026-12-11"
    args["fetch"] = lambda u, h: newer
    assert plugin.check(now=30_000, **args) == "gesendet"
    assert len(sent) == 2


def test_daily_message_respects_switch_threshold_and_failed_send(plugin):
    sent = []
    args = dict(url="u", fetch=lambda u, h: digest())
    assert plugin.check(daily="aus", now=10_000, sender=lambda c, t: True, **args) == "aus"
    assert plugin.check(now=10_000, sender=lambda c, t: False, **args) == "nicht gesendet"
    assert plugin.check(now=10_000 + 301, min_relevance="3", chat="-1001",
                        sender=lambda c, t: sent.append((c, t)) or True, **args) == "gesendet"
    assert sent[0][0] == "-1001" and "Constrained" not in sent[0][1]


def test_send_uses_the_routed_form_only_for_a_group(plugin, monkeypatch):
    seen = []
    telegram = types.ModuleType("telegram")
    telegram.send_message = lambda text: seen.append(text) or True
    monkeypatch.setitem(sys.modules, "telegram", telegram)
    assert plugin._send("", "Forschungsfunde") and plugin._send("-1001", "Forschungsfunde")
    assert seen == ["Forschungsfunde", "[-1001] [] Forschungsfunde"]
