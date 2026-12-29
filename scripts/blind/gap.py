"""Names only: are the MODIS days that the catalogue leaves out in the store itself, and does NASA list them?"""
import json, re, urllib.request
from collections import Counter
import pandas as pd
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"maloti-research"}), timeout=60) as r: return r.read().decode()
import planetary_computer, pystac_client
c = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
it = next(iter(c.search(collections=["modis-10A1-061"], bbox=[28,-30,29,-29], datetime="2025-06-20/2025-06-21").items()))
href = it.assets["NDSI_Snow_Cover"].href
print(href, it.properties.get("platform"))
m = re.match(r"(https://[^/]+/[^/]+)/(.+)", href)
sas = planetary_computer.sign(href).split("?",1)[1]
parts = m[2].split("/"); print(parts)
for prod in ("MOD10A1","MYD10A1"):
  for h,v in (("20","11"),("20","12")):
    names=[]; marker=""
    while True:
        t = get(f"{m[1]}?restype=container&comp=list&delimiter=/&prefix={prod}/{h}/{v}/2025{marker}&{sas}")
        names += re.findall(r"<BlobPrefix><Name>([^<]+)<", t)
        k = re.search(r"<NextMarker>([^<]+)", t)
        if not k: break
        marker="&marker="+k[1]
    d=[n.rstrip("/").split("/")[-1] for n in names]
    print(prod,h,v,len(d),"in 177..243:",sum("2025177"<=x[:7]<="2025243" for x in d), d[:2], d[-2:])
for prod in ("MOD10A1","MYD10A1"):
    for y in (2025,2026):
        r=urllib.request.urlopen(f"https://cmr.earthdata.nasa.gov/search/granules.umm_json?short_name={prod}&version=61&temporal={y}-05-01T00:00:00Z,{y}-09-30T23:59:59Z&point=29,-29.5&page_size=400",timeout=60)
        j=json.load(r); days=Counter(i["umm"]["TemporalExtent"]["RangeDateTime"]["BeginningDateTime"][:10] for i in j["items"])
        print("NASA lists",prod,y,r.headers["CMR-Hits"],len(days),"without:",[f"{d:%m-%d}" for d in pd.date_range(f"{y}-05-01",f"{y}-09-30") if f"{d:%Y-%m-%d}" not in days])
    if j["items"]: print([u["URL"] for u in j["items"][0]["umm"]["RelatedUrls"]][:6])
