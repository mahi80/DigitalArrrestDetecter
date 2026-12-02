"""Render a bench result JSON as a markdown table (for the GitHub job summary and logs)."""
import json
import sys

r = json.load(open(sys.argv[1]))
m = r["metrics"]
rss = r.get("peak_rss_mb")
print(f"### {r['name']}\n")
print("| lang | precision | recall | F1 | unparsed |\n|---|---|---|---|---|")
for k in ("all", "en", "hl", "hi"):
    print(f"| {k} | {m[k]['precision']} | {m[k]['recall']} | {m[k]['f1']} | {m[k]['unparsed']} |")
print(f"\nlatency median {r['latency_s']['median']} s" + (f" · peak RSS {rss:.0f} MB" if rss else "") + "\n")
print("BENCH_RESULT " + json.dumps(r))
