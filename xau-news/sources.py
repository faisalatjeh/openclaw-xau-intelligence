"""Public Fed, BLS and BEA release readers. Fixed HTTPS origins. No broker data sent."""
import re
from datetime import date,datetime
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
import fed

FED="https://www.federalreserve.gov"
BEA="https://www.bea.gov"
BLS="https://www.bls.gov"
URLS={"CPI":BLS+"/news.release/cpi.nr0.htm","NFP":BLS+"/news.release/empsit.nr0.htm",
      "PCE":BEA+"/news/current-releases","FOMC":FED+"/monetarypolicy/fomccalendars.htm"}


class Page(HTMLParser):
    def __init__(self,raw):
        super().__init__()
        self.links=[]
        self.parts=[]
        self.skip=False
        self.feed(raw)
        self.close()
        self.text=" ".join(" ".join(self.parts).split())

    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):
            self.skip=True
        if tag=="a" and not self.skip:
            self.links.append(dict(attrs).get("href") or "")

    def handle_endtag(self,tag):
        if tag in ("script","style"):
            self.skip=False

    def handle_data(self,data):
        if not self.skip:
            self.parts.append(data)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def fetch(url):
    if not any(url.startswith(origin+"/") for origin in (BLS,FED,BEA)):
        raise ValueError("Origin not allowed")
    req=Request(url,headers={"User-Agent":"XauNewsResearch/0.6 (public release monitor)"})
    with build_opener(NoRedirect).open(req,timeout=8) as response:
        raw=response.read(3000001)
        if len(raw)>3000000:
            raise ValueError("Oversized response")
        return raw.decode(response.headers.get_content_charset() or "utf-8",errors="replace")


def links(page,origin,expression):
    found=[]
    for href in page.links:
        url=urljoin(origin+"/",href)
        if url.startswith(origin+"/") and re.fullmatch(expression,urlsplit(url).path):
            found.append(origin+urlsplit(url).path)
    return list(dict.fromkeys(found))


def dated(text):
    header=re.search(r"8:30\s*a\.?m\.?[^0-9]{0,40}?([A-Za-z]+) (\d{1,2}), (20\d\d)",text,re.I)
    if not header:
        raise ValueError("Missing 08:30 date")
    months="january february march april may june july august september october november december".split()
    m,d,y=header.groups()
    return date(int(y),months.index(m.lower())+1,int(d)).isoformat()


def percent(text,pattern):
    found=re.search(pattern+r"\s+(?:was unchanged|(?:rose|increased|advanced|fell|declined|decreased|edged up|edged down|moved up|moved down) (?:by )?\d+\.\d+ percent)",text,re.I)
    if not found:
        raise ValueError("Unknown monthly format")
    fragment=found[0].lower()
    if fragment.endswith("unchanged"):
        return 0.
    value=float(re.search(r"(\d+\.\d+) percent$",fragment).group(1))
    return -value if re.search("fell|declined|decreased|down",fragment) else value


def parse(kind,raw,url):
    text=Page(raw).text
    day=dated(text)
    if kind=="CPI":
        values={"cpi-mm":percent(text,r"Consumer Price Index for All Urban Consumers \(CPI-U\)"),
                "core-cpi-mm":percent(text,r"(?:The )?index for all items less food and energy")}
    elif kind=="PCE":
        monthly=re.split("from the preceding month,",text,flags=re.I)[1]
        monthly=re.split("from the same month one year ago",monthly,flags=re.I)[0][:550]
        values={"pce-price-index-mm":percent(monthly,r"PCE price index(?: for [A-Za-z]+)?"),
                "core-pce-price-index-mm":percent(monthly,r"Excluding food and energy, the PCE price index")}
    elif kind=="NFP":
        head=re.search(r"nonfarm payroll employment (.{1,150})",text,re.I)
        if not head:
            raise ValueError("Missing payroll change")
        sentence=head[1].lower()
        match=re.match(r"(rose|increased|edged up|fell|declined|decreased|edged down) (?:by )?([0-9,]+)\b(?!\.)",sentence)
        bracket=re.match(r"(?:was |remained )?(?:essentially |little )?unchanged[^()]{0,40}\(([+-][0-9,]+)\)",sentence)
        if match:
            jobs=int(match[2].replace(",",""))*(-1 if match[1] in ("fell","declined","decreased","edged down") else 1)
        elif bracket:
            jobs=int(bracket[1].replace(",",""))
        else:
            raise ValueError("Unrecognized NFP change")
        values={"nonfarm-payrolls":jobs/1000}
    else:
        raise ValueError("Unknown release")
    return dict(date=day,url=url,values=values,unit="thousands" if kind=="NFP" else "percent_mom")


def statement(raw):
    text=Page(raw).text
    match=re.search(r"For release at \d+:\d+ [ap]\.m\. E[SD]T (.+?) Voting for",text,re.I)
    if not match or "federal funds rate" not in match[1].lower():
        raise ValueError("Missing policy statement")
    return match[1]


def pull(kind,get=fetch):
    url=URLS[kind]
    raw=get(url)
    if kind=="FOMC":
        urls=sorted(links(Page(raw),FED,r"/newsevents/pressreleases/monetary20\d{6}a\.htm"),reverse=True)
        if len(urls)<2:
            raise ValueError("Missing statement links")
        current,previous=urls[:2]
        day=datetime.strptime(current[-13:-5],"%Y%m%d").date().isoformat()
        return dict(date=day,url=current,previous_url=previous,
                    language=fed.changes(statement(get(previous)),statement(get(current))))
    if kind=="PCE":
        urls=links(Page(raw),BEA,r"/news/20\d\d/personal-income-and-outlays-[a-z]+-20\d\d")
        if len(urls)!=1:
            raise ValueError("Ambiguous BEA release")
        url=urls[0]
        raw=get(url)
    return parse(kind,raw,url)
