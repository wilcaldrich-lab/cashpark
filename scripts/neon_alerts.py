#!/usr/bin/env python3
"""Neon rate alerts engine for cashscoreboard.com.

Compares data/rates.json with the last-alerted baseline in data/alerts-state.json and
drafts one email per sensitivity tier whose threshold was crossed:

  sensitive  0.10 percentage point move (also gets "new #1 in a category")
  standard   0.25 percentage point move
  big-moves  0.50 percentage point move

A row's baseline only moves for a tier when that tier alerts on it, so slow drifts
add up until they cross the threshold. New rows are recorded silently; rows that
leave the file are listed as gaps. Nothing is invented: every number, as-of date
and source URL comes from rates.json.

Default is a dry run: drafts go to --out (HTML, text, JSON) and the state file is
updated. Audience: everyone lives in the one MailerLite group "cashscoreboard.com Weekly"
(ID 202991475695290045). Paying alert subscribers carry the custom field
neon_alerts = sensitive | standard | big-moves, and each tier is a MailerLite segment
("in group 202991475695290045 AND neon_alerts = <tier>"). Campaigns go to the segment.

Sending happens only with --send AND these environment variables:
  MAILERLITE_API_KEY, ML_SEGMENT_SENSITIVE, ML_SEGMENT_STANDARD, ML_SEGMENT_BIG
  (optional) ML_FROM (default newsletter@cashscoreboard.com), ML_FROM_NAME
MailerLite only accepts HTML content through the API on paid plans, so on the
Free plan --send fails and the drafts must be sent from the dashboard.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ET = ZoneInfo("America/New_York")
TIERS = {"sensitive": 0.10, "standard": 0.25, "big-moves": 0.50}
TIER_LABEL = {"sensitive": "0.10 pt", "standard": "0.25 pt", "big-moves": "0.50 pt"}
WEEKLY_GROUP_ID = "202991475695290045"  # cashscoreboard.com Weekly
ALERT_FIELD = "neon_alerts"
SEGMENT_ENV = {"sensitive": "ML_SEGMENT_SENSITIVE", "standard": "ML_SEGMENT_STANDARD", "big-moves": "ML_SEGMENT_BIG"}
EPS = 1e-9
SITE = "https://cashscoreboard.com"


def tracked_rows(data: dict) -> dict:
    """key -> row dict with category, name, rate, metric, as_of, url."""
    out = {}

    def add(cat, key, name, rate, metric, as_of, url):
        try:
            rate = float(rate)
        except (TypeError, ValueError):
            return
        out[key] = {"category": cat, "name": name, "rate": round(rate, 4), "metric": metric or "", "as_of": as_of or "", "url": url or ""}

    for r in data.get("brokerage_sweeps", []):
        add("Sweep", "sweep:" + r["name"], r["name"], r.get("rate_pct"), r.get("metric"), r.get("as_of"), r.get("source_url"))
    for r in data.get("money_market_funds", []):
        add("Money fund", "mmf:" + (r.get("ticker") or r["name"]), (r.get("ticker", "") + " " + r["name"]).strip(), r.get("rate_pct"), r.get("metric"), r.get("as_of"), r.get("source_url"))
    for r in data.get("hysa", []):
        if "national" in (r.get("metric") or "").lower():
            continue  # benchmark, not a product
        add("Savings", "hysa:" + r["name"], r["name"], r.get("rate_pct"), r.get("metric"), r.get("as_of"), r.get("source_url"))
    for r in data.get("no_penalty_cds", []):
        add("No-penalty CD", "cd:" + r["name"], r["name"], r.get("rate_pct"), r.get("metric"), r.get("as_of"), r.get("source_url"))
    for r in data.get("tbills_daily", []):
        y = r.get("coupon_equivalent_yield_pct", r.get("rate_pct"))
        add("T-bill", "tbill:" + r["term"], "U.S. Treasury " + r["term"] + " bill", y, "coupon-equivalent yield", r.get("as_of"), r.get("source_url"))
    return out


def leaders(rows: dict) -> dict:
    best = {}
    for key, r in sorted(rows.items()):
        cur = best.get(r["category"])
        if cur is None or r["rate"] > rows[cur]["rate"] + EPS:
            best[r["category"]] = key
    return best


def empty_state() -> dict:
    return {"version": 1, "updated_at_et": None, "tiers": {t: {} for t in TIERS}, "leaders": {}}


def evaluate(state: dict, data: dict, now_et: str) -> tuple[dict, list[dict]]:
    """Return (new_state, alerts). Pure function: no I/O."""
    rows = tracked_rows(data)
    new = json.loads(json.dumps(state)) if state else empty_state()
    new.setdefault("tiers", {})
    for t in TIERS:
        new["tiers"].setdefault(t, {})
    first_run = not any(new["tiers"][t] for t in TIERS)
    gone = sorted(k for k in set().union(*[set(new["tiers"][t]) for t in TIERS]) if k not in rows)
    alerts = []
    cur_leaders = leaders(rows)
    leader_changes = []
    if not first_run:
        for cat, key in sorted(cur_leaders.items()):
            old = new.get("leaders", {}).get(cat)
            if old and old != key:
                leader_changes.append({"category": cat, "old_key": old, "old_name": old.split(":", 1)[1], "new": rows[key]})
    for tier, thr in TIERS.items():
        base = new["tiers"][tier]
        moves = []
        for key, r in sorted(rows.items()):
            b = base.get(key)
            if b is None:
                base[key] = {"rate": r["rate"], "as_of": r["as_of"]}
                continue
            delta = round(r["rate"] - b["rate"], 4)
            if abs(delta) + EPS >= thr:
                moves.append({**r, "key": key, "old_rate": b["rate"], "old_as_of": b["as_of"], "delta": delta})
                base[key] = {"rate": r["rate"], "as_of": r["as_of"]}
        for k in gone:
            base.pop(k, None)
        lc = leader_changes if tier == "sensitive" else []
        if moves or lc:
            moves.sort(key=lambda m: (-abs(m["delta"]), m["name"]))
            alerts.append({"tier": tier, "threshold_pt": thr, "moves": moves, "leader_changes": lc, "gaps": [g.split(":", 1)[1] for g in gone],
                           "rates_generated_at_et": data.get("generated_at_et"), "tbills_refreshed_at_et": data.get("tbills_refreshed_at_et"), "drafted_at_et": now_et})
    new["leaders"] = cur_leaders
    new["updated_at_et"] = now_et
    return new, alerts


def pct(x: float) -> str:
    return f"{x:.2f}%"


def subject(a: dict) -> str:
    n = len(a["moves"])
    if n:
        m = a["moves"][0]
        arrow = "up" if m["delta"] > 0 else "down"
        more = f" +{n - 1} more" if n > 1 else ""
        return f"Neon rate alert: {m['name']} {arrow} to {pct(m['rate'])}{more}"[:250]
    c = a["leader_changes"][0]
    return f"Neon rate alert: new #1 {c['category']}: {c['new']['name']} {pct(c['new']['rate'])}"[:250]


def render_text(a: dict) -> str:
    lines = [subject(a), "", f"Your sensitivity: moves of {TIER_LABEL[a['tier']]} or more since your last alert on that rate.", ""]
    for m in a["moves"]:
        sign = "+" if m["delta"] > 0 else ""
        lines.append(f"- {m['name']} ({m['category']}): {pct(m['old_rate'])} -> {pct(m['rate'])} ({sign}{m['delta']:.2f} pt), {m['metric']}, as of {m['as_of']} (was {m['old_as_of']}). Source: {m['url']}")
    for c in a["leader_changes"]:
        lines.append(f"- New #1 {c['category']}: {c['new']['name']} at {pct(c['new']['rate'])} (as of {c['new']['as_of']}), replacing {c['old_name']}. Source: {c['new']['url']}")
    if a["gaps"]:
        lines += ["", "No longer in the verified file (now a gap): " + "; ".join(a["gaps"])]
    lines += ["", f"Scoreboard: {SITE}/  Rates file generated {a['rates_generated_at_et']}; T-bills refreshed {a['tbills_refreshed_at_et']}.",
              "Rates change. Confirm on the official source before acting. Not investment, tax, or legal advice; not a recommendation to open or close any account.",
              "Manage or cancel: write support@cashscoreboard.com."]
    return "\n".join(lines)


def render_html(a: dict) -> str:
    e = html.escape
    rows = ""
    for m in a["moves"]:
        up = m["delta"] > 0
        col = "#2bff88" if up else "#ff2a6d"
        rows += (f'<tr><td style="padding:8px;border-bottom:1px solid #2a2a3d;color:#ecf3f8">{e(m["name"])}<br/><span style="color:#a6b4c4;font-size:12px">{e(m["category"])} · {e(m["metric"])} · as of {e(m["as_of"])}</span></td>'
                 f'<td style="padding:8px;border-bottom:1px solid #2a2a3d;font-family:Consolas,monospace;color:#a6b4c4;white-space:nowrap">{pct(m["old_rate"])}</td>'
                 f'<td style="padding:8px;border-bottom:1px solid #2a2a3d;font-family:Consolas,monospace;color:#fcee0a;font-weight:bold;white-space:nowrap">{pct(m["rate"])}</td>'
                 f'<td style="padding:8px;border-bottom:1px solid #2a2a3d;font-family:Consolas,monospace;color:{col};white-space:nowrap">{"+" if up else ""}{m["delta"]:.2f} pt</td>'
                 f'<td style="padding:8px;border-bottom:1px solid #2a2a3d"><a style="color:#00f0ff" href="{e(m["url"])}">source</a></td></tr>')
    table = ""
    if rows:
        table = ('<table role="presentation" style="width:100%;border-collapse:collapse;font-size:14px"><tr>'
                 + "".join(f'<th style="background:#fcee0a;color:#000;text-align:left;padding:6px 8px;font-size:11px;text-transform:uppercase">{h}</th>' for h in ("Rate", "Was", "Now", "Move", "Official page"))
                 + "</tr>" + rows + "</table>")
    lead = "".join(f'<p style="color:#ecf3f8;margin:12px 0">New #1 <b style="color:#fcee0a">{e(c["category"])}</b>: {e(c["new"]["name"])} at <b style="color:#fcee0a">{pct(c["new"]["rate"])}</b> (as of {e(c["new"]["as_of"])}), replacing {e(c["old_name"])}. <a style="color:#00f0ff" href="{e(c["new"]["url"])}">source</a></p>' for c in a["leader_changes"])
    gaps = f'<p style="color:#a6b4c4;font-size:12px">No longer in the verified file (now a gap): {e("; ".join(a["gaps"]))}</p>' if a["gaps"] else ""
    return f"""<!doctype html><html><body style="margin:0;background:#06060b">
<div style="max-width:640px;margin:0 auto;padding:20px;font-family:Arial,Helvetica,sans-serif;background:#0d0d16;border-top:3px solid #fcee0a">
<div style="font-family:Consolas,monospace;color:#ff2a6d;font-size:11px;letter-spacing:2px">// NEON RATE ALERT · {e(TIER_LABEL[a['tier']])} SENSITIVITY</div>
<h1 style="font-family:'Arial Black',Arial,sans-serif;color:#fcee0a;font-size:22px;margin:6px 0 14px;text-transform:uppercase">{e(subject(a).replace('Neon rate alert: ', ''))}</h1>
{table}{lead}{gaps}
<p style="margin:18px 0"><a href="{SITE}/" style="background:#fcee0a;color:#000;padding:10px 16px;text-decoration:none;font-weight:bold">Open the scoreboard</a></p>
<p style="color:#a6b4c4;font-size:12px;line-height:1.5">Moves are measured from the rate in your last alert, so small changes add up. Rates file generated {e(str(a['rates_generated_at_et']))}; T-bills refreshed {e(str(a['tbills_refreshed_at_et']))}. APY, 7-day yield and coupon-equivalent yield are different measurements. Rates change; confirm on the official source before acting. <b>Not investment, tax, or legal advice</b>, and not a recommendation to open or close any account.</p>
<p style="color:#a6b4c4;font-size:12px">You get this because you subscribed to Neon rate alerts at cashscoreboard.com. <a style="color:#00f0ff" href="{{$unsubscribe}}">Unsubscribe</a> · support@cashscoreboard.com</p>
</div></body></html>"""


def ml_request(method: str, path: str, key: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(4):
        req = urllib.request.Request("https://connect.mailerlite.com/api" + path, data=data, method=method,
                                     headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                raw = res.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as err:
            if err.code == 429 or err.code >= 500:
                time.sleep(int(err.headers.get("Retry-After", "2")) if err.headers else 2)
                continue
            raise RuntimeError(f"MailerLite {method} {path} -> HTTP {err.code}: {err.read()[:300]!r}") from None
    raise RuntimeError(f"MailerLite {method} {path} kept failing")


def send(a: dict, env: dict) -> str:
    key = env["MAILERLITE_API_KEY"]
    segment = env[SEGMENT_ENV[a["tier"]]]
    body = {"name": f"Neon alert {a['tier']} {a['drafted_at_et']}", "type": "regular", "segments": [segment],
            "emails": [{"subject": subject(a), "from_name": env.get("ML_FROM_NAME", "cashscoreboard.com"), "from": env.get("ML_FROM", "newsletter@cashscoreboard.com"), "content": render_html(a)}]}
    camp = ml_request("POST", "/campaigns", key, body)
    cid = camp.get("data", {}).get("id")
    if not cid:
        raise RuntimeError("MailerLite did not return a campaign id")
    ml_request("POST", f"/campaigns/{cid}/schedule", key, {"delivery": "instant"})
    return cid


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--rates", default=str(ROOT / "data" / "rates.json"))
    p.add_argument("--state", default=str(ROOT / "data" / "alerts-state.json"))
    p.add_argument("--baseline-rates", help="seed an empty state from this older rates file (demo / backfill)")
    p.add_argument("--out", default=str(ROOT / "alerts-out"))
    p.add_argument("--send", action="store_true")
    p.add_argument("--no-write-state", action="store_true")
    args = p.parse_args(argv)
    data = json.loads(Path(args.rates).read_text())
    sp = Path(args.state)
    state = json.loads(sp.read_text()) if sp.exists() else None
    if args.baseline_rates:
        state, _ = evaluate(None, json.loads(Path(args.baseline_rates).read_text()), "baseline")
    now = datetime.now(ET).strftime("%Y-%m-%d %H:%M %Z")
    new_state, alerts = evaluate(state, data, now)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    summary = []
    env = dict(os.environ)
    can_send = args.send and env.get("MAILERLITE_API_KEY") and all(env.get(v) for v in SEGMENT_ENV.values())
    if args.send and not can_send:
        print("::warning::--send given but MAILERLITE_API_KEY or ML_SEGMENT_* is missing; drafting only")
    failed = False
    for a in alerts:
        stem = f"{now[:10]}-{a['tier']}"
        (out / f"{stem}.html").write_text(render_html(a))
        (out / f"{stem}.txt").write_text(render_text(a))
        (out / f"{stem}.json").write_text(json.dumps(a, indent=1))
        line = f"{a['tier']}: {len(a['moves'])} move(s), {len(a['leader_changes'])} new #1 -> {subject(a)}"
        if can_send:
            try:
                line += f" [sent, campaign {send(a, env)}]"
            except RuntimeError as err:
                failed = True
                line += " [SEND FAILED]"
                print(f"::warning::{err}")
        summary.append(line)
    if not alerts:
        summary.append("No tier crossed its threshold.")
    (out / "summary.txt").write_text("\n".join(summary) + "\n")
    print("\n".join(summary))
    if not args.no_write_state:
        sp.write_text(json.dumps(new_state, indent=1, sort_keys=True) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
