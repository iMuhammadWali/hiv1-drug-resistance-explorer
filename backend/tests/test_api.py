# The HTTP API, through FastAPI's TestClient.

import pytest
from fastapi.testclient import TestClient

import app.main
from app.main import MAX_BODY_BYTES, app as api
from app.pipeline.analyze import analyze
from tests.conftest import SAMPLES

client = TestClient(api)
ORIGIN = "http://localhost:5173"


def sample(*parts: str) -> str:
    return SAMPLES.joinpath(*parts).read_text(encoding="utf-8")


def post(fasta, **kwargs):
    return client.post("/analyze", json={"fasta": fasta}, **kwargs)


def test_patient_001_returns_the_analysis():
    text = sample("altered", "K03455_patient_001.fasta")
    response = post(text)
    assert response.status_code == 200
    assert response.json() == analyze(text)


def test_bad_character_is_422_with_the_parse_message():
    response = post(sample("altered", "AF013426_digit.fasta"))
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid character '7' at position 51."}


def test_frameshift_is_422_with_the_qc_message():
    response = post(sample("altered", "K03455_patient_001_frameshift.fasta"))
    assert response.status_code == 422
    assert response.json() == {"detail": "Likely frameshift near RT position 119."}


def test_oversized_body_is_413():
    response = post("A" * (MAX_BODY_BYTES + 1))
    assert response.status_code == 413
    assert response.json() == {"detail": "File too large."}


@pytest.mark.parametrize("body", [b"not json", b'{"sequence": "ACGT"}', b'{"fasta": 42}'])
def test_malformed_request_is_422(body):
    response = client.post("/analyze", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422 and "detail" in response.json()


def test_unexpected_error_is_500_without_details(monkeypatch, caplog):
    def broken(_):
        raise RuntimeError("secret internals")
    monkeypatch.setattr(app.main, "analyze", broken)
    response = post(">x\nACGT\n")
    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong analysing this sequence."}
    assert "secret internals" in caplog.text  # logged on the server, not sent


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
def test_cors_allows_the_vite_dev_origin(origin):
    response = post(sample("altered", "K03455_patient_001.fasta"), headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin
    preflight = client.options("/analyze", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin


def test_cors_refuses_other_origins():
    response = client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_health():
    response = client.get("/health")
    assert response.status_code == 200 and response.json() == {"status": "ok"}
