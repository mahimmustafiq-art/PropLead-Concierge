"""Offline unit checks for response parsing and runner edge cases."""
import io
import json
import contextlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import proplead_tests as runner  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
import check_docs  # noqa: E402
import validate_artifacts  # noqa: E402


class ResponseTests(unittest.TestCase):
    def test_valid_json_body_is_decoded(self):
        self.assertEqual(runner.parse_response('{"status":"rejected"}'), {"status": "rejected"})

    def test_malformed_body_is_safely_truncated(self):
        result = runner.parse_response("x" * 200)
        self.assertEqual(result, {"raw": "x" * 150})

    def test_http_error_body_and_status_are_returned(self):
        error = HTTPError("https://offline.invalid", 422, "Unprocessable", {}, io.BytesIO(b'{"code":422}'))
        with patch.object(runner, "URL", "https://offline.invalid"), patch.object(runner.urllib.request, "urlopen", side_effect=error):
            status, body, elapsed = runner.post({"sample": True}, token="test-token")
        self.assertEqual(status, 422)
        self.assertEqual(body, {"code": 422})
        self.assertGreaterEqual(elapsed, 0)

    def test_network_exception_is_returned_without_network_access(self):
        with patch.object(runner, "URL", "https://offline.invalid"), patch.object(runner.urllib.request, "urlopen", side_effect=OSError("offline")):
            status, body, elapsed = runner.post({"sample": True}, token="test-token")
        self.assertEqual(status, 0)
        self.assertEqual(body, {"raw": "offline"})
        self.assertGreaterEqual(elapsed, 0)


class DatasetAndOutputTests(unittest.TestCase):
    @staticmethod
    def _valid_lead(test_id="L1"):
        return {"test_id": test_id, "expected_category": "HOT", "why": "fixture", "payload": {"name": "A", "message": "B", "email": "a@example.com"}}

    def _assert_labeled_dataset_rejected_without_requests(self, leads):
        with tempfile.TemporaryDirectory() as temp_dir:
            dataset_path = Path(temp_dir) / "labeled_leads_london.json"
            dataset_path.write_text(json.dumps({"leads": leads}), encoding="utf-8")
            fake_runner_path = Path(temp_dir) / "proplead_tests.py"
            with patch.object(runner, "__file__", str(fake_runner_path)), \
                 patch.object(runner, "post") as post, \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    runner.labeled()
            post.assert_not_called()

    def test_empty_labeled_dataset_has_defined_zero_agreement(self):
        self.assertEqual(runner.agreement_percent(0, 0), 0)
        with self.assertRaisesRegex(ValueError, "at least one lead"):
            runner.require_labeled_leads([])

    def test_malformed_labeled_dataset_is_rejected(self):
        with self.assertRaises(ValueError):
            runner.require_labeled_leads(None)

    def test_malformed_later_row_is_rejected_before_any_run(self):
        valid = self._valid_lead()
        malformed = {"test_id": "L2", "expected_category": "COLD", "payload": {"name": "A", "message": " "}}
        with self.assertRaisesRegex(ValueError, "non-empty message"):
            runner.require_labeled_leads([valid, malformed])

    def test_labeled_entry_rejects_all_invalid_datasets_without_requests(self):
        valid = self._valid_lead()
        duplicate = self._valid_lead("L1")
        missing_id = self._valid_lead()
        del missing_id["test_id"]
        wrong_payload = self._valid_lead()
        wrong_payload["payload"] = ["not", "an", "object"]
        no_contact = self._valid_lead()
        del no_contact["payload"]["email"]
        cases = [
            ("empty", []),
            ("unhashable list category", [{**valid, "expected_category": []}]),
            ("unhashable dictionary category", [{**valid, "expected_category": {"value": "HOT"}}]),
            ("null category", [{**valid, "expected_category": None}]),
            ("invalid string category", [{**valid, "expected_category": "URGENT"}]),
            ("duplicate ID", [valid, duplicate]),
            ("missing ID", [missing_id]),
            ("wrong payload type", [wrong_payload]),
            ("missing contact", [no_contact]),
        ]
        for label, leads in cases:
            with self.subTest(label=label):
                self._assert_labeled_dataset_rejected_without_requests(leads)

    def test_valid_nonempty_labeled_data_is_accepted_and_labeled_run_is_mocked(self):
        with open(ROOT / "labeled_leads_london.json", encoding="utf-8") as stream:
            leads = json.load(stream)["leads"]
        self.assertIs(runner.require_labeled_leads(leads), leads)
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "results.csv"
            with patch.object(runner, "post", return_value=(200, {"category": "HOT"}, 1)) as post, \
                 patch.object(runner.time, "sleep"), \
                 patch.object(runner, "unique_result_path", return_value=str(output)), \
                 contextlib.redirect_stdout(io.StringIO()):
                runner.labeled()
            self.assertEqual(post.call_count, len(leads))
            self.assertTrue(output.is_file())

    def test_agreement_matches_integer_percentage_contract(self):
        self.assertEqual(runner.agreement_percent(17, 20), 85)

    def test_acceptance_target_uses_85_percent_threshold(self):
        self.assertTrue(runner.meets_accuracy_target(17, 20))
        self.assertFalse(runner.meets_accuracy_target(16, 20))
        self.assertFalse(runner.meets_accuracy_target(0, 0))

    def test_save_refuses_to_overwrite_existing_evidence(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "historical.csv"
            path.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.save(str(path), [["new"]])
            self.assertEqual(path.read_text(encoding="utf-8"), "preserve")

    def test_same_second_result_names_are_distinct(self):
        with patch.object(runner.time, "strftime", return_value="20261209-120000"), \
             patch.object(runner.uuid, "uuid4", side_effect=[type("UUID", (), {"hex": "a"})(), type("UUID", (), {"hex": "b"})()]):
            first = runner.unique_result_path("results_labeled")
            second = runner.unique_result_path("results_labeled")
        self.assertNotEqual(first, second)

    def test_save_retries_exclusive_filename_collision(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            occupied = Path(temp_dir) / "results_20261209-120000_a.csv"
            occupied.write_text("historical", encoding="utf-8")
            candidates = iter([str(occupied), str(Path(temp_dir) / "results_20261209-120000_b.csv")])
            with patch.object(runner, "unique_result_path", side_effect=lambda prefix: next(candidates)), contextlib.redirect_stdout(io.StringIO()):
                saved = runner.save_unique("results", [["header"], ["row"]])
            self.assertTrue(Path(saved).is_file())
            self.assertEqual(occupied.read_text(encoding="utf-8"), "historical")

    def test_csv_save_failure_is_reported_and_never_replaces_existing_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "new.csv"
            with patch.object(runner.csv, "writer", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "partial file was preserved"):
                    runner.save(str(path), [["header"]])
            self.assertTrue(path.exists())
            self.assertEqual(path.read_text(encoding="utf-8"), "")


class ValidatorTests(unittest.TestCase):
    def test_markdown_reference_multiline_external_and_duplicate_anchors(self):
        content = """# Repeat
# Repeat

[local][guide]
[collapsed][]
[guide]
[inline](
  //example.com/path
)
[guide]: <other doc.md#repeat-1>
[collapsed]: other.md#repeat
"""
        self.assertEqual(check_docs.heading_anchors(content), {"repeat", "repeat-1"})
        links = list(check_docs.markdown_links(content))
        self.assertIn(("//example.com/path", 7), links)
        self.assertIn(("other doc.md#repeat-1", 4), links)
        self.assertIn(("other.md#repeat", 5), links)
        self.assertIn(("other doc.md#repeat-1", 6), links)
        self.assertTrue(check_docs.is_external("//example.com/path"))
        self.assertTrue(check_docs.is_external("https://example.com/path"))

    def test_markdown_nested_parentheses_escaped_brackets_and_link_heading_slug(self):
        content = r"""[a \[bracket\] label](
  guides/handbook_(v2).md#topic
)
"""
        links = list(check_docs.inline_links(content))
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0][2], r"a \[bracket\] label")
        self.assertEqual(links[0][3], "guides/handbook_(v2).md#topic")
        heading = "# Read [the guide](guides/handbook_(v2).md) now"
        self.assertEqual(check_docs.heading_anchors(heading), {"read-the-guide-now"})

    def test_labeled_json_validator_checks_required_payload_and_unique_ids(self):
        valid = {"leads": [{"test_id": "L1", "expected_category": "HOT", "why": "reason", "payload": {"name": "A", "message": "B", "email": "a@example.com"}}]}
        self.assertEqual(validate_artifacts.validate_labeled_json(valid, "fixture"), [])
        invalid = {"leads": [valid["leads"][0], {**valid["leads"][0], "payload": {"name": "A", "message": "B"}}]}
        errors = validate_artifacts.validate_labeled_json(invalid, "fixture")
        self.assertTrue(any("unique" in error for error in errors))
        self.assertTrue(any("email or phone" in error for error in errors))
        for category in ([], {}, None, 7):
            malformed = {"leads": [{**valid["leads"][0], "expected_category": category}]}
            self.assertTrue(validate_artifacts.validate_labeled_json(malformed, "fixture"))

    def test_csv_validator_checks_values_not_only_width(self):
        header = validate_artifacts.CSV_HEADERS["results_labeled.csv"]
        valid_row = ["L1", "HOT", "HOT", "YES", "200", "10", "False", "id"]
        self.assertEqual(validate_artifacts.validate_csv_rows("results_labeled_20261209-token.csv", [header, valid_row], "fixture"), [])
        self.assertEqual(validate_artifacts.validate_csv_rows("results_labeled.csv", [header, ["L1", "HOT", "-", "NO", "0", "5", "", ""]], "fixture"), [])
        contradictory = ["L1", "HOT", "HOT", "NO", "200", "10", "False", "id"]
        self.assertTrue(validate_artifacts.validate_csv_rows("results_labeled.csv", [header, contradictory], "fixture"))
        bad_status = ["L1", "HOT", "HOT", "YES", "600", "10", "False", "id"]
        self.assertTrue(validate_artifacts.validate_csv_rows("results_labeled.csv", [header, bad_status], "fixture"))
        invalid_row = ["", "OTHER", "HOT", "MAYBE", "abc", "-1", "perhaps", ""]
        errors = validate_artifacts.validate_csv_rows("results_labeled.csv", [header, invalid_row], "fixture")
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
