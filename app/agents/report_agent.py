"""Report Generation Agent: builds structured JSON and ReportLab PDF reports with mandatory warnings."""

from typing import Any
from sqlalchemy.orm import Session

from app.tools.analysis_tools import generate_experiment_report_tool


class ReportAgent:
    """Coordinates experiment report compilation and PDF/JSON generation."""

    def generate(self, db: Session, experiment_id: int, report_type: str = "pdf") -> dict[str, Any]:
        return generate_experiment_report_tool(db=db, experiment_id=experiment_id, report_type=report_type)


report_agent = ReportAgent()
