"""Memory Agent: retrieves and synthesizes persistent laboratory records across restarts."""

import json
from typing import Any
from sqlalchemy.orm import Session

from app.services.gemini_service import GeminiConfigurationError, gemini_service
from app.tools.memory_tools import search_experiments_tool

SYSTEM_INSTRUCTION = """You are the TraceLab Persistent Memory Agent.
You answer researcher questions strictly using the provided stored experiment records retrieved from the SQLite database.

Rules:
- Cite specific Experiment IDs and titles when referencing stored values.
- NEVER fabricate measurements, dates, or observations that are not in the retrieved records.
- If a requested value is missing or unrecorded, state explicitly that it is missing in the stored record.
- Distinguish clearly between confirmed facts and unanswered questions."""


class MemoryAgent:
    """Queries SQLite persistent experiment records and synthesizes grounded answers."""

    def search_memory(self, db: Session, query: str, limit: int = 10) -> dict[str, Any]:
        search_res = search_experiments_tool(db, query=query, limit=limit)
        matched = search_res["experiments"]

        if not matched:
            return {
                "query": query,
                "answer": "No matching stored experiments were found in the TraceLab database.",
                "matched_experiments": [],
                "citations": [],
            }

        citations = [f"Experiment #{exp['id']}: {exp['title']}" for exp in matched]
        prompt = (
            f"User memory query: {query}\n\n"
            f"Retrieved database records:\n{json.dumps(matched, indent=2)}\n\n"
            "Answer the user's query concisely using ONLY the retrieved database records above. "
            "Explicitly mention if any requested measurements or fields are missing."
        )

        try:
            answer = gemini_service.generate_text(prompt=prompt, system_instruction=SYSTEM_INSTRUCTION)
        except GeminiConfigurationError:
            raise

        return {
            "query": query,
            "answer": answer,
            "matched_experiments": matched,
            "citations": citations,
        }


memory_agent = MemoryAgent()
