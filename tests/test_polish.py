import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import niko

class Performance(unittest.TestCase):
    def test_service_metrics_are_scoped(self):
        proc = Mock()
        proc.cpu_percent.return_value = 50
        proc.memory_info.return_value.rss = 128 * 1048576
        capture = Mock()
        request = SimpleNamespace(
            path="/performance", rfile=io.BytesIO(b"{}"), send=capture,
            headers={"Host": niko.host, "Origin": "http://" + niko.host,
                     "Content-Type": "application/json", "Content-Length": "2"})
        with patch.dict("sys.modules", {"psutil": SimpleNamespace(Process=lambda:proc)}), patch("os.cpu_count",return_value=4):
            niko.Handler.do_POST(request)
        self.assertEqual(json.loads(capture.call_args.args[0]), {"cpu":12.5,"ram":128})

    def test_warmup_only_uses_fixed_prompts(self):
        with patch.object(niko,"timed_speech") as render, patch.object(niko,"speech_start"), patch("time.sleep"):
            niko.warm_voice()
        self.assertEqual(render.call_count,13)
        render.assert_any_call("Which subject are you studying?",100,"Upbeat")
        render.assert_any_call("I'll sample CPU, memory and graphics usage.",100,"Upbeat")
        render.assert_any_call("When should I remind you?",100,"Upbeat")
        render.assert_any_call("Opening Spotify.",100,"Upbeat")
