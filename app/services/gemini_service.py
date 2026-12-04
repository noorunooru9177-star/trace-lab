"""Google Gemini API integration using the official google-genai Python SDK."""

import json
import re
import time
from typing import Any, Callable

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import get_settings
from app.utils.logging import get_logger

logger = get_logger("gemini_service")


class GeminiServiceError(Exception):
    """Base error for Gemini service issues."""

    def __init__(self, message: str, status_code: int = 502, code: str = "GEMINI_ERROR"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class GeminiConfigurationError(GeminiServiceError):
    """Raised when GEMINI_API_KEY is missing or unconfigured."""

    def __init__(self, message: str | None = None):
        super().__init__(
            message
            or "Gemini API key is not configured. Set GEMINI_API_KEY in your .env file or Settings > Secrets.",
            status_code=503,
            code="GEMINI_NOT_CONFIGURED",
        )


def _strip_markdown_fences(raw: str) -> str:
    cleaned = (raw or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


class GeminiService:
    """Wrapper around the official google-genai Client with retries, JSON mode, and tool calling."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        settings = get_settings()
        if not settings.is_gemini_configured:
            raise GeminiConfigurationError()
        if self._client is None:
            self._client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options=types.HttpOptions(headers={"User-Agent": "aistudio-build"}),
            )
        return self._client

    def _map_api_error(self, exc: Exception) -> GeminiServiceError:
        msg = str(exc)
        status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        upper = msg.upper()
        if status in (400, 401, 403) or "API_KEY_INVALID" in upper or "PERMISSION_DENIED" in upper:
            return GeminiServiceError(
                "Gemini API authentication failed. Please verify your GEMINI_API_KEY in .env or Settings > Secrets.",
                status_code=502,
                code="API_KEY_INVALID",
            )
        if status == 429 or "RESOURCE_EXHAUSTED" in upper or "QUOTA" in upper:
            return GeminiServiceError(
                "Gemini API quota or rate limit exceeded. Please retry shortly or check your API quota.",
                status_code=429,
                code="RESOURCE_EXHAUSTED",
            )
        if status == 404 or "NOT_FOUND" in upper:
            return GeminiServiceError(
                f"Configured Gemini model '{get_settings().gemini_model}' was not found or is unsupported. "
                "Update GEMINI_MODEL to a supported model such as 'gemini-4-hydrogen'.",
                status_code=400,
                code="MODEL_NOT_FOUND",
            )
        return GeminiServiceError(
            f"Gemini API request failed: {msg}",
            status_code=502,
            code="GEMINI_UPSTREAM_ERROR",
        )

    def _execute_with_retry(self, fn: Callable[[], Any], max_attempts: int = 3) -> Any:
        delay = 0.8
        last_exc: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                return fn()
            except GeminiConfigurationError:
                raise
            except genai_errors.APIError as exc:
                last_exc = exc
                mapped = self._map_api_error(exc)
                retryable = mapped.code in ("RESOURCE_EXHAUSTED", "GEMINI_UPSTREAM_ERROR")
                if retryable and attempt < max_attempts:
                    logger.warning("Gemini API transient error (attempt %d/%d): %s", attempt, max_attempts, mapped.message)
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise mapped from exc
            except Exception as exc:
                last_exc = exc
                if attempt < max_attempts and "timeout" in str(exc).lower():
                    logger.warning("Gemini API timeout (attempt %d/%d), retrying...", attempt, max_attempts)
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise self._map_api_error(exc) from exc
        raise self._map_api_error(last_exc or RuntimeError("Unknown Gemini error"))

    def _build_contents(
        self,
        prompt: str,
        attachments: list[tuple[bytes, str]] | None = None,
    ) -> str | list[Any]:
        if not attachments:
            return prompt
        parts: list[Any] = []
        for raw_bytes, mime_type in attachments:
            parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime_type))
        parts.append(types.Part.from_text(text=prompt))
        return parts

    def generate_text(
        self,
        prompt: str,
        system_instruction: str,
        model: str | None = None,
        attachments: list[tuple[bytes, str]] | None = None,
    ) -> str:
        """Generate a plain text response from Gemini (supports multimodal image/PDF attachments)."""
        client = self._get_client()
        model_name = model or get_settings().gemini_model
        contents = self._build_contents(prompt, attachments)

        def _call():
            return client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                ),
            )

        response = self._execute_with_retry(_call)
        text = getattr(response, "text", None)
        if not text:
            raise GeminiServiceError("Gemini returned an empty response.", status_code=502, code="EMPTY_RESPONSE")
        return text.strip()

    def generate_json(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: Any | None = None,
        model: str | None = None,
        attachments: list[tuple[bytes, str]] | None = None,
    ) -> dict[str, Any]:
        """Generate structured JSON from Gemini and parse strictly (supports multimodal image/PDF attachments)."""
        client = self._get_client()
        model_name = model or get_settings().gemini_model
        contents = self._build_contents(prompt, attachments)

        config_kwargs: dict[str, Any] = {
            "system_instruction": system_instruction,
            "response_mime_type": "application/json",
        }
        if response_schema is not None:
            config_kwargs["response_schema"] = response_schema

        def _call():
            return client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(**config_kwargs),
            )

        response = self._execute_with_retry(_call)
        raw_text = getattr(response, "text", None) or ""
        cleaned = _strip_markdown_fences(raw_text)
        if not cleaned:
            raise GeminiServiceError(
                "Gemini returned empty JSON output.", status_code=502, code="EMPTY_JSON_RESPONSE"
            )
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                return parsed
            return {"data": parsed}
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse Gemini JSON output: %s | raw=%s", exc, cleaned[:400])
            raise GeminiServiceError(
                "Gemini returned malformed JSON that could not be parsed safely.",
                status_code=502,
                code="INVALID_JSON_RESPONSE",
            ) from exc

    def run_with_tools(
        self,
        contents: list[Any] | str,
        system_instruction: str,
        tool_declarations: list[types.FunctionDeclaration],
        tool_executor: Callable[[str, dict[str, Any]], dict[str, Any]],
        model: str | None = None,
        max_turns: int = 6,
    ) -> tuple[str, list[str]]:
        """Execute a controlled Gemini function-calling loop and return (final_text, executed_tool_names)."""
        client = self._get_client()
        model_name = model or get_settings().gemini_model

        tool_config = types.Tool(function_declarations=tool_declarations)
        conversation: list[Any] = (
            [types.Content(role="user", parts=[types.Part.from_text(text=contents)])]
            if isinstance(contents, str)
            else list(contents)
        )
        executed_tools: list[str] = []

        for turn in range(max_turns):
            def _call():
                return client.models.generate_content(
                    model=model_name,
                    contents=conversation,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        tools=[tool_config],
                    ),
                )

            response = self._execute_with_retry(_call)
            function_calls = getattr(response, "function_calls", None) or []

            if not function_calls:
                text = (getattr(response, "text", None) or "").strip()
                if not text:
                    raise GeminiServiceError(
                        "Gemini returned an empty response after tool execution.",
                        status_code=502,
                        code="EMPTY_RESPONSE",
                    )
                return text, executed_tools

            # Append model's tool-call turn
            if response.candidates and response.candidates[0].content:
                conversation.append(response.candidates[0].content)

            # Execute each requested tool safely via the validated backend executor
            tool_response_parts: list[types.Part] = []
            for fc in function_calls:
                tool_name = fc.name or ""
                args = dict(fc.args) if fc.args else {}
                logger.info("Executing validated backend tool '%s' (turn %d)", tool_name, turn + 1)
                executed_tools.append(tool_name)
                result = tool_executor(tool_name, args)
                tool_response_parts.append(
                    types.Part.from_function_response(
                        name=tool_name,
                        response={"result": result},
                    )
                )

            conversation.append(types.Content(role="user", parts=tool_response_parts))

        raise GeminiServiceError(
            "Agent reached maximum tool-calling iterations without completing.",
            status_code=502,
            code="MAX_TOOL_TURNS",
        )


gemini_service = GeminiService()
