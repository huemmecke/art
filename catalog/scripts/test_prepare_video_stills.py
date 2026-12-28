#!/usr/bin/env python3
"""Tests für Video-Stills-Vorbereitung (Rename + 4 Frames)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from prepare_video_stills import (
    collect_used_ids,
    sample_stamps,
    still_names,
    unique_id,
)


def _have_ffmpeg() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


class StampTests(unittest.TestCase):
    def test_four_stamps(self) -> None:
        stamps = sample_stamps(10.0)
        self.assertEqual(len(stamps), 4)
        self.assertEqual(stamps, sorted(stamps))
        self.assertLess(stamps[-1], 10.0)

    def test_short_clip(self) -> None:
        stamps = sample_stamps(0.2)
        self.assertEqual(len(stamps), 4)
        self.assertTrue(all(0.0 <= t <= 0.2 for t in stamps))


class IdTests(unittest.TestCase):
    def test_still_names(self) -> None:
        self.assertEqual(
            still_names("MH-ABCD1234"),
            [
                "MH-ABCD1234__kf1.jpg",
                "MH-ABCD1234__kf2.jpg",
                "MH-ABCD1234__kf3.jpg",
                "MH-ABCD1234__kf4.jpg",
            ],
        )

    def test_collision_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "clip.bin"
            p.write_bytes(b"same-bytes")
            used: set[str] = set()
            first = unique_id(p, used)
            second = unique_id(p, used)
            self.assertTrue(first.startswith("MH-"))
            self.assertNotEqual(first, second)
            self.assertTrue(second.startswith(first))

    def test_used_ids_from_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ready = Path(tmp)
            (ready / "MH-IMAGE001.jpg").write_bytes(b"x")
            (ready / "MH-VIDEO001.mp4").write_bytes(b"y")
            (ready / "MH-VIDEO001__kf1.jpg").write_bytes(b"z")
            used = collect_used_ids({"works": [{"work_id": "MH-IMAGE001"}]}, ready)
            self.assertIn("MH-IMAGE001", used)
            self.assertIn("MH-VIDEO001", used)


@unittest.skipUnless(_have_ffmpeg(), "ffmpeg fehlt")
class PrepareRunTests(unittest.TestCase):
    def test_keeps_image_group_and_names_package(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inbox" / "videos").mkdir(parents=True)
            ready = root / "work" / "ready"
            ready.mkdir(parents=True)
            image = ready / "MH-IMAGE001.jpg"
            image.write_bytes(b"fake-jpeg")
            catalog = {
                "schema": "huemmecke.catalog/v0",
                "works": [
                    {
                        "work_id": "MH-IMAGE001",
                        "members": {
                            "stills": [
                                {
                                    "asset_id": "MH-IMAGE001",
                                    "path": "work/ready/MH-IMAGE001.jpg",
                                    "legacy_name": "IMG_0001.jpg",
                                    "role": "frontal",
                                }
                            ],
                            "framed": [],
                            "videos": [],
                        },
                    }
                ],
            }
            (root / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            video = root / "inbox" / "videos" / "IMG_0286.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc=size=1080x1080:rate=10:duration=2",
                    "-vf",
                    "setsar=9/16",
                    "-pix_fmt",
                    "yuv420p",
                    str(video),
                ],
                check=True,
            )
            env = os.environ.copy()
            env["CATALOG_DATA_ROOT"] = str(root)
            proc = subprocess.run(
                ["python3", str(Path(__file__).with_name("prepare_video_stills.py"))],
                cwd=str(Path(__file__).resolve().parent),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertTrue(image.is_file(), "Bildgruppe darf nicht verschwinden")
            videos = list(ready.glob("MH-*.mp4"))
            self.assertEqual(len(videos), 1)
            wid = videos[0].stem
            self.assertTrue(wid.startswith("MH-"))
            for name in still_names(wid):
                still = ready / name
                self.assertTrue(still.is_file(), name)
                self.assertGreater(still.stat().st_size, 0)
                with Image.open(still) as im:
                    w, h = im.size
                self.assertNotEqual(w, h, name)
                self.assertAlmostEqual(w / h, 9 / 16, places=2)
            updated = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
            ids = {w["work_id"] for w in updated["works"]}
            self.assertIn("MH-IMAGE001", ids)
            self.assertIn(wid, ids)
            manifest = json.loads((root / "reports" / "video-stills.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["count"], 1)
            self.assertTrue(manifest["videos"][0]["complete"])

            # Zweiter Lauf darf nichts doppelt anlegen
            proc2 = subprocess.run(
                ["python3", str(Path(__file__).with_name("prepare_video_stills.py"))],
                cwd=str(Path(__file__).resolve().parent),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr + proc2.stdout)
            self.assertEqual(len(list(ready.glob("MH-*.mp4"))), 1)
            updated2 = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
            video_works = [
                w
                for w in updated2["works"]
                if (w.get("members") or {}).get("videos")
            ]
            self.assertEqual(len(video_works), 1)


if __name__ == "__main__":
    unittest.main()
