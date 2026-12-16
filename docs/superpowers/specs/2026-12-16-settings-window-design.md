# Settings window: sync control, i18n, themes and persistence

Design spec for `roms-dashboard`. Date: 2026-12-16. Status: approved in
conversation. The implementation plan is a separate document.

Implementation note (2026-12-16): the fifth tab shows its title as text
(`Settings` in English, the catalog's translation in the other languages),
not the gear icon this document describes. The human asked for the change
after the first implementation.

Second implementation note (2026-12-16): the coverage caption of the overview
donut is drawn at `cy + 4`, not at `cy + 10`, so that the Spanish and Italian
captions stay inside the hole; the Italian caption is `imm.` and the German
gamelist line says `Ungelistet:`. Two layout budgets in `tests/test_i18n.py`
now measure both.

## 1. Goal

Add a settings window to the dashboard, reached as a fifth tab with a gear
icon. It holds a toggle for scanning the ROM library on start, an action to
force a scan, the UI language and the visual theme. Leaving the window saves
the settings, so the next launch starts with them.

The whole UI becomes translatable into English, Spanish, French, Italian and
German (English by default), and five independent color themes become
selectable (Cyberpunk by default).

## 2. Scope

### In scope

- A fifth tab (gear) with four rows: Sync on start, Force sync, Language,
  Theme.
- The `sync_on_start` setting, default `true`.
- A Force sync action.
- i18n for `en`, `es`, `fr`, `it`, `de`; default `en`.
- Five themes: Cyberpunk (default), Matrix, Amber CRT, Synthwave, Game Boy.
- Persistence of the settings in `settings.json`.
- Language-dependent number formatting.
- Regeneration of the embedded font with the glyphs the new languages need.
- Correction of the keyboard arrow keycodes (see section 12).

### Out of scope

- The console name. It stays hardcoded as `RG40XX-H` in the header chip and
  in the SDL window title, by the user's decision.
- More languages, a theme editor, translation of system display names.
- `install-roms-dashboard.sh`, which lives outside this repository. It
  should exclude `settings.json` from rsync; the manual rsync command in
  `AGENTS.md` is updated.
- Installing on, or testing on, the console. That is done by the user.

## 3. Decisions taken during brainstorming

| Topic | Decision | Why |
|---|---|---|
| How the window opens | Fifth tab, reached with L1/R1 like the other views | No new global binding; always visible |
| Console name | Left hardcoded | User's decision |
| Themes | Cyberpunk, Matrix, Amber CRT, Synthwave, Game Boy | User's choice |
| Number format | Follows the language | User's choice; replaces the "numbers in Spanish format" rule in `AGENTS.md` |
| Architecture | Theme and language live in the state; new modules | No hidden global state; testable without SDL |
| Input | L1/R1 and D-pad left/right become different actions; A and B bound | Needed to change values inside the window |
| Visual mockups | Not used | User's choice |

## 4. Architecture

Each layer keeps depending only on the ones to its left:

```
scanner ──► model ──► aggregate ──► settings ──► ui/state ──► ui/views ──► ui/canvas ──► ui/sdl
                                   ui/theme ──┘     ▲
                                   ui/i18n ─────────┘
```

### 4.1 New modules

**`roms_dashboard/settings.py`**

- `Settings` dataclass: `language: str = "en"`, `theme: str = "cyberpunk"`,
  `sync_on_start: bool = True`.
- `default_settings_path()`: `settings.json` next to the application
  (`/userdata/system/tools/roms-dashboard/settings.json` on the console, the
  project folder on a PC), overridable with `ROM_DASHBOARD_SETTINGS`.
- `load_settings(path) -> Settings`: a missing, unreadable or invalid file
  yields the defaults; an unknown language or theme yields the default for
  that field; it never raises.
- `save_settings(path, settings)`: atomic write (temporary file, `fsync`,
  `os.replace`), like `save_snapshot`. JSON shape:
  `{"version": 1, "language": "en", "theme": "cyberpunk", "sync_on_start": true}`.

**`roms_dashboard/ui/theme.py`**

- `Theme`: an immutable object with the 18 base colors that are constants in
  `views.py` today, the six derived colors and `card_accents` (section 5).
- `THEMES: dict[str, Theme]` with the five palettes, `THEME_NAMES` in
  selector order, `DEFAULT_THEME = "cyberpunk"`, and
  `get_theme(name) -> Theme` (unknown name returns the default).

**`roms_dashboard/ui/i18n.py`**

- `LANGUAGES = ("en", "es", "fr", "it", "de")`, `DEFAULT_LANGUAGE = "en"`.
- `LANGUAGE_NAMES`: each language in its own language (`English`,
  `Español`, `Français`, `Italiano`, `Deutsch`); these names are not
  translated.
- `STRINGS: dict[str, dict[str, str]]`: the catalog.
- `tr(lang, key, **params) -> str`: a missing key falls back to English and
  then to the key itself; an unknown language falls back to English.

**`roms_dashboard/ui/settings_view.py`**

- `render_settings(canvas, state, now)`: draws the panel, the four rows and
  the status line of the settings tab.

### 4.2 Changed modules

- `ui/state.py`: the constructor takes `settings: Settings | None` and exposes
  `settings`, `theme` (a `Theme`) and `tr(key, **params)`; tab identifiers `("overview", "systems", "storage",
  "scraping", "settings")` with `SETTINGS_TAB = 4`; `settings_row`,
  `pending_sync` and `settings_dirty`; `handle_action` routes by tab.
- `ui/views.py`: the color constants become `t = state.theme` fields; all
  text goes through `state.tr()`; the background and animation caches also
  key on theme and language; `RENDERERS[4]` is the settings view; the tab
  strip draws a gear for the fifth tab.
- `ui/format.py`: `format_int(value, lang="en")`,
  `format_size(value, lang="en")` and `format_pct(value, lang="en")`.
- `ui/input_map.py`: new actions and corrected keycodes (section 7.2).
- `app.py`: a `scan_factory` callable to start a scan on demand, the force
  sync handling and the saving of the settings.
- `cli.py`: `--settings FILE`, `--no-settings`, `--theme NAME`,
  `--lang CODE`; `--preview` renders the five views, settings tab included,
  with the saved or overridden theme and language. The canvas is created with
  `state.theme.bg`.
- `tools/gen_font.py` and `ui/font_data.py`: regenerated (section 6.3).

### 4.3 Data flow

1. **Start**: `cli.main` loads the settings (unless `--no-settings`),
   applies the `--lang` and `--theme` overrides, builds the
   `DashboardState` and, when `sync_on_start` is true and the mode is not
   `--demo`, starts the `ScanWorker`. When it is false, no worker is
   started and the cached snapshot, if any, is shown.
2. **Inside the window**: an action reaches `state.handle_action`, which
   changes the settings, sets `settings_dirty` and, for Force sync, sets
   `pending_sync`. `app.handle_action` consumes `pending_sync` and starts
   a new worker if none is running. The app redraws.
3. **Leaving the window or quitting**: the app writes `settings.json` if
   `settings_dirty` is set.
4. **Next launch**: the values come from the file.

## 5. Themes

### 5.1 Theme object

Base colors: `bg`, `bg_grid`, `bg_scan`, `panel`, `panel_alt`,
`panel_deep`, `border`, `border_hi`, `text`, `muted`, `faint`,
`cyan`, `magenta`, `violet`, `lime`, `amber`, `green`, `red`.

Derived with the ratios used today: `cyan_dim = mix(bg, cyan, 0.42)`,
`magenta_dim = mix(bg, magenta, 0.38)`, `violet_dim = mix(bg, violet, 0.40)`,
`amber_dim = mix(bg, amber, 0.40)`, `lime_dim = mix(bg, lime, 0.38)`,
`lime_line = mix(bg, lime, 0.70)`, and
`card_accents = (cyan, magenta, violet, lime)`.

The role names are kept in every theme. In the monochrome themes the four
accents are four shades of one hue. The unused aliases `ACCENT`, `ACCENT2`,
`BLUE`, `GOOD`, `WARN` and `BAD` are dropped.

### 5.2 Palettes (initial values, RGB)

| Role | Cyberpunk | Matrix | Amber CRT | Synthwave | Game Boy |
|---|---|---|---|---|---|
| `bg` | 5,6,15 | 0,8,4 | 12,7,0 | 16,6,32 | 15,28,15 |
| `bg_grid` | 12,20,42 | 3,22,11 | 36,21,2 | 40,16,72 | 27,48,27 |
| `bg_scan` | 3,4,10 | 0,5,3 | 8,4,0 | 10,3,22 | 10,20,10 |
| `panel` | 10,16,36 | 3,18,9 | 26,15,2 | 30,12,58 | 24,44,24 |
| `panel_alt` | 18,28,58 | 7,32,16 | 46,27,4 | 48,20,88 | 36,64,36 |
| `panel_deep` | 6,10,24 | 1,11,5 | 16,9,1 | 20,8,40 | 18,34,18 |
| `border` | 32,51,94 | 16,72,36 | 100,60,8 | 96,40,160 | 58,98,58 |
| `border_hi` | 61,93,154 | 32,116,60 | 156,96,14 | 150,70,220 | 88,136,88 |
| `text` | 232,248,255 | 200,255,214 | 255,214,140 | 250,236,255 | 224,240,176 |
| `muted` | 132,158,200 | 104,190,128 | 214,150,60 | 190,150,230 | 156,180,110 |
| `faint` | 74,96,142 | 56,124,74 | 140,92,30 | 124,88,174 | 98,124,70 |
| `cyan` | 0,245,255 | 0,255,102 | 255,176,32 | 0,240,255 | 184,208,120 |
| `magenta` | 255,43,214 | 120,255,160 | 255,140,20 | 255,60,172 | 140,168,88 |
| `violet` | 150,110,255 | 60,220,120 | 230,120,10 | 170,110,255 | 112,140,70 |
| `lime` | 198,255,61 | 190,255,90 | 255,210,90 | 255,190,60 | 224,240,176 |
| `amber` | 255,176,32 | 220,255,120 | 255,196,64 | 255,140,60 | 200,220,140 |
| `green` | 57,255,136 | 0,230,80 | 255,224,130 | 80,255,200 | 168,196,104 |
| `red` | 255,59,107 | 255,96,96 | 255,96,64 | 255,80,120 | 200,90,70 |

The Cyberpunk column is exactly the palette in the code today. In the
monochrome themes `red` is the one exception: it stays warm so that errors
remain distinguishable from the "synced" state.

### 5.3 Rules

- Cyberpunk keeps the current values, so the default look does not change.
- Contrast, measured with WCAG relative luminance and enforced by a test:
  `text` at least 7:1 on `bg`; `muted` at least 4.5:1 on `bg`; `faint`
  at least 3:1 on `bg`; each of the seven accent roles at least 3:1 on
  `bg` and on `panel_deep`. The values above satisfy these thresholds; if
  a value is tuned later, the test decides.
- Theme names are not translated.
- Changing the theme redraws everything and replays the bar animation.
- The background cache and the animation cache include the theme in their key.

## 6. Internationalization

### 6.1 Catalog

- Keys are stable identifiers, for example `tab.overview`,
  `status.scanning`, `hint.view`, `settings.sync_on_start`.
- The five languages have exactly the same keys and the same placeholders.
- The catalog holds the 65 literals that `views.py` draws today plus the four
  tab titles from `state.py`, and the new strings of the settings window.
- Messages use placeholders instead of concatenation, including the ones
  that join two segments with ` · ` and the ` · not configured` suffix that
  is appended to a system name.
- Not translated: `ROM`, `//`, `DECK`, the `RG40XX-H` chip, the word `ROMs`,
  system display names from `es_systems.cfg`, extension names, theme names,
  language names, the keycaps (`L1/R1`, `Up/Down`, `Left/Right`, `A`, `B`,
  `Start/Select`), and the `--scan-only` output.
- Not in the catalog: `SORT_LABELS` and `SCRAPE_FILTER_LABELS`, which no
  view draws, and the `Scan error: …` text of `app.py`, which is never
  drawn and stays in English.
- Fallback: a missing key falls back to English, then to the key itself.

### 6.2 Numbers

| Language | Thousands | Decimal | Example |
|---|---|---|---|
| `en` | `,` | `.` | `15,295`, `91.8 GB` |
| `es`, `it`, `de` | `.` | `,` | `15.295`, `91,8 GB` |
| `fr` | U+202F | `,` | `15 295`, `91,8 GB` |

`format_pct` is unchanged (`92%`). The grouping rule is unchanged. The
`--scan-only` summary prints English format.

### 6.3 Font

- `tools/gen_font.py` adds U+00A0 to U+017F (Latin-1 Supplement and Latin
  Extended-A) and U+202F to the character set, and stores only the glyphs
  the TTF really has.
- `roms_dashboard/ui/font_data.py` is regenerated with Pillow and DejaVu
  Sans Mono on the PC. The console needs no Pillow.
- A test asserts that every character of every catalog string exists in each
  of the five font sizes, so nothing falls back to `?`.

### 6.4 Layout constraints

The status chip, the footer hints of every view, the tab titles, the rows of
the settings window and the empty-state messages must fit their fixed widths
in all five languages; a test measures them on the canvas. The sublines that
`fit_text` already cuts with an ellipsis in English stay that way. The
monospace font advances 7 px per character in `small`, 8 in `normal` and
`bold`, 11 in `title` and 20 in `huge`.

## 7. Settings window

### 7.1 Layout

- The tab strip has five tabs of 128 px. The fifth shows a gear drawn with
  canvas primitives (ring and teeth) instead of a title. The footer counter
  reads `1/5` to `5/5`.
- One panel between `TOP` and `BOTTOM` holds a title and four rows, in
  this order: `sync_on_start`, `force_sync`, `language`, `theme`.
- The selected row is highlighted with the accent bar, like the list rows in
  the other views. Choice rows show the value between two arrows, the toggle
  shows `ON` or `OFF`, the action row shows a chip.
- The footer of this tab shows four hints: Move, Change, Select and Back.
  The Exit hint is left out so that the row fits in German and French.
- A status line under the rows is normally empty. It shows the error when
  the settings cannot be written.

### 7.2 Controls

| Action | Gamepad | Keyboard |
|---|---|---|
| Move row | D-pad up / down, stick | Up / Down |
| Change value | D-pad left / right, stick | Left / Right |
| Toggle or activate | Printed A | Enter or Space |
| Leave the window (saves) | Printed B, L1 / R1 | Backspace, PageUp / PageDown |
| Exit the app | Start / Select | Esc / Q |

Input mapping changes:

- L1 and R1 emit `prev_view` and `next_view`, which switch tabs in every
  tab, wrapping, as L1 and R1 do today. The D-pad and the stick keep `left`
  and `right`. In tabs 0 to 3 `left` and `right` still switch the view; in
  the settings tab they change the value of the selected row.
- In the settings tab, `accept` toggles the toggle row, starts a scan on the
  Force sync row and cycles a choice row forward. `left` and `right` on the
  Force sync row do nothing. `back` leaves the tab to the previous one.
- `accept` and `back` are ignored outside the settings tab.
- Button ids: SDL game controller, printed A = button 1, printed B = button 0;
  raw joystick with the Anbernic profile, A = 3, B = 4; raw generic profile,
  A = 0, B = 1.
- Keycodes: Enter = 13, Space = 32, Backspace = 8, PageUp = 1073741899,
  PageDown = 1073741902, Up = 1073741906, Down = 1073741905 (section 12).

### 7.3 Behavior of each row

- **Sync on start**: ON by default, which scans at start as today. OFF
  loads the cache and starts no scan; the chip shows `SYNCED HH:MM` of the
  cached snapshot, or `NO DATA`.
- **Force sync**: A starts a background scan whatever the toggle says. While
  a scan runs the row shows `SCANNING` and A is ignored. When the scan
  finishes, the snapshot is swapped in, the cache is written and the bars
  animate, as today. In `--demo` the row is disabled.
- **Language**: cycles through the five languages, wrapping; it applies at
  once.
- **Theme**: cycles through the five themes, wrapping; it applies at once
  and replays the bar animation.
- The row index is clamped, with no wrap, like the lists in the other views.

### 7.4 Saving

- The file is written when the settings tab is left (L1, R1 or B) and when
  the app exits, and only if something changed.
- `--theme` and `--lang` are one-run overrides and are never written.
- The next launch reads language, theme and `sync_on_start` from the file.
- `--no-settings` disables both reading and writing. `--no-cache` and
  `--demo` do not affect the settings. `--scan-only` does not read or
  write them.

## 8. Errors

| Situation | Behavior |
|---|---|
| Settings file missing, unreadable or invalid | Defaults are used |
| Unknown language or theme in the file | The default for that field is used |
| Settings cannot be written | The status line in the panel shows the error; the app keeps running |
| Cache cannot be written | Ignored, as today |
| Scan fails | `SCAN ERROR` with the previous data on screen, as today |

## 9. Tests

All tests are `unittest`, standard library only.

- `tests/test_settings.py`: defaults, round trip, invalid values, missing
  or broken file, atomic write, no write when nothing changed.
- `tests/test_i18n.py`: the five languages have the same keys and the same
  placeholders; every character of every string has a glyph in the five font
  sizes; number formatting per language; the status chip, the footer hints,
  the tab titles and the settings rows fit their widths in the five
  languages.
- `tests/test_theme.py`: the five themes are complete; Cyberpunk holds the
  current values; the contrast thresholds hold.
- `tests/test_settings_view.py`: the settings tab renders in the five
  themes and the five languages; row movement and value changes.
- `tests/test_app.py`: with `sync_on_start` off no worker starts; Force
  sync starts one worker and is ignored while scanning; leaving the tab
  saves; quitting saves; changing theme or language redraws.
- `tests/test_sdl.py` and `tests/test_ui.py`: the new mappings in the
  three profiles and on the keyboard, and the corrected keycodes. The
  keyboard test must assert the real keycodes, not only the module constants.
- Existing tests that count four tabs (`range(4)`, the `TABS` tuple, the
  preview file names) move to five.
- `tests/test_cli.py`: `--settings`, `--no-settings`, `--theme`,
  `--lang`, and the preview of five views.

## 10. Verification on the console (pending, by the user)

- The five checks of `AGENTS.md` still apply; the preview check expects
  five files.
- New on-screen check: open the fifth tab, change the theme and the language,
  leave with B, reopen the app and confirm that it starts with those values.
- A and B are bound for the first time. They must be confirmed on the device
  with `ROM_DASHBOARD_INPUT_LOG`: one press must produce one `accept` or
  `back` action in whichever SDL stream is in use.

## 11. Documentation

- `README.md`: Features, Controls, status texts, number format, command
  line reference, environment variables, tests, project structure,
  uninstalling, validation notes, and the statement that the cache is the
  only file the app writes.
- `AGENTS.md`: the constraint on number format, the verification table (five
  preview files), the rsync exclude list, the uninstall text, and the
  hand-over text that says B returns to EmulationStation.
- `.gitignore`: add `settings.json`.

## 12. Risks and pre-existing defects

- **Keyboard arrows are mis-mapped today.** `ui/input_map.py` defines
  `SDLK_UP = 1073741901` and `SDLK_DOWN = 1073741902`. libSDL2 on the
  development PC reports those keycodes as End and PageDown; Up is
  `1073741906` and Down is `1073741905`. On a PC the Up arrow therefore
  does nothing and PageDown acts as Down. The design binds PageUp and
  PageDown and the settings window needs the arrows, so the two constants are
  corrected and `tests/test_sdl.py` is updated. The gamepad paths are not
  affected.
- **A and B are bound for the first time.** Their ids are the ones measured
  and documented in `input_map.py`; the device check in section 10
  confirms them.
- **Longer translations.** German and French strings can overflow the chip,
  the footer and the tabs; the tests in section 9 measure them.
- **Larger font blob.** The embedded font grows with the new glyphs, which
  increases the file size and the first-use decompression time.
- **Installer outside this repository.** It must exclude `settings.json`,
  or a reinstall would overwrite the saved settings.
- **`--scan-only` output.** Its numbers change from Spanish to English
  format.
