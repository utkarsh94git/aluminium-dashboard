#!/usr/bin/env python3
"""Builds data.json for the dashboard. Standard library only.
Auto sources (sources.json) override inputs.json values; if a fetch fails the
inputs.json value is kept and flagged. Nothing is ever estimated."""
import json, re, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
HERE = Path(__file__).parent
UA = {"User-Agent": "Mozilla/5.0 (personal dashboard)"}
STALE = {"daily": 4, "weekly": 10, "monthly": 45}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def dig(o, path):
    for k in path: o = o[k]
    return o

def num(s): return float(str(s).replace(",", "").strip())

def fetch(src):
    txt = get(src["url"])
    if src["type"] == "json":
        j = json.loads(txt); v = num(dig(j, src["value_path"]))
        asof = dig(j, src["date_path"]) if src.get("date_path") else None
        prior = None
        if src.get("prior_url") and asof:
            prev = (date.fromisoformat(asof) - timedelta(days=1)).isoformat()
            try: prior = num(dig(json.loads(get(src["prior_url"].format(prev=prev))), src["value_path"]))
            except Exception: pass
        return v, asof, f"{src['url']} -> {v}", prior
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt))
    m = re.search(src["regex"], plain)
    if not m: raise ValueError("pattern not found in page text")
    return num(m.group(1)), None, "matched text: " + m.group(0)[:160], None

def signal(it):
    if it.get("signal_override"): return it["signal_override"], it.get("signal_reason", "Analyst-set."), True
    v, p, s = it.get("value"), it.get("prior"), it.get("sign")
    if v is None or it.get("verified") is False: return "unverified", "No verified public value; not rated.", False
    if s is None: return "neutral", "Context indicator; not rated.", False
    if not p: return "neutral", "No prior value to compare.", False
    ch = (v / p - 1) * 100; thr = it.get("threshold_pct", 0.5)
    if abs(ch) < thr: return "neutral", f"{ch:+.2f}% vs prior is inside the +/-{thr}% band.", False
    up = (ch > 0) == (s > 0)
    return ("bullish" if up else "bearish"), f"{ch:+.2f}% vs prior; {'pushes cost up' if up else 'eases cost'}.", False

def main():
    today = datetime.now(timezone.utc).date()
    cfg = json.loads((HERE / "inputs.json").read_text("utf-8"))
    items = {i["id"]: i for i in cfg["items"]}
    srcs = json.loads((HERE / "sources.json").read_text("utf-8"))
    if len(sys.argv) > 2 and sys.argv[1] == "--test":
        s = next(x for x in srcs if x["id"] == sys.argv[2]); print(fetch(s)); return
    for s in srcs:
        if not s.get("enabled") or s["id"] not in items: continue
        it = items[s["id"]]
        try:
            v, asof, ev, prior = fetch(s)
            it.update(value=v, date=asof or today.isoformat(), auto=True, evidence=ev, source=s["label"], url=s.get("page", s["url"]))
            if prior is not None: it["prior"] = prior
        except Exception as e:
            it["fetch_error"] = f"{type(e).__name__}: {e}"
    tally = {"bullish": 0, "bearish": 0, "neutral": 0, "unverified": 0}
    for it in items.values():
        it["signal"], it["reason"], it["judgement"] = signal(it); tally[it["signal"]] += 1
        v, p = it.get("value"), it.get("prior")
        it["change_pct"] = round((v / p - 1) * 100, 2) if v is not None and p else None
        d = it.get("date")
        it["age_days"] = (today - date.fromisoformat(d)).days if d else None
        lim = STALE.get(it.get("freq"))
        it["stale"] = bool(lim is not None and it["age_days"] is not None and it["age_days"] > lim)
    g = lambda i, k="value": items[i].get(k)
    ok = all(g(i) is not None for i in ("lme_cash", "lme_3m", "usdinr", "mcx"))
    der = {"computed": ok}
    if ok:
        fx, fxp = g("usdinr"), g("usdinr", "prior")
        der["lme_inr"] = g("lme_cash") * fx / 1000
        der["lme3_inr"] = g("lme_3m") * fx / 1000
        der["backwardation"] = g("lme_cash") - g("lme_3m")
        cp, mp = g("lme_cash", "prior"), g("lme_3m", "prior")
        if cp and mp: der["backwardation_prior"] = cp - mp
        if cp and fxp:
            der["lme_inr_prior"] = cp * fxp / 1000
            if g("mcx", "prior"): der["basis_prior"] = g("mcx", "prior") - der["lme_inr_prior"]
        der["mcx"] = g("mcx"); der["mcx_prior"] = g("mcx", "prior")
        der["basis"] = g("mcx") - der["lme_inr"]; der["basis_pct"] = der["basis"] / der["lme_inr"] * 100
        der["date_mismatch"] = len({g("lme_cash", "date"), g("mcx", "date"), g("usdinr", "date")}) > 1
    d = tally["bullish"] - tally["bearish"]
    overall = "Bullish" if d >= 5 else "Neutral-to-bullish" if d >= 2 else "Neutral" if d > -2 else "Neutral-to-bearish" if d > -5 else "Bearish"
    out = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "overall": overall, "tally": tally,
           "derived": der, "items": list(items.values()), "risks": cfg.get("risks", []), "actions": cfg.get("actions", []), "text_as_of": cfg.get("text_as_of")}
    (HERE / "data.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), "utf-8")
    print("overall:", overall, tally, "| fetch errors:", [i["id"] for i in items.values() if i.get("fetch_error")])

if __name__ == "__main__": main()
