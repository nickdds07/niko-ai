import unittest
from unittest.mock import Mock, patch

import desktop, system_health


class CpuVoice(unittest.TestCase):
    def test_live_reading(self):
        metrics = Mock()
        metrics.cpu_percent.return_value = 31.8
        with patch.dict("sys.modules", {"psutil": metrics}):
            for phrase in ("What's my CPU usage?", "Check current C.P.U. load right now"):
                metric=system_health.intent(phrase)
                self.assertEqual(metric,"cpu")
                self.assertEqual(system_health.reply(metric,system_health.measure(metric)),
                                 "CPU usage is 31.8 percent.")
            self.assertEqual(metrics.cpu_percent.call_count, 2)

    def test_explanation_stays_in_chat(self):
        self.assertIsNone(desktop.run_command("Explain a CPU using a kitchen analogy."))
