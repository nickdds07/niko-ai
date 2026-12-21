import unittest,tempfile,time
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
import niko,proactive as p,routines as r,conversation

workout=["Let\x27s get a workout in","I want to go to the gym","Can we start workout mode?","Start up my workout routine","Hey Niko, can you please put me in workout mode?","Let's work out","Set me up for the gym","Turn my work-out mode on","Start my workout","Get me ready to work out","I'm ready for my workout","Nico, switch to gym mode please","Time to exercise","Would you mind starting my workout routine?","Niko launch my workout session","Let's hit the gym","Put on workout mode","Okay Niko, can you turn on work out mode for me?","I'm heading to the gym","Workout mode","I wanna work out","Set up for working out"]
study=["Can we study?","Open study mode","Start up homework mode","Time to do some homework","I need to study","Help me study","It's time for homework","Start studying","Let's do my homework","Put me in study mode","Niko, get my PC ready for studying","Turn on homework mode","Activate my study session","Go into home work mode","I'm ready to study","Let's study","Switch to studying mode","Could you get me ready for homework?","Start my homework","Study time","Set up my computer for studying","Niko, can you please set me up to study?"]
negative=["Don't start workout mode","What does workout mode do?","Explain study mode","Stop studying","Can you help with my homework?","I need a workout plan","I was studying","Do I have time to work out?","Remind me to work out","Start a workout timer for 10 minutes","Tell me about gym mode","I don't want to study","Turn off workout mode","I have homework","Cancel study mode","Let's study tomorrow","I need to study math","Show me my workout playlist"]

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(p.schedule,"DB",Path(tmp.name)/"test.sqlite"))
        self.w=p.Watcher()
        self.t=int(time.time())
    def test_phrases(self):
        r.saved()
        r.configure_workout("https://open.spotify.com/playlist/AbcDeF1234567890123456")
        with patch.object(r,"begin",side_effect=lambda cmd,mode=None:cmd):
            for phrases,mode in [(workout,"workout"),(study,"study")]:
                expected=r.plan(r.saved()[mode],study=mode=="study")
                for q in phrases:
                    with self.subTest(q=q):
                        self.assertEqual(r.respond(conversation.phrasing(q),True),expected)
            for q in negative:
                with self.subTest(q=q):self.assertIsNone(r.respond(conversation.phrasing(q),True))
    def test_pressure(self):
        for t in [0,10,20,70,80,90,100,110,120]:
            self.assertFalse(self.w.sample(t,91,92))
        self.assertEqual(self.w.sample(130,90,90),["cpu","memory"])
        self.assertFalse(self.w.sample(140,95,97))
        self.w.sample(150,0,0)
        self.assertFalse(p.state(now=150)["alerts"])
    def test_battery(self):
        b=SimpleNamespace(percent=19,power_plugged=False)
        self.assertEqual(self.w.sample(0,0,0,b),["battery"])
        self.assertFalse(p.Watcher().sample(10,0,0,b))
        b.power_plugged=True
        self.w.sample(20,0,0,b)
        self.assertFalse(p.state(now=20)["alerts"])
    def test_jobs(self):
        p.schedule.command("Remind me to work out in four minutes")
        p.schedule.command("Start a timer for five minutes")
        p.schedule.command("Start a timer for one minute")
        self.assertIn("work out",p.command("What's coming up?").lower())
        self.assertEqual(self.w.sample(self.t,0,0),["reminder"])
        key=p.state()["alerts"][0]["key"]
        p.state(dict(op="dismiss",key=key))
        self.assertFalse(self.w.sample(self.t+10,0,0))
        self.assertFalse(p.state()["alerts"])
        self.assertEqual(self.w.sample(self.t+245,0,0),["timer"])
        with p.schedule.store() as db:db.execute("delete from jobs")
        self.assertFalse(p.state(now=self.t+246)["alerts"])
    def test_pause(self):
        p.schedule.command("Start a timer for five minutes")
        p.command("Pause alerts")
        self.assertTrue(p.state()["paused"])
        self.assertFalse(p.state(now=self.t+3602)["paused"])
        self.assertIn("Timer",p.command("What's coming up?"))
        p.command("Resume alerts")
        self.assertFalse(p.state()["paused"])
    def test_settings(self):
        for key in ["tray","battery"]:
            p.state(dict(op="set",key=key,enabled=False))
        b=SimpleNamespace(percent=1,power_plugged=False)
        self.assertFalse(self.w.sample(self.t,0,0,b))
        self.assertFalse(p.state()["alerts"])
        p.state(dict(op="set",key="battery",enabled=True))
        self.assertFalse(self.w.sample(self.t+10,0,0,b))
        self.assertEqual(len(p.state()["alerts"]),1)
