"""Guard the link checker against accepting a newly broken destination."""

import importlib.util
import json
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_doc_links.py"
SPEC = importlib.util.spec_from_file_location("check_doc_links", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def report(*links):
    return "\n".join(json.dumps(link) for link in links)


class LinkDecisionTests(unittest.TestCase):
    def test_existing_external_http_failure_is_reported(self):
        link = {
            "filename": "index.rst",
            "uri": "https://exchange.ml4trading.io",
            "status": "broken",
            "info": "522 Server Error: <none> for url: https://exchange.ml4trading.io/",
        }
        self.assertTrue(MODULE.validate_report(report(link), "", 1))
        link["info"] = "404 Client Error: Not Found"
        self.assertFalse(MODULE.validate_report(report(link), "", 1))

    def test_new_malformed_url_fails_even_with_existing_failures(self):
        link = {
            "filename": "api-reference.rst",
            "uri": "https://en.wikipedia.org/wiki/Beta_(finance",
            "status": "broken",
            "info": "404 Client Error: Not Found",
        }
        self.assertFalse(MODULE.validate_report(report(link), "", 1))

    def test_missing_report_warning_or_unexplained_exit_cannot_pass(self):
        link = {
            "filename": "index.rst",
            "uri": "https://example.com",
            "status": "working",
            "info": "",
        }
        self.assertTrue(MODULE.validate_report(report(link), "", 0))
        self.assertFalse(
            MODULE.validate_report(report(link), "WARNING: unrelated error", 1)
        )
        self.assertFalse(MODULE.validate_report(report(link), "", 1))
        self.assertFalse(MODULE.validate_report("", "", 0))
