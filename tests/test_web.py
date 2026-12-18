import unittest

class Regression(unittest.TestCase):
    def test_web(self):
        import websearch as w
        from unittest.mock import patch
        assert w.query_for("Search the web for Denver Broncos", False)=="Denver Broncos"
        assert w.query_for("look up Mars",False)=="Mars"
        assert w.query_for("What is the capital of France?",False) is None
        assert w.query_for("What is the capital of France?",True)
        for q in ["Open Spotify","Who are you?", "What is my password?", "What is my CPU usage?", "Close Spotify", "What is the address of my house?"]:
            assert w.query_for(q,True) is None
        with patch.object(w,"fetch",side_effect=OSError()):
            assert not w.lookup("Moon")[1]
            assert not w.lookup("Weather in Denver")[1]
        with patch.object(w,"rss",return_value=[w.ET.fromstring("<item><title>Many</title><link>https://example.org</link><description>Many is a word in the dictionary.</description></item>")]):
            assert not w.lookup("how many super bowl wins do the broncos have")[1]
        assert not w.safe("javascript:alert(1)")
        assert not w.safe("http://example.org")
        print("PASS")
