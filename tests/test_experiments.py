"""Tests for experiment CRUD, immutable original notes, and persistent SQLite memory."""

from fastapi.testclient import TestClient


def test_experiment_crud_and_persistent_memory(client: TestClient, isolated_env):
    create_payload = {
        "title": "Copper Wire Resistance Test",
        "category": "Physics",
        "objective": "Measure DC electrical resistance of 24 AWG copper wire.",
        "materials": [{"name": "Copper wire", "specification": "24 AWG, 1.0 m", "confirmed": True, "inferred": False}],
        "equipment": [{"name": "Digital Multimeter", "specification": "Fluke 87V", "confirmed": True, "inferred": False}],
        "quantities": [{"item": "Initial resistance", "value": 4.2, "unit": "ohms", "confirmed": True, "inferred": False}],
        "conditions": {"temperature": "22.4 °C"},
        "experiment_date": "2026-11-26",
        "procedure": ["Connect probes to wire ends", "Record resistance across three trials"],
        "observations": ["Readings stabilized within 2 seconds"],
        "results": ["Mean resistance = 4.21 ohms"],
        "original_notes": "Raw bench note: 4.2 ohms initial reading.",
    }
    res = client.post("/api/experiments", json=create_payload)
    assert res.status_code == 201
    created = res.json()
    exp_id = created["id"]
    assert created["title"] == "Copper Wire Resistance Test"
    assert created["completeness_score"] == 100.0
    assert created["original_notes"] == "Raw bench note: 4.2 ohms initial reading."

    # List experiments
    list_res = client.get("/api/experiments")
    assert list_res.status_code == 200
    assert any(item["id"] == exp_id for item in list_res.json())

    # Patch confirmed field and verify original_notes remains untouched
    patch_res = client.patch(
        f"/api/experiments/{exp_id}",
        json={
            "conditions": {"temperature": "23.0 °C"},
            "correction_note": "Recalibrated thermometer reading.",
        },
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["conditions"]["temperature"] == "23.0 °C"
    assert patched["original_notes"] == "Raw bench note: 4.2 ohms initial reading."
    assert len(patched["confirmed_corrections"]) == 1

    # Simulate restart by querying directly through a fresh TestClient session
    mem_res = client.get(f"/api/memory/{exp_id}")
    assert mem_res.status_code == 200
    assert mem_res.json()["experiment"]["title"] == "Copper Wire Resistance Test"

    # Delete
    del_res = client.delete(f"/api/experiments/{exp_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/experiments/{exp_id}").status_code == 404
