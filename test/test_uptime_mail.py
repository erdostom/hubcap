import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

from glitchtip.uptime_mail import notify, recipients


class UptimeMailTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name) / "state.json"
        self.send = Mock()
        self.address = "first@example.com"

    def test_only_notifies_on_confirmed_downtime_and_recovery(self):
        monitor = SimpleNamespace(pk=1)
        for status in [None, True, True, False, False, True, True]:
            monitor.cached_is_up = status
            notify([monitor], self.state, self.send, self.address)
        self.assertEqual(self.send.call_args_list, [call(monitor, False, self.address), call(monitor, True, self.address)])

    def test_starting_down_and_failed_delivery_are_retried_independently(self):
        monitors = [SimpleNamespace(pk=i, cached_is_up=False) for i in [1, 2]]
        self.send.side_effect = [TimeoutError(), None, None]
        for _ in range(3):
            notify(monitors, self.state, self.send, self.address)
        self.assertEqual(self.send.call_args_list, [
            call(monitors[0], False, self.address), call(monitors[1], False, self.address), call(monitors[0], False, self.address)
        ])

    def test_recipients_have_independent_delivery_state(self):
        addresses = recipients("first@example.com, next@example.com, first@example.com")
        self.assertEqual(addresses, [self.address, "next@example.com"])
        monitor = SimpleNamespace(pk=3, cached_is_up=False)
        self.send.side_effect = [TimeoutError(), None, None]
        for _ in range(2):
            for address in addresses:
                notify([monitor], self.state, self.send, address)
        self.assertEqual(self.send.call_args_list, [
            call(monitor, False, self.address), call(monitor, False, addresses[1]),
            call(monitor, False, self.address),
        ])

    def test_malformed_address_fails_before_delivery(self):
        for invalid in ["", "not-an-email", "x@y.com, ", "x@y.com\nBcc:other@z.com"]:
            with self.assertRaises(ValueError):
                recipients(invalid)
