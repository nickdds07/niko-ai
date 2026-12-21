import unittest,tempfile,time
from unittest.mock import patch
from pathlib import Path
import niko,agentic as a,routines as r,schedule_local as s

class Goals(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(s,"DB",Path(folder.name)/"goals.sqlite"))
        self.enterContext(patch.object(a,"_pending",{}))
    def finish(self,step):
        for i in range(5):
            if "ticket" not in step:return step
            step=r.advance(step["ticket"])
        self.fail("Too many steps")
    def test_exam(self):
        ask=a.start("I have an exam tomorrow. Help me prepare.")
        self.assertIn("subject",ask["answer"])
        step=a.start("Biology for 30 minutes",ask["context"])
        result=self.finish(step)
        self.assertIn("photosynthesis",result["answer"])
        self.assertIn("30 minute",result["answer"])
        self.assertAlmostEqual(s.panel({})[0]["due"]-time.time(),1800,delta=2)
        self.assertEqual(s.panel({})[0]["action"],"study")
        nxt=self.finish(a.start("Help me prepare for my history exam"))
        self.assertIn("already",str(nxt["goal"]))
        self.assertEqual(len(s.panel({})),1)
    def test_interrupt(self):
        step=a.start("Help me study for my math test")
        nxt=r.advance(step["ticket"])
        self.assertFalse(nxt["readOnly"])
        self.assertIn("expired",r.advance(step["ticket"])["result"])
        r.advance(nxt["ticket"],True)
        self.assertIn("expired",r.advance(nxt["ticket"])["result"])
        self.assertFalse(s.panel({}))
    def test_conflict(self):
        step=r.advance(a.start("Help me study for my physics exam")["ticket"])
        s.command("Remind me to work out in two minutes")
        self.assertIn("skipped",r.advance(step["ticket"])["answer"])
        self.assertEqual(len(s.panel({})),1)
        self.assertIn("less than five",self.finish(a.start("Help me study for a math test"))["answer"])
    def test_shorter(self):
        s.command("Remind me to work out in ten minutes")
        result=self.finish(a.start("Help me study for a history test"))
        self.assertIn("9 minute",result["answer"])
    def test_no_timer(self):
        for q in ("Help me prepare for my math test without a timer","Help me study for my algebra exam, no timer","Help me study for a chemistry exam but don't start a timer"):
            self.assertIn("Practice",str(self.finish(a.start(q))["goal"]))
        self.assertFalse(s.panel({}))
    def test_no_action(self):
        for q in ("Study mode","Workout mode","Help me prepare dinner","Lets study tomorrow","How do I write a test?","Don't help me study for my exam","Tell me about an exam","Open Spotify","Niko shut down"):
            self.assertIsNone(a.start(q))
        context=a.start("Help me prepare for my exam")["context"]
        self.assertIsNone(a.start("Start a timer for 10 minutes",context))
        self.assertNotIn("ticket",a.start("Cancel",context))
    def test_diagnosis(self):
        sample=dict(cpu=94,ram=40,gpu=None,cpuApps=[dict(name="Editor",cpu=53)])
        with patch.object(a.health,"snapshot",return_value=sample) as check,patch.object(a.time,"sleep"):
            result=self.finish(a.start("Why is my computer running slowly?"))
            self.assertEqual(check.call_count,2)
            self.assertIn("Editor",result["answer"])
            self.assertIn("unavailable",result["answer"])
        with patch.object(a.health,"snapshot",side_effect=[sample,dict(cpu=10,ram=40,gpu=None)]),patch.object(a.time,"sleep"):
            self.assertIn("couldn't isolate",self.finish(a.start("Diagnose my PC"))["answer"])
    def test_news(self):
        with patch.object(a.websearch,"headlines",return_value=None):
            result=self.finish(a.start("Catch me up on what's happening in the world."))
            self.assertNotIn("sources",result)
            self.assertIn("couldn't verify",result["answer"])
        with patch.object(a.websearch,"headlines",return_value=("test",[("Source","https://example.org","A report \u00b7 today")])):
            self.assertEqual(len(self.finish(a.start("Give me a world briefing"))["sources"]),1)

    def test_quiz(self):
        step=self.finish(a.start("Help me study biology without a timer"))
        self.assertEqual(step["context"]["studySubject"],"biology")
        with patch.object(a,"quiz",return_value="What is DNA?") as quiz:
            reply=self.finish(a.start("Quiz me",step["context"]))
            quiz.assert_called_once_with("biology")
            self.assertIn("DNA",reply["answer"])
        self.assertFalse(s.panel({}))
    def test_quiz_fallback(self):
        with patch("urllib.request.urlopen",side_effect=OSError()):
            self.assertIn("physics",a.quiz("physics"))
