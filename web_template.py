"""Standalone HTML template renderer for simulation output."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus


def build_simulation_report_html(
    source_text: str,
    chunk_results: list[dict[str, Any]],
) -> str:
    """Render a standalone HTML report from simulation chunk outputs."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    safe_source = html.escape(source_text)

    chunk_sections: list[str] = []
    for row in chunk_results:
        index = int(row.get("chunk_index", 0)) + 1
        raw_chunk = html.escape(str(row.get("raw_chunk", "")))
        explanation = html.escape(str(row.get("explanation", "")))
        quiz_question = html.escape(str(row.get("quiz_question", "")))
        quiz_answer = html.escape(str(row.get("quiz_answer", "")))
        image_prompt = html.escape(str(row.get("image_prompt", "")))
        image_url = html.escape(str(row.get("image_url", "")))
        concepts = html.escape(
            json.dumps(row.get("concepts", {}), indent=2, ensure_ascii=False)
        )

        learner = row.get("learner", {}) or {}
        paraphrase = html.escape(str(learner.get("paraphrase", "")))
        quiz_attempt = html.escape(str(learner.get("quiz_attempt", "")))
        confidence = int(learner.get("confidence", 0))
        confidence = max(0, min(100, confidence))

        key_points_html = _to_list_html(learner.get("key_points", []))
        confusions_html = _to_list_html(learner.get("confusions", []))

        image_html = "<div class='muted'>No image</div>"
        if image_url:
            image_html = (
                f"<img class='image' src='{image_url}' alt='chunk-{index}-image' "
                "loading='lazy' />"
            )

        chunk_sections.append(
            f"""
            <section class="chunk">
              <h2>Chunk {index}</h2>
              <div class="grid">
                <article class="panel">
                  <h3>Pipeline</h3>
                  <h4>Raw chunk text</h4>
                  <pre>{raw_chunk}</pre>

                  <h4>Extracted concept JSON</h4>
                  <pre>{concepts}</pre>

                  <h4>One-sentence explanation</h4>
                  <p>{explanation}</p>

                  <h4>Quiz question + answer key</h4>
                  <p><strong>Q:</strong> {quiz_question}</p>
                  <p><strong>A:</strong> {quiz_answer}</p>

                  <h4>Image prompt text</h4>
                  <p>{image_prompt}</p>

                  <h4>Generated image</h4>
                  {image_html}
                </article>

                <article class="panel">
                  <h3>Simulated Learner</h3>
                  <h4>Paraphrase</h4>
                  <p>{paraphrase}</p>

                  <h4>Key points</h4>
                  {key_points_html}

                  <h4>Confusions / uncertainties</h4>
                  {confusions_html}

                  <h4>Quiz answer attempt</h4>
                  <p>{quiz_attempt}</p>

                  <h4>Confidence score</h4>
                  <div class="meter">
                    <div class="meter-fill" style="width: {confidence}%"></div>
                  </div>
                  <p>{confidence}/100</p>
                </article>
              </div>
            </section>
            """
        )

    sections_html = "\n".join(chunk_sections)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AI Learning Pipeline Realtime Simulation Report</title>
  <style>
    :root {{
      --bg: #f4f1ea;
      --paper: #fffdf8;
      --ink: #2b2823;
      --muted: #6d655c;
      --line: #d8d1c4;
      --accent: #b66a20;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: radial-gradient(circle at top right, #ece4d5 0%, var(--bg) 45%);
      color: var(--ink);
      font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
      line-height: 1.45;
    }}
    main {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 24px 16px 40px;
    }}
    header {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 18px;
      margin-bottom: 16px;
    }}
    h1 {{ margin: 0 0 8px; font-size: 1.7rem; }}
    .meta {{ color: var(--muted); font-size: .95rem; margin: 2px 0; }}
    details {{
      margin-top: 12px;
      border-top: 1px dashed var(--line);
      padding-top: 10px;
    }}
    details pre {{
      white-space: pre-wrap;
      background: #f9f5ed;
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 10px;
      max-height: 240px;
      overflow: auto;
    }}
    .chunk {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 14px;
      margin-bottom: 14px;
    }}
    .chunk h2 {{
      margin: 2px 0 10px;
      font-size: 1.15rem;
      color: var(--accent);
    }}
    .grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
    }}
    .panel {{
      border: 1px solid var(--line);
      border-radius: 12px;
      background: #fffefb;
      padding: 12px;
    }}
    h3 {{ margin: 0 0 8px; font-size: 1rem; }}
    h4 {{ margin: 10px 0 6px; font-size: .9rem; color: var(--muted); }}
    p {{ margin: 4px 0; }}
    pre {{
      white-space: pre-wrap;
      word-break: break-word;
      margin: 0;
      background: #f9f5ed;
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 8px;
      font-family: "IBM Plex Mono", "Consolas", monospace;
      font-size: .82rem;
    }}
    ul {{
      margin: 6px 0 8px;
      padding-left: 18px;
    }}
    .muted {{ color: var(--muted); }}
    .image {{
      width: 100%;
      max-height: 260px;
      object-fit: cover;
      border-radius: 10px;
      border: 1px solid var(--line);
      background: #f4efe3;
    }}
    .meter {{
      width: 100%;
      height: 10px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: #f2eadb;
      overflow: hidden;
      margin-top: 4px;
    }}
    .meter-fill {{
      height: 100%;
      background: linear-gradient(90deg, #d17d2f, #9c5719);
    }}
    @media (max-width: 860px) {{
      .grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>AI Learning Pipeline Realtime Simulation</h1>
      <p class="meta">Generated: {html.escape(generated_at)}</p>
      <p class="meta">Chunks: {len(chunk_results)}</p>
      <details>
        <summary>Source text</summary>
        <pre>{safe_source}</pre>
      </details>
    </header>
    {sections_html}
  </main>
</body>
</html>
"""


def build_guided_reading_html(source_text: str, chunks: list[dict[str, Any]]) -> str:
    """Render guided-reading JSON output as an interactive reading page."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    safe_source = html.escape(source_text)
    interactive_payload = _gr_build_interactive_payload(chunks)
    character_payload = interactive_payload["characters"]
    entity_payload = interactive_payload["entities"]
    step_payload = interactive_payload["steps"]
    alias_to_name = character_payload.get("alias_to_name", {})
    alias_to_entity = entity_payload.get("alias_to_id", {})
    entity_map = entity_payload.get("by_id", {})
    entity_tips = {
        entity_id: _truncate_words(str(info.get("description", "")), 16)
        for entity_id, info in entity_map.items()
    }
    character_order = character_payload.get("order", [])
    character_map = character_payload.get("by_name", {})

    roster_html = "<p class='muted'>No character memory captured yet.</p>"
    if character_order:
        chips: list[str] = []
        for name in character_order:
            info = character_map.get(name, {})
            mentions = len(info.get("mentions", []))
            chips.append(
                "<button type='button' class='char-chip' "
                f"data-character='{html.escape(name)}'>"
                f"{html.escape(name)} <span>{mentions}</span></button>"
            )
        roster_html = "<div class='char-roster'>" + "".join(chips) + "</div>"

    filter_html = "<p class='muted'>No character filter available yet.</p>"
    if character_order:
        filters: list[str] = []
        for name in character_order:
            filters.append(
                "<button type='button' class='filter-chip' "
                f"data-filter-character='{html.escape(name)}'>{html.escape(name)}</button>"
            )
        filter_html = "<div class='char-roster'>" + "".join(filters) + "</div>"

    glossary_html = "<p class='muted'>No glossary terms captured yet.</p>"
    glossary_order = entity_payload.get("order", [])
    if glossary_order:
        glossary_chips: list[str] = []
        for entity_id in glossary_order:
            info = entity_map.get(entity_id, {})
            name = str(info.get("name", entity_id))
            mentions = len(info.get("mentions", []))
            tip = _truncate_words(str(info.get("description", "")), 12)
            glossary_chips.append(
                "<button type='button' class='entity-chip' "
                f"data-entity='{html.escape(entity_id)}' "
                f"title='{html.escape(tip)}'>{html.escape(name)} <span>{mentions}</span></button>"
            )
        glossary_html = "<div class='entity-roster'>" + "".join(glossary_chips) + "</div>"

    cards: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        raw_chunk_text = str(chunk.get("chunk_text", ""))
        scene = _gr_scene_from_chunk(chunk)
        raw_narration = scene["narration"]
        raw_meaning = scene["meaning"]
        raw_momentum = scene["momentum"]

        chunk_text, chunk_char_mentions, chunk_entity_mentions = _gr_link_mentions(
            raw_chunk_text,
            alias_to_name,
            alias_to_entity,
            entity_tips,
        )
        narration, narration_char_mentions, narration_entity_mentions = _gr_link_mentions(
            raw_narration,
            alias_to_name,
            alias_to_entity,
            entity_tips,
        )
        meaning, meaning_char_mentions, meaning_entity_mentions = _gr_link_mentions(
            raw_meaning,
            alias_to_name,
            alias_to_entity,
            entity_tips,
        )
        momentum, momentum_char_mentions, momentum_entity_mentions = _gr_link_mentions(
            raw_momentum,
            alias_to_name,
            alias_to_entity,
            entity_tips,
        )
        dialogue_char_mentions: list[str] = []
        dialogue_entity_mentions: list[str] = []
        dialogue_lines: list[str] = []
        for item in scene["dialogue"]:
            speaker = str(item.get("character", "")).strip()
            line_raw = str(item.get("line", ""))
            line_html, line_char_mentions, line_entity_mentions = _gr_link_mentions(
                line_raw,
                alias_to_name,
                alias_to_entity,
                entity_tips,
            )
            dialogue_char_mentions = _gr_merge_order(dialogue_char_mentions, line_char_mentions)
            dialogue_entity_mentions = _gr_merge_order(dialogue_entity_mentions, line_entity_mentions)
            speaker_canonical = alias_to_name.get(speaker.lower(), "")
            if speaker_canonical:
                dialogue_char_mentions = _gr_merge_order(dialogue_char_mentions, [speaker_canonical])
            dialogue_lines.append(
                "<p class='dialogue-line'>"
                f"<span class='speaker'>{html.escape(speaker)}</span>"
                f"<span class='spoken'>{line_html}</span>"
                "</p>"
            )
        dialogue_html = "<p class='muted'>No spoken lines in this moment.</p>"
        if dialogue_lines:
            dialogue_html = "<div class='dialogue-block'>" + "".join(dialogue_lines) + "</div>"

        mentions = _gr_merge_order(
            _gr_merge_order(chunk_char_mentions, narration_char_mentions),
            _gr_merge_order(_gr_merge_order(meaning_char_mentions, momentum_char_mentions), dialogue_char_mentions),
        )
        entity_mentions = _gr_merge_order(
            _gr_merge_order(chunk_entity_mentions, narration_entity_mentions),
            _gr_merge_order(_gr_merge_order(meaning_entity_mentions, momentum_entity_mentions), dialogue_entity_mentions),
        )
        image_reason = html.escape(str(chunk.get("image_reason", "none")))
        image_prompt_raw = str(chunk.get("image_prompt", ""))
        image_prompt = html.escape(image_prompt_raw)
        image_url = str(chunk.get("image_url", "")).strip()
        should_generate_image = bool(chunk.get("should_generate_image", False))
        snippet = _truncate_words(raw_narration or raw_meaning or raw_chunk_text, 24)
        step_data = step_payload[index - 1] if index - 1 < len(step_payload) else {}
        step_data["characters"] = mentions
        step_data["entities"] = entity_mentions

        mentions_html = "<p class='muted'>No tracked names in this step.</p>"
        if mentions:
            chips: list[str] = []
            for name in mentions:
                chips.append(
                    "<button type='button' class='mention-chip' "
                    f"data-character='{html.escape(name)}'>{html.escape(name)}</button>"
                )
            mentions_html = "<div class='mentions'>" + "".join(chips) + "</div>"

        terms_html = "<p class='muted'>No glossary terms in this step.</p>"
        if entity_mentions:
            term_chips: list[str] = []
            for entity_id in entity_mentions:
                info = entity_map.get(entity_id, {})
                display = str(info.get("name", entity_id))
                tip = _truncate_words(str(info.get("description", "")), 12)
                term_chips.append(
                    "<button type='button' class='mention-chip' "
                    f"data-entity='{html.escape(entity_id)}' title='{html.escape(tip)}'>{html.escape(display)}</button>"
                )
            terms_html = "<div class='mentions'>" + "".join(term_chips) + "</div>"

        for name in mentions:
            info = character_map.get(name)
            if info is None:
                continue
            if index not in info["steps"]:
                info["steps"].append(index)
            if snippet:
                info["mentions"].append({"step": index, "snippet": snippet})

        for entity_id in entity_mentions:
            info = entity_map.get(entity_id)
            if info is None:
                continue
            if index not in info["steps"]:
                info["steps"].append(index)
            if snippet:
                info["mentions"].append({"step": index, "snippet": snippet})

        image_block = "<p class='muted'>No image needed for this moment.</p>"
        if should_generate_image and image_prompt:
            render_url = image_url or (
                "https://placehold.co/1200x640/png?text="
                + quote_plus(image_prompt_raw[:80])
            )
            image_block = (
                f"<p class='tag'>{image_reason}</p>"
                f"<img class='image' src='{html.escape(render_url)}' alt='chunk-{index}-anchor' loading='lazy' />"
                f"<p class='image-note'>{image_prompt}</p>"
            )
            for name in mentions:
                info = character_map.get(name)
                if info is not None:
                    info["images"].append(
                        {"step": index, "url": render_url, "reason": str(chunk.get("image_reason", "none"))}
                    )
            for entity_id in entity_mentions:
                info = entity_map.get(entity_id)
                if info is not None:
                    info["images"].append(
                        {"step": index, "url": render_url, "reason": str(chunk.get("image_reason", "none"))}
                    )

        cards.append(
            f"""
            <section id="step-{index}" class="card step-card" data-step="{index}" data-characters="{html.escape(_gr_token(mentions))}" data-entities="{html.escape(_gr_token(entity_mentions))}">
              <header class="card-head">
                <h2>Step {index}</h2>
              </header>
              <p class="narration">{narration}</p>
              <div class="dialogue">{dialogue_html}</div>
              <p class="meaning">{meaning}</p>
              <p class="momentum">{momentum}</p>
              <details class="raw-chunk">
                <summary>Original micro-chunk</summary>
                <p class="chunk-text">{chunk_text}</p>
              </details>
              <div class="mentions-wrap">
                <p class="label">Names In This Moment</p>
                {mentions_html}
              </div>
              <div class="mentions-wrap">
                <p class="label">Story Terms In This Moment</p>
                {terms_html}
              </div>
              <div class="visual">{image_block}</div>
            </section>
            """
        )

    for info in character_map.values():
        info["mentions"] = _gr_dedupe_mentions(info.get("mentions", []))
        info["images"] = _gr_dedupe_images(info.get("images", []))
        info["steps"] = sorted({int(step) for step in info.get("steps", [])})
    for info in entity_map.values():
        info["mentions"] = _gr_dedupe_mentions(info.get("mentions", []))
        info["images"] = _gr_dedupe_images(info.get("images", []))
        info["steps"] = sorted({int(step) for step in info.get("steps", [])})

    character_payload["order"] = sorted(
        character_map.keys(),
        key=lambda name: (
            -len(character_map[name].get("mentions", [])),
            character_payload.get("first_seen", {}).get(name, 10**6),
            name.lower(),
        ),
    )
    entity_payload["order"] = sorted(
        entity_map.keys(),
        key=lambda entity_id: (
            -len(entity_map[entity_id].get("mentions", [])),
            entity_payload.get("first_seen", {}).get(entity_id, 10**6),
            str(entity_map[entity_id].get("name", "")).lower(),
        ),
    )

    roster_html = "<p class='muted'>No character memory captured yet.</p>"
    if character_payload["order"]:
        chips: list[str] = []
        for name in character_payload["order"]:
            info = character_map.get(name, {})
            mentions_count = len(info.get("mentions", []))
            chips.append(
                "<button type='button' class='char-chip' "
                f"data-character='{html.escape(name)}'>{html.escape(name)} <span>{mentions_count}</span></button>"
            )
        roster_html = "<div class='char-roster'>" + "".join(chips) + "</div>"

    filter_html = "<p class='muted'>No character filter available yet.</p>"
    if character_payload["order"]:
        filter_chips: list[str] = []
        for name in character_payload["order"]:
            filter_chips.append(
                "<button type='button' class='filter-chip' "
                f"data-filter-character='{html.escape(name)}'>{html.escape(name)}</button>"
            )
        filter_html = "<div class='char-roster'>" + "".join(filter_chips) + "</div>"

    glossary_html = "<p class='muted'>No glossary terms captured yet.</p>"
    if entity_payload["order"]:
        entity_chips: list[str] = []
        for entity_id in entity_payload["order"]:
            info = entity_map.get(entity_id, {})
            display = str(info.get("name", entity_id))
            mentions_count = len(info.get("mentions", []))
            tip = _truncate_words(str(info.get("description", "")), 12)
            entity_chips.append(
                "<button type='button' class='entity-chip' "
                f"data-entity='{html.escape(entity_id)}' title='{html.escape(tip)}'>{html.escape(display)} <span>{mentions_count}</span></button>"
            )
        glossary_html = "<div class='entity-roster'>" + "".join(entity_chips) + "</div>"

    cards_html = "\n".join(cards)
    interactive_data = _json_for_script(interactive_payload)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Guided Reading Output</title>
  <style>
    :root {{
      --bg: #f3f1ea;
      --paper: #fffdf8;
      --ink: #2e2a24;
      --muted: #6b6458;
      --line: #d8d1c3;
      --focus: #a76528;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background:
        radial-gradient(circle at 88% 6%, #ebe4d6 0, transparent 24%),
        radial-gradient(circle at 6% 92%, #ece5d9 0, transparent 20%),
        var(--bg);
      color: var(--ink);
      font-family: "Source Sans 3", "Segoe UI", sans-serif;
      line-height: 1.5;
    }}
    main {{
      max-width: 900px;
      margin: 0 auto;
      padding: 20px 14px 40px;
    }}
    .top {{
      border: 1px solid var(--line);
      border-radius: 16px;
      background: var(--paper);
      padding: 16px;
      margin-bottom: 14px;
    }}
    h1 {{
      margin: 0 0 6px;
      font-size: 1.6rem;
      letter-spacing: -0.01em;
    }}
    .meta {{
      margin: 2px 0;
      color: var(--muted);
      font-size: .94rem;
    }}
    details {{
      margin-top: 10px;
      border-top: 1px dashed var(--line);
      padding-top: 10px;
    }}
    details pre {{
      margin: 8px 0 0;
      background: #f7f3ea;
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 10px;
      white-space: pre-wrap;
      max-height: 240px;
      overflow: auto;
      font-family: "IBM Plex Mono", "Consolas", monospace;
      font-size: .84rem;
    }}
    .control-grid {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
      align-items: center;
    }}
    .play-row {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      align-items: center;
    }}
    .slider {{
      width: 100%;
      accent-color: #9e6230;
    }}
    .control-btn {{
      border: 1px solid #d8c4a6;
      background: #fff1dc;
      border-radius: 8px;
      padding: 5px 10px;
      cursor: pointer;
      color: #7b4f24;
      font-size: .86rem;
    }}
    .card {{
      border: 1px solid var(--line);
      border-radius: 14px;
      background: var(--paper);
      padding: 14px;
      margin-bottom: 12px;
      transition: box-shadow .18s ease;
    }}
    .card.step-active {{
      box-shadow: 0 0 0 2px #d3aa7c, 0 10px 26px rgba(65, 44, 18, .12);
    }}
    .card.step-hidden {{
      display: none;
    }}
    .card.card-filter-hidden {{
      display: none;
    }}
    .card.step-flash {{
      animation: pulse-step .55s ease;
    }}
    @keyframes pulse-step {{
      0% {{ box-shadow: 0 0 0 0 rgba(167,101,40,.42); }}
      100% {{ box-shadow: 0 0 0 12px rgba(167,101,40,0); }}
    }}
    .card-head {{
      margin-bottom: 8px;
    }}
    .card-head h2 {{
      margin: 0;
      font-size: 1rem;
      color: var(--focus);
    }}
    .narration {{
      margin: 0;
      font-size: 1.08rem;
      line-height: 1.62;
      color: #2f281f;
    }}
    .dialogue {{
      margin-top: 10px;
      border-left: 2px solid #d9c8b0;
      padding-left: 10px;
    }}
    .dialogue-block {{
      display: grid;
      gap: 6px;
    }}
    .dialogue-line {{
      margin: 0;
      display: grid;
      gap: 2px;
    }}
    .speaker {{
      color: #7d4f21;
      font-size: .8rem;
      text-transform: uppercase;
      letter-spacing: .04em;
    }}
    .spoken {{
      color: #3f3528;
      font-size: .98rem;
      line-height: 1.5;
    }}
    .chunk-text {{
      margin: 8px 0 0;
      font-size: .98rem;
      color: #40372d;
      line-height: 1.56;
    }}
    .meaning {{
      margin: 12px 0 0;
      color: #4a3b2b;
      background: #f9f2e4;
      border: 1px solid #e2d2ba;
      border-radius: 10px;
      padding: 8px 10px;
    }}
    .momentum {{
      margin: 8px 0 0;
      color: #6f5131;
      font-style: italic;
    }}
    .raw-chunk {{
      margin-top: 10px;
      border-top: 0;
      padding-top: 0;
    }}
    .raw-chunk summary {{
      color: var(--muted);
      font-size: .86rem;
      cursor: pointer;
    }}
    .visual {{
      margin-top: 10px;
      border-top: 1px solid var(--line);
      padding-top: 10px;
    }}
    .tag {{
      display: inline-block;
      margin: 0 0 8px;
      border: 1px solid #d5bf9f;
      background: #fbf4e7;
      color: #7d4f21;
      border-radius: 999px;
      padding: 2px 8px;
      font-size: .78rem;
      text-transform: lowercase;
    }}
    .image {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 10px;
      background: #f2ebde;
      max-height: 360px;
      object-fit: cover;
    }}
    .image-note {{
      margin: 6px 0 0;
      color: var(--muted);
      font-size: .88rem;
    }}
    .muted {{ color: var(--muted); margin: 0; }}
    .label {{
      margin: 0 0 6px;
      font-size: .78rem;
      text-transform: uppercase;
      letter-spacing: .04em;
      color: var(--muted);
    }}
    .char-roster, .entity-roster {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }}
    .char-chip, .mention-chip, .entity-chip, .filter-chip {{
      border: 1px solid #d5bf9f;
      background: #fbf4e7;
      color: #7d4f21;
      border-radius: 999px;
      padding: 4px 10px;
      font-size: .82rem;
      cursor: pointer;
      transition: transform .12s ease, box-shadow .12s ease;
    }}
    .char-chip span {{
      margin-left: 4px;
      opacity: .76;
      font-variant-numeric: tabular-nums;
    }}
    .entity-chip span {{
      margin-left: 4px;
      opacity: .76;
      font-variant-numeric: tabular-nums;
    }}
    .filter-chip.active {{
      background: #e6c9a5;
      border-color: #be8a52;
      color: #603711;
    }}
    .char-chip:hover, .mention-chip:hover, .mention:hover, .entity-chip:hover, .filter-chip:hover, .glossary-term:hover {{
      transform: translateY(-1px);
      box-shadow: 0 4px 16px rgba(95, 63, 24, .12);
    }}
    .mentions-wrap {{
      margin-top: 8px;
      border-top: 1px dashed var(--line);
      padding-top: 8px;
    }}
    .secondary {{
      opacity: .92;
    }}
    .secondary summary {{
      cursor: pointer;
      font-weight: 600;
      color: #5e4e3b;
    }}
    .mentions {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }}
    .mention {{
      border: 0;
      border-bottom: 1px dashed #ae7f50;
      background: transparent;
      color: #8a4f20;
      cursor: pointer;
      padding: 0;
      font: inherit;
    }}
    .glossary-term {{
      border: 0;
      border-bottom: 1px dashed #ae7f50;
      background: transparent;
      color: #8a4f20;
      cursor: pointer;
      padding: 0;
      font: inherit;
      position: relative;
    }}
    .glossary-term:hover::after {{
      content: attr(data-tip);
      position: absolute;
      left: 0;
      bottom: 120%;
      min-width: 190px;
      max-width: 280px;
      padding: 6px 8px;
      background: #2d261f;
      color: #fdf8ee;
      border-radius: 8px;
      font-size: .76rem;
      line-height: 1.35;
      z-index: 20;
      white-space: normal;
      pointer-events: none;
    }}
    .char-backdrop {{
      position: fixed;
      inset: 0;
      background: rgba(30, 23, 15, .42);
      opacity: 0;
      pointer-events: none;
      transition: opacity .2s ease;
    }}
    .char-backdrop.open {{
      opacity: 1;
      pointer-events: auto;
    }}
    .char-panel {{
      position: fixed;
      top: 0;
      right: -420px;
      width: min(420px, 95vw);
      height: 100vh;
      border-left: 1px solid #d9cfbf;
      background: #fffaf1;
      box-shadow: -14px 0 34px rgba(53, 34, 11, .24);
      transition: right .22s ease;
      z-index: 12;
      display: flex;
      flex-direction: column;
    }}
    .char-panel.open {{
      right: 0;
    }}
    .char-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 14px;
      border-bottom: 1px solid #e3d9c9;
    }}
    .char-head h2 {{
      margin: 0;
      font-size: 1.1rem;
      color: #7b4f24;
    }}
    .char-close {{
      border: 1px solid #d8c4a6;
      background: #fff1dc;
      border-radius: 8px;
      padding: 4px 10px;
      cursor: pointer;
      color: #7b4f24;
    }}
    .char-body {{
      overflow: auto;
      padding: 14px;
      display: grid;
      gap: 12px;
    }}
    .char-avatar {{
      width: 100%;
      border: 1px solid #e1d7c7;
      border-radius: 12px;
      background: #f7efe0;
      min-height: 140px;
      max-height: 220px;
      object-fit: cover;
    }}
    .char-monogram {{
      min-height: 140px;
      display: grid;
      place-items: center;
      border: 1px dashed #cfbb9a;
      border-radius: 12px;
      background: #fbf3e4;
      color: #8e6338;
      font-size: 2rem;
      font-weight: 700;
      letter-spacing: .04em;
    }}
    .fact-grid {{
      margin: 0;
      display: grid;
      grid-template-columns: minmax(80px, 120px) 1fr;
      gap: 6px 10px;
    }}
    .fact-grid dt {{
      margin: 0;
      color: var(--muted);
      font-size: .82rem;
      text-transform: capitalize;
    }}
    .fact-grid dd {{
      margin: 0;
      color: var(--ink);
      font-size: .92rem;
    }}
    .timeline {{
      margin: 0;
      padding-left: 18px;
    }}
    .timeline li {{
      margin-bottom: 6px;
      color: #4f4538;
    }}
    .jump-link {{
      border: 0;
      border-bottom: 1px dashed #ad7d4b;
      background: transparent;
      color: #7d4d20;
      cursor: pointer;
      padding: 0;
      margin-right: 6px;
    }}
    .gallery {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }}
    .gallery img {{
      width: 100%;
      border: 1px solid #d8cebf;
      border-radius: 8px;
      max-height: 96px;
      object-fit: cover;
      background: #f2e9da;
    }}
    @media (max-width: 760px) {{
      .control-grid {{
        grid-template-columns: 1fr;
      }}
      .play-row {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <section class="top">
      <h1>Guided Reading</h1>
      <p class="meta">Generated: {html.escape(generated_at)}</p>
      <p class="meta">Cinematic steps: {len(chunks)}</p>
      <details>
        <summary>Source text</summary>
        <pre>{safe_source}</pre>
      </details>
    </section>
    <section class="top">
      <h2>Reading Flow</h2>
      <div class="control-grid">
        <div class="play-row">
          <input id="playback-step" class="slider" type="range" min="1" max="{max(1, len(chunks))}" value="{max(1, len(chunks))}" />
          <button type="button" id="playback-toggle" class="control-btn">Play</button>
        </div>
        <button type="button" id="filter-clear" class="control-btn">Show all</button>
      </div>
      <p id="playback-indicator" class="meta">Step {max(1, len(chunks))} / {max(1, len(chunks))}</p>
      <p id="playback-scene" class="meta">Now: -</p>
      <p id="playback-world" class="meta">Context: -</p>
      <p class="label">Focus Character</p>
      {filter_html}
    </section>
    <section class="top secondary">
      <details>
        <summary>Character Atlas</summary>
        <p class="meta">Click a name to follow details, mentions, and visual anchors.</p>
        {roster_html}
      </details>
    </section>
    <section class="top secondary">
      <details>
        <summary>Story Glossary</summary>
        <p class="meta">Hover for context, click for detail view.</p>
        {glossary_html}
      </details>
    </section>
    {cards_html}
  </main>
  <div id="character-backdrop" class="char-backdrop" aria-hidden="true"></div>
  <aside id="character-panel" class="char-panel" aria-hidden="true">
    <header class="char-head">
      <div>
        <h2 id="char-name">Character</h2>
        <p id="char-kind" class="meta"></p>
      </div>
      <button type="button" id="char-close" class="char-close">Close</button>
    </header>
    <section class="char-body">
      <img id="char-avatar" class="char-avatar" alt="character-visual" hidden />
      <div id="char-monogram" class="char-monogram">?</div>
      <p id="char-summary" class="muted">Select a character to view details.</p>
      <button type="button" id="char-focus-filter" class="control-btn" hidden>Show only this character</button>
      <div>
        <p class="label">Known Details</p>
        <dl id="char-facts" class="fact-grid"></dl>
      </div>
      <div>
        <p class="label">Moments</p>
        <ul id="char-mentions" class="timeline"></ul>
      </div>
      <div>
        <p class="label">Memory Notes</p>
        <ul id="char-diff" class="timeline"></ul>
      </div>
      <div>
        <p class="label">Visual Anchors</p>
        <div id="char-gallery" class="gallery"></div>
      </div>
    </section>
  </aside>
  <script id="interactive-data" type="application/json">{interactive_data}</script>
  <script>
{_guided_reading_interactive_script()}
  </script>
</body>
</html>
"""


def _build_character_payload(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    by_name: dict[str, dict[str, Any]] = {}
    previous_facts: dict[str, dict[str, str]] = {}
    first_seen: dict[str, int] = {}

    for index, chunk in enumerate(chunks, start=1):
        updated_memory = chunk.get("updated_memory")
        if not isinstance(updated_memory, dict):
            continue
        characters = updated_memory.get("characters")
        if not isinstance(characters, dict):
            continue
        for raw_name, raw_facts in characters.items():
            name = str(raw_name).strip()
            if not name:
                continue
            current = _merge_flat_dict(
                previous_facts.get(name, {}),
                _normalize_character_facts(raw_facts),
            )
            if name not in by_name:
                by_name[name] = {
                    "name": name,
                    "facts": {},
                    "avatar_url": "",
                    "mentions": [],
                    "images": [],
                    "steps": [],
                    "history": [],
                }
                first_seen[name] = index
            changes = _gr_dict_changes(previous_facts.get(name, {}), current)
            by_name[name]["facts"] = current
            by_name[name]["avatar_url"] = _extract_avatar_url(current)
            if changes:
                by_name[name]["history"].append({"step": index, "changes": changes})
            previous_facts[name] = current

    if not by_name:
        return {"order": [], "by_name": {}, "alias_to_name": {}, "first_seen": {}}

    alias_candidates = {name: _character_aliases(name) for name in by_name.keys()}
    alias_to_name = _gr_build_alias_map(alias_candidates)

    order = sorted(
        by_name.keys(),
        key=lambda name: (
            -len(by_name[name].get("mentions", [])),
            first_seen.get(name, 10**6),
            name.lower(),
        ),
    )
    return {
        "order": order,
        "by_name": by_name,
        "alias_to_name": alias_to_name,
        "first_seen": first_seen,
    }


def _names_from_memory_chunk(chunk: dict[str, Any]) -> list[str]:
    updated_memory = chunk.get("updated_memory")
    if not isinstance(updated_memory, dict):
        return []
    characters = updated_memory.get("characters")
    if not isinstance(characters, dict):
        return []
    out: list[str] = []
    for raw_name in characters.keys():
        name = str(raw_name).strip()
        if name:
            out.append(name)
    return out


def _merge_name_order(primary: list[str], secondary: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for name in primary + secondary:
        if name and name not in seen:
            merged.append(name)
            seen.add(name)
    return merged


def _normalize_character_facts(value: Any) -> dict[str, str]:
    if isinstance(value, dict):
        normalized: dict[str, str] = {}
        for raw_key, raw_val in value.items():
            key = str(raw_key).strip()
            if not key or raw_val is None:
                continue
            if isinstance(raw_val, (dict, list)):
                text = json.dumps(raw_val, ensure_ascii=False)
            else:
                text = str(raw_val).strip()
            if text:
                normalized[key] = text
        return normalized
    if value is None:
        return {}
    text = str(value).strip()
    return {"details": text} if text else {}


def _merge_flat_dict(previous: dict[str, str], proposed: dict[str, str]) -> dict[str, str]:
    merged = dict(previous)
    for key, value in proposed.items():
        if value:
            merged[key] = value
    return merged


def _extract_avatar_url(facts: dict[str, str]) -> str:
    candidates = {"avatar", "avatar_url", "portrait", "portrait_url", "image", "image_url"}
    for key, value in facts.items():
        if key.lower() not in candidates:
            continue
        candidate = str(value).strip()
        if candidate.startswith("http://") or candidate.startswith("https://"):
            return candidate
    return ""


def _character_aliases(name: str) -> list[str]:
    cleaned = str(name or "").strip()
    if not cleaned:
        return []

    aliases: list[str] = [cleaned]
    tokens = re.findall(r"[A-Za-z][A-Za-z'-]*", cleaned)
    for token in tokens:
        if len(token) >= 4:
            aliases.append(token)

    deduped: list[str] = []
    seen: set[str] = set()
    for alias in aliases:
        lowered = alias.lower()
        if lowered not in seen:
            deduped.append(alias)
            seen.add(lowered)
    return deduped


def _build_alias_map(character_names: list[str]) -> dict[str, str]:
    owners_by_alias: dict[str, set[str]] = {}
    for name in character_names:
        for alias in _character_aliases(name):
            owners_by_alias.setdefault(alias.lower(), set()).add(name)

    alias_to_name: dict[str, str] = {}
    for alias, owners in owners_by_alias.items():
        if len(owners) == 1:
            alias_to_name[alias] = next(iter(owners))
    return alias_to_name


def _alias_pattern(alias_to_name: dict[str, str]) -> re.Pattern[str] | None:
    if not alias_to_name:
        return None
    aliases = sorted(alias_to_name.keys(), key=len, reverse=True)
    escaped = [re.escape(alias) for alias in aliases]
    return re.compile(
        r"(?<![A-Za-z0-9_])(" + "|".join(escaped) + r")(?![A-Za-z0-9_])",
        flags=re.IGNORECASE,
    )


def _mentions_from_text(text: str, alias_to_name: dict[str, str]) -> list[str]:
    raw = str(text or "")
    pattern = _alias_pattern(alias_to_name)
    if pattern is None or not raw:
        return []

    mentions: list[str] = []
    seen: set[str] = set()
    for match in pattern.finditer(raw):
        canonical = alias_to_name.get(match.group(0).lower())
        if not canonical or canonical in seen:
            continue
        mentions.append(canonical)
        seen.add(canonical)
    return mentions


def _link_character_mentions(text: str, alias_to_name: dict[str, str]) -> str:
    raw = str(text or "")
    pattern = _alias_pattern(alias_to_name)
    if pattern is None or not raw:
        return html.escape(raw)

    parts: list[str] = []
    cursor = 0
    for match in pattern.finditer(raw):
        parts.append(html.escape(raw[cursor:match.start()]))
        mention_text = match.group(0)
        canonical = alias_to_name.get(mention_text.lower())
        if not canonical:
            parts.append(html.escape(mention_text))
        else:
            parts.append(
                "<button type='button' class='mention' "
                f"data-character='{html.escape(canonical)}'>{html.escape(mention_text)}</button>"
            )
        cursor = match.end()
    parts.append(html.escape(raw[cursor:]))
    return "".join(parts)


def _truncate_words(text: str, max_words: int) -> str:
    words = str(text or "").split()
    if len(words) <= max_words:
        return " ".join(words).strip()
    return " ".join(words[:max_words]).strip() + "..."


def _json_for_script(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _to_list_html(values: Any) -> str:
    if not isinstance(values, list) or not values:
        return "<p class='muted'>-</p>"
    items: list[str] = []
    for value in values:
        text = html.escape(str(value))
        if text:
            items.append(f"<li>{text}</li>")
    if not items:
        return "<p class='muted'>-</p>"
    return "<ul>" + "".join(items) + "</ul>"


def _gr_build_interactive_payload(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    characters = _build_character_payload(chunks)
    entities = _gr_build_entity_payload(chunks)
    steps = _gr_build_step_summaries(chunks)
    return {
        "characters": characters,
        "entities": entities,
        "steps": steps,
        "total_steps": len(chunks),
    }


def _gr_scene_from_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    raw_scene = chunk.get("scene")
    source = raw_scene if isinstance(raw_scene, dict) else {}
    narration = _gr_to_text(source.get("narration")) or _gr_to_text(chunk.get("chunk_text"))
    meaning = _gr_to_text(source.get("meaning")) or _gr_to_text(chunk.get("one_line_meaning"))
    momentum = _gr_to_text(source.get("momentum")) or _gr_to_text(chunk.get("ten_word_recap"))
    raw_dialogue = source.get("dialogue")
    dialogue: list[dict[str, str]] = []
    if isinstance(raw_dialogue, list):
        for item in raw_dialogue:
            if not isinstance(item, dict):
                continue
            character = _gr_to_text(item.get("character"))
            line = _gr_to_text(item.get("line"))
            if character and line:
                dialogue.append({"character": character, "line": line})
    return {
        "narration": narration,
        "dialogue": dialogue,
        "meaning": meaning,
        "momentum": momentum,
    }


def _gr_build_step_summaries(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for index, chunk in enumerate(chunks, start=1):
        world_summary = "-"
        scene_summary = "-"
        scene_block = _gr_scene_from_chunk(chunk)
        scene_momentum = _truncate_words(scene_block.get("momentum", ""), 12)
        scene_meaning = _truncate_words(scene_block.get("meaning", ""), 12)
        preferred_scene = [part for part in (scene_momentum, scene_meaning) if part]
        if preferred_scene:
            scene_summary = " | ".join(preferred_scene[:2])
        updated_memory = chunk.get("updated_memory")
        if isinstance(updated_memory, dict):
            world = updated_memory.get("world")
            scene = updated_memory.get("scene")
            if isinstance(world, dict) and world:
                pairs = []
                for key, value in list(world.items())[:2]:
                    key_text = _gr_titleize_key(str(key))
                    val_text = _truncate_words(_gr_to_text(value), 8)
                    pairs.append(f"{key_text}: {val_text}")
                if pairs:
                    world_summary = " | ".join(pairs)
            if scene_summary == "-" and isinstance(scene, dict):
                event = _gr_to_text(scene.get("immediate_event"))
                mood = _gr_to_text(scene.get("emotional_atmosphere"))
                location = _gr_to_text(scene.get("location"))
                pieces = [part for part in [event, location, mood] if part]
                if pieces:
                    scene_summary = " | ".join(_truncate_words(part, 10) for part in pieces[:2])

        out.append(
            {
                "step": index,
                "scene": scene_summary,
                "world": world_summary,
                "characters": [],
                "entities": [],
            }
        )
    return out


def _gr_build_entity_payload(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    by_id: dict[str, dict[str, Any]] = {}
    first_seen: dict[str, int] = {}
    history_last_value: dict[str, str] = {}
    for index, chunk in enumerate(chunks, start=1):
        updated_memory = chunk.get("updated_memory")
        if not isinstance(updated_memory, dict):
            continue
        world = updated_memory.get("world")
        if isinstance(world, dict):
            for key, value in world.items():
                key_text = str(key).strip()
                value_text = _gr_to_text(value)
                if not key_text or not value_text:
                    continue
                entity_id = f"world:{key_text}"
                if entity_id not in by_id:
                    by_id[entity_id] = {
                        "id": entity_id,
                        "name": _gr_titleize_key(key_text),
                        "kind": "world fact",
                        "description": value_text,
                        "facts": {"value": value_text},
                        "mentions": [],
                        "images": [],
                        "steps": [],
                        "history": [],
                    }
                    first_seen[entity_id] = index
                old_value = history_last_value.get(entity_id, "")
                if old_value != value_text:
                    if old_value:
                        msg = f"value changed from '{_truncate_words(old_value, 8)}' to '{_truncate_words(value_text, 8)}'"
                    else:
                        msg = f"introduced value '{_truncate_words(value_text, 10)}'"
                    by_id[entity_id]["history"].append({"step": index, "changes": [msg]})
                by_id[entity_id]["description"] = value_text
                by_id[entity_id]["facts"]["value"] = value_text
                history_last_value[entity_id] = value_text

        scene = updated_memory.get("scene")
        if not isinstance(scene, dict):
            continue
        objects = scene.get("key_visible_objects")
        if isinstance(objects, list):
            for obj in objects:
                object_name = _gr_to_text(obj)
                if not object_name:
                    continue
                entity_id = f"object:{_gr_slug(object_name)}"
                if entity_id in by_id:
                    continue
                by_id[entity_id] = {
                    "id": entity_id,
                    "name": object_name,
                    "kind": "scene object",
                    "description": f"Visible object in scene: {object_name}",
                    "facts": {"source": "scene.key_visible_objects"},
                    "mentions": [],
                    "images": [],
                    "steps": [],
                    "history": [{"step": index, "changes": ["first visible in scene memory"]}],
                }
                first_seen[entity_id] = index

        location = _gr_to_text(scene.get("location"))
        if location:
            entity_id = f"location:{_gr_slug(location)}"
            if entity_id not in by_id:
                by_id[entity_id] = {
                    "id": entity_id,
                    "name": location,
                    "kind": "scene location",
                    "description": f"Current scene location: {location}",
                    "facts": {"source": "scene.location"},
                    "mentions": [],
                    "images": [],
                    "steps": [],
                    "history": [{"step": index, "changes": ["location entered scene memory"]}],
                }
                first_seen[entity_id] = index

    alias_candidates: dict[str, list[str]] = {}
    for entity_id, info in by_id.items():
        alias_candidates[entity_id] = _gr_entity_aliases(entity_id, info)
    alias_to_id = _gr_build_alias_map(alias_candidates)
    order = sorted(
        by_id.keys(),
        key=lambda entity_id: (
            -len(by_id[entity_id].get("mentions", [])),
            first_seen.get(entity_id, 10**6),
            str(by_id[entity_id].get("name", "")).lower(),
        ),
    )
    return {
        "order": order,
        "by_id": by_id,
        "alias_to_id": alias_to_id,
        "first_seen": first_seen,
    }


def _gr_entity_aliases(entity_id: str, info: dict[str, Any]) -> list[str]:
    name = _gr_to_text(info.get("name"))
    aliases: list[str] = [name] if name else []
    tokens = re.findall(r"[A-Za-z][A-Za-z'-]*", name)
    aliases.extend(token for token in tokens if len(token) >= 5)
    if entity_id.startswith("world:"):
        key = entity_id.split(":", 1)[1]
        aliases.extend(_gr_world_aliases(key, _gr_to_text(info.get("description"))))
    return _gr_dedupe_casefold(aliases)


def _gr_world_aliases(key: str, description: str) -> list[str]:
    aliases = [_gr_titleize_key(key), key.replace("_", " ")]
    aliases.extend(part for part in key.split("_") if len(part) >= 5)
    aliases.extend(
        token
        for token in re.findall(r"\b[A-Z][A-Za-z0-9'-]+\b", description)
        if len(token) >= 4
    )
    return aliases


def _gr_build_alias_map(alias_candidates: dict[str, list[str]]) -> dict[str, str]:
    owners: dict[str, set[str]] = {}
    for canonical, aliases in alias_candidates.items():
        for alias in aliases:
            key = str(alias).strip().lower()
            if not key:
                continue
            owners.setdefault(key, set()).add(canonical)
    alias_map: dict[str, str] = {}
    for alias, values in owners.items():
        if len(values) == 1:
            alias_map[alias] = next(iter(values))
    return alias_map


def _gr_alias_pattern(alias_map: dict[str, str]) -> re.Pattern[str] | None:
    if not alias_map:
        return None
    aliases = sorted(alias_map.keys(), key=len, reverse=True)
    escaped = [re.escape(alias) for alias in aliases]
    return re.compile(
        r"(?<![A-Za-z0-9_])(" + "|".join(escaped) + r")(?![A-Za-z0-9_])",
        flags=re.IGNORECASE,
    )


def _gr_collect_mentions(
    text: str,
    alias_map: dict[str, str],
    *,
    kind: str,
    priority: int,
) -> list[dict[str, Any]]:
    pattern = _gr_alias_pattern(alias_map)
    if pattern is None:
        return []
    out: list[dict[str, Any]] = []
    for match in pattern.finditer(text):
        canonical = alias_map.get(match.group(0).lower())
        if not canonical:
            continue
        out.append(
            {
                "start": match.start(),
                "end": match.end(),
                "kind": kind,
                "target": canonical,
                "text": match.group(0),
                "priority": priority,
            }
        )
    return out


def _gr_select_non_overlapping(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(
        candidates,
        key=lambda item: (
            int(item["start"]),
            -(int(item["end"]) - int(item["start"])),
            int(item["priority"]),
        ),
    )
    out: list[dict[str, Any]] = []
    cursor = -1
    for item in ordered:
        start = int(item["start"])
        end = int(item["end"])
        if start < cursor:
            continue
        out.append(item)
        cursor = end
    return out


def _gr_link_mentions(
    text: str,
    character_alias: dict[str, str],
    entity_alias: dict[str, str],
    entity_tips: dict[str, str],
) -> tuple[str, list[str], list[str]]:
    raw = str(text or "")
    if not raw:
        return "", [], []
    candidates = []
    candidates.extend(_gr_collect_mentions(raw, character_alias, kind="character", priority=0))
    candidates.extend(_gr_collect_mentions(raw, entity_alias, kind="entity", priority=1))
    selected = _gr_select_non_overlapping(candidates)
    if not selected:
        return html.escape(raw), [], []

    chars: list[str] = []
    entities: list[str] = []
    char_seen: set[str] = set()
    entity_seen: set[str] = set()
    parts: list[str] = []
    cursor = 0

    for item in selected:
        start = int(item["start"])
        end = int(item["end"])
        parts.append(html.escape(raw[cursor:start]))
        matched = str(item["text"])
        target = str(item["target"])
        kind = str(item["kind"])
        if kind == "character":
            parts.append(
                "<button type='button' class='mention' "
                f"data-character='{html.escape(target)}'>{html.escape(matched)}</button>"
            )
            if target not in char_seen:
                char_seen.add(target)
                chars.append(target)
        else:
            tip = entity_tips.get(target, "")
            parts.append(
                "<button type='button' class='glossary-term' "
                f"data-entity='{html.escape(target)}' "
                f"data-tip='{html.escape(tip)}' "
                f"title='{html.escape(tip)}'>{html.escape(matched)}</button>"
            )
            if target not in entity_seen:
                entity_seen.add(target)
                entities.append(target)
        cursor = end
    parts.append(html.escape(raw[cursor:]))
    return "".join(parts), chars, entities


def _gr_merge_order(first: list[str], second: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in first + second:
        key = str(value).strip()
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def _gr_titleize_key(text: str) -> str:
    words = [word for word in str(text).strip().split("_") if word]
    if not words:
        return str(text).strip()
    return " ".join(word.capitalize() for word in words)


def _gr_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value).strip()
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False).strip()
    return str(value).strip()


def _gr_slug(text: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", str(text).strip().lower()).strip("-")
    return value or "item"


def _gr_dedupe_casefold(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value).strip()
        lowered = text.lower()
        if text and lowered not in seen:
            seen.add(lowered)
            out.append(text)
    return out


def _gr_token(items: list[str]) -> str:
    if not items:
        return "|"
    safe = [item.replace("|", "/") for item in items if item]
    return "|" + "|".join(safe) + "|" if safe else "|"


def _gr_dedupe_mentions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        step = int(item.get("step", 0))
        snippet = str(item.get("snippet", "")).strip()
        key = f"{step}|{snippet}"
        if key in seen:
            continue
        seen.add(key)
        out.append({"step": step, "snippet": snippet})
    return out[:30]


def _gr_dedupe_images(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        step = int(item.get("step", 0))
        url = str(item.get("url", "")).strip()
        reason = str(item.get("reason", "")).strip()
        key = f"{step}|{url}"
        if not url or key in seen:
            continue
        seen.add(key)
        out.append({"step": step, "url": url, "reason": reason})
    return out[:8]


def _gr_dict_changes(previous: dict[str, str], current: dict[str, str]) -> list[str]:
    changes: list[str] = []
    keys = sorted(set(previous.keys()) | set(current.keys()))
    for key in keys:
        old_value = previous.get(key, "")
        new_value = current.get(key, "")
        if old_value == new_value:
            continue
        if old_value and new_value:
            changes.append(
                f"{key}: '{_truncate_words(old_value, 8)}' -> '{_truncate_words(new_value, 8)}'"
            )
        elif new_value:
            changes.append(f"{key}: '{_truncate_words(new_value, 10)}'")
    return changes


def _guided_reading_interactive_script() -> str:
    script_path = Path(__file__).with_name("guided_reading_ui.js")
    try:
        return script_path.read_text(encoding="utf-8")
    except OSError:
        return "(() => {})();"

