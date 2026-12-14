#!/usr/bin/env python3
"""Unit tests for TEMP→Auto-ID recovery mapping."""

from __future__ import annotations

import unittest

from recover_temp_auto_ids import recover_id, recover_stem


class RecoverMappingTests(unittest.TestCase):
    def test_work_id(self) -> None:
        self.assertEqual(recover_id("MH-TEMP-mh-2023-vfk1p6ga"), "MH-2023-VFK1P6GA")
        self.assertEqual(recover_id("MH-TEMP-mh-xxxx-abcdef12"), "MH-XXXX-ABCDEF12")
        self.assertIsNone(recover_id("MH-TEMP-hase-wool"))
        self.assertIsNone(recover_id("MH-2023-VFK1P6GA"))
        self.assertIsNone(recover_id("MH-TEMP-mh-2023-vfk1p6ga__v1"))

    def test_stem_with_suffix(self) -> None:
        self.assertEqual(
            recover_stem("MH-TEMP-mh-2023-vfk1p6ga__v1"),
            "MH-2023-VFK1P6GA__v1",
        )
        self.assertEqual(
            recover_stem("MH-TEMP-mh-2023-vfk1p6ga__video1"),
            "MH-2023-VFK1P6GA__video1",
        )
        self.assertEqual(
            recover_stem("MH-TEMP-mh-2023-vfk1p6ga__frontal"),
            "MH-2023-VFK1P6GA__frontal",
        )


if __name__ == "__main__":
    unittest.main()
