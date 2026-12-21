import tempfile,unittest,time
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
import niko,proactive as p,routines as r,schedule_local as s

class Patterns(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(s,"DB",Path(tmp.name)/"test.sqlite"))
        self.launch=self.enterContext(patch.object(r.desktop,"execute",return_value="Done."))
        r.saved()
        r.manage("save","workout","Open Spotify")
        self.now=datetime.now().replace(hour=14,minute=0,second=0,microsecond=0)
        self.t=self.now.timestamp()
        self.watch=p.Watcher()

    def seed(self,mode="study",offsets=(-10,0,10)):
        for day,m in enumerate(offsets,1):
            p.record(mode,(self.now-timedelta(days=day)+timedelta(minutes=m)).timestamp())

    def test_threshold_dismiss_and_suppression(self):
        self.seed()
        self.assertFalse(self.watch.sample(self.t-601,0,0))
        self.assertEqual(self.watch.sample(self.t,0,0),["learning"])
        self.assertFalse(p.Watcher().sample(self.t+1,0,0))
        data=p.state(now=self.t)
        self.assertEqual(data["patterns"][0]["usual"],"2:00 PM")
        p.state(dict(op="dismiss",key=data["alerts"][0]["key"]),self.t)
        self.assertFalse(self.watch.sample(self.t+60,0,0))
        self.assertFalse(p.state(now=self.t+60)["alerts"])
        p.record("study",self.t)
        self.assertFalse(self.watch.sample(self.t+100,0,0))
        self.launch.assert_not_called()

    def test_stale_and_sparse(self):
        self.seed(offsets=(-140,0,120))
        p.record("study",self.t-30*86400)
        self.assertFalse(self.watch.sample(self.t,0,0))
        data=p.state(now=self.t)["patterns"][0]
        self.assertEqual((data["days"],data["matches"],data["usual"]),(3,1,""))

    def test_midnight(self):
        self.now=self.now.replace(hour=0)
        self.seed(offsets=(-5,-10,-15))
        self.assertEqual(self.watch.sample(self.now.timestamp(),0,0),["learning"])

    def test_forget_and_disable(self):
        self.seed()
        self.seed("workout")
        self.watch.sample(self.t,0,0)
        p.state(dict(op="set",key="learning",enabled=False),self.t)
        p.record("study",self.t)
        data=p.state(now=self.t)
        self.assertFalse(data["alerts"])
        self.assertEqual(data["patterns"][0]["days"],3)
        data=p.state(dict(op="forget",key="study"),self.t)
        self.assertEqual([a["days"] for a in data["patterns"]],[0,3])
        self.assertIn("study",r.saved())
        self.assertFalse(self.watch.sample(self.t+10,0,0))

    def test_real_sequence(self):
        step=r.respond("Homework mode",True)
        r.advance(step["ticket"],True)
        self.assertFalse(p.state()["patterns"][0]["days"])
        step=r.respond("Niko lets study",True)
        while "ticket" in step:step=r.advance(step["ticket"])
        self.assertEqual(p.state()["patterns"][0]["days"],1)
        r.respond("Study mode")
        self.assertEqual(p.state()["patterns"][0]["days"],1)
        self.launch.side_effect=OSError()
        r.respond("Workout mode")
        self.assertFalse(p.state()["patterns"][1]["days"])
        self.launch.side_effect=None
        r.respond("Workout mode")
        self.assertEqual(p.state()["patterns"][1]["days"],1)
        r.manage("delete","workout")
        self.assertFalse(p.state()["patterns"][1]["days"])

    def test_break(self):
        r.respond("Homework mode")
        due=s.panel({})[0]["due"]
        self.assertFalse(p.state(now=due-1)["alerts"])
        s.tick(due+1)
        self.assertEqual([x["category"] for x in p.state(now=due+2)["alerts"]],["breaks"])
        self.assertFalse(p.state(now=due+601)["alerts"])

    def test_cancel_and_pause(self):
        r.respond("Study mode")
        s.command("Cancel my timer")
        s.command("Start a timer for 45 minutes")
        due=s.panel({})[0]["due"]
        s.tick(due+2)
        self.assertFalse(p.state(now=due+3)["alerts"])
        r.respond("Study mode")
        p.state(dict(op="pause"),due)
        s.tick(due+10)
        self.assertFalse(p.state(now=due+11)["alerts"])
        self.assertTrue(all(row["status"] for row in s.panel({})))

    def test_controls(self):
        self.seed()
        self.assertIn("2:00 PM",p.command("What have you learned about my routines?"))
        p.command("Stop learning my routines")
        self.assertFalse(p.state()["prefs"]["learning"])
        p.command("Resume routine learning")
        self.assertTrue(p.state()["prefs"]["learning"])

    def test_preferences(self):
        self.seed("workout")
        self.assertNotIn("Workout",p.command("When do I usually study?"))
        self.assertIn("2:00 PM",p.command("What time do I usually work out?"))
        self.assertIn("45 minutes",r.respond("What are my study preferences?"))
        r.manage("save","study","Open Visual Studio Code, then set a timer for 25 minutes")
        self.assertIn("25 minutes",r.respond("What are my homework settings?"))
        self.assertIn("Spotify",r.respond("What are my workout preferences?"))
        self.launch.assert_not_called()
        self.assertFalse(s.panel({}))
