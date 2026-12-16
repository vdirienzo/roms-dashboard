# roms-dashboard — ROM dashboard for the RG40XX-H (KNULLI)

![Overview view of the ROMs Dashboard in the Cyberpunk theme, rendered by the app with demo data](docs/screenshots/overview-cyberpunk.png)

A read-only dashboard that runs **on the console itself** and shows what is in
the ROM library: how many ROMs each system has, how much space they take, how
full `/userdata` is, how complete the scraping is (images and descriptions
in `gamelist.xml`), what is wrong with the library and what its metadata says
about it. It is launched from **EmulationStation → Tools** with the gamepad.

- **No extra software on the console.** It uses the stock `python3` and
  `libSDL2` through `ctypes`: no `pip`, no compilation, no packages.
- **Read-only.** ROMs, gamelists and media are never modified. The only files
  the app writes are its own cache, its settings file and the text report you
  ask it to export.
- **Readable from the couch.** 640×480 interface with large type, animated
  bars and a coverage donut, driven with the built-in pad, in five languages
  and six color themes.
- **Also runs on a PC** with demo data and a keyboard, and headless for
  diagnostics.

## Table of contents

- [Screenshots](#screenshots)
- [Features](#features)
- [Controls](#controls)
- [What it measures](#what-it-measures)
- [Cache and background scan](#cache-and-background-scan)
- [Settings, languages and themes](#settings-languages-and-themes)
- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installing on the console](#installing-on-the-console)
- [Using it](#using-it)
- [Tests](#tests)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Install guide for AI agents](#install-guide-for-ai-agents)
- [Validation notes](#validation-notes)
- [Credits](#credits)

## Screenshots

The interface is 640×480. The images below were rendered by the app itself
with `python3 main.py --demo --preview <dir> --theme <theme> --no-settings`,
so they show the same pixels the console draws, with demo data instead of a
real ROM library. The battery and clock chips are off by default and therefore
do not appear in these captures; the Dropdown images show the Settings Theme
dropdown, the Export confirm images show the Export report confirmation modal
opened from the same demo state, and the final row shows the Overview, Settings
and Settings Theme dropdown in the Knulli theme.

| | | |
|---|---|---|
| <a href="docs/screenshots/overview-cyberpunk.png"><img src="docs/screenshots/overview-cyberpunk.png" width="300" alt="Overview view in the Cyberpunk theme"></a><br>**Overview · Cyberpunk** | <a href="docs/screenshots/overview-matrix.png"><img src="docs/screenshots/overview-matrix.png" width="300" alt="Overview view in the Matrix theme"></a><br>**Overview · Matrix** | <a href="docs/screenshots/overview-amber-crt.png"><img src="docs/screenshots/overview-amber-crt.png" width="300" alt="Overview view in the Amber CRT theme"></a><br>**Overview · Amber CRT** |
| <a href="docs/screenshots/overview-synthwave.png"><img src="docs/screenshots/overview-synthwave.png" width="300" alt="Overview view in the Synthwave theme"></a><br>**Overview · Synthwave** | <a href="docs/screenshots/overview-game-boy.png"><img src="docs/screenshots/overview-game-boy.png" width="300" alt="Overview view in the Game Boy theme"></a><br>**Overview · Game Boy** | <a href="docs/screenshots/settings-cyberpunk.png"><img src="docs/screenshots/settings-cyberpunk.png" width="300" alt="Settings view in the Cyberpunk theme"></a><br>**Settings · Cyberpunk** |
| <a href="docs/screenshots/systems-synthwave.png"><img src="docs/screenshots/systems-synthwave.png" width="300" alt="Systems view in the Synthwave theme"></a><br>**Systems · Synthwave** | <a href="docs/screenshots/storage-amber-crt.png"><img src="docs/screenshots/storage-amber-crt.png" width="300" alt="Storage view in the Amber CRT theme"></a><br>**Storage · Amber CRT** | <a href="docs/screenshots/scraping-matrix.png"><img src="docs/screenshots/scraping-matrix.png" width="300" alt="Scraping view in the Matrix theme"></a><br>**Scraping · Matrix** |
| <a href="docs/screenshots/settings-dropdown-cyberpunk.png"><img src="docs/screenshots/settings-dropdown-cyberpunk.png" width="300" alt="Settings Theme dropdown in the Cyberpunk theme"></a><br>**Dropdown · Cyberpunk** | <a href="docs/screenshots/settings-dropdown-matrix.png"><img src="docs/screenshots/settings-dropdown-matrix.png" width="300" alt="Settings Theme dropdown in the Matrix theme"></a><br>**Dropdown · Matrix** | <a href="docs/screenshots/settings-dropdown-synthwave.png"><img src="docs/screenshots/settings-dropdown-synthwave.png" width="300" alt="Settings Theme dropdown in the Synthwave theme"></a><br>**Dropdown · Synthwave** |
| <a href="docs/screenshots/settings-export-cyberpunk.png"><img src="docs/screenshots/settings-export-cyberpunk.png" width="300" alt="Export report confirmation in the Cyberpunk theme"></a><br>**Export confirm · Cyberpunk** | <a href="docs/screenshots/settings-export-matrix.png"><img src="docs/screenshots/settings-export-matrix.png" width="300" alt="Export report confirmation in the Matrix theme"></a><br>**Export confirm · Matrix** | <a href="docs/screenshots/settings-export-synthwave.png"><img src="docs/screenshots/settings-export-synthwave.png" width="300" alt="Export report confirmation in the Synthwave theme"></a><br>**Export confirm · Synthwave** |
| <a href="docs/screenshots/overview-knulli.png"><img src="docs/screenshots/overview-knulli.png" width="300" alt="Overview view in the Knulli theme"></a><br>**Overview · Knulli** | <a href="docs/screenshots/settings-knulli.png"><img src="docs/screenshots/settings-knulli.png" width="300" alt="Settings view in the Knulli theme"></a><br>**Settings · Knulli** | <a href="docs/screenshots/settings-dropdown-knulli.png"><img src="docs/screenshots/settings-dropdown-knulli.png" width="300" alt="Settings Theme dropdown in the Knulli theme"></a><br>**Dropdown · Knulli** |

## Features

### Seven views

L1 / R1 and left / right (D-pad or stick) switch between seven views and the
selection wraps around, including into and out of Settings. Inside Settings,
values are changed through the dropdown, toggle or confirmation modal opened
with **A**. The footer shows the keys available in the current view and the
view number (`1/7` … `7/7`).

| View | What it answers |
|---|---|
| **Overview** | How many ROMs do I have, how much space is left, how well scraped is the library? |
| **Systems** | What is in each system? |
| **Storage** | What is taking up the space? |
| **Scraping** | What is missing from the metadata? |
| **Health** | What is wrong with the library: unlisted ROMs, ghost entries, missing images and descriptions, duplicates, low free space, folders that are not configured systems, scanner warnings? |
| **Profile** | What does the metadata say about the library: genres, release decades, how much has been played and which games the most? |
| **Settings** | Should the app scan at start, can I force a scan now, which language and theme, show the battery and clock chips, export a report, when should it exit by itself? |

#### Overview

- **KPI cards**: total ROMs (with the number of systems), systems with ROMs,
  total ROM size and free space on `/userdata` (with its share of the total;
  it turns amber from 90 % used).
- **Scrape coverage**: a donut with the share of ROMs that have an image, and
  bars for *With image* and *With description* (percentage and `n of N`).
- **Space on /userdata**: used of total, used percentage, free space, a usage
  bar (amber from 90 %) and the number of gamelist entries and unlisted ROMs.
- **Systems with most ROMs**: the top 5, with bars relative to the largest.
- **Change summary**: after a scan that replaced earlier data, one line
  between the cards and the panels, such as `Since last sync: +12 ROMs ·
  +1.4 GB · images +0.5% · descriptions -1.0%`. There is no line on the first
  scan.

#### Systems

- **Left**: one row per system with a bar and the ROM count, and a scrollbar.
  **X** cycles the sort (ROMs, Size, Name, Coverage) and **Y** the extension
  filter (all types, then every extension of the library); chips next to the
  title show the current sort and filter.
- **Right**: details of the selected system: display name, folder name (marked
  «not configured» when the folder is not in `es_systems.cfg`), ROM count and
  size, image and description coverage, **unlisted** ROMs, **ghosts** and the
  four most common extensions with their size.

#### Storage

- **Top**: used, total, free and used percentage of `/userdata`.
- **Left**: size by system, largest first, with a scrollbar.
- **Right**: the selected system with its four largest extensions by size.

#### Scraping

- **Top**: global image and description coverage (percentage and `n of N`).
- **Bottom**: coverage by system, worst image coverage first, with one bar
  for images and one for descriptions per row. **Y** cycles the filter shown
  in the chip (All, Complete, No image, No description, Unlisted).

#### Health

- **Left**: the problems found in the snapshot, in a fixed order, each with
  its count (a percentage for low free space); findings with a count of 0 are
  left out and the chip shows the total number of issues.
- **Right**: the selected finding: its count and the systems behind it,
  largest first, with a few example names; duplicates also show the groups
  and the space they would free, and warnings show their text.

#### Profile

- **Cards**: ROMs with a genre (and the number of genres), ROMs with a
  release year (and the range), ROMs played (and the total play time),
  favorites (and their share of the ROMs).
- **Panels**: the six most common genres, the seven most recent decades with
  ROMs, and the five most played games with their system and play time.

#### Settings

The seventh tab is titled Settings. It has eight rows:

| Row | Values | Default |
|---|---|---|
| Sync on start | `ON` / `OFF` | ON |
| Force sync | `SYNC NOW`, `SCANNING` while a scan runs, `N/A` in `--demo` | — |
| Language | English, Español, Français, Italiano, Deutsch | English |
| Theme | Cyberpunk, Matrix, Amber CRT, Synthwave, Game Boy, Knulli | Cyberpunk |
| Show battery | `ON` / `OFF` | OFF |
| Show clock | `ON` / `OFF` | OFF |
| Export report | `EXPORT` | — |
| Idle exit | `Never`, `1 min`, `5 min`, `10 min`, `30 min` | 5 min |

Up / down move between the rows (they stop at the first and the last one).
Left / right and L1 / R1 switch views out of Settings, just like on every
other view. **A** toggles Sync on start, Show battery and Show clock, starts
Force sync, opens the Export report confirmation, and opens a dropdown for
Language, Theme and Idle exit. In the dropdown, up / down or left / right move
the highlight and wrap around, **A** applies the highlighted value and closes
it, and **B** closes it without changing anything. **B** outside a dialog
returns to the view you came from; L1 / R1 and Start / Select work here as in
every view.

**Export report** opens a confirmation modal that shows the question and the
full destination path (`.../report.txt`, wrapped over lines when it is long).
**Cancel** is selected by default; left / right or up / down choose **Cancel**
or **Export**, **A** confirms and **B** cancels. Only confirming **Export**
writes `report.txt` next to `settings.json`, in the language of the interface,
and then the line under the rows shows `Report saved: report.txt` in green or
`Could not write the report` in red. The result is cleared every time the tab
is opened again, and the export also works in `--demo`.

The settings are saved when you leave the tab (B, L1 or R1) and when you exit
the app, and only when something changed. If the file cannot be written the
window shows `Could not save settings` in red and tries again the next time.

### Status and feedback

- The status chip in the header shows `SCANNING` (pulsing), `SCANNING done/total`
  while the scan counts the system folders, `SYNCED HH:MM` (time of the data
  on screen), `SYNCED HH:MM · N s` when the snapshot also knows how long its
  scan took, `SCAN ERROR` or `NO DATA`.
- A clock chip (`HH:MM`) and, when the console exposes a battery, a battery
  chip (icon and percentage; green while charging, red at 15 % or less, amber
  at 30 % or less) sit to the left of the status chip. Both are off by
  default: enable Show clock and Show battery in Settings to draw them.
- Bars and the donut grow with an eased, staggered animation when the app
  starts, when the view changes, when the sort or a filter changes and when
  new data arrives. Moving the selection only refreshes the detail panel; it
  does not replay the animation.
- Labels are in English by default; Spanish, French, Italian and German are
  selectable in Settings. Numbers follow the language: `15,295` and `91.8 GB`
  in English; `15.295` and `91,8 GB` in Spanish, Italian and German; `15 295`
  (with a narrow no-break space, U+202F) and `91,8 GB` in French. Text that
  does not fit is cut with an ellipsis.

## Controls

| Action | Gamepad | Keyboard (PC) | Available in |
|---|---|---|---|
| Switch view | L1 / R1 | PageUp / PageDown | all views |
| Switch view | D-pad left / right, stick left / right | ← / → | all views (outside dialogs) |
| Move selection | D-pad up / down, stick up / down | ↑ / ↓ | Systems, Storage, Scraping, Health |
| Jump a page | L2 / R2 | Home / End | Systems, Storage, Scraping, Health |
| Sort | X | X | Systems |
| Filter | Y | Y | Systems, Scraping |
| Move row | D-pad up / down, stick up / down | ↑ / ↓ | Settings |
| Toggle, run or open modal/dropdown | A | Enter or Space | Settings |
| Move in dialog | D-pad arrows, stick | arrows | Settings dropdown or export confirmation |
| Confirm dialog | A | Enter or Space | Settings dropdown or export confirmation |
| Cancel dialog | B | Backspace | Settings dropdown or export confirmation |
| Leave Settings (saves) | B, L1 / R1, D-pad left / right | Backspace, PageUp / PageDown, ← / → | Settings (outside dialogs) |
| Exit to EmulationStation | Start or Select | Esc or Q | all views |

**A** and **B** are bound in Settings only. **X** cycles the sort on Systems;
**Y** cycles the extension filter on Systems and the coverage filter on
Scraping; on every other view X and Y do nothing. **L2 / R2** move the
selection by one page (12 rows on Systems and Health, 9 on Storage and
Scraping) and stop at the first and the last row. The footer keycaps show no
L2/R2 hint (there is no room for it), so it is documented here only: they list
L1/R1, Up/Down where there is a list, X and Y where they are bound and
Start/Select; in Settings they are L1/R1, Up/Down, A and B, and with a
dropdown open Up/Down, A and B, and with the export confirmation open
Left/Right, A and B.

### How input is handled

SDL2 can report a pad through two event streams at once: the raw joystick
stream and the game-controller stream. EmulationStation sets
`SDL_GAMECONTROLLERCONFIG` when it launches an app, so on the RG40XX-H the
built-in pad is exposed as a GameController; outside EmulationStation (an SSH
shell, for example) it is only a raw joystick.

- The backend opens **one** device: the first GameController if SDL knows one,
  otherwise joystick 0. Only events from that stream are handled; events from
  the other stream are ignored. One physical press is therefore exactly one
  action.
- **Labels vs positions**: KNULLI names the face buttons by direction, not by
  the printed label (knulli.org → Play → Basic Inputs). The printed **A** is
  the *east* button, which SDL's GameController API reports as **B** (button
  1); printed B is south = SDL A (0); printed X is north = SDL Y (3); printed
  Y is west = SDL X (2). Raw ids of the RG40XX-H, from
  `/usr/share/emulationstation/es_input.cfg` (block "Anbernic RG40XX-H
  Controller"): printed A = 3, B = 4, X = 6,
  Y = 5, L1 = 7, R1 = 8, Select = 9, Start = 10, Function = 11, L3 = 12,
  L2 = 13, R2 = 14, R3 = 15; D-pad = hat 0; left stick = axes 0/1. All of
  them were measured on the console except X, Y, L2 and R2, which are pending
  validation on the device.
- **GameController mapping** (standard SDL): Back (4) and Start (6) exit,
  L1 / R1 (9 / 10) switch view, D-pad (11–14) moves, left stick (axes 0/1,
  threshold 16000 of ±32767). Printed B (SDL A, 0) is *back*, printed A
  (SDL B, 1) is *accept*, printed Y (SDL X, 2) is *filter* and printed X
  (SDL Y, 3) is *sort*. The triggers (axes 4 / 5) are *page up* / *page down*;
  a trigger rests at 0 and only its positive side is tested.
- **Raw joystick, Anbernic profile** (device name contains `anbernic` or
  `rg40xx`): L1 = 7, R1 = 8, Select = 9, Start = 10, D-pad = hat 0, left stick
  = axes 0/1. Printed A = 3 (*accept*), printed B = 4 (*back*), printed Y = 5
  (*filter*), printed X = 6 (*sort*), L2 = 13 (*page up*), R2 = 14 (*page
  down*). This profile does not read the triggers as axes, so one press cannot
  produce two actions.
- **Raw joystick, generic profile** (SDL controller button order): 4 / 6 =
  Back / Start, 9 / 13 = L1 / D-pad left, 10 / 14 = R1 / D-pad right,
  11 / 12 = D-pad up / down, hat 0, axes 0/1 and 6/7, triggers on axes 4 / 5.
  SDL A (0) is *back*, SDL B (1) is *accept*, 2 is *filter* and 3 is *sort*.
- **Bounce protection**: the same action from the same control within 80 ms is
  dropped; an axis fires only when it crosses the threshold (holding the stick
  does not repeat); the triggers go through the same 80 ms guard, because they
  can jitter around the threshold; keyboard auto-repeat is ignored.
- **Not yet checked on the device**: that the new actions fire as documented.
  The ids of X (6), Y (5), L2 (13) and R2 (14) come from `es_input.cfg`, and
  the actions bound to them, like the trigger axes of the GameController and
  generic profiles, have only been exercised in the tests (see
  [Validation notes](#validation-notes)).
- If no pad was open when one is connected, it is picked up automatically.

### Input diagnostics

| Variable | Effect |
|---|---|
| `ROM_DASHBOARD_INPUT_LOG=/path/to/log` | Appends every raw SDL event and the action it produced, plus a `start …` block with the SDL version, the `SDL_*` variables, the devices found and the stream in use. |
| `ROM_DASHBOARD_NO_QUIT=1` | Keeps the app running when a quit action arrives, and disables the idle exit, so a whole button sequence can be recorded in one run. |

The log also contains one line per action with the fields `action`, `tab`,
`selected`, `sort`, `ext`, `scrape`, `lang`, `theme`, `row`, `sync_on_start`
and `report`, a `settings saved path=…` or `settings save failed: …` line
when the settings are written, a `report export failed: …` line when the
report cannot be written, an `idle exit after Ns` line when the app leaves by
itself, and notes such as `ignored-raw`, `ignored-controller`, `repeat-guard`
and `axis-repeat`. Both variables are unset by default and nothing is written
unless they are set.

To check the new bindings on the console, start the app with
`ROM_DASHBOARD_INPUT_LOG` set, press X, Y, L2 and R2 on Systems and Scraping,
and look for `action=sort`, `action=filter`, `action=page_up` and
`action=page_down` in the log. The `start …` line tells which stream is in
use: `input_source=controller`, or `input_source=joystick` with its profile.

## What it measures

### Sources

Everything is read-only against the console's local sources:

| Source | Used for |
|---|---|
| `/userdata/roms/<system>/` | game entries and their sizes |
| `/userdata/roms/<system>/gamelist.xml` | scraping coverage |
| `/usr/share/emulationstation/es_systems.cfg` | display name and valid extensions per system |
| `statvfs('/userdata')` | total, used and free space |
| `/sys/class/power_supply` | battery level and charging state for the header chip |

### Counting rules

1. A **system** is a visible folder under `/userdata/roms`. Folders starting
   with `.` are skipped, and systems with no games are left out.
2. Inside a system these entries are **never games**: `gamelist.xml`,
   `gamelist.xml.*`, `_info.txt`, `images`, `videos`, `manuals`,
   `downloaded_images`, `media`, `music`, `screenshots` (case-insensitive)
   and anything starting with `.`.
3. **Configured system** (present in `es_systems.cfg`): a file is a game only
   if its extension is one of the system's. A folder is a game if its own name
   ends with a valid extension (`Game.zip/`) or if it contains at least one
   file with a valid extension; its size is the sum of every file inside it.
4. **Not configured system**: every file is a game (files without extension
   are counted as `sin-ext`) and every folder is a game with the extension
   `carpeta`. The view marks it «not configured».
5. **Size** is the apparent size of the files (`st_size`), not the space they
   occupy on disk.
6. **`gamelist.xml`**: `<game>` entries are counted. Each `<path>` is
   URL-decoded, resolved relative to the system folder and matched to the ROM
   by its first path component (the file name, or the folder name for folder
   games). A ROM *has an image* or *a description* when its entry has a
   non-empty `<image>` or `<desc>`.
7. **Unlisted** = ROMs on disk with no entry. **Ghosts** = entries whose ROM
   is not on disk.
8. **Storage**: total = `f_blocks × f_frsize`, free = `f_bavail × f_frsize`
   (what `df` shows as available), used = total − free.
9. **Problems** (unreadable folder, malformed gamelist, unreadable
   `es_systems.cfg`) are kept as warnings in the snapshot. `--scan-only`
   prints them to stderr and the UI keeps working with what it could read.
10. **Duplicates**: two or more entries of a system are duplicates when they
    have the same normalized title. A file loses its extension and a folder
    keeps its whole name; `(…)` and `[…]` tag groups are removed, except a
    `(Disc N)` or `[Disk N]` group; then case, spaces and punctuation are
    ignored, so only letters and digits are compared. An entry whose
    normalized title is empty is never a duplicate. **Duplicate files** is the
    number of redundant entries over all groups (a group of *n* entries counts
    *n* − 1) and the **recoverable** size is the sum of every group minus its
    largest entry.
11. **Name lists**: the names behind unlisted ROMs, missing images, missing
    descriptions and ghost entries are stored, at most 200 per list and per
    system. The counters are not capped.
12. **Duplicate groups**: at most 200 groups per system, largest recoverable
    size first, and at most 8 names per group (largest first). The counters
    cover every group; a stored group that holds 8 names may have lost names,
    so the report marks it with an ellipsis.
13. **Per-ROM metadata** comes from the first `<game>` entry, in document
    order, that points to the ROM (a folder can be the target of several
    entries); image and description coverage is true when any entry of that ROM
    has the field. A ROM with no entry is unlisted and counts as missing image
    and missing description.
    - `<genre>` is split on `/` and `,`; a ROM counts once per distinct genre.
    - `<releasedate>` gives the year when it starts with four digits between
      1900 and 2100.
    - `<playcount>` and `<gametime>` count only when they are whole numbers of
      digits, otherwise 0. A ROM is *played* when its playcount is above 0, and
      the play time is the sum of `gametime`.
    - `<lastplayed>` is stored as `YYYY-MM-DD`; `<favorite>` is true for
      `true`, `1` or `yes`.
    - The **most played** list of a system holds the 10 games with the most
      play time (ties: play count, then name).
14. **Progress and duration**: the scanner reports how many system folders it
    has read out of how many it found, and stores the wall time of the scan in
    the snapshot.

### Derived variables

- **Per system**: ROMs, size, count and size per extension, gamelist entries,
  ROMs with image, with description, unlisted, missing image, missing
  description, ghosts, image percentage and description percentage, duplicate
  files and recoverable bytes, and the per-ROM profile (genres, years, played
  ROMs, play time, favorites, most played).
- **Totals**: the sums of the above, systems with ROMs, ROM size, storage
  total / used / free / used percentage, and global image and description
  coverage.
- **Change summary**: new minus old for ROMs, systems, size, image and
  description coverage and free space. The Overview shows ROMs, size and the
  two coverages.
- **Findings**: the problems of a snapshot in a fixed order: scanner warnings,
  low free space (from 90 % used), unlisted ROMs, ghost entries, missing
  images, missing descriptions, duplicates (with the recoverable size) and
  folders that are not configured systems. A finding with a count of 0 is left
  out.
- **Profile**: for the whole library, ROMs with a genre and the number of
  genres, ROMs with a year and the range of years, played ROMs and the total
  play time, favorites, every genre with its count (most frequent first),
  decades in chronological order, and the 10 most played games across systems
  (each system contributes its own top 10; sorted by play time, then play
  count, then name).

### Sorting and filters

- **Systems**: **X** cycles the sort — ROMs (most first), Size (largest
  first), Name (A–Z), Coverage (worst image coverage first) — and **Y** cycles
  the extension filter: all types, then every extension of the library (most
  ROMs first). With a filter on, a system is listed only when it has ROMs of
  that extension, and its bar and count show those ROMs. The sort and the
  filter are shown as chips next to the title.
- **Storage** is always listed by size (largest first) and **Scraping** by
  coverage (worst image coverage first); **Y** on Scraping cycles its filter:
  All, Complete, No image, No description, Unlisted.
- Changing the sort or a filter puts the selection back on the first row. The
  selection is remembered per view.

## Cache and background scan

- **Cache file**: `/userdata/system/tools/roms-dashboard/cache.json`
  (override with `--cache` or `ROM_DASHBOARD_CACHE`; `--no-cache` disables it).
- **At start** the app loads the cache, if any, so the screen is filled
  immediately, and starts a scan in a background thread. The status chip shows
  `SCANNING`, then `SCANNING done/total` as the scan counts the system folders.
- With **Sync on start** off (Settings) the app loads the cache and starts no
  scan; the chip shows `SYNCED HH:MM` of the cached data, or `NO DATA`.
  **Force sync** (Settings) starts a scan in the background whatever the
  toggle says.
- **When the scan finishes** the new snapshot replaces the old one, the bars
  animate, the chip shows `SYNCED HH:MM · N s` with the duration of the scan,
  the Overview shows what changed since the previous data, and the cache is
  written.
- **If the scan fails** the previous data stays on screen and the chip shows
  `SCAN ERROR`.
- **First run without cache**: the chip shows `NO DATA` and the views are
  empty until the scan finishes.
- The cache is a JSON snapshot (schema version 2) written atomically
  (temporary file, `fsync`, rename), so an interrupted write cannot corrupt
  it. It stores the duration of the scan that produced it.
- A cache written by another schema version, or without a version, is
  rejected: the app starts without data (`NO DATA`) and, with Sync on start,
  scans again instead of showing incomplete data. A corrupt or unreadable
  cache is ignored the same way.

## Settings, languages and themes

The seventh tab (Settings) has eight rows. Six of them are settings and are
stored in `settings.json` next to the app
(`/userdata/system/tools/roms-dashboard/settings.json` on the console);
`--settings FILE` or `ROM_DASHBOARD_SETTINGS` point somewhere else, and
`--no-settings` neither reads nor writes the file. The file carries
`"version": 3`.

| Setting | Values | Default |
|---|---|---|
| Sync on start | ON, OFF | ON |
| Language | `en`, `es`, `fr`, `it`, `de` | `en` (English) |
| Theme | `cyberpunk`, `matrix`, `amber_crt`, `synthwave`, `game_boy`, `knulli` | `cyberpunk` (Cyberpunk) |
| Show battery | ON, OFF | OFF |
| Show clock | ON, OFF | OFF |
| Idle exit | `0` (never), `60`, `300`, `600`, `1800` seconds: Never, 1, 5, 10, 30 min | `300` (5 min) |

- **When they are saved.** Leaving the tab (B, L1 / R1 or D-pad / stick
  left / right) and exiting the app write the file, and only when a value
  changed in the window. The write is
  atomic (temporary file, `fsync`, rename), so an interrupted write cannot
  corrupt it. A failed write shows `Could not save settings` in the window
  and is retried the next time.
- **When the file is wrong.** A missing, unreadable or invalid file yields the
  defaults, and a single invalid value falls back to the default of its
  field. The app always starts.
- **Sync on start** decides whether a scan starts with the app. With it off
  the cached data is shown and nothing is scanned. **Force sync** (the second
  row, not stored) starts a scan in the background whatever the toggle says;
  it shows `N/A` in `--demo`, where there is nothing to scan.
- **Idle exit** is the time without input after which the app saves the
  settings and returns to EmulationStation. It never exits while a scan is
  running, and a finished scan restarts the timer, so the result of a long
  scan stays on screen for a full period. It is off in `--demo` and when
  `ROM_DASHBOARD_NO_QUIT` is set.
- **Show battery** and **Show clock** control the two optional header chips.
  Both are off by default, and a file without these fields also loads them as
  OFF. While Show battery is off the app does not read
  `/sys/class/power_supply`; while Show clock is off it does not sample the
  clock.
- **Export report** (not stored) opens a confirmation modal showing the full
  destination path; Cancel is selected by default and only confirming Export
  writes `report.txt` in the folder of the settings file (with `--no-settings`,
  next to the default settings path), in the language of the interface, and
  shows the result under the rows. The path shown in the modal is the exact
  path the exporter uses.
- **Language** changes every label and the number format. Each catalog holds
  130 keys. `--scan-only` keeps printing English. Language and theme names are
  shown in their own language and are not translated.
- **Theme** recolors the whole interface; bars and the donut animate in every
  theme. The Knulli theme follows EmulationStation's ES-THEME-KNULLI colorset:
  base `#121212`, panels `#162224`, steel blue `#4E97D1`, header and selector
  gold `#CACA6E`, and a dark olive selection.
- **`--theme` and `--lang`** apply to one run only and are never written to
  the file.
- **Not translated**: `ROM`, `//`, `DECK`, the `RG40XX-H` chip, `TOP 5`, the
  word ROMs, system and extension names, theme names, language names and the
  keycaps.

## How it works

### Layers

Each layer only depends on the ones to its left:

```
scanner.py ──► model.Snapshot ──► aggregate.py ──► ui/state.py ──► ui/views.py ──► ui/canvas.py ──► ui/sdl.py
(read-only I/O)   (plain data)    (totals, sort,   (navigation,     (drawing)        (RGB buffer)     (ctypes SDL2)
                                    filters)         selection)
```

`scanner` only reads the filesystem, `model` is plain dataclasses with JSON
serialization, `aggregate` is pure functions, `state` holds the navigation,
filters and animation clock, `views` draws, `canvas` is a software RGB
framebuffer and `sdl` blits it to the window and polls events. `settings`,
`theme` and `i18n` hold plain data (the settings, the palettes and the
catalogs) that `state` and `views` read; `power` reads the battery and
`report` writes the text report from a snapshot and the aggregations.
Everything except `sdl` runs without SDL, which is what makes headless
previews and the tests possible.

### Rendering and animation

- The interface is drawn in software on a 640×480 RGB buffer. There are no
  image files and no TTF at runtime: the bitmap font is embedded, compressed,
  in `font_data.py` (five sizes: small, normal, bold, title, huge).
- The static layer (background, header, tabs, panels, text, empty bars) is
  cached under a key built from what can change it: the view, the selection,
  the sort and filters, the snapshot, the scan progress and the change
  summary, the status, the theme and the language, the settings (row, open
  dropdown and its highlight, export confirmation and target path, messages,
  idle exit, chip visibility), the battery and the clock. During an animation only the bar fills and the donut
  are redrawn on top of that cached layer, which keeps the animation cheap on
  the console's CPU.
- Each bar grows with an ease-out curve over 520 ms, with staggered delays;
  the whole animation window is 900 ms.
- The buffer is scaled to the window, so it fills the screen in fullscreen.

### App loop

- The app redraws only when something changed. It waits for input with a
  timeout of 16 ms while animating, 50 ms while scanning and 120 ms when idle.
- The scan runs in a daemon thread; the loop reads its progress, checks it
  after every batch of input and swaps the snapshot in when it is ready.
- The clock is refreshed on every frame when Show clock is on, and the
  battery is read at most every 30 seconds when Show battery is on; each one
  redraws the header only when its value changed.
- With **Idle exit** on, the app saves the settings and leaves after the
  configured time without input; a running scan postpones the exit and a
  finished scan restarts the timer.
- Exiting returns to EmulationStation.

## Requirements

**Console**

- Anbernic RG40XX-H with KNULLI (validated). Other KNULLI / Batocera
  handhelds should work with the generic mappings, but have not been tested.
- EmulationStation with a system for `.sh` scripts (Tools).
- `python3` 3.9 or newer and `libSDL2`, both part of the stock system. No
  `pip`, no build tools and no network are needed on the console.

**PC, to install**: `bash`, `ssh`, `rsync` and `setsid` (util-linux).

**PC, to develop**: `python3` 3.9 or newer; `libSDL2` only for the windowed
UI; Pillow only to regenerate the font.

## Installing on the console

Turn on the console's Wi-Fi first (it is off by default) and note its IP
address (EmulationStation → Network settings).

### Automatic installation (recommended)

From the repository root, the folder that contains
`install-roms-dashboard.sh`:

```bash
./install-roms-dashboard.sh --dry-run   # prints what it would do
./install-roms-dashboard.sh             # installs and restarts EmulationStation
```

| Option | Effect |
|---|---|
| `--dry-run` | Print the plan and exit without touching the console. |
| `--no-restart` | Do not restart EmulationStation (the entry appears after the next restart). |
| `-h`, `--help` | Show usage. |

| Variable | Default | Meaning |
|---|---|---|
| `ANBERNIC_HOST` | `192.0.2.10` | Console IP address (example) |
| `ANBERNIC_USER` | `root` | SSH user |
| `ANBERNIC_PASS` | `example-only` | SSH password of the console (example value) |

The script logs in with the password without prompting, and it is safe to run
again: it overwrites the app, keeps `cache.json` and `settings.json` and
updates the menu entry in place.

What the installer does:

1. Checks that the console answers over SSH.
2. Copies `roms-dashboard/` to `/userdata/system/tools/roms-dashboard/`
   (excluding `__pycache__`, `*.pyc`, `cache.json`, `settings.json` and
   `tools/`) and marks `run.sh` and `main.py` executable.
3. Finds the EmulationStation system for `.sh` scripts in `es_systems.cfg`
   (prefers Tools, then Ports, then Emulators; falls back to
   `/userdata/roms/tools`).
4. Removes the old launcher in Ports, if any.
5. Writes the launcher `ROMs Dashboard.sh` and copies the screenshot to
   `images/roms-dashboard-v2.png` (a versioned name, so EmulationStation does
   not reuse a cached image).
6. Creates or updates the `<game>` entry in that system's `gamelist.xml`
   (name, description, image), replacing the file atomically.
7. Checks that the app imports on the console.
8. Restarts EmulationStation.

Then open **Tools** in EmulationStation and launch **ROMs Dashboard** with A.

The installer lives outside this repository. Its rsync excludes `settings.json`
as well as `cache.json`, so a reinstall keeps the saved settings (the manual
path below does the same).

### Manual installation

Use this when the installer cannot run (no `rsync`, only this folder
available). The commands are run on the PC; they ask for the console
password.

```bash
HOST=192.0.2.10                     # console IP (example)
SRC=/path/to/anbernic/roms-dashboard # this folder (contains main.py and assets/)
APP=/userdata/system/tools/roms-dashboard
TOOLS=/userdata/roms/tools           # the .sh scripts system (Tools)
```

**1. Copy the application**

```bash
ssh root@$HOST "mkdir -p '$APP'"
rsync -rt --whole-file --no-perms --no-owner --no-group \
  --exclude '__pycache__' --exclude '*.pyc' --exclude 'cache.json' \
  --exclude 'settings.json' --exclude 'tools' \
  "$SRC/" "root@$HOST:$APP/"
ssh root@$HOST "chmod +x '$APP/run.sh' '$APP/main.py'"
```

Without `rsync`: `scp -r "$SRC" "root@$HOST:/userdata/system/tools/"`, then
delete `__pycache__`, `tools` and `cache.json` inside the copied folder on
the console. A `settings.json` in the PC's folder is copied over the
console's one: move it away on the PC first to keep the console's settings.

**2. Create the launcher**

```bash
ssh root@$HOST 'sh -s' <<REMOTE
set -e
mkdir -p "$TOOLS/images"
cat > "$TOOLS/ROMs Dashboard.sh" <<'LAUNCHER'
#!/bin/bash
exec /userdata/system/tools/roms-dashboard/run.sh "\$@"
LAUNCHER
chmod +x "$TOOLS/ROMs Dashboard.sh"
REMOTE
```

**3. Copy the screenshot**

```bash
scp "$SRC/assets/roms-dashboard.png" "root@$HOST:$TOOLS/images/roms-dashboard-v2.png"
```

**4. Add the entry to the Tools gamelist**

```bash
ssh root@$HOST "python3 - '$TOOLS'" <<'PY'
import os, sys, xml.etree.ElementTree as ET

base = sys.argv[1]
gl = os.path.join(base, "gamelist.xml")
try:
    tree = ET.parse(gl)
    root = tree.getroot()
except (OSError, ET.ParseError):
    tree = ET.ElementTree(ET.Element("gameList"))
    root = tree.getroot()

game = None
for item in root.findall("game"):
    if (item.findtext("path") or "").strip() == "./ROMs Dashboard.sh":
        game = item
        break
if game is None:
    game = ET.SubElement(root, "game")

fields = [
    ("path", "./ROMs Dashboard.sh"),
    ("name", "ROMs Dashboard"),
    ("desc", "A read-only information dashboard for the console's ROM library. "
             "Shows ROM counts per system, storage used and free on /userdata, "
             "file types, and scraping coverage (images and descriptions) with "
             "charts, filters and gamepad navigation. Runs locally with Python "
             "and SDL2; it never modifies ROMs, gamelists or media."),
    ("image", "./images/roms-dashboard-v2.png"),
    ("releasedate", "20261215T000000"),
    ("developer", "Local"),
    ("publisher", "Local"),
    ("genre", "Utility"),
    ("players", "1"),
    ("lang", "en"),
]
for tag, value in fields:
    node = game.find(tag)
    if node is None:
        node = ET.SubElement(game, tag)
    node.text = value

tmp = gl + ".tmp"
ET.indent(tree, space="  ")
tree.write(tmp, encoding="utf-8", xml_declaration=True)
os.replace(tmp, gl)
print("ok")
PY
```

The script prints `ok`. It replaces the file atomically (temporary file +
rename). If the Tools system is not at
`/userdata/roms/tools`, set `TOOLS` to the `<path>` of the system whose
`<extension>` contains `sh` in `/usr/share/emulationstation/es_systems.cfg`.

**5. Check that the app imports and the scanner works**

```bash
ssh root@$HOST "cd '$APP' && python3 -c 'import roms_dashboard.cli, roms_dashboard.ui.sdl; print(\"OK\")' && python3 main.py --scan-only --no-cache | head -2"
```

It must print `OK`, then a `ROMs: … | Systems: … | …` line and a `Storage: …`
line.

**6. Restart EmulationStation**

```bash
ssh root@$HOST 'knulli-es-swissknife --restart >/dev/null 2>&1 || /etc/init.d/S31emulationstation restart'
```

### Uninstalling

The installation is self-contained: an app folder, a launcher, an image and
one `<game>` entry.

```bash
ssh root@$HOST 'sh -s' <<'REMOTE'
set -e
TOOLS=/userdata/roms/tools
rm -rf /userdata/system/tools/roms-dashboard
rm -f "$TOOLS/ROMs Dashboard.sh" "$TOOLS/images/roms-dashboard-v2.png" "$TOOLS/images/roms-dashboard.png"
python3 - "$TOOLS" <<'PY'
import os, sys, xml.etree.ElementTree as ET

gl = os.path.join(sys.argv[1], "gamelist.xml")
if os.path.isfile(gl):
    tree = ET.parse(gl)
    root = tree.getroot()
    for game in root.findall("game"):
        if (game.findtext("path") or "").strip() == "./ROMs Dashboard.sh":
            root.remove(game)
    tmp = gl + ".tmp"
    ET.indent(tree, space="  ")
    tree.write(tmp, encoding="utf-8", xml_declaration=True)
    os.replace(tmp, gl)
PY
knulli-es-swissknife --restart >/dev/null 2>&1 || /etc/init.d/S31emulationstation restart
REMOTE
```

The app folder also held `cache.json`, `settings.json` and, if you exported
it, `report.txt`; they are gone after the uninstall, so the next install
starts with the defaults.

## Using it

### On the console

Open **Tools** → **ROMs Dashboard** and press A. Inside the app, Start or
Select return to EmulationStation; A and B work in the Settings tab, the
seventh one. A headless check from a PC:

```bash
ssh root@192.0.2.10 'cd /userdata/system/tools/roms-dashboard && python3 main.py --scan-only'
```

### On a PC

```bash
cd roms-dashboard
python3 main.py --demo --windowed                    # UI with sample data
python3 main.py --demo --preview /tmp/roms-preview   # the 7 views as PPM, no SDL
python3 main.py --scan-only --root /path/roms --es-systems /path/es_systems.cfg --userdata /path/userdata
python3 main.py --scan-only --json --no-cache --root /path/roms --es-systems /path/es_systems.cfg --userdata /path/userdata
python3 main.py --scan-only --report /tmp/roms-report.txt --root /path/roms --es-systems /path/es_systems.cfg --userdata /path/userdata
```

`python3 -m roms_dashboard` is equivalent to `python3 main.py`.

### Command-line reference

| Option | Effect |
|---|---|
| `--demo` | Use the built-in sample snapshot (34 systems, all Health findings and full Profile metadata). No scan, no cache. |
| `--windowed` | 640×480 window instead of fullscreen. |
| `--root DIR` | ROMs directory (default `/userdata/roms`). |
| `--es-systems FILE` | Path to `es_systems.cfg` (default `/usr/share/emulationstation/es_systems.cfg`). |
| `--userdata DIR` | Partition used for the storage figures (default `/userdata`). |
| `--cache FILE` | Cache path (default `/userdata/system/tools/roms-dashboard/cache.json`, or `$ROM_DASHBOARD_CACHE`). |
| `--no-cache` | Neither read nor write the cache. |
| `--settings FILE` | Settings path (default `settings.json` next to the app, or `$ROM_DASHBOARD_SETTINGS`). |
| `--no-settings` | Neither read nor write the settings. |
| `--theme NAME` | Theme for this run only, never saved: `cyberpunk`, `matrix`, `amber_crt`, `synthwave`, `game_boy`, `knulli`. |
| `--lang CODE` | Language for this run only, never saved: `en`, `es`, `fr`, `it`, `de`. |
| `--scan-only` | Scan without UI and print a summary. Writes the cache unless `--no-cache` or `--demo`. |
| `--json` | With `--scan-only`, print the snapshot as JSON instead of the summary. |
| `--report FILE` | With `--scan-only` only (without it the option is rejected), write the text report, in English, to `FILE` and print `Report: FILE` (to stderr with `--json`, so stdout stays pure JSON). The file is written atomically. |
| `--preview DIR` | Render the seven views as `tab0.ppm` … `tab6.ppm` in `DIR` and exit (no SDL; uses demo data with `--demo`, otherwise a real scan without writing the cache). It uses the saved theme, language and header-chip visibility, unless `--theme` or `--lang` override them; the clock and battery chips appear only when Show clock / Show battery are enabled. |

The exit code is 0 on success, 1 when the SDL2 UI cannot be opened and 1
when `--report` cannot be written. Warnings are printed to stderr.

### Environment variables

| Variable | Effect |
|---|---|
| `ROM_DASHBOARD_CACHE` | Default cache path. |
| `ROM_DASHBOARD_SETTINGS` | Default settings path. |
| `ROM_DASHBOARD_INPUT_LOG` | Log every SDL event and the action it produced. |
| `ROM_DASHBOARD_NO_QUIT` | Ignore quit actions and disable the idle exit (for input diagnostics). |

## Tests

```bash
cd roms-dashboard
python3 -m unittest discover -s tests -t . -v
```

409 tests, standard library only, a few seconds. They cover the counting rules
(extensions, folders, exclusions, gamelist matching, ghosts, warnings,
duplicates, name lists and their caps, genres, years, play statistics, scan
progress and duration), the snapshot JSON and the atomic cache (schema
version 2 and the rejection of another version), totals, filters and sorting,
the change summary, the findings and the Profile aggregations, the text
report, the battery reading, the canvas primitives, number formatting in the
five languages, the glyphs of the embedded font, the settings model (version
3, idle exit, Show battery and Show clock) and its atomic write, the six
themes and their contrast, the 130 keys of the five catalogs, the navigation
state (seven tabs, sort, filter, paging), the eight settings rows, the
dropdown and the Export report confirmation modal (path shown, Cancel default,
arrows, A confirm, B cancel), the rendering of every view in every theme and
language (including empty and scanning states and the animation), the Health
and Profile views, the demo snapshot (all Health findings with sample names,
duplicates, an unconfigured folder and complete Profile metadata), the app
loop with a fake backend (progress, change summary, visible battery and clock,
idle exit, report export after confirmation), the command-line
options, the input mappings of every profile (including X, Y, L2 and R2) and
an SDL2 smoke test with the dummy video driver (skipped when `libSDL2` is not
installed).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `console does not respond at …` | Wi-Fi off, wrong IP or SSH unavailable | Turn on Wi-Fi, check the IP in EmulationStation → Network settings, set `ANBERNIC_HOST`. |
| `the app did not import correctly on the console` | Incomplete copy, or Python older than 3.9 | Run the installer again; check `python3 --version`. |
| The app exits at once with `could not open the SDL2 UI` | No display (started from an SSH shell) | Start it from EmulationStation; for a headless check use `--scan-only` or `--preview`. |
| Empty views on the first run | No cache yet | Wait for the scan (`SCANNING` → `SYNCED`). |
| `SCAN ERROR` in the status chip | `/userdata/roms` could not be read | Run `python3 main.py --scan-only --no-cache` over SSH and read the `WARNING:` lines. |
| A button does the wrong thing or nothing | The pad is seen through the other stream or with other ids | Set `ROM_DASHBOARD_INPUT_LOG`, press the buttons and check `input_source` and the `action=` lines. |
| The Tools entry shows the old screenshot | EmulationStation cached the image | Restart EmulationStation; the installer uses a versioned image name. |
| The entry does not appear in Tools | EmulationStation was not restarted, or the `.sh` system is elsewhere | Restart EmulationStation; check the path the installer logged as `menu location`. |
| A system shows «not configured» | The folder is not in `es_systems.cfg` | Expected for extra folders; it is still counted with heuristics. |
| Settings are not kept | The file cannot be written, or `--no-settings`, `--theme` or `--lang` were used | Look for `Could not save settings` in the Settings tab; run without `--no-settings`; note that `--theme` and `--lang` are never saved. |
| A language or theme does not change | The value was not changed in the Settings tab, or the tab was not left | In the seventh tab move to the row, press A, choose with up/down, press A to confirm and leave the tab with B: the file is written when the tab is left and when the app exits. |
| The app exits by itself after a few minutes | Idle exit is on (5 min by default) | Change Idle exit in the Settings tab (Never, 1, 5, 10 or 30 min). It is off in `--demo` and with `ROM_DASHBOARD_NO_QUIT=1`, and a running scan postpones it. |
| No battery or clock chip in the header | Show battery / Show clock are off (both are off by default); for the battery, there may be no entry whose name contains `bat` under `/sys/class/power_supply` or its `capacity` cannot be read as a number | Enable Show battery or Show clock in Settings. Without a battery the battery chip stays hidden even when enabled. |

## Project structure

```
roms-dashboard/
├── README.md                    this file
├── AGENTS.md                    install runbook for AI agents
├── main.py                      entry point used by the EmulationStation launcher
├── run.sh                       wrapper that sets the directory and runs python3
├── assets/roms-dashboard.png    screenshot shown in the Tools menu
├── docs/screenshots/            renders of the views shown in this README
├── roms_dashboard/
│   ├── __main__.py              python3 -m roms_dashboard
│   ├── model.py                 Snapshot / SystemStats / PlayedGame, JSON, atomic cache
│   ├── atomic.py                shared atomic write for the cache, the settings and the report
│   ├── scanner.py               reads /userdata/roms, gamelists, es_systems.cfg, statvfs
│   ├── aggregate.py             totals, filters, sorting, extensions, change summary, findings, profile
│   ├── demo.py                  sample snapshot for --demo and previews
│   ├── settings.py              Settings model, load and atomic save
│   ├── power.py                 battery level and charging state from /sys/class/power_supply
│   ├── report.py                plain-text report of a snapshot
│   ├── cli.py                   argparse and execution modes
│   ├── app.py                   app loop, background scan thread, battery, clock, idle exit, report export
│   └── ui/
│       ├── canvas.py            RGB canvas and primitives (rect, text, donut, triangle)
│       ├── font.py              bitmap font loader
│       ├── font_data.py         embedded font data (generated by tools/gen_font.py)
│       ├── format.py            number, size and percentage formatting per language
│       ├── theme.py             the six color palettes
│       ├── i18n.py              catalog loading and lookup
│       ├── locales/             one module per language (en, es, fr, it, de)
│       ├── views.py             the seven views drawn on the canvas (header chips, tabs, footer)
│       ├── health_view.py       the Health tab
│       ├── profile_view.py      the Profile tab
│       ├── settings_view.py     the settings window
│       ├── state.py             navigation, filters, settings and animation clock (no SDL)
│       ├── input_map.py         keyboard / gamepad → actions (no SDL)
│       └── sdl.py               SDL2 backend through ctypes
├── tests/                       unittest, no external dependencies
└── tools/gen_font.py            regenerates the font (Pillow needed on PC only)
```

The installer `install-roms-dashboard.sh` and its helper `roms-lib.sh` live in
the repository root, next to this folder.

## Install guide for AI agents

[AGENTS.md](AGENTS.md) is a runbook written for AI agents: preflight checks,
the choice between the installer and the manual path, exact commands,
verification criteria, rollback and the rules the agent must respect (the ROM
library is read-only). To hand the job to an agent, say something like:

> Read `roms-dashboard/AGENTS.md` and install the ROM dashboard on my console
> at `<IP>`. Stop and ask me before anything that is not covered there.

## Validation notes

Validated on a real RG40XX-H with KNULLI:

- Scan time of about 13 s for roughly 15,000 ROMs, and creation of the cache.
- Fullscreen rendering with SDL2 on the Mali GPU. `assets/roms-dashboard.png`
  is now the rendered Overview preview in the Cyberpunk theme, matching the
  current interface (earlier it was a framebuffer capture of an older build).
- The Tools menu entry, its screenshot and its gamelist description.
- Input from the Tools entry with the event log enabled: every button, the
  D-pad (including rapid taps) and the left stick produce exactly one action
  per press.
- The button ids were cross-checked against three independent sources:
  `/usr/share/emulationstation/es_input.cfg` on the console, the KNULLI wiki
  (Play → Basic Inputs) and the event log of a press of each button.

The three phases added since (scan progress, change summary, X/Y and L2/R2
and the Health tab; per-ROM data, the Profile tab and the text report;
battery and clock chips and the idle exit) and the Settings rework (Show
battery and Show clock, dropdowns changed with A, export confirmation modal)
were verified on a PC only: 409 unit tests and headless previews. Nothing of
them has been run on the console yet.

Not yet validated on the console (pending):

- The settings window: the seventh tab, the eight rows, the dropdowns and the
  Export report confirmation modal (path shown, arrows to choose, A to
  confirm, B to cancel, Cancel by default), Show battery / Show clock off by
  default, and saving when the tab is left and when the app exits.
- D-pad left / right and the left stick leaving Settings to the neighbouring
  views, while L1 / R1 keep switching views.
- The six themes and the five languages, including the text that does not
  fit.
- The A and B bindings of the Settings tab, with `ROM_DASHBOARD_INPUT_LOG`
  enabled.
- The X (sort), Y (filter) and L2 / R2 (page) actions, and the trigger axes
  of the GameController and generic profiles. The ids of X, Y, L2 and R2 come
  from `es_input.cfg`; nothing bound to them has been checked on the device.
- The Health and Profile tabs, on a real library.
- The text report, from the Settings tab and with `--scan-only --report`.
- The battery and clock chips of the header when Show battery / Show clock
  are enabled.
- The idle exit.
- The scan progress and the change summary on a real scan.

## Credits

The embedded bitmap font was generated from DejaVu Sans Mono (Bitstream Vera
/ DejaVu license, permissive) with `tools/gen_font.py` and is stored
compressed in `roms_dashboard/ui/font_data.py`. No third-party Python
packages are used at runtime.
