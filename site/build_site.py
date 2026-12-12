#!/usr/bin/env python3
"""Build the public site from the records in runs/ and events/.

    python3 site/build_site.py [OUTDIR]        (default: public)

Writes OUTDIR/BENCH_HISTORY.jsonl (every record, date order: the parsable file),
OUTDIR/data.json and OUTDIR/index.html.

A run lists only the columns it measured, so the state at a run is the latest cell
per (benchmark, cpu, column) up to and including it. Each run becomes one snapshot
of that full state, which is what template.html draws.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "public")


def load():
    recs = []
    for sub in ("runs", "events"):
        d = os.path.join(ROOT, sub)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if n.endswith(".json"):
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    recs.append(json.load(f))
    return sorted(recs, key=lambda r: (r["date"], r["type"], r["id"]))


def versions(run):
    env = run.get("env", {})
    if "versions" in env:                       # imported snapshot
        return env["versions"]
    return {k: v.get("version", "") for k, v in env.get("tools", {}).items()}


def main():
    recs = load()
    state, snaps = {}, []
    for r in recs:
        if r["type"] != "run":
            continue
        for b, cpu, col, size, ticks, status, *_ in r["cells"]:
            key = f"{b}|{cpu}"
            if status == "OK":
                state.setdefault(col, {})[key] = [size, ticks / 1e6]
            else:
                state.setdefault(col, {})[key] = status
        g = r.get("git", {})
        sha = g.get("sha", "") + ("+dirty" if g.get("dirty") else "")
        snaps.append({"sha": sha, "date": r["date"],
                      "subject": (r.get("note") or "run").split("\n")[0],
                      "versions": versions(r),
                      "cols": {c: dict(v) for c, v in state.items()}})
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "BENCH_HISTORY.jsonl"), "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")
    data = json.dumps(snaps, separators=(",", ":"))
    with open(os.path.join(OUT, "data.json"), "w", encoding="utf-8") as f:
        f.write(data)
    tpl = open(os.path.join(ROOT, "site", "template.html"), encoding="utf-8").read()
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(tpl.replace("/*DATA*/[]", data, 1))
    print(f"{len(snaps)} snapshots, {sum(1 for r in recs if r['type'] == 'event')} events -> {OUT}")


main()
