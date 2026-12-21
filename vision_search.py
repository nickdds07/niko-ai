"""Compare selected pixels locally. Only user-reviewed keywords leave this PC."""
import io,json,re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote_plus,urlsplit
from PIL import Image,ImageChops,ImageStat
import screen_view
import websearch as web

def signature(img):
    rgb=img.convert("RGB").resize((48,48),Image.Resampling.LANCZOS)
    return rgb,img.width/img.height

def matches(left,right):
    a,ar=left
    b,br=right
    if abs(ar/br-1)>.06: return False
    if min(max(ImageStat.Stat(pic).stddev) for pic in (a,b))<20:return False
    diff=ImageStat.Stat(ImageChops.difference(a,b))
    return max(diff.mean)<6 and max(diff.rms)<13

def archive(query,reference,collect=False):
    url="https://images-api.nasa.gov/search?media_type=image&page_size=12&q="+quote_plus(query)
    try:
        items=json.loads(web.fetch(url))["collection"]["items"][:12]
    except (OSError,ValueError,KeyError,TypeError):return []
    def compare(item):
        try:
            meta=item["data"][0]
            asset=meta["nasa_id"]
            if not re.fullmatch(r"[A-Za-z0-9._-]+",asset):return
            thumb=next(x["href"] for x in item["links"] if x["rel"]=="preview")
            if not thumb.startswith("https://images-assets.nasa.gov/image/"):return
            with Image.open(io.BytesIO(web.fetch(thumb)),formats=["JPEG","PNG"]) as pic:
                if pic.width*pic.height>4000000:return
                candidate=signature(pic)
                if not collect and not matches(reference,candidate):return
            if collect:
                import base64
                return dict(pixels=base64.b64encode(candidate[0].tobytes()).decode(),ratio=candidate[1],
                            url="https://images.nasa.gov/details/"+asset,title=web.clean(meta["title"])[:130],
                            date=meta.get("date_created","")[:10])
            return dict(name="NASA Image Library",url="https://images.nasa.gov/details/"+asset,
                        excerpt=web.clean(meta["title"])[:130]+" \u00b7 "+meta.get("date_created","")[:10],
                        detail=web.clean(meta.get("description",""))[:380].rsplit(" ",1)[0]+"..." if len(web.clean(meta.get("description","")))>380 else web.clean(meta.get("description","")))
        except (OSError,ValueError,KeyError,TypeError,StopIteration,IndexError,Image.DecompressionBombError):
            return None
    with ThreadPoolExecutor(5) as pool:
        return [x for x in pool.map(compare,items) if x][:(12 if collect else 2)]

def topic(value):
    if not isinstance(value,str): raise ValueError()
    query=" ".join(value.split())
    if not 2<=len(query)<=90 or not re.fullmatch(r"[\w .'-]+",query) or web.PRIVATE.search(re.sub(r"(?i)\bartemis i\b","Artemis",query)) or re.search(r"\d{7,}|[a-z0-9]{28,}",query,re.I):
        raise ValueError()
    return query

def lookup(data):
    if not isinstance(data,dict): raise ValueError()
    query=topic(data.get("query"))
    nasa=bool(re.search(r"\b(?:nasa|artemis|rocket|rockets|spacecraft|liftoff|orion|sls|astronaut|spacex|falcon|starship|saturn v)\b",query,re.I))
    reference=None
    if nasa and data.get("image"):
        import base64
        with Image.open(io.BytesIO(base64.b64decode(screen_view.prepare(data["image"])))) as pic:
            reference=signature(pic)
    with ThreadPoolExecutor(3) as pool:
        images=pool.submit(archive,query,reference) if reference else None
        news=pool.submit(web.headlines,query)
        general=pool.submit(web.general,query)
    def rows(future):
        try:
            result=future.result()
            return [dict(name=name,url=url,excerpt=text) for name,url,text in result[1]
                    if web.safe(url)] if result else []
        except (OSError,ValueError,TypeError,IndexError):return []
    return dict(query=query,matches=images.result() if images else [],
                news=rows(news),context=rows(general)[:2])

def local_match(encoded):
    """Strict near-duplicate test against small local reference images."""
    import base64
    from pathlib import Path
    path=Path(__file__).with_name("nasa-reference.json")
    if not path.is_file():return None
    with Image.open(io.BytesIO(base64.b64decode(screen_view.prepare(encoded)))) as pic:
        reference=signature(pic)
    for item in json.loads(path.read_text(encoding="utf8")):
        if not item["url"].startswith("https://images.nasa.gov/details/"):continue
        preview=Image.frombytes("RGB",(48,48),base64.b64decode(item["pixels"]))
        if matches(reference,(preview,item["ratio"])):
            return {k:item[k] for k in ("url","title","date")}
    return None
