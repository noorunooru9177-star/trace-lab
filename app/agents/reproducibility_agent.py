"""Reproducibility Evaluation Agent: assesses documentation completeness and reproducibility clarity."""

import json
from typing import Any
from sqlalchemy.orm import Session

from app.database.models import Experiment
from app.services.gemini_service import gemini_service
from app.tools.analysis_tools import evaluate_reproducibility_tool

SYSTEM_INSTRUCTION = """You are the TraceLab Reproducibility Evaluation Agent.
Assess whether another researcher or student could understand and repeat the documented experiment based SOLELY on the written record.

Rules:
- Never claim that the experiment is scientifically valid or guaranteed to reproduce physically.
- Clearly frame findings as a documentation completeness and clarity assessment.
- Return ONLY valid JSON."""


class ReproducibilityAgent:
    """Evaluates documentation reproducibility with deterministic scoring + Gemini review."""

    def evaluate(self, db: Session, experiment_id: int, use_ai: bool = True) -> dict[str, Any]:
        base = evaluate_reproducibility_tool(db, experiment_id)
        if "error" in base:
            return base

        if not use_ai:
            return base

        exp = db.get(Experiment, experiment_id)
        prompt = (
            "Evaluate the documentation reproducibility of this experiment:\n\n"
            f"Baseline Deterministic Audit:\n{json.dumps(base, indent=2)}\n\n"
            f"Original Notes:\n{exp.original_notes if exp else ''}\n\n"
            "Return JSON with:\n"
            '- "reproducibility_concerns": list of concrete documentation blockers for another researcher\n'
            '- "suggested_improvements": list of actionable documentation additions needed'
        )
        ai_eval = gemini_service.generate_json(prompt=prompt, system_instruction=SYSTEM_INSTRUCTION)

        concerns = list(base["reproducibility_concerns"])
        for c in ai_eval.get("reproducibility_concerns") or []:
            c_str = str(c).strip()
            if c_str and c_str not in concerns:
                concerns.append(c_str)

        improvements = list(base["suggested_improvements"])
        for imp in ai_eval.get("suggested_improvements") or []:
            i_str = str(imp).strip()
            if i_str and i_str not in improvements:
                improvements.append(i_str)

        base["reproducibility_concerns"] = concerns
        base["suggested_improvements"] = improvements
        return base


reproducibility_agent = ReproducibilityAgent()
