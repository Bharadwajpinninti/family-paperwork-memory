"""The online demo: separate visitors, and safe use of the cloud AI."""

import os
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import api, cloud_ai, extract_llm
from app.models import ExtractedPaper
from tests.test_api import add, picture

ANNA, RAVI = {"X-Visitor": "a" * 32}, {"X-Visitor": "b" * 32}


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setenv("PAPERWORK_ONLINE", "1")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(api, "DATA_DIR", tmp_path)
    monkeypatch.setattr(api, "sample_readings", {})
    monkeypatch.setattr(cloud_ai, "_used", {"day": None, "count": 0})
    monkeypatch.setattr(cloud_ai.time, "sleep", lambda _: None)


def reply(monkeypatch, *responses):
    """Pretend to be Groq. Returns the list of requests that were sent."""
    sent, waiting = [], list(responses)

    def post(url, **options):
        sent.append(options)
        response = waiting.pop(0)
        response.request = httpx.Request("POST", url)
        return response

    monkeypatch.setattr(cloud_ai.httpx, "post", post)
    return sent


def good(text='{"shop": "Dummy"}'):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def test_visitors_cannot_see_each_other(demo):
    anna, ravi = TestClient(api.app, headers=ANNA), TestClient(api.app, headers=RAVI)
    paper = add(anna).json()
    url = f"/papers/{paper['id']}"
    assert anna.get(url + "/file").content == picture()
    assert ravi.get("/papers").json() == []
    assert ravi.get(url + "/file").status_code == 404
    assert ravi.delete(url).status_code == 404
    assert len(anna.get("/papers").json()) == 1


@pytest.mark.parametrize("name", ["", "../../private_data", "A" * 32])
def test_bad_visitor_names_are_refused(demo, name):
    assert TestClient(api.app, headers={"X-Visitor": name}).get("/papers").status_code == 400


def test_old_visitors_are_removed(demo, tmp_path):
    add(TestClient(api.app, headers=ANNA))
    long_ago = time.time() - api.KEEP_VISITOR - 60
    os.utime(tmp_path / ("a" * 32), (long_ago, long_ago))
    TestClient(api.app, headers=RAVI).get("/papers")
    assert [folder.name for folder in tmp_path.iterdir()] == ["b" * 32]


def test_samples_are_read_only_once(demo, monkeypatch):
    calls = []
    def fake(path):
        calls.append(path)
        return {"details": ExtractedPaper(), "text": "x", "problem": None}
    monkeypatch.setattr(api, "read_paper", fake)
    client = TestClient(api.app, headers=ANNA)
    sample = next(api.SAMPLES.glob("*.jpg"))
    for _ in range(2):
        client.post("/read", files={"file": (sample.name, sample.read_bytes())})
        client.post("/read", files={"file": ("own.png", picture())})
    assert len(calls) == 3  # the sample once, the visitor's own file each time


def test_request_and_schema(demo, monkeypatch):
    sent = reply(monkeypatch, good())
    assert extract_llm.extract_careful("text").shop == "Dummy"
    schema = sent[0]["json"]["response_format"]["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["paper_type"]["type"] == ["null", "string"]


def test_busy_ai_is_tried_twice_then_explained(demo, monkeypatch):
    busy = [httpx.Response(429, headers={"retry-after": "1"}) for _ in range(2)]
    reply(monkeypatch, *busy)
    with pytest.raises(cloud_ai.AIProblem, match="busy"):
        extract_llm.extract_careful("text")


def test_daily_limit(demo, monkeypatch):
    monkeypatch.setattr(cloud_ai, "DAILY_LIMIT", 1)
    sent = reply(monkeypatch, good(), good())
    extract_llm.extract_careful("text")
    with pytest.raises(cloud_ai.AIProblem, match="for today"):
        extract_llm.extract_careful("text")
    assert len(sent) == 1


def test_errors_never_show_the_key(demo, monkeypatch):
    reply(monkeypatch, httpx.Response(401, text="bad key"))
    with pytest.raises(cloud_ai.AIProblem) as problem:
        extract_llm.extract_careful("text")
    assert "test-key" not in str(problem.value)


def test_mac_version_never_calls_the_cloud(monkeypatch):
    monkeypatch.delenv("PAPERWORK_ONLINE", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(cloud_ai.httpx, "post", lambda *a, **k: pytest.fail("used the cloud"))

    class LocalAI:
        def __init__(self, host, **_):
            assert host == "http://127.0.0.1:11434"

        def chat(self, **_):
            return type("R", (), {"message": type("M", (), {"content": '{"shop": "Local"}'})})

    monkeypatch.setattr(extract_llm.ollama, "Client", LocalAI)
    assert extract_llm.extract_careful("text").shop == "Local"
