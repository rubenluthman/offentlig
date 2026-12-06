"""Summarize a Fontspector JSON report.

First line, always: the profile (the file name without `fsp-` and `.json`) and its FAIL and WARN counts, so a release sees new
warnings without comparing the JSON files by hand. Then, for the severity named in the second argument (default FAIL), the
count per check id with one sample message.

Exits 1 when the severity is FAIL (the default) and the report contains at least one such result.
"""
import collections, json, pathlib, sys

path = pathlib.Path(sys.argv[1])
d = json.load(open(path))["results"]
sev = sys.argv[2] if len(sys.argv) > 2 else "FAIL"
profile = path.stem.removeprefix("fsp-")
totals = collections.Counter()
c = collections.defaultdict(lambda: [0, set(), ""])
for res in d.values():
    for section in res.values():
        for r in section:
            for s in r.get("subresults", []):
                totals[s.get("severity")] += 1
                if s.get("severity") == sev:
                    e = c[r["check_id"]]
                    e[0] += 1
                    e[1].add(r["filename"].rsplit("/", 1)[-1])
                    e[2] = s.get("message", "").replace("\n", " ")
print(f"{profile}: {totals['FAIL']} FAIL, {totals['WARN']} WARN")
for k, (n, files, m) in sorted(c.items(), key=lambda x: -x[1][0]):
    print(f"{n:4d} {k} ({len(files)} files) | {m[:260]}")

if sev == "FAIL" and c:
    sys.exit(1)
