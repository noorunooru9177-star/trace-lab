"""Universal Study Tools Agent: Explanations, Notes, Important Q&A, Quizzes, Flashcards, Doubts, PDF Q&A, Practice."""

from typing import Any
from sqlalchemy.orm import Session

from app.database.models import StudyDoubt, StudyRecord
from app.services.gemini_service import gemini_service
from app.services.language_service import LanguageConfig, build_language_instruction

TOOLS_SYSTEM_INSTRUCTION = """You are the TraceLab AI Universal Study Tools Engine.
Provide accurate, clear, academically rigorous educational outputs tailored to the student's requested output language and writing style.
Never fabricate facts when answering strictly from a provided PDF or study record—if a document does not contain the answer, state that clearly."""


def _resolve_context(db: Session, study_record_id: int | None, content: str | None) -> tuple[str, StudyRecord | None]:
    record = db.get(StudyRecord, study_record_id) if study_record_id else None
    text_parts: list[str] = []
    if record:
        text_parts.append(f"Subject: {record.subject} | Topic: {record.topic}")
        if record.final_corrected_notes:
            text_parts.append(f"Corrected Notes:\n{record.final_corrected_notes}")
        elif record.extracted_original_text:
            text_parts.append(f"Source Material:\n{record.extracted_original_text}")
    if content and content.strip():
        text_parts.append(content.strip())
    combined = "\n\n".join(text_parts).strip()
    return combined, record


class StudyToolsAgent:
    """Implements all 9 Universal Study Tools powered by Gemini and persisted in SQLite."""

    def smart_explain(
        self,
        db: Session,
        topic_or_concept: str,
        subject: str | None = None,
        study_record_id: int | None = None,
        language: LanguageConfig | None = None,
    ) -> dict[str, Any]:
        lang = language or LanguageConfig()
        ctx, _ = _resolve_context(db, study_record_id, None)
        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Subject: {subject or 'Auto-detect'}\n"
            f"Reference Context:\n{ctx or 'None'}\n\n"
            f"Concept to explain in simple, intuitive language:\n{topic_or_concept}\n\n"
            "Return JSON with keys:\n"
            '- "simple_explanation": string\n'
            '- "key_intuition": string (analogy or core takeaway)\n'
            '- "formulas_or_rules": list of strings\n'
            '- "worked_example": string\n'
            '- "common_pitfalls": list of strings'
        )
        return gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)

    def generate_notes(
        self,
        db: Session,
        study_record_id: int | None = None,
        content: str | None = None,
        subject: str | None = None,
        language: LanguageConfig | None = None,
    ) -> dict[str, Any]:
        lang = language or LanguageConfig()
        ctx, record = _resolve_context(db, study_record_id, content)
        if not ctx:
            raise ValueError("Provide study content or a valid study_record_id to generate notes.")

        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Subject: {subject or (record.subject if record else 'Auto-detect')}\n"
            f"Study Material:\n{ctx}\n\n"
            "Return JSON with keys:\n"
            '- "short_notes": list of concise bullet points for quick revision\n'
            '- "detailed_notes": string (structured, clear, comprehensive explanation)\n'
            '- "chapter_summary": string (concise big-picture summary)\n'
            '- "key_terms": list of objects {"term": string, "definition": string}'
        )
        res = gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)
        if record:
            record.summary_notes = res
            db.add(record)
            db.commit()
        return res

    def generate_important_questions(
        self,
        db: Session,
        study_record_id: int | None = None,
        content: str | None = None,
        count: int = 6,
        language: LanguageConfig | None = None,
    ) -> dict[str, Any]:
        lang = language or LanguageConfig()
        ctx, record = _resolve_context(db, study_record_id, content)
        if not ctx:
            raise ValueError("Provide study content or a valid study_record_id.")

        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Generate {count} high-yield important exam/study questions with complete model answers from this material:\n{ctx}\n\n"
            "Return JSON with key:\n"
            '- "questions": list of objects {"question": string, "difficulty": "easy"|"medium"|"hard", "answer": string, "key_concept": string}'
        )
        res = gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)
        items = res.get("questions") if isinstance(res.get("questions"), list) else []
        if record:
            record.important_questions = items
            db.add(record)
            db.commit()
        return {"questions": items}

    def generate_quiz(
        self,
        db: Session,
        study_record_id: int | None = None,
        content: str | None = None,
        count: int = 5,
        difficulty: str = "medium",
        language: LanguageConfig | None = None,
    ) -> dict[str, Any]:
        lang = language or LanguageConfig()
        ctx, record = _resolve_context(db, study_record_id, content)
        if not ctx:
            raise ValueError("Provide study content or a valid study_record_id.")

        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Generate {count} {difficulty}-difficulty multiple-choice quiz questions based on:\n{ctx}\n\n"
            "Return JSON with key:\n"
            '- "quiz": list of objects {"id": integer, "question": string, "options": list of 4 strings, "correct_index": integer (0-3), "explanation": string}'
        )
        res = gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)
        items = res.get("quiz") if isinstance(res.get("quiz"), list) else []
        if record:
            record.quiz_questions = items
            db.add(record)
            db.commit()
        return {"quiz": items}

    def generate_flashcards(
        self,
        db: Session,
        study_record_id: int | None = None,
        content: str | None = None,
        count: int = 8,
        language: LanguageConfig | None = None,
    ) -> dict[str, Any]:
        lang = language or LanguageConfig()
        ctx, record = _resolve_context(db, study_record_id, content)
        if not ctx:
            raise ValueError("Provide study content or a valid study_record_id.")

        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Create {count} concise revision flashcards based on:\n{ctx}\n\n"
            "Return JSON with key:\n"
            '- "flashcards": list of objects {"id": integer, "front": string, "back": string, "hint": string}'
        )
        res = gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)
        items = res.get("flashcards") if isinstance(res.get("flashcards"), list) else []
        if record:
            record.flashcards = items
            db.add(record)
            db.commit()
        return {"flashcards": items}

    def solve_doubt(
        self,
        db: Session,
        question: str,
        study_record_id: int | None = None,
        attachments: list[tuple[bytes, str]] | None = None,
        mode: str = "doubt",
        language: LanguageConfig | None = None,
    ) -> StudyDoubt:
        lang = language or LanguageConfig()
        ctx, record = _resolve_context(db, study_record_id, None)
        mode_note = (
            "Answer strictly using the attached PDF or provided PDF study material and cite relevant sections. "
            "If the PDF does not cover the question, state that clearly."
            if mode == "pdf_qa"
            else "Solve the student's academic doubt clearly with step-by-step reasoning and concept clarity."
        )

        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"{mode_note}\n\n"
            f"Stored Study Material Context:\n{ctx or 'None'}\n\n"
            f"Student Question:\n{question.strip()}"
        )
        answer_text = gemini_service.generate_text(
            prompt=prompt,
            system_instruction=TOOLS_SYSTEM_INSTRUCTION,
            attachments=attachments,
        )

        doubt = StudyDoubt(
            study_record_id=record.id if record else None,
            mode=mode,
            user_input=question.strip(),
            ai_response=answer_text,
        )
        db.add(doubt)
        db.commit()
        db.refresh(doubt)
        return doubt

    def verify_answer(
        self,
        question: str,
        student_answer: str,
        subject: str | None = None,
        language: LanguageConfig | None = None,
    ) -> dict[str, Any]:
        lang = language or LanguageConfig()
        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Subject: {subject or 'Auto-detect'}\n"
            f"Question:\n{question}\n\n"
            f"Student's Answer:\n{student_answer}\n\n"
            "Independently verify the student's answer. Return JSON with:\n"
            '- "status": one of ["correct", "incorrect", "needs_review", "unclear"]\n'
            '- "is_correct": boolean or null\n'
            '- "mistakes": list of strings\n'
            '- "explanation": string\n'
            '- "corrected_answer": string\n'
            '- "step_by_step_solution": list of strings'
        )
        return gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)

    def evaluate_practice(
        self,
        db: Session,
        question: str,
        student_attempt: str,
        subject: str | None = None,
        study_record_id: int | None = None,
        language: LanguageConfig | None = None,
    ) -> StudyDoubt:
        lang = language or LanguageConfig()
        prompt = (
            f"{build_language_instruction(lang)}\n\n"
            f"Subject: {subject or 'Auto-detect'}\n"
            f"Practice Question:\n{question}\n\n"
            f"Student Attempt:\n{student_attempt}\n\n"
            "Evaluate the student's practice attempt constructively. Return JSON with:\n"
            '- "is_correct": boolean\n'
            '- "status": "correct" | "incorrect" | "needs_review"\n'
            '- "score_percent": integer (0-100)\n'
            '- "what_is_good": list of strings\n'
            '- "what_needs_correction": list of strings\n'
            '- "hint_or_next_step": string\n'
            '- "worked_solution": list of strings\n'
            '- "feedback_summary": string'
        )
        parsed = gemini_service.generate_json(prompt=prompt, system_instruction=TOOLS_SYSTEM_INSTRUCTION)
        doubt = StudyDoubt(
            study_record_id=study_record_id,
            mode="practice",
            user_input=f"Q: {question}\nAttempt: {student_attempt}",
            ai_response=str(parsed.get("feedback_summary") or "Practice evaluation complete."),
            is_correct=parsed.get("is_correct") if isinstance(parsed.get("is_correct"), bool) else None,
            feedback_json=parsed,
        )
        db.add(doubt)
        db.commit()
        db.refresh(doubt)
        return doubt


study_tools_agent = StudyToolsAgent()
