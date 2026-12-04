"""Tests for JSON and PDF report generation and download safety."""

from fastapi.testclient import TestClient


def test_generate_and_download_pdf_report_with_warnings(client: TestClient):
    exp = client.post(
        "/api/experiments",
        json={
            "title": "Acid Heating Observation",
            "materials": [{"name": "acid"}],
            "quantities": [{"item": "Acid volume", "value": 5, "unit": "mL"}],
            "conditions": {"temperature": "heated"},
            "original_notes": "Added 5 ml of acid and heated the solution.",
        },
    ).json()
    exp_id = exp["id"]

    rep_res = client.post(f"/api/reports/{exp_id}", json={"report_type": "pdf"})
    assert rep_res.status_code == 201
    rep_data = rep_res.json()

    # Missing information warnings must NEVER be removed
    assert len(rep_data["missing_information_warnings"]) > 0
    assert rep_data["report"]["report_type"] == "pdf"
    report_id = rep_data["report"]["id"]

    # Retrieve metadata
    meta_res = client.get(f"/api/reports/{report_id}")
    assert meta_res.status_code == 200
    assert meta_res.json()["id"] == report_id

    # Download actual PDF and verify %PDF header
    dl_res = client.get(f"/api/reports/{report_id}/download")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/pdf"
    assert dl_res.content.startswith(b"%PDF")
