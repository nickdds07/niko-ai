import unittest
from unittest.mock import patch
import desktop

class Controls(unittest.TestCase):
    def test_commands(self):
        for text,key in [
            ("Hey Niko, open Spotify.", "spotify"),("Launch VS Code","code"),
            ("Open Visual Studio Code","code"),("Open my Downloads folder","downloads"),
            ("Turn the volume down","down"),("Volume up","up"),
            ("Take a screenshot","capture"),("What's my current CPU usage?","cpu")]:
            self.assertEqual(desktop.identify(text),key)
        for text in ["do not open Spotify","open Spotify and take a screenshot","open cmd","erase files"]:
            self.assertIsNone(desktop.identify(text))

    @patch("desktop.execute")
    def test_repeat(self,run):
        for command, key in [("Close Spotify","close_spotify"),("Turn volume up","up"),
                ("Take a screenshot","capture"),("Open Spotify","spotify"),
                ("Open my Downloads folder","downloads"),("Open VS Code","code")]:
            for count in (1,2):
                desktop.run_command(command)
                run.assert_called_with(key)
                self.assertEqual(run.call_count,count)
            run.reset_mock()
        for command in ("Do not close Spotify","close spotify and open cmd","close everything"):
            self.assertIsNone(desktop.run_command(command))
        run.assert_not_called()

    @patch("desktop.subprocess.run")
    def test_spotify_close(self,run):
        for status,expected in [("closed","closed the Spotify window"),("absent","already closed"),
                ("background","background"),("open","couldn’t confirm")]:
            run.return_value.stdout = status
            self.assertIn(expected,desktop.run_command("Hey Niko, close Spotify please."))
        self.assertIn("CloseMainWindow",run.call_args.args[0][-1])

    @patch("desktop.os.startfile")
    def test_open(self,start):
        desktop.execute("spotify")
        self.assertIn("Spotify",start.call_args.args[0])

    def test_volume(self):
        from unittest.mock import Mock
        for command, key in [("Raise volume by one step","up"),
                ("Niko, lower the volume by 1 step.","down"),
                ("What is my volume?","volume")]:
            self.assertEqual(desktop.identify(command),key)
        endpoint = Mock()
        endpoint.GetMasterVolumeLevelScalar.side_effect = [.74,.76,.76,.74,.74,.74,.74]
        endpoint.GetMute.return_value = False
        self.assertIn("74 to 76",desktop.volume_action(endpoint,"up"))
        self.assertIn("76 to 74",desktop.volume_action(endpoint,"down"))
        self.assertIn("stayed",desktop.volume_action(endpoint,"up"))
        endpoint.GetMute.return_value = True
        self.assertIn("muted",desktop.volume_action(endpoint,"volume"))
        self.assertEqual(endpoint.VolumeStepUp.call_count,2)
        endpoint.VolumeStepDown.assert_called_once_with(None)
    @patch("desktop.known_folder")
    @patch("PIL.ImageGrab.grab")
    def test_capture(self,grab,folder):
        desktop.execute("capture")
        grab.return_value.save.assert_called_once()

if __name__=="__main__":
    unittest.main()
