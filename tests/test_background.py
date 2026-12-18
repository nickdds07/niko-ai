import unittest

class Regression(unittest.TestCase):
    def test_background(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock,patch
        import time,niko
        import numpy as np
        import windows_mic as mic
        from background_voice import Listener

        with TemporaryDirectory() as folder:
            path=Path(folder)/"state.json"
            voice=Listener(path)
            assert not voice.enabled
            voice.enable(True)
            assert Listener(path).enabled
            voice.chat=Mock(return_value={"answer":"Done."})
            yes=lambda:True
            for text in ("Open Spotify","I said hey niko","Hi","Niko shut down",""):
                assert voice.handle(text,yes)==None
            voice.chat.assert_not_called()
            assert voice.handle("Hey, Niko!",yes)=="I'm listening."
            voice.until=time.monotonic()+20
            assert voice.handle("Can you set a timer?",yes)=="Done."
            assert voice.handle("Niko shut down",yes) is None
            assert voice.until==0 and not voice.history and voice.enabled
            assert voice.handle("Hey Nico, what's new?",yes)=="Done."
            voice.chat.assert_called_with("what's new?")
            voice.until=time.monotonic()+20
            voice.handle("Go to sleep",yes)
            assert not voice.until and voice.enabled
            with patch.object(mic,"unlocked",return_value=True):
                old=voice.version
                voice.page("one",True,{})
                voice.page("two",True,{})
                voice.page("one",False,{})
                assert not voice.allowed(old)
                voice.page("two",False,{})
                assert voice.allowed(voice.version) and not voice.allowed(old)
                voice.enable(False)
                assert not voice.allowed(voice.version) and not Listener(path).enabled
            silence=bytes(1280)
            loud=np.full(640,2000,dtype="<i2").tobytes()
            assert mic.utterance(lambda _:iter([silence]*10+[loud]+[silence]*20),yes,0) is None
            assert mic.utterance(lambda _:iter([loud]*8+[silence]*20),yes,0)
        print("Background wake, conversation, timeout, microphone and tab checks passed")
