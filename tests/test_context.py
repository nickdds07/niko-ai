import json, unittest
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
import niko,context_engine as c,websearch as w,routines as r

class Context(unittest.TestCase):
    def test_football(self):
        for line in ["who's the most recent quarterback for the broncos","whos the latest QB for Denver","Who is the most recent quarter back for the Denver Broncos?"]:
            self.assertEqual(c.football(line),("broncos","both"))
        for team in c.TEAMS:
            self.assertEqual(c.football("Who is the starting quarterback for the "+team),(team,"depth"))
        for line in ["Denver Broncos quarterback in 2015","Who won the Broncos game?","how many touchdowns did the Broncos QB throw","who is the boise state broncos quarterback","Don't search the Broncos quarterback", "what is my broncos quarterback password"]:
            self.assertIsNone(c.football(line),line)
    def test_context(self):
        prior=dict(team="broncos",kind="depth")
        for line,kind in [("Who's the backup?","backup"),("And the backup?","backup"),("Who started their last game?","last"),("Back to football, who started last game?","last")]:
            self.assertEqual(c.football(line,prior),("broncos",kind),line)
            self.assertIsNone(c.football(line))
        self.assertEqual(c.football("What about the Chiefs?",prior),("chiefs","depth"))
        self.assertIsNone(c.football("How many Super Bowls have the Broncos won?",prior))
    def test_unavailable(self):
        for value in [b"{}",b"invalid",OSError()]:
            with patch.object(w,"fetch",side_effect=([value]*3 if isinstance(value,Exception) else None),return_value=value):
                line,links=c.sports_answer("broncos","both")
                self.assertIn("couldn't verify",line)
                self.assertFalse(links)
    def test_conflict_and_stale(self):
        data=dict(team=dict(displayName="Denver Broncos"),depthchart=[dict(positions=dict(qb=dict(athletes=[dict(displayName="First Player")])))])
        for days in [0,4]:
            data["timestamp"]=(datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
            with patch.object(w,"fetch",side_effect=[json.dumps(data).encode(),b"<tr><td>QB</td><td>Other Player</td></tr>"]):
                answer,links=c.sports_answer("broncos","depth")
                self.assertNotIn("First Player",answer)
                self.assertEqual(len(links),0 if days else 2)
    def test_dated(self):
        stale=("Wrong answer",[("old","https://example.org","old")])
        with patch.object(w,"headlines",return_value=None),patch.object(w,"general",return_value=stale):
            for line in ["Who is the CEO of Nvidia?", "What is the most recent lunar launch?", "Who is the current head coach of the Broncos?", "recent NASA news"]:
                self.assertTrue(w.query_for(line,False))
                self.assertNotIn(stale[0],w.lookup(line)[0])
    def test_cpu(self):
        import system_health as h
        with patch.object(h,"measure",return_value=dict(cpu=80,cpuApps=[dict(name="Editor",cpu=43)])):
            self.assertIn("Editor",c.diagnostic("Why is it that high?",dict(metric="cpu")))
            self.assertIsNone(c.diagnostic("Why is it that high?",None))
    def test_skip(self):
        with patch.object(r,"spotify_visible",return_value=True),patch.object(r.desktop,"execute") as execute:
            step=r.begin([("desktop","spotify")])
            self.assertIn("already open",step["answer"])
            r.advance(step["ticket"])
            execute.assert_not_called()

    def test_background(self):
        import tempfile,time
        from pathlib import Path
        from background_voice import Listener
        with tempfile.TemporaryDirectory() as tmp:
            listener=Listener(Path(tmp)/"prefs.json")
            ctx=dict(team="broncos",kind="both")
            with patch.object(listener,"chat",return_value=dict(answer="Test",context=ctx)):
                listener.handle("Hey Niko, who is the Broncos quarterback?",lambda:True)
                self.assertEqual(listener.context.get("context"),ctx)
                listener.until=time.monotonic()+20
                listener.handle("Niko shut down",lambda:True)
                self.assertFalse(listener.context)
