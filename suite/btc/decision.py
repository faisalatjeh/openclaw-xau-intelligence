"""Evidence packets and deterministic arbitration for OpenClaw reviewers."""
import hashlib
import json
from btc import STEP
from validation import validate

ROLES = ("technical", "bull", "bear", "quant", "risk")


def build(report, bars):
    market = report["market"]
    frames = market["frames"]
    signal = report["latest_closed_bar"]
    slip, fee = report["slip_per_fill"], report["fee_roundtrip"]
    # Hold back the last candle used to generate the candidate.
    validation = validate(bars[:-1],slip,fee) if len(bars)>=1790 else None
    quant = {"strategy":"adaptive", "flags":["insufficient_history"]}
    if validation:
        stats = validation["summary"]["adaptive"]
        flags = [v for v in validation["flags"] if v in ("missing_spread","history_gaps")]
        for case in ("test","stress"):
            if stats[case]["trades"] < 30:
                flags.append(case+"_small_sample")
            if stats[case]["net_r"]<=0 or stats[case]["positive_windows"]<2:
                flags.append(case+"_unstable")
        quant.update(stats=stats,flags=flags)
    cost = bars[-1].spread + 2*slip + fee
    risk = dict(spread=bars[-1].spread,cost=cost,stop_distance=signal.get("distance"),
                flags=[])
    if not 0 < bars[-1].spread or cost >= signal.get("distance",0):
        risk["flags"].append("cost_or_stop")
    if signal["bar"]+STEP != market["asof_utc"]//STEP*STEP:
        risk["flags"].append("stale")
    if report["gaps"]:
        risk["flags"].append("history_gaps")
    def case(direction):
        return {"supports":[k for k,f in frames.items() if f.get("trend")==direction],
                "challenges":[k for k,f in frames.items() if f.get("trend")!=direction],
                "events":{k:f.get("event") for k,f in frames.items()}}
    facts = dict(technical=market,bull=case("BULLISH"),bear=case("BEARISH"),
                 quant=quant,risk=risk)
    base = dict(source=report["source"],signal=signal,slip=slip,fee=fee,
                facts=facts,version="0.4.0")
    snapshot = hashlib.sha256(json.dumps(base,sort_keys=True,allow_nan=False).encode()).hexdigest()
    return dict(snapshot=snapshot,**base)


def load_reviews(path):
    if path is None:
        return []
    with open(path, "rb") as f:
        raw = f.read(32769)
    if len(raw)>32768:
        raise ValueError("Review file exceeds 32 KiB")
    return json.loads(raw)


def arbitrate(packet, reviews, roles=ROLES):
    """Reviews may veto the research case but cannot bypass any hard gate."""
    facts = packet["facts"]
    signal = packet["signal"]
    quality = facts["technical"]["quality"]
    blocks = []
    if signal["side"] not in ("BUY","SELL"):
        blocks.append("no_candidate")
    if quality["grade"]!="ALIGNED_FOR_REVIEW":
        blocks.extend(quality["reasons"] or ["not_aligned"])
    expected = {"BUY":"BULLISH","SELL":"BEARISH"}.get(signal["side"])
    if expected and quality.get("break_direction")!=expected:
        blocks.append("conflicting_direction")
    for role in ("quant","risk"):
        blocks.extend(role+"."+x for x in facts[role]["flags"])
    seen = {}
    if not isinstance(reviews,list):
        raise ValueError("Expected a JSON array of reviews")
    for r in reviews:
        if not isinstance(r,dict) or set(r)!={"snapshot","role","verdict","evidence","critique"}:
            raise ValueError("Bad review schema")
        role = r["role"]
        if role not in roles or role in seen:
            raise ValueError("Unknown or duplicate reviewer role")
        if r["snapshot"]!=packet["snapshot"]:
            raise ValueError("Different snapshot. Repeat review with identical inputs.")
        if r["verdict"] not in ("PASS","VETO","UNCERTAIN"):
            raise ValueError("Unknown verdict")
        for key in ("evidence","critique"):
            if not isinstance(r[key],str) or not 1<=len(r[key].strip())<=500:
                raise ValueError("Expected 1 to 500 characters per review field")
        seen[role] = r["verdict"]
        if r["verdict"]!="PASS":
            blocks.append(role+"."+r["verdict"])
    missing = [k for k in roles if k not in seen]
    if missing:
        blocks.append("incomplete_reviews")
    if packet["source"]=="SYNTHETIC":
        blocks.append("synthetic_only")
    return dict(role="chief",status="WAIT" if blocks else "PAPER_REVIEW_ONLY",
                blockers=blocks,missing=missing,verdicts=seen,
                execution_allowed=False)


def evaluate(report,bars,path):
    packet = build(report,bars)
    reviews = load_reviews(path)
    return dict(packet=packet,chief=arbitrate(packet,reviews),
                mode="SUPPLIED_REVIEWS" if reviews else "RULES_ONLY")
