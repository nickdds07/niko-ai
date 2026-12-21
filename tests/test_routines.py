import tempfile,unittest
from pathlib import Path
from unittest.mock import patch,call
import routines as r

class Routines(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(r.schedule,"DB",Path(temp.name)/"temp.sqlite"))
        self.execute=self.enterContext(patch.object(r.desktop,"execute",return_value="Done."))
    def test_study(self):
        for phrase in ("Run my study routine.","Get my computer ready for studying.","Study mode"):
            self.assertIn("45 minutes",r.respond(phrase))
        self.assertEqual(self.execute.call_args_list,[call("spotify")]*3)
    def test_order(self):
        text=r.respond("Open Spotify, lower the volume by one step, then start a five-minute timer")
        self.assertEqual(self.execute.call_args_list,[call("spotify"),call("down")])
        self.assertIn("Timer set",text)
    def test_reject(self):
        for bad in ["Open Spotify and run cmd","Open Spotify and start a timer for zero minutes","Open Spotify and delete everything"]:
            self.assertIn("Nothing ran",r.respond(bad))
        self.execute.assert_not_called()
    def test_no_inference(self):
        for q in ["Do not open Spotify and raise volume","Tell me how to open Spotify and start a timer","Set a timer for one hour and ten minutes","Stop my focus routine","Niko shut down","Go to sleep"]:
            self.assertIsNone(r.respond(q))
        self.execute.assert_not_called()
    def test_storage(self):
        r.manage("save","Focus","Open Spotify, then show my reminders")
        self.assertIn("Done",r.respond("Run my focus routine"))
        r.manage("save","Focus","Open Downloads")
        r.respond("Start my focus routine")
        self.execute.assert_called_with("downloads")
        r.manage("delete","focus")
        self.assertNotIn("focus",r.saved())
    def test_error(self):
        self.execute.side_effect=OSError
        self.assertIn("Stopped at step 1",r.respond("Open Spotify and raise volume"))
        self.execute.assert_called_once()

    def test_narrate(self):
        step=r.respond("Get my computer ready for studying.",True)
        try:
            self.assertEqual(step["answer"],"Opening Spotify.")
            self.execute.assert_not_called()
            used=step["ticket"]
            step=r.advance(used)
            self.execute.assert_called_once_with("spotify")
            self.assertIn("expired",r.advance(used)["result"])
            self.assertEqual(step["answer"],"Starting a timer for 45 minutes.")
            self.assertIn("no matching",r.schedule.command("list timers"))
            step=r.advance(step["ticket"])
            self.assertEqual(step["answer"],"Checking your reminders.")
            self.assertIn("1 scheduled",r.schedule.command("list timers"))
            step=r.advance(step["ticket"])
            self.assertEqual(step,{"result":"You have no reminders scheduled."})
        finally:
            r.advance(step.get("ticket"),True)

    def test_cancel(self):
        step=r.respond("Open Spotify and raise volume",True)
        r.advance(step["ticket"],True)
        self.assertIn("expired",r.advance(step["ticket"])["result"])
        self.execute.assert_not_called()

    def test_narrated_failure(self):
        self.execute.side_effect=["Opening Spotify.",OSError()]
        step=r.respond("Open Spotify and lower volume then open downloads",True)
        step=r.advance(step["ticket"])
        self.assertIn("Stopped at step 2",r.advance(step["ticket"])["result"])
        self.assertEqual(self.execute.call_count,2)

    def test_homework_uses_current_study(self):
        r.manage("save","study","Check CPU usage, then show my reminders")
        for phrase in ("Homework mode.", "Niko, set up for homework mode", "Start home work mode", "Hey Niko, switch to homework mode"):
            self.assertEqual(r.respond(phrase),r.respond("Study mode"))
        self.assertEqual(self.execute.call_args_list,[call("cpu")]*8)
        self.assertIsNone(r.respond("Explain my homework"))
        self.assertIsNone(r.respond("Do not start homework mode"))

    def test_briefing(self):
        from datetime import datetime,timedelta
        now=datetime(2026,12,20,11)
        with r.schedule.store() as db:
            for name,hours,repeat in [("work out",27,"daily"),("review notes",2,""),("call Sam",2,"weekdays")]:
                db.execute("insert into jobs(kind,label,due,repeat) values('reminder',?,?,?)",
                           (name,(now+timedelta(hours=hours)).timestamp(),repeat))
            db.execute("insert into jobs(kind,label,due,repeat) values('alarm','Alarm',?,'')",(now.timestamp(),))
        result=r.reminder_briefing(now)
        self.assertEqual(result.splitlines(),["You have 3 reminders.","Review notes, today at 1 PM.",
            "Call Sam, today at 1 PM, every weekday.","Work out, tomorrow at 2 PM, every day."])
        for prompt in ["Homework mode","Niko let's study","Read all my reminders"]:
            step=r.respond(prompt,True)
            while "ticket" in step:step=r.advance(step["ticket"])
            lines=step["result"].splitlines()
            self.assertEqual(len(lines),4)
            self.assertEqual([line.split(",")[0] for line in lines[1:]],["Review notes","Call Sam","Work out"])
        self.assertEqual(len(self.execute.call_args_list),2)
        self.assertNotIn("Call Sam",r.schedule.command("list reminders"))

    def test_long_list(self):
        r.schedule.command("Remind me to review failed tests in five minutes")
        self.assertIn("one reminder.",r.respond("read all my reminders"))
        with r.schedule.store() as db:
            for i in range(50):
                db.execute("insert into jobs(kind,label,due,repeat) values('reminder',?,?,'')",
                           ("Task number "+str(i),r.time.time()+600+i))
        lines=r.respond("Read all of my reminders").splitlines()
        self.assertEqual(len(lines),52)
        self.assertIn("Task number 49",lines[-1])
        self.assertTrue(all(len(line)<1200 for line in lines))
        self.execute.assert_not_called()
