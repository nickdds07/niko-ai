import unittest

class Regression(unittest.TestCase):
    def test_conversation(self):
        from conversation import follow_up

        for question in ("How does that affect AMD?", "Explain that", "Why does that matter?", "What does this mean for gamers?"):
            assert follow_up(question, "NVIDIA")==("analysis",None)
            assert follow_up(question,None)==(None,None)
        assert follow_up("What about AMD?", "NVIDIA")==("search","news about amd")
        for question in ("What about my address?", "What about you?", "What about me?", "What about my password?", "What about a@b.com?", "Open Spotify", "Niko shut down", "How tall is Mount Everest?"):
            assert follow_up(question, "NVIDIA")== (None,None)
        print("Follow-up tests passed")

        from conversation import clarify,phrasing,quick_reply
        import desktop,websearch
        assert desktop.identify(phrasing("Would you mind opening Spotify?"))=="spotify"
        assert desktop.identify(phrasing("Would you mind not opening Spotify?")) is None
        assert follow_up("Could you break that down for me?", "NVIDIA")==("analysis",None)
        assert follow_up("And AMD?", "NVIDIA")==("search","news about amd")
        assert websearch.news_intent(phrasing("Could you fill me in on the latest news about NASA?"))==("NASA",False)
        for prompt,item in [("Set an alarm","alarm"),("Start a timer","timer"),("Remind me to stretch","remind me to stretch")]:
            assert clarify(prompt,None)[0]==item
            assert clarify("Never mind",item)[1]
            assert clarify("Tell me a joke",item)==(None,None)
        assert quick_reply("Thanks, Niko!")=="You're welcome!"
        assert not quick_reply("Thanks, could you check the weather?")
        print("Indirect requests and clarification passed")

        import io,json,niko
        from unittest.mock import Mock,patch
        from types import SimpleNamespace
        history=[]
        for i in range(10):
            history.extend([dict(role="user",content=f"Question {i}"),dict(role="assistant",content=f"Reply {i}")])
        history.append(dict(role="user",content="Could you explain the first answer?"))
        body=json.dumps(dict(messages=history)).encode()
        req=SimpleNamespace(path="/chat",headers={"Host":niko.host,"Origin":"http://"+niko.host,"Content-Type":"application/json","Content-Length":str(len(body))},rfile=io.BytesIO(body),send=Mock())
        with patch.object(niko,"ollama",return_value={"message":{"content":"Test"}}) as model:
            niko.Handler.do_POST(req)
            assert model.call_args.args[1]["messages"][1:]==history
        print("Ten short exchanges reached the model request")
