"""Lab Intelligence Scanner endpoints for handwritten notebook pages and terminology checks."""

from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.agents.lab_scanner_agent import lab_scanner_agent
from app.agents.orchestrator import orchestrator
from app.database.connection import get_db
from app.database.models import LabScan
from app.schemas.study import LabScanOut
from app.services.language_service import parse_language_config

router = APIRouter(prefix="/api/lab", tags=["Lab Scanner"])

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
    "application/pdf",
}


async def _read_validated_upload(file: UploadFile | None) -> tuple[list[tuple[bytes, str]], str | None, str | None]:
    if not file or not file.filename:
        return [], None, None
    mime = (file.content_type or "").lower().strip()
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{mime or 'unknown'}'. Upload PNG, JPEG, WEBP, GIF, or PDF.",
        )
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Uploaded file exceeds 15 MB limit.",
        )
    safe_filename = Path(file.filename).name[:255]
    return [(raw, mime)], safe_filename, mime


@router.post("/scan")
async def scan_handwritten_lab_notes(
    file: UploadFile | None = File(default=None),
    notes: str = Form(default=""),
    language_json: str = Form(default=""),
    create_experiment: bool = Form(default=False),
    db: Session = Depends(get_db),
):
    """Scan handwritten lab notebook photo/PDF or raw notes, check terminology/grammar, and optionally save as Experiment."""
    attachments, filename, mime = await _read_validated_upload(file)
    if not attachments and not notes.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide a lab notebook image/PDF or typed notes to scan.",
        )

    lang = parse_language_config(language_json)
    scan = lab_scanner_agent.scan_notes(
        db=db,
        notes_text=notes,
        attachments=attachments or None,
        filename=filename,
        mime_type=mime,
        language=lang,
    )

    created_experiment_id = None
    if create_experiment:
        analysis = orchestrator.analyze_notes(
            db=db,
            notes=scan.corrected_text or scan.extracted_original_text,
            title_hint=Path(filename).stem if filename else None,
        )
        exp = analysis["experiment"]
        # Preserve verbatim scanned handwritten extraction as original_notes
        exp.original_notes = scan.extracted_original_text
        db.add(exp)
        scan.experiment_id = exp.id
        db.add(scan)
        db.commit()
        db.refresh(scan)
        created_experiment_id = exp.id

    return {
        "scan": LabScanOut.model_validate(scan),
        "created_experiment_id": created_experiment_id,
    }


@router.get("/scans", response_model=list[LabScanOut])
def list_lab_scans(db: Session = Depends(get_db)):
    """List recent handwritten laboratory scans."""
    return db.query(LabScan).order_by(desc(LabScan.id)).limit(25).all()
