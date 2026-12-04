"""Experiment Understanding Agent: extracts structured, verifiable lab data from raw notes."""

from typing import Any

from app.services.gemini_service import gemini_service

SYSTEM_INSTRUCTION = """You are the TraceLab Experiment Understanding Agent.
Your task is to parse raw, messy laboratory notes into a strictly honest structured JSON object.

STRICT SCIENTIFIC INTEGRITY RULES:
1. NEVER invent, guess, or fabricate measurements, units, dates, material identities, concentrations, or temperatures.
2. If something is stated vaguely (e.g., "room temperature", "metal wire", "changed slightly", "acid", "today"), preserve that exact wording and mark it as ambiguous/incomplete rather than filling in numbers.
3. Separate explicitly stated facts (confirmed=true, inferred=false) from cautious inferences (confirmed=false, inferred=true).
4. Preserve all numeric measurements and units accurately (e.g., 4.2 ohms).
5. Return ONLY valid JSON matching the requested schema."""


EXTRACTION_PROMPT_TEMPLATE = """Analyze the following raw laboratory notes and return a structured JSON object with these exact keys:
- "title": string (concise, descriptive experiment title; use title_hint if provided: {title_hint})
- "category": string or null (e.g., "Physics", "Chemistry", "Biology", "Materials Science", "Electronics")
- "objective": string or null (ONLY if stated or clearly implied; if inferred, add an entry in inferred_notes)
- "materials": list of objects {{"name": string, "specification": string or null, "confirmed": boolean, "inferred": boolean}}
- "equipment": list of objects {{"name": string, "specification": string or null, "confirmed": boolean, "inferred": boolean}}
- "quantities": list of objects {{"item": string, "value": number or string or null, "unit": string or null, "raw_text": string, "trial": string or null, "confirmed": boolean, "inferred": boolean, "ambiguous": boolean}}
- "conditions": object mapping condition name to value string (e.g. {{"temperature": "room temperature (exact numeric value not recorded)"}})
- "experiment_date": string or null (exact date if given, or relative string like "today" if only relative date is mentioned)
- "procedure": list of strings (documented steps in order; empty list if none documented)
- "observations": list of strings (exact recorded observations)
- "results": list of strings (final conclusions or numerical results explicitly stated)
- "inferred_notes": list of strings (any cautious inferences clearly labeled as [Inferred])
- "safety_notes": list of strings (responsible laboratory safety reminders if any hazardous substances, heat, electricity, or equipment are mentioned)
- "assistant_summary": string (2-3 sentence honest summary of what was recorded vs what needs clarification)

Raw Laboratory Notes:
\"\"\"
{notes}
\"\"\""""


class ExperimentUnderstandingAgent:
    """Extracts structured experiment fields from raw laboratory notes using Gemini."""

    def understand_notes(self, notes: str, title_hint: str | None = None) -> dict[str, Any]:
        prompt = EXTRACTION_PROMPT_TEMPLATE.format(
            notes=notes.strip(),
            title_hint=title_hint or "None",
        )
        parsed = gemini_service.generate_json(
            prompt=prompt,
            system_instruction=SYSTEM_INSTRUCTION,
        )
        # Normalize defaults safely
        return {
            "title": str(parsed.get("title") or title_hint or "Untitled Experiment")[:255],
            "category": parsed.get("category"),
            "objective": parsed.get("objective"),
            "materials": parsed.get("materials") if isinstance(parsed.get("materials"), list) else [],
            "equipment": parsed.get("equipment") if isinstance(parsed.get("equipment"), list) else [],
            "quantities": parsed.get("quantities") if isinstance(parsed.get("quantities"), list) else [],
            "conditions": parsed.get("conditions") if isinstance(parsed.get("conditions"), dict) else {},
            "experiment_date": parsed.get("experiment_date"),
            "procedure": parsed.get("procedure") if isinstance(parsed.get("procedure"), list) else [],
            "observations": parsed.get("observations") if isinstance(parsed.get("observations"), list) else [],
            "results": parsed.get("results") if isinstance(parsed.get("results"), list) else [],
            "inferred_notes": parsed.get("inferred_notes") if isinstance(parsed.get("inferred_notes"), list) else [],
            "safety_notes": parsed.get("safety_notes") if isinstance(parsed.get("safety_notes"), list) else [],
            "assistant_summary": str(
                parsed.get("assistant_summary")
                or "Experiment notes analyzed. Review the extracted fields and open clarification questions."
            ),
        }


experiment_understanding_agent = ExperimentUnderstandingAgent()
