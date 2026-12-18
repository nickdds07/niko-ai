"""Route weather independently of general web search, without guessing location."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CITY = re.compile(r"[\wÀ-ž][\wÀ-ž .,'’-]{0,75}",re.UNICODE)
def valid_city(value):
    return (CITY.fullmatch(value) and len(value.split())<=7 and not re.search(
        r"\d|\b(?:my|me|here|nearby|like|outside|report|forecast|location|home|area|password|address|ignore|never mind|cancel|thanks|forget|instead|please|you|what|how|weather|tomorrow|today|right now|tell|stop|yes|no)\b",value,re.I))

def parse(text):
    q=text.lower().strip(" .?!").replace("’","'")
    q=re.sub(r"^(?:hey[, ]+)?ni[ck]o[, ]+","",q)
    if not re.search(r"\b(weather|forecast|temperature|how (?:hot|cold|warm) is it|will it rain|is it raining)\b",q):
        return None
    if re.search(r"\b(?:convert|explain|define|climate|historical|history|boiling|body|processor|cpu|gpu|oven|cooking|water|meaning|weathering)\b",q):
        return None
    if re.search(r"\b(?:yesterday|last week|next week|weekend|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",q):
        return "unsupported",""
    day="tomorrow" if "tomorrow" in q else "now" if re.search(r"\b(now|currently|current|temperature|is it raining)\b",q) else "today"
    q=re.sub(r"\b(?:today|tomorrow|tonight|right now|currently|now|please|this morning|this afternoon|this evening)\b","",q)
    q=" ".join(q.split()).strip(" ,")
    match=re.search(r"\b(?:in|for|at|around|like in) (.+)$",q)
    city=match.group(1) if match else ""
    if not city:
        before=re.fullmatch(r"(.+?) (?:weather|forecast)",q)
        if before and not re.search(r"\b(?:the|what|s|tell|me|give|check|local|how|current|a|is|like|get|show|can|my|weather)\b",before.group(1)):
            city=before.group(1)
    if not city and q.startswith("weather "): city=q[8:]
    return day,city if valid_city(city) else ""

def observation_time(stamp, now, latest=False):
    try:
        raw=datetime.strptime(f"{now.year} "+stamp.rsplit(" ",1)[0],"%Y %d %b %I:%M %p").replace(tzinfo=now.tzinfo)
        if raw-now>timedelta(days=300): raw=raw.replace(year=now.year-1)
        return raw if timedelta(minutes=-10)<=now-raw<=timedelta(hours=24 if latest else 3) else None
    except ValueError:
        return None

def report(place,day,load):
    lat,lon=place["latitude"],place["longitude"]
    location=", ".join(filter(None,[place["name"],place.get("admin1"),place.get("country_code")]))
    try:
        now=datetime.now(ZoneInfo(place["timezone"]))
    except (KeyError,ZoneInfoNotFoundError):
        return None
    target=now.date()+timedelta(days=day=="tomorrow")
    label=target.strftime("%A, %B %d")
    if place.get("country_code")=="US":
        url=f"https://forecast.weather.gov/MapClick.php?lat={lat}&lon={lon}"
        data=load(url+"&FcstType=json")
        current=data.get("currentobservation",{})
        lines=[]
        if day!="tomorrow" and observation_time(current.get("Date",""),now,day=="now") and str(current.get("Temp","")).lstrip("-").isdigit():
            condition=current.get("Weather","")
            prefix=condition+", " if condition not in ("","NA","N/A") else ""
            lines.append(f'{prefix}{current["Temp"]} degrees Fahrenheit, observed {current["Date"]}.')
        if day!="now":
            periods=data["time"]
            for i,stamp in enumerate(periods["startValidTime"]):
                if datetime.fromisoformat(stamp).date()!=target: continue
                name=periods["startPeriodName"][i]
                if name=="Overnight": continue
                desc=data["data"]["text"][i]
                if desc:
                    prefix="Tonight, " if "night" in name.lower() else ""
                    lines.append(prefix+desc.split(". ")[0].rstrip(".")+".")
                if len(lines)>=2: break
        if not lines: return None
        if day=="now": label="Latest available observation"
        text=f'{location}. {label}. '+" ".join(lines)
        return text,[("National Weather Service",url,text)]
    url=f"https://wttr.in/{lat},{lon}"
    data=load(url+"?format=j1")
    forecast=next((v for v in data["weather"] if v["date"]==target.isoformat()),None)
    if day=="now":
        current=data["current_condition"][0]
        stamp=current.get("localObsDateTime")
        if stamp:
            when=datetime.strptime(stamp,"%Y-%m-%d %I:%M %p").replace(tzinfo=now.tzinfo)
        else:
            utc=now.astimezone(timezone.utc)
            when=datetime.combine(utc.date(),datetime.strptime(current["observation_time"],"%I:%M %p").time(),timezone.utc)
            if when>utc+timedelta(minutes=10): when-=timedelta(days=1)
        if not timedelta(minutes=-10)<=now-when<=timedelta(hours=24): return None
        text=f'{location}. Latest available observation. {current["weatherDesc"][0]["value"]}, {current["temp_C"]} degrees Celsius. Observed {when.astimezone(now.tzinfo):%b %d at %H:%M} local time.'
    elif forecast:
        text=f'{location}. {label}. High {forecast["maxtempC"]} and low {forecast["mintempC"]} degrees Celsius.'
    else: return None
    return text,[("wttr.in",url,text)]
