"""Handwritten Lab Notes Scanner Agent using Gemini multimodal OCR and scientific terminology checks."""

from typing import Any
from sqlalchemy.orm import Session

from app.database.models import LabScan
from app.services.gemini_service import gemini_service
from app.services.language_service import LanguageConfig, build_language_instruction

SCANNER_SYSTEM_INSTRUCTION = """You are the TraceLab AI Handwritten Lab Notes Scanner.
You transcribe handwritten or photographed laboratory notebook pages and audit them for spelling, grammar, unclear handwriting, and scientific terminology accuracy.

STRICT SCIENTIFIC INTEGRITY RULES:
1. NEVER invent, guess, or fabricate experimental readings, numbers, units, dates, or observations.
2. If any handwritten word, symbol, or measurement is smudged, ambiguous, or illegible, mark it as [UNCLEAR: ...] in extracted_original_text AND add a descriptive entry to unclear_handwriting_flags.
3. Preserve all original experimental measurements verbatim.
4. Correct spelling, grammar, and inaccurate scientific terminology in corrected_text without altering the recorded experimental values.
5. Return ONLY valid JSON."""


SCANNER_PROMPT_TEMPLATE = """Analyze the provided handwritten/photographed laboratory notebook material.

{language_directive}

Additional Researcher Context (if any):
{notes_text}

Return a JSON object with these exact keys:
- "extracted_original_text": string (verbatim transcription from the page/notes; mark illegible spots as [UNCLEAR: reason])
- "corrected_text": string (cleaned, well-organized laboratory notes with spelling, grammar, and scientific terminology corrected, preserving all original readings)
- "spelling_grammar_errors": list of objects {{"original": string, "corrected": string, "explanation": string}}
- "unclear_handwriting_flags": list of strings (specific locations/readings where handwriting is unclear and needs researcher confirmation)
- "terminology_issues": list of objects {{"term": string, "suggested_term": string, "reason": string}}"""


class LabScannerAgent:
    """Multimodal handwritten lab notebook OCR, error correction, and terminology audit agent."""

    def scan_notes(
        self,
        db: Session,
        notes_text: str = "",
        attachments: list[tuple[bytes, str]] | None = None,
        filename: str | None = None,
        mime_type: str | None = None,
        language: LanguageConfig | None = None,
    ) -> LabScan:
        lang = language or LanguageConfig()
        prompt = SCANNER_PROMPT_TEMPLATE.format(
            language_directive=build_language_instruction(lang),
            notes_text=notes_text.strip() or "(No supplemental typed text provided; rely on attached image/PDF.)",
        )

        parsed = gemini_service.generate_json(
            prompt=prompt,
            system_instruction=SCANNER_SYSTEM_INSTRUCTION,
            attachments=attachments,
        )

        scan = LabScan(
            filename=filename,
            mime_type=mime_type,
            extracted_original_text=str(parsed.get("extracted_original_text") or notes_text or ""),
            corrected_text=str(parsed.get("corrected_text") or ""),
            spelling_grammar_errors=(
                parsed.get("spelling_grammar_errors")
                if isinstance(parsed.get("spelling_grammar_errors"), list)
                else []
            ),
            unclear_handwriting_flags=(
                parsed.get("unclear_handwriting_flags")
                if isinstance(parsed.get("unclear_handwriting_flags"), list)
                else []
            ),
            terminology_issues=(
                parsed.get("terminology_issues")
                if isinstance(parsed.get("terminology_issues"), list)
                else []
            ),
            language_settings=lang.model_dump(),
        )
        db.add(scan)
        db.commit()
        db.refresh(scan)
        return scan


lab_scanner_agent = LabScannerAgent()
