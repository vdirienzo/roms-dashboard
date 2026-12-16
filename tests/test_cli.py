import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from roms_dashboard import cli
from roms_dashboard.model import load_snapshot


class CliTests(unittest.TestCase):
    def make_tree(self, td):
        root = Path(td) / "userdata"
        roms = root / "roms"
        (roms / "snes").mkdir(parents=True)
        (roms / "snes" / "Mario.sfc").write_bytes(b"x" * 50)
        (roms / "snes" / "gamelist.xml").write_text(
            "<gameList><game><path>./Mario.sfc</path><image>./a.png</image>"
            "<desc>Plumber</desc></game></gameList>",
            encoding="utf-8",
        )
        es_cfg = Path(td) / "es.cfg"
        es_cfg.write_text(
            "<systemList><system><name>snes</name><fullname>Super Nintendo</fullname>"
            "<extension>.sfc .smc</extension></system></systemList>",
            encoding="utf-8",
        )
        return root, roms, es_cfg

    def test_scan_only_json_writes_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            cache = os.path.join(td, "cache.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--json",
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--cache",
                        cache,
                    ]
                )
            self.assertEqual(rc, 0)
            data = json.loads(out.getvalue())
            self.assertEqual(data["systems"][0]["name"], "snes")
            self.assertEqual(data["systems"][0]["games"], 1)
            saved = load_snapshot(cache)
            self.assertIsNotNone(saved)
            self.assertEqual(saved.systems[0].display_name, "Super Nintendo")

    def test_scan_only_human_and_no_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root, roms, es_cfg = self.make_tree(td)
            cache = os.path.join(td, "cache.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(
                    [
                        "--scan-only",
                        "--no-cache",
                        "--root",
                        str(roms),
                        "--es-systems",
                        str(es_cfg),
                        "--userdata",
                        str(root),
                        "--cache",
                        cache,
                    ]
                )
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertIn("ROMs: 1", text)
            self.assertIn("Systems: 1", text)
            self.assertIn("Super Nintendo", text)
            self.assertFalse(os.path.exists(cache))

    def test_demo_preview_writes_four_views(self):
        with tempfile.TemporaryDirectory() as td:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["--demo", "--preview", td])
            self.assertEqual(rc, 0)
            for tab in range(4):
                path = os.path.join(td, f"tab{tab}.ppm")
                self.assertTrue(os.path.isfile(path))
                self.assertGreater(os.path.getsize(path), 1000)
            self.assertIn("tab0.ppm", out.getvalue())


if __name__ == "__main__":
    unittest.main()
