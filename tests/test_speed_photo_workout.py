import unittest, tempfile, base64
from pathlib import Path
from unittest.mock import patch
import niko, routines as r, system_health as h, vision_search as v
class Improvements(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(r.schedule,"DB",Path(temp.name)/"temp.sqlite"))

    def test_playlist(self):
        key="AbcDeF1234567890123456"
        r.configure_workout("https://open.spotify.com/playlist/"+key+"?si=private")
        with patch("os.startfile") as launch:
            for text in ["Niko set up for workout mode","Set up for work out mode.","Niko, set me up for workout mode","Start workout mode"]:
                item=r.respond(text,True)
                self.assertIn("playlist",item["answer"])
                r.advance(item["ticket"])
                launch.assert_called_once_with("spotify:playlist:"+key)
                launch.reset_mock()
            item=r.respond("Niko, set up for study mode",True)
            self.assertEqual(item["answer"],"Opening Spotify.")
            r.advance(item["ticket"],True)
            launch.assert_not_called()

    def test_untrusted(self):
        for text in ["file:///private","https://open.spotify.com/track/AbcDeF1234567890123456","spotify:playlist:1"]:
            with self.assertRaises(ValueError):r.configure_workout(text)
        for text in ["my password","https://example.com","private@email.example","123456789"]:
            with self.assertRaises(ValueError):v.topic(text)
        self.assertEqual(v.topic("Artemis I liftoff"),"Artemis I liftoff")
    def test_no_false_match(self):
        raw=Path("tests/sample.png").read_bytes()
        self.assertIsNone(v.local_match(base64.b64encode(raw).decode()))
    def test_direct_measurement(self):
        with patch.object(h,"snapshot",side_effect=AssertionError):
            self.assertIn("ram",h.measure("ram"))
            self.assertIn("cpu",h.measure("cpu"))
