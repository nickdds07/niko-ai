import unittest

class Regression(unittest.TestCase):
    def test_reply(self):
        from niko import plain_reply
        assert plain_reply("Hi 👋🏽, Alex! 🇬🇧 👨‍👩‍👧‍👦") == "Hi, Alex!"
        assert plain_reply("❤️ 1️⃣") == "I'll stick to words."
        assert plain_reply("£42 + 3 = 45. Ελληνικά ©") == "£42 + 3 = 45. Ελληνικά ©"
        assert plain_reply("green🟢light") == "green light"
