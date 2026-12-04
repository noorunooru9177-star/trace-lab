"""Gap detection, reproducibility evaluation, and experiment comparison endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.gap_agent import gap_detection_agent
from app.agents.reasoning_agent import scientific_reasoning_agent
from app.agents.reproducibility_agent import reproducibility_agent
from app.database.connection import get_db
from app.database.models import Experiment, ExperimentQuestion
from app.schemas.ai import (
    CompareExperimentsRequest,
    CompareExperimentsResponse,
    GapAnalysisResult,
    ReproducibilityEvaluation,
)

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


@router.post("/gaps/{experiment_id}", response_model=GapAnalysisResult)
def detect_experiment_gaps(
    experiment_id: int,
    use_ai: bool = Query(default=True, description="Include Gemini semantic gap inspection"),
    db: Session = Depends(get_db),
):
    """Detect missing fields, missing units, ambiguous measurements, and unclear steps."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")

    result = gap_detection_agent.detect_gaps(exp, use_ai=use_ai)
    exp.completeness_score = result["completeness_score"]
    existing_q = {q.question.strip().lower() for q in (exp.questions or [])}
    for g in result["gaps"]:
        q_text = g["suggested_question"].strip()
        if q_text.lower() not in existing_q:
            db.add(
                ExperimentQuestion(
                    experiment_id=exp.id,
                    question=q_text,
                    related_field=g["field"][:80],
                    severity=g["severity"][:40],
                    status="unanswered",
                )
            )
            existing_q.add(q_text.lower())

    db.add(exp)
    db.commit()
    db.refresh(exp)
    result["unanswered_questions"] = [q for q in exp.questions if q.status == "unanswered"]
    return result


@router.post("/reproducibility/{experiment_id}", response_model=ReproducibilityEvaluation)
def evaluate_experiment_reproducibility(
    experiment_id: int,
    use_ai: bool = Query(default=True, description="Include Gemini reproducibility clarity review"),
    db: Session = Depends(get_db),
):
    """Evaluate documentation completeness and clarity for independent reproduction."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")
    return reproducibility_agent.evaluate(db=db, experiment_id=experiment_id, use_ai=use_ai)


@router.post("/compare", response_model=CompareExperimentsResponse)
def compare_two_experiments(payload: CompareExperimentsRequest, db: Session = Depends(get_db)):
    """Compare two stored experiments across parameters, measurements, and documentation gaps."""
    if payload.experiment_id_a == payload.experiment_id_b:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide two distinct experiment IDs to compare.",
        )
    result = scientific_reasoning_agent.compare(
        db=db,
        experiment_id_a=payload.experiment_id_a,
        experiment_id_b=payload.experiment_id_b,
    )
    if "error" in result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=result["error"])
    return result
