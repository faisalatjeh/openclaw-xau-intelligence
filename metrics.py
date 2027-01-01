"""Local paper dashboard. Review metrics measure process, never a counterfactual win rate."""
from collections import Counter
from html import escape
import json
import council
from management import stats


def observe(state,ctx,result):
    packet=result["council"]
    briefs=packet.get("briefs",{})
    frames={k:f.get("regime") if f.get("status")=="OK" else None
            for name in ("scalp","intraday","swing")
            for k,f in briefs.get(name,{}).get("frames",{}).items()}
    old=state.get("regimes",{}) if state.get("stream")==ctx["stream"] else {}
    if not old:
        state.pop("last_change",None)
    changes={k:[old[k],v] for k,v in frames.items() if v and old.get(k) and v!=old[k]}
    if changes:
        state["last_change"]=dict(at=ctx["stamp"],changes=changes)
    news=briefs.get("fundamental",{}).get("macro") or {}
    state.update(regimes=frames,macro={k:news.get(k) for k in
                 ("asof","calendar_known","coverage_until","next_event","flags","bias","quotes")})
    state["votes"]={stage:{role:r["vote"] for role,r in packet.get(stage,{}).items()}
                    for stage in ("initial","challenges")}


def aggregate(db):
    # Use the latest revision per role and round for each snapshot.
    votes={}
    opportunities=set()
    profiles={}
    for raw, in db.execute("""SELECT payload FROM (
            SELECT rowid AS seq,payload FROM reports WHERE kind='supervisor'
            ORDER BY rowid DESC LIMIT 2000) ORDER BY seq""") :
        row=json.loads(raw)
        packet=row.get("review") or {}
        for stage in ("initial","challenges"):
            if packet.get(stage):
                opportunities.add((packet["snapshot"],stage))
            for role,r in packet.get(stage,{}).items():
                votes[packet["snapshot"],role,stage]=r["vote"]
        for e in row["events"]:
            if len(e)==4 and isinstance(e[2],(float,int)) and "fill" in e[3]:
                key=(row["account_type"],row["symbol"],e[3]["profile"])
                profiles.setdefault(key,[]).append(e[2])
    counts={role:Counter() for role in council.ROLES}
    for (snapshot,role,stage),vote in votes.items():
        counts[role][vote]+=1
        if stage=="challenges":
            previous=votes.get((snapshot,role,"initial"))
            if previous:
                counts[role]["pairs"]+=1
                counts[role]["changed"]+=int(vote!=previous)
    for c in counts.values():
        c["missing"]=len(opportunities)-sum(c[v] for v in council.VOTES)
    return counts,profiles


def table(title,headers,rows):
    def cells(tag,row):
        return "<tr>"+"".join("<"+tag+">"+escape(str(v))+"</"+tag+">" for v in row)+"</tr>"
    return ("<h2>"+title+"</h2><table>"+cells("th",headers)+
            "".join(cells("td",row) for row in rows)+"</table>")


def render(view,metrics):
    counts,profiles=metrics
    html="""<!doctype html><html lang="id"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="10"><title>XAU · Simulasi</title>
<style>body{margin:4% auto;padding:0 4%;max-width:980px;background:#101923;color:#dce9ee;font:16px system-ui}
h1,th{color:#ffcf77}h2{font-size:18px;margin-top:2em}table{width:100%;border-collapse:collapse;display:block;overflow:auto}
td,th{padding:9px 16px;text-align:left;border-bottom:1px solid #324553}pre{white-space:pre-wrap;overflow-wrap:anywhere}
small{color:#91bdc8}</style><h1>XAUUSD · Simulasi</h1><b>Eksekusi OFF</b> · """
    html+=escape(view["status"])+" · "+escape(view["updated_utc"])+" UTC"
    html+="<p>Periksa waktu terakhir. Dashboard tetap terlihat setelah proses berhenti.</p>"
    html+=table("Kondisi pasar terakhir",["Periode","Kondisi"],[(k,v or "Tidak tersedia")
                for k,v in view.get("regimes",{}).items()])
    html+="<pre>"+escape(json.dumps({k:view.get(k) for k in ("last_change","flags","position","macro")},indent=2))+"</pre>"
    html+="<small>Statistik dalam 2.000 catatan pengawas terakhir. Gunakan forward.py untuk seluruh riwayat.</small>"
    html+=table("Posisi simulasi tertutup",["Akun","Simbol","Profil","N","Menang","Net R","DD R"],
                [(*key,len(v),sum(x>0 for x in v),stats(v)["net"],stats(v)["closed_dd"])
                 for key,v in sorted(profiles.items())])
    if not profiles:
        html+="<p>Belum ada posisi selesai.</p>"
    html+=table("Penilaian per peran",["Peran","PASS","VETO","Ragu","Absen","Pasangan","Berubah"],
                [(role,c["PASS"],c["VETO"],c["UNCERTAIN"],c["missing"],c["pairs"],c["changed"]) for role,c in counts.items()])
    return html+"""<p>Gabungan manual dan AI. Perubahan suara antarputaran tidak mengukur akurasi.</p>
<details><summary>Detail jurnal terakhir</summary><pre>"""+escape(json.dumps(view,indent=2))+"</pre></details></html>"
