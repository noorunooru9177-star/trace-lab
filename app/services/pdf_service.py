"""ReportLab PDF generation service for TraceLab experiment reports."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import get_settings


def _safe(text: Any) -> str:
    if text is None:
        return "Not documented"
    return escape(str(text)).replace("\n", "<br/>")


def generate_experiment_pdf(report_data: dict[str, Any], filename: str) -> Path:
    """Render a complete, traceable laboratory PDF report including missing-info warnings."""
    settings = get_settings()
    settings.ensure_directories()
    safe_name = Path(filename).name
    output_path = (settings.reports_dir / safe_name).resolve()
    if not str(output_path).startswith(str(settings.reports_dir.resolve())):
        raise ValueError("Invalid report output path.")

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=f"TraceLab Report - {report_data.get('title', 'Experiment')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TraceTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "TraceSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "TraceH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "TraceBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )
    mono_style = ParagraphStyle(
        "TraceMono",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
        backColor=colors.HexColor("#F8FAFC"),
        borderPadding=6,
    )
    warn_style = ParagraphStyle(
        "TraceWarn",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#92400E"),
    )

    story: list[Any] = []

    # Header
    story.append(Paragraph(f"TraceLab Experiment Report: {_safe(report_data.get('title'))}", title_style))
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(
        Paragraph(
            f"Experiment ID: #{_safe(report_data.get('experiment_id'))}  |  "
            f"Date: {_safe(report_data.get('date'))}  |  "
            f"Completeness: {_safe(report_data.get('completeness_score'))}%  |  "
            f"Generated: {generated_at}",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=10))

    # 1. Objective
    story.append(Paragraph("1. Objective", h2_style))
    story.append(Paragraph(_safe(report_data.get("objective") or "MISSING: Objective not documented."), body_style))

    # 2. Materials & Equipment
    story.append(Paragraph("2. Materials and Equipment", h2_style))
    materials = report_data.get("materials") or []
    equipment = report_data.get("equipment") or []
    mat_text = (
        ", ".join(
            f"{m.get('name')} ({m.get('specification')})" if isinstance(m, dict) and m.get("specification")
            else (m.get("name") if isinstance(m, dict) else str(m))
            for m in materials
        )
        if materials
        else "MISSING: No materials documented."
    )
    eq_text = (
        ", ".join(
            f"{e.get('name')} ({e.get('specification')})" if isinstance(e, dict) and e.get("specification")
            else (e.get("name") if isinstance(e, dict) else str(e))
            for e in equipment
        )
        if equipment
        else "MISSING: No equipment documented."
    )
    story.append(Paragraph(f"<b>Materials:</b> {_safe(mat_text)}", body_style))
    story.append(Paragraph(f"<b>Equipment:</b> {_safe(eq_text)}", body_style))

    # 3. Quantities & Units
    story.append(Paragraph("3. Quantities and Units", h2_style))
    quantities = report_data.get("quantities") or []
    if quantities:
        table_rows = [["Parameter / Item", "Value", "Unit", "Status"]]
        for q in quantities:
            if isinstance(q, dict):
                status_str = "Confirmed" if q.get("confirmed", True) else "Unconfirmed"
                if q.get("inferred"):
                    status_str = "Inferred (Unconfirmed)"
                if q.get("ambiguous"):
                    status_str = "Ambiguous"
                table_rows.append([
                    _safe(q.get("item", "-")),
                    _safe(q.get("value") if q.get("value") is not None else q.get("raw_text", "-")),
                    _safe(q.get("unit") or "MISSING UNIT"),
                    status_str,
                ])
            else:
                table_rows.append([_safe(str(q)), "-", "-", "Recorded"])

        tbl = Table(table_rows, colWidths=[2.3 * inch, 1.5 * inch, 1.4 * inch, 1.8 * inch])
        tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ])
        )
        story.append(tbl)
    else:
        story.append(Paragraph("MISSING: No quantities or measurements documented.", warn_style))

    # 4. Experimental Conditions
    story.append(Paragraph("4. Experimental Conditions", h2_style))
    conditions = report_data.get("conditions") or {}
    if conditions:
        for k, v in conditions.items():
            story.append(Paragraph(f"• <b>{_safe(k)}:</b> {_safe(v)}", body_style))
    else:
        story.append(Paragraph("MISSING: Experimental conditions not documented.", warn_style))

    # 5. Procedure
    story.append(Paragraph("5. Procedure", h2_style))
    procedure = report_data.get("procedure") or []
    if procedure:
        for idx, step in enumerate(procedure, start=1):
            story.append(Paragraph(f"{idx}. {_safe(step)}", body_style))
    else:
        story.append(Paragraph("MISSING: Procedure steps not documented.", warn_style))

    # 6. Observations
    story.append(Paragraph("6. Observations", h2_style))
    observations = report_data.get("observations") or []
    if observations:
        for obs in observations:
            story.append(Paragraph(f"• {_safe(obs)}", body_style))
    else:
        story.append(Paragraph("MISSING: Observations not documented.", warn_style))

    # 7. Results
    story.append(Paragraph("7. Results", h2_style))
    results = report_data.get("results") or []
    if results:
        for res in results:
            story.append(Paragraph(f"• {_safe(res)}", body_style))
    else:
        story.append(Paragraph("MISSING: Results not documented.", warn_style))

    # 8. Missing Information Warnings (Mandatory, never stripped)
    story.append(Paragraph("8. Missing Information & Unresolved Questions", h2_style))
    missing_warnings = report_data.get("missing_information") or []
    if missing_warnings:
        for w in missing_warnings:
            story.append(Paragraph(f"⚠ {_safe(w)}", warn_style))
    else:
        story.append(Paragraph("No missing documentation fields detected.", body_style))

    # 9. Completeness & Reproducibility Assessment
    story.append(Paragraph("9. Completeness & Reproducibility Assessment", h2_style))
    repro = report_data.get("reproducibility_assessment") or {}
    story.append(
        Paragraph(
            f"<b>Completeness Score:</b> {_safe(report_data.get('completeness_score'))}%  |  "
            f"<b>Documentation Rating:</b> {_safe(repro.get('reproducibility_rating', 'Unassessed'))}",
            body_style,
        )
    )
    for concern in repro.get("reproducibility_concerns", []):
        story.append(Paragraph(f"• Concern: {_safe(concern)}", body_style))
    for improvement in repro.get("suggested_improvements", []):
        story.append(Paragraph(f"• Improvement: {_safe(improvement)}", body_style))
    disclaimer = repro.get(
        "assessment_disclaimer",
        "This is a documentation completeness assessment only, not a guarantee of scientific reproducibility.",
    )
    story.append(Paragraph(f"<i>Note: {_safe(disclaimer)}</i>", subtitle_style))

    # Safety Reminders if present
    safety_notes = report_data.get("safety_notes") or []
    if safety_notes:
        story.append(Paragraph("10. Safety Reminders", h2_style))
        for note in safety_notes:
            story.append(Paragraph(f"• {_safe(note)}", warn_style))

    # Original Notes (Always preserved verbatim)
    story.append(Paragraph("11. Original Raw Notes (Preserved Verbatim)", h2_style))
    story.append(Paragraph(_safe(report_data.get("original_notes") or "(None provided)"), mono_style))

    doc.build(story)
    return output_path


def generate_study_pdf(study_data: dict[str, Any], filename: str) -> Path:
    """Render a Universal Study Assistant report PDF with verified/solved questions and corrected notes."""
    settings = get_settings()
    settings.ensure_directories()
    safe_name = Path(filename).name
    output_path = (settings.reports_dir / safe_name).resolve()
    if not str(output_path).startswith(str(settings.reports_dir.resolve())):
        raise ValueError("Invalid study PDF output path.")

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=f"TraceLab AI Study Report - {study_data.get('title', 'Study Record')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "StudyTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=17,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "StudySub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "StudyH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=11,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "StudyBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )
    mono_style = ParagraphStyle(
        "StudyMono",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
        backColor=colors.HexColor("#F8FAFC"),
        borderPadding=6,
    )

    story: list[Any] = []
    story.append(Paragraph(f"TraceLab AI Study Report: {_safe(study_data.get('title'))}", title_style))
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(
        Paragraph(
            f"Record #{_safe(study_data.get('id'))}  |  Subject: {_safe(study_data.get('subject'))}  |  "
            f"Topic: {_safe(study_data.get('topic'))}  |  Workflow: {_safe(study_data.get('detected_workflow'))}  |  "
            f"Generated: {generated_at}",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=10))

    # Questions, Verifications & Step-by-Step Solutions
    story.append(Paragraph("1. Questions, Answer Verification & Solutions", h2_style))
    questions = study_data.get("detected_questions") or []
    if not questions:
        story.append(Paragraph("No discrete questions detected in source material.", body_style))
    else:
        for idx, q in enumerate(questions, start=1):
            status_label = str(q.get("status", "solved")).upper()
            story.append(Paragraph(f"<b>Q{idx} [{_safe(status_label)}]:</b> {_safe(q.get('question_text'))}", body_style))
            if q.get("student_answer"):
                story.append(Paragraph(f"<b>Original Student Answer:</b> {_safe(q.get('student_answer'))}", body_style))
            if q.get("detected_mistakes"):
                story.append(Paragraph(f"<b>Detected Mistakes:</b> {_safe('; '.join(q.get('detected_mistakes', [])))}", body_style))
            if q.get("formulas_used"):
                story.append(Paragraph(f"<b>Formulas:</b> {_safe(', '.join(q.get('formulas_used', [])))}", body_style))
            for s_idx, step in enumerate(q.get("step_by_step_solution") or [], start=1):
                story.append(Paragraph(f"Step {s_idx}: {_safe(step)}", body_style))
            if q.get("concept_explanation"):
                story.append(Paragraph(f"<b>Concept:</b> {_safe(q.get('concept_explanation'))}", body_style))
            final_ans = q.get("corrected_answer") or q.get("final_answer")
            if final_ans:
                story.append(Paragraph(f"<b>Final / Corrected Answer:</b> {_safe(final_ans)}", body_style))
            story.append(Spacer(1, 6))

    # Mistakes & Unclear Flags
    mistakes = study_data.get("detected_mistakes") or []
    if mistakes:
        story.append(Paragraph("2. Detected Mistakes Summary", h2_style))
        for m in mistakes:
            story.append(Paragraph(f"• {_safe(m)}", body_style))

    unclear = study_data.get("unclear_segments") or []
    if unclear:
        story.append(Paragraph("3. Unclear Content Requiring Review", h2_style))
        for u in unclear:
            story.append(Paragraph(f"• {_safe(u)}", body_style))

    # Final Corrected Study Notes
    story.append(Paragraph("4. Final Corrected & Structured Study Notes", h2_style))
    story.append(Paragraph(_safe(study_data.get("final_corrected_notes") or "Not generated"), body_style))

    # Original Extracted Text
    story.append(Paragraph("5. Extracted Original Material (Preserved)", h2_style))
    story.append(Paragraph(_safe(study_data.get("extracted_original_text") or "(None)"), mono_style))

    doc.build(story)
    return output_path
