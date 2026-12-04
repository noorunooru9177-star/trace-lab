"""Validated analysis, completeness, comparison, reproducibility, and report tools."""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session

from app.database.models import Experiment, Report
from app.services.completeness_service import evaluate_completeness
from app.services.pdf_service import generate_experiment_pdf


def detect_missing_fields_tool(db: Session, experiment_id: int) -> dict[str, Any]:
    """Run deterministic missing-field & ambiguity detection on an experiment."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}
    result = evaluate_completeness(exp)
    unanswered = [
        {"id": q.id, "question": q.question, "related_field": q.related_field, "severity": q.severity}
        for q in (exp.questions or [])
        if q.status == "unanswered"
    ]
    return {
        "experiment_id": exp.id,
        **result,
        "unanswered_questions": unanswered,
    }


def calculate_completeness_tool(db: Session, experiment_id: int) -> dict[str, Any]:
    """Recalculate and persist completeness score for an experiment."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}
    result = evaluate_completeness(exp)
    exp.completeness_score = result["completeness_score"]
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return {
        "experiment_id": exp.id,
        "completeness_score": exp.completeness_score,
        "documented_fields": result["documented_fields"],
        "missing_fields": result["missing_fields"],
    }


def evaluate_reproducibility_tool(db: Session, experiment_id: int) -> dict[str, Any]:
    """Evaluate documentation reproducibility clarity (strictly documentation assessment)."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}

    comp = evaluate_completeness(exp)
    score = comp["completeness_score"]
    unanswered = [q.question for q in (exp.questions or []) if q.status == "unanswered"]

    if score >= 85.0 and not unanswered and not comp["ambiguous_fields"]:
        rating = "High Documentation Clarity"
    elif score >= 60.0:
        rating = "Moderate Documentation Clarity (Gaps Present)"
    else:
        rating = "Insufficient Documentation for Independent Reproduction"

    concerns: list[str] = []
    improvements: list[str] = []
    for gap in comp["gaps"]:
        concerns.append(gap["description"])
        improvements.append(gap["suggested_question"])
    for q in unanswered:
        if q not in improvements:
            improvements.append(q)

    return {
        "experiment_id": exp.id,
        "completeness_percentage": score,
        "reproducibility_rating": rating,
        "documented_fields": comp["documented_fields"],
        "missing_fields": comp["missing_fields"],
        "ambiguous_fields": comp["ambiguous_fields"],
        "unresolved_questions": unanswered,
        "reproducibility_concerns": concerns,
        "suggested_improvements": improvements,
        "assessment_disclaimer": (
            "This is a documentation completeness and clarity assessment only, "
            "not a guarantee of scientific reproducibility or experimental validity."
        ),
    }


def compare_experiments_tool(db: Session, experiment_id_a: int, experiment_id_b: int) -> dict[str, Any]:
    """Compare two stored experiments structurally across fields, quantities, and gaps."""
    exp_a = db.get(Experiment, experiment_id_a)
    exp_b = db.get(Experiment, experiment_id_b)
    if not exp_a or not exp_b:
        missing = [eid for eid, obj in [(experiment_id_a, exp_a), (experiment_id_b, exp_b)] if not obj]
        return {"error": f"Experiment(s) not found: {missing}"}

    comp_a = evaluate_completeness(exp_a)
    comp_b = evaluate_completeness(exp_b)

    mats_a = {m.get("name", str(m)).lower() if isinstance(m, dict) else str(m).lower() for m in (exp_a.materials or [])}
    mats_b = {m.get("name", str(m)).lower() if isinstance(m, dict) else str(m).lower() for m in (exp_b.materials or [])}
    shared_mats = sorted(mats_a & mats_b)

    similarities: list[str] = []
    differences: list[str] = []

    if exp_a.category and exp_b.category and exp_a.category.lower() == exp_b.category.lower():
        similarities.append(f"Both experiments fall under category '{exp_a.category}'.")
    else:
        differences.append(
            f"Categories differ: '{exp_a.category or 'Uncategorized'}' vs '{exp_b.category or 'Uncategorized'}'."
        )

    if shared_mats:
        similarities.append(f"Shared materials: {', '.join(shared_mats)}.")
    else:
        differences.append("No overlapping materials documented.")

    if exp_a.conditions != exp_b.conditions:
        differences.append(f"Experimental conditions differ: {exp_a.conditions} vs {exp_b.conditions}.")
    elif exp_a.conditions:
        similarities.append(f"Identical documented conditions: {exp_a.conditions}.")

    differences.append(
        f"Documentation completeness: #{exp_a.id} ({comp_a['completeness_score']}%) vs #{exp_b.id} ({comp_b['completeness_score']}%)."
    )

    measurement_comparison: list[dict[str, Any]] = []
    for q in (exp_a.quantities or []):
        if isinstance(q, dict):
            measurement_comparison.append({
                "experiment_id": exp_a.id,
                "experiment_title": exp_a.title,
                "item": q.get("item"),
                "value": q.get("value"),
                "unit": q.get("unit"),
                "confirmed": q.get("confirmed", True),
            })
    for q in (exp_b.quantities or []):
        if isinstance(q, dict):
            measurement_comparison.append({
                "experiment_id": exp_b.id,
                "experiment_title": exp_b.title,
                "item": q.get("item"),
                "value": q.get("value"),
                "unit": q.get("unit"),
                "confirmed": q.get("confirmed", True),
            })

    return {
        "experiment_a_id": exp_a.id,
        "experiment_a_title": exp_a.title,
        "experiment_b_id": exp_b.id,
        "experiment_b_title": exp_b.title,
        "similarities": similarities,
        "differences": differences,
        "measurement_comparison": measurement_comparison,
        "missing_info_comparison": {
            f"experiment_{exp_a.id}": comp_a["missing_fields"],
            f"experiment_{exp_b.id}": comp_b["missing_fields"],
        },
    }


def generate_experiment_report_tool(
    db: Session, experiment_id: int, report_type: str = "pdf"
) -> dict[str, Any]:
    """Generate a traceable PDF and/or JSON report for an experiment and persist metadata."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        return {"error": f"Experiment #{experiment_id} not found."}

    repro = evaluate_reproducibility_tool(db, experiment_id)
    missing_warnings: list[str] = []
    for concern in repro["reproducibility_concerns"]:
        missing_warnings.append(concern)
    for uq in repro["unresolved_questions"]:
        msg = f"Unanswered question: {uq}"
        if msg not in missing_warnings:
            missing_warnings.append(msg)

    json_report = {
        "experiment_id": exp.id,
        "title": exp.title,
        "category": exp.category,
        "date": exp.experiment_date or "MISSING (not documented)",
        "objective": exp.objective or "MISSING (not documented)",
        "materials": exp.materials or [],
        "equipment": exp.equipment or [],
        "quantities": exp.quantities or [],
        "conditions": exp.conditions or {},
        "procedure": exp.procedure or [],
        "observations": exp.observations or [],
        "results": exp.results or [],
        "missing_information": missing_warnings,
        "completeness_score": repro["completeness_percentage"],
        "reproducibility_assessment": repro,
        "safety_notes": exp.safety_notes or [],
        "original_notes": exp.original_notes,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    timestamp_slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    if report_type in ("pdf", "both"):
        filename = f"experiment_{exp.id}_{timestamp_slug}.pdf"
        pdf_path = generate_experiment_pdf(json_report, filename)
        stored_path = str(pdf_path)
        stored_type = "pdf"
    else:
        import json as _json
        from app.config import get_settings

        settings = get_settings()
        settings.ensure_directories()
        filename = f"experiment_{exp.id}_{timestamp_slug}.json"
        json_path = (settings.reports_dir / filename).resolve()
        json_path.write_text(_json.dumps(json_report, indent=2), encoding="utf-8")
        stored_path = str(json_path)
        stored_type = "json"

    report_row = Report(
        experiment_id=exp.id,
        file_path=stored_path,
        report_type=stored_type,
        completeness_score=repro["completeness_percentage"],
    )
    db.add(report_row)
    db.commit()
    db.refresh(report_row)

    return {
        "report": {
            "id": report_row.id,
            "experiment_id": report_row.experiment_id,
            "file_path": report_row.file_path,
            "report_type": report_row.report_type,
            "completeness_score": report_row.completeness_score,
            "created_at": report_row.created_at,
            "download_url": f"/api/reports/{report_row.id}/download",
        },
        "json_report": json_report,
        "missing_information_warnings": missing_warnings,
    }
