"""Shared Groq-first text generation with Cohere fallback."""
import logging
import os
from dataclasses import dataclass
from typing import Any

import cohere
from dotenv import load_dotenv
from groq import APIStatusError, AuthenticationError, Groq

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH, override=True)

logger = logging.getLogger(__name__)
GROQ_API_KEY = (os.getenv("GROQ_API_KEY") or os.getenv("GroqAPIkey") or "").strip()
COHERE_API_KEY = (os.getenv("COHERE_API_KEY") or os.getenv("CohereAPIkey") or "").strip()
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()
COHERE_MODEL = (os.getenv("COHERE_MODEL") or "command-r-08-2024").strip()

_groq_client = None
_cohere_client = None
_groq_initialized = False
_cohere_initialized = False


@dataclass(frozen=True)
class AIResponse:
    text: str
    provider: str
    model: str


class AIProviderError(RuntimeError):
    """Raised when neither configured text-generation provider can answer."""


def get_groq_client():
    global _groq_client, _groq_initialized
    if not _groq_initialized:
        _groq_initialized = True
        logger.info("[AI] Initializing Groq provider...")
        if GROQ_API_KEY:
            _groq_client = Groq(api_key=GROQ_API_KEY, max_retries=0)
            logger.info("[AI] Groq credentials loaded.")
        else:
            logger.warning("[AI] GROQ_API_KEY is missing from the project .env.")
    return _groq_client


def get_cohere_client():
    global _cohere_client, _cohere_initialized
    if not _cohere_initialized:
        _cohere_initialized = True
        if COHERE_API_KEY:
            _cohere_client = cohere.Client(api_key=COHERE_API_KEY)
        else:
            logger.warning("[AI] COHERE_API_KEY is missing from the project .env.")
    return _cohere_client


def _cohere_messages(messages: list[dict[str, Any]]) -> tuple[str, list[Any], str]:
    system_parts = []
    history = []
    last_user_message = ""

    for item in messages:
        role = str(item.get("role", "")).lower()
        content = str(item.get("content") or "")
        if role in ("system", "developer"):
            system_parts.append(content)
        elif role == "user":
            if last_user_message:
                history.append(cohere.UserMessage(message=last_user_message))
            last_user_message = content
        elif role == "assistant":
            if last_user_message:
                history.append(cohere.UserMessage(message=last_user_message))
                last_user_message = ""
            history.append(cohere.ChatbotMessage(message=content))

    return "\n\n".join(system_parts), history, last_user_message


def _generate_with_cohere(
    messages: list[dict[str, Any]],
    max_tokens: int,
    temperature: float,
) -> AIResponse:
    client = get_cohere_client()
    if client is None:
        raise AIProviderError("Cohere credentials are not configured.")

    preamble, history, prompt = _cohere_messages(messages)
    if not prompt:
        raise AIProviderError("No user message was provided for Cohere.")

    response = client.chat(
        model=COHERE_MODEL,
        message=prompt,
        preamble=preamble or None,
        chat_history=history,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise AIProviderError("Cohere returned an empty response.")

    logger.info("[AI] Cohere request successful.")
    return AIResponse(text=text, provider="Cohere", model=COHERE_MODEL)


def generate_text(
    messages: list[dict[str, Any]],
    *,
    max_tokens: int = 768,
    temperature: float = 0.7,
    top_p: float = 1.0,
    model: str | None = None,
) -> AIResponse:
    """Make one Groq request and use Cohere if Groq is unavailable or fails."""
    client = get_groq_client()
    groq_error = None

    if client is not None:
        try:
            response = client.chat.completions.create(
                model=model or GROQ_MODEL,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
            )
            text = (response.choices[0].message.content or "").strip()
            if not text:
                raise AIProviderError("Groq returned an empty response.")
            logger.info("[AI] Groq request successful.")
            return AIResponse(
                text=text,
                provider="Groq",
                model=model or GROQ_MODEL,
            )
        except AuthenticationError:
            logger.error(
                "[AI] Groq authentication failed: HTTP 401. "
                "Check or rotate GROQ_API_KEY in the project .env."
            )
            groq_error = "Groq authentication failed (HTTP 401)."
        except APIStatusError as error:
            status_code = error.status_code
            if status_code == 401:
                logger.error(
                    "[AI] Groq authentication failed: HTTP 401. "
                    "Check or rotate GROQ_API_KEY in the project .env."
                )
                groq_error = "Groq authentication failed (HTTP 401)."
            else:
                logger.warning("[AI] Groq request failed: HTTP %s.", status_code)
                groq_error = f"Groq request failed (HTTP {status_code})."
        except Exception as error:
            status_code = getattr(error, "status_code", None)
            if status_code == 401:
                logger.error(
                    "[AI] Groq authentication failed: HTTP 401. "
                    "Check or rotate GROQ_API_KEY in the project .env."
                )
                groq_error = "Groq authentication failed (HTTP 401)."
            else:
                logger.warning("[AI] Groq request failed: %s.", type(error).__name__)
                groq_error = f"Groq request failed ({type(error).__name__})."
    else:
        groq_error = "Groq credentials are not configured."

    logger.info("[AI] Switching to Cohere fallback...")
    try:
        return _generate_with_cohere(messages, max_tokens, temperature)
    except Exception as error:
        logger.error("[AI] Cohere fallback failed: %s.", type(error).__name__)
        raise AIProviderError(
            f"{groq_error} Cohere fallback is unavailable; check provider credentials and logs."
        ) from None
