"""Six independent evidence briefs and one fail-closed paper decision."""
import hashlib
import json
import statistics
from audit import broker_flags
from decision import build, load_reviews, arbitrate

FIELDS = {
    "structure": ("structure","support","resistance","event"),
    "liquidity": ("event","support","resistance"),
    "trend": ("trend","efficiency"),
    "volatility": ("volatility","atr14","atr_ratio"),
}
ROLES = (*FIELDS,"risk","execution")


def prepare(report,bars,broker):
    packet = build(report,bars)
    facts = packet["facts"]
    frames = facts["technical"]["frames"]
    briefs = {}
    for role,fields in FIELDS.items():
        briefs[role] = {tf:{k:f.get(k) for k in ("status","end_utc",*fields)}
                        for tf,f in frames.items()}
    b = bars[-1]
    briefs["liquidity"]["last_m5"] = dict(high=b.high,low=b.low,close=b.close)
    briefs["risk"] = dict(risk=facts["risk"],adaptive=facts["quant"])
    avg = statistics.mean(x.high-x.low for x in bars[-24:])
    flags = []
    if report["source"].startswith("MT5_HISTORY_"):
        flags = broker_flags(bars,broker,avg)
    if b.spread>.15*avg:
        flags.append("last_spread_high")
    # Quote and tick time are transient. Recheck the limits on each invocation.
    contract = {k:v for k,v in (broker or {}).items() if k not in ("tick_time","spread")}
    briefs["execution"] = dict(contract=contract,flags=flags,spread_limit=.15*avg,
                               closed_spread=b.spread,slip=packet["slip"],fee=packet["fee"])
    payload = dict(version="0.9.0",source=packet["source"],signal=packet["signal"],
                   briefs=briefs,base_snapshot=packet["snapshot"])
    packet["snapshot"] = hashlib.sha256(json.dumps(payload,sort_keys=True,
                                                  allow_nan=False).encode()).hexdigest()
    return packet,payload


def decide(packet,briefs,reviews):
    chief = arbitrate(packet,reviews,ROLES)
    chief["blockers"].extend("execution."+f for f in briefs["execution"]["flags"])
    if chief["blockers"]:
        chief["status"]="WAIT"
    chief["paper_side"] = packet["signal"]["side"] if not chief["blockers"] else "WAIT"
    return chief


def evaluate(report,bars,path,broker=None):
    packet,payload = prepare(report,bars,broker)
    reviews = load_reviews(path)
    chief = decide(packet,payload["briefs"],reviews)
    return dict(snapshot=packet["snapshot"],**payload,chief=chief,
                quality=packet["facts"]["technical"]["quality"],
                mode="SUPPLIED_REVIEWS" if reviews else "RULES_ONLY")
