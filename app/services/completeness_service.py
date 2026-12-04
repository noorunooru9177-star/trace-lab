"""Deterministic completeness scoring and structural gap inspection."""

import re
from typing import Any

from app.database.models import Experiment


VAGUE_TEMP_PATTERNS = re.compile(r"\b(room temp(?:erature)?|ambient|warm|hot|cold|heated)\b", re.IGNORECASE)
VAGUE_CHANGE_PATTERNS = re.compile(r"\b(slightly|somewhat|a bit|changed|varied|roughly|about|approx)\b", re.IGNORECASE)
HAZARD_PATTERNS = re.compile(
    r"\b(acid|base|alkali|solvent|flammable|toxic|corrosive|high voltage|laser|pressurized|heated|burn|explosion|fume|peroxide|cyanide|mercury)\b",
    re.IGNORECASE,
)

FIELD_WEIGHTS: dict[str, float] = {
    "objective": 12.0,
    "materials": 10.0,
    "equipment": 10.0,
    "quantities": 12.0,
    "units": 10.0,
    "procedure": 12.0,
    "conditions": 10.0,
    "observations": 10.0,
    "results": 8.0,
    "date": 6.0,
}


def _has_numeric_value(text: str) -> bool:
    return bool(re.search(r"-?\d+(?:\.\d+)?", text or ""))


def evaluate_completeness(experiment: Experiment) -> dict[str, Any]:
    """Compute completeness percentage and deterministic gaps across the 10 documentation pillars."""
    documented_fields: list[str] = []
    missing_fields: list[str] = []
    ambiguous_fields: list[str] = []
    gaps: list[dict[str, str]] = []
    earned = 0.0

    # 1. Objective
    if experiment.objective and experiment.objective.strip():
        documented_fields.append("objective")
        earned += FIELD_WEIGHTS["objective"]
    else:
        missing_fields.append("objective")
        gaps.append({
            "field": "objective",
            "issue_type": "missing",
            "severity": "critical",
            "description": "Experiment objective is not documented.",
            "suggested_question": "What was the primary scientific objective or hypothesis of this experiment?",
        })

    # 2. Materials
    materials = experiment.materials or []
    if len(materials) > 0:
        documented_fields.append("materials")
        # Check for generic unspecified materials like "acid" or "metal wire"
        generic_materials = []
        for item in materials:
            name = item.get("name", "") if isinstance(item, dict) else str(item)
            spec = item.get("specification") if isinstance(item, dict) else None
            low = name.lower().strip()
            if low in {"acid", "base", "solution", "metal", "metal wire", "wire", "sample", "liquid", "powder"} or (
                any(tok in low for tok in ["acid", "metal wire", "wire", "solution"]) and not spec and len(low.split()) <= 2
            ):
                generic_materials.append(name)
        if generic_materials:
            ambiguous_fields.append("materials")
            earned += FIELD_WEIGHTS["materials"] * 0.5
            gaps.append({
                "field": "materials",
                "issue_type": "incomplete",
                "severity": "critical",
                "description": f"Material specification is incomplete for: {', '.join(generic_materials)}.",
                "suggested_question": f"Can you specify the exact identity, grade, composition, or dimensions for {', '.join(generic_materials)}?",
            })
        else:
            earned += FIELD_WEIGHTS["materials"]
    else:
        missing_fields.append("materials")
        gaps.append({
            "field": "materials",
            "issue_type": "missing",
            "severity": "critical",
            "description": "Materials and reagents used in the experiment are missing.",
            "suggested_question": "Which specific materials, chemicals, or samples (with grades/concentrations) were used?",
        })

    # 3. Equipment
    equipment = experiment.equipment or []
    if len(equipment) > 0:
        documented_fields.append("equipment")
        earned += FIELD_WEIGHTS["equipment"]
    else:
        missing_fields.append("equipment")
        gaps.append({
            "field": "equipment",
            "issue_type": "missing",
            "severity": "recommended",
            "description": "Measurement instruments or laboratory equipment are not listed.",
            "suggested_question": "What instruments or equipment (including model/calibration accuracy if known) were used to take measurements?",
        })

    # 4 & 5. Quantities and Units
    quantities = experiment.quantities or []
    if len(quantities) > 0:
        documented_fields.append("quantities")
        earned += FIELD_WEIGHTS["quantities"]

        missing_unit_items = []
        ambiguous_qty_items = []
        for q in quantities:
            if isinstance(q, dict):
                unit = (q.get("unit") or "").strip()
                val = q.get("value")
                raw = str(q.get("raw_text") or "")
                item_name = str(q.get("item") or "measurement")
                if val is not None and not unit:
                    missing_unit_items.append(item_name)
                if q.get("ambiguous") or (val is None and VAGUE_CHANGE_PATTERNS.search(raw)):
                    ambiguous_qty_items.append(item_name)
            else:
                if not _has_numeric_value(str(q)):
                    ambiguous_qty_items.append(str(q))

        if missing_unit_items:
            missing_fields.append("units")
            earned += FIELD_WEIGHTS["units"] * 0.4
            gaps.append({
                "field": "units",
                "issue_type": "missing_unit",
                "severity": "critical",
                "description": f"Units are missing for quantity entries: {', '.join(missing_unit_items)}.",
                "suggested_question": f"What are the exact measurement units for: {', '.join(missing_unit_items)}?",
            })
        else:
            documented_fields.append("units")
            earned += FIELD_WEIGHTS["units"]

        if ambiguous_qty_items:
            ambiguous_fields.append("quantities")
            gaps.append({
                "field": "quantities",
                "issue_type": "ambiguous",
                "severity": "critical",
                "description": f"Ambiguous or qualitative quantities detected: {', '.join(ambiguous_qty_items)}.",
                "suggested_question": f"Please provide the exact numeric trial readings for: {', '.join(ambiguous_qty_items)}.",
            })
    else:
        missing_fields.append("quantities")
        missing_fields.append("units")
        gaps.append({
            "field": "quantities",
            "issue_type": "missing",
            "severity": "critical",
            "description": "No numeric quantities or measurements with units are documented.",
            "suggested_question": "What exact quantities, concentrations, or measurements (with units) were recorded?",
        })

    # 6. Procedure
    procedure = experiment.procedure or []
    if len(procedure) > 0:
        documented_fields.append("procedure")
        if len(procedure) == 1 and len(str(procedure[0]).split()) < 8:
            ambiguous_fields.append("procedure")
            earned += FIELD_WEIGHTS["procedure"] * 0.6
            gaps.append({
                "field": "procedure",
                "issue_type": "unclear_step",
                "severity": "recommended",
                "description": "Procedure is overly brief and may omit repeatable step-by-step details.",
                "suggested_question": "Can you describe the exact step-by-step experimental procedure and timing/sequence?",
            })
        else:
            earned += FIELD_WEIGHTS["procedure"]
    else:
        missing_fields.append("procedure")
        gaps.append({
            "field": "procedure",
            "issue_type": "missing",
            "severity": "critical",
            "description": "Step-by-step experimental procedure is missing.",
            "suggested_question": "What exact step-by-step procedure was followed during the experiment?",
        })

    # 7. Experimental Conditions
    conditions = experiment.conditions or {}
    if isinstance(conditions, dict) and len(conditions) > 0:
        documented_fields.append("conditions")
        vague_conds = []
        for k, v in conditions.items():
            v_str = str(v)
            if VAGUE_TEMP_PATTERNS.search(v_str) and not _has_numeric_value(v_str):
                vague_conds.append(f"{k}: '{v_str}'")
        if vague_conds:
            ambiguous_fields.append("conditions")
            earned += FIELD_WEIGHTS["conditions"] * 0.5
            gaps.append({
                "field": "conditions",
                "issue_type": "ambiguous",
                "severity": "critical",
                "description": f"Experimental conditions lack exact numeric values ({', '.join(vague_conds)}).",
                "suggested_question": "What was the exact numeric temperature (e.g., in °C or K) and relevant ambient/operating condition?",
            })
        else:
            earned += FIELD_WEIGHTS["conditions"]
    else:
        missing_fields.append("conditions")
        gaps.append({
            "field": "conditions",
            "issue_type": "missing",
            "severity": "critical",
            "description": "Experimental conditions (temperature, pressure, duration, environment) are not documented.",
            "suggested_question": "Under what exact experimental conditions (e.g., temperature in °C, duration, pressure) was this run?",
        })

    # 8. Observations
    observations = experiment.observations or []
    if len(observations) > 0:
        documented_fields.append("observations")
        vague_obs = [str(o) for o in observations if VAGUE_CHANGE_PATTERNS.search(str(o)) and not _has_numeric_value(str(o))]
        if vague_obs:
            ambiguous_fields.append("observations")
            earned += FIELD_WEIGHTS["observations"] * 0.65
            gaps.append({
                "field": "observations",
                "issue_type": "ambiguous",
                "severity": "critical",
                "description": f"Observation contains unquantified variation: '{vague_obs[0]}'.",
                "suggested_question": "Can you share the exact individual measurements or observations for each trial instead of qualitative wording?",
            })
        else:
            earned += FIELD_WEIGHTS["observations"]
    else:
        missing_fields.append("observations")
        gaps.append({
            "field": "observations",
            "issue_type": "missing",
            "severity": "recommended",
            "description": "Experimental observations are not documented.",
            "suggested_question": "What qualitative or quantitative observations occurred during the experiment?",
        })

    # 9. Results
    results = experiment.results or []
    if len(results) > 0:
        documented_fields.append("results")
        earned += FIELD_WEIGHTS["results"]
    else:
        missing_fields.append("results")
        gaps.append({
            "field": "results",
            "issue_type": "missing",
            "severity": "recommended",
            "description": "Final summarized results or derived values are not documented.",
            "suggested_question": "What were the final numerical results or conclusions derived from the trials?",
        })

    # 10. Date and Metadata
    if experiment.experiment_date and str(experiment.experiment_date).strip():
        date_str = str(experiment.experiment_date).strip().lower()
        if date_str in {"today", "yesterday", "recently"}:
            ambiguous_fields.append("date")
            earned += FIELD_WEIGHTS["date"] * 0.4
            gaps.append({
                "field": "date",
                "issue_type": "ambiguous",
                "severity": "recommended",
                "description": f"Relative date '{experiment.experiment_date}' should be recorded as an exact calendar date.",
                "suggested_question": "What was the exact calendar date (YYYY-MM-DD) when the experiment was performed?",
            })
        else:
            documented_fields.append("date")
            earned += FIELD_WEIGHTS["date"]
    else:
        missing_fields.append("date")
        gaps.append({
            "field": "date",
            "issue_type": "missing",
            "severity": "recommended",
            "description": "Exact experiment execution date is missing.",
            "suggested_question": "On what exact calendar date (YYYY-MM-DD) was this experiment conducted?",
        })

    score = round(min(100.0, max(0.0, earned)), 1)
    return {
        "completeness_score": score,
        "documented_fields": documented_fields,
        "missing_fields": missing_fields,
        "ambiguous_fields": sorted(set(ambiguous_fields)),
        "gaps": gaps,
    }


def detect_safety_hazards(text: str) -> list[str]:
    """Return responsible laboratory safety reminders when potential hazards appear in notes."""
    if not text:
        return []
    matches = sorted({m.group(1).lower() for m in HAZARD_PATTERNS.finditer(text)})
    if not matches:
        return []
    reminders = [
        f"Potential laboratory hazard keywords detected ({', '.join(matches)}). "
        "Follow your institution's official Standard Operating Procedures (SOPs), Safety Data Sheets (SDS), and qualified laboratory supervision."
    ]
    if any(k in matches for k in ["acid", "base", "alkali", "corrosive", "solvent", "fume", "toxic"]):
        reminders.append(
            "Verify appropriate PPE (chemical splash goggles, lab coat, compatible gloves) and fume hood ventilation per your facility's safety protocol."
        )
    if any(k in matches for k in ["heated", "burn", "high voltage", "laser", "pressurized"]):
        reminders.append(
            "Ensure thermal, electrical, or pressure containment safeguards are inspected by a qualified supervisor prior to repeating this setup."
        )
    return reminders
