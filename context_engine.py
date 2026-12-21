"""Short-lived local follow-ups and structured public NFL lookups."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
import json,re
import websearch as web

TEAMS=dict(zip("cardinals falcons ravens bills panthers bears bengals browns cowboys broncos lions packers texans colts jaguars chiefs raiders chargers rams dolphins vikings patriots saints giants jets eagles steelers 49ers seahawks buccaneers titans commanders".split(),
               "ari atl bal buf car chi cin cle dal den det gb hou ind jax kc lv lac lar mia min ne no nyg nyj phi pit sf sea tb ten wsh".split()))
BASE="https://site.api.espn.com/apis/site/v2/sports/football/nfl/"
CORE="https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/"
DEN="https://www.denverbroncos.com/team/depth-chart/depth-chart-main"
ERRORS=(OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError)

def read_team(team,endpoint):
    data=json.loads(web.fetch(BASE+"teams/"+TEAMS[team]+"/"+endpoint))
    stamp=datetime.fromisoformat(data["timestamp"].replace("Z","+00:00"))
    age=datetime.now(timezone.utc)-stamp
    if not -timedelta(minutes=10)<=age<=timedelta(hours=36):raise ValueError("old feed")
    if not data["team"]["displayName"].lower().endswith(" "+team):raise ValueError("team mismatch")
    return data

def player(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z.' -]{2,58}",name) or " " not in name:
        raise ValueError("invalid player")
    return name

def depth(team,backup):
    data=read_team(team,"depthcharts")
    groups=[d["positions"]["qb"]["athletes"] for d in data["depthchart"] if "qb" in d["positions"]]
    index=int(backup)
    names={player(group[index]["displayName"]) for group in groups}
    if len(names)!=1:raise ValueError("unclear order")
    name=names.pop()
    source="ESPN"
    url="https://www.espn.com/nfl/team/depth/_/name/"+TEAMS[team]
    if team=="broncos":
        try:
            page=web.fetch(DEN).decode("utf8")
            row=re.search(r">\s*QB\s*</td>(.*?)</tr>",page,re.S|re.I)
            listed=[web.clean(x) for x in re.findall(r"<td\b[^>]*>(.*?)</td>",row[1],re.S|re.I)]
            official=player(listed[index])
        except ERRORS:pass
        else:
            if official!=name:
                return "The Denver and ESPN depth charts disagree. I can't confirm the order.",[
                    ("Denver Broncos",DEN,"Team depth chart"),("ESPN",url,"ESPN depth chart")]
            source,url="Denver Broncos",DEN
    place="second" if backup else "first"
    line=f"The {data['team']['displayName']} list {name} {place} at quarterback on the depth chart."
    return line,[(source,url,line)]

def last_game(team):
    data=read_team(team,"schedule")
    tid=str(int(data["team"]["id"]))
    games=[g for g in data["events"] if g["competitions"][0]["status"]["type"]["completed"] is True]
    game=max(games,key=lambda g:g["date"])
    gid=str(int(game["id"]))
    stamp=datetime.fromisoformat(game["date"].replace("Z","+00:00")).astimezone()
    if stamp.timestamp()>datetime.now().timestamp():raise ValueError("future game")
    url=CORE+f"events/{gid}/competitions/{gid}/competitors/{tid}/roster"
    roster=json.loads(web.fetch(url))["entries"]
    ids=[str(x["playerId"]) for x in roster if x.get("starter") is True and
         x.get("position",{}).get("$ref","").split("?")[0].endswith("/positions/8")]
    if len(ids)!=1:raise ValueError("missing starter")
    summary=json.loads(web.fetch(BASE+"summary?event="+gid))
    names={player(a["athlete"]["displayName"]) for side in summary["boxscore"]["players"]
           if str(side["team"]["id"])==tid for stat in side["statistics"] if stat["name"]=="passing"
           for a in stat["athletes"] if str(a["athlete"]["id"])==ids[0]}
    if len(names)!=1:raise ValueError("starter not verified in box score")
    date=stamp.strftime("%B %d, %Y")
    line=f"{names.pop()} started at quarterback for the {data['team']['displayName']} in the latest completed game I found, on {date}."
    return line,[("ESPN game record","https://www.espn.com/nfl/boxscore/_/gameId/"+gid,line)]

def football(q,previous=None):
    q=web.public_topic(q).replace("quarter back","quarterback").replace("q b","qb").replace("forty niners","49ers")
    if web.PRIVATE.search(q) or re.search(r"\b(?:never|not|dont|don't|without|offline|private|stop|no)\b",q):return
    q=re.sub(r"^(?:back to (?:football|the game)|about the game) +","",q)
    found=[t for t in TEAMS if re.search(r"\b"+t+r"\b",q)]
    qb=re.search(r"\b(?:quarterbacks?|qbs?)\b",q)
    if not found and qb and re.search(r"\bdenver\b",q):found=["broncos"]
    if len(found)>1 or (qb and re.search(r"\b(?:state|boise|college|ncaa|fantasy)\b",q)):return
    previous=previous if isinstance(previous,dict) else {}
    prior=previous.get("team")
    follow=isinstance(prior,str) and prior in TEAMS
    if follow and re.fullmatch(r"(?:and |how about |what about )(?:the )?(?:denver )?(?:"+"|".join(TEAMS)+")",q):
        return found[0],previous.get("kind") if previous.get("kind") in ("depth","backup","last","both") else "depth"
    if not found and follow and re.fullmatch(r"(?:and |what about )?(?:who(?:s|'s| is| was)? (?:their |the |his )?|the |their |his )?(?:backup(?: qb| quarterback)?|starter|started (?:in )?(?:the |their )?last game|last game|quarterback|qb)",q):
        found=[prior]
    if not found or (not qb and not ("started" in q or (follow and re.search(r"\b(?:backup|starter|last game)\b",q)))):return
    if re.search(r"\b(?:how much|how many|why|where|rank|cost|paid|passer rating|best|worst|number|first ever|19\d\d|20\d\d|draft|signed|trade|injur\w*|stats?|yards?|salary|wins?|touchdowns?|contract|played for|next|tomorrow|history|before|former|predictions?|will|tonight|tonights|season|retired|college|age|super bowl|news)\b",q):return
    if not re.search(r"\b(?:who|whos|which|what|whats|current|latest|starting|starter|backup|most recent|last game|qb|quarterback)\b",q):return
    if re.search(r"\blast game\b|\bstarted\b|\bmost recently started\b",q):kind="last"
    elif "backup" in q or "second string" in q:kind="backup"
    elif re.search(r"\b(?:most recent|latest|last|recently)\b",q):kind="both"
    else:kind="depth"
    return found[0],kind

def sports_answer(team,kind):
    def resolve(part):
        try:return last_game(team) if part=="last" else depth(team,part=="backup")
        except ERRORS:
            item="the last game's starting quarterback" if part=="last" else "the quarterback depth chart"
            return f"I couldn't verify {item} for the {team.title()}.",[]
    if kind=="both":
        with ThreadPoolExecutor(2) as workers:parts=list(workers.map(resolve,["depth","last"]))
    else:parts=[resolve(kind)]
    return " ".join(p[0] for p in parts),[s for p in parts for s in p[1]]

def diagnostic(question,previous):
    if not isinstance(previous,dict):return
    key=previous.get("metric")
    if key not in ("cpu","ram"):return
    if not re.fullmatch(r"(?:why (?:is|was) (?:it|that) (?:that |so )?high|what(?:s|'s| is) (?:using|causing) (?:it|that|the most|so much)|is that (?:high|normal)|check (?:it )?again)",question.lower().strip(" .?!")):return
    import system_health as health
    sample=health.measure(key+"Apps")
    label="CPU" if key=="cpu" else "Memory"
    return f"{label} usage is now {sample[key]} percent. "+health.reply(key+"Apps",sample)+" This snapshot can't establish the earlier cause."
