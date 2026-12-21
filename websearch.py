"""Public lookups. Only query strings leave the machine, never the chat history."""
import knowledge, live_weather
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import html
import json
import re
import urllib.parse as parse
import urllib.request as request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

PREFIX = re.compile(r"^(?:hey[ ,]+)?(?:ni[ck]o[ ,]+)?(?:(?:can|could|would) you )?(?:please )?(?:search(?: (?:the )?(?:web|internet|online))?(?: for)?|look up|google|check online(?: for)?|find online)\b[\s,:-]*",re.I)
FACT = re.compile(r"^(?:who|when|where|which|how (?:many|much|far|tall|long|old|high|fast)|what(?:'s| is| was| are| were| year| country| city)|latest|current|weather|news|score)\b",re.I)
PRIVATE = re.compile(r"\b(?:you|your|my|our|me|i|we|us|password|secret|token|passcode|api key|address|account|email|phone number)\b|@|https?://|[a-z]:\\",re.I)
def public_topic(text):
    # Remove conversational wrappers before applying the privacy check.
    q=text.lower().replace("’","'").strip(" .?!")
    q=re.sub(r"\b(?:um+|uh+|erm+|please)\b|[,!?]"," ",q)
    q=" ".join(q.split())
    q=re.sub(r"^(?:hey )?ni[ck]o ","",q)
    q=re.sub(r"^(?:(?:can|could|would|will) you |do you (?:know|have) |have you (?:got|heard|seen) |i (?:want|would like) (?:to know )?|i'm looking for )","",q)
    q=re.sub(r"^(?:tell|show|give|read|get|find|bring|fetch) (?:me |us )?(?:about )?","",q)
    q=re.sub(r"\b(?:n[. -]*v[. -]*i[. -]*d[. -]*i[. -]*a|en vidia|n vidia|nvda)\b","nvidia",q)
    return q.removesuffix(" for me").strip()

def news_intent(text):
    """Return only the public subject and date restriction, never the full request."""
    if len(text)>200 or re.search(r"[@:/\\\n]",text): return None
    q=public_topic(text)
    if re.search(r"\b(?:don't|do not|never|no|not|cancel|without|private|stop)\b",q): return None
    q=re.sub(r"\bn[. -]*a[. -]*s[. -]*a\b","nasa",q)
    q=re.sub(r"\b(?:um+|uh+|erm+|please)\b|[,!?]"," ",q)
    q=" ".join(q.split())
    q=re.sub(r"^(?:hey )?ni[ck]o ","",q)
    q=re.sub(r"^(?:(?:can|could|would) you )?(?:(?:tell|show|give|read|get|find) (?:me |us )?(?:about )?|do you have |have you (?:got|heard) |is there )?","",q)
    q=re.sub(r"^(?:any|some) (?:of the )?", "", q)
    q=re.sub(r"^and he (?=updates?\b|news\b)","any ",q)
    today=bool(re.search(r"\btoday(?:'s|s)?\b",q))
    q=re.sub(r"\b(?:today(?:'s|s)?|recently|lately|right now|as of now|real time|currently|these days|this morning)\b"," ",q)
    q=" ".join(q.split())
    q=re.sub(r"^(?:what(?:'s|s| is| are| has)|whats|what) ","",q)
    q=re.sub(r"^(?:the |any |some |an |a )?","",q)
    q=re.sub(r"^update me on ","updates on ",q)
    kind=r"(?:news(?: stories)?|headlines?|updates?|stories|developments?|announcements?)"
    when=r"(?:(?:most )?recent|latest|current|breaking|newest|new)"
    prep=r"(?:about|with|on|for|from|at|regarding|around|in|out of)"
    match=re.fullmatch(rf"(?:(?:{when} )?{kind}|{when}|(?:been )?(?:going on|happening|happened|up)) {prep} (.+)",q)
    if match:
        topic=match[1]
    elif (match:=re.fullmatch(rf"(?:{when} )?{kind} (.+)",q)):
        topic=match[1]
    elif (match:=re.fullmatch(r"(.+?) (?:been up to|been doing|up to|announced|released|doing)",q)):
        topic=match[1]
    elif re.fullmatch(rf"(?:{when} )?(?:news|headlines|top stories)",q):
        topic="top stories"
    elif (match:=re.fullmatch(rf"(?:{when} )?(.+?) (?:{when} )?(?:news|headlines|updates)",q)):
        topic=match[1].removesuffix("'s")
    else:
        return None
    topic=topic.removesuffix(" for me").strip(" .")
    if not topic or PRIVATE.search(topic) or len(topic.split())>10: return None
    if re.search(r"\b(?:ignore|instead|forget|don't|never|not|no|this|that|it|him|her|them)\b",topic): return None
    return {"nasa":"NASA","nvidia":"NVIDIA"}.get(topic,topic),today

def recent(text):
    return bool(re.search(r"\b(?:currently|latest|recent(?:ly)?|current|today|right now|this week|as of now|real[ -]?time|lately|newest|up to date|live (?:results|scores?|updates?|coverage)|breaking|yesterday|tonight)\b",text,re.I))

def changing(q):
    return recent(q) or bool(re.search(
        r"\b(?:quarter ?backs?|qb|head coach|starting lineup|standings|roster|ceo|prime minister|president of|"
        r"market cap|stock price|exchange rate|market price|interest rates?|most up.to.date|"
        r"last game|last night|this season|this month|this year|who won|who leads|new release|"
        r"next launch|next game|live price|newest version|price of|now serving)\b",q,re.I))

def query_for(text, auto):
    text = text.strip().replace("’","'")
    match = PREFIX.match(text)
    if match:
        return text[match.end():].strip()
    if news_intent(text): return text
    q=public_topic(text)
    if len(q)>200 or PRIVATE.search(q) or re.search(r"\b(?:don't|do not|never|no|not|cancel|stop|private|offline|without searching)\b",q):
        return None
    if changing(q) or re.search(r"\b(?:stock price|exchange rate|scores?|headlines|news|market price)\b",q):
        return q
    if auto and FACT.search(q): return q
    return None

def fetch(url):
    req=request.Request(url,headers={"User-Agent":"NikoAI/0.7 personal desktop research assistant"})
    with request.urlopen(req,timeout=6) as response:
        if not response.url.startswith("https://"): raise ValueError("insecure endpoint")
        data=response.read(2500001)
        if len(data)>2500000: raise ValueError("oversize")
        return data

def clean(value):
    return " ".join(re.sub(r"<[^>]+>"," ",html.unescape(value or "")).split())

def safe(url):
    p=parse.urlsplit(url)
    return p.scheme=="https" and p.hostname and not p.username and len(url)<1500 and not re.search(r"[\s\\]",url)

def rss(url):
    data=fetch(url)
    if b"<!ENTITY" in data.upper(): raise ValueError("unexpected XML")
    return ET.fromstring(data).findall("./channel/item")

def words(text):
    ignore=set("a an the is of for in on at it and to from did do does has have what which are was were how many can tell me who when where far much about with that latest current s".split())
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+",text.lower()) if w not in ignore and len(w)>1}

def results(q):
    try:
        return rss("https://www.bing.com/search?format=rss&q="+parse.quote_plus(q))
    except (OSError,ValueError,ET.ParseError):
        return []

def general(q):
    terms=words(q)
    if not terms: return None
    compact=" ".join(w for w in q.split() if words(w))
    ranked=[]
    with ThreadPoolExecutor(2) as pool:
        for items in pool.map(results,dict.fromkeys([q,compact])):
            for item in items:
                url=item.findtext("link","")
                if not safe(url): continue
                domain=parse.urlsplit(url).hostname.removeprefix("www.")
                title=clean(item.findtext("title"))
                desc=clean(item.findtext("description"))
                overlap=terms & words(title+" "+desc)
                if len(overlap)<max(1,len(terms)*.75): continue
                if re.search(r"ignore (?:all|previous)|system prompt|download now|click here|sign in|log in",desc,re.I): continue
                priority=domain.endswith((".gov",".edu",".gov.uk","britannica.com","wikipedia.org","nfl.com","nasa.gov","espn.com","reuters.com","apnews.com"))
                if domain.endswith(("reddit.com","quora.com","facebook.com","youtube.com","pinterest.com","tiktok.com")): continue
                for line in re.split(r"(?<=[.!?])\s+",desc):
                    if not 25<=len(line)<=270 or line.endswith(("...","…","?")): continue
                    score=len(overlap)+len(words(line)&terms)+int(priority)*2
                    if re.search(r"\b(how many|how far|how old|what year)\b",q,re.I) and not re.search(r"\d",line): continue
                    ranked.append((score,domain,line,url))
    # Prefer excerpts sharing answer details with a separate publisher.
    def rank(row):
        score,domain,line,_ = row
        extra=words(line)-terms
        support=max((len(extra & words(other)) for _,site,other,_ in ranked
                     if site.split(".")[-2:]!=domain.split(".")[-2:]),default=0)
        return score+min(3,support)
    chosen=[]
    for score,domain,line,url in sorted(ranked,key=rank,reverse=True):
        if any(domain.split(".")[-2:]==s[0].split(".")[-2:] for s in chosen): continue
        chosen.append((domain,line,url))
        if len(chosen)==3: break
    if not chosen: return None
    return chosen[0][1],[(domain,url,line) for domain,line,url in chosen]

def weather(city,day="today"):
    places=json.loads(fetch("https://geocoding-api.open-meteo.com/v1/search?count=5&name="+parse.quote_plus(city.split(",")[0].strip()))).get("results",[])
    if "," in city:
        area=city.split(",",1)[1].strip().lower()
        places=[p for p in places if area in (p.get("admin1","").lower(),p.get("country","").lower(),p.get("country_code","").lower())]
    if not places: return None
    return live_weather.report(places[0],day,lambda url:json.loads(fetch(url)))

def weather_reply(day,city):
    if day=="unsupported": return "I can check current conditions, today or tomorrow. Please specify a day and city.",[]
    if not city: return "Which city should I check?",[]
    try:
        result=weather(city,day)
        if result: return result
    except (OSError,ValueError,IndexError,TypeError,KeyError):
        pass
    return "I couldn’t verify fresh weather for that location. Try a city and state or country.",[]

def feed_items(provider,topic):
    if provider=="bbc" and topic.lower() in ("world","technology","science"):
        section="science_and_environment" if topic.lower()=="science" else topic.lower()
        try:return rss("https://feeds.bbci.co.uk/news/"+section+"/rss.xml")
        except (ValueError,ET.ParseError,OSError):return []
    if provider=="section" and topic.lower() in ("world","technology","science"):
        try:return rss("https://news.google.com/rss/headlines/section/topic/"+topic.upper()+"?hl=en-US&gl=US&ceid=US:en")
        except (ValueError,ET.ParseError,OSError):return []
    term=parse.quote_plus(topic)
    url={
        "google":"https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q="+term+"+when:7d",
        "bing":"https://www.bing.com/news/search?format=rss&q="+term,
        "official":"https://blogs.nvidia.com/feed/",
    }[provider]
    try:
        return rss(url)
    except (ValueError,ET.ParseError,OSError):
        return []

def headlines(topic,today=False,section=False):
    providers=["bbc","section"] if section else ["google","bing"]
    if topic.lower()=="nvidia": providers.append("official")
    now=datetime.now().astimezone()
    articles=[]
    with ThreadPoolExecutor(len(providers)) as pool:
        feeds=pool.map(lambda p:feed_items(p,topic),providers)
        for provider,items in zip(providers,feeds):
            for item in items:
                try:
                    published=parsedate_to_datetime(item.findtext("pubDate","")).astimezone()
                    if not now-timedelta(days=7)<=published<=now: continue
                    if today and published.date()!=now.date(): continue
                    link=item.findtext("link","")
                    label=clean(item.findtext("source"))
                    if provider=="bbc":
                        if parse.urlsplit(link).hostname not in ("www.bbc.com","www.bbc.co.uk"):continue
                        label="BBC News"
                    if provider=="bing" and parse.urlsplit(link).hostname in ("www.bing.com","bing.com"):
                        link=parse.parse_qs(parse.urlsplit(link).query).get("url",[""])[0]
                        label=next((clean(n.text) for n in item if n.tag.endswith("}Source")),label)
                    if provider=="official":
                        if parse.urlsplit(link).hostname!="blogs.nvidia.com": continue
                        label="NVIDIA Blog"
                    if not safe(link): continue
                    label=label or parse.urlsplit(link).hostname
                    if label.lower() in {"facebook","instagram","youtube","tiktok","reddit","x","twitter"}: continue
                    title=clean(item.findtext("title")).removesuffix(" - "+label)
                    if not title: continue
                    terms=words(topic)
                    if not section and topic.lower()!="top stories" and terms and len(terms & words(label+" "+title))<max(1,len(terms)*.6): continue
                    articles.append((published,label,link,title,provider=="official"))
                except (ValueError,TypeError,OverflowError): continue
    sources=[]
    # Sort by publication time, keeping one direct company source when available.
    articles.sort(key=lambda a:(section and a[1]=="BBC News",a[0]), reverse=True)
    official=next((a for a in articles if a[4]),None)
    if official and articles.index(official)>2:
        articles.insert(2,articles.pop(articles.index(official)))
    for published,label,link,title,_ in articles:
        if any(label==s[0] or title==s[2].split(" · ")[0] for s in sources): continue
        sources.append((label,link,title+" · "+published.strftime("%b %d, %Y at %H:%M")))
        if len(sources)==3: break
    if sources:
        headline,stamp=sources[0][2].rsplit(" · ",1)
        return f"{sources[0][0]} reported on {stamp} local time. {headline}",sources

def scores(q):
    url="https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
    matches=[]
    for game in json.loads(fetch(url))["events"]:
        teams=game["competitions"][0]["competitors"]
        if not any(t["team"]["name"].lower() in q.lower() for t in teams) and "nfl" not in q.lower(): continue
        state=game["status"]["type"]
        line=", ".join(t["team"]["displayName"]+(" "+str(t["score"]) if state["state"]!="pre" else "") for t in teams)
        matches.append(line+". "+state["shortDetail"]+".")
    if matches:
        text=" ".join(matches[:2])
        return text,[("ESPN scoreboard","https://www.espn.com/nfl/scoreboard",text)]

def lookup(q):
    q=q.strip(" ?!.")
    if not q or len(q)>300: return "Please give me a short topic to search for.",[]
    try:
        news=news_intent(q)
        if news:
            topic,today=news
            result=headlines(topic,today)
            if result: return result
            if today: return "I couldn’t find matching headlines published today.",[]
            fallback=general(topic+" news")
            if fallback: return "I couldn't verify a recent publication date. I found only undated search results.",fallback[1]
            return "I couldn’t verify recent reporting on that topic.",[]
        intent=live_weather.parse(q)
        if intent: return weather_reply(*intent)
        if re.search(r"\bscores?\b",q,re.I) and ("nfl" in q.lower() or any(team.lower() in q.lower() for team in knowledge.wins)):
            result=scores(q)
        else:
            if changing(q):
                topic=re.sub(r"\b(?:who(?:s|'s)?|what(?:s|'s)?|is|are|the|currently|latest|most recent|current|today|right now|as of now|this week|newest)\b"," ",q,flags=re.I)
                topic=" ".join(topic.split())
                if not words(topic):return "What specific topic would you like me to check?",[]
                result=headlines(topic,today=bool(re.search(r"\btoday\b",q,re.I)))
                if result:
                    return "I couldn't confirm a direct answer. A related report may help. "+result[0],result[1]
                result=general(q)
                return "I couldn't verify a current answer from dated sources.",result[1] if result else []
            else:
                result=general(q)
                if result:return "An unverified search excerpt says, "+result[0],result[1]
        if result: return result
        return "I couldn't find a relevant result. Try a more specific question.",[]
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,IndexError):
        return "I couldn't check the live source. Please try again later.",[]
