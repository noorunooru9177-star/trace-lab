"""Universal Study Assistant Agent: 10-step multimodal OCR, auto-workflow detection, subject-specific solver & verifier."""

from typing import Any
from sqlalchemy.orm import Session

from app.database.models import StudyRecord
from app.services.gemini_service import gemini_service
from app.services.language_service import LanguageConfig, build_language_instruction

STUDY_SYSTEM_INSTRUCTION = """You are the TraceLab AI Universal Study Assistant.
You process uploaded study materials (images of handwritten notes, textbook pages, PDFs, typed notes, question papers, worksheets) across ALL academic subjects:
- Mathematics: step-by-step calculations, formula verification, calculation mistake detection, solving methods.
- Physics: numerical problems, equation & unit verification, physical concept explanations, calculation steps.
- Chemistry: balance chemical equations, verify chemical formulas, solve numerical problems, explain reactions.
- Biology: correct definitions, verify scientific terminology, explain concepts, organize long answers.
- Computer Science: solve programming problems, debug code, explain algorithms, correct syntax & logical errors (C, C++, Python, Java, JS, SQL, etc.).
- English: correct spelling, grammar, sentence structure, vocabulary explanations.
- History & Geography: verify factual accuracy, explain events/concepts, flag inaccuracies.
- Economics & Engineering (Civil, Mechanical, Electrical, Electronics): numerical problem solving, technical formula verification, unit checking, concept clarity.

AUTOMATIC WORKFLOW DETECTION (NEVER ask user to pick manually):
- "questions_only" (Workflow A): Material contains questions without student answers -> solve every identifiable question step-by-step with formulas, concepts, and final_answer. Set status="solved", is_correct=null.
- "questions_with_answers" (Workflow B): Material contains questions AND existing student answers -> preserve original student_answer verbatim, independently verify each answer, set status to "correct" | "incorrect" | "needs_review" | "unclear", explain mistakes, and provide corrected_answer.
- "mixed": Some questions have student answers and others do not -> verify existing answers AND solve unanswered questions.
- "study_notes": Explanatory notes/textbook pages without discrete questions -> audit for errors, fix terminology/spelling/math/facts, and organize into final_corrected_notes.

HONESTY & CLARITY RULE:
- If handwriting, diagrams, or text are illegible or missing critical data, mark status="unclear" and add the segment to unclear_segments rather than guessing!
- Return ONLY valid JSON."""


STUDY_PROMPT_TEMPLATE = """Run the TraceLab AI Universal Study Processing Pipeline on the provided material.

{language_directive}

User Text / Context (if provided):
\"\"\"
{notes_text}
\"\"\"

Return a JSON object with these exact keys:
- "title": string (concise study record title)
- "subject": string (e.g., "Mathematics", "Physics", "Chemistry", "Biology", "Computer Science", "English", "History", "Geography", "Economics", "Civil Engineering", "Mechanical Engineering", "Electrical Engineering", "Electronics", or specific subject)
- "topic": string (specific chapter or concept)
- "detected_workflow": one of ["questions_only", "questions_with_answers", "mixed", "study_notes"]
- "extracted_original_text": string (complete extracted text from the image/PDF/notes, marking illegible regions as [UNCLEAR: ...])
- "detected_questions": list of objects, each with:
  - "id": integer (1, 2, 3...)
  - "question_text": string
  - "student_answer": string or null (verbatim student answer if present in input)
  - "status": one of ["correct", "incorrect", "needs_review", "unclear", "solved"]
  - "is_correct": boolean or null
  - "step_by_step_solution": list of strings
  - "concept_explanation": string
  - "formulas_used": list of strings
  - "final_answer": string
  - "detected_mistakes": list of strings
  - "corrected_answer": string or null
- "detected_mistakes": list of strings (overall mistakes detected across notes or answers)
- "unclear_segments": list of strings (parts that were illegible/ambiguous and need clarification)
- "final_corrected_notes": string (clean, corrected, well-structured study notes in the target output language)"""


class UniversalStudyAgent:
    """Executes the 10-step Universal Study Assistant pipeline with SQLite persistence."""

    def process_material(
        self,
        db: Session,
        source_type: str = "text",
        notes_text: str = "",
        attachments: list[tuple[bytes, str]] | None = None,
        filename: str | None = None,
        mime_type: str | None = None,
        language: LanguageConfig | None = None,
        title_hint: str | None = None,
    ) -> StudyRecord:
        lang = language or LanguageConfig()
        prompt = STUDY_PROMPT_TEMPLATE.format(
            language_directive=build_language_instruction(lang),
            notes_text=notes_text.strip() or "(Analyze attached image/PDF study material.)",
        )

        parsed = gemini_service.generate_json(
            prompt=prompt,
            system_instruction=STUDY_SYSTEM_INSTRUCTION,
            attachments=attachments,
        )

        record = StudyRecord(
            title=str(title_hint or parsed.get("title") or "Untitled Study Session")[:255],
            source_type=source_type[:40],
            source_filename=filename,
            source_mime_type=mime_type,
            extracted_original_text=str(parsed.get("extracted_original_text") or notes_text or ""),
            subject=str(parsed.get("subject") or "General")[:120],
            topic=str(parsed.get("topic") or "General Topic")[:255],
            detected_workflow=str(parsed.get("detected_workflow") or "study_notes")[:40],
            detected_questions=(
                parsed.get("detected_questions")
                if isinstance(parsed.get("detected_questions"), list)
                else []
            ),
            detected_mistakes=(
                parsed.get("detected_mistakes")
                if isinstance(parsed.get("detected_mistakes"), list)
                else []
            ),
            unclear_segments=(
                parsed.get("unclear_segments")
                if isinstance(parsed.get("unclear_segments"), list)
                else []
            ),
            final_corrected_notes=str(parsed.get("final_corrected_notes") or ""),
            language_settings=lang.model_dump(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record


universal_study_agent = UniversalStudyAgent()
