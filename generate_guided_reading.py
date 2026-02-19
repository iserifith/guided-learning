"""CLI tool for ADHD-friendly guided reading JSON + HTML generation."""

from __future__ import annotations

import argparse
import copy
import json
import logging
import os
import sys
import traceback
import uuid
from pathlib import Path
from typing import Any

from ai_client import generate_guided_reading_chunk_with_memory
from chunker import split_into_micro_chunks
from image_generation import generate_image_url
from web_template import build_guided_reading_html

VALID_IMAGE_REASONS = {"scene_change", "invisible_process", "high_confusion", "none"}
STORY_MEMORY_KEYS = ("world", "characters", "scene")


def main() -> int:
    """Run guided reading pipeline and write strict JSON + HTML output."""
    args = _parse_args()
    logger = _get_logger()
    _load_dotenv_if_present()

    if not os.getenv("OPENROUTER_API_KEY", "").strip():
        _print_err("OPENROUTER_API_KEY is missing. Set it in environment or .env.")
        logger.error("OPENROUTER_API_KEY missing; aborting guided reading CLI.")
        return 1

    try:
        source_text = _read_input(args.input)
    except Exception as exc:
        _print_err(f"Failed to read input: {exc}")
        logger.exception("Failed to read input.")
        return 1

    if not source_text.strip():
        _print_err("Input text is empty.")
        logger.error("Input text is empty.")
        return 1

    try:
        chunks = split_into_micro_chunks(source_text, min_words=30, max_words=60)
    except Exception as exc:
        _print_err(f"Chunking failed: {exc}")
        logger.exception("split_into_micro_chunks failed.")
        return 1

    if not chunks:
        _print_err("No micro-chunks were generated from input.")
        logger.error("No micro-chunks generated from input.")
        return 1

    if args.max_chunks > 0:
        chunks = chunks[: args.max_chunks]

    try:
        initial_memory = _load_initial_story_memory(args.memory_input_json)
    except Exception as exc:
        _print_err(f"Failed to load memory input JSON: {exc}")
        logger.exception("Failed to load memory input JSON.")
        return 1

    story_memory = copy.deepcopy(initial_memory)
    logger.info("Guided reading started | chunks=%d input=%s", len(chunks), args.input)
    output_chunks: list[dict[str, Any]] = []
    error_count = 0

    for idx, chunk_text in enumerate(chunks):
        print(f"[{idx + 1}/{len(chunks)}] Processing guided chunk...")
        first_chunk = idx == 0
        prior_context = "Start of passage." if first_chunk else _prior_context(output_chunks[-1])
        fallback_error_id = ""

        try:
            raw = generate_guided_reading_chunk_with_memory(
                chunk_text=chunk_text,
                prior_context=prior_context,
                first_chunk=first_chunk,
                story_memory=story_memory,
            )
        except Exception as exc:
            error_count += 1
            fallback_error_id = _log_exception(
                logger=logger,
                step="generate_guided_reading_chunk",
                exc=exc,
                chunk_index=idx,
                chunk_text=chunk_text,
            )
            raw = _fallback_chunk_payload(
                chunk_text,
                prior_context,
                first_chunk,
                story_memory,
                fallback_error_id,
            )

        normalized, story_memory = _normalize_chunk_payload(
            chunk_text=chunk_text,
            raw_payload=raw,
            prior_context=prior_context,
            first_chunk=first_chunk,
            current_story_memory=story_memory,
            error_id=fallback_error_id,
        )
        output_chunks.append(normalized)

    json_payload = {
        "initial_memory": initial_memory,
        "final_memory": story_memory,
        "chunks": output_chunks,
    }
    html_chunks: list[dict[str, Any]] = []
    for chunk in output_chunks:
        rendered = dict(chunk)
        if chunk["should_generate_image"]:
            rendered["image_url"] = generate_image_url(
                chunk["image_prompt"],
                aspect_ratio=args.aspect_ratio,
                allow_remote_generation=not args.no_image_generation,
            )
        else:
            rendered["image_url"] = ""
        html_chunks.append(rendered)

    html_report = build_guided_reading_html(source_text=source_text, chunks=html_chunks)

    try:
        _write_text(args.output_json, json.dumps(json_payload, indent=2, ensure_ascii=False))
        _write_text(args.output_html, html_report)
        _write_text(
            args.memory_output_json,
            json.dumps(story_memory, indent=2, ensure_ascii=False),
        )
    except Exception as exc:
        _print_err(f"Failed writing output files: {exc}")
        logger.exception("Failed writing guided reading outputs.")
        return 1

    print(f"Chunks processed: {len(output_chunks)}")
    print(f"Errors: {error_count}")
    print(f"JSON output: {args.output_json}")
    print(f"HTML output: {args.output_html}")
    print(f"Memory output: {args.memory_output_json}")

    if args.fail_on_error and error_count > 0:
        return 2
    return 0


def _normalize_chunk_payload(
    chunk_text: str,
    raw_payload: dict[str, Any],
    prior_context: str,
    first_chunk: bool,
    current_story_memory: dict[str, Any],
    error_id: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    chunk_text_clean = str(chunk_text or "").strip()
    scene = _normalize_scene_chunk(
        raw_payload=raw_payload,
        chunk_text=chunk_text_clean,
        prior_context=prior_context,
        first_chunk=first_chunk,
    )

    should_generate_image = _to_bool(raw_payload.get("should_generate_image", False))
    image_reason = str(raw_payload.get("image_reason", "")).strip().lower()
    if image_reason not in VALID_IMAGE_REASONS:
        image_reason = "none"

    image_prompt = str(raw_payload.get("image_prompt", "")).strip()
    if should_generate_image:
        if image_reason == "none":
            image_reason = "high_confusion"
        if not image_prompt:
            fallback = _truncate_words(chunk_text_clean, 24)
            image_prompt = f"Clear visual anchor of: {fallback}"
            if error_id:
                image_prompt = f"{image_prompt} (error {error_id})"
    else:
        image_reason = "none"
        image_prompt = ""

    candidate_memory = _normalize_story_memory(raw_payload.get("updated_memory"))
    merged_memory = _merge_story_memory(current_story_memory, candidate_memory)

    chunk_payload = {
        "chunk_text": chunk_text_clean,
        "scene": scene,
        "updated_memory": copy.deepcopy(merged_memory),
        "should_generate_image": should_generate_image,
        "image_reason": image_reason,
        "image_prompt": image_prompt,
    }
    return chunk_payload, merged_memory


def _fallback_chunk_payload(
    chunk_text: str,
    prior_context: str,
    first_chunk: bool,
    story_memory: dict[str, Any],
    error_id: str,
) -> dict[str, Any]:
    fallback_scene = _normalize_scene_chunk(
        raw_payload={},
        chunk_text=str(chunk_text or "").strip(),
        prior_context=prior_context,
        first_chunk=first_chunk,
    )
    return {
        "scene": fallback_scene,
        "updated_memory": copy.deepcopy(story_memory),
        "should_generate_image": False,
        "image_reason": "none",
        "image_prompt": f"",
        "_error_id": error_id,
    }


def _prior_context(previous_chunk: dict[str, Any]) -> str:
    raw_scene = previous_chunk.get("scene")
    if isinstance(raw_scene, dict):
        momentum = str(raw_scene.get("momentum", "")).strip()
        if momentum:
            return momentum
        meaning = str(raw_scene.get("meaning", "")).strip()
        if meaning:
            return meaning
    return str(previous_chunk.get("chunk_text", "")).strip()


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


def _normalize_scene_chunk(
    raw_payload: dict[str, Any],
    chunk_text: str,
    prior_context: str,
    first_chunk: bool,
) -> dict[str, Any]:
    raw_scene = raw_payload.get("scene")
    source = raw_scene if isinstance(raw_scene, dict) else {}

    narration = " ".join(str(source.get("narration", "")).split()).strip()
    if not narration:
        narration = _truncate_words(chunk_text, 45)

    dialogue = _normalize_dialogue(source.get("dialogue"))

    meaning = " ".join(str(source.get("meaning", "")).split()).strip()
    if not meaning:
        # Legacy fallback for older payloads.
        meaning = " ".join(str(raw_payload.get("one_line_meaning", "")).split()).strip()
    if not meaning:
        meaning = _truncate_words(narration or chunk_text, 16)

    momentum = " ".join(str(source.get("momentum", "")).split()).strip()
    if not momentum:
        # Legacy fallback for older payloads.
        momentum = " ".join(str(raw_payload.get("ten_word_recap", "")).split()).strip()
    if not momentum:
        if first_chunk:
            momentum = "The story opens and the next moment draws closer."
        else:
            momentum = _truncate_words(prior_context, 16) or "The next moment quietly unfolds."

    return {
        "narration": narration,
        "dialogue": dialogue,
        "meaning": meaning,
        "momentum": momentum,
    }


def _normalize_dialogue(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    out: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        character = " ".join(str(item.get("character", "")).split()).strip()
        line = " ".join(str(item.get("line", "")).split()).strip()
        if character and line:
            out.append({"character": character, "line": line})
    return out


def _truncate_words(text: str, max_words: int) -> str:
    words = str(text or "").split()
    if len(words) <= max_words:
        return " ".join(words).strip()
    return " ".join(words[:max_words]).strip()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate ADHD-friendly guided reading JSON + HTML from input text."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path to input text file. Use '-' to read from stdin.",
    )
    parser.add_argument(
        "--output-json",
        default="outputs/guided_reading.json",
        help="Path to strict JSON output.",
    )
    parser.add_argument(
        "--output-html",
        default="outputs/guided_reading.html",
        help="Path to HTML reader output.",
    )
    parser.add_argument(
        "--max-chunks",
        type=int,
        default=0,
        help="Limit chunks for quick tests (0 = all chunks).",
    )
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="Exit with code 2 if any chunk processing error occurs.",
    )
    parser.add_argument(
        "--aspect-ratio",
        default=os.getenv("REPLICATE_ASPECT_RATIO", "4:3"),
        help="Image aspect ratio for generation (example: 4:3, 16:9, 1:1).",
    )
    parser.add_argument(
        "--no-image-generation",
        action="store_true",
        help="Disable remote image generation and use placeholder URLs in HTML.",
    )
    parser.add_argument(
        "--memory-input-json",
        default="",
        help="Optional path to seed story memory JSON from a previous run.",
    )
    parser.add_argument(
        "--memory-output-json",
        default="outputs/story_memory.json",
        help="Path to write final story memory JSON for resume continuity.",
    )
    return parser.parse_args()


def _empty_story_memory() -> dict[str, Any]:
    return {"world": {}, "characters": {}, "scene": {}}


def _normalize_story_memory(value: Any) -> dict[str, Any]:
    source = value if isinstance(value, dict) else {}
    normalized: dict[str, Any] = {}
    for key in STORY_MEMORY_KEYS:
        section = source.get(key)
        normalized[key] = copy.deepcopy(section) if isinstance(section, dict) else {}
    return normalized


def _merge_story_memory(previous: dict[str, Any], proposed: dict[str, Any]) -> dict[str, Any]:
    prev_normalized = _normalize_story_memory(previous)
    proposed_normalized = _normalize_story_memory(proposed)
    merged: dict[str, Any] = {}
    for key in STORY_MEMORY_KEYS:
        merged[key] = _deep_merge_dict(prev_normalized[key], proposed_normalized[key])
    return merged


def _deep_merge_dict(previous: dict[str, Any], proposed: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(previous)
    for key, value in proposed.items():
        if value is None:
            continue
        prior_value = merged.get(key)
        if isinstance(prior_value, dict) and isinstance(value, dict):
            merged[key] = _deep_merge_dict(prior_value, value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _load_initial_story_memory(path: str) -> dict[str, Any]:
    cleaned = str(path or "").strip()
    if not cleaned:
        return _empty_story_memory()
    source = Path(cleaned)
    if not source.exists() or not source.is_file():
        raise ValueError(f"Memory input file does not exist: {cleaned}")
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Memory input file is not valid JSON: {cleaned}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"Memory input JSON must be an object: {cleaned}")
    return _normalize_story_memory(raw)


def _read_input(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _write_text(path: str, content: str) -> None:
    target = Path(path)
    if target.parent and str(target.parent) not in ("", "."):
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _get_logger() -> logging.Logger:
    logger = logging.getLogger("guided_reading.cli")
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


def _log_exception(
    logger: logging.Logger,
    step: str,
    exc: Exception,
    chunk_index: int,
    chunk_text: str,
) -> str:
    error_id = uuid.uuid4().hex[:8]
    logger.error(
        "ErrorID=%s | step=%s | chunk_index=%d | exception=%s | message=%s",
        error_id,
        step,
        chunk_index,
        type(exc).__name__,
        str(exc),
    )
    logger.error("ErrorID=%s | chunk_preview=%s", error_id, _preview(chunk_text))
    logger.error("ErrorID=%s | traceback:\n%s", error_id, traceback.format_exc())
    return error_id


def _preview(text: str, max_chars: int = 200) -> str:
    normalized = " ".join((text or "").split())
    if len(normalized) <= max_chars:
        return normalized
    return normalized[:max_chars] + "...<truncated>"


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
                os.environ.setdefault(key, value.strip().strip('"').strip("'"))
    except OSError:
        return


def _print_err(message: str) -> None:
    print(message, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
