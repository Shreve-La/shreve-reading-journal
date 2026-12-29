#!/usr/bin/env python3
"""Synchronize public reading data into an append-only history and edition metadata.
No authentication or credentials are needed for the public-source adapter.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
import time
from urllib.parse import urlparse, unquote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://www.shreve.ca/books-i-read/"
AGENT = "shreve-reading-journal/1.0 (+https://www.shreve.ca/books-i-read/)"
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}

def isbn_key(value):
    s = re.sub(r"[^0-9Xx]", "", str(value or "")).upper()
    if len(s) == 10 and s[:9].isdigit():
        digits = "978" + s[:9]
        return digits + str((-sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(digits)))%10)
    return s if len(s)==13 and s.isdigit() else ""

def original_cover(url):
    if not url: return ""
    parsed = urlparse(url)
    if parsed.hostname == "cdn.micro.blog" and parsed.path.startswith("/photos/"):
        parts = parsed.path.split("/",3)
        if len(parts)==4: return unquote(parts[3])
    return url

def fetch(url, limit=4_000_000):
    if urlparse(url).scheme != "https": raise ValueError("HTTPS required")
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as r:
        data=r.read(limit+1)
        if len(data)>limit: raise ValueError("Response too large")
        return data

class SourceParser(HTMLParser):
    """Read only the known public shelf, calendar payload, and annual template."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[]; self.gallery=[]; self.item=None; self.annual={}; self.calendar=[]; self.saw_calendar=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs); classes=(a.get("class") or "").split()
        inherited=self.stack[-1][1] if self.stack else {}
        context=dict(inherited)
        if a.get("id")=="reading-calendar-data":
            context["calendar"]=True; self.saw_calendar=True
        if a.get("id")=="rj-years": context["annual"]=True
        if context.get("annual") and a.get("data-rj-year"):
            context["year"]=a["data-rj-year"]
        if "bookshelf__item" in classes:
            self.item={"isbn":"","title":"","author":"","cover":""}; context["item"]=True
            context["item_root"]=True
        else: context.pop("item_root",None)
        if context.get("item") and self.item is not None:
            if tag=="a" and "/books/" in a.get("href","") and not self.item["isbn"]:
                self.item["isbn"]=a["href"].rstrip("/").split("/")[-1]
            if tag=="img" and not self.item["cover"]: self.item["cover"]=original_cover(a.get("src",""))
            if "bookshelf__title" in classes: context["field"]="title"
            if "bookshelf__author" in classes: context["field"]="author"
        if tag=="img" and context.get("annual") and context.get("year"):
            self.annual.setdefault(context["year"],[]).append({"title":a.get("alt",""),"cover":original_cover(a.get("src",""))})
        if tag not in VOID: self.stack.append((tag,context))
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID: self.handle_endtag(tag)
    def handle_endtag(self,tag):
        idx=next((i for i in range(len(self.stack)-1,-1,-1) if self.stack[i][0]==tag),None)
        if idx is None: return
        removed=self.stack[idx:]; del self.stack[idx:]
        if any(ctx.get("item_root") for _,ctx in removed) and self.item is not None:
            if isbn_key(self.item["isbn"]):
                self.gallery.append({k:v.strip() for k,v in self.item.items()})
            self.item=None
    def handle_data(self,data):
        if not self.stack:return
        ctx=self.stack[-1][1]
        if ctx.get("calendar"): self.calendar.append(data)
        if ctx.get("item") and ctx.get("field") and self.item is not None:
            self.item[ctx["field"]]+=data

def parse_source(html):
    p=SourceParser(); p.feed(html)
    if not p.saw_calendar or not p.gallery: raise ValueError("Published calendar or cover gallery missing; preserving archive.")
    raw=json.loads("".join(p.calendar))
    if not isinstance(raw.get("months"),list): raise ValueError("Unexpected calendar format")
    return {"gallery":p.gallery,"calendar":[b for m in raw["months"] for b in m.get("books",[])],"annual":p.annual}

def positive_pages(v):
    return v if type(v) is int and 0<v<=20000 else None

def lookup_pages(isbn):
    # Edition-specific lookup. Do not fall back to a different edition or a work-wide page count.
    try:
        edition=json.loads(fetch(f"https://openlibrary.org/isbn/{isbn}.json",1_000_000))
        ids={isbn_key(i) for i in edition.get("isbn_10",[])+edition.get("isbn_13",[])}
        if isbn not in ids:return None
        return positive_pages(edition.get("number_of_pages"))
    except Exception as exc:
        print(f"Edition lookup unresolved for {isbn}: {type(exc).__name__}")
        return None

def sample_color(url):
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS=25_000_000
        with Image.open(BytesIO(fetch(url))) as img:
            pixels=list(img.convert("RGBA").resize((24,24)).getdata())
        bins=Counter((r//32,g//32,b//32) for r,g,b,a in pixels if a>=230)
        if not bins:return None
        key,_=bins.most_common(1)[0]
        selected=[(r,g,b) for r,g,b,a in pixels if a>=230 and (r//32,g//32,b//32)==key]
        return "#"+"".join(f"{round(sum(p[i] for p in selected)/len(selected)):02x}" for i in range(3))
    except Exception as exc:
        print(f"Cover sample unavailable: {type(exc).__name__}")
        return None

def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default

def save(path, obj):
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n")
    tmp.replace(path)

def synchronize(source, history, metadata, corrections, *, online=False, today=None):
    today=today or date.today().isoformat()
    gallery={isbn_key(b["isbn"]):b for b in source["gallery"] if isbn_key(b["isbn"])}
    if not gallery:raise ValueError("Empty shelf; refusing to overwrite archive")
    records={str(r["id"]):dict(r) for r in history.get("records",[])}
    recent={}
    for b in source["calendar"]:
        key=isbn_key(b.get("isbn"))
        if key not in gallery:continue
        try: finish=date.fromisoformat(b.get("finished_date",""))
        except (TypeError,ValueError):continue
        ident=str(b.get("id") or f"{key}:{finish}")
        for existing_id, existing in list(records.items()):
            if existing_id.startswith("annual:") and existing["isbn"]==key and existing["year"]==finish.year:
                del records[existing_id]
        records[ident]={"id":ident,"isbn":key,"year":finish.year,"finished_date":finish.isoformat()}
        recent[key]=b
    # Year membership recovery when calendar data has already rolled out.
    known={(r["isbn"],r["year"]) for r in records.values()}
    for year, books in source.get("annual",{}).items():
        if not str(year).isdigit():continue
        year=int(year)
        for order,b in enumerate(books):
            matches=[k for k,g in gallery.items() if g.get("cover") and g["cover"]==b.get("cover")]
            if len(matches)!=1:matches=[k for k,g in gallery.items() if g.get("title","").casefold()==b.get("title","").casefold()]
            if len(matches)!=1:continue
            k=matches[0]
            if (k,year) not in known:
                ident=f"annual:{year}:{k}"
                records[ident]={"id":ident,"isbn":k,"year":year,"order":order}
                known.add((k,year))
    editions={k:dict(v) for k,v in metadata.items()}
    for key,g in gallery.items():
        b=recent.get(key,{})
        old=dict(editions.get(key,{}))
        cover=g.get("cover") or b.get("cover_url") or old.get("cover","")
        changed_cover=old.get("cover")!=cover
        edition={**old,"title":g.get("title") or b.get("title") or old.get("title",""),
                 "author":g.get("author") or b.get("author") or old.get("author",""),
                 "source_isbn":g["isbn"],"cover":cover}
        current=positive_pages(b.get("page_count"))
        if current is not None:edition["microblog_page_count"]=current
        correction=corrections.get(key,{})
        checked=edition.get("last_lookup")
        retry=not checked or (date.fromisoformat(today)-date.fromisoformat(checked)).days>=30
        if "page_count" in correction:
            edition.update(page_count=correction["page_count"],page_source=correction["source"],page_status="verified")
        elif edition.get("page_status")=="verified":
            if current and current!=edition.get("page_count"):edition["page_status"]="conflict"
        elif online and retry:
            n=lookup_pages(key); time.sleep(1.1)
            edition["last_lookup"]=today
            if n and current and n!=current and current>=16:
                edition.update(page_count=current,page_source="Micro.blog",page_status="conflict",lookup_page_count=n)
            elif n:
                edition.update(page_count=n,page_source=f"https://openlibrary.org/isbn/{key}.json",page_status="verified")
            elif current and current>=16:
                edition.update(page_count=current,page_source="Micro.blog",page_status="reported")
        elif current and current>=16 and (not edition.get("page_count") or edition.get("page_status")=="reported"):
            edition.update(page_count=current,page_source="Micro.blog",page_status="reported")
        if not edition.get("page_count"): edition["page_status"]="unresolved"
        supplied=b.get("background_color") or ""
        if COLOR.fullmatch(supplied):
            edition.update(color=supplied,color_source="Micro.blog")
        elif changed_cover or not COLOR.fullmatch(edition.get("color","")):
            edition.pop("color",None);edition.pop("color_source",None)
            last_color=edition.get("last_color_lookup")
            if online and cover and (changed_cover or not last_color or (date.fromisoformat(today)-date.fromisoformat(last_color)).days>=30):
                color=sample_color(cover);edition["last_color_lookup"]=today
                if color:edition.update(color=color,color_source="sampled-cover")
        editions[key]=edition
    # Preserve prior records in Git while publishing only books still on the finished shelf.
    archive={"schema":1,"records":sorted(records.values(),key=lambda r:(r["year"],r.get("finished_date",""),r["id"]),reverse=True)}
    active=[r for r in archive["records"] if r["isbn"] in gallery]
    visible={k:editions[k] for k in gallery}
    manifest={"schema":1,"last_successful_sync":today,"reads":active,"editions":visible}
    return archive,editions,manifest

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--source-json",type=Path,help="Offline snapshot of public-source adapter output")
    cli.add_argument("--source-html",type=Path,help="Offline HTML from the published page")
    cli.add_argument("--offline",action="store_true",help="Disable external ISBN and cover lookups")
    cli.add_argument("--data-dir",type=Path,default=ROOT/"data")
    cli.add_argument("--output",type=Path,default=ROOT/"web"/"reading-data.json")
    args=cli.parse_args()
    source=load(args.source_json,{}) if args.source_json else parse_source(args.source_html.read_text() if args.source_html else fetch(SOURCE).decode("utf-8"))
    d=args.data_dir
    history,editions,manifest=synchronize(source,load(d/"reading-history.json",{}),load(d/"book-metadata.json",{}),load(d/"corrections.json",{}),online=not args.offline)
    d.mkdir(parents=True,exist_ok=True);args.output.parent.mkdir(parents=True,exist_ok=True)
    save(d/"reading-history.json",history);save(d/"book-metadata.json",editions);save(args.output,manifest)
    print(f"{len(manifest['reads'])} dated records, {len(manifest['editions'])} current finished editions")

    # Metadata review belongs in workflow logs, not the reading experience.
    statuses=Counter(e.get("page_status", "unresolved") for e in manifest["editions"].values())
    print("Page metadata status: " + json.dumps(dict(statuses), sort_keys=True))
    for isbn, edition in sorted(manifest["editions"].items()):
        if edition.get("page_status") in ("conflict", "unresolved"):
            review={k:edition.get(k) for k in ("title", "page_status", "page_count", "microblog_page_count", "lookup_page_count", "page_source")}
            print(f"Metadata review {isbn}: {json.dumps(review, ensure_ascii=False, sort_keys=True)}")

if __name__=="__main__":main()
