"""Validated tool registry and Gemini FunctionDeclaration definitions."""

from typing import Any
from google.genai import types
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.tools.analysis_tools import (
    calculate_completeness_tool,
    compare_experiments_tool,
    detect_missing_fields_tool,
    evaluate_reproducibility_tool,
    generate_experiment_report_tool,
)
from app.tools.experiment_tools import (
    create_experiment_tool,
    get_experiment_tool,
    save_observation_tool,
    update_experiment_tool,
)
from app.tools.memory_tools import search_experiments_tool


class _GetExperimentArgs(BaseModel):
    experiment_id: int = Field(..., ge=1)


class _SearchExperimentsArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)


class _SaveObservationArgs(BaseModel):
    experiment_id: int = Field(..., ge=1)
    observation: str = Field(..., min_length=1, max_length=2000)


class _UpdateExperimentArgs(BaseModel):
    experiment_id: int = Field(..., ge=1)
    objective: str | None = None
    experiment_date: str | None = None
    conditions: dict[str, Any] | None = None
    correction_note: str | None = None


class _CompareExperimentsArgs(BaseModel):
    experiment_id_a: int = Field(..., ge=1)
    experiment_id_b: int = Field(..., ge=1)


class _GenerateReportArgs(BaseModel):
    experiment_id: int = Field(..., ge=1)
    report_type: str = Field(default="pdf", pattern="^(pdf|json)$")


class _CreateExperimentArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    original_notes: str = Field(default="")
    category: str | None = None
    objective: str | None = None


def get_gemini_tool_declarations() -> list[types.FunctionDeclaration]:
    """Return strictly typed Gemini FunctionDeclarations for controlled backend tools."""
    return [
        types.FunctionDeclaration(
            name="create_experiment",
            description="Create a new persistent experiment record from a title and notes.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "title": types.Schema(type=types.Type.STRING, description="Short descriptive experiment title"),
                    "original_notes": types.Schema(type=types.Type.STRING, description="Verbatim raw lab notes"),
                    "category": types.Schema(type=types.Type.STRING, description="Scientific discipline/category"),
                    "objective": types.Schema(type=types.Type.STRING, description="Experiment objective if stated"),
                },
                required=["title"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_experiment",
            description="Retrieve the complete structured record and unanswered questions for an experiment ID.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER, description="Numeric ID of the experiment"),
                },
                required=["experiment_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="update_experiment",
            description="Update confirmed fields (objective, experiment_date, conditions) on an existing experiment.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER),
                    "objective": types.Schema(type=types.Type.STRING),
                    "experiment_date": types.Schema(type=types.Type.STRING),
                    "conditions": types.Schema(type=types.Type.OBJECT),
                    "correction_note": types.Schema(type=types.Type.STRING),
                },
                required=["experiment_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="search_experiments",
            description="Search persistent SQLite memory across saved experiments by keywords, materials, measurements, or experiment ID.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(type=types.Type.STRING, description="Search query or natural-language filter"),
                    "limit": types.Schema(type=types.Type.INTEGER, description="Maximum records to return (1-20)"),
                },
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="save_observation",
            description="Append a user-confirmed observation string to an existing experiment.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER),
                    "observation": types.Schema(type=types.Type.STRING),
                },
                required=["experiment_id", "observation"],
            ),
        ),
        types.FunctionDeclaration(
            name="detect_missing_fields",
            description="Inspect an experiment for missing fields, missing units, ambiguous conditions, and open questions.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER),
                },
                required=["experiment_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="calculate_completeness",
            description="Calculate and return the documentation completeness percentage (0-100) for an experiment.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER),
                },
                required=["experiment_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="compare_experiments",
            description="Compare two stored experiments side-by-side across materials, conditions, measurements, and completeness.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id_a": types.Schema(type=types.Type.INTEGER),
                    "experiment_id_b": types.Schema(type=types.Type.INTEGER),
                },
                required=["experiment_id_a", "experiment_id_b"],
            ),
        ),
        types.FunctionDeclaration(
            name="evaluate_reproducibility",
            description="Evaluate whether documentation is sufficiently detailed for independent reproduction.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER),
                },
                required=["experiment_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="generate_experiment_report",
            description="Generate a formal PDF or JSON documentation report for a stored experiment.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "experiment_id": types.Schema(type=types.Type.INTEGER),
                    "report_type": types.Schema(type=types.Type.STRING, description="pdf or json"),
                },
                required=["experiment_id"],
            ),
        ),
    ]


def execute_validated_tool(db: Session, tool_name: str, raw_args: dict[str, Any]) -> dict[str, Any]:
    """Validate tool name and arguments against strict Pydantic schemas before executing."""
    try:
        if tool_name == "create_experiment":
            args = _CreateExperimentArgs(**raw_args)
            return create_experiment_tool(db, **args.model_dump())
        if tool_name == "get_experiment":
            args = _GetExperimentArgs(**raw_args)
            return get_experiment_tool(db, args.experiment_id)
        if tool_name == "update_experiment":
            args = _UpdateExperimentArgs(**raw_args)
            return update_experiment_tool(db, **args.model_dump())
        if tool_name == "search_experiments":
            args = _SearchExperimentsArgs(**raw_args)
            return search_experiments_tool(db, args.query, args.limit)
        if tool_name == "save_observation":
            args = _SaveObservationArgs(**raw_args)
            return save_observation_tool(db, args.experiment_id, args.observation)
        if tool_name == "detect_missing_fields":
            args = _GetExperimentArgs(**raw_args)
            return detect_missing_fields_tool(db, args.experiment_id)
        if tool_name == "calculate_completeness":
            args = _GetExperimentArgs(**raw_args)
            return calculate_completeness_tool(db, args.experiment_id)
        if tool_name == "compare_experiments":
            args = _CompareExperimentsArgs(**raw_args)
            return compare_experiments_tool(db, args.experiment_id_a, args.experiment_id_b)
        if tool_name == "evaluate_reproducibility":
            args = _GetExperimentArgs(**raw_args)
            return evaluate_reproducibility_tool(db, args.experiment_id)
        if tool_name == "generate_experiment_report":
            args = _GenerateReportArgs(**raw_args)
            result = generate_experiment_report_tool(db, args.experiment_id, args.report_type)
            # Ensure datetime serializes cleanly for Gemini tool response
            if "report" in result and "created_at" in result["report"]:
                dt = result["report"]["created_at"]
                if hasattr(dt, "isoformat"):
                    result["report"]["created_at"] = dt.isoformat()
            return result
        return {"error": f"Tool '{tool_name}' is not permitted."}
    except ValidationError as exc:
        return {"error": f"Invalid arguments for tool '{tool_name}': {exc.errors()}"}
    except Exception as exc:
        return {"error": f"Tool execution error in '{tool_name}': {exc}"}
