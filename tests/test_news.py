import unittest

class Regression(unittest.TestCase):
    def test_news(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        import websearch as w

        samples=json.loads(Path(__file__).with_name("nasa.json").read_text(encoding="utf-8"))
        cases=[r["transcript"] for r in samples]+[
            "whats the recent news with nasa","What's the most recent news on NASA?",
            "What's up with NASA?", "What's happening at NASA lately?",
            "Any recent updates from NASA?", "What's the latest with NASA?",
            "Give me an update on NASA", "NASA news", "Latest NASA headlines",
            "What are the latest developments regarding NASA?", "Niko, please tell me the news about NASA.",
            "What's new with N. A. S. A.?", "Is there any news about NASA?",
            "Have you heard any news about NASA?", "NASA's latest news", "What's the news from NASA?",
            "Can you give me some news about NASA?"]
        with patch.object(w,"headlines",return_value=("example",[])) as feed:
            for text in cases:
                routed=w.query_for(text,False)
                assert routed and w.news_intent(routed)==("NASA",False),(text,w.news_intent(text))
                w.lookup(routed)
                feed.assert_called_with("NASA",False)
            assert w.news_intent("What's the news with NASA today?")==("NASA",True)
            assert w.news_intent("Latest news about space exploration")==("space exploration",False)
            assert w.news_intent("What's the recent news with SpaceX?")==("spacex",False)
        for q in ["What is NASA?", "What is my password?", "Tell me about my account", "Any news about my account?", "Open Spotify","Niko shut down","What is new with you?"]:
            assert w.query_for(q,False) is None,q
        print(len(cases),"NASA variants passed")
