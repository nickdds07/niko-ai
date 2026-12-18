import unittest

class Regression(unittest.TestCase):
    def test_live(self):
        import websearch as w
        from email.utils import format_datetime
        from unittest.mock import patch

        for phrase in ["What is the recent news for NVIDIA?", "Do you know any recent news for Nvidia?", "and he news on N.V.I.D.I.A.", "What's new at NVDA?", "Have you heard any updates about NVIDIA?"]:
            assert w.news_intent(w.query_for(phrase,False))==("NVIDIA",False),phrase
        assert w.news_intent("Can you tell me what is new with Microsoft?")==("microsoft",False)
        for phrase in ["Stop the news", "My latest password", "Don't search for news", "Who are you?"]:
            assert not w.query_for(phrase,False)
        assert w.query_for("Could you tell me the current exchange rate?",False)

        def backup(url):
            if "www.bing.com" not in url: raise OSError()
            date=format_datetime(w.datetime.now().astimezone()-w.timedelta(days=1))
            return [w.ET.fromstring(f"<item><title>NVIDIA release</title><pubDate>{date}</pubDate><link>http://www.bing.com/news/apiclick.aspx?url=https%3A%2F%2Fexample.org%2Fa</link></item>")]
        with patch.object(w,"rss",side_effect=backup):
            assert w.lookup("recent news for NVIDIA")[1][0][1]=="https://example.org/a"
            assert not w.lookup("NVIDIA news today")[1]
        print("Live routing and fallback passed")
