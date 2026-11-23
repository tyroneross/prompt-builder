#!/usr/bin/env python3
"""Keep model names in one dated place.

Stdlib only. Run: python3 scripts/test_current_models.py

The skill describes tiers by capability. Specific model names and versions go only in
skills/prompt-builder/references/current-models.md, which carries an "as of" date, so a
model refresh touches one file. These tests fail when a model name leaks into any other
skill file, example, command, or eval description, or when the dated file loses its date.

URLs and dated bracketed citations are ignored: citing a vendor doc page whose path
names a model, or a paper by its authors, is fine.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "prompt-builder"
DATED_FILE = SKILL_DIR / "references" / "current-models.md"

# Model family names and versioned IDs. Vendor names (Claude, Anthropic, OpenAI, Google)
# are allowed everywhere; product names that are not models (llama.cpp) are not matched.
MODEL_PATTERN = re.compile(
    r"\b(opus|sonnet|haiku|fable|mythos|gemini[- ]\d|gemini (ultra|pro|flash|nano)"
    r"|gpt-?\d|o[134](-mini)?\b|deepseek|qwen|mistral|grok)",
    re.IGNORECASE,
)
URL_PATTERN = re.compile(r"https?://\S+")
# Bracketed research citations such as "[Qwen/Hendrycks 2025]" name authors, not tiers.
CITATION_PATTERN = re.compile(r"\[[^\]]*\b(19|20)\d{2}\]")


def scanned_files() -> list[Path]:
    files = [p for p in SKILL_DIR.rglob("*.md") if p != DATED_FILE]
    files += sorted((ROOT / "commands").glob("*.md"))
    files.append(ROOT / "evals" / "evals.json")
    return files


def leaks(path: Path) -> list[str]:
    found = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = CITATION_PATTERN.sub("", URL_PATTERN.sub("", line))
        # evals.json may name a model as a caller INPUT (target_model); that exercises the
        # dated file. Only descriptions and assertions must stay model-free.
        if path.name == "evals.json" and '"target_model"' in text:
            continue
        m = MODEL_PATTERN.search(text)
        if m:
            found.append(f"{path.relative_to(ROOT)}:{lineno}: {m.group(0)!r}")
    return found


class ModelNamesLiveInOneFile(unittest.TestCase):
    def test_no_model_names_outside_dated_file(self):
        found = [hit for f in scanned_files() for hit in leaks(f)]
        self.assertEqual(
            found,
            [],
            "Model names belong only in references/current-models.md:\n" + "\n".join(found),
        )

    def test_pattern_catches_a_planted_name(self):
        # Gate self-check: the scanner must flag a known-bad line.
        self.assertTrue(MODEL_PATTERN.search("T1: Frontier (Opus, GPT-4o+, Gemini Ultra)"))
        self.assertTrue(MODEL_PATTERN.search("target_model: claude-haiku-3.5"))
        self.assertIsNone(MODEL_PATTERN.search(URL_PATTERN.sub("", "see https://x.dev/prompting-claude-haiku-5-5 ok")))
        self.assertIsNone(MODEL_PATTERN.search("GBNF (llama.cpp), Outlines, XGrammar"))
        self.assertIsNone(MODEL_PATTERN.search(CITATION_PATTERN.sub("", "4 steps for 72B models [Qwen/Hendrycks 2025].")))


class DatedFileIsDated(unittest.TestCase):
    def test_heading_has_as_of_date(self):
        first = DATED_FILE.read_text(encoding="utf-8").splitlines()[0]
        self.assertRegex(first, r"\(as of \d{4}-\d{2}-\d{2}\)")

    def test_skill_routes_to_dated_file(self):
        self.assertIn("references/current-models.md", (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
