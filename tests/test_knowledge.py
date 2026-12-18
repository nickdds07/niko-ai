import unittest

class Regression(unittest.TestCase):
    def test_knowledge(self):
        from knowledge import wins, lookup
        assert len(wins)==32 and sorted(sum(wins.values(),[]))==list(range(1,61))
        for team, count in [('Broncos',3),('Bills',0),('Eagles',2),('Seahawks',2),('Patriots',6)]:
            answer, label, source = lookup(f'How many Super Bowls have the {team} won?')
            assert f'won {count} ' in answer and source.startswith('https://')
        assert '32, 33 and 50' in lookup('how many superbowl wins do the broncos have')[0]
        assert '1.7B' in lookup('What AI model do you use?')[0]
        assert lookup('Who won the Broncos game?') is None
        assert 'won 3' not in lookup('How many Super Bowls have the Broncos won since 2020?')[0]
