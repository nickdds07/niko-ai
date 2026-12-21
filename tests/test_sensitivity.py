import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import niko,windows_mic as mic
from background_voice import Listener
import numpy as np

class Sensitivity(unittest.TestCase):
    def test_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"wake.json"
            path.write_text('{"enabled":true}')
            a=Listener(path)
            self.assertEqual(a.threshold,-35)
            a.set_threshold(-40)
            b=Listener(path)
            self.assertTrue(b.enabled)
            self.assertEqual(b.threshold,-40)
            b.enable(False)
            self.assertEqual(Listener(path).threshold,-40)
            for x in [-51,-19,False,0,"35",None]:
                with self.assertRaises(ValueError):b.set_threshold(x)

    def test_level(self):
        x=np.full(16000,.01,dtype="<f4")
        import sys,types
        vad=types.ModuleType("faster_whisper.vad")
        vad.get_speech_timestamps=None
        module=types.ModuleType("faster_whisper")
        module.vad=vad
        self.enterContext(patch.dict(sys.modules,{"faster_whisper":module,"faster_whisper.vad":vad}))
        with patch.object(vad,"get_speech_timestamps",return_value=[dict(start=0,end=16000)]):
            for db,passes in [(-20,False),(-35,False),(-45,True),(-50,True)]:
                with patch.object(niko.listener,"threshold",db):
                    self.assertEqual(bool(niko.speech_windows(x.tobytes())),passes)
                block=(x[:640]*32768).astype("<i2").tobytes()
                audio=mic.utterance(lambda allowed:iter([block]*10+[bytes(1280)]*20),lambda:True,0,lambda:db)
                self.assertEqual(bool(audio),passes)
