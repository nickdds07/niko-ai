"""Answer supported facts locally, without asking the language model to count."""
import json
import re
from pathlib import Path

# Game numbers, grouped by franchise (including former home cities).
wins = {
    "Packers":[1,2,31,45], "Jets":[3], "Chiefs":[4,54,57,58], "Colts":[5,41],
    "Cowboys":[6,12,27,28,30], "Dolphins":[7,8], "Steelers":[9,10,13,14,40,43],
    "Raiders":[11,15,18], "49ers":[16,19,23,24,29], "Commanders":[17,22,26],
    "Bears":[20], "Giants":[21,25,42,46], "Broncos":[32,33,50], "Rams":[34,56],
    "Ravens":[35,47], "Patriots":[36,38,39,49,51,53], "Buccaneers":[37,55],
    "Saints":[44], "Seahawks":[48,60], "Eagles":[52,59],
    "Bengals":[], "Bills":[], "Browns":[], "Cardinals":[], "Chargers":[],
    "Falcons":[], "Jaguars":[], "Lions":[], "Panthers":[], "Texans":[],
    "Titans":[], "Vikings":[]
}
source = "https://www.profootballhof.com/football-history/hall-of-famers-in-the-super-bowl"
def normalize(text):
    return re.sub(r"[^a-z0-9]+"," ",text.lower()).strip()

def lookup(question):
    q = normalize(question)
    q = re.sub(r"^(?:hey )?ni[ck]o ","",q)
    q = q.replace("superbowl","super bowl").replace("forty niners","49ers")
    if "super bowl" in q and re.search(r"\b(wins?|won|titles?|rings?|championships?)\b",q):
        teams = [name for name in wins if re.search(r"\b"+name.lower()+r"\b",q)]
        if len(teams)==1 and not re.search(r"\b(?:since|after|before|between|against|lost|losses|last|first|consecutive|straight|row|streak|quarterback|coach|most|in \d+|19\d\d|20\d\d)\b",q):
            name = teams[0]
            games = wins[name]
            count = len(games)
            numbers = ", ".join(str(n) for n in games)
            if count>1:
                numbers = numbers.rsplit(", ",1)[0]+" and "+str(games[-1])
            label = "Denver Broncos" if name=="Broncos" else name
            answer = f"The {label} have won {count} Super Bowl"+("s" if count!=1 else "")+"."
            if games:
                answer += " They won Super Bowl"+("s " if count>1 else " ")+numbers+"."
            return answer,"Pro Football Hall of Fame · Through Super Bowl 60",source
        if "how many" in q:
            return "I can check all-time Super Bowl wins for one NFL team at a time. Which team would you like?",None,None
    for item in json.loads(Path(__file__).with_name("facts.json").read_text(encoding="utf-8-sig")):
        if any(normalize(alias)==q for alias in item["questions"]):
            return item["answer"],item["source"],item.get("url")
    return None
