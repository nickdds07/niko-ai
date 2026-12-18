import unittest

class Regression(unittest.TestCase):
    def test_weather(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        import live_weather as w
        import websearch
        for q in ["Weather today", "Today's weather", "What's the weather like today?", "How is the weather?", "Can you tell me the weather today?", "the weather today"]:
            assert w.parse(q)==("today",""),q
        assert w.parse("weather today in Denver")==("today","denver")
        assert w.parse("weather in Athens, Greece tomorrow")==("tomorrow","athens, greece")
        assert w.parse("current temperature in Seattle")==("now","seattle")
        assert w.parse("What is my CPU temperature?") is None
        assert w.parse("Open Spotify") is None
        now=datetime(2026,12,17,14,0,tzinfo=timezone.utc)
        assert w.observation_time("17 Dec 01:35 PM UTC",now)
        assert not w.observation_time("16 Dec 01:35 PM UTC",now)
        assert not w.observation_time("17 Dec 01:35 AM UTC",now)
        with patch.object(websearch,'fetch',side_effect=OSError()):
            assert not websearch.weather_reply("today","Denver")[1]
            assert websearch.weather_reply("today","")[0]=="Which city should I check?"
        assert w.parse("what is the weather in Denver currently")==("now","denver")
        assert w.observation_time("17 Dec 01:35 AM UTC",now,True)
        assert not w.observation_time("15 Dec 01:35 AM UTC",now,True)
        assert websearch.query_for("Who is currently leading the league?",False)
        assert not websearch.query_for("What is my current address?",False)
        from email.utils import format_datetime
        items=[]
        for hours,source in [(4,"Earlier"),(1,"Latest"),(0,"Facebook")]:
            stamp=format_datetime(datetime.now(timezone.utc)-timedelta(hours=hours))
            items.append(websearch.ET.fromstring(f"<item><source>{source}</source><title>NASA update</title><link>https://example.org/</link><pubDate>{stamp}</pubDate></item>"))
        with patch.object(websearch,"rss",return_value=items):
            assert websearch.headlines("NASA")[1][0][0]=="Latest"
        print("PASS")
