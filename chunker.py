"""Deterministic chunking utilities for simulation."""

from __future__ import annotations

import re


def split_into_chunks(
    text: str, max_words: int = 120, merge_under_chars: int = 320
) -> list[str]:
    """Split text by paragraphs, merge small blocks, and cap chunk size."""
    cleaned = _normalize_text(text)
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    if not paragraphs:
        return []

    merged: list[str] = []
    current = paragraphs[0]

    for paragraph in paragraphs[1:]:
        candidate = f"{current}\n\n{paragraph}"
        if (
            len(current) < merge_under_chars or len(paragraph) < merge_under_chars
        ) and _word_count(candidate) <= max_words:
            current = candidate
        else:
            merged.append(current)
            current = paragraph
    merged.append(current)

    chunks: list[str] = []
    for block in merged:
        if _word_count(block) <= max_words:
            chunks.append(block)
            continue
        chunks.extend(_split_long_block(block, max_words))

    return [c.strip() for c in chunks if c.strip()]


def _normalize_text(text: str) -> str:
    temp = text.replace("\r\n", "\n").replace("\r", "\n")
    temp = re.sub(r"[ \t]+", " ", temp)
    return temp.strip()


def _split_long_block(block: str, max_words: int) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", block.strip())
    out: list[str] = []
    current: list[str] = []

    for sentence in sentences:
        if not sentence:
            continue
        candidate = " ".join(current + [sentence]).strip()
        if _word_count(candidate) <= max_words:
            current.append(sentence)
            continue
        if current:
            out.append(" ".join(current).strip())
            current = []
        if _word_count(sentence) <= max_words:
            current.append(sentence)
        else:
            words = sentence.split()
            for i in range(0, len(words), max_words):
                out.append(" ".join(words[i : i + max_words]).strip())

    if current:
        out.append(" ".join(current).strip())
    return out


def _word_count(text: str) -> int:
    return len(text.split())


def split_into_micro_chunks(
    text: str, min_words: int = 30, max_words: int = 60
) -> list[str]:
    """Split text into semantic micro-chunks for 5-10 second reading."""
    cleaned = _normalize_text(text)
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    if not paragraphs:
        return []

    sentence_units: list[str] = []
    for paragraph in paragraphs:
        sentence_units.extend(_sentences_from_paragraph(paragraph))

    if not sentence_units:
        return []

    chunks: list[str] = []
    current: list[str] = []

    for sentence in sentence_units:
        if not sentence:
            continue

        sentence_words = sentence.split()
        if len(sentence_words) > max_words:
            if current:
                chunks.append(" ".join(current).strip())
                current = []
            chunks.extend(_split_overlong_sentence(sentence_words, max_words))
            continue

        tentative = " ".join(current + [sentence]).strip()
        if _word_count(tentative) <= max_words:
            current.append(sentence)
            continue

        if current:
            chunks.append(" ".join(current).strip())
        current = [sentence]

    if current:
        chunks.append(" ".join(current).strip())

    merged = _merge_under_min_words(chunks, min_words, max_words)
    return [chunk.strip() for chunk in merged if chunk.strip()]


def _sentences_from_paragraph(paragraph: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", paragraph.strip())
    out: list[str] = []
    for sentence in sentences:
        cleaned = sentence.strip()
        if cleaned:
            out.append(cleaned)
    return out


def _split_overlong_sentence(words: list[str], max_words: int) -> list[str]:
    return [
        " ".join(words[i : i + max_words]).strip()
        for i in range(0, len(words), max_words)
    ]


def _merge_under_min_words(chunks: list[str], min_words: int, max_words: int) -> list[str]:
    if not chunks:
        return []

    merged: list[str] = []
    idx = 0
    while idx < len(chunks):
        current = chunks[idx]
        current_words = _word_count(current)
        if current_words >= min_words:
            merged.append(current)
            idx += 1
            continue

        if idx + 1 < len(chunks):
            candidate = f"{current} {chunks[idx + 1]}".strip()
            if _word_count(candidate) <= max_words:
                merged.append(candidate)
                idx += 2
                continue

        if merged:
            candidate = f"{merged[-1]} {current}".strip()
            if _word_count(candidate) <= max_words:
                merged[-1] = candidate
            else:
                merged.append(current)
        else:
            merged.append(current)
        idx += 1

    return merged
