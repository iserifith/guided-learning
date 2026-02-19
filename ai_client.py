"""OpenRouter client and task-specific LLM helpers for simulation."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from urllib import error, request


class AIClientError(RuntimeError):
    """Raised when an OpenRouter call or response parsing fails."""


@dataclass(frozen=True)
class AIConfig:
    """Immutable runtime config for OpenRouter access."""

    api_key: str
    model: str
    base_url: str
    timeout_seconds: int
    app_url: str
    app_name: str


@lru_cache(maxsize=1)
def _get_logger() -> logging.Logger:
    """Configure and return a file-backed logger."""
    logger = logging.getLogger("simulation.ai_client")
    if logger.handlers:
        return logger

    log_file = os.getenv("APP_LOG_FILE", "logs/simulation.log").strip() or "logs/simulation.log"
    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    handler = logging.FileHandler(log_file, encoding="utf-8")
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


@lru_cache(maxsize=1)
def _get_config() -> AIConfig:
    _load_dotenv_if_present()
    return AIConfig(
        api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
        model=os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini").strip(),
        base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip(),
        timeout_seconds=int(os.getenv("OPENROUTER_TIMEOUT", "45")),
        app_url=os.getenv("OPENROUTER_APP_URL", "http://localhost:8501").strip(),
        app_name=os.getenv(
            "OPENROUTER_APP_NAME", "AI Learning Pipeline Realtime Simulation"
        ).strip(),
    )


def call_llm(prompt: str, model: str | None = None, temperature: float = 0.2) -> str:
    """Call OpenRouter chat completion and return plain text content."""
    cfg = _get_config()
    logger = _get_logger()
    if not cfg.api_key:
        logger.error("OPENROUTER_API_KEY missing in environment.")
        raise AIClientError("OPENROUTER_API_KEY is missing.")

    payload = {
        "model": model or cfg.model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
    }
    logger.info(
        "OpenRouter request started | model=%s temperature=%.2f prompt_chars=%d",
        payload["model"],
        temperature,
        len(prompt),
    )
    req = request.Request(
        url=f"{cfg.base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {cfg.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": cfg.app_url,
            "X-Title": cfg.app_name,
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=cfg.timeout_seconds) as resp:
            body = resp.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        logger.exception("OpenRouter HTTP error | status=%s body=%s", exc.code, _snippet(detail))
        raise AIClientError(f"OpenRouter HTTP {exc.code}: {detail}") from exc
    except error.URLError as exc:
        logger.exception("OpenRouter URL error | reason=%s", exc.reason)
        raise AIClientError(f"OpenRouter connection error: {exc.reason}") from exc
    except TimeoutError as exc:
        logger.exception("OpenRouter timeout.")
        raise AIClientError("OpenRouter request timed out.") from exc

    try:
        data = json.loads(body)
        content = data["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        logger.exception("Unexpected OpenRouter response format | body=%s", _snippet(body))
        raise AIClientError("Unexpected OpenRouter response format.") from exc

    logger.info("OpenRouter request completed.")
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                parts.append(str(part.get("text", "")))
        return " ".join(parts).strip()
    return str(content).strip()


def extract_concepts(text: str) -> dict[str, Any]:
    """Extract concept-focused JSON from a chunk."""
    prompt = (
        "Extract concept structure from the educational chunk.\n"
        "Return strict JSON only with keys:\n"
        "concepts (array of strings), definitions (array of strings), "
        "process_steps (array of strings), prerequisites (array of strings), "
        "examples (array of strings).\n"
        f"CHUNK:\n{text}"
    )
    return _call_json(
        prompt=prompt,
        temperature=0.2,
        required_keys=[
            "concepts",
            "definitions",
            "process_steps",
            "prerequisites",
            "examples",
        ],
    )


def generate_explanation(text: str, memory: dict[str, Any]) -> str:
    """Generate one short sentence explanation from chunk + concept memory."""
    prompt = (
        "Using only the provided chunk and memory JSON, write one sentence "
        "explaining the core idea in 20 words or fewer.\n"
        "Return strict JSON only: {\"explanation\":\"...\"}\n"
        f"CHUNK:\n{text}\nMEMORY_JSON:\n{json.dumps(memory, ensure_ascii=True)}"
    )
    data = _call_json(prompt=prompt, temperature=0.2, required_keys=["explanation"])
    return _trim_words(str(data.get("explanation", "")).strip(), 20)


def generate_quiz(text: str, memory: dict[str, Any]) -> tuple[str, str]:
    """Generate one recall question and one answer key."""
    prompt = (
        "Using only the provided chunk and memory JSON, create one factual recall quiz.\n"
        "Return strict JSON only: {\"question\":\"...\",\"answer\":\"...\"}\n"
        f"CHUNK:\n{text}\nMEMORY_JSON:\n{json.dumps(memory, ensure_ascii=True)}"
    )
    data = _call_json(prompt=prompt, temperature=0.2, required_keys=["question", "answer"])
    return str(data.get("question", "")).strip(), str(data.get("answer", "")).strip()


def generate_image_prompt(text: str, memory: dict[str, Any]) -> str:
    """Generate a visual prompt to represent chunk content."""
    prompt = (
        "Create a concise visual prompt for an educational illustration "
        "based only on the chunk and memory JSON.\n"
        "Return strict JSON only: {\"image_prompt\":\"...\"}\n"
        f"CHUNK:\n{text}\nMEMORY_JSON:\n{json.dumps(memory, ensure_ascii=True)}"
    )
    data = _call_json(prompt=prompt, temperature=0.7, required_keys=["image_prompt"])
    return str(data.get("image_prompt", "")).strip()


def simulate_learner(chunk_text: str, quiz_question: str) -> dict[str, Any]:
    """Simulate a cold-start learner interpretation for the current chunk."""
    prompt = (
        "You are simulating a cold-start learner reading one educational chunk.\n"
        "Use only the chunk and quiz question.\n"
        "Return strict JSON only with keys:\n"
        "paraphrase (string, <=2 sentences),\n"
        "key_points (array of short strings),\n"
        "confusions (array of short strings),\n"
        "quiz_attempt (string),\n"
        "confidence (integer 0-100).\n"
        f"CHUNK:\n{chunk_text}\nQUIZ_QUESTION:\n{quiz_question}"
    )
    data = _call_json(
        prompt=prompt,
        temperature=0.2,
        required_keys=[
            "paraphrase",
            "key_points",
            "confusions",
            "quiz_attempt",
            "confidence",
        ],
    )
    return {
        "paraphrase": str(data.get("paraphrase", "")).strip(),
        "key_points": _to_string_list(data.get("key_points")),
        "confusions": _to_string_list(data.get("confusions")),
        "quiz_attempt": str(data.get("quiz_attempt", "")).strip(),
        "confidence": _clamp_int(data.get("confidence"), 0, 100),
    }


def generate_guided_reading_chunk(
    chunk_text: str, prior_context: str, first_chunk: bool
) -> dict[str, Any]:
    """Generate guided-reading fields for one chunk in a single LLM call."""
    data = generate_guided_reading_chunk_with_memory(
        chunk_text=chunk_text,
        prior_context=prior_context,
        first_chunk=first_chunk,
        story_memory={"world": {}, "characters": {}, "scene": {}},
    )
    return {
        "scene": _normalize_scene_payload(data.get("scene")),
        "should_generate_image": _to_bool(data.get("should_generate_image", False)),
        "image_reason": str(data.get("image_reason", "")).strip(),
        "image_prompt": str(data.get("image_prompt", "")).strip(),
    }


def generate_guided_reading_chunk_with_memory(
    chunk_text: str,
    prior_context: str,
    first_chunk: bool,
    story_memory: dict[str, Any],
) -> dict[str, Any]:
    """Generate guided-reading fields plus updated story memory in one call."""
    prompt = (
        "You write one cinematic guided-reading step and update persistent story memory for long-form fiction.\n"
        "Use only CURRENT_CHUNK facts when updating memory. Preserve continuity unless explicitly contradicted.\n"
        "Return strict JSON only with keys:\n"
        "scene (object with narration, dialogue, meaning, momentum),\n"
        "updated_memory (object with world, characters, scene objects),\n"
        "should_generate_image (boolean),\n"
        "image_reason (scene_change|invisible_process|high_confusion|none),\n"
        "image_prompt (string).\n"
        "Scene writing rules:\n"
        "- narration: 1-3 short lines, sensory and concrete, no analytical tone.\n"
        "- dialogue: array of spoken lines [{character, line}] from characters in CURRENT_CHUNK.\n"
        "- meaning: 1 gentle sentence in simple emotional language.\n"
        "- momentum: 1 forward-looking sentence that naturally leads to the next step.\n"
        "- Do not use analysis/report wording (summary, explanation, symbolizes, analyzes, theme).\n"
        "Memory rules:\n"
        "- world: update only clear global facts.\n"
        "- characters: merge known traits/relationships/locations, never invent unsupported appearance details.\n"
        "- scene: always update current location, immediate event, emotional atmosphere, and key visible objects/tech when present.\n"
        "Image rules:\n"
        "- Generate only for scene change, invisible/hard-to-imagine process, or high cognitive load.\n"
        "- If should_generate_image=false, set image_reason=none and image_prompt=\"\".\n"
        "- If should_generate_image=true, make image_prompt Replicate-ready with setting, present characters only, emotional contrast, story-specific objects/technology, cinematic composition, calm readable lighting, grounded realism, no artist names.\n"
        "Compatibility rules:\n"
        "- Keep scene content faithful to CURRENT_CHUNK.\n"
        f"- first_chunk={str(first_chunk).lower()}.\n"
        "- If first_chunk is true, momentum should still move forward naturally.\n"
        f"PRIOR_CONTEXT:\n{prior_context}\n\n"
        f"CURRENT_CHUNK:\n{chunk_text}\n\n"
        "STORY_MEMORY_JSON:\n"
        f"{json.dumps(story_memory, ensure_ascii=True)}\n"
    )
    data = _call_json(
        prompt=prompt,
        temperature=0.2,
        required_keys=[
            "scene",
            "updated_memory",
            "should_generate_image",
            "image_reason",
            "image_prompt",
        ],
    )
    updated_memory = data.get("updated_memory", {})
    if not isinstance(updated_memory, dict):
        updated_memory = {}
    scene = _normalize_scene_payload(data.get("scene"))
    return {
        "scene": scene,
        "updated_memory": updated_memory,
        "should_generate_image": _to_bool(data.get("should_generate_image", False)),
        "image_reason": str(data.get("image_reason", "")).strip(),
        "image_prompt": str(data.get("image_prompt", "")).strip(),
    }


def _call_json(prompt: str, temperature: float, required_keys: list[str]) -> dict[str, Any]:
    logger = _get_logger()
    feedback_prompt = prompt
    for attempt in range(3):
        raw = call_llm(feedback_prompt, temperature=temperature)
        try:
            obj = _extract_json_object(raw)
            _assert_required_keys(obj, required_keys)
            return obj
        except (ValueError, json.JSONDecodeError) as exc:
            logger.warning(
                "JSON parse attempt failed | attempt=%d required_keys=%s response=%s",
                attempt + 1,
                ",".join(required_keys),
                _snippet(raw),
            )
            if attempt == 2:
                raise AIClientError(f"Failed to parse JSON response: {exc}") from exc
            feedback_prompt = (
                prompt
                + "\nYour last response was invalid JSON. Return strict JSON only with keys: "
                + ", ".join(required_keys)
            )
    raise AIClientError("JSON parsing failed.")


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = _strip_markdown_fence(text).strip()
    try:
        obj = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise
        obj = json.loads(match.group(0))
    if not isinstance(obj, dict):
        raise ValueError("JSON root must be an object.")
    return obj


def _strip_markdown_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```[a-zA-Z0-9]*\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    return stripped


def _assert_required_keys(data: dict[str, Any], required_keys: list[str]) -> None:
    missing = [key for key in required_keys if key not in data]
    if missing:
        raise ValueError(f"Missing keys: {missing}")


def _to_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            result.append(text)
    return result


def _trim_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]).strip()


def _clamp_int(value: Any, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return minimum
    return max(minimum, min(maximum, parsed))


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "y"}:
            return True
        if normalized in {"false", "0", "no", "n", ""}:
            return False
    return False


def _normalize_scene_payload(value: Any) -> dict[str, Any]:
    scene = value if isinstance(value, dict) else {}
    narration = str(scene.get("narration", "")).strip()
    meaning = str(scene.get("meaning", "")).strip()
    momentum = str(scene.get("momentum", "")).strip()
    dialogue_items = scene.get("dialogue")
    dialogue: list[dict[str, str]] = []
    if isinstance(dialogue_items, list):
        for item in dialogue_items:
            if not isinstance(item, dict):
                continue
            character = str(item.get("character", "")).strip()
            line = str(item.get("line", "")).strip()
            if character and line:
                dialogue.append({"character": character, "line": line})
    return {
        "narration": narration,
        "dialogue": dialogue,
        "meaning": meaning,
        "momentum": momentum,
    }


def _load_dotenv_if_present() -> None:
    path = ".env"
    if not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                raw = line.strip()
                if not raw or raw.startswith("#") or "=" not in raw:
                    continue
                key, value = raw.split("=", 1)
                key = key.strip()
                if not key:
                    continue
                cleaned = value.strip().strip('"').strip("'")
                os.environ.setdefault(key, cleaned)
    except OSError:
        return


def _snippet(text: str, max_chars: int = 500) -> str:
    clean = str(text).replace("\n", "\\n")
    if len(clean) <= max_chars:
        return clean
    return clean[:max_chars] + "...<truncated>"
