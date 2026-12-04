"""Validated experiment CRUD and observation tools."""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session

from app.database.models import Experiment
from app.services.completeness_service import detect_safety_hazards, evaluate_completeness


def _serialize_experiment(exp: Experiment) -> dict[str, Any]:
    return {
        "id": exp.id,
        "title": exp.title,
        "category": exp.category,
        "objective": exp.objective,
        "materials": exp.materials or [],
        "equipment": exp.equipment or [],
        "quantities": exp.quantities or [],
        "conditions": exp.conditions or {},
        "experiment_date": exp.experiment_date,
        "procedure": exp.procedure or [],
        "observations": exp.observations or [],
        "results": exp.results or [],
        "original_notes": exp.original_notes,
        "confirmed_corrections": exp.confirmed_corrections or [],
        "safety_notes": exp.safety_notes or [],
        "inferred_notes": exp.inferred_notes or [],
        "completeness_score": exp.completeness_score,
        "status": exp.status,
        "created_at": exp.created_at.isoformat() if exp.created_at else None,
        "updated_at": exp.updated_at.isoformat() if exp.updated_at else None,
        "unanswered_questions": [
            {"id": q.id, "question": q.question, "related_field": q.related_field, "severity": q.severity}
            for q in (exp.questions or [])
            if q.status == "unanswered"
        ],
    }


def create_experiment_tool(
    db: Session,
    title: str,
    original_notes: str = "",
    category: str | None = None,
    objective: str | None = None,
    materials: list[Any] | None = None,
    equipment: list[Any] | None = None,
    quantities: list[Any] | None = None,
    conditions: dict[str, Any] | None = None,
    experiment_date: str | None = None,
    procedure: list[str] | None = None,
    observations: list[str] | None = None,
    results: list[str] | None = None,
    safety_notes: list[str] | None = None,
    inferred_notes: list[str] | None = None,
) -> dict[str, Any]:
    """Create and persist a new Experiment record."""
    combined_text = " ".join(filter(None, [title, objective or "", original_notes]))
    auto_safety = detect_safety_hazards(combined_text)
    merged_safety = list(dict.fromkeys([*(safety_notes or []), *auto_safety]))

    exp = Experiment(
        title=title.strip()[:255],
        category=category,
        objective=objective,
        materials=materials or [],
        equipment=equipment or [],
        quantities=quantities or [],
        conditions=conditions or {},
        experiment_date=experiment_date,
        procedure=procedure or [],
        observations=observations or [],
        results=results or [],
        original_notes=original_notes,
        safety_notes=merged_safety,
        inferred_notes=inferred_notes or [],
    )
    comp = evaluate_completeness(exp)
    exp.completeness_score = comp["completeness_score"]
    exp.status = "documented" if comp["completeness_score"] >= 85.0 and not comp["gaps"] else "needs_clarification"

    db.add(exp)
    db.commit()
    db.refresh(exp)
    return _serialize_experiment(exp)


def get_experiment_tool(db: Session, experiment_id: int) -> dict[str, Any]:
    """Fetch a single experiment by ID."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}
    return _serialize_experiment(exp)


def update_experiment_tool(
    db: Session,
    experiment_id: int,
    title: str | None = None,
    category: str | None = None,
    objective: str | None = None,
    materials: list[Any] | None = None,
    equipment: list[Any] | None = None,
    quantities: list[Any] | None = None,
    conditions: dict[str, Any] | None = None,
    experiment_date: str | None = None,
    procedure: list[str] | None = None,
    observations: list[str] | None = None,
    results: list[str] | None = None,
    safety_notes: list[str] | None = None,
    correction_note: str | None = None,
) -> dict[str, Any]:
    """Update confirmed fields of an existing experiment without overwriting original_notes."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}

    updated_fields: list[str] = []
    if title is not None:
        exp.title = title.strip()[:255]
        updated_fields.append("title")
    if category is not None:
        exp.category = category
        updated_fields.append("category")
    if objective is not None:
        exp.objective = objective
        updated_fields.append("objective")
    if materials is not None:
        exp.materials = materials
        updated_fields.append("materials")
    if equipment is not None:
        exp.equipment = equipment
        updated_fields.append("equipment")
    if quantities is not None:
        exp.quantities = quantities
        updated_fields.append("quantities")
    if conditions is not None:
        merged_conds = dict(exp.conditions or {})
        merged_conds.update(conditions)
        exp.conditions = merged_conds
        updated_fields.append("conditions")
    if experiment_date is not None:
        exp.experiment_date = experiment_date
        updated_fields.append("experiment_date")
    if procedure is not None:
        exp.procedure = procedure
        updated_fields.append("procedure")
    if observations is not None:
        exp.observations = observations
        updated_fields.append("observations")
    if results is not None:
        exp.results = results
        updated_fields.append("results")
    if safety_notes is not None:
        exp.safety_notes = list(dict.fromkeys([*(exp.safety_notes or []), *safety_notes]))
        updated_fields.append("safety_notes")

    if correction_note or updated_fields:
        corrections = list(exp.confirmed_corrections or [])
        corrections.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fields": updated_fields,
            "note": correction_note or "Confirmed update applied.",
        })
        exp.confirmed_corrections = corrections

    comp = evaluate_completeness(exp)
    exp.completeness_score = comp["completeness_score"]
    unanswered_count = sum(1 for q in (exp.questions or []) if q.status == "unanswered")
    exp.status = "documented" if comp["completeness_score"] >= 85.0 and unanswered_count == 0 else "needs_clarification"

    db.add(exp)
    db.commit()
    db.refresh(exp)
    data = _serialize_experiment(exp)
    data["updated_fields"] = updated_fields
    return data


def save_observation_tool(db: Session, experiment_id: int, observation: str) -> dict[str, Any]:
    """Append a confirmed observation to an existing experiment."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}
    obs = list(exp.observations or [])
    cleaned = observation.strip()
    if cleaned and cleaned not in obs:
        obs.append(cleaned)
        exp.observations = obs
        corrections = list(exp.confirmed_corrections or [])
        corrections.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fields": ["observations"],
            "note": f"Appended observation: {cleaned}",
        })
        exp.confirmed_corrections = corrections
        comp = evaluate_completeness(exp)
        exp.completeness_score = comp["completeness_score"]
        db.add(exp)
        db.commit()
        db.refresh(exp)
    return _serialize_experiment(exp)
