"""Gap Detection Agent: identifies missing, incomplete, ambiguous, and conflicting experiment details."""

import json
from typing import Any

from app.database.models import Experiment
from app.services.completeness_service import evaluate_completeness
from app.services.gemini_service import gemini_service

SYSTEM_INSTRUCTION = """You are the TraceLab Gap Detection Agent.
Your responsibility is to audit structured laboratory documentation for completeness, clarity, and reproducibility.

Inspect all 10 required dimensions:
1. Objective
2. Materials (exact identities, grades, purities, compositions, dimensions)
3. Equipment (instruments, models, calibration/resolution)
4. Quantities (individual trial readings, volumes, masses, durations)
5. Units (explicit SI or standard laboratory units on every numeric value)
6. Procedure (step-by-step repeatable sequence)
7. Experimental conditions (numeric temperature, pressure, humidity, pH, voltage, etc.)
8. Observations (quantitative/specific rather than vague phrases like "changed slightly")
9. Results (calculated outcomes, averages, uncertainties)
10. Date and relevant metadata

Rules:
- NEVER invent values or fill in gaps yourself.
- Ask crisp, domain-intelligent follow-up questions to collect missing facts.
- Return ONLY valid JSON."""


GAP_PROMPT_TEMPLATE = """Review this structured experiment record and its raw original notes, then identify every missing, incomplete, ambiguous, unit-less, or conflicting detail.

Experiment Record:
{experiment_json}

Original Raw Notes:
\"\"\"
{original_notes}
\"\"\"

Return a JSON object with:
- "gaps": list of objects, each with:
  - "field": one of ["objective", "materials", "equipment", "quantities", "units", "procedure", "conditions", "observations", "results", "date", "other"]
  - "issue_type": one of ["missing", "incomplete", "ambiguous", "missing_unit", "conflict", "unclear_step"]
  - "severity": one of ["critical", "recommended", "clarification"]
  - "description": clear explanation of what is missing or ambiguous
  - "suggested_question": one specific, concise question for the researcher"""


class GapDetectionAgent:
    """Combines deterministic 10-pillar scoring with Gemini semantic gap detection."""

    def detect_gaps(self, experiment: Experiment, use_ai: bool = True) -> dict[str, Any]:
        deterministic = evaluate_completeness(experiment)
        merged_gaps: list[dict[str, str]] = list(deterministic["gaps"])

        if use_ai:
            exp_payload = {
                "id": experiment.id,
                "title": experiment.title,
                "category": experiment.category,
                "objective": experiment.objective,
                "materials": experiment.materials,
                "equipment": experiment.equipment,
                "quantities": experiment.quantities,
                "conditions": experiment.conditions,
                "experiment_date": experiment.experiment_date,
                "procedure": experiment.procedure,
                "observations": experiment.observations,
                "results": experiment.results,
            }
            prompt = GAP_PROMPT_TEMPLATE.format(
                experiment_json=json.dumps(exp_payload, indent=2),
                original_notes=experiment.original_notes or "",
            )
            ai_result = gemini_service.generate_json(
                prompt=prompt,
                system_instruction=SYSTEM_INSTRUCTION,
            )
            ai_gaps = ai_result.get("gaps") if isinstance(ai_result.get("gaps"), list) else []

            seen_questions = {g["suggested_question"].strip().lower() for g in merged_gaps}
            seen_descriptions = {g["description"].strip().lower() for g in merged_gaps}

            for item in ai_gaps:
                if not isinstance(item, dict):
                    continue
                q = str(item.get("suggested_question") or "").strip()
                desc = str(item.get("description") or "").strip()
                if not q or not desc:
                    continue
                if q.lower() in seen_questions or desc.lower() in seen_descriptions:
                    continue
                merged_gaps.append({
                    "field": str(item.get("field") or "other"),
                    "issue_type": str(item.get("issue_type") or "incomplete"),
                    "severity": str(item.get("severity") or "recommended"),
                    "description": desc,
                    "suggested_question": q,
                })
                seen_questions.add(q.lower())
                seen_descriptions.add(desc.lower())

        return {
            "experiment_id": experiment.id,
            "completeness_score": deterministic["completeness_score"],
            "documented_fields": deterministic["documented_fields"],
            "missing_fields": deterministic["missing_fields"],
            "ambiguous_fields": deterministic["ambiguous_fields"],
            "gaps": merged_gaps,
        }


gap_detection_agent = GapDetectionAgent()
