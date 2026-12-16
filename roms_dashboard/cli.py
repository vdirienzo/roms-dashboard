"""Command line entry point: console UI, headless scan and previews."""

from __future__ import annotations

import argparse
import os
import sys
import time

from . import aggregate, power, scanner
from .app import DashboardApp, ScanWorker, default_cache_path
from .demo import build_demo_snapshot
from .model import Snapshot, load_snapshot, save_snapshot
from .report import write_report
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="roms-dashboard",
        description="ROM dashboard for the Anbernic RG40XX-H (KNULLI/Batocera).",
    )
    parser.add_argument("--demo", action="store_true", help="use demo data without scanning")
    parser.add_argument("--windowed", action="store_true", help="640x480 window instead of fullscreen")
    parser.add_argument("--root", default=scanner.DEFAULT_ROMS_ROOT, help="ROMs directory")
    parser.add_argument(
        "--es-systems",
        default=scanner.DEFAULT_ES_SYSTEMS,
        help="path to es_systems.cfg",
    )
    parser.add_argument("--userdata", default=scanner.DEFAULT_USERDATA, help="/userdata partition")
    parser.add_argument("--cache", default=default_cache_path(), help="JSON cache path")
    parser.add_argument("--no-cache", action="store_true", help="do not read or write cache")
    parser.add_argument(
        "--scan-only",
        action="store_true",
        help="scan without UI and print the summary (writes cache unless --no-cache)",
    )
    parser.add_argument("--json", action="store_true", help="with --scan-only, print the snapshot as JSON")
    parser.add_argument(
        "--report",
        metavar="FILE",
        help="with --scan-only, write the text report to FILE",
    )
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
        help="render every view as PPM files into DIR and exit (no SDL)",
    )
    return parser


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
    sync_enabled: bool,
) -> None:
    os.makedirs(directory, exist_ok=True)
    for tab in range(len(TABS)):
        state = DashboardState(
            snapshot,
            settings=settings,
            overrides=overrides,
            sync_enabled=sync_enabled,
        )
        state.set_tab(tab)
        # The preview shows what the console shows: sample the clock and the
        # battery only when their chips are enabled (no battery chip on a
        # machine without a battery).
        if state.settings.show_clock:
            state.clock = time.strftime("%H:%M")
        if state.settings.show_battery:
            state.battery = power.read_battery()
        canvas = Canvas(views.WIDTH, views.HEIGHT, state.theme.bg)
        views.render_dashboard(canvas, state)
        path = os.path.join(directory, f"tab{tab}.ppm")
        canvas.save_ppm(path)
        print(path)


def _print_summary(snapshot: Snapshot) -> None:
    t = aggregate.totals(snapshot)
    print(
        f"ROMs: {format_int(t.games)} | Systems: {format_int(t.systems)} | "
        f"Size: {format_size(t.size_bytes)} | Images: {format_pct(t.coverage_image_pct)} | "
        f"Descriptions: {format_pct(t.coverage_desc_pct)}"
    )
    print(
        f"Storage: {format_size(t.storage_used)} used / "
        f"{format_size(t.storage_total)} ({format_pct(t.storage_used_pct)}), "
        f"free {format_size(t.storage_free)}"
    )
    for system in snapshot.systems:
        print(
            f"  {system.name:<16} {system.display_name:<30} "
            f"{format_int(system.games):>6} ROMs  {format_size(system.size_bytes):>10}  "
            f"img {format_pct(system.image_pct):>4}  desc {format_pct(system.desc_pct):>4}"
        )
    for warning in snapshot.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.report and not args.scan_only:
        parser.error("--report requires --scan-only")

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
            _render_preview(
                snapshot,
                args.preview,
                loaded,
                overrides,
                sync_enabled=not args.demo,
            )
            return 0
        if not args.demo and not args.no_cache:
            try:
                save_snapshot(args.cache, snapshot)
            except (OSError, ValueError) as exc:
                print(f"WARNING: could not save cache: {exc}", file=sys.stderr)
        if args.json:
            print(snapshot.to_json())
        else:
            _print_summary(snapshot)
        if args.report:
            try:
                write_report(args.report, snapshot)
            except (OSError, ValueError) as exc:
                print(f"ERROR: could not write the report: {exc}", file=sys.stderr)
                return 1
            # With --json stdout must stay pure JSON.
            print(f"Report: {args.report}", file=sys.stderr if args.json else sys.stdout)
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
        idle_exit=not args.demo,
    )
    try:
        app.run()
    finally:
        backend.close()
    return 0
