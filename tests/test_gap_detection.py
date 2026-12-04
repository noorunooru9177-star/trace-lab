"""Tests for Gemini-mocked note analysis, gap detection, multi-turn follow-up, comparison, and reproducibility."""

from fastapi.testclient import TestClient

from app.services.gemini_service import gemini_service


def test_hackathon_metal_wire_workflow_and_gap_detection(client: TestClient, monkeypatch):
    demo_notes = (
        "Today I tested a metal wire. Initial resistance was 4.2 ohms. "
        "I measured it three times at room temperature. The readings changed slightly."
    )

    def mock_generate_json(prompt: str, system_instruction: str, **_kwargs):
        if "Experiment Understanding Agent" in system_instruction:
            return {
                "title": "Measuring the resistance of a metal wire",
                "category": "Physics",
                "objective": None,
                "materials": [{"name": "metal wire", "specification": None, "confirmed": True, "inferred": False}],
                "equipment": [],
                "quantities": [
                    {
                        "item": "Initial electrical resistance",
                        "value": 4.2,
                        "unit": "ohms",
                        "raw_text": "4.2 ohms",
                        "trial": "1",
                        "confirmed": True,
                        "inferred": False,
                        "ambiguous": False,
                    }
                ],
                "conditions": {"temperature": "room temperature"},
                "experiment_date": "today",
                "procedure": ["Measured resistance of metal wire three times at room temperature."],
                "observations": ["The readings changed slightly across three trials."],
                "results": [],
                "inferred_notes": ["[Inferred] Likely measuring electrical resistance of a metallic conductor."],
                "safety_notes": [],
                "assistant_summary": "Recorded initial resistance of 4.2 ohms. Wire material, dimensions, exact temperature, and trial readings are missing.",
            }
        if "Gap Detection Agent" in system_instruction:
            return {
                "gaps": [
                    {
                        "field": "materials",
                        "issue_type": "incomplete",
                        "severity": "critical",
                        "description": "Wire material composition and dimensions (length, gauge/diameter) are missing.",
                        "suggested_question": "What is the wire material (e.g., copper, nichrome) and its length and diameter/gauge?",
                    },
                    {
                        "field": "quantities",
                        "issue_type": "ambiguous",
                        "severity": "critical",
                        "description": "Only the initial reading (4.2 ohms) is documented; readings for trials 2 and 3 are missing.",
                        "suggested_question": "What were the exact numeric readings (in ohms) for all three trials?",
                    },
                ]
            }
        if "Follow-up Agent" in system_instruction:
            return {
                "objective": "Measure electrical resistance of a copper wire across repeated trials.",
                "materials": [{"name": "Copper wire", "specification": "28 AWG, 1.5 m", "confirmed": True, "inferred": False}],
                "quantities": [
                    {"item": "Trial 1 resistance", "value": 4.2, "unit": "ohms", "confirmed": True, "inferred": False, "ambiguous": False},
                    {"item": "Trial 2 resistance", "value": 4.25, "unit": "ohms", "confirmed": True, "inferred": False, "ambiguous": False},
                    {"item": "Trial 3 resistance", "value": 4.23, "unit": "ohms", "confirmed": True, "inferred": False, "ambiguous": False},
                ],
                "conditions": {"temperature": "22.5 °C"},
                "experiment_date": "2026-11-26",
                "observations": ["Trial readings were 4.20 Ω, 4.25 Ω, and 4.23 Ω at 22.5 °C."],
                "answered_question_ids": [1, 2, 3],
                "assistant_reply": "Recorded copper wire (28 AWG, 1.5 m), 22.5 °C, and all three trial readings.",
            }
        if "Reproducibility Evaluation Agent" in system_instruction:
            return {
                "reproducibility_concerns": ["Equipment model and calibration accuracy are still undocumented."],
                "suggested_improvements": ["Record the multimeter model and tolerance."],
            }
        if "Scientific Reasoning & Comparison Agent" in system_instruction:
            return {
                "summary": "Experiment #1 tests copper wire resistance while Experiment #2 tests nichrome wire.",
                "similarities": ["Both measure electrical resistance in ohms."],
                "differences": ["Wire material and measured resistance values differ."],
                "scientific_notes": ["[Hypothesis] Higher resistance in nichrome is consistent with higher electrical resistivity."],
            }
        return {}

    monkeypatch.setattr(gemini_service, "generate_json", mock_generate_json)

    # 1. Analyze messy demo notes
    analyze_res = client.post("/api/ai/analyze", json={"notes": demo_notes, "session_id": "demo-s1"})
    assert analyze_res.status_code == 200
    payload = analyze_res.json()
    exp = payload["experiment"]
    exp_id = exp["id"]

    assert exp["original_notes"] == demo_notes
    assert exp["quantities"][0]["value"] == 4.2
    assert exp["quantities"][0]["unit"] == "ohms"
    assert payload["gap_analysis"]["completeness_score"] < 80.0
    assert len(exp["questions"]) >= 3

    # 2. Multi-turn follow-up updates the SAME experiment
    followup_res = client.post(
        "/api/ai/follow-up",
        json={
            "experiment_id": exp_id,
            "session_id": "demo-s1",
            "question_id": exp["questions"][0]["id"],
            "answer": "Objective was to measure electrical resistance. Copper wire 28 AWG, 1.5 m, at 22.5 °C on 2026-11-26. Trials: 4.20, 4.25, 4.23 ohms.",
        },
    )
    assert followup_res.status_code == 200
    updated_exp = followup_res.json()["experiment"]
    assert updated_exp["id"] == exp_id
    assert updated_exp["completeness_score"] > exp["completeness_score"]
    assert updated_exp["original_notes"] == demo_notes

    # 3. Reproducibility check
    repro_res = client.post(f"/api/analysis/reproducibility/{exp_id}")
    assert repro_res.status_code == 200
    repro_data = repro_res.json()
    assert "not a guarantee of scientific reproducibility" in repro_data["assessment_disclaimer"].lower()

    # 4. Create second experiment & compare
    exp2 = client.post(
        "/api/experiments",
        json={
            "title": "Nichrome Wire Resistance Test",
            "category": "Physics",
            "objective": "Measure resistance of nichrome wire",
            "materials": [{"name": "Nichrome wire", "specification": "28 AWG, 1.5 m"}],
            "quantities": [{"item": "Resistance", "value": 18.4, "unit": "ohms"}],
            "conditions": {"temperature": "22.5 °C"},
        },
    ).json()

    cmp_res = client.post(
        "/api/analysis/compare",
        json={"experiment_id_a": exp_id, "experiment_id_b": exp2["id"]},
    )
    assert cmp_res.status_code == 200
    cmp_data = cmp_res.json()
    assert cmp_data["experiment_a_id"] == exp_id
    assert cmp_data["experiment_b_id"] == exp2["id"]
    assert len(cmp_data["measurement_comparison"]) >= 2


def test_memory_search_and_chat_with_mocked_gemini(client: TestClient, monkeypatch):
    created = client.post(
        "/api/experiments",
        json={
            "title": "Acid Titration Run 3",
            "category": "Chemistry",
            "quantities": [{"item": "Hydrochloric acid", "value": 5.0, "unit": "mL"}],
            "conditions": {"temperature": "24.1 °C"},
            "original_notes": "Added 5 mL HCl at 24.1 C.",
        },
    ).json()

    monkeypatch.setattr(
        gemini_service,
        "generate_text",
        lambda prompt, system_instruction, **_kw: f"In Experiment #{created['id']}, the recorded temperature was 24.1 °C.",
    )

    mem_res = client.post("/api/memory/search", json={"query": "What temperature did I record in Experiment 1?"})
    assert mem_res.status_code == 200
    assert "24.1 °C" in mem_res.json()["answer"]
    assert len(mem_res.json()["matched_experiments"]) >= 1

    def mock_run_with_tools(contents, system_instruction, tool_declarations, tool_executor, **_kw):
        tool_result = tool_executor("get_experiment", {"experiment_id": created["id"]})
        assert tool_result["id"] == created["id"]
        return f"Experiment #{created['id']} recorded 5.0 mL at 24.1 °C.", ["get_experiment"]

    monkeypatch.setattr(gemini_service, "run_with_tools", mock_run_with_tools)
    chat_res = client.post(
        "/api/ai/chat",
        json={"message": "Summarize my acid titration experiment.", "session_id": "s-chat-1"},
    )
    assert chat_res.status_code == 200
    assert "get_experiment" in chat_res.json()["tool_calls_executed"]
