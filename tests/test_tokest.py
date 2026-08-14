"""unittest coverage for the token estimate reporter."""

import json
import tempfile
import unittest
from pathlib import Path

from tokest import cli, heuristics, report


class HeuristicTest(unittest.TestCase):
    def test_registry_has_default_model(self):
        self.assertIn("heuristic-v1", heuristics.names())

    def test_unknown_model_raises(self):
        with self.assertRaises(KeyError):
            heuristics.get("missing-model")

    def test_empty_text_is_zero(self):
        for name in heuristics.names():
            self.assertEqual(heuristics.get(name).count(""), 0)

    def test_chars4_scales_with_length(self):
        self.assertEqual(heuristics.get("chars4").count("a" * 40), 10)

    def test_word_piece_counts_punctuation(self):
        self.assertGreaterEqual(heuristics.get("words").count("alpha, beta."), 4)


class ReportTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "a.py").write_text("print('alpha')\n", encoding="utf-8")
        (self.root / "notes.md").write_text("# title\n\nbody text\n", encoding="utf-8")
        (self.root / "blob.bin").write_bytes(b"\x00\x01\x02")
        self.addCleanup(self._tmp.cleanup)

    def test_only_text_files_are_scanned(self):
        names = [path.name for path in report.iter_text_files(self.root)]
        self.assertEqual(names, ["a.py", "notes.md"])

    def test_report_totals_match_rows(self):
        rep = report.build_report(self.root, "heuristic-v1")
        self.assertEqual(rep.total_tokens, sum(item.tokens for item in rep.files))

    def test_ranked_is_descending(self):
        ranked = report.build_report(self.root, "chars4").ranked(5)
        self.assertEqual(ranked, sorted(ranked, key=lambda i: (-i.tokens, i.path)))

    def test_cache_reuses_tokens(self):
        cache_path = self.root / "cache.sqlite"
        first = report.build_report(self.root, "chars4", cache_path=cache_path)
        second = report.build_report(self.root, "chars4", cache_path=cache_path)
        self.assertEqual(first.total_tokens, second.total_tokens)
        self.assertTrue(cache_path.exists())

    def test_json_payload_shape(self):
        payload = json.loads(json.dumps(report.build_report(self.root, "words").to_dict()))
        self.assertEqual(payload["model"], "words")
        self.assertIn("total_tokens", payload)


class CliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "main.py").write_text("x = 1\n" * 5, encoding="utf-8")
        self.addCleanup(self._tmp.cleanup)

    def test_json_mode_returns_zero(self):
        self.assertEqual(cli.main([str(self.root), "--json"]), 0)

    def test_missing_directory_exits_two(self):
        self.assertEqual(cli.main([str(self.root / "nope")]), 2)

    def test_unknown_model_exits_two(self):
        self.assertEqual(cli.main([str(self.root), "--model", "nope"]), 2)

    def test_list_models_returns_zero(self):
        self.assertEqual(cli.main(["--list-models"]), 0)
