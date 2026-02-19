# AI Learning Pipeline Realtime Simulation

## Setup

```bash
pip install -r requirements.txt
```

```bash
copy .env.example .env
```

Set `OPENROUTER_API_KEY` in `.env`.
Set `REPLICATE_API_TOKEN` in `.env` for real image generation.

## Streamlit Web UI

```bash
streamlit run streamlit_app.py
```

## CLI

```bash
python generate_guided_reading.py --input tests/tlq.txt --output-json outputs/guided_reading.json --output-html outputs/guided_reading.html
```

Optional:

```bash
python generate_guided_reading.py --input tests/tlq.txt --aspect-ratio 16:9
python generate_guided_reading.py --input tests/tlq.txt --no-image-generation
python generate_guided_reading.py --input tests/tlq.txt --memory-output-json outputs/story_memory.json
python generate_guided_reading.py --input tests/tlq.txt --memory-input-json outputs/story_memory.json --memory-output-json outputs/story_memory.json
```

Guided reading JSON now includes `initial_memory`, `final_memory`, and per-chunk `updated_memory`.
Generated guided-reading chunks are scene-first:

```json
{
  "chunk_text": "...",
  "scene": {
    "narration": "...",
    "dialogue": [{"character": "...", "line": "..."}],
    "meaning": "...",
    "momentum": "..."
  },
  "updated_memory": {"world": {}, "characters": {}, "scene": {}},
  "should_generate_image": false,
  "image_reason": "none",
  "image_prompt": ""
}
```

`build_guided_reading_html(...)` remains backward-compatible with older chunk JSON that used `one_line_meaning` and `ten_word_recap`.
Guided reading HTML includes modular interaction logic from `guided_reading_ui.js`:
- playback slider + auto-play by step
- character filter (`show only this character`)
- clickable mentions and glossary terms
- side panel with known facts, memory diffs, mention timeline, and related images
