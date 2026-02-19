"""Tests for guided reading interactive HTML rendering."""

from __future__ import annotations

import unittest

from web_template import build_guided_reading_html


class GuidedReadingInteractiveTemplateTests(unittest.TestCase):
    def test_guided_reading_html_includes_interactive_controls_and_panels(self) -> None:
        chunks = [
            {
                "chunk_text": "Alexander Adell and Bertram Lupov checked Multivac.",
                "scene": {
                    "narration": "A low hum moves through the chamber as they study Multivac.",
                    "dialogue": [
                        {"character": "Alexander Adell", "line": "It still feels alive down here."},
                        {"character": "Bertram Lupov", "line": "It listens before it answers."},
                    ],
                    "meaning": "They feel small and steady beside the machine.",
                    "momentum": "The next question begins to press between them.",
                },
                "updated_memory": {
                    "world": {},
                    "characters": {
                        "Alexander Adell": {"role": "attendant"},
                        "Bertram Lupov": {"role": "attendant"},
                    },
                    "scene": {},
                },
                "should_generate_image": True,
                "image_reason": "scene_change",
                "image_prompt": "Control room with Multivac attendants",
                "image_url": "https://example.com/scene.png",
            }
        ]

        html_doc = build_guided_reading_html(source_text="sample", chunks=chunks)

        self.assertIn('id="interactive-data"', html_doc)
        self.assertIn('id="playback-step"', html_doc)
        self.assertIn('id="playback-toggle"', html_doc)
        self.assertIn("data-filter-character='Alexander Adell'", html_doc)
        self.assertIn('id="char-diff"', html_doc)
        self.assertIn('id="character-panel"', html_doc)
        self.assertIn("class='mention'", html_doc)
        self.assertIn(".glossary-term", html_doc)
        self.assertIn("data-jump-step", html_doc)
        self.assertIn("data-character='Alexander Adell'", html_doc)
        self.assertIn("The next question begins to press between them.", html_doc)
        self.assertIn("No spoken lines in this moment.", build_guided_reading_html("sample", [dict(chunks[0], scene={"narration": "Quiet room.", "dialogue": [], "meaning": "Stillness.", "momentum": "Something shifts."})]))
        self.assertIn("Character Atlas", html_doc)
        self.assertIn("Story Glossary", html_doc)

    def test_guided_reading_html_handles_missing_character_memory(self) -> None:
        chunks = [
            {
                "chunk_text": "The room is quiet.",
                "scene": {
                    "narration": "The room is quiet.",
                    "dialogue": [],
                    "meaning": "The scene stays calm.",
                    "momentum": "A soft turn waits in the dark.",
                },
                "updated_memory": {"world": {}, "characters": {}, "scene": {}},
                "should_generate_image": False,
                "image_reason": "none",
                "image_prompt": "",
                "image_url": "",
            }
        ]

        html_doc = build_guided_reading_html(source_text="sample", chunks=chunks)
        self.assertIn("No character memory captured yet.", html_doc)
        self.assertIn("No glossary terms captured yet.", html_doc)

    def test_guided_reading_html_accepts_legacy_chunk_fields(self) -> None:
        chunks = [
            {
                "chunk_text": "A hallway breathes with warm light.",
                "one_line_meaning": "A gentle calm settles over the hall.",
                "ten_word_recap": "A door opens toward the next room.",
                "updated_memory": {"world": {}, "characters": {}, "scene": {}},
                "should_generate_image": False,
                "image_reason": "none",
                "image_prompt": "",
                "image_url": "",
            }
        ]

        html_doc = build_guided_reading_html(source_text="sample", chunks=chunks)
        self.assertIn("A hallway breathes with warm light.", html_doc)
        self.assertIn("A gentle calm settles over the hall.", html_doc)
        self.assertIn("A door opens toward the next room.", html_doc)


if __name__ == "__main__":
    unittest.main()
