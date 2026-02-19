"""Streamlit realtime console for pipeline + learner simulation."""

from __future__ import annotations

import logging
import os
import time
import traceback
import uuid
from typing import Any

import streamlit as st

from ai_client import (
    AIClientError,
    extract_concepts,
    generate_explanation,
    generate_image_prompt,
    generate_quiz,
    simulate_learner,
)
from chunker import split_into_chunks
from image_generation import generate_image_url
from web_template import build_simulation_report_html


def main() -> None:
    """Render and run the realtime simulation console."""
    logger = _get_logger()
    st.set_page_config(page_title="AI Learning Pipeline Realtime Simulation", layout="wide")
    st.title("AI Learning Pipeline Realtime Simulation")
    topic_text = st.text_area("Topic Input", height=260)

    if "run_flag" not in st.session_state:
        st.session_state.run_flag = False
    if "current_chunk_index" not in st.session_state:
        st.session_state.current_chunk_index = 0
    if "last_run_results" not in st.session_state:
        st.session_state.last_run_results = []
    if "last_source_text" not in st.session_state:
        st.session_state.last_source_text = ""

    if st.button("Run Simulation", type="primary"):
        st.session_state.run_flag = True
        st.session_state.current_chunk_index = 0
        st.session_state.last_run_results = []
        st.session_state.last_source_text = topic_text
        logger.info("Simulation run requested | input_chars=%d", len(topic_text))

    if st.session_state.last_run_results:
        report_html = build_simulation_report_html(
            source_text=st.session_state.last_source_text,
            chunk_results=st.session_state.last_run_results,
        )
        st.download_button(
            "Download Web Template Report (.html)",
            data=report_html,
            file_name="simulation_report.html",
            mime="text/html",
        )

    left_col, right_col = st.columns(2, gap="large")
    left_col.subheader("Pipeline")
    right_col.subheader("Simulated Learner")
    left_slot = left_col.empty()
    right_slot = right_col.empty()
    status_slot = st.empty()
    progress_slot = st.empty()

    if not st.session_state.run_flag:
        _render_pipeline(left_slot, 0, 0, _empty_pipeline_state())
        _render_learner(right_slot, 0, 0, _empty_learner_state())
        return

    if not topic_text.strip():
        st.error("Topic input is empty.")
        logger.warning("Run aborted: empty topic input.")
        st.session_state.run_flag = False
        _render_pipeline(left_slot, 0, 0, _empty_pipeline_state())
        _render_learner(right_slot, 0, 0, _empty_learner_state())
        return

    try:
        chunks = split_into_chunks(topic_text)
    except Exception as exc:
        error_id = _log_exception(
            logger=logger,
            step="split_into_chunks",
            exc=exc,
            chunk_index=None,
            chunk_text=topic_text,
        )
        _show_error(
            title="Chunking failed",
            error_id=error_id,
            exc=exc,
            detail_text="The input could not be chunked. Check logs for traceback.",
        )
        st.session_state.run_flag = False
        _render_pipeline(left_slot, 0, 0, _empty_pipeline_state())
        _render_learner(right_slot, 0, 0, _empty_learner_state())
        return

    if not chunks:
        st.error("No chunks were produced from input text.")
        logger.warning("Run aborted: chunker produced zero chunks.")
        st.session_state.run_flag = False
        _render_pipeline(left_slot, 0, 0, _empty_pipeline_state())
        _render_learner(right_slot, 0, 0, _empty_learner_state())
        return

    logger.info("Simulation started | chunk_count=%d", len(chunks))
    progress = progress_slot.progress(0.0)
    total_chunks = len(chunks)
    collected_results: list[dict[str, Any]] = []

    for idx, chunk in enumerate(chunks):
        st.session_state.current_chunk_index = idx
        status_slot.info(f"Processing chunk {idx + 1}/{total_chunks}")

        pipeline_state = _empty_pipeline_state()
        learner_state = _empty_learner_state()
        pipeline_state["raw_chunk"] = chunk
        _render_pipeline(left_slot, idx, total_chunks, pipeline_state)
        _render_learner(right_slot, idx, total_chunks, learner_state)

        try:
            concepts = extract_concepts(chunk)
            pipeline_state["concepts"] = concepts
        except AIClientError as exc:
            error_id = _log_exception(logger, "extract_concepts", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: extract_concepts failed",
                error_id=error_id,
                exc=exc,
            )
            concepts = {}
            pipeline_state["concepts"] = {"error": str(exc)}
        except Exception as exc:
            error_id = _log_exception(logger, "extract_concepts", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: extract_concepts crashed",
                error_id=error_id,
                exc=exc,
            )
            concepts = {}
            pipeline_state["concepts"] = {"error": f"Unexpected error ({error_id})"}
        _render_pipeline(left_slot, idx, total_chunks, pipeline_state)

        try:
            explanation = generate_explanation(chunk, concepts)
            pipeline_state["explanation"] = explanation
        except AIClientError as exc:
            error_id = _log_exception(logger, "generate_explanation", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: generate_explanation failed",
                error_id=error_id,
                exc=exc,
            )
            pipeline_state["explanation"] = f"ERROR: {exc}"
        except Exception as exc:
            error_id = _log_exception(logger, "generate_explanation", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: generate_explanation crashed",
                error_id=error_id,
                exc=exc,
            )
            pipeline_state["explanation"] = f"ERROR: Unexpected error ({error_id})"
        _render_pipeline(left_slot, idx, total_chunks, pipeline_state)

        quiz_question = ""
        try:
            quiz_question, quiz_answer = generate_quiz(chunk, concepts)
            pipeline_state["quiz_question"] = quiz_question
            pipeline_state["quiz_answer"] = quiz_answer
        except AIClientError as exc:
            error_id = _log_exception(logger, "generate_quiz", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: generate_quiz failed",
                error_id=error_id,
                exc=exc,
            )
            pipeline_state["quiz_question"] = f"ERROR: {exc}"
            pipeline_state["quiz_answer"] = "Unavailable"
        except Exception as exc:
            error_id = _log_exception(logger, "generate_quiz", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: generate_quiz crashed",
                error_id=error_id,
                exc=exc,
            )
            pipeline_state["quiz_question"] = f"ERROR: Unexpected error ({error_id})"
            pipeline_state["quiz_answer"] = "Unavailable"
        _render_pipeline(left_slot, idx, total_chunks, pipeline_state)

        try:
            image_prompt = generate_image_prompt(chunk, concepts)
            pipeline_state["image_prompt"] = image_prompt
            pipeline_state["image_url"] = generate_image_url(image_prompt)
        except AIClientError as exc:
            error_id = _log_exception(logger, "generate_image_prompt", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: generate_image_prompt failed",
                error_id=error_id,
                exc=exc,
            )
            pipeline_state["image_prompt"] = f"ERROR: {exc}"
            pipeline_state["image_url"] = ""
        except Exception as exc:
            error_id = _log_exception(logger, "generate_image_prompt", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: generate_image_prompt crashed",
                error_id=error_id,
                exc=exc,
            )
            pipeline_state["image_prompt"] = f"ERROR: Unexpected error ({error_id})"
            pipeline_state["image_url"] = ""
        _render_pipeline(left_slot, idx, total_chunks, pipeline_state)

        try:
            learner_state = simulate_learner(chunk, quiz_question)
        except AIClientError as exc:
            error_id = _log_exception(logger, "simulate_learner", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: simulate_learner failed",
                error_id=error_id,
                exc=exc,
            )
            learner_state = {
                "paraphrase": f"ERROR: {exc}",
                "key_points": [],
                "confusions": [str(exc)],
                "quiz_attempt": "Unavailable",
                "confidence": 0,
            }
        except Exception as exc:
            error_id = _log_exception(logger, "simulate_learner", exc, idx, chunk)
            _show_error(
                title=f"Chunk {idx + 1}: simulate_learner crashed",
                error_id=error_id,
                exc=exc,
            )
            learner_state = {
                "paraphrase": f"ERROR: Unexpected error ({error_id})",
                "key_points": [],
                "confusions": [str(exc)],
                "quiz_attempt": "Unavailable",
                "confidence": 0,
            }
        _render_learner(right_slot, idx, total_chunks, learner_state)

        collected_results.append(
            {
                "chunk_index": idx,
                "raw_chunk": chunk,
                "concepts": pipeline_state.get("concepts", {}),
                "explanation": pipeline_state.get("explanation", ""),
                "quiz_question": pipeline_state.get("quiz_question", ""),
                "quiz_answer": pipeline_state.get("quiz_answer", ""),
                "image_prompt": pipeline_state.get("image_prompt", ""),
                "image_url": pipeline_state.get("image_url", ""),
                "learner": learner_state,
            }
        )

        progress.progress((idx + 1) / total_chunks)
        time.sleep(0.7)
        logger.info("Chunk completed | index=%d/%d", idx + 1, total_chunks)

    status_slot.success("Simulation complete.")
    logger.info("Simulation complete.")
    st.session_state.last_run_results = collected_results
    st.session_state.last_source_text = topic_text
    st.session_state.run_flag = False


def _get_logger() -> logging.Logger:
    """Configure and return app logger."""
    logger = logging.getLogger("simulation.streamlit_app")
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
    chunk_index: int | None,
    chunk_text: str,
) -> str:
    """Log exception with traceback and return short error ID for UI correlation."""
    error_id = uuid.uuid4().hex[:8]
    logger.error(
        "ErrorID=%s | step=%s | chunk_index=%s | chunk_preview=%s",
        error_id,
        step,
        chunk_index if chunk_index is not None else "n/a",
        _preview(chunk_text),
    )
    logger.error("ErrorID=%s | exception=%s: %s", error_id, type(exc).__name__, str(exc))
    logger.error("ErrorID=%s | traceback:\n%s", error_id, traceback.format_exc())
    return error_id


def _show_error(
    title: str,
    error_id: str,
    exc: Exception,
    detail_text: str | None = None,
) -> None:
    """Show concise UI error plus expandable details."""
    st.error(f"{title} (Error ID: {error_id})")
    with st.expander(f"Error details: {error_id}"):
        if detail_text:
            st.write(detail_text)
        st.code(f"{type(exc).__name__}: {exc}", language="text")


def _preview(text: str, max_chars: int = 180) -> str:
    value = " ".join((text or "").split())
    if len(value) <= max_chars:
        return value
    return value[:max_chars] + "...<truncated>"


def _render_pipeline(slot: Any, idx: int, total: int, state: dict[str, Any]) -> None:
    with slot.container():
        header = "Waiting for run..."
        if total > 0:
            header = f"Chunk {idx + 1}/{total}"
        st.markdown(f"**{header}**")
        st.markdown("Raw chunk text")
        st.code(state.get("raw_chunk", ""), language="text")

        st.markdown("Extracted concept JSON")
        st.json(state.get("concepts", {}))

        st.markdown("One-sentence explanation")
        st.write(state.get("explanation", ""))

        st.markdown("Quiz question + answer key")
        st.write(f"Q: {state.get('quiz_question', '')}")
        st.write(f"A: {state.get('quiz_answer', '')}")

        st.markdown("Image prompt text")
        st.write(state.get("image_prompt", ""))

        st.markdown("Generated image")
        image_url = state.get("image_url", "")
        if image_url:
            st.image(image_url, use_container_width=True)
        else:
            st.write("No image.")


def _render_learner(slot: Any, idx: int, total: int, state: dict[str, Any]) -> None:
    with slot.container():
        header = "Waiting for run..."
        if total > 0:
            header = f"Chunk {idx + 1}/{total}"
        st.markdown(f"**{header}**")

        st.markdown("Paraphrase (<=2 sentences)")
        st.write(state.get("paraphrase", ""))

        st.markdown("Key points")
        key_points = state.get("key_points", [])
        if key_points:
            for item in key_points:
                st.write(f"- {item}")
        else:
            st.write("-")

        st.markdown("Confusions / uncertainties")
        confusions = state.get("confusions", [])
        if confusions:
            for item in confusions:
                st.write(f"- {item}")
        else:
            st.write("-")

        st.markdown("Quiz answer attempt")
        st.write(state.get("quiz_attempt", ""))

        st.markdown("Confidence score (0-100)")
        confidence = int(state.get("confidence", 0))
        st.progress(max(0, min(100, confidence)) / 100.0)
        st.write(confidence)


def _empty_pipeline_state() -> dict[str, Any]:
    return {
        "raw_chunk": "",
        "concepts": {},
        "explanation": "",
        "quiz_question": "",
        "quiz_answer": "",
        "image_prompt": "",
        "image_url": "",
    }


def _empty_learner_state() -> dict[str, Any]:
    return {
        "paraphrase": "",
        "key_points": [],
        "confusions": [],
        "quiz_attempt": "",
        "confidence": 0,
    }


if __name__ == "__main__":
    main()
