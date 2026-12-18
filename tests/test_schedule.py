import unittest

class Regression(unittest.TestCase):
    def test_schedule(self):
        from datetime import datetime,timedelta
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import schedule_local as s

        with TemporaryDirectory() as d, patch.object(s,"DB",Path(d)/"test.sqlite"), patch.object(s.desktop,"execute",return_value="Done") as execute:
            now=datetime(2026,12,17,16,0)
            def ask(q):
                result=s.command(q,now)
                assert result,q
                return result
            def jobs(): return s.panel({})
            ask("Set a timer for five minutes")
            ask("Set a 10-minute timer")
            ask("Remind me to stretch in twenty five minutes.")
            ask("Set an alarm for 7 a.m. every weekday")
            ask("Open Spotify at 6 PM")
            ask("Schedule a task to open VS Code tomorrow at 8 AM")
            ask("Remind me in one hour and five minutes to open Spotify")
            assert len(jobs())==7,jobs()
            assert [j["due"]-now.timestamp() for j in jobs()]==[300,600,1500,3900,7200,54000,57600],jobs()
            assert s.command("Open Spotify",now) is None
            assert s.command("What is the weather today?",now) is None
            ask("Schedule a task to run cmd in 5 minutes")
            ask("Set an alarm for 26:00")
            ask("Set a timer for zero minutes")
            assert len(jobs())==7
            assert s.tick(now.timestamp()+301)
            s.panel({"op":"snooze","id":jobs()[0]["id"]})
            assert not any(j["status"] for j in jobs())
            s.tick(now.timestamp()+7200)
            s.tick(now.timestamp()+7201)
            execute.assert_called_once_with("spotify")
            s.tick(now.timestamp()+58000)
            execute.assert_called_once_with("spotify")
            assert any(datetime.fromtimestamp(j["due"]).weekday()==0 and j["kind"]=="alarm" for j in jobs())
            assert any(j["status"].startswith("Missed") for j in jobs())
            for j in jobs(): s.panel({"id":j["id"],"op":"remove"})
            assert not jobs()
        print("Schedule checks passed")
