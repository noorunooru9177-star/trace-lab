"""Multilingual Language Intelligence configuration and prompt instruction builder."""

import json
from typing import Any
from pydantic import BaseModel, Field

SUPPORTED_LANGUAGES = [
    "English",
    "Telugu",
    "Hindi",
    "Tamil",
    "Kannada",
    "Malayalam",
    "Bengali",
    "Marathi",
    "Spanish",
    "French",
    "Arabic",
]


class LanguageConfig(BaseModel):
    """Global multilingual configuration applied across TraceLab AI."""

    input_language: str = Field(default="Auto-Detect", max_length=60)
    output_language: str = Field(default="English", max_length=60)
    retain_english_terms: bool = Field(default=True)
    translation_mode: bool = Field(default=False)
    writing_style: str = Field(
        default="native",
        description="native | transliterated | bilingual",
    )


def parse_language_config(raw_json: str | None) -> LanguageConfig:
    """Safely parse multipart form language JSON into LanguageConfig."""
    if not raw_json or not raw_json.strip():
        return LanguageConfig()
    try:
        data = json.loads(raw_json)
        if isinstance(data, dict):
            return LanguageConfig(**data)
    except Exception:
        pass
    return LanguageConfig()


def build_language_instruction(lang: LanguageConfig | dict[str, Any] | None) -> str:
    """Construct clear multilingual directives for Gemini prompts."""
    cfg = lang if isinstance(lang, LanguageConfig) else LanguageConfig(**(lang or {}))
    parts = [
        f"INPUT LANGUAGE: {cfg.input_language} (detect source language automatically if set to Auto-Detect).",
        f"OUTPUT LANGUAGE: Write all explanations, summaries, solutions, flashcards, quiz questions, and corrected study notes in {cfg.output_language}.",
    ]
    if cfg.retain_english_terms and cfg.output_language.lower() != "english":
        parts.append(
            f"TECHNICAL TERMINOLOGY: Retain standard scientific, mathematical, and technical terms (e.g., Ohm's law, resistance, derivative, mitosis, syntax, voltage) in English alongside the {cfg.output_language} explanation."
        )
    if cfg.translation_mode and cfg.output_language.lower() != "english":
        parts.append(
            f"TRANSLATION MODE ACTIVE: Translate extracted notes, questions, and explanations cleanly into {cfg.output_language} while keeping extracted_original_text verbatim in the source language."
        )
    if cfg.writing_style == "transliterated" and cfg.output_language.lower() != "english":
        parts.append(
            f"WRITING STYLE: Write the {cfg.output_language} prose using Roman/English alphabets (transliterated style, e.g., conversational {cfg.output_language} in Latin script) as requested."
        )
    elif cfg.writing_style == "bilingual" and cfg.output_language.lower() != "english":
        parts.append(
            f"WRITING STYLE: Provide explanations in {cfg.output_language} native script paired with concise English key points."
        )
    else:
        parts.append(
            f"WRITING STYLE: Use natural, clear native script for {cfg.output_language}."
        )
    parts.append("Always keep extracted_original_text and original_student_answers faithful to the original source text without translating them away.")
    return "\n".join(parts)
