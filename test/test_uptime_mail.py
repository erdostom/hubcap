import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

from glitchtip.uptime_mail import notify


class UptimeMailTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name) / "state.json"
        self.send = Mock()

    def test_only_notifies_on_confirmed_downtime_and_recovery(self):
        monitor = SimpleNamespace(pk=1)
        for status in [None, True, True, False, False, True, True]:
            monitor.cached_is_up = status
            notify([monitor], self.state, self.send)
        self.assertEqual(self.send.call_args_list, [call(monitor, False), call(monitor, True)])

    def test_starting_down_and_failed_delivery_are_retried_independently(self):
        monitors = [SimpleNamespace(pk=i, cached_is_up=False) for i in [1, 2]]
        self.send.side_effect = [TimeoutError(), None, None]
        for _ in range(3):
            notify(monitors, self.state, self.send)
        self.assertEqual(self.send.call_args_list, [
            call(monitors[0], False), call(monitors[1], False), call(monitors[0], False)
        ])
