# SPDX-License-Identifier: MIT
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import drift_key  # noqa: E402

A = {"kind": "image", "id": "a@sha256:1", "role": "engine", "hosts": ["x"]}
B = {"kind": "os", "id": "2", "role": "guest OS", "hosts": ["y"]}


class DriftKey(unittest.TestCase):
    def key(self, unaudited, code="1", integrity=()):
        with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
            json.dump({"unaudited": unaudited, "integrity": list(integrity), "broken": []}, f)
            f.flush()
            return drift_key.key(f.name, code)

    def test_order_and_hosts_do_not_change_it(self):
        self.assertEqual(self.key([A, B]), self.key([B, dict(A, hosts=["x", "z"])]))

    def test_a_new_or_closed_gap_changes_it(self):
        self.assertNotEqual(self.key([A]), self.key([A, B]))
        self.assertNotEqual(self.key([A]), self.key([A], integrity=["broken log"]))

    def test_inconclusive_differs_from_drift(self):
        self.assertNotEqual(self.key([A], "1"), self.key([A], "2"))
        self.assertNotEqual(self.key([], "2"), drift_key.key("/nonexistent", "2"))


if __name__ == "__main__":
    unittest.main()
