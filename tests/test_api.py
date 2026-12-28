import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import api


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DATA_DIR", tmp_path)
    return TestClient(api.app)


def picture() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(buffer, "PNG")
    return buffer.getvalue()


def add(client, **details):
    body = {"paper_type": "bill", "shop": "Dummy Power"} | details
    return client.post("/papers", data={"paper": json.dumps(body)},
                       files={"file": ("../../evil.png", picture())})


def test_full_life_of_a_paper(client, tmp_path):
    saved = add(client, amount="900.00", due_date="2020-01-01", due_date_source="written").json()
    url = f"/papers/{saved['id']}"
    assert client.get(url + "/file").content == picture()
    assert len(client.get("/upcoming").json()) == 1

    assert client.patch(url + "/paid", json={"is_paid": True}).json()["is_paid"] is True
    assert client.get("/upcoming").json() == []

    edited = client.put(url, json={"paper_type": "bill", "shop": "New Name"}).json()
    assert edited["shop"] == "New Name"
    assert edited["original_file"] == saved["original_file"]

    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert list((tmp_path / "files").iterdir()) == []


def test_file_name_from_outside_is_not_used(client, tmp_path):
    name = add(client).json()["original_file"]
    assert "evil" not in name and (tmp_path / "files" / name).exists()


def test_reading_a_file_saves_nothing(client, tmp_path):
    response = client.post("/read", files={"file": ("blank.png", picture())})
    assert response.status_code == 200 and "couldn't find any words" in response.json()["problem"]
    assert client.get("/papers").json() == []
    assert not (tmp_path / "files").exists()


def test_bad_uploads_are_refused(client):
    assert client.post("/read", files={"file": ("a.exe", b"x")}).status_code == 415
    assert client.post("/read", files={"file": ("a.pdf", b"not a pdf")}).status_code == 422
    assert client.post("/read", files={"file": ("a.png", b"")}).status_code == 422


def test_date_without_source_is_refused(client):
    assert add(client, due_date="2027-01-01").status_code == 422


def test_search_and_filter(client):
    add(client, item="Fridge", shop="Dummy Electronics", paper_type="receipt")
    add(client, item="Electricity")
    assert len(client.get("/papers", params={"search": "electronics fridge"}).json()) == 1
    assert client.get("/papers", params={"search": "%"}).json() == []
    assert len(client.get("/papers", params={"paper_type": "bill"}).json()) == 1


def test_other_websites_are_blocked(client):
    assert client.get("/papers", headers={"origin": "https://bad.example"}).status_code == 403
