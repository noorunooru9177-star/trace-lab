"""Report generation, metadata retrieval, and PDF download endpoints."""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.report_agent import report_agent
from app.config import get_settings
from app.database.connection import get_db
from app.database.models import Experiment, Report
from app.schemas.report import ReportCreateRequest, ReportGeneratedResponse, ReportOut

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.post("/{experiment_id}", response_model=ReportGeneratedResponse, status_code=status.HTTP_201_CREATED)
def generate_report(
    experiment_id: int,
    payload: ReportCreateRequest | None = None,
    db: Session = Depends(get_db),
):
    """Generate a formal experiment report (PDF or JSON) preserving missing-information warnings."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")
    report_type = payload.report_type if payload else "pdf"
    return report_agent.generate(db=db, experiment_id=experiment_id, report_type=report_type)


@router.get("/experiment/{experiment_id}", response_model=list[ReportOut])
def list_experiment_reports(experiment_id: int, db: Session = Depends(get_db)):
    """List generated reports for a specific experiment."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")
    reports = db.query(Report).filter(Report.experiment_id == experiment_id).order_by(Report.id.desc()).all()
    return [
        ReportOut(
            id=r.id,
            experiment_id=r.experiment_id,
            file_path=r.file_path,
            report_type=r.report_type,
            completeness_score=r.completeness_score,
            created_at=r.created_at,
            download_url=f"/api/reports/{r.id}/download",
        )
        for r in reports
    ]


@router.get("/{report_id}", response_model=ReportOut)
def get_report_metadata(report_id: int, db: Session = Depends(get_db)):
    """Retrieve metadata for a generated report."""
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Report #{report_id} not found.")
    return ReportOut(
        id=report.id,
        experiment_id=report.experiment_id,
        file_path=report.file_path,
        report_type=report.report_type,
        completeness_score=report.completeness_score,
        created_at=report.created_at,
        download_url=f"/api/reports/{report.id}/download",
    )


@router.get("/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)):
    """Download the generated PDF or JSON report file safely."""
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Report #{report_id} not found.")

    settings = get_settings()
    reports_root = settings.reports_dir.resolve()
    resolved = Path(report.file_path).resolve()

    if not str(resolved).startswith(str(reports_root)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid report file location.")
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Generated report file not found on disk.")

    media_type = "application/pdf" if report.report_type == "pdf" else "application/json"
    return FileResponse(
        path=str(resolved),
        media_type=media_type,
        filename=resolved.name,
    )
