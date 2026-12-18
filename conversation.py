"""Resolve short follow-ups without sending conversation history to search providers."""
import re
import websearch

def follow_up(question, topic):
    if not isinstance(topic,str) or not topic or len(topic)>200:
        return None,None
    q=question.lower().replace("\u2019","'").strip(" .!?")
    q=re.sub(r"^(?:and |but )?(?:(?:can|could|would) you )?(?:please )?","",q)
    q=re.sub(r" (?:for me|please)$","",q)
    if re.fullmatch(r"(?:break (?:this|that|it) down|put (?:this|that|it) in (?:plain english|simpler terms)|go on|say more|what about (?:that|it)|what happens next|what's the takeaway)",q):
        return "analysis",None
    if re.fullmatch(r"[Aa]nd [A-Z]{2,6}\??",question.strip()):
        q="what about "+q
    if re.match(r"^(?:how (?:does|will|would|could|might|did) (?:that|this|it) |what (?:does|would|could|will) (?:that|this|it) mean|why (?:does (?:that|it) matter|is (?:this|that) important)|(?:can you )?(?:explain|summarize|simplify|expand on|tell me more about) (?:that|this|it|the (?:story|article|headline))|tell me more$|why$|compare (?:it|them|that))",q):
        return "analysis",None
    match=re.fullmatch(r"(?:what about|how about|anything (?:new )?(?:on|for)|any (?:news|updates) (?:on|for)) (.+)",q)
    if not match: return None,None
    target=match[1]
    if target in ("it","that","them","this","me","you","today","tomorrow","yesterday","now"):
        return None,None
    if not re.fullmatch(r"[\w .'-]{1,70}",target) or re.search(r"\b(?:my|your|private|personal|mine|him|her|his|their|our|us|me|you)\b",target):
        return None,None
    query="news about "+target
    return ("search",query) if websearch.news_intent(query) else (None,None)

def phrasing(text):
    """Normalize direct requests only. Never infer actions from a previous answer."""
    q=re.sub(r"^(?:hey[ ,]+)?ni[ck]o[ ,]+","",text.strip(),flags=re.I)
    q=re.sub(r"^(?:um|uh|okay|ok)[ ,]+","",q,flags=re.I)
    m=re.fullmatch(r"(?:would|do) you mind (opening|closing|launching|setting|starting|turning|reminding|checking|showing|telling) (.+)",q,re.I)
    if m:
        verb=dict(opening="open",closing="close",launching="launch",setting="set",starting="start",turning="turn",reminding="remind",checking="check",showing="show",telling="tell")[m[1].lower()]
        q=verb+" "+m[2]
    return re.sub(r"^(?:(?:can|could|would) you )?(?:please )?fill me in on ","",q,flags=re.I)

def quick_reply(q):
    q=q.lower().strip(" .!?").removesuffix(", niko").removesuffix(" niko")
    if q in ("thanks","thank you","thanks a lot","thank you so much","cheers"):
        return "You're welcome!"
    if q in ("hi","hello","hey","hi there","hello there"):
        return "Hi! What can I help with?"
    if q in ("are you there","can you hear me"):
        return "I'm here. What's on your mind?"

def clarify(q,pending):
    """Ask once. Only complete a reminder, timer or alarm from a valid time answer."""
    import schedule_local as scheduler
    text=re.sub(r"^(?:(?:can|could|would) you )?(?:please )?","",q.strip(" .!?"),flags=re.I)
    if isinstance(pending,str) and re.fullmatch(r"(?:timer|alarm|remind me to .{1,160})",pending,re.I):
        if text.lower() in ("cancel","never mind","nevermind","forget it","stop"):
            return None,"Okay, nothing was scheduled."
        try:
            scheduler.parse_time(text,scheduler.datetime.now())
        except (ValueError,KeyError,OverflowError): pass
        else:
            if pending.startswith("remind me to "):
                prefix="" if re.match(r"^(in|at|today|tomorrow|every|daily|weekdays) ",text,re.I) else ("in " if re.search(r"(second|minute|hour|day)s?$",text,re.I) else "at ")
                return None,scheduler.command(pending+" "+prefix+text)
            return None,scheduler.command(pending+" "+text)
    if re.fullmatch(r"(?:set|start|create) (?:a )?timer",text,re.I):
        return "timer","How long should I set the timer for?"
    if re.fullmatch(r"(?:set (?:an? )?alarm|wake me up)",text,re.I):
        return "alarm","What time should I set the alarm for?"
    m=re.fullmatch(r"remind me to (.{1,160})",text,re.I)
    if m and not re.search(r"\b(?:at|in|for|on|when|every|today|tomorrow|daily|tonight|weekdays|next|after|before|later)\b|\d",m[1],re.I):
        return "remind me to "+m[1],"When should I remind you?"
    return None,None
