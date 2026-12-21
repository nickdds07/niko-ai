import unittest
from unittest.mock import patch
from pathlib import Path
import io,base64,json
import niko,screen_view as vision

class Vision(unittest.TestCase):
    def test_malformed(self):
        for encoded in ("","invalid++",None,base64.b64encode(b'not an image').decode()):
            with self.assertRaises(ValueError):
                vision.prepare(encoded)

    def test_local_only(self):
        sample=Path("tests/sample.png").read_bytes()
        with patch("urllib.request.build_opener") as make:
            make.return_value.open.return_value=io.BytesIO(b'{"message":{"content":"Test"}}')
            self.assertEqual(vision.analyze(dict(image=base64.b64encode(sample).decode(),question="Explain",saved=["Private"])), "Test")
            request=make.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,"http://127.0.0.1:11434/api/chat")
            self.assertNotIn(b"Private",request.data)
            self.assertEqual(len(json.loads(request.data)["messages"]),2)

    def test_empty(self):
        with self.assertRaises(ValueError):vision.analyze({"question":""})

    def test_busy(self):
        with vision.LOCK:
            with self.assertRaises(ValueError):vision.analyze({"question":"Test"})
