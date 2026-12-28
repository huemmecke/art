#!/usr/bin/env python3
"""Tests: Werkfotos als WebP, Video-Stills auslassen."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from export_image_webp import is_video_still, list_artwork_images


class FilterTests(unittest.TestCase):
    def test_skips_keyframes(self) -> None:
        self.assertTrue(is_video_still(Path("MH-ABCD__kf1.jpg")))
        self.assertFalse(is_video_still(Path("MH-ABCD.jpg")))
        self.assertFalse(is_video_still(Path("MH-ABCD__v1.jpg")))

    def test_list_excludes_stills_and_videos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ready = Path(tmp)
            (ready / "MH-IMG.jpg").write_bytes(b"x")
            (ready / "MH-IMG__v1.jpg").write_bytes(b"x")
            (ready / "MH-VID__kf1.jpg").write_bytes(b"x")
            (ready / "MH-VID.mp4").write_bytes(b"x")
            names = [p.name for p in list_artwork_images(ready)]
            self.assertEqual(names, ["MH-IMG.jpg", "MH-IMG__v1.jpg"])


class ExportRunTests(unittest.TestCase):
    def test_writes_webp_only_for_artwork(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ready = root / "work" / "ready"
            ready.mkdir(parents=True)
            img = Image.new("RGB", (80, 60), (180, 40, 40))
            img.save(ready / "MH-IMG.jpg", quality=90)
            img.save(ready / "MH-VID__kf1.jpg", quality=90)
            (ready / "MH-VID.mp4").write_bytes(b"not-a-video")
            env = os.environ.copy()
            env["CATALOG_DATA_ROOT"] = str(root)
            proc = subprocess.run(
                ["python3", str(Path(__file__).with_name("export_image_webp.py"))],
                cwd=str(Path(__file__).resolve().parent),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            web = root / "derivatives" / "web"
            self.assertTrue((web / "MH-IMG.webp").is_file())
            self.assertFalse((web / "MH-VID__kf1.webp").exists())
            self.assertTrue((ready / "MH-IMG.jpg").is_file())

            stale = web / "MH-GONE.webp"
            stale.write_bytes(b"old")
            nested = ready / "parked"
            nested.mkdir()
            img.save(nested / "MH-NESTED.jpg", quality=90)
            proc2 = subprocess.run(
                ["python3", str(Path(__file__).with_name("export_image_webp.py"))],
                cwd=str(Path(__file__).resolve().parent),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr + proc2.stdout)
            self.assertFalse(stale.exists())
            self.assertFalse((web / "MH-NESTED.webp").exists())


if __name__ == "__main__":
    unittest.main()
