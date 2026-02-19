"""Tests for guided reading story memory helpers."""

from __future__ import annotations

import unittest

import generate_guided_reading as guided


class GuidedReadingMemoryTests(unittest.TestCase):
    def test_normalize_story_memory_keeps_canonical_shape(self) -> None:
        normalized = guided._normalize_story_memory(
            {
                "world": {"genre": "science fiction"},
                "characters": ["invalid"],
                "scene": {"location": "bridge"},
                "extra": {"ignored": True},
            }
        )
        self.assertEqual(
            normalized,
            {
                "world": {"genre": "science fiction"},
                "characters": {},
                "scene": {"location": "bridge"},
            },
        )

    def test_merge_story_memory_preserves_existing_fields(self) -> None:
        previous = {
            "world": {"era": "far future", "tone": "somber"},
            "characters": {
                "Jerrodd": {"role": "father", "emotion": "tense"},
            },
            "scene": {"location": "ship cabin"},
        }
        proposed = {
            "world": {"tone": "calm"},
            "characters": {"Jerrodd": {"emotion": "relieved"}},
            "scene": {"event": "arrival"},
        }

        merged = guided._merge_story_memory(previous, proposed)

        self.assertEqual(merged["world"]["era"], "far future")
        self.assertEqual(merged["world"]["tone"], "calm")
        self.assertEqual(merged["characters"]["Jerrodd"]["role"], "father")
        self.assertEqual(merged["characters"]["Jerrodd"]["emotion"], "relieved")
        self.assertEqual(merged["scene"]["location"], "ship cabin")
        self.assertEqual(merged["scene"]["event"], "arrival")

    def test_normalize_chunk_payload_forces_image_none_when_disabled(self) -> None:
        current_memory = {
            "world": {"genre": "science fiction"},
            "characters": {"Jerrodine": {"emotion": "anxious"}},
            "scene": {"location": "transport ship"},
        }
        raw_payload = {
            "one_line_meaning": "A family travels between stars.",
            "ten_word_recap": "Previous context",
            "updated_memory": {"scene": {"event": "arrival orbit"}},
            "should_generate_image": False,
            "image_reason": "scene_change",
            "image_prompt": "This should be removed",
        }

        normalized, merged_memory = guided._normalize_chunk_payload(
            chunk_text="Sample chunk text",
            raw_payload=raw_payload,
            prior_context="Earlier chunk",
            first_chunk=False,
            current_story_memory=current_memory,
        )

        self.assertFalse(normalized["should_generate_image"])
        self.assertEqual(normalized["image_reason"], "none")
        self.assertEqual(normalized["image_prompt"], "")
        self.assertEqual(merged_memory["scene"]["location"], "transport ship")
        self.assertEqual(merged_memory["scene"]["event"], "arrival orbit")
        self.assertEqual(normalized["updated_memory"], merged_memory)
        self.assertIn("scene", normalized)
        self.assertEqual(
            normalized["scene"]["meaning"],
            "A family travels between stars.",
        )
        self.assertEqual(normalized["scene"]["momentum"], "Previous context")
        self.assertNotIn("one_line_meaning", normalized)
        self.assertNotIn("ten_word_recap", normalized)

    def test_normalize_chunk_payload_repairs_malformed_scene(self) -> None:
        normalized, _ = guided._normalize_chunk_payload(
            chunk_text="The room trembles and a light flickers over the console.",
            raw_payload={
                "scene": {
                    "narration": "",
                    "dialogue": [
                        {"character": "Adell", "line": "Did you hear that?"},
                        "invalid",
                        {"character": "", "line": "missing speaker"},
                    ],
                    "meaning": "",
                    "momentum": "",
                },
                "updated_memory": {},
                "should_generate_image": False,
                "image_reason": "none",
                "image_prompt": "",
            },
            prior_context="A quiet pause settles before the next choice.",
            first_chunk=False,
            current_story_memory={"world": {}, "characters": {}, "scene": {}},
        )

        self.assertTrue(normalized["scene"]["narration"])
        self.assertEqual(
            normalized["scene"]["dialogue"],
            [{"character": "Adell", "line": "Did you hear that?"}],
        )
        self.assertTrue(normalized["scene"]["meaning"])
        self.assertTrue(normalized["scene"]["momentum"])

    def test_prior_context_prefers_scene_momentum_then_meaning(self) -> None:
        first = {"scene": {"momentum": "A new question rises."}, "chunk_text": "fallback"}
        second = {"scene": {"meaning": "A tense silence fills the room."}, "chunk_text": "fallback"}

        self.assertEqual(guided._prior_context(first), "A new question rises.")
        self.assertEqual(guided._prior_context(second), "A tense silence fills the room.")

    def test_missing_memory_file_raises(self) -> None:
        with self.assertRaises(ValueError):
            guided._load_initial_story_memory("tests/does_not_exist_memory.json")


if __name__ == "__main__":
    unittest.main()
