"""A static local report. No server, scripts or external resources."""
from datetime import datetime, timezone
from html import escape
import os
from tempfile import NamedTemporaryFile
from memory import DB, recall
from btc import STEP


def utc(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def publish(res,db=DB):
    def safe(x):
        return escape(str(x))
    audit=res["audit"]
    council=res["council"]
    chief=council["chief"]
    end=res["latest_closed_bar"]["bar"]+STEP
    now=datetime.now(timezone.utc)
    flags=list(dict.fromkeys(audit["flags"]+chief["blockers"]))
    if res["entry"]["review"]=="WAIT":
        flags.append("entry."+res["entry"]["reason"])
    if res["source"].startswith("MT5_HISTORY_") and not end<=now.timestamp()<end+STEP:
        flags.append("expired_snapshot")
    side="WAIT" if flags else chief["paper_side"]
    kind="mt5" if res["source"].startswith("MT5_HISTORY_") else res["source"].lower()
    target=db.parent/("dashboard-"+kind+".html")
    result=dict(version="1.1.0",dashboard=str(target),paper_side=side,flags=flags,
                execution_allowed=False,generated_utc=now.isoformat())
    def table(headers,rows):
        head="".join("<th>"+safe(h)+"</th>" for h in headers)
        body="".join("<tr>"+"".join("<td>"+safe(v)+"</td>" for v in row)+"</tr>" for row in rows)
        return "<div><table><thead><tr>"+head+"</tr></thead><tbody>"+body+"</tbody></table></div>"
    stats=audit["adaptive_windows_summary"] or {}
    performance=table(["Skenario","Transaksi","Net R","Drawdown terburuk per periode (R)"],
        [(label,r["trades"],r["net_r"],r["worst_window_dd_r"]) for label,r in stats.items() if label in ("test","stress")])
    roles=table(["Penilai","Hasil"],[(k,chief["verdicts"].get(k,"Belum tersedia")) for k in council["briefs"]])
    journal=table(["Sumber","Akhir data","Kasus evaluasi","Uji ulang","ID singkat"],
        [(r["meta"]["source"],utc(r["meta"]["end"]),r["holdout_cases"],r["retest"]["status"],r["id"][:12])
         for r in recall(path=db)])
    paper=""
    if "forward" in res:
        fwd=res["forward"]
        active=fwd["active"] or {}
        plan=active.get("plan",{})
        last=fwd["last"] or {}
        paper="<h2>Posisi simulasi M5</h2>"+table(
            ["Proses","Posisi","Arah","Jenis","Harga isi","SL","TP"],
            [(fwd["action"],active.get("status","FLAT"),active.get("side","—"),
              plan.get("kind","—"),active.get("fill","—"),plan.get("sl","—"),plan.get("tp","—"))])
        paper+=f"<p>Selesai {fwd['closed']} · Hasil bersih {fwd['net_r']:.3f}R · Terakhir {safe(last.get('status','—'))}</p>"
    doc=f"""<!doctype html><html lang="id"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BTCUSD · Simulasi</title><style>
body{{background:#0c1725;color:#e3edf5;font:16px/1.55 system-ui;margin:4vw auto;padding:0 5%;max-width:960px}}
small,th{{color:#8edbcd}}h1{{font-size:2.3rem;margin:8px 0}}h2{{margin:2em 0 .4em;font-size:1.15rem}}
div{{overflow:auto}}table{{width:100%;border-collapse:collapse;background:#132337}}
td,th{{text-align:left;border-bottom:1px solid #344459;padding:10px}}p{{overflow-wrap:anywhere}}
strong{{color:#f9c36d}}</style>
<small>OPENCLAW / BTCUSD · SIMULASI · v1.1.0</small>
<h1>{safe(side)} · {safe(audit['status'])}</h1>
<p>{safe(res['source'])} · {res['count']} candle M5 · Akhir data {utc(end)}<br>
Dibuat {utc(now.timestamp())} · Laporan statis, tanpa eksekusi order.</p>
<strong>{safe(', '.join(flags) or 'Hanya untuk evaluasi simulasi')}</strong>
{paper}
<h2>Biaya dan hasil adaptive</h2>
<p>Spread median {audit['median_spread']} · P95 {audit['p95_spread']} · Slippage per pengisian {res['slip_per_fill']} · Komisi pulang pergi {res['fee_roundtrip']} USD/BTC</p>
{performance if stats else 'Data tidak memenuhi syarat uji biaya.'}
<h2>Tinjauan agen · {safe(council['mode'])}</h2>{roles}
<h2>Simulasi entry dan exit</h2><p>{safe(res['entry']['reason'])} · Uji ulang exit {safe(res['memory']['retest']['status'])}</p>
<h2>Jurnal lokal · 10 simulasi terbaru dari semua sumber</h2>{journal}
<p>ID simulasi ini · {safe(res['memory']['id'])}</p></html>"""
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=db.parent,delete=False) as f:
        f.write(doc)
    try:
        os.replace(f.name,target)
    finally:
        if os.path.exists(f.name):
            os.unlink(f.name)
    return result
