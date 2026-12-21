import unittest
import system_health as h

class Monitor(unittest.TestCase):
    def test_routes(self):
        for phrase,kind in [
            ("Why is my computer running slowly?","slow"),
            ("Show me the system monitor","panel"),
            ("How hot is my GPU?","temp"),
            ("What is my G.P.U. usage?","gpu"),
            ("Which program is using the most CPU?","cpuApps"),
            ("What's using the most memory?","ramApps"),
            ("How much RAM am I using?","ram"),
            ("Explain a CPU using a kitchen analogy.",None),
            ("What is a GPU?",None),
            ("Remind me to check CPU usage",None),
            ("How much R.A.M. am I using?","ram"),
            ("Show me the system, Monata.","panel"),
            ("Open Spotify",None)]:
            self.assertEqual(h.intent(phrase),kind,phrase)

    def test_no_invented_reading(self):
        self.assertIn("unavailable",h.reply("temp",dict(temp=None)))
        self.assertIn("pinpoint",h.reply("slow",dict(cpu=12,ram=50,gpu=None)))

    def test_pressure(self):
        d=dict(cpu=90,ram=60,cpuApps=[dict(name="Example",cpu=50)])
        self.assertIn("Example",h.reply("slow",d))
        d.update(ram=91,ramApps=[dict(name="Browser",ram=8192)])
        self.assertIn("Browser",h.reply("slow",d))
if __name__=="__main__": unittest.main()
