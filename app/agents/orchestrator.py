"""Main TraceLab Agent Orchestrator coordinating multi-turn capture, follow-ups, and tool-calling chat."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from google.genai import types
from sqlalchemy.orm import Session

from app.agents.experiment_agent import experiment_understanding_agent
from app.agents.gap_agent import gap_detection_agent
from app.database.models import Conversation, Experiment, ExperimentQuestion
from app.services.completeness_service import detect_safety_hazards, evaluate_completeness
from app.services.gemini_service import gemini_service
from app.tools.experiment_tools import update_experiment_tool
from app.tools.registry import execute_validated_tool, get_gemini_tool_declarations

FOLLOWUP_SYSTEM_INSTRUCTION = """You are the TraceLab Intelligent Follow-up Agent.
The user is answering clarification questions or adding details to an EXISTING laboratory experiment.

STRICT RULES:
1. Extract ONLY facts explicitly confirmed in the user's message. NEVER invent values.
2. Preserve existing fields unless the user explicitly corrects or appends to them.
3. Return ONLY valid JSON."""


CHAT_SYSTEM_INSTRUCTION = """You are TraceLab — Every Experiment, Repeatable, an intelligent laboratory documentation assistant.

CORE RESPONSIBILITIES & TRUST RULES:
1. You have access to real backend tools (search_experiments, get_experiment, create_experiment, update_experiment, save_observation, detect_missing_fields, calculate_completeness, compare_experiments, evaluate_reproducibility, generate_experiment_report). ALWAYS use tools when inspecting stored experiments, recording new user-confirmed facts, comparing experiments, evaluating reproducibility, or generating reports.
2. NEVER invent measurements, units, dates, materials, or observations.
3. Explicitly distinguish recorded facts from scientific hypotheses or possible explanations. Mention uncertainty clearly.
4. Never claim an experiment is scientifically validated without evidence.
5. Never expose internal reasoning chains; give concise, clear, evidence-backed responses.
6. Provide laboratory safety reminders and defer to institutional SOPs and qualified supervision whenever hazards (acids, heat, high voltage, toxic chemicals, etc.) are mentioned. Never provide unsafe instructions or suggest bypassing safety rules."""


class TraceLabOrchestrator:
    """Coordinates multi-agent workflows and persists session conversation memory."""

    def _record_turn(
        self,
        db: Session,
        session_id: str,
        role: str,
        message: str,
        experiment_id: int | None = None,
        metadata_json: dict[str, Any] | None = None,
    ) -> None:
        row = Conversation(
            session_id=session_id,
            experiment_id=experiment_id,
            role=role,
            message=message,
            metadata_json=metadata_json,
        )
        db.add(row)
        db.commit()

    def analyze_notes(
        self,
        db: Session,
        notes: str,
        session_id: str | None = None,
        experiment_id: int | None = None,
        title_hint: str | None = None,
    ) -> dict[str, Any]:
        sid = (session_id or f"session-{uuid.uuid4().hex[:10]}").strip()
        executed_tools: list[str] = []

        # 1. Experiment Understanding Agent (Gemini)
        extracted = experiment_understanding_agent.understand_notes(notes=notes, title_hint=title_hint)
        safety_reminders = list(
            dict.fromkeys([*extracted.get("safety_notes", []), *detect_safety_hazards(notes)])
        )

        # 2. Persist or update existing experiment (preserving original_notes)
        if experiment_id is not None:
            exp = db.get(Experiment, experiment_id)
            if not exp:
                raise ValueError(f"Experiment #{experiment_id} not found.")
            combined_notes = f"{exp.original_notes}\n\n[Additional Note]: {notes.strip()}".strip()
            exp.original_notes = combined_notes
            update_experiment_tool(
                db=db,
                experiment_id=exp.id,
                title=extracted["title"] if not exp.title else None,
                category=extracted["category"] or exp.category,
                objective=extracted["objective"] or exp.objective,
                materials=[*(exp.materials or []), *extracted["materials"]],
                equipment=[*(exp.equipment or []), *extracted["equipment"]],
                quantities=[*(exp.quantities or []), *extracted["quantities"]],
                conditions={**(exp.conditions or {}), **extracted["conditions"]},
                experiment_date=extracted["experiment_date"] or exp.experiment_date,
                procedure=[*(exp.procedure or []), *extracted["procedure"]],
                observations=[*(exp.observations or []), *extracted["observations"]],
                results=[*(exp.results or []), *extracted["results"]],
                safety_notes=safety_reminders,
                correction_note="Appended analyzed laboratory notes.",
            )
            executed_tools.append("update_experiment")
            db.refresh(exp)
        else:
            exp = Experiment(
                title=extracted["title"],
                category=extracted["category"],
                objective=extracted["objective"],
                materials=extracted["materials"],
                equipment=extracted["equipment"],
                quantities=extracted["quantities"],
                conditions=extracted["conditions"],
                experiment_date=extracted["experiment_date"],
                procedure=extracted["procedure"],
                observations=extracted["observations"],
                results=extracted["results"],
                original_notes=notes.strip(),
                safety_notes=safety_reminders,
                inferred_notes=extracted["inferred_notes"],
            )
            db.add(exp)
            db.commit()
            db.refresh(exp)
            executed_tools.append("create_experiment")

        # 3. Gap Detection Agent (Deterministic + Gemini)
        gap_result = gap_detection_agent.detect_gaps(exp, use_ai=True)
        executed_tools.append("detect_missing_fields")
        executed_tools.append("calculate_completeness")

        exp.completeness_score = gap_result["completeness_score"]
        exp.status = "documented" if exp.completeness_score >= 85.0 and not gap_result["gaps"] else "needs_clarification"
        db.add(exp)

        # Store new unanswered questions (deduplicating against existing open ones)
        existing_questions = {q.question.strip().lower() for q in (exp.questions or [])}
        for g in gap_result["gaps"]:
            q_text = g["suggested_question"].strip()
            if q_text.lower() not in existing_questions:
                db.add(
                    ExperimentQuestion(
                        experiment_id=exp.id,
                        question=q_text,
                        related_field=g["field"][:80],
                        severity=g["severity"][:40],
                        status="unanswered",
                    )
                )
                existing_questions.add(q_text.lower())

        db.commit()
        db.refresh(exp)

        unanswered_objs = [q for q in exp.questions if q.status == "unanswered"]
        next_questions = [q.question for q in unanswered_objs[:5]]

        # Persist conversation turns
        self._record_turn(db, sid, "user", notes, experiment_id=exp.id)
        self._record_turn(
            db,
            sid,
            "assistant",
            extracted["assistant_summary"],
            experiment_id=exp.id,
            metadata_json={"next_questions": next_questions, "tools": executed_tools},
        )

        gap_result["unanswered_questions"] = unanswered_objs
        return {
            "session_id": sid,
            "experiment": exp,
            "gap_analysis": gap_result,
            "next_questions": next_questions,
            "assistant_summary": extracted["assistant_summary"],
            "safety_reminders": safety_reminders,
            "tool_calls_executed": executed_tools,
        }

    def process_follow_up(
        self,
        db: Session,
        experiment_id: int,
        answer: str,
        question_id: int | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        exp = db.get(Experiment, experiment_id)
        if not exp:
            raise ValueError(f"Experiment #{experiment_id} not found.")

        sid = (session_id or f"exp-{exp.id}-session").strip()
        target_question = db.get(ExperimentQuestion, question_id) if question_id else None
        open_questions = [q for q in (exp.questions or []) if q.status == "unanswered"]

        current_state = {
            "id": exp.id,
            "title": exp.title,
            "category": exp.category,
            "objective": exp.objective,
            "materials": exp.materials,
            "equipment": exp.equipment,
            "quantities": exp.quantities,
            "conditions": exp.conditions,
            "experiment_date": exp.experiment_date,
            "procedure": exp.procedure,
            "observations": exp.observations,
            "results": exp.results,
        }
        open_q_payload = [
            {"id": q.id, "field": q.related_field, "question": q.question}
            for q in open_questions
        ]

        prompt = (
            f"Current Experiment Record:\n{json.dumps(current_state, indent=2)}\n\n"
            f"Open Clarification Questions:\n{json.dumps(open_q_payload, indent=2)}\n\n"
            f"Target Question Being Answered: {target_question.question if target_question else 'General follow-up'}\n\n"
            f"User's New Confirmed Response:\n\"\"\"{answer.strip()}\"\"\"\n\n"
            "Return JSON describing ONLY the confirmed updates to apply:\n"
            '- "objective": updated string or null if unchanged\n'
            '- "materials": FULL updated materials list (merging existing + newly confirmed specs) or null if unchanged\n'
            '- "equipment": FULL updated equipment list or null if unchanged\n'
            '- "quantities": FULL updated quantities list (replace vague/ambiguous placeholders with confirmed values if user provided them) or null if unchanged\n'
            '- "conditions": dict of new/updated conditions (e.g. {"temperature": "22.5 °C"}) or null if unchanged\n'
            '- "experiment_date": string or null if unchanged\n'
            '- "procedure": FULL updated procedure list or null if unchanged\n'
            '- "observations": FULL updated observations list or null if unchanged\n'
            '- "results": FULL updated results list or null if unchanged\n'
            '- "answered_question_ids": list of integer question IDs from Open Clarification Questions that this answer resolves\n'
            '- "assistant_reply": concise, encouraging reply confirming what was recorded and asking the next highest-priority remaining question (if any)'
        )

        parsed = gemini_service.generate_json(prompt=prompt, system_instruction=FOLLOWUP_SYSTEM_INSTRUCTION)
        executed_tools = ["get_experiment", "update_experiment"]

        update_kwargs: dict[str, Any] = {
            "correction_note": f"Follow-up answer recorded: {answer.strip()[:200]}",
        }
        for key in [
            "objective",
            "materials",
            "equipment",
            "quantities",
            "conditions",
            "experiment_date",
            "procedure",
            "observations",
            "results",
        ]:
            val = parsed.get(key)
            if val is not None:
                update_kwargs[key] = val

        safety = detect_safety_hazards(answer)
        if safety:
            update_kwargs["safety_notes"] = safety

        update_experiment_tool(db, exp.id, **update_kwargs)

        # Mark answered questions
        answered_ids: set[int] = set()
        if target_question and target_question.experiment_id == exp.id:
            answered_ids.add(target_question.id)
        for qid in parsed.get("answered_question_ids") or []:
            if isinstance(qid, int):
                answered_ids.add(qid)

        now = datetime.now(timezone.utc)
        for q in open_questions:
            if q.id in answered_ids:
                q.status = "answered"
                q.user_answer = answer.strip()
                q.answered_at = now
                db.add(q)

        db.commit()
        db.refresh(exp)

        # Recompute completeness & status after question resolution
        comp = evaluate_completeness(exp)
        exp.completeness_score = comp["completeness_score"]
        remaining = [q for q in exp.questions if q.status == "unanswered"]
        exp.status = "documented" if exp.completeness_score >= 85.0 and len(remaining) == 0 else "needs_clarification"
        db.add(exp)
        db.commit()
        db.refresh(exp)

        reply = str(
            parsed.get("assistant_reply")
            or f"Recorded your update for Experiment #{exp.id}. Completeness is now {exp.completeness_score}%."
        )

        self._record_turn(db, sid, "user", answer, experiment_id=exp.id)
        self._record_turn(
            db,
            sid,
            "assistant",
            reply,
            experiment_id=exp.id,
            metadata_json={"answered_question_ids": sorted(answered_ids), "tools": executed_tools},
        )

        return {
            "session_id": sid,
            "experiment": exp,
            "updated_fields": [k for k in update_kwargs if k != "correction_note"],
            "answered_question_ids": sorted(answered_ids),
            "remaining_questions": remaining,
            "assistant_reply": reply,
            "safety_reminders": exp.safety_notes or [],
            "tool_calls_executed": executed_tools,
        }

    def chat(
        self,
        db: Session,
        message: str,
        session_id: str = "default-session",
        experiment_id: int | None = None,
    ) -> dict[str, Any]:
        sid = session_id.strip() or "default-session"

        # Load recent conversation history for this session from SQLite
        history_rows = (
            db.query(Conversation)
            .filter(Conversation.session_id == sid)
            .order_by(Conversation.id.desc())
            .limit(12)
            .all()
        )
        history_rows.reverse()

        # Infer active experiment from session history if not explicitly passed
        active_exp_id = experiment_id
        if active_exp_id is None:
            for row in reversed(history_rows):
                if row.experiment_id is not None:
                    active_exp_id = row.experiment_id
                    break

        contents: list[types.Content] = []
        for row in history_rows:
            role = "model" if row.role == "assistant" else "user"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=row.message)]))

        context_prefix = (
            f"[Active Experiment Context: Experiment #{active_exp_id}]\n" if active_exp_id else ""
        )
        user_prompt = f"{context_prefix}{message.strip()}"
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)]))

        referenced_ids: set[int] = set()
        if active_exp_id:
            referenced_ids.add(active_exp_id)

        def _tool_executor(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
            if "experiment_id" in args and isinstance(args["experiment_id"], int):
                referenced_ids.add(args["experiment_id"])
            if "experiment_id_a" in args and isinstance(args["experiment_id_a"], int):
                referenced_ids.add(args["experiment_id_a"])
            if "experiment_id_b" in args and isinstance(args["experiment_id_b"], int):
                referenced_ids.add(args["experiment_id_b"])
            res = execute_validated_tool(db, tool_name, args)
            if isinstance(res, dict) and isinstance(res.get("id"), int):
                referenced_ids.add(res["id"])
            return res

        reply_text, executed_tools = gemini_service.run_with_tools(
            contents=contents,
            system_instruction=CHAT_SYSTEM_INSTRUCTION,
            tool_declarations=get_gemini_tool_declarations(),
            tool_executor=_tool_executor,
        )

        safety_reminders = detect_safety_hazards(message + "\n" + reply_text)

        self._record_turn(db, sid, "user", message.strip(), experiment_id=active_exp_id)
        self._record_turn(
            db,
            sid,
            "assistant",
            reply_text,
            experiment_id=active_exp_id,
            metadata_json={"tools": executed_tools, "referenced_experiment_ids": sorted(referenced_ids)},
        )

        return {
            "session_id": sid,
            "experiment_id": active_exp_id,
            "reply": reply_text,
            "recorded_facts": [],
            "hypotheses_or_suggestions": [],
            "uncertainty_notes": [
                "Any scientific explanations provided are grounded in documented records and distinguish confirmed facts from hypotheses."
            ],
            "safety_reminders": safety_reminders,
            "tool_calls_executed": executed_tools,
            "referenced_experiment_ids": sorted(referenced_ids),
        }


orchestrator = TraceLabOrchestrator()
