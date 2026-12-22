#!/usr/bin/env python3
"""Smoke-Tests für video_link (ohne OpenCV, wenn nur Stem-Match)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from video_link import cam_stem_key, link_videos_to_clusters, sample_times


class CamStemTests(unittest.TestCase):
    def test_live_photo_pair(self) -> None:
        self.assertEqual(cam_stem_key("IMG_0614.jpg"), "img_0614")
        self.assertEqual(cam_stem_key("IMG_0614.mp4"), "img_0614")
        self.assertEqual(cam_stem_key("IMG_0614 (2).jpg"), "img_0614")
        self.assertEqual(cam_stem_key("IMG_0614__v1.jpg"), "img_0614")

    def test_unrelated(self) -> None:
        self.assertIsNone(cam_stem_key("city-of-mind_loop.mp4"))
        self.assertIsNone(cam_stem_key("A2021_neuland_#01.jpg"))


class SampleTimesTests(unittest.TestCase):
    def test_short(self) -> None:
        times = sample_times(2.0, every_sec=5, max_frames=4)
        self.assertGreaterEqual(len(times), 1)
        self.assertEqual(times[0], 0.0)

    def test_caps(self) -> None:
        times = sample_times(120.0, every_sec=5, max_frames=4)
        self.assertLessEqual(len(times), 4)
        self.assertEqual(times[0], 0.0)
        self.assertGreater(times[-1], 50.0)


class FilenameLinkTests(unittest.TestCase):
    def test_links_live_photo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            still = root / "IMG_2610.jpg"
            video = root / "IMG_2610.mp4"
            other = root / "IMG_9999.jpg"
            still.write_bytes(b"fake")
            video.write_bytes(b"fake")
            other.write_bytes(b"fake")
            clusters = [[still], [other]]
            links = link_videos_to_clusters(
                [video],
                clusters,
                prefer_filename=True,
                do_visual=False,
            )
            self.assertIn(video, links)
            self.assertEqual(links[video][0], 0)
            self.assertEqual(links[video][1], "filename_stem")


if __name__ == "__main__":
    unittest.main()
