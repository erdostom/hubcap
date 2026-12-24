import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from glitchtip.production_errors import notify, payload


def event(env, issue=1, received=1000):
    return SimpleNamespace(issue_id=issue, tags={"environment": env}, data={"environment": env},
                           received=datetime.fromtimestamp(received, tz=timezone.utc))


class ProductionErrorsTest(unittest.TestCase):
    @patch("glitchtip.production_errors.time.time", return_value=1000)
    def test_only_production_events_even_for_shared_issues(self, clock):
        sent = []
        state = {}
        mismatch = event("production")
        mismatch.data["environment"] = "staging"
        prod = event("production")
        events = [event(None), event("staging"), mismatch, prod, event("production")]
        notify(events, state, Mock(), sent.append, 1000)
        notify(events, state, Mock(), sent.append, 1010)
        self.assertEqual([prod], sent)
        clock.return_value = 4700
        another = event("production", received=4700)
        notify([another], state, Mock(), sent.append, 4700)
        self.assertEqual([prod, another], sent)

    def test_failed_delivery_is_retried(self):
        state = {"since": 900}
        with self.assertRaises(OSError):
            notify([event("production")], state, Mock(), Mock(side_effect=OSError), 1300)
        self.assertEqual({"since": 900, "sent": {}}, state)

    def test_payload_is_an_issue_link_without_event_details(self):
        prod = event("production")
        prod.data["metadata"] = {"type": "RuntimeError", "value": "sensitive details"}
        message = payload(prod, "https://example.org")
        self.assertIn("RuntimeError", message["content"])
        self.assertIn("/sykpatientsv2/issues/1?environment=production", message["content"])
        self.assertNotIn("sensitive", message["content"])
        self.assertEqual([], message["allowed_mentions"]["parse"])
