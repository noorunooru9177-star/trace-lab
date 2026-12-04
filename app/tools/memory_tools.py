"""Validated persistent memory search tools."""

import json
import re
from typing import Any
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.models import Experiment
from app.tools.experiment_tools import _serialize_experiment


def search_experiments_tool(db: Session, query: str, limit: int = 10) -> dict[str, Any]:
    """Search stored experiments using safe ORM queries and relevance scoring."""
    safe_limit = max(1, min(limit, 50))
    all_experiments = db.query(Experiment).order_by(desc(Experiment.updated_at), desc(Experiment.id)).all()

    q_lower = (query or "").strip().lower()
    if not q_lower:
        selected = all_experiments[:safe_limit]
        return {
            "count": len(selected),
            "experiments": [_serialize_experiment(e) for e in selected],
        }

    # Check if user explicitly referenced an experiment ID like "experiment 3" or "#3"
    id_matches = [int(m) for m in re.findall(r"(?:experiment\s*#?|#)\s*(\d+)", q_lower)]
    tokens = [t for t in re.findall(r"[a-z0-9°Ω]+", q_lower) if len(t) > 1]

    scored: list[tuple[int, Experiment]] = []
    for exp in all_experiments:
        score = 0
        if exp.id in id_matches:
            score += 100
        blob = " ".join([
            exp.title or "",
            exp.category or "",
            exp.objective or "",
            exp.original_notes or "",
            json.dumps(exp.materials or []),
            json.dumps(exp.equipment or []),
            json.dumps(exp.quantities or []),
            json.dumps(exp.conditions or {}),
            json.dumps(exp.observations or []),
            json.dumps(exp.results or []),
        ]).lower()

        for tok in tokens:
            if tok in blob:
                score += 3
            if exp.title and tok in exp.title.lower():
                score += 5

        # Special phrase handling for "last two" / "recent"
        if any(phrase in q_lower for phrase in ["last two", "latest", "recent", "previous"]):
            score += 1

        if score > 0:
            scored.append((score, exp))

    scored.sort(key=lambda pair: (pair[0], pair[1].id), reverse=True)
    matched = [exp for _, exp in scored[:safe_limit]]
    if not matched and any(phrase in q_lower for phrase in ["all", "last", "recent", "compare"]):
        matched = all_experiments[:safe_limit]

    return {
        "count": len(matched),
        "experiments": [_serialize_experiment(e) for e in matched],
    }
