"""Scientific Reasoning & Comparison Agent: explains observations, uncertainty, and differences responsibly."""

import json
from typing import Any
from sqlalchemy.orm import Session

from app.services.gemini_service import gemini_service
from app.tools.analysis_tools import compare_experiments_tool

COMPARE_SYSTEM_INSTRUCTION = """You are the TraceLab Scientific Reasoning & Comparison Agent.
Compare two stored laboratory experiments strictly based on their documented records.

Rules:
- Separate recorded facts from hypotheses/possible explanations.
- Highlight measurement differences, unit discrepancies, missing controls, and condition variations.
- Mention uncertainty and never claim a result is scientifically proven without sufficient evidence.
- Return ONLY valid JSON."""


class ScientificReasoningAgent:
    """Provides responsible scientific explanations and structured experiment comparisons."""

    def compare(self, db: Session, experiment_id_a: int, experiment_id_b: int) -> dict[str, Any]:
        structural = compare_experiments_tool(db, experiment_id_a, experiment_id_b)
        if "error" in structural:
            return structural

        prompt = (
            "Compare these two stored experiments and provide scientific reasoning.\n\n"
            f"Structural comparison data:\n{json.dumps(structural, indent=2)}\n\n"
            "Return JSON with:\n"
            '- "summary": concise 2-3 sentence comparison summary\n'
            '- "similarities": list of confirmed similarities\n'
            '- "differences": list of confirmed differences\n'
            '- "scientific_notes": list of careful scientific observations, potential confounding factors, '
            "and uncertainty notes (labeling hypotheses clearly as hypotheses)"
        )
        ai_comparison = gemini_service.generate_json(
            prompt=prompt,
            system_instruction=COMPARE_SYSTEM_INSTRUCTION,
        )

        return {
            "experiment_a_id": structural["experiment_a_id"],
            "experiment_a_title": structural["experiment_a_title"],
            "experiment_b_id": structural["experiment_b_id"],
            "experiment_b_title": structural["experiment_b_title"],
            "summary": str(ai_comparison.get("summary") or "Comparison completed."),
            "similarities": ai_comparison.get("similarities") or structural["similarities"],
            "differences": ai_comparison.get("differences") or structural["differences"],
            "measurement_comparison": structural["measurement_comparison"],
            "missing_info_comparison": structural["missing_info_comparison"],
            "scientific_notes": ai_comparison.get("scientific_notes") or [],
        }


scientific_reasoning_agent = ScientificReasoningAgent()
