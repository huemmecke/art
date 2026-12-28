#!/usr/bin/env python3
"""Tests für Video-Matching-Entscheidungen (ohne OpenCV)."""

from __future__ import annotations

import unittest

from match_video_stills import artwork_stills, decide_match, is_image_work, is_video_package


class DecideMatchTests(unittest.TestCase):
    def test_majority(self) -> None:
        hits = [("MH-A", 0.91), ("MH-A", 0.88), ("MH-A", 0.80), ("MH-B", 0.72)]
        wid, score, reason = decide_match(hits, min_score=0.70)
        self.assertEqual(wid, "MH-A")
        self.assertGreaterEqual(score, 0.90)
        self.assertEqual(reason, "match")

    def test_two_groups_rejected(self) -> None:
        hits = [("MH-A", 0.91), ("MH-A", 0.88), ("MH-B", 0.90), ("MH-B", 0.87)]
        wid, _score, reason = decide_match(hits, min_score=0.70)
        self.assertIsNone(wid)
        self.assertEqual(reason, "zwei_gruppen")

    def test_no_hit(self) -> None:
        hits = [(None, 0.2), (None, 0.1), (None, 0.0), (None, 0.3)]
        wid, score, reason = decide_match(hits, min_score=0.70)
        self.assertIsNone(wid)
        self.assertEqual(reason, "kein_treffer")
        self.assertAlmostEqual(score, 0.3)


class WorkKindTests(unittest.TestCase):
    def test_image_vs_video_package(self) -> None:
        image = {
            "work_id": "MH-IMG",
            "members": {
                "stills": [{"asset_id": "MH-IMG", "path": "work/ready/MH-IMG.jpg", "role": "frontal"}],
                "videos": [],
            },
        }
        video = {
            "work_id": "MH-VID",
            "members": {
                "stills": [
                    {
                        "asset_id": "MH-VID__kf1",
                        "path": "work/ready/MH-VID__kf1.jpg",
                        "role": "keyframe",
                    }
                ],
                "videos": [{"asset_id": "MH-VID", "path": "work/ready/MH-VID.mp4", "role": "video"}],
            },
        }
        self.assertTrue(is_image_work(image))
        self.assertFalse(is_video_package(image))
        self.assertFalse(is_image_work(video))
        self.assertTrue(is_video_package(video))
        self.assertEqual(artwork_stills(video), [])


if __name__ == "__main__":
    unittest.main()
