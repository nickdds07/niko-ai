import unittest

class Regression(unittest.TestCase):
    def test_saved(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import io, json, niko

        def chat(question):
            payload=json.dumps(dict(saved=["My project is called Orion"],messages=[dict(role="user",content=question)])).encode()
            result=[]
            req=SimpleNamespace(path="/chat",headers={"Host":niko.host,"Origin":"http://"+niko.host,"Content-Type":"application/json","Content-Length":str(len(payload))},rfile=io.BytesIO(payload),send=lambda *a,**kw:result.append(a))
            niko.Handler.do_POST(req)
            assert result

        with patch.object(niko.websearch,"lookup",return_value=("Report",[])) as lookup:
            chat("Recent news for NASA")
            lookup.assert_called_once_with("Recent news for NASA")
        with patch.object(niko,"ollama",return_value={"message":{"content":"Orion"}}) as model:
            chat("What is my project called?")
            assert "Orion" in model.call_args.args[1]["messages"][0]["content"]
        print("Saved details stayed out of web queries and reached local chat.")
