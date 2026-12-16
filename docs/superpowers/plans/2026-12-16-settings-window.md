# Settings window, i18n and themes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a fifth tab (gear) to the dashboard with a sync-on-start toggle, a force-sync action, five UI languages and five color themes, and persist those settings between runs.

**Architecture:** Theme and language live in `DashboardState`. Four new pure modules hold the data and the drawing: `settings.py` (model, load, atomic save), `ui/theme.py` (five palettes), `ui/i18n.py` + `ui/locales/` (catalogs and lookup) and `ui/settings_view.py` (the settings window). `ui/views.py` reads every color from `state.theme` and every text from `state.tr()`. `app.py` starts scans on demand and saves the settings; `cli.py` loads them and applies one-run overrides.

**Tech Stack:** Python 3.9+ standard library only at runtime (`ctypes` + the console's `libSDL2`); `unittest`; Pillow on the development PC only, to regenerate the embedded bitmap font.

**Spec:** `docs/superpowers/specs/2026-12-16-settings-window-design.md` (approved). Read it before starting.

## Global Constraints

- Standard library only at runtime. No `pip`, `apt` or `opkg`; no new runtime dependency.
- Python 3.9 is the floor on the console: every module keeps `from __future__ import annotations`; no `match`, no `X | Y` outside annotations, no `dict | dict`, nothing evaluated at runtime that 3.9 cannot parse.
- The ROM library is read-only: nothing under `/userdata/roms` is created, modified or deleted. `es_systems.cfg` is not edited. The app writes only `cache.json` and `settings.json` in its own folder.
- Nothing is installed on, or run on, the console by this plan. The console checks stay with the user (spec section 10).
- Code, identifiers, comments, docstrings, log messages and error messages are in English. User-facing text lives in the catalogs under `roms_dashboard/ui/locales/`.
- Not translated (stay literal): `ROM`, `//`, `DECK`, the `RG40XX-H` chip, `TOP 5`, `—`, the word ROMs, system display names, extension names, theme names, language names, keycaps (`L1/R1`, `Up/Down`, `Left/Right`, `Start/Select`, `A`, `B`) and the `--scan-only` output.
- Numbers follow the language: `en` → `15,295` / `91.8 GB`; `es`, `it`, `de` → `15.295` / `91,8 GB`; `fr` → `15 295` (U+202F) / `91,8 GB`. `--scan-only` prints English.
- Measured values: the raw Anbernic button ids and the SDL event constants are not changed, except the two keyboard keycodes the spec corrects (`SDLK_UP`, `SDLK_DOWN`). `tests/test_sdl.py` is updated with them.
- The console name stays hardcoded as `RG40XX-H` (out of scope by the user's decision).
- Tests: `python3 -m unittest discover -s tests -t .` from `/home/user/Projects/roms-dashboard` must pass at every wave gate.
- Git: **tasks never run `git`.** The orchestrator commits at each wave gate (see *Execution model*).

## Execution model

The work is split into 15 tasks grouped in 8 waves. Tasks of the same wave are independent and run **in parallel**, each in its own `worker` subagent (model `minimax/MiniMax-M4`). The orchestrator only dispatches, reviews and commits.

Rules for every task:

1. A task touches **only** the files listed in its **Files** block. Another agent may be editing other files of the same working tree at the same time.
2. During its steps a task runs **only its own test files** (named in the steps). The full suite is the orchestrator's job at the gate.
3. A task never stages or commits. It ends by reporting: files changed, exact test commands run with their results, and anything it could not do.
4. If a check fails because of a file the task does not own, the task stops and reports it; it does not fix it.
5. A task that finishes with a failing check of its own files does not hand off; it fixes it first.

Worker brief (the orchestrator copies this, with N and the wave filled in):

```text
You are implementing Task N of docs/superpowers/plans/2026-12-16-settings-window.md
in /home/user/Projects/roms-dashboard (wave W).

Read the plan's "Global Constraints", "Execution model" and "Task N" sections, then
implement Task N exactly as written.

Rules:
- Touch only the files listed in Task N's Files block.
- Run only the test files named in Task N's steps. Other agents are working in the
  same working tree in parallel; if a failure comes from a file you do not own,
  wait a minute, run it once more, and report it instead of fixing it.
- Never run git (no add, no commit, no stash, no checkout).
- Code, comments, docstrings and log messages in English.
- Follow the steps in order (test first, then implementation). Stop at the first
  check that fails and report it.

Report back: the files you changed, every test command you ran with its result,
and anything you could not do or are unsure about.
```

### Execution notes

This plan was executed on 2026-12-16 on `main`, with one commit per task.
Implementers never ran git; the orchestrator ran the full suite and committed at each wave gate.
The notes marked *Execution note* inside the tasks record where the implementation deviates from the text of this plan, and why.
The plan text itself is left as written: its steps, code blocks and tests are not rewritten.
The notes for Tasks 12–15 are added at the end of the execution.
A final fix round, after the whole-branch review, added the notes on Tasks 9, 10 and 12 that record the caption geometry, the two shortened labels and the two layout budgets.

### Waves

| Wave | Tasks (parallel) | Needs |
|---|---|---|
| 1 | T1 Font, T2 Settings model, T3 Input map | — |
| 2 | T4 Theme, T5 i18n core + English + number format | T1, T2 |
| 3 | T6 State, T7 Spanish, T8 French, T9 Italian, T10 German | T2, T4, T5 |
| 4 | T11 Theme pass in views | T4, T6 |
| 5 | T12 i18n pass in views | T5, T6, T7–T11 |
| 6 | T13 Settings window | T6, T11, T12 |
| 7 | T14 App and CLI | T6, T11, T13 |
| 8 | T15 Documentation and final verification | all |

T11, T12 and T13 each rewrite large parts of `views.py`, so they run one after another even though each is a single task.

### Wave gate (the orchestrator, after every wave)

1. Run the full suite from `/home/user/Projects/roms-dashboard`:

   ```bash
   python3 -m unittest discover -s tests -t .
   ```

   Every test must pass. If one fails, find the task that owns the file, fix it or dispatch that task again, and do not start the next wave.
2. Review the wave's diff (`git diff --stat`, then the diff of each task's files) against the steps of each task.
3. Commit each task separately, in task order, staging only that task's files:

   ```bash
   git add <files of the task>
   git commit -m "<message>"
   ```

   | Task | Commit message |
   |---|---|
   | T1 | `Regenerate the embedded font with the glyphs of the five languages` |
   | T2 | `Add the settings model and its atomic persistence` |
   | T3 | `Bind the view, accept and back actions and fix the arrow keycodes` |
   | T4 | `Add the five color themes with contrast checks` |
   | T5 | `Add the i18n catalog, English strings and per-language number format` |
   | T6 | `Add the settings tab and its rows to the dashboard state` |
   | T7 | `Add the Spanish catalog` |
   | T8 | `Add the French catalog` |
   | T9 | `Add the Italian catalog` |
   | T10 | `Add the German catalog` |
   | T11 | `Draw the views with the selected theme` |
   | T12 | `Translate every view through the catalog` |
   | T13 | `Add the settings window with the gear tab` |
   | T14 | `Wire settings persistence, force sync and the new CLI options` |
   | T15 | `Document the settings window, languages and themes` |

   `AGENTS.md` is ignored by `.gitignore` and untracked, so T15 stages only `README.md` and `.gitignore`; its `AGENTS.md` edits stay in the working tree.

4. Report to the human: the wave, the tasks finished and the number of tests passing.

## File map

| File | Change | Responsibility | Task |
|---|---|---|---|
| `tools/gen_font.py` | modify | character set; store only glyphs the TTF has | T1 |
| `roms_dashboard/ui/font_data.py` | regenerate | embedded font (do not hand-edit) | T1 |
| `tests/test_font.py` | create | glyph coverage of the five sizes | T1 |
| `roms_dashboard/settings.py` | create | `Settings`, languages, theme names, load, atomic save | T2 |
| `tests/test_settings.py` | create | defaults, round trip, invalid values, atomic write | T2 |
| `roms_dashboard/ui/input_map.py` | modify | new actions, corrected keycodes | T3 |
| `tests/test_sdl.py` | modify | mappings of every profile, real keycodes | T3 |
| `roms_dashboard/ui/theme.py` | create | `Theme`, five palettes, `get_theme`, `mix` | T4 |
| `tests/test_theme.py` | create | completeness, current values, contrast | T4 |
| `roms_dashboard/ui/i18n.py` | create | catalog loading, `tr()`, language names | T5 |
| `roms_dashboard/ui/locales/__init__.py`, `en.py` | create | English catalog (71 keys) | T5 |
| `roms_dashboard/ui/format.py` | modify | per-language number and size format | T5 |
| `tests/test_i18n.py` | create | catalog parity, glyphs, layout budgets | T5 |
| `tests/test_ui.py` | modify | FormatTests (T5), StateTests (T6) | T5, T6 |
| `roms_dashboard/ui/state.py` | modify | tabs, settings, settings rows, routing | T6 |
| `tests/test_state_settings.py` | create | settings behavior in the state | T6 |
| `roms_dashboard/ui/locales/es.py`, `fr.py`, `it.py`, `de.py` | create | catalogs | T7–T10 |
| `tests/test_locale_es.py`, `_fr.py`, `_it.py`, `_de.py` | create | one catalog against English | T7–T10 |
| `roms_dashboard/ui/views.py` | modify | tab titles (T6), theme (T11), i18n (T12), settings tab (T13) | T6, T11, T12, T13 |
| `tests/test_views.py` | modify | theme, language and settings rendering | T11, T12, T13 |
| `tests/test_app.py` | modify | canvas background (T11), settings and force sync (T14) | T11, T14 |
| `roms_dashboard/cli.py` | modify | canvas background (T11), options and settings (T14) | T11, T14 |
| `roms_dashboard/ui/settings_view.py` | create | the settings window | T13 |
| `tests/test_settings_view.py` | create | rendering of the window in every theme and language | T13 |
| `roms_dashboard/app.py` | modify | scan factory, force sync, saving | T14 |
| `tests/test_cli.py` | modify | new options, five previews | T14 |
| `README.md`, `AGENTS.md`, `.gitignore` | modify | documentation | T15 |

## Decisions this plan takes where the spec is open

1. **`row_text` is a 19th base color.** Three list renderers use the literal `(198, 216, 242)` for unselected rows, which is not in the spec's table. Cyberpunk keeps that exact value; the other four use `mix(bg, text, 0.86)` computed by hand: Matrix `(172, 220, 184)`, Amber CRT `(220, 185, 120)`, Synthwave `(217, 203, 223)`, Game Boy `(194, 210, 153)`.
2. **Left / right on the Sync on start row** set it OFF / ON. The spec defines them for choice rows (cycle) and Force sync (nothing).
3. **The catalog has 71 keys.** It adds `tab.settings` so that `tab_title()` is total for the five tabs, and replaces the ` · not configured` suffix with two placeholder messages (`systems.name`, `systems.name_unconfigured`), as the spec asks ("placeholders instead of concatenation").
4. **`--theme` and `--lang` are never written.** The state remembers which fields changed inside the window and writes only those on top of the values loaded from the file.
5. **Import cycle.** `views.py` imports `settings_view.py` at module level; `settings_view.py` imports `views` inside `render_settings()`.
6. **Parallel safety.** Tasks do not run git, because concurrent commits in one working tree can pick up each other's staged files.

## Spec coverage

| Spec requirement | Task |
|---|---|
| Settings file: defaults, invalid values, atomic write (4.1) | T2 |
| Five themes, current Cyberpunk values, contrast thresholds (5) | T4 |
| Catalogs, fallback, per-language numbers, font glyphs, layout budgets (6) | T1, T5, T7–T10 |
| Fifth tab, gear, four rows, footer hints, status line (7.1) | T13 |
| L1/R1, D-pad, A, B, keycodes (7.2) | T3, T6 |
| Behavior of each row, clamping, force sync (7.3) | T6, T14 |
| Saving on leaving the tab and on exit, overrides, `--no-settings` (7.4) | T6, T14 |
| Errors: bad file, unknown value, write failure (8) | T2, T6, T14 |
| "No write when nothing changed" (9) | T6 (state), T14 (app) |
| Documentation (11) | T15 |
| Console verification (10) | T15 (documented), the user (performed) |
| Risks and pre-existing defects: arrow keycodes, first A/B binding, long translations, font size, installer, `--scan-only` format (12) | T1, T3, T5, T7–T10, T15 |

---

## Wave 1

### Task 1: Embedded font with the glyphs of the five languages

**Files:**
- Create: `tests/test_font.py`
- Modify: `tools/gen_font.py` (the `CHARS` line and `build_style`)
- Modify (regenerated, never hand-edited): `roms_dashboard/ui/font_data.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `roms_dashboard/ui/font_data.py` holding, in each of the five sizes (`small`, `normal`, `bold`, `title`, `huge`), every glyph of ASCII 32–126, U+00A0–U+017F, `€…—–™≤≥` and U+202F. `roms_dashboard.ui.font.get_font(name).glyphs` maps each of those characters to a real glyph; the advances stay 7 / 8 / 8 / 11 / 20 px.

- [ ] **Step 1: Write the failing test**

Create `tests/test_font.py`:

```python
import unittest

from roms_dashboard.ui.font import get_font

SIZES = ("small", "normal", "bold", "title", "huge")

# Characters the five languages need on top of ASCII.
SAMPLE = (
    "ÀÂÄÇÈÉÊËÌÍÎÏÑÒÓÔÖÙÚÛÜß"
    "àáâäçèéêëìíîïñòóôöùúûüÿ"
    "œŒĀāſ"
)


class FontGlyphTests(unittest.TestCase):
    def test_every_size_has_the_glyphs_of_the_five_languages(self):
        for size in SIZES:
            font = get_font(size)
            for ch in SAMPLE:
                self.assertIn(ch, font.glyphs, f"{size}: {ch!r}")

    def test_spaces_and_punctuation_used_by_the_ui(self):
        for size in SIZES:
            font = get_font(size)
            for ch in "\u00a0\u202f…—–·€≤≥":
                self.assertIn(ch, font.glyphs, f"{size}: {ch!r}")

    def test_ascii_is_complete(self):
        for size in SIZES:
            font = get_font(size)
            for code in range(32, 127):
                self.assertIn(chr(code), font.glyphs, f"{size}: {code}")

    def test_unknown_character_falls_back_to_question_mark(self):
        font = get_font("normal")
        self.assertIs(font.glyph("中"), font.glyph("?"))

    def test_monospace_advances(self):
        self.assertEqual(get_font("small").glyph("a").advance, 7)
        self.assertEqual(get_font("normal").glyph("a").advance, 8)
        self.assertEqual(get_font("bold").glyph("a").advance, 8)
        self.assertEqual(get_font("title").glyph("a").advance, 11)
        self.assertEqual(get_font("huge").glyph("a").advance, 20)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_font -v`

Expected: FAIL, for example `AssertionError: 'À' not found in {...} : small: 'À'` (the font has 131 glyphs and none of the accented letters above is among them).

- [ ] **Step 3: Change the character set and skip glyphs the TTF lacks**

In `tools/gen_font.py`, replace the `CHARS` line (line 21) with:

```python
# ASCII, Latin-1 Supplement and Latin Extended-A (what the five languages
# need), the punctuation the UI draws, and the narrow no-break space used as
# the French thousands separator.
CHARS = (
    "".join(chr(c) for c in range(32, 127))
    + "".join(chr(c) for c in range(0xA0, 0x180))
    + "€…—–™≤≥\u202f"
)
```

Add this helper above `build_style`:

```python
def _signature(font: ImageFont.FreeTypeFont, ch: str) -> tuple:
    """Size and pixels of one rendered character."""
    mask = font.getmask(ch)
    return mask.size, bytes(mask)
```

and make the beginning of `build_style` skip the characters the font does not have:

```python
def build_style(path: str, px: int) -> dict:
    font = ImageFont.truetype(path, px)
    ascent, descent = font.getmetrics()
    height = ascent + descent + 2
    # A private-use character is never in the font: what it renders is the
    # ".notdef" box, which is also what a missing glyph renders as.
    notdef = _signature(font, "\ue000")
    glyphs: dict[str, list] = {}
    for ch in CHARS:
        if _signature(font, ch) == notdef:
            continue  # the TTF has no glyph for this character
        advance = max(1, int(round(font.getlength(ch))))
        # ... the rest of the loop body and the return stay as they are
```

- [ ] **Step 4: Regenerate the font**

Run: `python3 tools/gen_font.py`

Expected: a line like `wrote /home/user/Projects/roms-dashboard/roms_dashboard/ui/font_data.py (160000 bytes)`. The file grows from 64,982 bytes to between 140,000 and 190,000 bytes. Do not edit the generated file by hand.

- [ ] **Step 5: Run the tests**

Run: `python3 -m unittest tests.test_font tests.test_ui tests.test_views -v`

Expected: all tests pass (the font test, the canvas/format/state tests and the rendering tests).

- [ ] **Step 6: Hand off**

Report the files changed (`tools/gen_font.py`, `roms_dashboard/ui/font_data.py`, `tests/test_font.py`), the size printed by the generator and the test results. Do not run git.

---

### Task 2: Settings model and persistence

> **Execution note (2026-12-16).** The inlined atomic-write block of Step 3 (line 557) and the patch target `"roms_dashboard.settings.os.replace"` of Step 1 (line 458) are not what was implemented: by the human's decision the block was extracted into a shared helper `roms_dashboard/atomic.py` (`atomic_write_text(path, text, prefix)`), used by both `model.save_snapshot` and `settings.save_settings`, and the atomicity test patches `roms_dashboard.atomic.os.replace` (commit 4ae566c).
> `load_settings` also catches `RecursionError`, because this task's Interfaces line says it never raises; a nested-JSON case was added to `test_broken_file_yields_defaults`.

**Files:**
- Create: `roms_dashboard/settings.py`
- Create: `tests/test_settings.py`

**Interfaces:**
- Consumes: nothing.
- Produces, in `roms_dashboard.settings`:
  - `SETTINGS_VERSION = 1`
  - `LANGUAGES = ("en", "es", "fr", "it", "de")`, `DEFAULT_LANGUAGE = "en"`
  - `THEME_NAMES = ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy")`, `DEFAULT_THEME = "cyberpunk"`
  - `@dataclass class Settings` with `language: str = DEFAULT_LANGUAGE`, `theme: str = DEFAULT_THEME`, `sync_on_start: bool = True`
  - `default_settings_path() -> str`: `ROM_DASHBOARD_SETTINGS` if set, otherwise `settings.json` in the folder that contains the `roms_dashboard` package
  - `load_settings(path) -> Settings`: never raises; missing, unreadable or invalid file → defaults; an invalid field → the default for that field
  - `save_settings(path, settings) -> None`: atomic write (temporary file, `fsync`, `os.replace`); JSON object with `version`, `language`, `theme`, `sync_on_start`

- [ ] **Step 1: Write the failing test**

Create `tests/test_settings.py`:

```python
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import settings as settings_mod
from roms_dashboard.settings import (
    DEFAULT_LANGUAGE,
    DEFAULT_THEME,
    LANGUAGES,
    THEME_NAMES,
    Settings,
    default_settings_path,
    load_settings,
    save_settings,
)


class SettingsDefaultsTests(unittest.TestCase):
    def test_defaults(self):
        s = Settings()
        self.assertEqual(s.language, "en")
        self.assertEqual(s.theme, "cyberpunk")
        self.assertTrue(s.sync_on_start)
        self.assertEqual(LANGUAGES, ("en", "es", "fr", "it", "de"))
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(
            THEME_NAMES,
            ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy"),
        )
        self.assertEqual(DEFAULT_THEME, "cyberpunk")

    def test_default_path_is_next_to_the_application(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            path = default_settings_path()
        expected = Path(settings_mod.__file__).resolve().parent.parent / "settings.json"
        self.assertEqual(Path(path), expected)
        self.assertEqual(os.path.basename(path), "settings.json")

    def test_default_path_honours_environment(self):
        with mock.patch.dict(os.environ, {"ROM_DASHBOARD_SETTINGS": "/tmp/x.json"}):
            self.assertEqual(default_settings_path(), "/tmp/x.json")


class LoadSettingsTests(unittest.TestCase):
    def test_missing_file_yields_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            s = load_settings(os.path.join(td, "nope.json"))
        self.assertEqual(s, Settings())

    def test_broken_file_yields_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text("{not json", encoding="utf-8")
            self.assertEqual(load_settings(path), Settings())
            Path(path).write_text("[1, 2, 3]", encoding="utf-8")
            self.assertEqual(load_settings(path), Settings())
            Path(path).write_bytes(b"\xff\xfe\x00\x01")
            self.assertEqual(load_settings(path), Settings())

    def test_invalid_values_fall_back_per_field(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps(
                    {
                        "version": 1,
                        "language": "pt",
                        "theme": "neon",
                        "sync_on_start": "yes",
                    }
                ),
                encoding="utf-8",
            )
            s = load_settings(path)
        self.assertEqual(s, Settings())
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps(
                    {"language": "es", "theme": "matrix", "sync_on_start": False}
                ),
                encoding="utf-8",
            )
            s = load_settings(path)
        self.assertEqual(s, Settings(language="es", theme="matrix", sync_on_start=False))

    def test_unknown_keys_and_version_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            Path(path).write_text(
                json.dumps({"version": 99, "language": "de", "extra": [1]}),
                encoding="utf-8",
            )
            s = load_settings(path)
        self.assertEqual(s, Settings(language="de"))


class SaveSettingsTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "sub", "settings.json")
            save_settings(
                path, Settings(language="fr", theme="synthwave", sync_on_start=False)
            )
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertEqual(
                data,
                {
                    "version": 1,
                    "language": "fr",
                    "theme": "synthwave",
                    "sync_on_start": False,
                },
            )
            self.assertEqual(
                load_settings(path),
                Settings(language="fr", theme="synthwave", sync_on_start=False),
            )

    def test_write_is_atomic_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            save_settings(path, Settings(language="it"))
            with mock.patch(
                "roms_dashboard.settings.os.replace", side_effect=OSError("boom")
            ):
                with self.assertRaises(OSError):
                    save_settings(path, Settings(language="de"))
            self.assertEqual(load_settings(path).language, "it")
            self.assertEqual(os.listdir(td), ["settings.json"])

    def test_every_language_and_theme_round_trips(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            for lang in LANGUAGES:
                for theme in THEME_NAMES:
                    save_settings(path, Settings(language=lang, theme=theme))
                    loaded = load_settings(path)
                    self.assertEqual((loaded.language, loaded.theme), (lang, theme))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_settings -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'roms_dashboard.settings'`.

- [ ] **Step 3: Write the module**

Create `roms_dashboard/settings.py`:

```python
"""User settings (language, theme, sync on start) and their persistence."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass

SETTINGS_VERSION = 1

LANGUAGES = ("en", "es", "fr", "it", "de")
DEFAULT_LANGUAGE = "en"

THEME_NAMES = ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy")
DEFAULT_THEME = "cyberpunk"


@dataclass
class Settings:
    language: str = DEFAULT_LANGUAGE
    theme: str = DEFAULT_THEME
    sync_on_start: bool = True


def default_settings_path() -> str:
    """settings.json next to the application, or ROM_DASHBOARD_SETTINGS."""
    override = os.environ.get("ROM_DASHBOARD_SETTINGS")
    if override:
        return override
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(app_dir, "settings.json")


def load_settings(path: str | os.PathLike) -> Settings:
    """Read the settings; anything missing or invalid yields the defaults."""
    settings = Settings()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return settings
    if not isinstance(data, dict):
        return settings
    language = data.get("language")
    if isinstance(language, str) and language in LANGUAGES:
        settings.language = language
    theme = data.get("theme")
    if isinstance(theme, str) and theme in THEME_NAMES:
        settings.theme = theme
    sync_on_start = data.get("sync_on_start")
    if isinstance(sync_on_start, bool):
        settings.sync_on_start = sync_on_start
    return settings


def save_settings(path: str | os.PathLike, settings: Settings) -> None:
    """Write the settings atomically; a failed write must not corrupt the old file."""
    path = os.fspath(path)
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    payload = {
        "version": SETTINGS_VERSION,
        "language": settings.language,
        "theme": settings.theme,
        "sync_on_start": settings.sync_on_start,
    }
    fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python3 -m unittest tests.test_settings -v`

Expected: 10 tests, all OK.

- [ ] **Step 5: Hand off**

Report the two files created and the test result. Do not run git.

---

### Task 3: Input map — new actions and corrected keycodes

> **Execution note (2026-12-16).** Step 3 (lines 857–915) prescribes two verbatim if-chains; by the human's decision there is one module-level table `_SDL_BUTTON_ACTIONS` in `input_map.py`, read by `controller_button_to_action` and by the generic branch of `joystick_button_to_action`, and the refactor left `tests/test_sdl.py` unchanged (commit 695fd5e).

**Files:**
- Modify: `roms_dashboard/ui/input_map.py`
- Modify: `tests/test_sdl.py`

**Interfaces:**
- Consumes: nothing.
- Produces, in `roms_dashboard.ui.input_map`:
  - Keycodes: `SDLK_BACKSPACE = 8`, `SDLK_RETURN = 13`, `SDLK_ESCAPE = 27`, `SDLK_SPACE = 32`, `SDLK_PAGEUP = 1073741899`, `SDLK_PAGEDOWN = 1073741902`, `SDLK_LEFT = 1073741904`, `SDLK_RIGHT = 1073741903`, `SDLK_UP = 1073741906`, `SDLK_DOWN = 1073741905`
  - Actions: `left`, `right`, `up`, `down` (D-pad, stick, arrows), `prev_view` / `next_view` (L1 / R1, PageUp / PageDown), `accept` (printed A, Enter, Space), `back` (printed B, Backspace), `quit` (Start / Select, Esc, Q)
  - Button ids: SDL game controller, printed A = 1, printed B = 0; raw Anbernic profile, printed A = 3, printed B = 4; raw generic profile, SDL A = 0 (printed B), SDL B = 1 (printed A)
  - The signatures of `key_to_action`, `controller_button_to_action`, `controller_axis_to_action`, `joystick_profile_for_name`, `joystick_button_to_action`, `hat_to_action` and `axis_to_action` do not change. `roms_dashboard/ui/sdl.py` needs no change: it passes action strings through.

- [ ] **Step 1: Update the tests (they must fail first)**

In `tests/test_sdl.py`, inside `InputMapTests`, replace the methods `test_keyboard_actions`, `test_controller_buttons`, `test_raw_joystick_fallback_buttons` and `test_anbernic_raw_buttons`, and the last assertion of `test_anbernic_controls_cover_navigation_and_exit`, with:

```python
    def test_keyboard_actions(self):
        # Literal SDL keycodes, not the module constants: SDLK_UP and
        # SDLK_DOWN were wrong (End and PageDown) before the settings window.
        self.assertEqual(input_map.key_to_action(1073741904), "left")
        self.assertEqual(input_map.key_to_action(1073741903), "right")
        self.assertEqual(input_map.key_to_action(1073741906), "up")
        self.assertEqual(input_map.key_to_action(1073741905), "down")
        self.assertEqual(input_map.key_to_action(1073741899), "prev_view")  # PageUp
        self.assertEqual(input_map.key_to_action(1073741902), "next_view")  # PageDown
        self.assertEqual(input_map.key_to_action(13), "accept")  # Return
        self.assertEqual(input_map.key_to_action(32), "accept")  # Space
        self.assertEqual(input_map.key_to_action(8), "back")  # Backspace
        self.assertEqual(input_map.key_to_action(27), "quit")  # Escape
        self.assertEqual(input_map.key_to_action(ord("q")), "quit")
        for sym in (ord("x"), ord("y"), ord("z"), 1073741901):  # X, Y, Z, End
            self.assertIsNone(input_map.key_to_action(sym), sym)

    def test_keyboard_constants(self):
        self.assertEqual(input_map.SDLK_BACKSPACE, 8)
        self.assertEqual(input_map.SDLK_RETURN, 13)
        self.assertEqual(input_map.SDLK_ESCAPE, 27)
        self.assertEqual(input_map.SDLK_SPACE, 32)
        self.assertEqual(input_map.SDLK_PAGEUP, 1073741899)
        self.assertEqual(input_map.SDLK_PAGEDOWN, 1073741902)
        self.assertEqual(input_map.SDLK_LEFT, 1073741904)
        self.assertEqual(input_map.SDLK_RIGHT, 1073741903)
        self.assertEqual(input_map.SDLK_UP, 1073741906)
        self.assertEqual(input_map.SDLK_DOWN, 1073741905)

    def test_controller_buttons(self):
        # KNULLI names the face buttons by direction: the printed A is the
        # EAST button, which SDL reports as B (button 1); printed B is SOUTH =
        # SDL A (button 0). X (2) and Y (3) stay unbound.
        self.assertEqual(input_map.controller_button_to_action(0), "back")
        self.assertEqual(input_map.controller_button_to_action(1), "accept")
        self.assertIsNone(input_map.controller_button_to_action(2))
        self.assertIsNone(input_map.controller_button_to_action(3))
        self.assertEqual(input_map.controller_button_to_action(4), "quit")  # Select
        self.assertEqual(input_map.controller_button_to_action(6), "quit")  # Start
        self.assertEqual(input_map.controller_button_to_action(9), "prev_view")  # L1
        self.assertEqual(input_map.controller_button_to_action(10), "next_view")  # R1
        self.assertEqual(input_map.controller_button_to_action(11), "up")
        self.assertEqual(input_map.controller_button_to_action(12), "down")
        self.assertEqual(input_map.controller_button_to_action(13), "left")
        self.assertEqual(input_map.controller_button_to_action(14), "right")
        self.assertIsNone(input_map.controller_button_to_action(15))

    def test_raw_joystick_fallback_buttons(self):
        # Generic raw joystick following the SDL controller button order:
        # SDL A (0) is the printed B, SDL B (1) is the printed A.
        self.assertEqual(input_map.joystick_button_to_action(0), "back")
        self.assertEqual(input_map.joystick_button_to_action(1), "accept")
        self.assertIsNone(input_map.joystick_button_to_action(2))
        self.assertIsNone(input_map.joystick_button_to_action(3))
        self.assertEqual(input_map.joystick_button_to_action(4), "quit")  # Select
        self.assertEqual(input_map.joystick_button_to_action(6), "quit")  # Start
        self.assertIsNone(input_map.joystick_button_to_action(7))
        self.assertEqual(input_map.joystick_button_to_action(9), "prev_view")  # L1
        self.assertEqual(input_map.joystick_button_to_action(10), "next_view")  # R1
        self.assertEqual(input_map.joystick_button_to_action(11), "up")
        self.assertEqual(input_map.joystick_button_to_action(12), "down")
        self.assertEqual(input_map.joystick_button_to_action(13), "left")
        self.assertEqual(input_map.joystick_button_to_action(14), "right")
        self.assertIsNone(input_map.joystick_button_to_action(99))
        self.assertEqual(
            input_map.joystick_profile_for_name("Anbernic RG40XX-H Controller"),
            "anbernic",
        )
        self.assertEqual(
            input_map.joystick_profile_for_name("Xbox Wireless Controller"), "generic"
        )

    def test_anbernic_raw_buttons(self):
        # Raw ids from es_input.cfg ("Anbernic RG40XX-H Controller") and measured
        # on the console: printed A = 3, B = 4, X = 6, Y = 5, L1 = 7, R1 = 8,
        # Select = 9, Start = 10, Function = 11, L3 = 12, L2 = 13, R2 = 14,
        # R3 = 15. X and Y (6, 5) stay unbound.
        expected = {
            3: "accept",
            4: "back",
            7: "prev_view",
            8: "next_view",
            9: "quit",
            10: "quit",
        }
        for button in range(17):
            self.assertEqual(
                input_map.joystick_button_to_action(button, "anbernic"),
                expected.get(button),
                f"raw button {button}",
            )
```

In `test_anbernic_controls_cover_navigation_and_exit`, replace the expected set with:

```python
        self.assertEqual(
            actions,
            {
                "left",
                "right",
                "up",
                "down",
                "quit",
                "prev_view",
                "next_view",
                "accept",
                "back",
            },
        )
```

In the script of `SdlDummySmokeTests` (the raw joystick section), replace

```python
    key(input_map.SDLK_RIGHT)
    assert b.poll_events(0) == ["right"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 3})  # printed A: unbound
    assert b.poll_events(0) == []
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 7})  # L1
    assert b.poll_events(0) == ["left"]
```

with

```python
    key(input_map.SDLK_RIGHT)
    assert b.poll_events(0) == ["right"]
    key(1073741906)  # Up arrow
    assert b.poll_events(0) == ["up"]
    key(1073741905)  # Down arrow
    assert b.poll_events(0) == ["down"]
    key(input_map.SDLK_PAGEUP)
    assert b.poll_events(0) == ["prev_view"]
    key(input_map.SDLK_PAGEDOWN)
    assert b.poll_events(0) == ["next_view"]
    key(input_map.SDLK_RETURN)
    assert b.poll_events(0) == ["accept"]
    key(input_map.SDLK_BACKSPACE)
    assert b.poll_events(0) == ["back"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 3})  # printed A
    assert b.poll_events(0) == ["accept"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 4})  # printed B
    assert b.poll_events(0) == ["back"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 7})  # L1
    assert b.poll_events(0) == ["prev_view"]
    push(SDL_JOYBUTTONDOWN, **{"jbutton.button": 8})  # R1
    assert b.poll_events(0) == ["next_view"]
```

In the same script (the game controller section), replace

```python
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 1})  # printed A: unbound
    assert b.poll_events(0) == []
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 12})  # D-pad down
    assert b.poll_events(0) == ["down"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 9})  # L1
    assert b.poll_events(0) == ["left"]
```

with

```python
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 1})  # printed A
    assert b.poll_events(0) == ["accept"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 0})  # printed B
    assert b.poll_events(0) == ["back"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 12})  # D-pad down
    assert b.poll_events(0) == ["down"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 9})  # L1
    assert b.poll_events(0) == ["prev_view"]
    push(SDL_CONTROLLERBUTTONDOWN, **{"cbutton.button": 10})  # R1
    assert b.poll_events(0) == ["next_view"]
```

Add this class after `SdlEventConstantsTests`:

```python
@unittest.skipUnless(
    ctypes.util.find_library("SDL2") or ctypes.util.find_library("SDL2-2.0"),
    "libSDL2 not available",
)
class SdlKeyNameTests(unittest.TestCase):
    def test_constants_match_libsdl2_key_names(self):
        import ctypes

        name = ctypes.util.find_library("SDL2") or ctypes.util.find_library("SDL2-2.0")
        lib = ctypes.CDLL(name)
        lib.SDL_GetKeyName.argtypes = [ctypes.c_int]
        lib.SDL_GetKeyName.restype = ctypes.c_char_p
        expected = {
            input_map.SDLK_BACKSPACE: "Backspace",
            input_map.SDLK_RETURN: "Return",
            input_map.SDLK_ESCAPE: "Escape",
            input_map.SDLK_SPACE: "Space",
            input_map.SDLK_PAGEUP: "PageUp",
            input_map.SDLK_PAGEDOWN: "PageDown",
            input_map.SDLK_LEFT: "Left",
            input_map.SDLK_RIGHT: "Right",
            input_map.SDLK_UP: "Up",
            input_map.SDLK_DOWN: "Down",
        }
        for sym, key_name in expected.items():
            actual = (lib.SDL_GetKeyName(sym) or b"").decode()
            self.assertEqual(actual, key_name, sym)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_sdl -v`

Expected: FAIL (for example `AssertionError: 'left' != 'prev_view'` for button 9, and `'up' != None` for keycode 1073741906).

- [ ] **Step 3: Rewrite the mappings**

In `roms_dashboard/ui/input_map.py`, replace the keycode block and `key_to_action` with:

```python
# SDL2 key symbols (SDL_keycode), checked against libSDL2's SDL_GetKeyName.
SDLK_BACKSPACE = 8
SDLK_RETURN = 13
SDLK_ESCAPE = 27
SDLK_SPACE = 32
SDLK_PAGEUP = 1073741899
SDLK_PAGEDOWN = 1073741902
SDLK_LEFT = 1073741904
SDLK_RIGHT = 1073741903
SDLK_UP = 1073741906
SDLK_DOWN = 1073741905


def key_to_action(sym: int) -> str | None:
    if sym == SDLK_LEFT:
        return "left"
    if sym == SDLK_RIGHT:
        return "right"
    if sym == SDLK_UP:
        return "up"
    if sym == SDLK_DOWN:
        return "down"
    if sym == SDLK_PAGEUP:
        return "prev_view"
    if sym == SDLK_PAGEDOWN:
        return "next_view"
    if sym in (SDLK_RETURN, SDLK_SPACE):
        return "accept"
    if sym == SDLK_BACKSPACE:
        return "back"
    if sym in (SDLK_ESCAPE, ord("q")):
        return "quit"
    # X and Y are intentionally unbound: the sort, extension-filter and
    # scraping-filter options are not defined.
    return None
```

Replace the comment and body of `controller_button_to_action` with:

```python
# SDL_GameControllerButton values.
#
# KNULLI names the face buttons by direction, not by the printed label
# (knulli.org -> Play -> Basic Inputs): the printed A is the EAST button, which
# SDL's GameController API reports as B (button 1); printed B is SOUTH = SDL A
# (button 0); printed X is NORTH = SDL Y (button 3); printed Y is WEST = SDL X
# (button 2). X and Y stay unbound.
def controller_button_to_action(button: int) -> str | None:
    if button in (4, 6):  # Back/Select, Start
        return "quit"
    if button == 0:  # printed B
        return "back"
    if button == 1:  # printed A
        return "accept"
    if button == 9:  # L1
        return "prev_view"
    if button == 10:  # R1
        return "next_view"
    if button == 11:  # D-pad up
        return "up"
    if button == 12:  # D-pad down
        return "down"
    if button == 13:  # D-pad left
        return "left"
    if button == 14:  # D-pad right
        return "right"
    return None
```

Replace the comment and body of `joystick_button_to_action` with:

```python
# Fallback for controllers without an SDL gamecontroller mapping (for example
# when the app is started outside EmulationStation, which is what injects
# SDL_GAMECONTROLLERCONFIG for this device). Raw ids for the Anbernic
# RG40XX-H, from /usr/share/emulationstation/es_input.cfg (block "Anbernic
# RG40XX-H Controller") and measured on the console:
#   printed A = 3, B = 4, X = 6, Y = 5, L1 = 7, R1 = 8, Select = 9,
#   Start = 10, Function = 11, L3 = 12, L2 = 13, R2 = 14, R3 = 15,
#   D-pad = hat 0, left stick = axes 0/1, right stick = axes 2/3.
# X and Y (6, 5) stay unbound.
def joystick_button_to_action(button: int, profile: str = "generic") -> str | None:
    if profile == "anbernic":
        return {
            3: "accept",  # printed A
            4: "back",  # printed B
            7: "prev_view",  # L1
            8: "next_view",  # R1
            9: "quit",  # Select
            10: "quit",  # Start
        }.get(button)
    # Generic raw joystick that follows the SDL controller button order:
    # SDL A (0) is the printed B, SDL B (1) is the printed A.
    if button in (4, 6):  # Back/Select, Start
        return "quit"
    if button == 0:
        return "back"
    if button == 1:
        return "accept"
    if button == 9:  # L1
        return "prev_view"
    if button == 10:  # R1
        return "next_view"
    if button == 11:  # D-pad up
        return "up"
    if button == 12:  # D-pad down
        return "down"
    if button == 13:  # D-pad left
        return "left"
    if button == 14:  # D-pad right
        return "right"
    return None
```

Leave `controller_axis_to_action`, `joystick_profile_for_name`, `hat_to_action` and `axis_to_action` untouched.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_sdl -v`

Expected: all tests pass, including the SDL smoke test (skipped only when libSDL2 is missing) and `SdlKeyNameTests`.

- [ ] **Step 5: Hand off**

Report the two files changed and the test result. Do not run git.

---

## Wave 2

### Task 4: Theme module

**Files:**
- Create: `roms_dashboard/ui/theme.py`
- Create: `tests/test_theme.py`

**Interfaces:**
- Consumes: `roms_dashboard.settings.THEME_NAMES`, `DEFAULT_THEME`; `roms_dashboard.ui.canvas.Color`.
- Produces, in `roms_dashboard.ui.theme`:
  - `mix(a: Color, b: Color, t: float) -> Color` (same arithmetic as the old `views.mix`)
  - `@dataclass(frozen=True) class Theme` with `name` and 19 base colors: `bg`, `bg_grid`, `bg_scan`, `panel`, `panel_alt`, `panel_deep`, `border`, `border_hi`, `text`, `muted`, `faint`, `cyan`, `magenta`, `violet`, `lime`, `amber`, `green`, `red`, `row_text`; and the derived properties `cyan_dim`, `magenta_dim`, `violet_dim`, `amber_dim`, `lime_dim`, `lime_line`, `card_accents`
  - `THEMES: dict[str, Theme]` (keys in `THEME_NAMES` order), `THEME_LABELS: dict[str, str]`, `THEME_NAMES` and `DEFAULT_THEME` re-exported from `..settings`
  - `get_theme(name: str) -> Theme`: the default theme for an unknown name

- [ ] **Step 1: Write the failing test**

Create `tests/test_theme.py`:

```python
import unittest
from dataclasses import FrozenInstanceError

from roms_dashboard.settings import DEFAULT_THEME, THEME_NAMES
from roms_dashboard.ui.theme import THEMES, THEME_LABELS, get_theme, mix

BASE_FIELDS = (
    "bg",
    "bg_grid",
    "bg_scan",
    "panel",
    "panel_alt",
    "panel_deep",
    "border",
    "border_hi",
    "text",
    "muted",
    "faint",
    "cyan",
    "magenta",
    "violet",
    "lime",
    "amber",
    "green",
    "red",
    "row_text",
)
ACCENTS = ("cyan", "magenta", "violet", "lime", "amber", "green", "red")


def _channel(value: int) -> float:
    v = value / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def _luminance(color) -> float:
    r, g, b = color
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a, b) -> float:
    """WCAG 2.x contrast ratio between two opaque sRGB colors."""
    la, lb = _luminance(a), _luminance(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


class ThemeTests(unittest.TestCase):
    def test_mix(self):
        self.assertEqual(mix((0, 0, 0), (255, 255, 255), 0.0), (0, 0, 0))
        self.assertEqual(mix((0, 0, 0), (255, 255, 255), 1.0), (255, 255, 255))
        self.assertEqual(mix((0, 0, 0), (200, 100, 50), 0.5), (100, 50, 25))

    def test_every_theme_is_complete(self):
        self.assertEqual(tuple(THEMES), THEME_NAMES)
        self.assertEqual(set(THEME_LABELS), set(THEMES))
        for name, theme in THEMES.items():
            self.assertEqual(theme.name, name)
            for field in BASE_FIELDS:
                color = getattr(theme, field)
                self.assertEqual(len(color), 3, f"{name}.{field}")
                for channel in color:
                    self.assertIsInstance(channel, int)
                    self.assertTrue(0 <= channel <= 255, f"{name}.{field}")
            self.assertEqual(
                theme.card_accents,
                (theme.cyan, theme.magenta, theme.violet, theme.lime),
            )

    def test_themes_are_distinct(self):
        palettes = {
            tuple(getattr(theme, field) for field in BASE_FIELDS)
            for theme in THEMES.values()
        }
        self.assertEqual(len(palettes), len(THEMES))

    def test_cyberpunk_keeps_the_current_values(self):
        t = THEMES["cyberpunk"]
        self.assertEqual(t.bg, (5, 6, 15))
        self.assertEqual(t.bg_grid, (12, 20, 42))
        self.assertEqual(t.bg_scan, (3, 4, 10))
        self.assertEqual(t.panel, (10, 16, 36))
        self.assertEqual(t.panel_alt, (18, 28, 58))
        self.assertEqual(t.panel_deep, (6, 10, 24))
        self.assertEqual(t.border, (32, 51, 94))
        self.assertEqual(t.border_hi, (61, 93, 154))
        self.assertEqual(t.text, (232, 248, 255))
        self.assertEqual(t.muted, (132, 158, 200))
        self.assertEqual(t.faint, (74, 96, 142))
        self.assertEqual(t.cyan, (0, 245, 255))
        self.assertEqual(t.magenta, (255, 43, 214))
        self.assertEqual(t.violet, (150, 110, 255))
        self.assertEqual(t.lime, (198, 255, 61))
        self.assertEqual(t.amber, (255, 176, 32))
        self.assertEqual(t.green, (57, 255, 136))
        self.assertEqual(t.red, (255, 59, 107))
        self.assertEqual(t.row_text, (198, 216, 242))

    def test_derived_colors(self):
        t = THEMES["cyberpunk"]
        self.assertEqual(t.cyan_dim, mix(t.bg, t.cyan, 0.42))
        self.assertEqual(t.magenta_dim, mix(t.bg, t.magenta, 0.38))
        self.assertEqual(t.violet_dim, mix(t.bg, t.violet, 0.40))
        self.assertEqual(t.amber_dim, mix(t.bg, t.amber, 0.40))
        self.assertEqual(t.lime_dim, mix(t.bg, t.lime, 0.38))
        self.assertEqual(t.lime_line, mix(t.bg, t.lime, 0.70))

    def test_contrast_thresholds(self):
        for name, t in THEMES.items():
            self.assertGreaterEqual(contrast(t.text, t.bg), 7.0, f"{name}.text")
            self.assertGreaterEqual(contrast(t.muted, t.bg), 4.5, f"{name}.muted")
            self.assertGreaterEqual(contrast(t.faint, t.bg), 3.0, f"{name}.faint")
            for accent in ACCENTS:
                color = getattr(t, accent)
                self.assertGreaterEqual(
                    contrast(color, t.bg), 3.0, f"{name}.{accent} on bg"
                )
                self.assertGreaterEqual(
                    contrast(color, t.panel_deep), 3.0, f"{name}.{accent} on panel_deep"
                )

    def test_get_theme(self):
        self.assertIs(get_theme("matrix"), THEMES["matrix"])
        self.assertIs(get_theme("nope"), THEMES[DEFAULT_THEME])
        self.assertIs(get_theme(DEFAULT_THEME), THEMES["cyberpunk"])

    def test_theme_is_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            THEMES["cyberpunk"].bg = (0, 0, 0)  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_theme -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'roms_dashboard.ui.theme'`.

- [ ] **Step 3: Write the module**

Create `roms_dashboard/ui/theme.py`:

```python
"""Color themes for the dashboard (no SDL imports)."""

from __future__ import annotations

from dataclasses import dataclass

from ..settings import DEFAULT_THEME, THEME_NAMES
from .canvas import Color

__all__ = [
    "DEFAULT_THEME",
    "THEMES",
    "THEME_LABELS",
    "THEME_NAMES",
    "Theme",
    "get_theme",
    "mix",
]


def mix(a: Color, b: Color, t: float) -> Color:
    return tuple(int(a[i] * (1.0 - t) + b[i] * t) for i in range(3))  # type: ignore[return-value]


@dataclass(frozen=True)
class Theme:
    """One palette. The role names are the same in every theme."""

    name: str
    bg: Color
    bg_grid: Color
    bg_scan: Color
    panel: Color
    panel_alt: Color
    panel_deep: Color
    border: Color
    border_hi: Color
    text: Color
    muted: Color
    faint: Color
    cyan: Color
    magenta: Color
    violet: Color
    lime: Color
    amber: Color
    green: Color
    red: Color
    # Text of unselected list rows: a tone between "muted" and "text".
    row_text: Color

    @property
    def cyan_dim(self) -> Color:
        return mix(self.bg, self.cyan, 0.42)

    @property
    def magenta_dim(self) -> Color:
        return mix(self.bg, self.magenta, 0.38)

    @property
    def violet_dim(self) -> Color:
        return mix(self.bg, self.violet, 0.40)

    @property
    def amber_dim(self) -> Color:
        return mix(self.bg, self.amber, 0.40)

    @property
    def lime_dim(self) -> Color:
        return mix(self.bg, self.lime, 0.38)

    @property
    def lime_line(self) -> Color:
        return mix(self.bg, self.lime, 0.70)

    @property
    def card_accents(self) -> tuple[Color, Color, Color, Color]:
        return (self.cyan, self.magenta, self.violet, self.lime)


THEMES: dict[str, Theme] = {
    "cyberpunk": Theme(
        name="cyberpunk",
        bg=(5, 6, 15),
        bg_grid=(12, 20, 42),
        bg_scan=(3, 4, 10),
        panel=(10, 16, 36),
        panel_alt=(18, 28, 58),
        panel_deep=(6, 10, 24),
        border=(32, 51, 94),
        border_hi=(61, 93, 154),
        text=(232, 248, 255),
        muted=(132, 158, 200),
        faint=(74, 96, 142),
        cyan=(0, 245, 255),
        magenta=(255, 43, 214),
        violet=(150, 110, 255),
        lime=(198, 255, 61),
        amber=(255, 176, 32),
        green=(57, 255, 136),
        red=(255, 59, 107),
        row_text=(198, 216, 242),
    ),
    "matrix": Theme(
        name="matrix",
        bg=(0, 8, 4),
        bg_grid=(3, 22, 11),
        bg_scan=(0, 5, 3),
        panel=(3, 18, 9),
        panel_alt=(7, 32, 16),
        panel_deep=(1, 11, 5),
        border=(16, 72, 36),
        border_hi=(32, 116, 60),
        text=(200, 255, 214),
        muted=(104, 190, 128),
        faint=(56, 124, 74),
        cyan=(0, 255, 102),
        magenta=(120, 255, 160),
        violet=(60, 220, 120),
        lime=(190, 255, 90),
        amber=(220, 255, 120),
        green=(0, 230, 80),
        red=(255, 96, 96),
        row_text=(172, 220, 184),
    ),
    "amber_crt": Theme(
        name="amber_crt",
        bg=(12, 7, 0),
        bg_grid=(36, 21, 2),
        bg_scan=(8, 4, 0),
        panel=(26, 15, 2),
        panel_alt=(46, 27, 4),
        panel_deep=(16, 9, 1),
        border=(100, 60, 8),
        border_hi=(156, 96, 14),
        text=(255, 214, 140),
        muted=(214, 150, 60),
        faint=(140, 92, 30),
        cyan=(255, 176, 32),
        magenta=(255, 140, 20),
        violet=(230, 120, 10),
        lime=(255, 210, 90),
        amber=(255, 196, 64),
        green=(255, 224, 130),
        red=(255, 96, 64),
        row_text=(220, 185, 120),
    ),
    "synthwave": Theme(
        name="synthwave",
        bg=(16, 6, 32),
        bg_grid=(40, 16, 72),
        bg_scan=(10, 3, 22),
        panel=(30, 12, 58),
        panel_alt=(48, 20, 88),
        panel_deep=(20, 8, 40),
        border=(96, 40, 160),
        border_hi=(150, 70, 220),
        text=(250, 236, 255),
        muted=(190, 150, 230),
        faint=(124, 88, 174),
        cyan=(0, 240, 255),
        magenta=(255, 60, 172),
        violet=(170, 110, 255),
        lime=(255, 190, 60),
        amber=(255, 140, 60),
        green=(80, 255, 200),
        red=(255, 80, 120),
        row_text=(217, 203, 223),
    ),
    "game_boy": Theme(
        name="game_boy",
        bg=(15, 28, 15),
        bg_grid=(27, 48, 27),
        bg_scan=(10, 20, 10),
        panel=(24, 44, 24),
        panel_alt=(36, 64, 36),
        panel_deep=(18, 34, 18),
        border=(58, 98, 58),
        border_hi=(88, 136, 88),
        text=(224, 240, 176),
        muted=(156, 180, 110),
        faint=(98, 124, 70),
        cyan=(184, 208, 120),
        magenta=(140, 168, 88),
        violet=(112, 140, 70),
        lime=(224, 240, 176),
        amber=(200, 220, 140),
        green=(168, 196, 104),
        red=(200, 90, 70),
        row_text=(194, 210, 153),
    ),
}

# Theme names are shown as they are, in every language.
THEME_LABELS = {
    "cyberpunk": "Cyberpunk",
    "matrix": "Matrix",
    "amber_crt": "Amber CRT",
    "synthwave": "Synthwave",
    "game_boy": "Game Boy",
}


def get_theme(name: str) -> Theme:
    """Return the named theme, or the default one for an unknown name."""
    return THEMES.get(name, THEMES[DEFAULT_THEME])
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python3 -m unittest tests.test_theme -v`

Expected: 8 tests, all OK. If a contrast assertion fails, the palette value is wrong: fix the value in `theme.py` to the one in the spec table; do not lower the threshold.

- [ ] **Step 5: Hand off**

Report the two files created and the test result. Do not run git.

---

### Task 5: i18n core, English catalog and per-language numbers

**Files:**
- Create: `roms_dashboard/ui/i18n.py`
- Create: `roms_dashboard/ui/locales/__init__.py`
- Create: `roms_dashboard/ui/locales/en.py`
- Modify: `roms_dashboard/ui/format.py`
- Create: `tests/test_i18n.py`
- Modify: `tests/test_ui.py` (only the class `FormatTests`)

**Interfaces:**
- Consumes: `roms_dashboard.settings.LANGUAGES`, `DEFAULT_LANGUAGE`; the glyphs of Task 1.
- Produces:
  - `roms_dashboard.ui.i18n.LANGUAGE_NAMES: dict[str, str]` (each language in its own language), `STRINGS: dict[str, dict[str, str]]` (one catalog per language that exists; a language without a module gets an empty catalog), `tr(lang: str, key: str, **params) -> str`
  - `roms_dashboard.ui.locales.en.STRINGS` with the 71 keys below; the other languages are added by T7–T10 with the same keys and placeholders
  - `roms_dashboard.ui.format.SEPARATORS`, `format_size(value, lang="en")`, `format_int(value, lang="en")`, `format_pct(value, lang="en")`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_i18n.py`:

```python
import re
import unittest

from roms_dashboard.settings import DEFAULT_LANGUAGE, LANGUAGES
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.font import get_font
from roms_dashboard.ui.format import format_int, format_pct, format_size
from roms_dashboard.ui.i18n import LANGUAGE_NAMES, STRINGS, tr

FONT_SIZES = ("small", "normal", "bold", "title", "huge")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


class CatalogTests(unittest.TestCase):
    def test_languages_and_names(self):
        self.assertEqual(LANGUAGES, ("en", "es", "fr", "it", "de"))
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(set(LANGUAGE_NAMES), set(LANGUAGES))
        self.assertEqual(LANGUAGE_NAMES["en"], "English")
        self.assertEqual(LANGUAGE_NAMES["es"], "Español")
        self.assertEqual(LANGUAGE_NAMES["fr"], "Français")
        self.assertEqual(LANGUAGE_NAMES["it"], "Italiano")
        self.assertEqual(LANGUAGE_NAMES["de"], "Deutsch")

    def test_english_catalog_is_complete(self):
        english = STRINGS["en"]
        self.assertEqual(len(english), 71)
        for key, text in english.items():
            self.assertTrue(text.strip(), key)

    def test_catalogs_share_keys_and_placeholders(self):
        english = STRINGS["en"]
        for lang in LANGUAGES:
            catalog = STRINGS[lang]
            if not catalog:
                continue  # a locale is added by its own task (T7-T10)
            self.assertEqual(set(catalog), set(english), lang)
            for key, text in catalog.items():
                self.assertEqual(
                    placeholders(text), placeholders(english[key]), f"{lang}:{key}"
                )

    def test_every_character_has_a_glyph_in_every_size(self):
        for lang, catalog in STRINGS.items():
            for key, text in catalog.items():
                for size in FONT_SIZES:
                    glyphs = get_font(size).glyphs
                    for ch in text:
                        self.assertIn(ch, glyphs, f"{lang}:{key}:{ch!r} in {size}")

    def test_language_names_have_glyphs(self):
        for name in LANGUAGE_NAMES.values():
            for size in FONT_SIZES:
                glyphs = get_font(size).glyphs
                for ch in name:
                    self.assertIn(ch, glyphs, f"{name!r} in {size}")


class TrTests(unittest.TestCase):
    def test_lookup_and_placeholders(self):
        self.assertEqual(tr("en", "status.scanning"), "SCANNING")
        self.assertEqual(tr("en", "status.synced", stamp="23:59"), "SYNCED 23:59")
        self.assertEqual(tr("en", "common.count_of", count="1", total="2"), "1 of 2")

    def test_unknown_language_falls_back_to_english(self):
        self.assertEqual(tr("pt", "status.scanning"), "SCANNING")

    def test_unknown_key_falls_back_to_the_key(self):
        self.assertEqual(tr("en", "nope.key"), "nope.key")

    def test_missing_placeholder_keeps_the_raw_text(self):
        self.assertEqual(tr("en", "status.synced"), "SYNCED {stamp}")

    def test_extra_placeholders_are_ignored(self):
        self.assertEqual(tr("en", "status.scanning", stamp="x"), "SCANNING")


class NumberFormatTests(unittest.TestCase):
    def test_separators_per_language(self):
        self.assertEqual(format_int(15295, "en"), "15,295")
        self.assertEqual(format_int(15295, "es"), "15.295")
        self.assertEqual(format_int(15295, "fr"), "15\u202f295")
        self.assertEqual(format_int(15295, "it"), "15.295")
        self.assertEqual(format_int(15295, "de"), "15.295")
        self.assertEqual(format_size(91.8 * 1024**3, "en"), "91.8 GB")
        self.assertEqual(format_size(91.8 * 1024**3, "es"), "91,8 GB")
        self.assertEqual(format_size(91.8 * 1024**3, "fr"), "91,8 GB")
        self.assertEqual(format_pct(92.4, "de"), "92%")


class LayoutBudgetTests(unittest.TestCase):
    """Every string must fit its fixed width in every language."""

    def setUp(self):
        self.canvas = Canvas(640, 480)

    def test_status_chip_fits_the_header(self):
        # The title and the console chip end at x = 213; the status chip is
        # drawn at the right edge, so it can be at most 400 px wide.
        for lang in LANGUAGES:
            for key, params in (
                ("status.scanning", {}),
                ("status.error", {}),
                ("status.synced", {"stamp": "23:59"}),
                ("status.no_data", {}),
            ):
                text = tr(lang, key, **params)
                self.assertLessEqual(
                    self.canvas.text_width(text, "bold") + 22, 400, f"{lang}:{key}"
                )

    def test_tab_titles_fit_a_fifth_of_the_strip(self):
        for lang in LANGUAGES:
            for key in STRINGS["en"]:
                if not key.startswith("tab."):
                    continue
                text = tr(lang, key)
                self.assertLessEqual(
                    self.canvas.text_width(text, "bold"), 112, f"{lang}:{key}"
                )

    def test_footer_hints_fit(self):
        def row_width(pairs):
            x = 14
            for key, label in pairs:
                x += self.canvas.text_width(key, "small") + 8 + 5
                x += self.canvas.text_width(label, "small") + 11
            return x

        for lang in LANGUAGES:
            rows = [
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("L1/R1", tr(lang, "hint.view")),
                    ("Up/Down", tr(lang, "hint.move")),
                    ("Start/Select", tr(lang, "hint.exit")),
                ],
                [
                    ("Up/Down", tr(lang, "hint.move")),
                    ("Left/Right", tr(lang, "hint.change")),
                    ("A", tr(lang, "hint.select")),
                    ("B", tr(lang, "hint.back")),
                ],
            ]
            for pairs in rows:
                self.assertLessEqual(row_width(pairs), 590, f"{lang}: {pairs}")

    def test_settings_labels_and_chips_fit(self):
        for lang in LANGUAGES:
            for key in (
                "settings.sync_on_start",
                "settings.force_sync",
                "settings.language",
                "settings.theme",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "normal"), 240, f"{lang}:{key}"
                )
            for key in (
                "settings.on",
                "settings.off",
                "settings.sync_now",
                "settings.unavailable",
                "status.scanning",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "small") + 12,
                    160,
                    f"{lang}:{key}",
                )

    def test_empty_messages_fit(self):
        for lang in LANGUAGES:
            for key in (
                "overview.no_roms",
                "common.no_systems",
                "common.no_selection",
                "storage.none",
            ):
                self.assertLessEqual(
                    self.canvas.text_width(tr(lang, key), "normal"), 260, f"{lang}:{key}"
                )


if __name__ == "__main__":
    unittest.main()
```

In `tests/test_ui.py`, replace the class `FormatTests` with:

```python
class FormatTests(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(1023), "1023 B")
        self.assertEqual(format_size(1024), "1.0 KB")
        self.assertEqual(format_size(1536), "1.5 KB")
        self.assertEqual(format_size(1024**3), "1.0 GB")
        self.assertEqual(format_size(int(50.8 * 1024**3)), "50.8 GB")
        self.assertEqual(format_size(100 * 1024), "100.0 KB")
        self.assertEqual(format_size(5 * 1024**4), "5.0 TB")

    def test_format_size_per_language(self):
        self.assertEqual(format_size(1536, "es"), "1,5 KB")
        self.assertEqual(format_size(1536, "de"), "1,5 KB")
        self.assertEqual(format_size(1536, "it"), "1,5 KB")
        self.assertEqual(format_size(1536, "fr"), "1,5 KB")
        self.assertEqual(format_size(1536, "pt"), "1.5 KB")  # unknown -> English

    def test_format_int_and_pct(self):
        self.assertEqual(format_int(7331), "7,331")
        self.assertEqual(format_int(0), "0")
        self.assertEqual(format_int(999), "999")
        self.assertEqual(format_int(15295, "es"), "15.295")
        self.assertEqual(format_int(15295, "it"), "15.295")
        self.assertEqual(format_int(15295, "de"), "15.295")
        self.assertEqual(format_int(15295, "fr"), "15\u202f295")
        self.assertEqual(format_int(15295, "pt"), "15,295")
        self.assertEqual(format_pct(0), "0%")
        self.assertEqual(format_pct(42.6), "43%")
        self.assertEqual(format_pct(100), "100%")
        self.assertEqual(format_pct(100, "fr"), "100%")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_i18n tests.test_ui -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'roms_dashboard.ui.i18n'` (and, once that exists, failures in `FormatTests` because the default is still Spanish).

- [ ] **Step 3: Write the i18n module and the locales package**

Create `roms_dashboard/ui/locales/__init__.py`:

```python
"""Translation catalogs: one module per language, each with a STRINGS dict."""
```

Create `roms_dashboard/ui/i18n.py`:

```python
"""Translation catalogs and lookup (no SDL imports)."""

from __future__ import annotations

import importlib.util

from ..settings import DEFAULT_LANGUAGE, LANGUAGES

# Each language in its own language; these names are never translated.
LANGUAGE_NAMES = {
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "it": "Italiano",
    "de": "Deutsch",
}


def _load(lang: str) -> dict[str, str]:
    """Load roms_dashboard.ui.locales.<lang>.STRINGS; {} when it does not exist."""
    spec = importlib.util.find_spec(f"{__package__}.locales.{lang}")
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "STRINGS", {}))


STRINGS: dict[str, dict[str, str]] = {lang: _load(lang) for lang in LANGUAGES}


def tr(lang: str, key: str, **params: object) -> str:
    """Translate key into lang.

    A missing key falls back to English and then to the key itself; an
    unknown language falls back to English.
    """
    catalog = STRINGS.get(lang) or STRINGS[DEFAULT_LANGUAGE]
    text = catalog.get(key)
    if text is None:
        text = STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if not params:
        return text
    try:
        return text.format(**params)
    except (KeyError, IndexError, ValueError):
        return text
```

Create `roms_dashboard/ui/locales/en.py`:

```python
"""English catalog: the reference for every other language."""

from __future__ import annotations

STRINGS = {
    # Header status chip
    "status.scanning": "SCANNING",
    "status.error": "SCAN ERROR",
    "status.synced": "SYNCED {stamp}",
    "status.no_data": "NO DATA",
    # Tab strip
    "tab.overview": "Overview",
    "tab.systems": "Systems",
    "tab.storage": "Storage",
    "tab.scraping": "Scraping",
    "tab.settings": "Settings",
    # Footer hints
    "hint.view": "View",
    "hint.move": "Move",
    "hint.exit": "Exit",
    "hint.change": "Change",
    "hint.select": "Select",
    "hint.back": "Back",
    # Shared labels
    "common.roms": "ROMs",
    "common.count_of": "{count} of {total}",
    "common.of_size": "of {size}",
    "common.sys_count": "{count} SYS",
    "common.no_systems": "No systems found",
    "common.no_selection": "No selection",
    "common.extensions": "Extensions",
    "common.count_size": "{count} · {size}",
    # Overview cards
    "card.roms.sub": "across {systems} systems",
    "card.systems": "Systems",
    "card.systems.sub": "with ROMs",
    "card.rom_size": "ROM size",
    "card.rom_size.sub": "game files",
    "card.free_space": "Free space",
    "card.free_space.sub": "{pct} of {size}",
    # Overview panels
    "overview.scrape_coverage": "Scrape coverage",
    "overview.image": "image",
    "overview.with_image": "With image",
    "overview.with_description": "With description",
    "overview.space_on": "Space on /userdata",
    "overview.free": "Free: {size}",
    "overview.gamelist_detail": "Gamelist: {entries} · Unlisted: {unlisted}",
    "overview.top_systems": "Systems with most ROMs",
    "overview.no_roms": "No ROMs found",
    # Systems view
    "systems.title": "Systems",
    "systems.column.system": "SYSTEM",
    "systems.name": "{name}",
    "systems.name_unconfigured": "{name} · not configured",
    "systems.roms_size": "ROMs · {size}",
    "systems.scraping": "Scraping",
    "systems.image_ratio": "Image  {count}/{total}",
    "systems.description_ratio": "Description  {count}/{total}",
    "systems.unlisted": "UNLISTED",
    "systems.ghosts": "GHOSTS",
    # Storage view
    "storage.title": "Storage on /userdata",
    "storage.used": "Used {used}",
    "storage.free": "Free",
    "storage.size_by_system": "Size by system",
    "storage.none": "No storage data",
    "storage.roms_size": "{games} ROMs · {size}",
    # Scraping view
    "scraping.title": "Scrape coverage",
    "scraping.total": "{games} ROMs",
    "scraping.image": "Image",
    "scraping.description": "Description",
    "scraping.coverage_by_system": "Coverage by system",
    "scraping.column.system": "System",
    # Settings window
    "settings.title": "SETTINGS",
    "settings.sync_on_start": "Sync on start",
    "settings.force_sync": "Force sync",
    "settings.language": "Language",
    "settings.theme": "Theme",
    "settings.on": "ON",
    "settings.off": "OFF",
    "settings.sync_now": "SYNC NOW",
    "settings.unavailable": "N/A",
    "settings.save_error": "Could not save settings",
}
```

- [ ] **Step 4: Rewrite the number formatting**

Replace the whole content of `roms_dashboard/ui/format.py` with:

```python
"""Number, size and percentage formatting per language."""

from __future__ import annotations

UNITS = ("B", "KB", "MB", "GB", "TB")

# (thousands separator, decimal separator) per language.
SEPARATORS: dict[str, tuple[str, str]] = {
    "en": (",", "."),
    "es": (".", ","),
    "fr": ("\u202f", ","),
    "it": (".", ","),
    "de": (".", ","),
}


def _separators(lang: str) -> tuple[str, str]:
    return SEPARATORS.get(lang, SEPARATORS["en"])


def format_size(value: float | int, lang: str = "en") -> str:
    number = max(0.0, float(value))
    idx = 0
    while number >= 1024.0 and idx < len(UNITS) - 1:
        number /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(round(number))} B"
    _, decimal = _separators(lang)
    # The number is always below 1024 here, so it has no thousands separator.
    return f"{number:.1f}".replace(".", decimal) + f" {UNITS[idx]}"


def format_int(value: int, lang: str = "en") -> str:
    thousands, _ = _separators(lang)
    return f"{int(value):,}".replace(",", thousands)


def format_pct(value: float, lang: str = "en") -> str:
    """Percentages have no separators; lang keeps the signature uniform."""
    return f"{int(round(value))}%"
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_i18n tests.test_ui -v`

Expected: all tests pass (the layout budgets are measured for English now; T7–T10 add the other languages to the same loops).

- [ ] **Step 6: Hand off**

Report the files created and changed and the test result. Do not run git.

---

## Wave 3

### Task 6: State — tabs, settings, theme and language

> **Execution note (2026-12-16).** The rewritten `StateTests.test_tab_navigation_wraps` of Step 1 (around lines 2021–2033) expects `right` on the settings tab to wrap to tab 0; on the settings tab left/right change the selected row's value (this plan's own decision 2 and its Settings section), so the implemented test drops the `right` → tab 0 step and ends with `assertEqual(tab, 4)`.

**Files:**
- Modify: `roms_dashboard/ui/state.py`
- Modify: `roms_dashboard/ui/views.py` (only the loop of `_draw_tabs`)
- Modify: `tests/test_ui.py` (only the class `StateTests`)
- Create: `tests/test_state_settings.py`

**Interfaces:**
- Consumes: `roms_dashboard.settings.Settings`, `LANGUAGES`, `THEME_NAMES`; `roms_dashboard.ui.theme.get_theme`, `Theme`; `roms_dashboard.ui.i18n.tr`.
- Produces, in `roms_dashboard.ui.state`:
  - `TABS = ("overview", "systems", "storage", "scraping", "settings")`, `SETTINGS_TAB = 4`, `SETTINGS_ROWS = ("sync_on_start", "force_sync", "language", "theme")`
  - `DashboardState(snapshot, settings=None, overrides=None, sync_enabled=True)`
  - attributes: `settings` (effective), `sync_enabled`, `settings_row`, `pending_sync`, `settings_error`
  - `theme -> Theme`, `settings_dirty -> bool` (properties)
  - `tr(key, **params) -> str`, `tab_title(index) -> str`, `settings_to_save() -> Settings | None`, `mark_settings_saved(settings) -> None`
  - `handle_action(action)` understands `prev_view`, `next_view`, `left`, `right`, `up`, `down`, `accept`, `back`
  - everything that already existed (`SORT_KEYS`, `SORT_LABELS`, `SCRAPE_FILTERS`, `SCRAPE_FILTER_LABELS`, the animation clock, the per-tab selection, the sort and filter helpers) keeps its name and behavior

- [ ] **Step 1: Write the failing tests**

Create `tests/test_state_settings.py`:

```python
import unittest

from roms_dashboard.model import Snapshot
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui.state import SETTINGS_ROWS, SETTINGS_TAB, TABS, DashboardState
from roms_dashboard.ui.theme import THEMES


def make_state(**kwargs) -> DashboardState:
    return DashboardState(Snapshot(), **kwargs)


class SettingsStateTests(unittest.TestCase):
    def test_defaults(self):
        state = make_state()
        self.assertEqual(state.settings, Settings())
        self.assertIs(state.theme, THEMES["cyberpunk"])
        self.assertEqual(state.tr("status.scanning"), "SCANNING")
        self.assertEqual(state.tab_title(0), "Overview")
        self.assertEqual(state.tab_title(SETTINGS_TAB), "Settings")
        self.assertEqual(state.settings_row, 0)
        self.assertFalse(state.pending_sync)
        self.assertFalse(state.settings_dirty)
        self.assertEqual(state.settings_error, "")
        self.assertTrue(state.sync_enabled)

    def test_settings_and_overrides(self):
        loaded = Settings(language="fr", theme="matrix", sync_on_start=False)
        state = make_state(settings=loaded, overrides={"language": "es"})
        self.assertEqual(state.settings.language, "es")
        self.assertEqual(state.settings.theme, "matrix")
        self.assertFalse(state.settings.sync_on_start)
        self.assertIs(state.theme, THEMES["matrix"])
        # The loaded object is not mutated and the override is not saved.
        self.assertEqual(loaded.language, "fr")
        self.assertIsNone(state.settings_to_save())

    def test_unknown_override_names_are_ignored(self):
        state = make_state(overrides={"sync_on_start": "no"})
        self.assertTrue(state.settings.sync_on_start)

    def test_theme_follows_the_settings(self):
        state = make_state(settings=Settings(theme="game_boy"))
        self.assertIs(state.theme, THEMES["game_boy"])
        state.settings.theme = "matrix"
        self.assertIs(state.theme, THEMES["matrix"])

    def test_enter_settings_and_leave_with_back(self):
        state = make_state()
        state.set_tab(2)
        state.handle_action("next_view")
        state.handle_action("next_view")
        self.assertEqual(state.tab, SETTINGS_TAB)
        state.handle_action("back")
        self.assertEqual(state.tab, 3)  # the tab we came from
        state.handle_action("prev_view")
        state.handle_action("left")
        state.handle_action("right")
        self.assertEqual(state.tab, 2)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("back")
        self.assertEqual(state.tab, 2)

    def test_left_and_right_change_tabs_only_outside_settings(self):
        state = make_state()
        state.handle_action("right")
        self.assertEqual(state.tab, 1)
        state.set_tab(SETTINGS_TAB)
        state.handle_action("right")  # row 0: ON already, nothing changes
        self.assertEqual(state.tab, SETTINGS_TAB)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("left")  # row 0: OFF
        self.assertFalse(state.settings.sync_on_start)
        self.assertEqual(state.tab, SETTINGS_TAB)

    def test_row_index_is_clamped(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("up")
        self.assertEqual(state.settings_row, 0)
        for _ in range(10):
            state.handle_action("down")
        self.assertEqual(state.settings_row, len(SETTINGS_ROWS) - 1)
        self.assertEqual(
            SETTINGS_ROWS, ("sync_on_start", "force_sync", "language", "theme")
        )

    def test_toggle_row(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")
        self.assertFalse(state.settings.sync_on_start)
        self.assertTrue(state.settings_dirty)
        self.assertEqual(state.settings_to_save(), Settings(sync_on_start=False))
        state.handle_action("accept")
        self.assertTrue(state.settings.sync_on_start)
        # Back to the saved value: nothing to write.
        self.assertFalse(state.settings_dirty)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("right")
        self.assertFalse(state.settings_dirty)

    def test_language_row_cycles_and_wraps(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("down")
        state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "language")
        seen = [state.settings.language]
        for _ in range(len(LANGUAGES) - 1):
            state.handle_action("right")
            seen.append(state.settings.language)
        self.assertEqual(seen, list(LANGUAGES))
        state.handle_action("right")
        self.assertEqual(state.settings.language, "en")
        state.handle_action("left")
        self.assertEqual(state.settings.language, "de")
        self.assertEqual(state.settings_to_save(), Settings(language="de"))

    def test_theme_row_cycles_and_wraps(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        for _ in range(3):
            state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "theme")
        seen = [state.settings.theme]
        for _ in range(len(THEME_NAMES) - 1):
            state.handle_action("accept")
            seen.append(state.settings.theme)
        self.assertEqual(seen, list(THEME_NAMES))
        self.assertIs(state.theme, THEMES["game_boy"])
        state.handle_action("accept")
        self.assertEqual(state.settings.theme, "cyberpunk")

    def test_force_sync_row(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        state.handle_action("down")
        self.assertEqual(SETTINGS_ROWS[state.settings_row], "force_sync")
        state.handle_action("left")
        state.handle_action("right")
        self.assertFalse(state.pending_sync)
        self.assertIsNone(state.settings_to_save())
        state.handle_action("accept")
        self.assertTrue(state.pending_sync)
        self.assertIsNone(state.settings_to_save())

        busy = make_state()
        busy.set_tab(SETTINGS_TAB)
        busy.handle_action("down")
        busy.scanning = True
        busy.handle_action("accept")
        self.assertFalse(busy.pending_sync)

        demo = make_state(sync_enabled=False)
        demo.set_tab(SETTINGS_TAB)
        demo.handle_action("down")
        demo.handle_action("accept")
        self.assertFalse(demo.pending_sync)

    def test_save_keeps_overridden_fields_that_were_not_changed(self):
        loaded = Settings(language="fr", theme="matrix", sync_on_start=True)
        state = make_state(
            settings=loaded, overrides={"language": "es", "theme": "amber_crt"}
        )
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")  # sync_on_start -> False
        self.assertEqual(
            state.settings_to_save(),
            Settings(language="fr", theme="matrix", sync_on_start=False),
        )
        state.mark_settings_saved(state.settings_to_save())
        self.assertFalse(state.settings_dirty)
        self.assertIsNone(state.settings_to_save())

    def test_mark_settings_saved_clears_the_error(self):
        state = make_state()
        state.settings_error = "boom"
        state.set_tab(SETTINGS_TAB)
        state.handle_action("accept")
        state.mark_settings_saved(state.settings_to_save())
        self.assertEqual(state.settings_error, "")


if __name__ == "__main__":
    unittest.main()
```

In `tests/test_ui.py`, inside `StateTests`, replace `test_tab_navigation_wraps` with these three tests:

```python
    def test_tab_navigation_wraps(self):
        self.assertEqual(
            TABS, ("overview", "systems", "storage", "scraping", "settings")
        )
        self.assertEqual(self.state.tab, 0)
        self.state.handle_action("right")
        self.assertEqual(self.state.tab, 1)
        self.state.handle_action("left")
        self.state.handle_action("left")
        self.assertEqual(self.state.tab, 4)
        self.state.handle_action("right")
        self.assertEqual(self.state.tab, 0)

    def test_view_actions_switch_tabs(self):
        self.state.handle_action("next_view")
        self.assertEqual(self.state.tab, 1)
        self.state.handle_action("prev_view")
        self.state.handle_action("prev_view")
        self.assertEqual(self.state.tab, 4)
        self.state.handle_action("next_view")
        self.assertEqual(self.state.tab, 0)

    def test_accept_and_back_are_ignored_outside_settings(self):
        for tab in range(4):
            self.state.set_tab(tab)
            self.state.handle_action("accept")
            self.state.handle_action("back")
            self.assertEqual(self.state.tab, tab)
            self.assertFalse(self.state.pending_sync)
            self.assertIsNone(self.state.settings_to_save())
```

and in `test_selection_is_per_tab_and_empty_snapshot_safe` change `for tab in range(4):` to `for tab in range(5):`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_state_settings tests.test_ui -v`

Expected: FAIL (`TABS` is still the four English titles; the settings attributes and methods do not exist).

- [ ] **Step 3: Rewrite the state module**

Replace the whole content of `roms_dashboard/ui/state.py` with:

```python
"""Pure navigation/filter/settings state for the dashboard (no SDL imports)."""

from __future__ import annotations

import time
from dataclasses import replace

from .. import aggregate
from ..model import Snapshot, SystemStats
from ..settings import LANGUAGES, THEME_NAMES, Settings
from .i18n import tr
from .theme import Theme, get_theme

ANIM_DURATION_MS = 520
ANIM_STAGGER_MS = 32
ANIM_TOTAL_MS = 900

# Tab identifiers; the visible titles come from the catalog (tab.<id>).
TABS = ("overview", "systems", "storage", "scraping", "settings")
SETTINGS_TAB = TABS.index("settings")
# Rows of the settings window, top to bottom.
SETTINGS_ROWS = ("sync_on_start", "force_sync", "language", "theme")

SORT_KEYS = aggregate.SORT_KEYS
SORT_LABELS = {
    "games": "ROMs",
    "size": "Size",
    "name": "Name",
    "coverage": "Coverage",
}
SCRAPE_FILTERS = aggregate.SCRAPE_FILTERS
SCRAPE_FILTER_LABELS = {
    "all": "All",
    "complete": "Complete",
    "missing_image": "Missing images",
    "missing_desc": "Missing descriptions",
    "unlisted": "Unlisted",
}


class DashboardState:
    def __init__(
        self,
        snapshot: Snapshot,
        settings: Settings | None = None,
        overrides: dict[str, str] | None = None,
        sync_enabled: bool = True,
    ):
        self.snapshot = snapshot
        # What a save writes when nothing changed in the window.
        self._saved = replace(settings) if settings is not None else Settings()
        # Effective settings: the loaded ones plus the one-run overrides.
        self.settings = replace(self._saved)
        for name, value in (overrides or {}).items():
            if name in ("language", "theme"):
                setattr(self.settings, name, value)
        self._dirty_fields: set[str] = set()
        # False in --demo, where Force sync is disabled.
        self.sync_enabled = sync_enabled
        self.tab = 0
        self._prev_tab = 0
        self.sort_key = "games"
        self.ext_filter: str | None = None
        self.scrape_filter = "all"
        self._selection = {i: 0 for i in range(len(TABS))}
        self.scanning = False
        self.status_text = ""
        self.status_error = False
        self.anim_started: float | None = None
        # Settings window.
        self.settings_row = 0
        self.pending_sync = False
        self.settings_error = ""

    # ----- theme, language and saving -----

    @property
    def theme(self) -> Theme:
        return get_theme(self.settings.theme)

    def tr(self, key: str, **params: object) -> str:
        return tr(self.settings.language, key, **params)

    def tab_title(self, index: int) -> str:
        return self.tr(f"tab.{TABS[index]}")

    def settings_to_save(self) -> Settings | None:
        """The settings to write, or None when nothing changed in the window."""
        if not self._dirty_fields:
            return None
        pending = replace(
            self._saved,
            **{name: getattr(self.settings, name) for name in self._dirty_fields},
        )
        return pending if pending != self._saved else None

    @property
    def settings_dirty(self) -> bool:
        return self.settings_to_save() is not None

    def mark_settings_saved(self, settings: Settings) -> None:
        self._saved = replace(settings)
        self._dirty_fields.clear()
        self.settings_error = ""

    def _set(self, field: str, value: object) -> None:
        if getattr(self.settings, field) == value:
            return
        setattr(self.settings, field, value)
        self._dirty_fields.add(field)

    def _cycle(self, names: tuple[str, ...], field: str, delta: int) -> None:
        current = getattr(self.settings, field)
        index = names.index(current) if current in names else 0
        self._set(field, names[(index + delta) % len(names)])

    # ----- animation and data -----

    def start_animation(self, now: float | None = None) -> None:
        self.anim_started = time.monotonic() if now is None else now

    def is_animating(self, now: float | None = None) -> bool:
        if self.anim_started is None:
            return False
        current = time.monotonic() if now is None else now
        return (current - self.anim_started) * 1000.0 < ANIM_TOTAL_MS

    def update_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        if self.ext_filter and self.ext_filter not in self.extension_options:
            self.ext_filter = None
        for tab in range(len(TABS)):
            count = len(self._systems_for_tab(tab))
            self._selection[tab] = min(self._selection[tab], max(0, count - 1))

    # ----- navigation -----

    @property
    def selected(self) -> int:
        return self._selection[self.tab]

    @selected.setter
    def selected(self, value: int) -> None:
        count = len(self.current_systems())
        if count <= 0:
            self._selection[self.tab] = 0
        else:
            self._selection[self.tab] = max(0, min(int(value), count - 1))

    def set_tab(self, index: int) -> None:
        target = index % len(TABS)
        if target == SETTINGS_TAB and self.tab != SETTINGS_TAB:
            self._prev_tab = self.tab
        self.tab = target

    def _systems_for_tab(self, tab: int) -> list[SystemStats]:
        systems = self.snapshot.systems
        if tab == 1:
            ordered = aggregate.sort_systems(systems, self.sort_key, self.ext_filter)
            if self.ext_filter is not None:
                ordered = [
                    s
                    for s in ordered
                    if aggregate.system_games_for_ext(s, self.ext_filter) > 0
                ]
            return ordered
        if tab == 2:
            return aggregate.sort_systems(systems, "size")
        if tab == 3:
            return aggregate.sort_systems(
                systems, "coverage", filter_name=self.scrape_filter
            )
        return []

    def current_systems(self) -> list[SystemStats]:
        return self._systems_for_tab(self.tab)

    def selected_system(self) -> SystemStats | None:
        systems = self.current_systems()
        if not systems:
            return None
        return systems[min(self.selected, len(systems) - 1)]

    def move(self, delta: int) -> None:
        count = len(self.current_systems())
        if count <= 0:
            self._selection[self.tab] = 0
            return
        self._selection[self.tab] = max(
            0, min(self._selection[self.tab] + delta, count - 1)
        )

    # ----- sort and filters (kept for a future definition) -----

    def cycle_sort(self) -> None:
        idx = SORT_KEYS.index(self.sort_key)
        self.sort_key = SORT_KEYS[(idx + 1) % len(SORT_KEYS)]
        self._selection[self.tab] = 0

    @property
    def extension_options(self) -> list[str | None]:
        return [None] + aggregate.all_extensions(self.snapshot.systems)

    def cycle_extension(self) -> None:
        options = self.extension_options
        try:
            idx = options.index(self.ext_filter)
        except ValueError:
            idx = 0
        self.ext_filter = options[(idx + 1) % len(options)]
        self._selection[self.tab] = 0

    def clear_extension(self) -> None:
        self.ext_filter = None
        self._selection[self.tab] = 0

    def cycle_scrape_filter(self) -> None:
        idx = SCRAPE_FILTERS.index(self.scrape_filter)
        self.scrape_filter = SCRAPE_FILTERS[(idx + 1) % len(SCRAPE_FILTERS)]
        self._selection[self.tab] = 0

    # ----- actions -----

    def handle_action(self, action: str) -> None:
        if action == "prev_view":
            self.set_tab(self.tab - 1)
        elif action == "next_view":
            self.set_tab(self.tab + 1)
        elif self.tab == SETTINGS_TAB:
            self._handle_settings_action(action)
        elif action == "left":
            self.set_tab(self.tab - 1)
        elif action == "right":
            self.set_tab(self.tab + 1)
        elif action == "up":
            self.move(-1)
        elif action == "down":
            self.move(1)
        # accept and back are ignored outside the settings tab. The
        # face-button actions (sort, extension filter, scrape filter) are
        # not defined yet: no button is bound to them and the views do not
        # advertise them. The cycle_* helpers stay available for a future
        # definition.

    def _handle_settings_action(self, action: str) -> None:
        row = SETTINGS_ROWS[self.settings_row]
        if action == "up":
            self.settings_row = max(0, self.settings_row - 1)
        elif action == "down":
            self.settings_row = min(len(SETTINGS_ROWS) - 1, self.settings_row + 1)
        elif action == "left":
            self._change_row(row, -1)
        elif action == "right":
            self._change_row(row, 1)
        elif action == "accept":
            self._accept_row(row)
        elif action == "back":
            self.set_tab(self._prev_tab)

    def _change_row(self, row: str, delta: int) -> None:
        if row == "sync_on_start":
            self._set("sync_on_start", delta > 0)
        elif row == "language":
            self._cycle(LANGUAGES, "language", delta)
        elif row == "theme":
            self._cycle(THEME_NAMES, "theme", delta)
        # "force_sync": left and right do nothing.

    def _accept_row(self, row: str) -> None:
        if row == "sync_on_start":
            self._set("sync_on_start", not self.settings.sync_on_start)
        elif row == "force_sync":
            if self.sync_enabled and not self.scanning:
                self.pending_sync = True
        else:
            self._change_row(row, 1)
```

- [ ] **Step 4: Make the tab strip use the translated titles**

In `roms_dashboard/ui/views.py`, in `_draw_tabs`, change the loop header

```python
    for idx, title in enumerate(state_mod.TABS):
```

to

```python
    for idx in range(len(state_mod.TABS)):
```

and add, right before the line `color = CYAN if active else MUTED`:

```python
        title = state.tab_title(idx)
```

Nothing else in `views.py` changes in this task.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_state_settings tests.test_ui tests.test_views -v`

Expected: all tests pass. (`tests/test_views.py` still renders four tabs; the fifth gets its renderer in T13.)

- [ ] **Step 6: Hand off**

Report the files changed and the test results. Do not run git.

---

### Task 7: Spanish catalog

> **Execution note (2026-12-16).** The `tests/test_locale_es.py` block of Step 1 (around lines 2395–2414) shows `import re`, `PLACEHOLDER`, `placeholders()` and `test_same_placeholders_as_english`; the four `tests/test_locale_*.py` files do not carry them.
> By the human's decision they were trimmed to 24 lines each, because `tests/test_i18n.py` already asserts the placeholders; the key-set, empty-string and spot-check tests are kept.
> The same deviation applies to the blocks of Tasks 8, 9 and 10.

**Files:**
- Create: `roms_dashboard/ui/locales/es.py`
- Create: `tests/test_locale_es.py`

**Interfaces:**
- Consumes: `roms_dashboard.ui.locales.en.STRINGS` and `roms_dashboard.ui.i18n` (T5).
- Produces: `roms_dashboard/ui/locales/es.py` with `STRINGS`: the same 71 keys and the same placeholders as English.

- [ ] **Step 1: Write the failing test**

Create `tests/test_locale_es.py`:

```python
import re
import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


class SpanishCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["es"]), set(en.STRINGS))

    def test_same_placeholders_as_english(self):
        for key, text in STRINGS["es"].items():
            self.assertEqual(placeholders(text), placeholders(en.STRINGS[key]), key)

    def test_no_empty_strings(self):
        for key, text in STRINGS["es"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("es", "status.synced", stamp="23:59"), "SINCRONIZADO 23:59")
        self.assertEqual(tr("es", "tab.settings"), "Ajustes")
        self.assertEqual(tr("es", "settings.on"), "SÍ")
        self.assertEqual(tr("es", "systems.name_unconfigured", name="x"), "x · no configurado")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_locale_es -v`

Expected: FAIL (`STRINGS["es"]` is empty: the module does not exist).

- [ ] **Step 3: Write the catalog**

Create `roms_dashboard/ui/locales/es.py` with exactly these values (keep `ROMs`, `Scraping`, `Gamelist`, `/userdata` and every placeholder as they are):

```python
"""Spanish catalog."""

from __future__ import annotations

STRINGS = {
    # Header status chip
    "status.scanning": "ESCANEANDO",
    "status.error": "ERROR DE ESCANEO",
    "status.synced": "SINCRONIZADO {stamp}",
    "status.no_data": "SIN DATOS",
    # Tab strip
    "tab.overview": "Resumen",
    "tab.systems": "Sistemas",
    "tab.storage": "Almacenamiento",
    "tab.scraping": "Scraping",
    "tab.settings": "Ajustes",
    # Footer hints
    "hint.view": "Vista",
    "hint.move": "Mover",
    "hint.exit": "Salir",
    "hint.change": "Cambiar",
    "hint.select": "Elegir",
    "hint.back": "Atrás",
    # Shared labels
    "common.roms": "ROMs",
    "common.count_of": "{count} de {total}",
    "common.of_size": "de {size}",
    "common.sys_count": "{count} SIS",
    "common.no_systems": "No se encontraron sistemas",
    "common.no_selection": "Sin selección",
    "common.extensions": "Extensiones",
    "common.count_size": "{count} · {size}",
    # Overview cards
    "card.roms.sub": "en {systems} sistemas",
    "card.systems": "Sistemas",
    "card.systems.sub": "con ROMs",
    "card.rom_size": "Tamaño de ROMs",
    "card.rom_size.sub": "archivos de juego",
    "card.free_space": "Espacio libre",
    "card.free_space.sub": "{pct} de {size}",
    # Overview panels
    "overview.scrape_coverage": "Cobertura de scraping",
    "overview.image": "imagen",
    "overview.with_image": "Con imagen",
    "overview.with_description": "Con descripción",
    "overview.space_on": "Espacio en /userdata",
    "overview.free": "Libre: {size}",
    "overview.gamelist_detail": "Gamelist: {entries} · Sin listar: {unlisted}",
    "overview.top_systems": "Sistemas con más ROMs",
    "overview.no_roms": "No se encontraron ROMs",
    # Systems view
    "systems.title": "Sistemas",
    "systems.column.system": "SISTEMA",
    "systems.name": "{name}",
    "systems.name_unconfigured": "{name} · no configurado",
    "systems.roms_size": "ROMs · {size}",
    "systems.scraping": "Scraping",
    "systems.image_ratio": "Imagen  {count}/{total}",
    "systems.description_ratio": "Descripción  {count}/{total}",
    "systems.unlisted": "SIN LISTAR",
    "systems.ghosts": "FANTASMAS",
    # Storage view
    "storage.title": "Almacenamiento en /userdata",
    "storage.used": "Usado {used}",
    "storage.free": "Libre",
    "storage.size_by_system": "Tamaño por sistema",
    "storage.none": "Sin datos de almacenamiento",
    "storage.roms_size": "{games} ROMs · {size}",
    # Scraping view
    "scraping.title": "Cobertura de scraping",
    "scraping.total": "{games} ROMs",
    "scraping.image": "Imagen",
    "scraping.description": "Descripción",
    "scraping.coverage_by_system": "Cobertura por sistema",
    "scraping.column.system": "Sistema",
    # Settings window
    "settings.title": "AJUSTES",
    "settings.sync_on_start": "Sincronizar al iniciar",
    "settings.force_sync": "Forzar sincronización",
    "settings.language": "Idioma",
    "settings.theme": "Tema",
    "settings.on": "SÍ",
    "settings.off": "NO",
    "settings.sync_now": "SINCRONIZAR AHORA",
    "settings.unavailable": "N/D",
    "settings.save_error": "No se pudieron guardar los ajustes",
}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_locale_es tests.test_i18n -v`

Expected: all tests pass. `test_catalogs_share_keys_and_placeholders` now checks Spanish against English, and the glyph and layout tests now cover the Spanish strings.

- [ ] **Step 5: Hand off**

Report the two files created and the test results. Do not run git.

---

### Task 8: French catalog

> **Execution note (2026-12-16).** Line 2619 shows `"tab.scraping": "Scrapage"`; the French catalog uses `"Scraping"`, like every other language (human decision, fix round 1).
> The `tests/test_locale_fr.py` block of Step 1 was trimmed like the Spanish one: see the note on Task 7.

**Files:**
- Create: `roms_dashboard/ui/locales/fr.py`
- Create: `tests/test_locale_fr.py`

**Interfaces:**
- Consumes: `roms_dashboard.ui.locales.en.STRINGS` and `roms_dashboard.ui.i18n` (T5).
- Produces: `roms_dashboard/ui/locales/fr.py` with `STRINGS`: the same 71 keys and the same placeholders as English.

- [ ] **Step 1: Write the failing test**

Create `tests/test_locale_fr.py`:

```python
import re
import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


class FrenchCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["fr"]), set(en.STRINGS))

    def test_same_placeholders_as_english(self):
        for key, text in STRINGS["fr"].items():
            self.assertEqual(placeholders(text), placeholders(en.STRINGS[key]), key)

    def test_no_empty_strings(self):
        for key, text in STRINGS["fr"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("fr", "status.synced", stamp="23:59"), "SYNCHRONISÉ 23:59")
        self.assertEqual(tr("fr", "tab.settings"), "Réglages")
        self.assertEqual(tr("fr", "settings.on"), "OUI")
        self.assertEqual(tr("fr", "systems.name_unconfigured", name="x"), "x · non configuré")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_locale_fr -v`

Expected: FAIL (`STRINGS["fr"]` is empty: the module does not exist).

- [ ] **Step 3: Write the catalog**

Create `roms_dashboard/ui/locales/fr.py` with exactly these values (keep `ROMs`, `Scraping`, `Gamelist`, `/userdata` and every placeholder as they are):

```python
"""French catalog."""

from __future__ import annotations

STRINGS = {
    # Header status chip
    "status.scanning": "ANALYSE",
    "status.error": "ERREUR D'ANALYSE",
    "status.synced": "SYNCHRONISÉ {stamp}",
    "status.no_data": "PAS DE DONNÉES",
    # Tab strip
    "tab.overview": "Aperçu",
    "tab.systems": "Systèmes",
    "tab.storage": "Stockage",
    "tab.scraping": "Scrapage",
    "tab.settings": "Réglages",
    # Footer hints
    "hint.view": "Vue",
    "hint.move": "Déplacer",
    "hint.exit": "Quitter",
    "hint.change": "Modifier",
    "hint.select": "Choisir",
    "hint.back": "Retour",
    # Shared labels
    "common.roms": "ROMs",
    "common.count_of": "{count} sur {total}",
    "common.of_size": "sur {size}",
    "common.sys_count": "{count} SYS",
    "common.no_systems": "Aucun système trouvé",
    "common.no_selection": "Aucune sélection",
    "common.extensions": "Extensions",
    "common.count_size": "{count} · {size}",
    # Overview cards
    "card.roms.sub": "sur {systems} systèmes",
    "card.systems": "Systèmes",
    "card.systems.sub": "avec des ROMs",
    "card.rom_size": "Taille des ROMs",
    "card.rom_size.sub": "fichiers de jeu",
    "card.free_space": "Espace libre",
    "card.free_space.sub": "{pct} sur {size}",
    # Overview panels
    "overview.scrape_coverage": "Couverture du scraping",
    "overview.image": "image",
    "overview.with_image": "Avec image",
    "overview.with_description": "Avec description",
    "overview.space_on": "Espace sur /userdata",
    "overview.free": "Libre : {size}",
    "overview.gamelist_detail": "Gamelist : {entries} · Non listés : {unlisted}",
    "overview.top_systems": "Systèmes avec le plus de ROMs",
    "overview.no_roms": "Aucune ROM trouvée",
    # Systems view
    "systems.title": "Systèmes",
    "systems.column.system": "SYSTÈME",
    "systems.name": "{name}",
    "systems.name_unconfigured": "{name} · non configuré",
    "systems.roms_size": "ROMs · {size}",
    "systems.scraping": "Scraping",
    "systems.image_ratio": "Image  {count}/{total}",
    "systems.description_ratio": "Description  {count}/{total}",
    "systems.unlisted": "NON LISTÉS",
    "systems.ghosts": "FANTÔMES",
    # Storage view
    "storage.title": "Stockage sur /userdata",
    "storage.used": "Utilisé {used}",
    "storage.free": "Libre",
    "storage.size_by_system": "Taille par système",
    "storage.none": "Aucune donnée de stockage",
    "storage.roms_size": "{games} ROMs · {size}",
    # Scraping view
    "scraping.title": "Couverture du scraping",
    "scraping.total": "{games} ROMs",
    "scraping.image": "Image",
    "scraping.description": "Description",
    "scraping.coverage_by_system": "Couverture par système",
    "scraping.column.system": "Système",
    # Settings window
    "settings.title": "RÉGLAGES",
    "settings.sync_on_start": "Synchroniser au démarrage",
    "settings.force_sync": "Forcer la synchronisation",
    "settings.language": "Langue",
    "settings.theme": "Thème",
    "settings.on": "OUI",
    "settings.off": "NON",
    "settings.sync_now": "SYNCHRONISER",
    "settings.unavailable": "N/D",
    "settings.save_error": "Impossible d'enregistrer les réglages",
}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_locale_fr tests.test_i18n -v`

Expected: all tests pass.

- [ ] **Step 5: Hand off**

Report the two files created and the test results. Do not run git.

---

### Task 9: Italian catalog

> **Execution note (2026-12-16).** The `tests/test_locale_it.py` block of Step 1 was trimmed like the Spanish one: see the note on Task 7.
>
> **Execution note (2026-12-16).** The catalog block of Step 1 shows `"overview.image": "immagine"`; the shipped catalog has `"imm."`. The whole-branch review measured `immagine` at 56 px against the hole of the coverage donut (radius 27), where the caption crossed the ring; the abbreviation keeps it inside, and `overview.with_image` still says `Con immagine`.

**Files:**
- Create: `roms_dashboard/ui/locales/it.py`
- Create: `tests/test_locale_it.py`

**Interfaces:**
- Consumes: `roms_dashboard.ui.locales.en.STRINGS` and `roms_dashboard.ui.i18n` (T5).
- Produces: `roms_dashboard/ui/locales/it.py` with `STRINGS`: the same 71 keys and the same placeholders as English.

- [ ] **Step 1: Write the failing test**

Create `tests/test_locale_it.py`:

```python
import re
import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


class ItalianCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["it"]), set(en.STRINGS))

    def test_same_placeholders_as_english(self):
        for key, text in STRINGS["it"].items():
            self.assertEqual(placeholders(text), placeholders(en.STRINGS[key]), key)

    def test_no_empty_strings(self):
        for key, text in STRINGS["it"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("it", "status.synced", stamp="23:59"), "SINCRONIZZATO 23:59")
        self.assertEqual(tr("it", "tab.settings"), "Impostazioni")
        self.assertEqual(tr("it", "settings.on"), "SÌ")
        self.assertEqual(tr("it", "systems.name_unconfigured", name="x"), "x · non configurato")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_locale_it -v`

Expected: FAIL (`STRINGS["it"]` is empty: the module does not exist).

- [ ] **Step 3: Write the catalog**

Create `roms_dashboard/ui/locales/it.py` with exactly these values (keep `ROMs`, `Scraping`, `Gamelist`, `/userdata` and every placeholder as they are):

```python
"""Italian catalog."""

from __future__ import annotations

STRINGS = {
    # Header status chip
    "status.scanning": "SCANSIONE",
    "status.error": "ERRORE DI SCANSIONE",
    "status.synced": "SINCRONIZZATO {stamp}",
    "status.no_data": "NESSUN DATO",
    # Tab strip
    "tab.overview": "Panoramica",
    "tab.systems": "Sistemi",
    "tab.storage": "Archiviazione",
    "tab.scraping": "Scraping",
    "tab.settings": "Impostazioni",
    # Footer hints
    "hint.view": "Vista",
    "hint.move": "Muovi",
    "hint.exit": "Esci",
    "hint.change": "Cambia",
    "hint.select": "Seleziona",
    "hint.back": "Indietro",
    # Shared labels
    "common.roms": "ROMs",
    "common.count_of": "{count} di {total}",
    "common.of_size": "di {size}",
    "common.sys_count": "{count} SIS",
    "common.no_systems": "Nessun sistema trovato",
    "common.no_selection": "Nessuna selezione",
    "common.extensions": "Estensioni",
    "common.count_size": "{count} · {size}",
    # Overview cards
    "card.roms.sub": "su {systems} sistemi",
    "card.systems": "Sistemi",
    "card.systems.sub": "con ROMs",
    "card.rom_size": "Dimensione ROM",
    "card.rom_size.sub": "file di gioco",
    "card.free_space": "Spazio libero",
    "card.free_space.sub": "{pct} di {size}",
    # Overview panels
    "overview.scrape_coverage": "Copertura dello scraping",
    "overview.image": "immagine",
    "overview.with_image": "Con immagine",
    "overview.with_description": "Con descrizione",
    "overview.space_on": "Spazio su /userdata",
    "overview.free": "Libero: {size}",
    "overview.gamelist_detail": "Gamelist: {entries} · Non elencati: {unlisted}",
    "overview.top_systems": "Sistemi con più ROMs",
    "overview.no_roms": "Nessuna ROM trovata",
    # Systems view
    "systems.title": "Sistemi",
    "systems.column.system": "SISTEMA",
    "systems.name": "{name}",
    "systems.name_unconfigured": "{name} · non configurato",
    "systems.roms_size": "ROMs · {size}",
    "systems.scraping": "Scraping",
    "systems.image_ratio": "Immagine  {count}/{total}",
    "systems.description_ratio": "Descrizione  {count}/{total}",
    "systems.unlisted": "NON ELENCATI",
    "systems.ghosts": "FANTASMI",
    # Storage view
    "storage.title": "Archiviazione su /userdata",
    "storage.used": "Usato {used}",
    "storage.free": "Libero",
    "storage.size_by_system": "Dimensione per sistema",
    "storage.none": "Nessun dato di archiviazione",
    "storage.roms_size": "{games} ROMs · {size}",
    # Scraping view
    "scraping.title": "Copertura dello scraping",
    "scraping.total": "{games} ROMs",
    "scraping.image": "Immagine",
    "scraping.description": "Descrizione",
    "scraping.coverage_by_system": "Copertura per sistema",
    "scraping.column.system": "Sistema",
    # Settings window
    "settings.title": "IMPOSTAZIONI",
    "settings.sync_on_start": "Sincronizza all'avvio",
    "settings.force_sync": "Forza sincronizzazione",
    "settings.language": "Lingua",
    "settings.theme": "Tema",
    "settings.on": "SÌ",
    "settings.off": "NO",
    "settings.sync_now": "SINCRONIZZA ORA",
    "settings.unavailable": "N/D",
    "settings.save_error": "Impossibile salvare le impostazioni",
}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_locale_it tests.test_i18n -v`

Expected: all tests pass.

- [ ] **Step 5: Hand off**

Report the two files created and the test results. Do not run git.

---

### Task 10: German catalog

> **Execution note (2026-12-16).** The `tests/test_locale_de.py` block of Step 1 was trimmed like the Spanish one: see the note on Task 7.
>
> **Execution note (2026-12-16).** The catalog block of Step 1 shows `"overview.gamelist_detail": "Gamelist: {entries} · Nicht gelistet: {unlisted}"`; the shipped catalog has `Ungelistet:`. With five digits of entries and four of unlisted the planned line is 280 px against the 276 px the overview panel leaves, and `fit_text` cut the unlisted count to `1.2…`; the shorter label is 252 px.

**Files:**
- Create: `roms_dashboard/ui/locales/de.py`
- Create: `tests/test_locale_de.py`

**Interfaces:**
- Consumes: `roms_dashboard.ui.locales.en.STRINGS` and `roms_dashboard.ui.i18n` (T5).
- Produces: `roms_dashboard/ui/locales/de.py` with `STRINGS`: the same 71 keys and the same placeholders as English.

- [ ] **Step 1: Write the failing test**

Create `tests/test_locale_de.py`:

```python
import re
import unittest

from roms_dashboard.ui.i18n import STRINGS, tr
from roms_dashboard.ui.locales import en

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


class GermanCatalogTests(unittest.TestCase):
    def test_same_keys_as_english(self):
        self.assertEqual(set(STRINGS["de"]), set(en.STRINGS))

    def test_same_placeholders_as_english(self):
        for key, text in STRINGS["de"].items():
            self.assertEqual(placeholders(text), placeholders(en.STRINGS[key]), key)

    def test_no_empty_strings(self):
        for key, text in STRINGS["de"].items():
            self.assertTrue(text.strip(), key)

    def test_spot_checks(self):
        self.assertEqual(tr("de", "status.synced", stamp="23:59"), "SYNCHRONISIERT 23:59")
        self.assertEqual(tr("de", "tab.settings"), "Einstellungen")
        self.assertEqual(tr("de", "settings.on"), "AN")
        self.assertEqual(tr("de", "systems.name_unconfigured", name="x"), "x · nicht konfiguriert")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python3 -m unittest tests.test_locale_de -v`

Expected: FAIL (`STRINGS["de"]` is empty: the module does not exist).

- [ ] **Step 3: Write the catalog**

Create `roms_dashboard/ui/locales/de.py` with exactly these values (keep `ROMs`, `Scraping`, `Gamelist`, `/userdata` and every placeholder as they are):

```python
"""German catalog."""

from __future__ import annotations

STRINGS = {
    # Header status chip
    "status.scanning": "SCAN LÄUFT",
    "status.error": "SCAN-FEHLER",
    "status.synced": "SYNCHRONISIERT {stamp}",
    "status.no_data": "KEINE DATEN",
    # Tab strip
    "tab.overview": "Übersicht",
    "tab.systems": "Systeme",
    "tab.storage": "Speicher",
    "tab.scraping": "Scraping",
    "tab.settings": "Einstellungen",
    # Footer hints
    "hint.view": "Ansicht",
    "hint.move": "Bewegen",
    "hint.exit": "Beenden",
    "hint.change": "Ändern",
    "hint.select": "Auswählen",
    "hint.back": "Zurück",
    # Shared labels
    "common.roms": "ROMs",
    "common.count_of": "{count} von {total}",
    "common.of_size": "von {size}",
    "common.sys_count": "{count} SYS",
    "common.no_systems": "Keine Systeme gefunden",
    "common.no_selection": "Keine Auswahl",
    "common.extensions": "Erweiterungen",
    "common.count_size": "{count} · {size}",
    # Overview cards
    "card.roms.sub": "auf {systems} Systemen",
    "card.systems": "Systeme",
    "card.systems.sub": "mit ROMs",
    "card.rom_size": "ROM-Größe",
    "card.rom_size.sub": "Spieldateien",
    "card.free_space": "Freier Speicher",
    "card.free_space.sub": "{pct} von {size}",
    # Overview panels
    "overview.scrape_coverage": "Scraping-Abdeckung",
    "overview.image": "Bild",
    "overview.with_image": "Mit Bild",
    "overview.with_description": "Mit Beschreibung",
    "overview.space_on": "Speicher auf /userdata",
    "overview.free": "Frei: {size}",
    "overview.gamelist_detail": "Gamelist: {entries} · Nicht gelistet: {unlisted}",
    "overview.top_systems": "Systeme mit den meisten ROMs",
    "overview.no_roms": "Keine ROMs gefunden",
    # Systems view
    "systems.title": "Systeme",
    "systems.column.system": "SYSTEM",
    "systems.name": "{name}",
    "systems.name_unconfigured": "{name} · nicht konfiguriert",
    "systems.roms_size": "ROMs · {size}",
    "systems.scraping": "Scraping",
    "systems.image_ratio": "Bild  {count}/{total}",
    "systems.description_ratio": "Beschreibung  {count}/{total}",
    "systems.unlisted": "NICHT GELISTET",
    "systems.ghosts": "GEISTER",
    # Storage view
    "storage.title": "Speicher auf /userdata",
    "storage.used": "Belegt {used}",
    "storage.free": "Frei",
    "storage.size_by_system": "Größe nach System",
    "storage.none": "Keine Speicherdaten",
    "storage.roms_size": "{games} ROMs · {size}",
    # Scraping view
    "scraping.title": "Scraping-Abdeckung",
    "scraping.total": "{games} ROMs",
    "scraping.image": "Bild",
    "scraping.description": "Beschreibung",
    "scraping.coverage_by_system": "Abdeckung nach System",
    "scraping.column.system": "System",
    # Settings window
    "settings.title": "EINSTELLUNGEN",
    "settings.sync_on_start": "Beim Start synchronisieren",
    "settings.force_sync": "Synchronisation erzwingen",
    "settings.language": "Sprache",
    "settings.theme": "Design",
    "settings.on": "AN",
    "settings.off": "AUS",
    "settings.sync_now": "JETZT SYNCHRONISIEREN",
    "settings.unavailable": "N/V",
    "settings.save_error": "Einstellungen konnten nicht gespeichert werden",
}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_locale_de tests.test_i18n -v`

Expected: all tests pass.

- [ ] **Step 5: Hand off**

Report the two files created and the test results. Do not run git.

---

## Wave 4

### Task 11: Theme pass in views

> **Execution note (2026-12-16).** The guard of the Step 5 script (line 3408) inserts a second theme argument into the existing call `_paint_background(canvas, t)`; the implementer corrected it, and Tasks 12 and 13 use replacement tables instead of that script.
> The task's run was cut off by the one-hour limit of background tasks after Steps 1–8 and resumed; the default cyberpunk frames are byte-identical to the previous version (15 frames, 0 differing pixels).

**Files:**
- Modify: `roms_dashboard/ui/views.py`
- Modify: `tests/test_views.py`
- Modify: `tests/test_app.py`
- Modify: `roms_dashboard/cli.py` (the two `Canvas(...)` calls)

**Interfaces:**
- Consumes: `roms_dashboard.ui.theme.Theme`, `mix` (T4); `state.theme` (T6).
- Produces: no module-level color constant remains in `views.py`. Every drawing helper takes the theme as its second positional argument:
  - `_panel(canvas, t, x, y, w, h, accent=None, fill=None, border=None, cut=9)`
  - `_chip(canvas, t, x, y, text, color=None, font="small", fill=None, pad=5) -> int`
  - `_divider(canvas, t, x, y, w, color=None)`
  - `_neon_bar_base(canvas, t, x, y, w, h, color)`, `_neon_bar_fill(canvas, t, x, y, w, h, fraction, color, segment=10)`, `_neon_bar(canvas, t, x, y, w, h, fraction, color, segment=10)`
  - `_anim_bar(canvas, t, state, now, x, y, w, h, target, color, segment=10, delay=0.0)`, `_anim_donut(canvas, t, state, now, cx, cy, r_out, r_in, target, color, delay=0.0)`
  - `_scrollbar(canvas, t, x, y, h, visible, total, offset, color=None)`
  - `_paint_background(canvas, t)`, `_draw_background(canvas, t)` (cache key `(t.name, width, height)`)
  - `_draw_keycap(canvas, t, x, y, key, color=None) -> int`, `_empty_message(canvas, t, x, y, w, h, text)`, `_card(canvas, t, x, y, w, h, label, value, sub, color)`
  - the defaults that were colors become `None` and are resolved from `t`
  - `views.mix` is the function imported from `.theme`; `_frame_key` includes `state.theme.name`; the renderers keep their English text until T12

- [ ] **Step 1: Update the tests**

In `tests/test_views.py` and `tests/test_app.py`, replace every `views.BG` with `state.theme.bg` (10 places in `test_views.py`, 4 in `test_app.py`; every one of them is inside a test that has a `state` variable).

In `tests/test_views.py`, add to the imports:

```python
from roms_dashboard.settings import THEME_NAMES, Settings
from roms_dashboard.ui.theme import THEMES
```

and add these tests to `ViewsTests`:

```python
    def test_every_theme_renders_every_tab(self):
        snap = rich_snapshot()
        for theme_name in THEME_NAMES:
            state = DashboardState(snap, settings=Settings(theme=theme_name))
            for tab in range(4):
                state.set_tab(tab)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                colors = {
                    tuple(canvas.buffer[i : i + 3])
                    for i in range(0, len(canvas.buffer), 3 * 97)
                }
                self.assertGreater(len(colors), 5, f"{theme_name} tab {tab}")
                # Pixel (0, 0) is the first grid line of the background.
                self.assertEqual(
                    tuple(canvas.buffer[0:3]), state.theme.bg_grid, theme_name
                )

    def test_theme_change_changes_the_frame(self):
        state = DashboardState(rich_snapshot())
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        cyberpunk = bytes(canvas.buffer)
        state.settings.theme = "matrix"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), cyberpunk)

    def test_background_cache_is_keyed_by_theme(self):
        canvas = Canvas(640, 480)
        views._draw_background(canvas, THEMES["cyberpunk"])
        cyberpunk = bytes(canvas.buffer)
        views._draw_background(canvas, THEMES["matrix"])
        matrix = bytes(canvas.buffer)
        self.assertNotEqual(cyberpunk, matrix)
        self.assertEqual(tuple(canvas.buffer[0:3]), THEMES["matrix"].bg_grid)
        views._draw_background(canvas, THEMES["cyberpunk"])
        self.assertEqual(bytes(canvas.buffer), cyberpunk)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_views tests.test_app -v`

Expected: FAIL in `test_theme_change_changes_the_frame` (the frame does not change) and in `test_background_cache_is_keyed_by_theme` (`_draw_background() takes 1 positional argument but 2 were given`).

- [ ] **Step 3: Replace the header and the helpers by hand**

In `roms_dashboard/ui/views.py`:

1. Change the module docstring to `"""Dashboard views drawn on the 640x480 software Canvas."""` and the imports to:

```python
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from .. import aggregate
from ..model import SystemStats
from . import state as state_mod
from .canvas import Canvas, Color
from .format import format_int, format_pct, format_size
from .state import DashboardState
from .theme import Theme, mix
```

2. Delete the whole palette block: from the comment `# Core palette: abyss base ...` through `CARD_ACCENTS = (CYAN, MAGENTA, VIOLET, LIME)`, and the old `def mix(...)` (it now comes from `.theme`). Keep `WIDTH`, `HEIGHT`, `MARGIN`, `TOP`, `BOTTOM`.

3. Delete the old line `_BG_CACHE: dict[tuple[int, int], bytes] = {}` (the new one is in the block below). Replace the helpers `_panel`, `_chip`, `_divider`, `_neon_bar_base`, `_neon_bar_fill`, `_neon_bar`, `_anim_bar`, `_anim_donut`, `_scrollbar`, `_paint_background`, `_draw_background`, `_draw_keycap`, `_empty_message` and `_card` with:

```python
def _panel(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    accent: Color | None = None,
    fill: Color | None = None,
    border: Color | None = None,
    cut: int = 9,
) -> None:
    _chamfer_fill(canvas, x, y, w, h, cut, border if border is not None else t.border)
    _chamfer_fill(
        canvas,
        x + 1,
        y + 1,
        w - 2,
        h - 2,
        max(1, cut - 1),
        fill if fill is not None else t.panel,
    )
    if accent is not None:
        canvas.fill_rect(x + 4, y, min(48, max(12, w // 4)), 2, accent)


def _chip(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    text: str,
    color: Color | None = None,
    font: str = "small",
    fill: Color | None = None,
    pad: int = 5,
) -> int:
    color = t.cyan if color is None else color
    fill = t.panel_deep if fill is None else fill
    width = canvas.text_width(text, font) + 2 * pad
    height = 17
    _chamfer_fill(canvas, x, y, width, height, 3, mix(t.bg, color, 0.55))
    _chamfer_fill(canvas, x + 1, y + 1, width - 2, height - 2, 2, fill)
    canvas.draw_text(x + pad, y + 1, text, color, font)
    return width


def _divider(
    canvas: Canvas, t: Theme, x: int, y: int, w: int, color: Color | None = None
) -> None:
    color = t.border if color is None else color
    canvas.hline(x, y, w, color)
    if w > 24:
        canvas.fill_rect(x, y, min(18, w), 1, mix(color, t.cyan, 0.55))


def _neon_bar_base(
    canvas: Canvas, t: Theme, x: int, y: int, w: int, h: int, color: Color
) -> None:
    canvas.rect(x - 1, y - 1, w + 2, h + 2, mix(t.bg, color, 0.24))
    canvas.fill_rect(x, y, w, h, t.panel_deep)
    canvas.rect(x, y, w, h, mix(t.border, color, 0.25))


def _neon_bar_fill(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    fraction: float,
    color: Color,
    segment: int = 10,
) -> None:
    fraction = max(0.0, min(1.0, fraction))
    inner_h = max(1, h - 2)
    fill_w = int(round((w - 2) * fraction))
    if fraction > 0 and fill_w < 1:
        fill_w = 1
    if fill_w > 0:
        canvas.fill_rect(x + 1, y + 1, fill_w, inner_h, color)
        if inner_h >= 2:
            canvas.fill_rect(x + 1, y + 1, fill_w, 1, mix(color, t.text, 0.55))
            canvas.fill_rect(x + 1, y + h - 2, fill_w, 1, mix(color, t.bg, 0.35))
        if fill_w >= 2:
            canvas.fill_rect(x + fill_w - 1, y + 1, 2, inner_h, mix(color, t.text, 0.35))
        if segment and w >= segment * 2:
            for tx in range(x + segment, x + w - 1, segment):
                if tx < x + 1 + fill_w - 1:
                    canvas.vline(tx, y + 1, inner_h, t.panel_deep)


def _neon_bar(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    fraction: float,
    color: Color,
    segment: int = 10,
) -> None:
    _neon_bar_base(canvas, t, x, y, w, h, color)
    _neon_bar_fill(canvas, t, x, y, w, h, fraction, color, segment)


def _anim_bar(
    canvas: Canvas,
    t: Theme,
    state: DashboardState,
    now: float,
    x: int,
    y: int,
    w: int,
    h: int,
    target: float,
    color: Color,
    segment: int = 10,
    delay: float = 0.0,
) -> None:
    if _CTX is not None:
        _neon_bar_base(canvas, t, x, y, w, h, color)
        _CTX["bars"].append(_AnimGeometry(x, y, w, h, target, color, segment, delay))
    else:
        _neon_bar(
            canvas, t, x, y, w, h, target * _anim(state, now, delay), color, segment
        )


def _anim_donut(
    canvas: Canvas,
    t: Theme,
    state: DashboardState,
    now: float,
    cx: float,
    cy: float,
    r_out: float,
    r_in: float,
    target: float,
    color: Color,
    delay: float = 0.0,
) -> None:
    if _CTX is not None:
        canvas.draw_donut(cx, cy, r_out, r_in, 1.0, t.panel_deep, None)
        _CTX["donuts"].append(
            _DonutGeometry(cx, cy, r_out, r_in, target, color, delay)
        )
    else:
        canvas.draw_donut(
            cx, cy, r_out, r_in, target * _anim(state, now, delay), color, t.panel_deep
        )


def _scrollbar(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    h: int,
    visible: int,
    total: int,
    offset: int,
    color: Color | None = None,
) -> None:
    color = t.cyan if color is None else color
    canvas.fill_rect(x, y, 3, h, t.panel_deep)
    if total <= 0 or visible >= total:
        return
    thumb_h = max(16, int(h * visible / total))
    max_offset = max(1, total - visible)
    top = y + int((h - thumb_h) * min(offset, max_offset) / max_offset)
    canvas.fill_rect(x, top, 3, thumb_h, color)
    canvas.fill_rect(x, top, 1, min(6, thumb_h), mix(color, t.text, 0.6))


_BG_CACHE: dict[tuple[str, int, int], bytes] = {}


def _paint_background(canvas: Canvas, t: Theme) -> None:
    canvas.clear(t.bg)
    canvas.fill_polygon(
        [(WIDTH, 0), (WIDTH, 130), (WIDTH - 180, 0)], mix(t.bg, t.magenta, 0.07)
    )
    canvas.fill_polygon(
        [(0, HEIGHT), (0, HEIGHT - 150), (200, HEIGHT)], mix(t.bg, t.cyan, 0.055)
    )
    for x in range(0, WIDTH, 40):
        canvas.vline(x, 0, HEIGHT, t.bg_grid)
    for y in range(0, HEIGHT, 40):
        canvas.hline(0, y, WIDTH, t.bg_grid)
    for y in range(2, HEIGHT, 4):
        canvas.hline(0, y, WIDTH, t.bg_scan)


def _draw_background(canvas: Canvas, t: Theme) -> None:
    key = (t.name, canvas.width, canvas.height)
    cached = _BG_CACHE.get(key)
    if cached is None or len(cached) != len(canvas.buffer):
        _paint_background(canvas, t)
        _BG_CACHE[key] = bytes(canvas.buffer)
    else:
        canvas.buffer[:] = cached


def _draw_keycap(
    canvas: Canvas, t: Theme, x: int, y: int, key: str, color: Color | None = None
) -> int:
    color = t.cyan if color is None else color
    width = canvas.text_width(key, "small") + 8
    height = 18
    _chamfer_fill(canvas, x, y, width, height, 3, mix(t.bg, color, 0.65))
    _chamfer_fill(canvas, x + 1, y + 1, width - 2, height - 2, 2, t.panel_alt)
    canvas.draw_text(x + 4, y + 2, key, color, "small")
    return width


def _empty_message(
    canvas: Canvas, t: Theme, x: int, y: int, w: int, h: int, text: str
) -> None:
    _center_text(canvas, x + w // 2, y + h // 2 - 7, text, t.muted, "normal")


def _card(
    canvas: Canvas,
    t: Theme,
    x: int,
    y: int,
    w: int,
    h: int,
    label: str,
    value: str,
    sub: str,
    color: Color,
) -> None:
    _panel(canvas, t, x, y, w, h, accent=color)
    canvas.draw_text(x + 12, y + 9, label, t.muted, "small")
    canvas.fill_rect(x + w - 18, y + 10, 6, 6, color)
    value_font = "huge" if canvas.text_width(value, "huge") <= w - 24 else "title"
    canvas.draw_text(x + 12, y + 27, value, color, value_font)
    sub_fit = fit_text(canvas, sub, "small", w - 24)
    canvas.draw_text(x + 12, y + h - 19, sub_fit, t.muted, "small")
```

- [ ] **Step 4: Rename the totals variable in the three renderers that use it**

In `_render_summary`, `_render_storage` and `_render_scrape`, rename the local `t = aggregate.totals(snap)` to `totals = aggregate.totals(snap)` and every use of it (`t.games`, `t.systems`, `t.size_bytes`, `t.storage_*`, `t.coverage_*`, `t.with_image`, `t.with_desc`, `t.gamelist_entries`, `t.unlisted`) to `totals.<field>`. The name `t` is now the theme.

- [ ] **Step 5: Run the mechanical replacement in the four renderers**

Run this once from `/home/user/Projects/roms-dashboard` (it edits `roms_dashboard/ui/views.py` in place; the helpers rewritten in step 3 are skipped because they already pass `t`):

```bash
python3 - <<'PY'
import re
from pathlib import Path

path = Path("roms_dashboard/ui/views.py")
src = path.read_text(encoding="utf-8")

# 1. Pass the theme as the second argument of every helper call.
helpers = (
    "panel|chip|divider|neon_bar_base|neon_bar_fill|neon_bar|anim_bar|anim_donut|"
    "scrollbar|draw_keycap|card|empty_message|draw_background|paint_background"
)
src, calls = re.subn(rf"(\b_(?:{helpers})\(\s*canvas,)(?!\s*t,)", r"\1 t,", src)

# 2. Color constants become theme fields.
names = {
    "BG_GRID": "bg_grid",
    "BG_SCAN": "bg_scan",
    "PANEL_ALT": "panel_alt",
    "PANEL_DEEP": "panel_deep",
    "BORDER_HI": "border_hi",
    "BG": "bg",
    "PANEL": "panel",
    "BORDER": "border",
    "TEXT": "text",
    "MUTED": "muted",
    "FAINT": "faint",
    "CYAN_DIM": "cyan_dim",
    "MAGENTA_DIM": "magenta_dim",
    "VIOLET_DIM": "violet_dim",
    "AMBER_DIM": "amber_dim",
    "LIME_DIM": "lime_dim",
    "LIME_LINE": "lime_line",
    "CYAN": "cyan",
    "MAGENTA": "magenta",
    "VIOLET": "violet",
    "LIME": "lime",
    "AMBER": "amber",
    "GREEN": "green",
    "RED": "red",
    "CARD_ACCENTS": "card_accents",
}
constants = 0
for const, field in names.items():
    src, count = re.subn(rf"\b{const}\b", f"t.{field}", src)
    constants += count

# 3. The literal color of unselected rows.
src, rows = re.subn(r"\(198, 216, 242\)", "t.row_text", src)

path.write_text(src, encoding="utf-8")
print(f"helper calls: {calls}, constants: {constants}, row colors: {rows}")
PY
```

Expected: a line such as `helper calls: 61, constants: 150, row colors: 3` (the exact counts may differ; all three must be greater than zero).

- [ ] **Step 6: Finish by hand**

1. Add `t = state.theme` as the first statement of `_render_summary`, `_render_systems`, `_render_storage` and `_render_scrape`, and of `render_dashboard` (after `current = ...`).

2. Replace `_draw_header`, `_draw_tabs` and `_draw_footer` with:

```python
def _draw_header(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    # Neon slash mark
    canvas.line(13, 27, 21, 12, t.cyan, 2)
    canvas.line(19, 27, 27, 12, t.magenta, 2)
    canvas.line(25, 27, 33, 12, t.cyan, 2)
    x = 42
    y = 7
    for text, color in (("ROM", t.text), ("//", t.cyan), ("DECK", t.text)):
        x += canvas.draw_text(x, y, text, color, "title")
    _chip(canvas, t, x + 8, 12, "RG40XX-H", t.muted, "small", t.panel_deep, 4)

    if state.scanning:
        phase = int(now * 4) % 2
        accent = t.cyan if phase == 0 else mix(t.cyan, t.text, 0.55)
        status = "SCANNING"
    elif state.status_error and state.status_text:
        accent = t.red
        status = "SCAN ERROR"
    elif state.snapshot.systems:
        stamp = time.strftime("%H:%M", time.localtime(state.snapshot.generated_at))
        accent = t.lime
        status = f"SYNCED {stamp}"
    else:
        accent = t.muted
        status = "NO DATA"
    sw = canvas.text_width(status, "bold") + 22
    sx = WIDTH - 14 - sw
    sy = 10
    _chamfer_fill(canvas, sx, sy, sw, 22, 5, mix(t.bg, accent, 0.55))
    _chamfer_fill(canvas, sx + 1, sy + 1, sw - 2, 20, 4, t.panel_deep)
    canvas.fill_rect(sx + 8, sy + 8, 5, 5, accent)
    canvas.draw_text(sx + 16, sy + 4, status, accent, "bold")
    canvas.hline(0, 41, WIDTH, t.border)
    canvas.fill_rect(0, 41, 104, 1, t.cyan)


def _draw_tabs(canvas: Canvas, state: DashboardState) -> None:
    t = state.theme
    y = 43
    h = 29
    tab_w = WIDTH // len(state_mod.TABS)
    for idx in range(len(state_mod.TABS)):
        x = idx * tab_w
        active = idx == state.tab
        if active:
            _chamfer_fill(canvas, x + 7, y + 3, tab_w - 14, h - 5, 6, mix(t.bg, t.cyan, 0.55))
            _chamfer_fill(canvas, x + 8, y + 4, tab_w - 16, h - 7, 5, t.panel_alt)
            canvas.fill_rect(x + 20, y + h - 4, tab_w - 40, 2, t.cyan)
        title = state.tab_title(idx)
        color = t.cyan if active else t.muted
        font = "bold" if active else "normal"
        tw = canvas.text_width(title, font)
        canvas.draw_text(x + (tab_w - tw) // 2, y + 7, title, color, font)
    canvas.hline(0, 73, WIDTH, t.border)


def _draw_footer(canvas: Canvas, state: DashboardState) -> None:
    t = state.theme
    y = 446
    canvas.fill_rect(0, y, WIDTH, HEIGHT - y, t.bg)
    canvas.hline(0, y, WIDTH, t.border)
    canvas.fill_rect(0, y, 64, 1, t.magenta)
    cx = 14
    for key, label in _hint_pairs(state):
        kw = _draw_keycap(canvas, t, cx, y + 8, key)
        cx += kw + 5
        canvas.draw_text(cx, y + 10, label, t.muted, "small")
        cx += canvas.text_width(label, "small") + 11
    _right_text(
        canvas,
        WIDTH - 12,
        y + 10,
        f"{state.tab + 1}/{len(state_mod.TABS)}",
        t.faint,
        "small",
    )
```

3. Replace `_render_all` with:

```python
def _render_all(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    _draw_background(canvas, t)
    _draw_header(canvas, state, now)
    _draw_tabs(canvas, state)
    RENDERERS[state.tab](canvas, state, now)
    _draw_footer(canvas, state)
```

4. In `_frame_key`, add `state.theme.name,` as the last element of the returned tuple. In `render_dashboard`, check that the last loop calls `_neon_bar_fill(canvas, t, int(bar.x), ...)` (the script of step 5 already inserted `t`).

5. Check that nothing is left: the command

   ```bash
   grep -nE '\b(BG|BG_GRID|BG_SCAN|PANEL|PANEL_ALT|PANEL_DEEP|BORDER|BORDER_HI|TEXT|MUTED|FAINT|CYAN|CYAN_DIM|MAGENTA|MAGENTA_DIM|VIOLET|VIOLET_DIM|LIME|LIME_DIM|LIME_LINE|AMBER|AMBER_DIM|GREEN|RED|CARD_ACCENTS)\b' roms_dashboard/ui/views.py
   ```

   must print nothing. If it prints a line, that constant was missed: replace it with `t.<field>`.

- [ ] **Step 7: Update the two canvases of the CLI**

In `roms_dashboard/cli.py`, in `_render_preview` and in `main`, change

```python
canvas = Canvas(views.WIDTH, views.HEIGHT, views.BG)
```

to

```python
canvas = Canvas(views.WIDTH, views.HEIGHT, state.theme.bg)
```

(`state` is already defined above both lines.)

- [ ] **Step 8: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_views tests.test_app tests.test_cli -v`

Expected: all tests pass. The default look is unchanged: Cyberpunk holds the values the constants had.

- [ ] **Step 9: Hand off**

Report the files changed, the counts printed by the script, the result of the grep and the test results. Do not run git.

---

## Wave 5

### Task 12: i18n pass in views

> **Execution note (2026-12-16).** The `ALLOWED_LITERALS` whitelist of `tests/test_views.py` is longer than the one in Step 1: the code that this task's own Steps 3 and 4 require compares and caches nine non-drawn literals (`" "`, `"   "`, `"%H:%M"`, `"games"`, `"anim_started"`, `"key"`, `"buffer"`, `"bars"`, `"donuts"`), which were added in one commented block.
>
> **Execution note (2026-12-16).** Step 4 draws the coverage caption at `cy + 10`; the shipped `views.py` draws it at `cy + DONUT_CAPTION_OFFSET_Y` (`4`), next to the module constants `DONUT_HOLE_RADIUS = 27` and `DONUT_PCT_OFFSET_Y = -12`. At `cy + 10` the lowest row of the caption was 22.5 px below the centre, where the hole is 29.8 px wide, so `imagen` and `immagine` crossed the ring; at `cy + 4` the chord is 42.7 px and every caption keeps at least 1.9 px from it. Two layout budgets were added to `tests/test_i18n.py`, `test_donut_caption_stays_inside_the_hole` and `test_gamelist_detail_line_fits_the_panel`: the suite was green while both overflows shipped.
> The structural test `test_views_have_no_rgb_literals` is not in the plan: it was added on the orchestrator's note to pin the "no RGB literal in views.py" invariant, and skips 3-integer tuples used as comparison operands.
> Two lines of the plan's `_render_summary` exceed 88 columns and were wrapped. The plan says "add four tests" but its block contains five; all five were added.

**Files:**
- Modify: `roms_dashboard/ui/views.py`
- Modify: `tests/test_views.py`

**Interfaces:**
- Consumes: `state.tr(key, **params)`, `state.settings.language`, `state.tab_title(index)` (T6); `format_int`, `format_size`, `format_pct` with `lang` (T5); the five catalogs (T5, T7–T10).
- Produces: every text drawn by `views.py` comes from `state.tr()`, except the neutral literals (`ROM`, `//`, `DECK`, `RG40XX-H`, `TOP 5`, `—`, keycaps, font names, triangle directions, format fragments). `_frame_key` includes `state.settings.language`. `_hint_pairs(state)` returns translated labels, and the four hints of the settings tab.

- [ ] **Step 1: Update the tests**

In `tests/test_views.py`, add to the imports:

```python
import ast
from pathlib import Path

from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
```

(`THEME_NAMES` and `Settings` are already imported from T11; the import line becomes the one above.)

Add this module-level helper after the imports:

```python
ALLOWED_LITERALS = {
    # Neutral text that is never translated.
    "ROM",
    "//",
    "DECK",
    "RG40XX-H",
    "TOP 5",
    "—",
    "…",
    # Keycaps.
    "L1/R1",
    "Up/Down",
    "Left/Right",
    "Start/Select",
    "A",
    "B",
    # Font names, triangle directions and format fragments.
    "small",
    "normal",
    "bold",
    "title",
    "huge",
    "left",
    "right",
    "up",
    "down",
    "/",
    "02d",
    "",
}


def string_literals(source: str) -> list[tuple[int, str]]:
    """String constants that are neither docstrings, nor catalog keys (they
    contain a dot), nor in ALLOWED_LITERALS."""
    tree = ast.parse(source)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc is not None:
                docstrings.add(doc)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
            if text in docstrings or text in ALLOWED_LITERALS or "." in text:
                continue
            found.append((node.lineno, text))
    return found
```

Replace `test_hints_show_only_navigation_and_exit` and add four tests to `ViewsTests`:

```python
    def test_hints_show_only_navigation_and_exit(self):
        state = DashboardState(rich_snapshot())
        hints = []
        for tab in range(5):
            state.set_tab(tab)
            hints.append(views.view_hints(state))
        for hint in hints[:4]:
            self.assertIn("Exit", hint)
            self.assertIn("View", hint)
            # the removed options must not be advertised any more
            for removed in ("Sort", "Extension", "Filter", "Clear"):
                self.assertNotIn(removed, hint)
        self.assertIn("Move", hints[1])
        self.assertNotIn("Move", hints[0])
        # The settings tab shows four hints and no Exit.
        self.assertEqual(hints[4], "Up/Down Move   Left/Right Change   A Select   B Back")

    def test_hints_are_translated(self):
        state = DashboardState(rich_snapshot(), settings=Settings(language="es"))
        state.set_tab(0)
        self.assertEqual(views.view_hints(state), "L1/R1 Vista   Start/Select Salir")

    def test_every_language_renders_every_tab(self):
        snap = rich_snapshot()
        for language in LANGUAGES:
            state = DashboardState(snap, settings=Settings(language=language))
            for tab in range(4):
                state.set_tab(tab)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                colors = {
                    tuple(canvas.buffer[i : i + 3])
                    for i in range(0, len(canvas.buffer), 3 * 97)
                }
                self.assertGreater(len(colors), 5, f"{language} tab {tab}")

    def test_language_change_changes_the_frame(self):
        state = DashboardState(rich_snapshot())
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        english = bytes(canvas.buffer)
        state.settings.language = "de"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), english)

    def test_every_drawn_key_exists_in_the_catalog(self):
        missing = []
        state = DashboardState(rich_snapshot())
        original = state.tr

        def spy(key, **params):
            text = original(key, **params)
            if text == key:
                missing.append(key)
            return text

        state.tr = spy
        for tab in range(4):
            state.set_tab(tab)
            views.render_dashboard(Canvas(640, 480, state.theme.bg), state)
        self.assertEqual(missing, [])

    def test_views_have_no_untranslated_literals(self):
        source = Path(views.__file__).read_text(encoding="utf-8")
        self.assertEqual(string_literals(source), [])
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_views -v`

Expected: FAIL in the hints tests (the labels are still English literals), in `test_views_have_no_untranslated_literals` (the list of leftover literals is not empty) and in `test_language_change_changes_the_frame` (the frame does not change). `test_every_drawn_key_exists_in_the_catalog` passes already (no key is drawn yet); it guards the work of step 4.

- [ ] **Step 3: Translate the header, the hints and the tab strip**

In `_draw_header`, replace the four status strings:

```python
    if state.scanning:
        phase = int(now * 4) % 2
        accent = t.cyan if phase == 0 else mix(t.cyan, t.text, 0.55)
        status = state.tr("status.scanning")
    elif state.status_error and state.status_text:
        accent = t.red
        status = state.tr("status.error")
    elif state.snapshot.systems:
        stamp = time.strftime("%H:%M", time.localtime(state.snapshot.generated_at))
        accent = t.lime
        status = state.tr("status.synced", stamp=stamp)
    else:
        accent = t.muted
        status = state.tr("status.no_data")
```

Replace `_hint_pairs` with:

```python
def _hint_pairs(state: DashboardState) -> list[tuple[str, str]]:
    if state.tab == state_mod.SETTINGS_TAB:
        return [
            ("Up/Down", state.tr("hint.move")),
            ("Left/Right", state.tr("hint.change")),
            ("A", state.tr("hint.select")),
            ("B", state.tr("hint.back")),
        ]
    hints = [("L1/R1", state.tr("hint.view"))]
    if state.tab in (1, 2, 3):
        hints.append(("Up/Down", state.tr("hint.move")))
    hints.append(("Start/Select", state.tr("hint.exit")))
    return hints
```

In `_draw_tabs`, cut long titles instead of letting them overflow:

```python
        title = fit_text(canvas, state.tab_title(idx), font, tab_w - 16)
```

- [ ] **Step 4: Translate the four renderers**

In each renderer add `lang = state.settings.language` right after `t = state.theme`, and pass `lang` as the second argument of **every** `format_int`, `format_size` and `format_pct` call.

Replace `_render_summary` with:

```python
def _render_summary(canvas: Canvas, state: DashboardState, now: float) -> None:
    t = state.theme
    lang = state.settings.language
    snap = state.snapshot
    totals = aggregate.totals(snap)
    y = TOP
    gap = 8
    card_w = (WIDTH - 2 * MARGIN - 3 * gap) // 4
    cards = [
        (
            state.tr("common.roms"),
            format_int(totals.games, lang),
            state.tr("card.roms.sub", systems=format_int(totals.systems, lang)),
            t.cyan,
        ),
        (
            state.tr("card.systems"),
            format_int(totals.systems, lang),
            state.tr("card.systems.sub"),
            t.magenta,
        ),
        (
            state.tr("card.rom_size"),
            format_size(totals.size_bytes, lang),
            state.tr("card.rom_size.sub"),
            t.violet,
        ),
        (
            state.tr("card.free_space"),
            format_size(totals.storage_free, lang),
            state.tr(
                "card.free_space.sub",
                pct=format_pct(100 - totals.storage_used_pct, lang),
                size=format_size(totals.storage_total, lang),
            ),
            t.lime if totals.storage_used_pct < 90 else t.amber,
        ),
    ]
    for idx, (label, value, sub, color) in enumerate(cards):
        _card(canvas, t, MARGIN + idx * (card_w + gap), y, card_w, 96, label, value, sub, color)

    row2_y = 188
    row2_h = 130
    left_w = 300
    _panel(canvas, t, MARGIN, row2_y, left_w, row2_h, accent=t.cyan)
    canvas.draw_text(
        MARGIN + 12, row2_y + 9, state.tr("overview.scrape_coverage"), t.text, "bold"
    )

    cx = MARGIN + 68
    cy = row2_y + 78
    canvas.draw_donut(cx, cy, 46, 43, 1.0, t.cyan_dim, None)
    _anim_donut(
        canvas,
        t,
        state,
        now,
        cx,
        cy,
        42,
        29,
        totals.coverage_image_pct / 100.0,
        t.cyan,
        0,
    )
    canvas.draw_donut(cx, cy, 28, 27, 1.0, mix(t.panel, t.magenta, 0.45), None)
    center = format_pct(totals.coverage_image_pct, lang)
    cw = canvas.text_width(center, "title")
    canvas.draw_text(cx - cw // 2, cy - 12, center, t.text, "title")
    _center_text(canvas, cx, cy + 10, state.tr("overview.image"), t.muted, "small")

    rx = MARGIN + 130
    rw = left_w - 130 - 12
    canvas.draw_text(rx, row2_y + 38, state.tr("overview.with_image"), t.muted, "small")
    _right_text(
        canvas,
        rx + rw,
        row2_y + 36,
        format_pct(totals.coverage_image_pct, lang),
        t.cyan,
        "bold",
    )
    _anim_bar(
        canvas,
        t,
        state,
        now,
        rx,
        row2_y + 55,
        rw,
        8,
        totals.coverage_image_pct / 100.0,
        t.cyan,
        delay=80,
    )
    canvas.draw_text(
        rx,
        row2_y + 68,
        state.tr(
            "common.count_of",
            count=format_int(totals.with_image, lang),
            total=format_int(totals.games, lang),
        ),
        t.muted,
        "small",
    )
    _divider(canvas, t, rx, row2_y + 88, rw)
    canvas.draw_text(
        rx, row2_y + 96, state.tr("overview.with_description"), t.muted, "small"
    )
    _right_text(
        canvas,
        rx + rw,
        row2_y + 94,
        format_pct(totals.coverage_desc_pct, lang),
        t.magenta,
        "bold",
    )
    _anim_bar(
        canvas,
        t,
        state,
        now,
        rx,
        row2_y + 113,
        rw,
        8,
        totals.coverage_desc_pct / 100.0,
        t.magenta,
        delay=130,
    )
    canvas.draw_text(
        rx,
        row2_y + 122,
        state.tr(
            "common.count_of",
            count=format_int(totals.with_desc, lang),
            total=format_int(totals.games, lang),
        ),
        t.muted,
        "small",
    )

    right_x = MARGIN + left_w + 12
    right_w = WIDTH - MARGIN - right_x
    _panel(canvas, t, right_x, row2_y, right_w, row2_h, accent=t.violet)
    canvas.draw_text(
        right_x + 12, row2_y + 9, state.tr("overview.space_on"), t.text, "bold"
    )
    storage_color = t.amber if totals.storage_used_pct >= 90 else t.violet
    canvas.draw_text(
        right_x + 12, row2_y + 34, format_size(totals.storage_used, lang), t.text, "title"
    )
    canvas.draw_text(
        right_x + 12,
        row2_y + 62,
        state.tr("common.of_size", size=format_size(totals.storage_total, lang)),
        t.muted,
        "small",
    )
    _right_text(
        canvas,
        right_x + right_w - 12,
        row2_y + 34,
        format_pct(totals.storage_used_pct, lang),
        storage_color,
        "title",
    )
    _right_text(
        canvas,
        right_x + right_w - 12,
        row2_y + 62,
        state.tr("overview.free", size=format_size(totals.storage_free, lang)),
        t.lime if totals.storage_used_pct < 90 else t.amber,
        "small",
    )
    _anim_bar(
        canvas,
        t,
        state,
        now,
        right_x + 12,
        row2_y + 84,
        right_w - 24,
        12,
        totals.storage_used_pct / 100.0,
        storage_color,
        delay=100,
    )
    detail = state.tr(
        "overview.gamelist_detail",
        entries=format_int(totals.gamelist_entries, lang),
        unlisted=format_int(totals.unlisted, lang),
    )
    canvas.draw_text(
        right_x + 12,
        row2_y + 104,
        fit_text(canvas, detail, "small", right_w - 24),
        t.muted,
        "small",
    )

    row3_y = 326
    row3_h = 110
    _panel(canvas, t, MARGIN, row3_y, WIDTH - 2 * MARGIN, row3_h, accent=t.magenta)
    canvas.draw_text(
        MARGIN + 12, row3_y + 9, state.tr("overview.top_systems"), t.text, "bold"
    )
    _right_text(canvas, WIDTH - MARGIN - 12, row3_y + 11, "TOP 5", t.magenta, "small")
    top = aggregate.sort_systems(snap.systems, "games")[:5]
    if not top:
        _empty_message(
            canvas,
            t,
            MARGIN,
            row3_y + 24,
            WIDTH - 2 * MARGIN,
            row3_h - 24,
            state.tr("overview.no_roms"),
        )
        return
    max_games = max(s.games for s in top) or 1
    start_y = row3_y + 32
    for idx, system in enumerate(top):
        ry = start_y + idx * 14
        color = t.card_accents[idx % len(t.card_accents)]
        canvas.draw_text(MARGIN + 12, ry - 3, f"{idx + 1:02d}", t.faint, "small")
        name = fit_text(canvas, system.display_name, "small", 128)
        canvas.draw_text(MARGIN + 36, ry - 3, name, t.text, "small")
        bar_x = MARGIN + 172
        bar_w = 344
        _anim_bar(
            canvas,
            t,
            state,
            now,
            bar_x,
            ry,
            bar_w,
            8,
            system.games / max_games,
            color,
            delay=70 + idx * 32,
        )
        _right_text(
            canvas,
            WIDTH - MARGIN - 12,
            ry - 3,
            format_int(system.games, lang),
            t.muted,
            "small",
        )
```

In `_render_systems`, make these replacements (the geometry does not change):

| Current | New |
|---|---|
| `"Systems"` (left panel title) | `state.tr("systems.title")` |
| `count_text = f"{format_int(len(systems))} SYS"` | `count_text = state.tr("common.sys_count", count=format_int(len(systems), lang))` |
| `"SYSTEM"` (column header) | `state.tr("systems.column.system")` |
| `"ROMs"` (column header) | `state.tr("common.roms")` |
| `"No systems found"` | `state.tr("common.no_systems")` |
| `"No selection"` | `state.tr("common.no_selection")` |
| `subtitle = system.name + ("" if system.known else " · not configured")` | `subtitle = state.tr("systems.name" if system.known else "systems.name_unconfigured", name=system.name)` |
| `f"ROMs · {format_size(system.size_bytes)}"` | `state.tr("systems.roms_size", size=format_size(system.size_bytes, lang))` |
| `"Scraping"` | `state.tr("systems.scraping")` |
| `image_label = f"Image  {format_int(system.with_image)}/{format_int(system.games)}"` | `image_label = state.tr("systems.image_ratio", count=format_int(system.with_image, lang), total=format_int(system.games, lang))` |
| `desc_label = f"Description  {format_int(system.with_desc)}/{format_int(system.games)}"` | `desc_label = state.tr("systems.description_ratio", count=format_int(system.with_desc, lang), total=format_int(system.games, lang))` |
| `"UNLISTED"`, `"GHOSTS"` (the two boxes) | `state.tr("systems.unlisted")`, `state.tr("systems.ghosts")` |
| `"Extensions"` | `state.tr("common.extensions")` |
| `f"{format_int(count)} · {format_size(size)}"` | `state.tr("common.count_size", count=format_int(count, lang), size=format_size(size, lang))` |

In `_render_storage`:

| Current | New |
|---|---|
| `"Storage on /userdata"` | `state.tr("storage.title")` |
| `f"Used {used_text}"` (written twice: to measure the chip and to draw it) | compute `used_label = state.tr("storage.used", used=used_text)` once and use `used_label` in both places |
| `f"of {format_size(totals.storage_total)}"` | `state.tr("common.of_size", size=format_size(totals.storage_total, lang))` |
| `"Free"` | `state.tr("storage.free")` |
| `"Size by system"` | `state.tr("storage.size_by_system")` |
| `count_text = f"{format_int(len(systems))} SYS"` | `count_text = state.tr("common.sys_count", count=format_int(len(systems), lang))` |
| `"No storage data"` | `state.tr("storage.none")` |
| `"No selection"` | `state.tr("common.no_selection")` |
| `f"{format_int(system.games)} ROMs · {format_size(system.size_bytes)}"` | `state.tr("storage.roms_size", games=format_int(system.games, lang), size=format_size(system.size_bytes, lang))` |
| `"Extensions"` | `state.tr("common.extensions")` |
| `f"{format_int(count)} · {format_size(system.ext_sizes.get(ext, 0))}"` | `state.tr("common.count_size", count=format_int(count, lang), size=format_size(system.ext_sizes.get(ext, 0), lang))` |

In `_render_scrape`:

| Current | New |
|---|---|
| `"Scrape coverage"` | `state.tr("scraping.title")` |
| `total_text = f"{format_int(totals.games)} ROMs"` | `total_text = state.tr("scraping.total", games=format_int(totals.games, lang))` |
| `"Image"`, `"Description"` (the two columns) | `state.tr("scraping.image")`, `state.tr("scraping.description")` |
| `f"{format_int(count)} of {format_int(totals.games)}"` | `state.tr("common.count_of", count=format_int(count, lang), total=format_int(totals.games, lang))` |
| `"Coverage by system"` | `state.tr("scraping.coverage_by_system")` |
| `"No systems found"` | `state.tr("common.no_systems")` |
| `"System"` (column header) | `state.tr("scraping.column.system")` |
| `"Image"`, `"Description"` (column headers) | `state.tr("scraping.image")`, `state.tr("scraping.description")` |

- [ ] **Step 5: Add the language to the frame key**

In `_frame_key`, add `state.settings.language,` after `state.theme.name,`. Without it a language change would reuse the cached frame.

- [ ] **Step 6: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_views tests.test_i18n tests.test_ui -v`

Expected: all tests pass. If `test_views_have_no_untranslated_literals` lists a literal, it is text that was not translated: replace it with its catalog key. If `test_every_drawn_key_exists_in_the_catalog` lists a key, it is a typo in a key name: fix it against `roms_dashboard/ui/locales/en.py`.

- [ ] **Step 7: Hand off**

Report the files changed and the test results. Do not run git.

---

## Wave 6

### Task 13: Settings window

> **Execution note (2026-12-16).** The fifth tab shows its title as text, not the gear of Steps 1 and 4: by the human's request, made after the task was implemented, `_draw_gear` and its branch in `_draw_tabs` were removed, so the tab draws `state.tab_title(4)` like the other four ("Settings" in English, the catalog's translation in the other languages). The commit message is therefore "Add the settings window as the fifth tab".
> The allow-list of `tests/test_views.py` also needed the three row identifiers that `_row_value` compares (`"sync_on_start"`, `"force_sync"`, `"language"`).
> `test_every_language_renders_every_tab` and `test_every_theme_renders_every_tab` still loop over `range(4)`: the plan does not list them, and the settings tab is covered for every theme and language by the new `test_renders_in_every_theme_and_language`. `pending_sync` was not added to `_frame_key`, because the window does not read it.

**Files:**
- Create: `roms_dashboard/ui/settings_view.py`
- Create: `tests/test_settings_view.py`
- Modify: `roms_dashboard/ui/views.py` (gear, `RENDERERS[4]`, `_frame_key`)
- Modify: `tests/test_views.py` (render five tabs; scan both view modules)

**Interfaces:**
- Consumes: `SETTINGS_ROWS`, `SETTINGS_TAB`, `state.settings_row`, `state.sync_enabled`, `state.scanning`, `state.settings_error`, `state.settings`, `state.tr()`, `state.theme` (T6); `LANGUAGE_NAMES` (T5); `THEME_LABELS` (T4); the helpers of `views.py` after T11 and T12.
- Produces: `roms_dashboard.ui.settings_view.render_settings(canvas, state, now)` and `_row_value(state, row) -> (kind, text, theme field)`; `views.RENDERERS[4]`; `views._draw_gear(canvas, t, cx, cy, color)`; `_frame_key` includes `state.settings.sync_on_start`, `state.settings_row`, `state.settings_error` and `state.sync_enabled`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_settings_view.py`:

```python
import unittest

from roms_dashboard.model import Snapshot, SystemStats
from roms_dashboard.settings import LANGUAGES, THEME_NAMES, Settings
from roms_dashboard.ui import views
from roms_dashboard.ui.canvas import Canvas
from roms_dashboard.ui.settings_view import _row_value
from roms_dashboard.ui.state import SETTINGS_TAB, DashboardState


def make_state(**kwargs) -> DashboardState:
    snapshot = Snapshot(
        systems=[SystemStats(name="snes", display_name="SNES", games=1)]
    )
    return DashboardState(snapshot, **kwargs)


def colors(canvas: Canvas) -> set:
    return {
        tuple(canvas.buffer[i : i + 3]) for i in range(0, len(canvas.buffer), 3 * 97)
    }


class SettingsViewTests(unittest.TestCase):
    def test_renders_in_every_theme_and_language(self):
        for theme in THEME_NAMES:
            for language in LANGUAGES:
                state = make_state(settings=Settings(theme=theme, language=language))
                state.set_tab(SETTINGS_TAB)
                canvas = Canvas(640, 480, state.theme.bg)
                views.render_dashboard(canvas, state)
                self.assertGreater(len(colors(canvas)), 5, f"{theme}/{language}")

    def test_row_values(self):
        state = make_state()
        self.assertEqual(_row_value(state, "sync_on_start"), ("toggle", "ON", "green"))
        state.settings.sync_on_start = False
        self.assertEqual(_row_value(state, "sync_on_start"), ("toggle", "OFF", "muted"))
        self.assertEqual(_row_value(state, "force_sync"), ("action", "SYNC NOW", "cyan"))
        state.scanning = True
        self.assertEqual(
            _row_value(state, "force_sync"), ("action", "SCANNING", "amber")
        )
        state.scanning = False
        state.sync_enabled = False
        self.assertEqual(_row_value(state, "force_sync"), ("action", "N/A", "faint"))
        self.assertEqual(_row_value(state, "language"), ("choice", "English", "text"))
        self.assertEqual(_row_value(state, "theme"), ("choice", "Cyberpunk", "text"))

    def test_moving_the_row_changes_the_frame(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        first = bytes(canvas.buffer)
        state.handle_action("down")
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), first)

    def test_changing_a_value_changes_the_frame(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        first = bytes(canvas.buffer)
        for _ in range(3):
            state.handle_action("down")  # theme row
        state.handle_action("right")
        self.assertEqual(state.settings.theme, "matrix")
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), first)

    def test_save_error_is_drawn(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        clean = bytes(canvas.buffer)
        state.settings_error = "Read-only file system"
        views.render_dashboard(canvas, state)
        self.assertNotEqual(bytes(canvas.buffer), clean)
        state.settings_error = ""
        views.render_dashboard(canvas, state)
        self.assertEqual(bytes(canvas.buffer), clean)

    def test_gear_is_drawn_in_the_fifth_tab(self):
        state = make_state()
        state.set_tab(SETTINGS_TAB)
        canvas = Canvas(640, 480, state.theme.bg)
        views.render_dashboard(canvas, state)
        t = state.theme
        tab_w = 640 // 5
        cx = 4 * tab_w + tab_w // 2
        cy = 43 + 29 // 2 - 1

        def px(x, y):
            i = (y * 640 + x) * 3
            return tuple(canvas.buffer[i : i + 3])

        self.assertEqual(px(cx, cy), t.panel_alt)  # the hole of the gear
        self.assertEqual(px(cx + 5, cy), t.cyan)  # the ring
        self.assertEqual(px(cx + 9, cy), t.cyan)  # a tooth


if __name__ == "__main__":
    unittest.main()
```

In `tests/test_views.py`:

- change `for tab in range(4):` to `for tab in range(5):` in `test_render_every_tab_and_save_previews` and in `test_render_empty_and_scanning_states` (two places);
- extend `test_every_drawn_key_exists_in_the_catalog` to render the five tabs (`for tab in range(5):`);
- extend the allow list and the scan of `test_views_have_no_untranslated_literals`:

```python
    # Row kinds and theme field names of settings_view.
    "toggle",
    "choice",
    "action",
    "green",
    "muted",
    "faint",
    "amber",
    "cyan",
    "text",
```

  (add these strings to `ALLOWED_LITERALS`) and

```python
    def test_views_have_no_untranslated_literals(self):
        for module in (views, settings_view):
            source = Path(module.__file__).read_text(encoding="utf-8")
            self.assertEqual(string_literals(source), [], module.__name__)
```

  with the import `from roms_dashboard.ui import settings_view, views`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_settings_view tests.test_views -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'roms_dashboard.ui.settings_view'` (and, once that exists, `KeyError: 4` when rendering the fifth tab).

- [ ] **Step 3: Write the settings window**

Create `roms_dashboard/ui/settings_view.py`:

```python
"""The settings window: sync control, language and theme (no SDL imports)."""

from __future__ import annotations

from .canvas import Canvas
from .i18n import LANGUAGE_NAMES
from .state import SETTINGS_ROWS, DashboardState
from .theme import THEME_LABELS

ROW_H = 56
ROW_TOP = 40


def _row_value(state: DashboardState, row: str) -> tuple[str, str, str]:
    """Return (kind, text, theme field) for a settings row.

    kind is "toggle", "choice" or "action"; the third item is the name of the
    theme field that colors the value.
    """
    if row == "sync_on_start":
        on = state.settings.sync_on_start
        return (
            "toggle",
            state.tr("settings.on" if on else "settings.off"),
            "green" if on else "muted",
        )
    if row == "force_sync":
        if not state.sync_enabled:
            return "action", state.tr("settings.unavailable"), "faint"
        if state.scanning:
            return "action", state.tr("status.scanning"), "amber"
        return "action", state.tr("settings.sync_now"), "cyan"
    if row == "language":
        return "choice", LANGUAGE_NAMES[state.settings.language], "text"
    return "choice", THEME_LABELS[state.settings.theme], "text"


def render_settings(canvas: Canvas, state: DashboardState, now: float) -> None:
    # views imports this module at import time, so its helpers are only
    # reachable from inside the function.
    from . import views

    t = state.theme
    x = views.MARGIN
    y = views.TOP
    w = views.WIDTH - 2 * views.MARGIN
    h = views.BOTTOM - views.TOP
    views._panel(canvas, t, x, y, w, h, accent=t.cyan)
    canvas.draw_text(x + 12, y + 9, state.tr("settings.title"), t.text, "bold")
    views._divider(canvas, t, x + 12, y + 30, w - 24)

    for index, row in enumerate(SETTINGS_ROWS):
        ry = y + ROW_TOP + index * ROW_H
        inner_h = ROW_H - 4
        cy = ry + inner_h // 2
        selected = index == state.settings_row
        if selected:
            views._chamfer_fill(canvas, x + 6, ry, w - 12, inner_h, 4, t.panel_alt)
            canvas.fill_rect(x + 6, ry, 3, inner_h, t.cyan)
            canvas.fill_rect(x + 9, ry + 5, 2, inner_h - 14, t.magenta)
            canvas.draw_triangle(x + 17, cy, 5, "right", t.cyan)
        elif index > 0:
            canvas.hline(x + 18, ry - 2, w - 36, t.border)
        font = "bold" if selected else "normal"
        label = views.fit_text(canvas, state.tr(f"settings.{row}"), font, 300)
        canvas.draw_text(
            x + 26, cy - 7, label, t.text if selected else t.row_text, font
        )
        kind, text, field = _row_value(state, row)
        color = getattr(t, field)
        right = x + w - 16
        if kind == "choice":
            arrow = t.cyan if selected else t.faint
            tw = canvas.text_width(text, "normal")
            canvas.draw_triangle(right - 4, cy, 7, "right", arrow)
            canvas.draw_text(right - 14 - tw, cy - 7, text, color, "normal")
            canvas.draw_triangle(right - 14 - tw - 10, cy, 7, "left", arrow)
        else:
            chip_w = canvas.text_width(text, "small") + 10
            views._chip(canvas, t, right - chip_w, cy - 8, text, color, "small")

    if state.settings_error:
        message = views.fit_text(
            canvas, state.tr("settings.save_error"), "normal", w - 24
        )
        status_y = y + ROW_TOP + len(SETTINGS_ROWS) * ROW_H + 12
        canvas.draw_text(x + 12, status_y, message, t.red, "normal")
```

- [ ] **Step 4: Wire the window into the views**

In `roms_dashboard/ui/views.py`:

1. Add `import math` after `import time` and `from .settings_view import render_settings` after the `from .state import DashboardState` line.

2. Add the gear and draw it in the fifth tab:

```python
def _draw_gear(canvas: Canvas, t: Theme, cx: int, cy: int, color: Color) -> None:
    """A small gear: a ring with eight teeth, drawn with canvas primitives."""
    canvas.draw_donut(cx, cy, 7.5, 3.5, 1.0, color, None)
    for step in range(8):
        angle = math.radians(step * 45.0)
        tx = cx + int(round(math.cos(angle) * 9.0))
        ty = cy + int(round(math.sin(angle) * 9.0))
        canvas.fill_rect(tx - 1, ty - 1, 3, 3, color)
```

   and in `_draw_tabs`, right after the block that draws the active tab, before `title = fit_text(...)`:

```python
        if idx == state_mod.SETTINGS_TAB:
            _draw_gear(
                canvas, t, x + tab_w // 2, y + h // 2 - 1, t.cyan if active else t.muted
            )
            continue
```

3. Register the renderer:

```python
RENDERERS: dict[int, Callable[[Canvas, DashboardState, float], None]] = {
    0: _render_summary,
    1: _render_systems,
    2: _render_storage,
    3: _render_scrape,
    4: render_settings,
}
```

4. In `_frame_key`, add these four elements after `state.settings.language,`:

```python
        state.settings.sync_on_start,
        state.settings_row,
        state.settings_error,
        state.sync_enabled,
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_settings_view tests.test_views tests.test_state_settings -v`

Expected: all tests pass.

- [ ] **Step 6: Hand off**

Report the files created and changed and the test results. Do not run git.

---

## Wave 7

### Task 14: App and CLI

> **Execution note (2026-12-16).** `test_leaving_the_settings_tab_saves_only_when_something_changed` expects tab 3 after `back`, not the 0 of Step 1: Task 6's landed state returns to the tab the window was opened from.
> The four tests that render the settings tab (`test_demo_preview_writes_five_views`, `test_preview_honours_theme_and_language`, `test_settings_are_saved_on_quit_and_overrides_are_not`, `test_no_settings_never_writes`) were blocked on `views.RENDERERS[4]` until Task 13 landed; they pass now.

**Files:**
- Modify: `roms_dashboard/app.py`
- Modify: `roms_dashboard/cli.py`
- Modify: `tests/test_app.py`
- Modify: `tests/test_cli.py`

**Interfaces:**
- Consumes: `state.settings_to_save()`, `state.mark_settings_saved(settings)`, `state.pending_sync`, `state.settings_error`, `state.sync_enabled`, `SETTINGS_TAB`, `DashboardState(snapshot, settings=, overrides=, sync_enabled=)` (T6); `load_settings`, `save_settings`, `default_settings_path`, `Settings`, `LANGUAGES`, `THEME_NAMES` (T2).
- Produces:
  - `DashboardApp(state, backend, canvas, worker=None, cache_path=None, scan_factory=None, settings_path=None)`
  - CLI options `--settings FILE`, `--no-settings`, `--theme NAME` (one of the five), `--lang CODE` (one of the five); `--preview DIR` renders five views (`tab0.ppm` … `tab4.ppm`) with the saved or overridden theme and language
  - `--scan-only` reads and writes no settings and prints English numbers

- [ ] **Step 1: Write the failing tests**

In `tests/test_app.py`, add to the imports:

```python
from roms_dashboard.settings import Settings, load_settings
from roms_dashboard.ui.state import SETTINGS_TAB
```

and add this class at the end of the file (before `if __name__ == "__main__":`):

```python
class SettingsAppTests(unittest.TestCase):
    def make_state(self, **kwargs):
        return DashboardState(
            Snapshot(
                systems=[
                    SystemStats(
                        name="snes",
                        display_name="SNES",
                        games=10,
                        size_bytes=100,
                        extensions={"sfc": 10},
                        ext_sizes={"sfc": 100},
                    )
                ]
            ),
            **kwargs,
        )

    def canvas(self, state):
        return Canvas(640, 480, state.theme.bg)

    def test_leaving_the_settings_tab_saves_only_when_something_changed(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            for _ in range(4):
                app.handle_action("next_view")
            self.assertEqual(state.tab, SETTINGS_TAB)
            app.handle_action("next_view")  # leaves to tab 0, nothing changed
            self.assertEqual(state.tab, 0)
            self.assertFalse(os.path.exists(path))
            for _ in range(4):
                app.handle_action("next_view")
            for _ in range(3):
                app.handle_action("down")  # theme row
            app.handle_action("right")  # matrix
            app.handle_action("back")  # leaves to tab 0 and saves
            self.assertEqual(state.tab, 0)
            self.assertEqual(load_settings(path), Settings(theme="matrix"))

    def test_quitting_saves(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            app.handle_action("accept")  # sync_on_start OFF
            app.handle_action("quit")
            self.assertEqual(load_settings(path), Settings(sync_on_start=False))

    def test_save_error_is_kept_in_the_state_and_retried(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "settings.json")
            state = self.make_state()
            app = DashboardApp(
                state, FakeBackend([]), self.canvas(state), settings_path=path
            )
            state.set_tab(SETTINGS_TAB)
            app.handle_action("accept")
            with mock.patch(
                "roms_dashboard.app.save_settings", side_effect=OSError("read-only")
            ):
                app.handle_action("back")
            self.assertIn("read-only", state.settings_error)
            self.assertTrue(state.settings_dirty)
            app.handle_action("quit")  # retries and succeeds
            self.assertEqual(state.settings_error, "")
            self.assertEqual(load_settings(path), Settings(sync_on_start=False))

    def test_no_settings_path_never_writes(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.set_tab(SETTINGS_TAB)
        app.handle_action("accept")
        app.handle_action("quit")
        self.assertTrue(state.settings_dirty)

    def test_force_sync_starts_one_worker_and_is_ignored_while_scanning(self):
        state = self.make_state()
        workers = []

        def factory():
            worker = FakeWorker()
            workers.append(worker)
            return worker

        app = DashboardApp(
            state, FakeBackend([]), self.canvas(state), scan_factory=factory
        )
        state.set_tab(SETTINGS_TAB)
        app.handle_action("down")  # force_sync row
        app.handle_action("accept")
        self.assertEqual(len(workers), 1)
        self.assertTrue(workers[0].started)
        self.assertTrue(state.scanning)
        app.handle_action("accept")  # ignored while scanning
        self.assertEqual(len(workers), 1)
        workers[0].finished = True
        workers[0].snapshot = Snapshot(
            systems=[SystemStats(name="gb", display_name="Game Boy", games=3)]
        )
        app.check_worker()
        self.assertFalse(state.scanning)
        self.assertEqual([s.name for s in state.snapshot.systems], ["gb"])
        app.handle_action("accept")  # a new scan starts
        self.assertEqual(len(workers), 2)
        self.assertTrue(workers[1].started)

    def test_force_sync_without_a_factory_does_nothing(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.set_tab(SETTINGS_TAB)
        app.handle_action("down")
        app.handle_action("accept")
        self.assertFalse(state.scanning)
        self.assertIsNone(app.worker)

    def test_theme_change_replays_the_animation_and_language_does_not(self):
        state = self.make_state()
        app = DashboardApp(state, FakeBackend([]), self.canvas(state))
        state.set_tab(SETTINGS_TAB)
        for _ in range(3):
            app.handle_action("down")  # theme row
        state.anim_started = None
        app.handle_action("right")  # matrix
        self.assertEqual(state.settings.theme, "matrix")
        self.assertIsNotNone(state.anim_started)
        app.handle_action("up")  # language row
        state.anim_started = None
        app.handle_action("right")  # es
        self.assertEqual(state.settings.language, "es")
        self.assertIsNone(state.anim_started)
        app.handle_action("down")  # moving a row does not animate either
        self.assertIsNone(state.anim_started)
```

In `tests/test_cli.py`, replace the imports and the last test, and add the new tests:

```python
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from roms_dashboard import cli
from roms_dashboard.model import load_snapshot
from roms_dashboard.settings import Settings, load_settings, save_settings


class FakeSdlBackend:
    """Stands in for SdlBackend so cli.main() runs without a display."""

    script = ()

    def __init__(self, width=640, height=480, fullscreen=True, title=""):
        self.closed = False
        self.actions = list(type(self).script)

    def present(self, canvas):
        pass

    def poll_events(self, timeout_ms=0):
        if self.actions:
            return [self.actions.pop(0)]
        return ["quit"]

    def log(self, message):
        pass

    def close(self):
        self.closed = True


class SettingsScriptBackend(FakeSdlBackend):
    # tab 0 -> 1 -> 2 -> 3 -> 4 (settings), sync on start OFF, quit
    script = ("next_view", "next_view", "next_view", "next_view", "accept", "quit")


class FakeWorker:
    """Never finishes, so the app loop stays in the scanning state."""

    created = 0

    def __init__(self, *args, **kwargs):
        FakeWorker.created += 1
        self.finished = False
        self.snapshot = None
        self.error = None
        self.started = False

    def start(self):
        self.started = True
```

(the three existing tests of `CliTests` keep their bodies, except the last one, which becomes:)

```python
    def test_demo_preview_writes_five_views(self):
        with tempfile.TemporaryDirectory() as td:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["--demo", "--preview", td])
            self.assertEqual(rc, 0)
            for tab in range(5):
                path = os.path.join(td, f"tab{tab}.ppm")
                self.assertTrue(os.path.isfile(path))
                self.assertGreater(os.path.getsize(path), 1000)
            self.assertIn("tab4.ppm", out.getvalue())

    def test_preview_honours_theme_and_language(self):
        with tempfile.TemporaryDirectory() as td:
            default_dir = os.path.join(td, "default")
            matrix_dir = os.path.join(td, "matrix")
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(["--demo", "--preview", default_dir])
                cli.main(
                    [
                        "--demo",
                        "--preview",
                        matrix_dir,
                        "--theme",
                        "matrix",
                        "--lang",
                        "es",
                    ]
                )
            with open(os.path.join(default_dir, "tab0.ppm"), "rb") as fh:
                default = fh.read()
            with open(os.path.join(matrix_dir, "tab0.ppm"), "rb") as fh:
                matrix = fh.read()
            self.assertNotEqual(default, matrix)

    def test_scan_only_does_not_touch_settings(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            settings = os.path.join(td, "settings.json")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--no-cache",
                        "--settings",
                        settings,
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertFalse(os.path.exists(settings))

    def _run_ui(self, extra):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            args = [
                "--root",
                str(roms),
                "--es-systems",
                str(es_cfg),
                "--userdata",
                str(root),
                "--no-cache",
            ] + extra
            FakeWorker.created = 0
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", FakeSdlBackend
            ), mock.patch("roms_dashboard.cli.ScanWorker", FakeWorker):
                rc = cli.main(args)
            return rc

    def test_sync_on_start_off_starts_no_scan(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            save_settings(settings, Settings(sync_on_start=False))
            rc = self._run_ui(["--settings", settings])
            self.assertEqual(rc, 0)
            self.assertEqual(FakeWorker.created, 0)

    def test_sync_on_start_on_starts_one_scan(self):
        rc = self._run_ui([])
        self.assertEqual(rc, 0)
        self.assertEqual(FakeWorker.created, 1)

    def test_settings_are_saved_on_quit_and_overrides_are_not(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            save_settings(settings, Settings())
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", SettingsScriptBackend
            ), mock.patch("roms_dashboard.cli.ScanWorker", FakeWorker):
                rc = cli.main(
                    [
                        "--settings",
                        settings,
                        "--lang",
                        "es",
                        "--theme",
                        "matrix",
                        "--root",
                        str(Path(td) / "userdata" / "roms"),
                        "--es-systems",
                        str(Path(td) / "es.cfg"),
                        "--userdata",
                        str(Path(td) / "userdata"),
                        "--no-cache",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertEqual(load_settings(settings), Settings(sync_on_start=False))

    def test_no_settings_never_writes(self):
        with tempfile.TemporaryDirectory() as td:
            settings = os.path.join(td, "settings.json")
            with mock.patch(
                "roms_dashboard.ui.sdl.SdlBackend", SettingsScriptBackend
            ), mock.patch("roms_dashboard.cli.ScanWorker", FakeWorker):
                rc = cli.main(
                    [
                        "--settings",
                        settings,
                        "--no-settings",
                        "--root",
                        str(Path(td) / "userdata" / "roms"),
                        "--es-systems",
                        str(Path(td) / "es.cfg"),
                        "--userdata",
                        str(Path(td) / "userdata"),
                        "--no-cache",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertFalse(os.path.exists(settings))
```

In the two tests that use `SettingsScriptBackend` the ROM tree does not need to exist: nothing is scanned (the worker is faked) and the cache is off.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest tests.test_app tests.test_cli -v`

Expected: FAIL (`DashboardApp() got an unexpected keyword argument 'settings_path'`; the preview writes four files; `--settings` is unknown).

- [ ] **Step 3: Rewrite the app**

In `roms_dashboard/app.py`, change the imports to:

```python
import os
import threading
import time
from typing import Callable

from . import scanner
from .model import Snapshot, load_snapshot, save_snapshot
from .settings import save_settings
from .ui import views
from .ui.state import SETTINGS_TAB, DashboardState
```

and replace the class `DashboardApp` with:

```python
class DashboardApp:
    def __init__(
        self,
        state: DashboardState,
        backend,
        canvas,
        worker: ScanWorker | None = None,
        cache_path: str | None = None,
        scan_factory: Callable[[], ScanWorker | None] | None = None,
        settings_path: str | None = None,
    ):
        self.state = state
        self.backend = backend
        self.canvas = canvas
        self.worker = worker
        self.cache_path = cache_path
        self.scan_factory = scan_factory
        self.settings_path = settings_path
        self.running = True
        self.dirty = True
        self._worker_handled = False
        # Diagnostic switches (see ui/sdl.py): log every action and optionally
        # keep the loop alive so a full button sequence can be recorded.
        self._no_quit = bool(os.environ.get("ROM_DASHBOARD_NO_QUIT"))
        if worker is not None:
            self.state.scanning = True
            worker.start()
        self.state.start_animation()

    def _save_cache(self, snapshot: Snapshot) -> None:
        if not self.cache_path:
            return
        try:
            save_snapshot(self.cache_path, snapshot)
        except OSError:
            pass

    def _save_settings(self) -> None:
        pending = self.state.settings_to_save()
        if pending is None or not self.settings_path:
            return
        try:
            save_settings(self.settings_path, pending)
        except OSError as exc:
            self.state.settings_error = str(exc)
            self._log(f"settings save failed: {exc}")
            return
        self.state.mark_settings_saved(pending)
        self._log(f"settings saved path={self.settings_path}")

    def _start_scan(self) -> None:
        if self.state.scanning or self.scan_factory is None:
            return
        worker = self.scan_factory()
        if worker is None:
            return
        self.worker = worker
        self._worker_handled = False
        self.state.scanning = True
        worker.start()

    def check_worker(self) -> None:
        worker = self.worker
        if worker is None or self._worker_handled or not worker.finished:
            return
        self._worker_handled = True
        self.state.scanning = False
        if worker.error is not None:
            self.state.status_error = True
            self.state.status_text = f"Scan error: {worker.error}"
        elif worker.snapshot is not None:
            self.state.update_snapshot(worker.snapshot)
            self.state.status_error = False
            self.state.status_text = ""
            self.state.start_animation()
            self._save_cache(worker.snapshot)
        self.dirty = True

    def _log(self, message: str) -> None:
        logger = getattr(self.backend, "log", None)
        if logger is not None:
            logger(message)

    def handle_action(self, action: str) -> None:
        if action == "quit":
            self._log(f"action=quit no_quit={self._no_quit}")
            self._save_settings()
            if not self._no_quit:
                self.running = False
            return
        before_selected = self.state.selected
        before_tab = self.state.tab
        before = (
            self.state.tab,
            self.state.sort_key,
            self.state.ext_filter,
            self.state.scrape_filter,
            self.state.settings.theme,
        )
        self.state.handle_action(action)
        after = (
            self.state.tab,
            self.state.sort_key,
            self.state.ext_filter,
            self.state.scrape_filter,
            self.state.settings.theme,
        )
        if after != before:
            self.state.start_animation()
        elif self.state.selected != before_selected:
            # Moving inside the current deck updates the detail panel in place;
            # it must not replay the bar-grow animation.
            self.state.anim_started = None
        if before_tab == SETTINGS_TAB and self.state.tab != SETTINGS_TAB:
            self._save_settings()
        if self.state.pending_sync:
            self.state.pending_sync = False
            self._start_scan()
        self._log(
            f"action={action} tab={self.state.tab} selected={self.state.selected}"
            f" sort={self.state.sort_key} ext={self.state.ext_filter}"
            f" scrape={self.state.scrape_filter}"
            f" lang={self.state.settings.language} theme={self.state.settings.theme}"
            f" row={self.state.settings_row}"
            f" sync_on_start={self.state.settings.sync_on_start}"
        )
        self.dirty = True

    def run(self) -> None:
        last_pulse = 0.0
        was_animating = False
        while self.running:
            now = time.monotonic()
            animating = self.state.is_animating(now)
            if animating or was_animating:
                self.dirty = True
            was_animating = animating
            if self.state.scanning and now - last_pulse >= 0.4:
                self.dirty = True
                last_pulse = now
            if self.dirty:
                views.render_dashboard(self.canvas, self.state, now=now)
                self.backend.present(self.canvas)
                self.dirty = False
            if animating:
                timeout = 16
            elif self.state.scanning:
                timeout = 50
            else:
                timeout = 120
            actions = self.backend.poll_events(timeout)
            for action in actions:
                self.handle_action(action)
                if not self.running:
                    break
            self.check_worker()
        self._save_settings()
```

- [ ] **Step 4: Rewrite the CLI**

In `roms_dashboard/cli.py`, change the imports to:

```python
from . import aggregate, scanner
from .app import DashboardApp, ScanWorker, default_cache_path
from .demo import build_demo_snapshot
from .model import Snapshot, load_snapshot, save_snapshot
from .settings import (
    LANGUAGES,
    THEME_NAMES,
    Settings,
    default_settings_path,
    load_settings,
)
from .ui import views
from .ui.canvas import Canvas
from .ui.format import format_int, format_pct, format_size
from .ui.state import TABS, DashboardState
```

Add these options to `build_parser` (before `--preview`), and change the help of `--preview`:

```python
    parser.add_argument(
        "--settings",
        metavar="FILE",
        help="settings JSON path (default: settings.json next to the app)",
    )
    parser.add_argument(
        "--no-settings",
        action="store_true",
        help="neither read nor write the settings",
    )
    parser.add_argument(
        "--theme",
        choices=THEME_NAMES,
        help="theme for this run only (never saved)",
    )
    parser.add_argument(
        "--lang",
        choices=LANGUAGES,
        help="language for this run only (never saved)",
    )
    parser.add_argument(
        "--preview",
        metavar="DIR",
        help="render the 5 views as PPM files into DIR and exit (no SDL)",
    )
```

Replace `_render_preview` with the two functions below, and replace the part of `main` that follows the `--scan-only` / `--preview` block:

```python
def _load_settings(args) -> tuple[Settings, str | None, dict[str, str]]:
    """Return (loaded settings, path to save to or None, one-run overrides)."""
    if args.no_settings:
        loaded = Settings()
        path = None
    else:
        path = args.settings or default_settings_path()
        loaded = load_settings(path)
    overrides = {}
    if args.lang:
        overrides["language"] = args.lang
    if args.theme:
        overrides["theme"] = args.theme
    return loaded, path, overrides


def _render_preview(
    snapshot: Snapshot,
    directory: str,
    settings: Settings,
    overrides: dict[str, str],
) -> None:
    os.makedirs(directory, exist_ok=True)
    for tab in range(len(TABS)):
        state = DashboardState(snapshot, settings=settings, overrides=overrides)
        state.set_tab(tab)
        canvas = Canvas(views.WIDTH, views.HEIGHT, state.theme.bg)
        views.render_dashboard(canvas, state)
        path = os.path.join(directory, f"tab{tab}.ppm")
        canvas.save_ppm(path)
        print(path)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.scan_only or args.preview:
        snapshot = (
            build_demo_snapshot()
            if args.demo
            else scanner.scan(
                roms_root=args.root,
                es_systems_path=args.es_systems,
                userdata=args.userdata,
            )
        )
        if args.preview:
            loaded, _path, overrides = _load_settings(args)
            _render_preview(snapshot, args.preview, loaded, overrides)
            return 0
        if not args.demo and not args.no_cache:
            try:
                save_snapshot(args.cache, snapshot)
            except OSError as exc:
                print(f"WARNING: could not save cache: {exc}", file=sys.stderr)
        if args.json:
            print(snapshot.to_json())
        else:
            _print_summary(snapshot)
        return 0

    loaded, settings_path, overrides = _load_settings(args)

    if args.demo:
        initial = build_demo_snapshot()
        worker = None
    else:
        initial = None if args.no_cache else load_snapshot(args.cache)
        if initial is None:
            initial = Snapshot(root=args.root, generated_at=0.0)
        worker = (
            ScanWorker(args.root, args.es_systems, args.userdata)
            if loaded.sync_on_start
            else None
        )

    state = DashboardState(
        initial, settings=loaded, overrides=overrides, sync_enabled=not args.demo
    )
    canvas = Canvas(views.WIDTH, views.HEIGHT, state.theme.bg)
    try:
        from .ui.sdl import SdlBackend

        backend = SdlBackend(
            width=views.WIDTH,
            height=views.HEIGHT,
            fullscreen=not args.windowed,
        )
    except Exception as exc:  # noqa: BLE001 - no SDL/display means a clean exit to ES
        print(f"ERROR: could not open the SDL2 UI: {exc}", file=sys.stderr)
        return 1

    def scan_factory() -> ScanWorker:
        return ScanWorker(args.root, args.es_systems, args.userdata)

    app = DashboardApp(
        state,
        backend,
        canvas,
        worker=worker,
        cache_path=None if (args.no_cache or args.demo) else args.cache,
        scan_factory=None if args.demo else scan_factory,
        settings_path=settings_path,
    )
    try:
        app.run()
    finally:
        backend.close()
    return 0
```

`_print_summary` does not change: its `format_int`, `format_size` and `format_pct` calls use the default language, English.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python3 -m unittest tests.test_app tests.test_cli -v`

Expected: all tests pass.

- [ ] **Step 6: Hand off**

Report the files changed and the test results. Do not run git.

---

## Wave 8

### Task 15: Documentation and final verification

> **Execution note (2026-12-16).** Three README blocks were adjusted when they were applied. Edit 19: the project structure lists `roms_dashboard/atomic.py` (the helper of Task 2's note). Edit 21: the note about the installer says that its rsync excludes `settings.json`, because the installer (outside this repository) was changed to do so. Edit 22: the uninstall block no longer copies `gamelist.xml` to `gamelist.xml.bak-roms-dashboard-*`, because the installer and the manual blocks no longer create those backups (a follow-up requested by the human).
> The French example of edit 5 uses U+202F, the separator the app prints. Edit 17's test count is the number of tests of the final run.

**Files:**
- Modify: `README.md`
- Modify: `AGENTS.md` (untracked and ignored by `.gitignore`: the edits stay in the working tree, they are not committed)
- Modify: `.gitignore`

**Interfaces:**
- Consumes: the behavior implemented by T1–T14. Nothing is imported.
- Produces: documentation that matches the code. No unit test covers this task; step 4 is its check.

Every edit below is exact text: replace the **old** block with the **new** block and leave the rest of the file alone. The blocks are wrapped as in the files (about 80 columns); keep that wrapping. `N` in README edit 17 is the number of tests of the final run; step 4 fills it in.

- [ ] **Step 1: Update README.md**

Twenty-three edits, in file order.

**1. Intro: what the app writes and what it looks like**

**old**

````text
- **Read-only.** ROMs, gamelists and media are never modified. The only file
  the app writes is its own cache.
- **Readable from the couch.** 640×480 cyberpunk-neon interface with large
  type, animated bars and a coverage donut, driven with the built-in pad.
````

**new**

````text
- **Read-only.** ROMs, gamelists and media are never modified. The only files
  the app writes are its own cache and its settings file.
- **Readable from the couch.** 640×480 interface with large type, animated
  bars and a coverage donut, driven with the built-in pad, in five languages
  and five color themes.
````

**2. Table of contents: the new section**

**old**

````text
- [Cache and background scan](#cache-and-background-scan)
- [How it works](#how-it-works)
````

**new**

````text
- [Cache and background scan](#cache-and-background-scan)
- [Settings, languages and themes](#settings-languages-and-themes)
- [How it works](#how-it-works)
````

**3. Five views instead of four**

**old**

````text
### Four views

L1 / R1 (or left / right) switch between four views; the selection wraps
around. The footer shows the keys available in the current view and the view
number.

| View | What it answers |
|---|---|
| **Overview** | How many ROMs do I have, how much space is left, how well scraped is the library? |
| **Systems** | What is in each system? |
| **Storage** | What is taking up the space? |
| **Scraping** | What is missing from the metadata? |
````

**new**

````text
### Five views

L1 / R1 switch between five views and the selection wraps around; left / right
do the same in the first four. The footer shows the keys available in the
current view and the view number (`1/5` … `5/5`).

| View | What it answers |
|---|---|
| **Overview** | How many ROMs do I have, how much space is left, how well scraped is the library? |
| **Systems** | What is in each system? |
| **Storage** | What is taking up the space? |
| **Scraping** | What is missing from the metadata? |
| **Settings** (gear) | Should the app scan at start, can I force a scan now, which language and which theme? |
````

**4. The Settings subsection, after Scraping**

**old**

````text
- **Bottom**: coverage by system, worst image coverage first, with one bar
  for images and one for descriptions per row.

### Status and feedback
````

**new**

````text
- **Bottom**: coverage by system, worst image coverage first, with one bar
  for images and one for descriptions per row.

#### Settings

The fifth tab shows a gear instead of a title. It has four rows:

| Row | Values | Default |
|---|---|---|
| Sync on start | `ON` / `OFF` | ON |
| Force sync | `SYNC NOW`, `SCANNING` while a scan runs, `N/A` in `--demo` | — |
| Language | English, Español, Français, Italiano, Deutsch | English |
| Theme | Cyberpunk, Matrix, Amber CRT, Synthwave, Game Boy | Cyberpunk |

Up / down move between the rows (they stop at the first and the last one).
Left / right change the value of the selected row: Sync on start goes OFF /
ON, Language and Theme cycle and wrap around, and Force sync ignores them.
**A** toggles Sync on start, starts Force sync, and selects the next value on
the Language and Theme rows. **B** returns to the view you came from. L1 / R1
and Start / Select work here as in every view.

The settings are saved when you leave the tab (B, L1 or R1) and when you exit
the app, and only when something changed. If the file cannot be written the
window shows `Could not save settings` in red and tries again the next time.

### Status and feedback
````

**5. Status and feedback: languages and number formats**

**old**

````text
- Labels are in English; numbers use Spanish formatting (`15.295`, `91,8 GB`).
  Text that does not fit is cut with an ellipsis.
````

**new**

````text
- Labels are in English by default; Spanish, French, Italian and German are
  selectable in Settings. Numbers follow the language: `15,295` and `91.8 GB`
  in English; `15.295` and `91,8 GB` in Spanish, Italian and German; `15 295`
  (with a narrow no-break space, U+202F) and `91,8 GB` in French. Text that
  does not fit is cut with an ellipsis.
````

**6. Controls table and the paragraph after it**

**old**

````text
| Action | Gamepad | Keyboard (PC) | Available in |
|---|---|---|---|
| Switch view | L1 / R1, D-pad left / right, stick left / right | ← / → | all views |
| Move selection | D-pad up / down, stick up / down | ↑ / ↓ | Systems, Storage, Scraping |
| Exit to EmulationStation | Start or Select | Esc or Q | all views |

The face buttons (**A, B, X, Y**) are intentionally unbound: the sort,
extension-filter and scraping-filter options were removed until their
behaviour is defined again. The footer keycaps only show what is bound.
````

**new**

````text
| Action | Gamepad | Keyboard (PC) | Available in |
|---|---|---|---|
| Switch view | L1 / R1 | PageUp / PageDown | all views |
| Switch view | D-pad left / right, stick left / right | ← / → | the first four views |
| Move selection | D-pad up / down, stick up / down | ↑ / ↓ | Systems, Storage, Scraping |
| Move row | D-pad up / down, stick up / down | ↑ / ↓ | Settings |
| Change value | D-pad left / right, stick left / right | ← / → | Settings |
| Toggle or activate | A | Enter or Space | Settings |
| Leave Settings (saves) | B, L1 / R1 | Backspace, PageUp / PageDown | Settings |
| Exit to EmulationStation | Start or Select | Esc or Q | all views |

**A** and **B** are bound in Settings only; **X** and **Y** stay unbound, and
so do the sort, extension-filter and scraping-filter options, which were
removed until their behaviour is defined again. The footer keycaps only show
what is bound: in Settings they are Up/Down, Left/Right, A and B.
````

**7. The three input-mapping bullets**

**old**

````text
- **GameController mapping** (standard SDL): Back (4) and Start (6) exit,
  L1 / R1 (9 / 10) switch view, D-pad (11–14) moves, left stick (axes 0/1,
  threshold 16000 of ±32767). Face buttons 0–3 are unbound.
- **Raw joystick, Anbernic profile** (device name contains `anbernic` or
  `rg40xx`): L1 = 7, R1 = 8, Select = 9, Start = 10, D-pad = hat 0, left stick
  = axes 0/1. Face buttons 3–6 are unbound.
- **Raw joystick, generic profile** (SDL controller button order): 4 / 6 =
  Back / Start, 9 / 13 = L1 / D-pad left, 10 / 14 = R1 / D-pad right,
  11 / 12 = D-pad up / down, hat 0, axes 0/1 and 6/7.
````

**new**

````text
- **GameController mapping** (standard SDL): Back (4) and Start (6) exit,
  L1 / R1 (9 / 10) switch view, D-pad (11–14) moves, left stick (axes 0/1,
  threshold 16000 of ±32767). Printed B (SDL A, 0) is *back*, printed A
  (SDL B, 1) is *accept*; X (2) and Y (3) are unbound.
- **Raw joystick, Anbernic profile** (device name contains `anbernic` or
  `rg40xx`): L1 = 7, R1 = 8, Select = 9, Start = 10, D-pad = hat 0, left stick
  = axes 0/1. Printed A = 3 (*accept*), printed B = 4 (*back*); X = 6 and
  Y = 5 are unbound.
- **Raw joystick, generic profile** (SDL controller button order): 4 / 6 =
  Back / Start, 9 / 13 = L1 / D-pad left, 10 / 14 = R1 / D-pad right,
  11 / 12 = D-pad up / down, hat 0, axes 0/1 and 6/7. SDL A (0) is *back*,
  SDL B (1) is *accept*; 2 and 3 are unbound.
````

**8. Input diagnostics: the fields of the action line**

**old**

````text
The log also contains one `action=… tab=… selected=… sort=… ext=… scrape=…`
line per action, and notes such as `ignored-raw`, `ignored-controller`,
`repeat-guard` and `axis-repeat`. Both variables are unset by default and
nothing is written unless they are set.
````

**new**

````text
The log also contains one line per action with the fields `action`, `tab`,
`selected`, `sort`, `ext`, `scrape`, `lang`, `theme`, `row` and
`sync_on_start`, a `settings saved path=…` or `settings save failed: …` line
when the settings are written, and notes such as `ignored-raw`,
`ignored-controller`, `repeat-guard` and `axis-repeat`. Both variables are
unset by default and nothing is written unless they are set.
````

**9. Cache and background scan: Sync on start and Force sync**

**old**

````text
- **At start** the app loads the cache, if any, so the screen is filled
  immediately, and starts a scan in a background thread. The status chip shows
  `SCANNING` meanwhile.
````

**new**

````text
- **At start** the app loads the cache, if any, so the screen is filled
  immediately, and starts a scan in a background thread. The status chip shows
  `SCANNING` meanwhile.
- With **Sync on start** off (Settings) the app loads the cache and starts no
  scan; the chip shows `SYNCED HH:MM` of the cached data, or `NO DATA`.
  **Force sync** (Settings) starts a scan in the background whatever the
  toggle says.
````

**10. The new section, between "Cache and background scan" and "How it works"**

**old**

````text
- The cache is a JSON snapshot (schema version 1) written atomically
  (temporary file, `fsync`, rename), so an interrupted write cannot corrupt
  it. A corrupt or unreadable cache is ignored.

## How it works
````

**new**

````text
- The cache is a JSON snapshot (schema version 1) written atomically
  (temporary file, `fsync`, rename), so an interrupted write cannot corrupt
  it. A corrupt or unreadable cache is ignored.

## Settings, languages and themes

The fifth tab (the gear) has four rows. Three of them are settings and are
stored in `settings.json` next to the app
(`/userdata/system/tools/roms-dashboard/settings.json` on the console);
`--settings FILE` or `ROM_DASHBOARD_SETTINGS` point somewhere else, and
`--no-settings` neither reads nor writes the file.

| Setting | Values | Default |
|---|---|---|
| Sync on start | ON, OFF | ON |
| Language | `en`, `es`, `fr`, `it`, `de` | `en` (English) |
| Theme | `cyberpunk`, `matrix`, `amber_crt`, `synthwave`, `game_boy` | `cyberpunk` (Cyberpunk) |

- **When they are saved.** Leaving the tab (B, L1 or R1) and exiting the app
  write the file, and only when a value changed in the window. The write is
  atomic (temporary file, `fsync`, rename), so an interrupted write cannot
  corrupt it. A failed write shows `Could not save settings` in the window
  and is retried the next time.
- **When the file is wrong.** A missing, unreadable or invalid file yields the
  defaults, and a single invalid value falls back to the default of its
  field. The app always starts.
- **Sync on start** decides whether a scan starts with the app. With it off
  the cached data is shown and nothing is scanned. **Force sync** (the fourth
  row, not stored) starts a scan in the background whatever the toggle says;
  it shows `N/A` in `--demo`, where there is nothing to scan.
- **Language** changes every label and the number format. `--scan-only` keeps
  printing English. Language and theme names are shown in their own language
  and are not translated.
- **Theme** recolors the whole interface; bars and the donut animate in every
  theme.
- **`--theme` and `--lang`** apply to one run only and are never written to
  the file.
- **Not translated**: `ROM`, `//`, `DECK`, the `RG40XX-H` chip, `TOP 5`, the
  word ROMs, system and extension names, theme names, language names and the
  keycaps.

## How it works
````

**11. How it works: the new plain modules**

**old**

````text
`scanner` only reads the filesystem, `model` is plain dataclasses with JSON
serialization, `aggregate` is pure functions, `state` holds the navigation,
filters and animation clock, `views` draws, `canvas` is a software RGB
framebuffer and `sdl` blits it to the window and polls events. Everything
except `sdl` runs without SDL, which is what makes headless previews and the
tests possible.
````

**new**

````text
`scanner` only reads the filesystem, `model` is plain dataclasses with JSON
serialization, `aggregate` is pure functions, `state` holds the navigation,
filters and animation clock, `views` draws, `canvas` is a software RGB
framebuffer and `sdl` blits it to the window and polls events. `settings`,
`theme` and `i18n` hold plain data (the settings, the palettes and the
catalogs) that `state` and `views` read. Everything except `sdl` runs
without SDL, which is what makes headless previews and the tests possible.
````

**12. Using it on the console: A and B**

**old**

````text
Open **Tools** → **ROMs Dashboard** and press A. Inside the app, Start or
Select return to EmulationStation (the face buttons do nothing for now). A
headless check from a PC:
````

**new**

````text
Open **Tools** → **ROMs Dashboard** and press A. Inside the app, Start or
Select return to EmulationStation; A and B work in the Settings tab, the
fifth one. A headless check from a PC:
````

**13. Using it on a PC: five previews**

**old**

````text
python3 main.py --demo --preview /tmp/roms-preview   # the 4 views as PPM, no SDL
````

**new**

````text
python3 main.py --demo --preview /tmp/roms-preview   # the 5 views as PPM, no SDL
````

**14. Command-line reference: the new options**

**old**

````text
| `--no-cache` | Neither read nor write the cache. |
````

**new**

````text
| `--no-cache` | Neither read nor write the cache. |
| `--settings FILE` | Settings path (default `settings.json` next to the app, or `$ROM_DASHBOARD_SETTINGS`). |
| `--no-settings` | Neither read nor write the settings. |
| `--theme NAME` | Theme for this run only, never saved: `cyberpunk`, `matrix`, `amber_crt`, `synthwave`, `game_boy`. |
| `--lang CODE` | Language for this run only, never saved: `en`, `es`, `fr`, `it`, `de`. |
````

**15. Command-line reference: `--preview`**

**old**

````text
| `--preview DIR` | Render the four views as `tab0.ppm` … `tab3.ppm` in `DIR` and exit (no SDL; uses demo data with `--demo`, otherwise a real scan without writing the cache). |
````

**new**

````text
| `--preview DIR` | Render the five views as `tab0.ppm` … `tab4.ppm` in `DIR` and exit (no SDL; uses demo data with `--demo`, otherwise a real scan without writing the cache). It uses the saved theme and language, unless `--theme` or `--lang` override them. |
````

**16. Environment variables**

**old**

````text
| `ROM_DASHBOARD_CACHE` | Default cache path. |
````

**new**

````text
| `ROM_DASHBOARD_CACHE` | Default cache path. |
| `ROM_DASHBOARD_SETTINGS` | Default settings path. |
````

**17. Tests: the count and what they cover**

**old**

````text
49 tests, standard library only, about one second. They cover the counting
rules (extensions, folders, exclusions, gamelist matching, ghosts,
warnings), the snapshot JSON and the atomic cache, totals, filters and
sorting, the canvas primitives and number formatting, the navigation state,
the rendering of every view (including empty and scanning states and the
animation), the app loop with a fake backend, the input mappings of every
profile and an SDL2 smoke test with the dummy video driver (skipped when
`libSDL2` is not installed).
````

**new**

````text
N tests, standard library only, a few seconds. They cover the counting rules
(extensions, folders, exclusions, gamelist matching, ghosts, warnings), the
snapshot JSON and the atomic cache, totals, filters and sorting, the canvas
primitives, number formatting in the five languages, the glyphs of the
embedded font, the settings model and its atomic write, the five themes and
their contrast, the catalogs of the five languages, the navigation state and
the settings rows, the rendering of every view in every theme and language
(including empty and scanning states and the animation), the app loop with a
fake backend, the input mappings of every profile and an SDL2 smoke test with
the dummy video driver (skipped when `libSDL2` is not installed).
````

**18. Troubleshooting: two rows**

**old**

````text
| A system shows «not configured» | The folder is not in `es_systems.cfg` | Expected for extra folders; it is still counted with heuristics. |
````

**new**

````text
| A system shows «not configured» | The folder is not in `es_systems.cfg` | Expected for extra folders; it is still counted with heuristics. |
| Settings are not kept | The file cannot be written, or `--no-settings`, `--theme` or `--lang` were used | Look for `Could not save settings` in the Settings tab; run without `--no-settings`; note that `--theme` and `--lang` are never saved. |
| A language or theme does not change | The value was not changed in the Settings tab, or the tab was not left | Change it in the fifth tab and leave the tab with B: the file is written when the tab is left and when the app exits. |
````

**19. Project structure: the new modules**

**old**

````text
│   ├── model.py                 Snapshot / SystemStats, JSON, atomic cache
│   ├── scanner.py               reads /userdata/roms, gamelists, es_systems.cfg, statvfs
│   ├── aggregate.py             totals, filters, sorting, extensions
│   ├── demo.py                  sample snapshot for --demo and previews
│   ├── cli.py                   argparse and execution modes
│   ├── app.py                   app loop and background scan thread
│   └── ui/
│       ├── canvas.py            RGB canvas and primitives (rect, text, donut, triangle)
│       ├── font.py              bitmap font loader
│       ├── font_data.py         embedded font data (generated by tools/gen_font.py)
│       ├── format.py            number, size and percentage formatting
│       ├── views.py             the four views drawn on the canvas
│       ├── state.py             navigation, filters and animation clock (no SDL)
│       ├── input_map.py         keyboard / gamepad → actions (no SDL)
│       └── sdl.py               SDL2 backend through ctypes
````

**new**

````text
│   ├── model.py                 Snapshot / SystemStats, JSON, atomic cache
│   ├── scanner.py               reads /userdata/roms, gamelists, es_systems.cfg, statvfs
│   ├── aggregate.py             totals, filters, sorting, extensions
│   ├── demo.py                  sample snapshot for --demo and previews
│   ├── settings.py              Settings model, load and atomic save
│   ├── cli.py                   argparse and execution modes
│   ├── app.py                   app loop and background scan thread
│   └── ui/
│       ├── canvas.py            RGB canvas and primitives (rect, text, donut, triangle)
│       ├── font.py              bitmap font loader
│       ├── font_data.py         embedded font data (generated by tools/gen_font.py)
│       ├── format.py            number, size and percentage formatting per language
│       ├── theme.py             the five color palettes
│       ├── i18n.py              catalog loading and lookup
│       ├── locales/             one module per language (en, es, fr, it, de)
│       ├── views.py             the five views drawn on the canvas
│       ├── settings_view.py     the settings window
│       ├── state.py             navigation, filters, settings and animation clock (no SDL)
│       ├── input_map.py         keyboard / gamepad → actions (no SDL)
│       └── sdl.py               SDL2 backend through ctypes
````

**20. Manual installation: keep the console's settings**

**old**

````text
rsync -rt --whole-file --no-perms --no-owner --no-group \
  --exclude '__pycache__' --exclude '*.pyc' --exclude 'cache.json' --exclude 'tools' \
  "$SRC/" "root@$HOST:$APP/"
````

**new**

````text
rsync -rt --whole-file --no-perms --no-owner --no-group \
  --exclude '__pycache__' --exclude '*.pyc' --exclude 'cache.json' \
  --exclude 'settings.json' --exclude 'tools' \
  "$SRC/" "root@$HOST:$APP/"
````

**old**

````text
Without `rsync`: `scp -r "$SRC" "root@$HOST:/userdata/system/tools/"`, then
delete `__pycache__`, `tools` and `cache.json` inside the copied folder on
the console.
````

**new**

````text
Without `rsync`: `scp -r "$SRC" "root@$HOST:/userdata/system/tools/"`, then
delete `__pycache__`, `tools` and `cache.json` inside the copied folder on
the console. A `settings.json` in the PC's folder is copied over the
console's one: move it away on the PC first to keep the console's settings.
````

**21. Automatic installation: a note about the installer**

**old**

````text
Then open **Tools** in EmulationStation and launch **ROMs Dashboard** with A.
````

**new**

````text
Then open **Tools** in EmulationStation and launch **ROMs Dashboard** with A.

The installer lives outside this repository. Before reinstalling, check that
its rsync excludes `settings.json` as well, or a reinstall overwrites the
saved settings (the manual path below already does).
````

**22. Uninstalling: what else is removed**

**old**

````text
The `gamelist.xml.bak-roms-dashboard-*` backups can be deleted afterwards.
````

**new**

````text
The `gamelist.xml.bak-roms-dashboard-*` backups can be deleted afterwards.

The app folder also held `cache.json` and `settings.json`; both are gone
after the uninstall, so the next install starts with the defaults.
````

**23. Validation notes: what is still pending on the console**

**old**

````text
- The button ids were cross-checked against three independent sources:
  `/usr/share/emulationstation/es_input.cfg` on the console, the KNULLI wiki
  (Play → Basic Inputs) and the event log of a press of each button.
````

**new**

````text
- The button ids were cross-checked against three independent sources:
  `/usr/share/emulationstation/es_input.cfg` on the console, the KNULLI wiki
  (Play → Basic Inputs) and the event log of a press of each button.

Not yet validated on the console (pending):

- The settings window: the gear tab, the four rows, and saving when the tab
  is left and when the app exits.
- The five themes and the five languages, including the text that does not
  fit.
- The A and B bindings of the Settings tab, with `ROM_DASHBOARD_INPUT_LOG`
  enabled.
````

- [ ] **Step 2: Update AGENTS.md**

Six edits, in file order.

**1. Path B, step 1: keep the console's settings**

**old**

````text
**1. Copy the application** (keeps the console's `cache.json`, leaves out
`__pycache__` and `tools/`)

```bash
$SSH "mkdir -p '$APP'"
rsync -rt --whole-file --no-perms --no-owner --no-group \
  --exclude '__pycache__' --exclude '*.pyc' --exclude 'cache.json' --exclude 'tools' \
  "$SRC/" "$ANBERNIC_USER@$ANBERNIC_HOST:$APP/"
$SSH "chmod +x '$APP/run.sh' '$APP/main.py'"
```
````

**new**

````text
**1. Copy the application** (keeps the console's `cache.json` and
`settings.json`, leaves out `__pycache__` and `tools/`)

```bash
$SSH "mkdir -p '$APP'"
rsync -rt --whole-file --no-perms --no-owner --no-group \
  --exclude '__pycache__' --exclude '*.pyc' --exclude 'cache.json' \
  --exclude 'settings.json' --exclude 'tools' \
  "$SRC/" "$ANBERNIC_USER@$ANBERNIC_HOST:$APP/"
$SSH "chmod +x '$APP/run.sh' '$APP/main.py'"
```
````

**2. Verify, row 3: five previews**

**old**

````text
| 3 | The UI renders without a display | `cd $APP && python3 main.py --demo --preview /tmp/rd-preview` | prints four `tabN.ppm` paths |
````

**new**

````text
| 3 | The UI renders without a display | `cd $APP && python3 main.py --demo --preview /tmp/rd-preview` | prints five `tabN.ppm` paths (`tab0.ppm` … `tab4.ppm`) |
````

**3. Hand over to the human: what to check on the screen**

**old**

````text
- L1 / R1 switch views and B returns to EmulationStation.
````

**new**

````text
- L1 / R1 switch views and Start or Select return to EmulationStation;
- the fifth tab (gear) opens the settings: change the theme and the language,
  leave the tab with B, reopen the app and confirm that it starts with those
  values.
````

**4. Rollback: what is removed**

**old**

````text
`/userdata/system/tools/roms-dashboard` (including the cache, which is
rebuilt on the next run), the launcher, the images and the gamelist entry, and
restarts EmulationStation. Nothing else on the console was changed.
````

**new**

````text
`/userdata/system/tools/roms-dashboard` (including the cache and
`settings.json`, which are rebuilt with the defaults on the next run), the
launcher, the images and the gamelist entry, and restarts EmulationStation.
Nothing else on the console was changed.
````

**5. Working on the code: languages and number formats**

**old**

````text
- **Constraints**: standard library only (the console has no `pip`); the
  scanner is read-only; code, identifiers and comments in English; UI labels
  in English and numbers in Spanish format.
````

**new**

````text
- **Constraints**: standard library only (the console has no `pip`); the
  scanner is read-only; code, identifiers and comments in English; UI labels
  in English by default through the catalogs in `roms_dashboard/ui/locales/`;
  numbers follow the language; `--scan-only` prints English format.
````

**6. Troubleshooting: settings are not kept**

**old**

````text
| A button does the wrong thing | The pad is seen with other ids | Ask the human to run once with `ROM_DASHBOARD_INPUT_LOG=/tmp/rd-input.log` set in the launcher, then read the `input_source` and `action=` lines. |
````

**new**

````text
| A button does the wrong thing | The pad is seen with other ids | Ask the human to run once with `ROM_DASHBOARD_INPUT_LOG=/tmp/rd-input.log` set in the launcher, then read the `input_source` and `action=` lines. |
| The settings are not kept | The file could not be written, or `--no-settings` was used | Check for `Could not save settings` in the Settings tab; run without `--no-settings`. |
````

- [ ] **Step 3: Ignore the settings file in git**

In `.gitignore`:

**old**

````text
cache.json
*.ppm
````

**new**

````text
cache.json
settings.json
*.ppm
````

- [ ] **Step 4: Final verification**

Run from `/home/user/Projects/roms-dashboard`:

```bash
python3 -m unittest discover -s tests -t . -v
python3 main.py --demo --preview preview-check
python3 main.py --demo --scan-only --no-cache
grep -n -i -e "### Four views" -e "between four views" -e "the four views" -e "4 views" -e "tab3.ppm" -e "Spanish format" -e "cyberpunk-neon" README.md AGENTS.md
rm -rf preview-check
git status --short
```

Expected:

- the suite ends with `OK` (`Ran N tests`): write that `N` into README edit 17 if it still says `N`;
- the preview prints five paths, `preview-check/tab0.ppm` … `preview-check/tab4.ppm`;
- the scan prints a `ROMs: … | Systems: … | …` line in English format (thousands separator `,`);
- the `grep` prints nothing;
- `git status --short` shows `README.md` and `.gitignore` as modified and nothing else from this plan (`AGENTS.md` is ignored and does not appear; files that were already untracked before the plan are not part of it).

- [ ] **Step 5: Hand off**

Report the three files changed, the number of tests, the five preview paths and the output of the `grep`. Do not run git.

---

## Definition of done

- 15 commits on `main`, one per task, with the messages of the wave-gate table. T15 commits `README.md` and `.gitignore`; `AGENTS.md` stays untracked because `.gitignore` ignores it.
- `python3 -m unittest discover -s tests -t .` passes with every test of T1–T14.
- `python3 main.py --demo --preview DIR` writes `tab0.ppm` … `tab4.ppm` in the saved theme and language.
- The settings file is written when the Settings tab is left and when the app exits, never when nothing changed, and never for `--theme`, `--lang` or `--no-settings`.
- `README.md`, `AGENTS.md` and `.gitignore` describe the settings window, the five languages and the five themes.

Not done by this plan; only the user can do it on the console (spec section 10):

- Install the new version and check the five views, the gear tab, the five themes and the five languages on the real screen.
- Confirm the A and B bindings of the Settings tab with `ROM_DASHBOARD_INPUT_LOG` enabled.
- Check that the installer `install-roms-dashboard.sh` (outside this repository) excludes `settings.json` when it copies the app.

The orchestrator's last report to the human: the 15 commits, the number of tests passing, the three documentation files, and the three pending console checks.
