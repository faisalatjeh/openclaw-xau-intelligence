"""Preview or register one research job. Does not start a terminal or change permissions."""
import argparse
import json
import math
import re
import shutil
import subprocess


def plan(symbol,agent,bars,slip,fee,council,forward=False):
    if not re.fullmatch(r"BTCUSD(?:[mcrz]|[._-][A-Za-z0-9]{1,8})?",symbol):
        raise ValueError("Invalid BTCUSD suffix")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",agent):
        raise ValueError("Invalid OpenClaw agent ID")
    if not 2000<=bars<=100000 or not all(0<=x<math.inf for x in (fee,slip)):
        raise ValueError("Invalid costs or history length")
    if forward and not council:
        raise ValueError("--forward requires --council")
    name="btc-paper-"+agent+"-"+symbol
    review=("Ikuti tinjauan tujuh peran dengan --suite dan --reviews sesuai SKILL.md."
            if council else "Hanya RULES_ONLY. Jangan memanggil sub-agen.")
    prompt=(f"Gunakan skill openclaw-btc-mt5 untuk simulasi lokal --suite --mt5 {symbol} "
            f"--bars {bars} --slip {slip} --fee {fee}. {review} "
            "Laporkan suite.paper_side dan flags. Jika gagal STOP. Dilarang mengirim pesan, "
            "mengaktifkan EA, membuat jadwal atau mengirim order.")
    if forward:
        prompt+=" Tambahkan --forward pada kedua panggilan suite. Laporkan forward.action dan status posisi simulasi."
    return ["automations","create","--name",name,"--agent",agent,"--every","1h",
            "--session","isolated","--no-deliver","--message",prompt]


def register(cli,args):
    result=subprocess.check_output([cli,"automations","list","--all","--json"],text=True)
    data=json.loads(result)
    jobs=data.get("jobs") if isinstance(data,dict) else data
    if not isinstance(jobs,list) or (isinstance(data,dict) and
            (data.get("hasMore") or data.get("total",len(jobs))>len(jobs))):
        raise ValueError("Incomplete automation list. Check OpenClaw.")
    if any(j["name"].casefold()==args[3].casefold() for j in jobs):
        raise ValueError("Job name already exists. Inspect the existing schedule.")
    subprocess.run([cli,*args],check=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agent",required=True)
    p.add_argument("--symbol",default="BTCUSD")
    p.add_argument("--bars",type=int,default=2400)
    p.add_argument("--slip",type=float,default=1)
    p.add_argument("--fee",type=float,default=0)
    p.add_argument("--council",action="store_true")
    p.add_argument("--forward",action="store_true")
    p.add_argument("--apply",action="store_true")
    a=p.parse_args()
    try:
        args=plan(a.symbol,a.agent,a.bars,a.slip,a.fee,a.council,a.forward)
        if a.apply:
            cli=shutil.which("openclaw")
            if not cli:
                p.error("OpenClaw CLI missing")
            subprocess.run([cli,"skills","info","openclaw-btc-mt5"],check=True)
            register(cli,args)
        else:
            print(json.dumps(dict(preview=True,arguments=args),indent=2))
    except (ValueError,TypeError,KeyError,subprocess.CalledProcessError,OSError) as exc:
        p.error(str(exc))
