"""Image URL generation with Replicate support and local prompt caching."""

from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib import error, request
from urllib.parse import quote_plus


def generate_image_url(
    prompt: str,
    aspect_ratio: str | None = None,
    *,
    allow_remote_generation: bool = True,
) -> str:
    """Generate an image URL, preferring Replicate when configured."""
    cleaned_prompt = " ".join((prompt or "").split()).strip()
    if not cleaned_prompt:
        return ""

    cfg = _get_config()
    effective_aspect = aspect_ratio or cfg["aspect_ratio"]
    use_replicate = bool(allow_remote_generation and cfg["api_token"])
    provider_key = "replicate" if use_replicate else "placeholder"
    cache_key = f"{provider_key}|{cfg['model']}|{effective_aspect}|{cleaned_prompt}"
    cache = _load_cache(cfg["cache_path"])
    cached = cache.get(cache_key)
    if cached:
        return cached

    image_url = ""
    if use_replicate:
        image_url = _generate_with_replicate(
            prompt=cleaned_prompt,
            model=cfg["model"],
            aspect_ratio=effective_aspect,
            api_token=cfg["api_token"],
        )
        if image_url:
            cache[cache_key] = image_url
            _save_cache(cfg["cache_path"], cache)
            return image_url

    image_url = _placeholder_url(cleaned_prompt)
    if not use_replicate:
        cache[cache_key] = image_url
        _save_cache(cfg["cache_path"], cache)
    return image_url


@lru_cache(maxsize=1)
def _get_config() -> dict[str, str]:
    _load_dotenv_if_present()
    return {
        "api_token": os.getenv("REPLICATE_API_TOKEN", "").strip(),
        "model": os.getenv("REPLICATE_MODEL", "google/imagen-4-fast").strip(),
        "aspect_ratio": os.getenv("REPLICATE_ASPECT_RATIO", "4:3").strip(),
        "cache_path": os.getenv("IMAGE_CACHE_PATH", ".cache/image_urls.json").strip(),
    }


def _generate_with_replicate(
    prompt: str, model: str, aspect_ratio: str, api_token: str
) -> str:
    return _generate_with_replicate_http(
        prompt=prompt,
        model=model,
        aspect_ratio=aspect_ratio,
        api_token=api_token,
    )


def _generate_with_replicate_http(
    prompt: str, model: str, aspect_ratio: str, api_token: str
) -> str:
    logger = _get_logger()
    model_path = model.strip().strip("/")
    if "/" not in model_path:
        logger.error("Invalid Replicate model format: %s", model)
        return ""
    url = f"https://api.replicate.com/v1/models/{model_path}/predictions"
    payload = {
        "input": {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
        }
    }
    req = request.Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "Prefer": "wait=60",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=180) as resp:
            body = resp.read().decode("utf-8")
        data = json.loads(body)
        output = data.get("output")
        image_url = _extract_output_url(output)
        if not image_url:
            logger.error("Replicate returned output without URL.")
            return ""
        logger.info("Replicate image generated | model=%s", model)
        return image_url
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        logger.exception(
            "Replicate HTTP error | status=%s body=%s", exc.code, detail[:500]
        )
        return ""
    except Exception:
        logger.exception("Replicate REST generation failed. Falling back to placeholder.")
        return ""


def _extract_output_url(output: Any) -> str:
    if output is None:
        return ""
    if isinstance(output, str):
        return output.strip()

    url_attr = getattr(output, "url", None)
    if callable(url_attr):
        try:
            return str(url_attr()).strip()
        except Exception:
            return ""
    if isinstance(url_attr, str):
        return url_attr.strip()

    if isinstance(output, list) and output:
        return _extract_output_url(output[0])

    return ""


def _placeholder_url(prompt: str) -> str:
    return f"https://placehold.co/1024x640/png?text={quote_plus(prompt[:80])}"


def _load_cache(path: str) -> dict[str, str]:
    target = Path(path)
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(key, str) and isinstance(value, str):
            out[key] = value
    return out


def _save_cache(path: str, cache_data: dict[str, str]) -> None:
    target = Path(path)
    if target.parent and str(target.parent) not in ("", "."):
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(cache_data, indent=2, ensure_ascii=False), encoding="utf-8")


def _get_logger() -> logging.Logger:
    logger = logging.getLogger("simulation.image_generation")
    if logger.handlers:
        return logger

    log_file = os.getenv("APP_LOG_FILE", "logs/simulation.log").strip() or "logs/simulation.log"
    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    handler = logging.FileHandler(log_file, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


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
