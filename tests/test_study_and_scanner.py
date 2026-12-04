"""Tests for Handwritten Lab Scanner, Universal Study Assistant, Multilingual Pipeline, and Study Tools."""

import json
from fastapi.testclient import TestClient

from app.services.gemini_service import gemini_service


def test_handwritten_lab_scanner_and_upload_validation(client: TestClient, monkeypatch):
    def mock_generate_json(prompt: str, system_instruction: str, attachments=None, **_kw):
        if "Handwritten Lab Notes Scanner" in system_instruction:
            assert attachments and attachments[0][1] == "image/png"
            return {
                "extracted_original_text": "Added 5 ml HCl acid. Temp was [UNCLEAR: smudged digit] C. Measured voltag = 3.2 V.",
                "corrected_text": "Added 5 mL HCl (hydrochloric acid). Temperature was [UNCLEAR: smudged digit] °C. Measured voltage = 3.2 V.",
                "spelling_grammar_errors": [
                    {"original": "voltag", "corrected": "voltage", "explanation": "Spelling error."}
                ],
                "unclear_handwriting_flags": ["Temperature digit smudged before °C; confirm exact reading."],
                "terminology_issues": [
                    {"term": "ml", "suggested_term": "mL", "reason": "Standard SI capitalization for milliliters."}
                ],
            }
        if "Experiment Understanding Agent" in system_instruction:
            return {
                "title": "HCl Voltage Observation",
                "category": "Chemistry",
                "objective": "Measure cell voltage after adding HCl.",
                "materials": [{"name": "HCl", "specification": None, "confirmed": True, "inferred": False}],
                "equipment": [],
                "quantities": [{"item": "HCl volume", "value": 5, "unit": "mL", "confirmed": True, "inferred": False}],
                "conditions": {"temperature": "[UNCLEAR: smudged digit] °C"},
                "experiment_date": None,
                "procedure": ["Added 5 mL HCl and measured voltage."],
                "observations": ["Measured voltage = 3.2 V."],
                "results": [],
                "inferred_notes": [],
                "safety_notes": [],
                "assistant_summary": "Scanned lab notes and created experiment record.",
            }
        return {"gaps": []}

    monkeypatch.setattr(gemini_service, "generate_json", mock_generate_json)

    # Reject disallowed MIME type
    bad_res = client.post(
        "/api/lab/scan",
        files={"file": ("script.sh", b"#!/bin/bash", "application/x-sh")},
    )
    assert bad_res.status_code == 400

    # Valid PNG scan + auto-create experiment
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    res = client.post(
        "/api/lab/scan",
        files={"file": ("lab_page.png", png_bytes, "image/png")},
        data={
            "notes": "Page 4",
            "language_json": json.dumps({"output_language": "English"}),
            "create_experiment": "true",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["scan"]["filename"] == "lab_page.png"
    assert len(body["scan"]["unclear_handwriting_flags"]) == 1
    assert body["created_experiment_id"] is not None

    # Verify original scanned text is preserved on the created experiment
    exp = client.get(f"/api/experiments/{body['created_experiment_id']}").json()
    assert "[UNCLEAR: smudged digit]" in exp["original_notes"]


def test_universal_study_workflows_multilingual_edit_and_pdf_export(client: TestClient, monkeypatch):
    def mock_generate_json(prompt: str, system_instruction: str, **_kw):
        if "Universal Study Assistant" in system_instruction:
            assert "Telugu" in prompt
            return {
                "title": "Ohm's Law & Quadratic Worksheet",
                "subject": "Physics & Mathematics",
                "topic": "Ohm's Law and Quadratic Equations",
                "detected_workflow": "mixed",
                "extracted_original_text": "Q1: Find I when V=10V, R=2 ohms. Student Ans: I = 20 A.\nQ2: Solve x^2 - 5x + 6 = 0.",
                "detected_questions": [
                    {
                        "id": 1,
                        "question_text": "Find current I when V = 10 V and R = 2 ohms.",
                        "student_answer": "I = 20 A",
                        "status": "incorrect",
                        "is_correct": False,
                        "step_by_step_solution": ["Use Ohm's law I = V / R", "I = 10 / 2 = 5 A"],
                        "concept_explanation": "Current (I) is voltage (V) divided by resistance (R).",
                        "formulas_used": ["I = V / R"],
                        "final_answer": "5 A",
                        "detected_mistakes": ["Multiplied V * R instead of dividing V / R."],
                        "corrected_answer": "I = 5 A",
                    },
                    {
                        "id": 2,
                        "question_text": "Solve x^2 - 5x + 6 = 0.",
                        "student_answer": None,
                        "status": "solved",
                        "is_correct": None,
                        "step_by_step_solution": ["Factorize: (x - 2)(x - 3) = 0", "x = 2 or x = 3"],
                        "concept_explanation": "Quadratic factorization.",
                        "formulas_used": ["(x - a)(x - b) = 0"],
                        "final_answer": "x = 2, 3",
                        "detected_mistakes": [],
                        "corrected_answer": None,
                    },
                ],
                "detected_mistakes": ["Q1: Multiplied V and R instead of V / R."],
                "unclear_segments": [],
                "final_corrected_notes": "Ohm's Law prakaram I = V / R. V = 10 V, R = 2 ohms kabatti I = 5 A.",
            }
        if "Universal Study Tools" in system_instruction:
            if "Practice Question:" in prompt:
                return {
                    "is_correct": True,
                    "status": "correct",
                    "score_percent": 100,
                    "what_is_good": ["Correct formula I = V / R applied."],
                    "what_needs_correction": [],
                    "hint_or_next_step": "Proceed to power calculation P = V * I.",
                    "worked_solution": ["I = 10 / 2 = 5 A"],
                    "feedback_summary": "Accurate calculation and correct SI unit (A).",
                }
            if "multiple-choice quiz questions" in prompt:
                return {
                    "quiz": [
                        {
                            "id": 1,
                            "question": "According to Ohm's Law, I equals:",
                            "options": ["V * R", "V / R", "R / V", "V + R"],
                            "correct_index": 1,
                            "explanation": "I = V / R.",
                        }
                    ]
                }
            if "revision flashcards" in prompt:
                return {"flashcards": [{"id": 1, "front": "Ohm's Law", "back": "V = I * R", "hint": "Linear V-I"}]}
            return {
                "simple_explanation": "Voltage pushes current through resistance.",
                "key_intuition": "Water pressure through a pipe.",
                "formulas_or_rules": ["V = I * R"],
                "worked_example": "10V / 2 ohms = 5 A",
                "common_pitfalls": ["Multiplying V and R for current."],
            }
        return {}

    monkeypatch.setattr(gemini_service, "generate_json", mock_generate_json)
    monkeypatch.setattr(
        gemini_service,
        "generate_text",
        lambda prompt, **_kw: "Grounded PDF answer: Ohm's law states V = I * R.",
    )

    lang_cfg = {
        "input_language": "English",
        "output_language": "Telugu",
        "retain_english_terms": True,
        "writing_style": "transliterated",
        "translation_mode": False,
    }
    res = client.post(
        "/api/study/process",
        data={
            "notes": "Q1: Find I when V=10V, R=2 ohms. Student Ans: I = 20 A.\nQ2: Solve x^2 - 5x + 6 = 0.",
            "language_json": json.dumps(lang_cfg),
        },
    )
    assert res.status_code == 201
    record = res.json()
    study_id = record["id"]
    assert record["detected_workflow"] == "mixed"
    assert record["detected_questions"][0]["status"] == "incorrect"
    assert record["detected_questions"][0]["student_answer"] == "I = 20 A"
    assert record["detected_questions"][1]["status"] == "solved"

    # Edit reviewed result before saving
    patch_res = client.patch(
        f"/api/study/{study_id}",
        json={"final_corrected_notes": "Updated by student: I = V / R = 5 A; roots x = 2, 3."},
    )
    assert patch_res.status_code == 200
    assert "Updated by student" in patch_res.json()["final_corrected_notes"]

    # Export Study PDF
    pdf_meta = client.post(f"/api/study/{study_id}/export-pdf").json()
    dl_res = client.get(pdf_meta["download_url"])
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/pdf"
    assert dl_res.content.startswith(b"%PDF")

    # Study Tools: Quiz, Flashcards, Practice, PDF Q&A
    quiz_res = client.post("/api/study/tools/quiz", json={"study_record_id": study_id, "count": 1})
    assert quiz_res.status_code == 200
    assert quiz_res.json()["quiz"][0]["correct_index"] == 1

    fc_res = client.post("/api/study/tools/flashcards", json={"study_record_id": study_id, "count": 1})
    assert fc_res.status_code == 200
    assert fc_res.json()["flashcards"][0]["front"] == "Ohm's Law"

    practice_res = client.post(
        "/api/study/tools/practice",
        json={"question": "Find I for V=10V, R=2 ohms", "student_attempt": "I = 10/2 = 5 A", "study_record_id": study_id},
    )
    assert practice_res.status_code == 200
    assert practice_res.json()["is_correct"] is True

    pdf_ask_res = client.post(
        "/api/study/pdf/ask",
        data={"question": "What formula is stated?", "study_record_id": str(study_id)},
    )
    assert pdf_ask_res.status_code == 200
    assert "V = I * R" in pdf_ask_res.json()["ai_response"]
