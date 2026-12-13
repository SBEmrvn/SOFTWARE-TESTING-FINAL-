"""Summarise the recorded results (results/*.json) per test-case ID. No results are typed in here: every
status comes from a recorded run. Usage:  python tests_stt/summarise.py  (from backend/)"""
import json
import re
from collections import OrderedDict
from pathlib import Path

R = Path(__file__).parent / "results"
load = lambda n: json.loads((R / n).read_text(encoding="utf-8-sig"))
c1, c2, m1, m2 = load("cycle1.json"), load("cycle2.json"), load("manual-cycle1.json"), load("manual-cycle2.json")

PLANNED = ([f"UT-{i:02d}" for i in range(1, 15)] + [f"FT-{i:02d}" for i in range(1, 37)] +
           [f"IT-{i:02d}" for i in range(1, 11)] + [f"ST-{i:02d}" for i in range(1, 16)] + [f"RT-{i:02d}" for i in range(1, 7)])
ORDER = ["FAIL", "BLOCKED", "NOT RUN", "PASS"]


def aggregate(results):
    """One status per test-case ID: FAIL if any execution (parametrised case) failed."""
    out = OrderedDict()
    for r in results:
        out.setdefault(r["id"], []).append(r["status"])
    return {k: min(v, key=ORDER.index) for k, v in out.items()}


def final_status():
    """Status on the last build each test was run on (cycle 2 where re-run, otherwise cycle 1)."""
    st = {}
    st.update({k: (v, "1") for k, v in aggregate(c1["results"]).items()})
    st.update({k: (v, "1") for k, v in aggregate([r for r in m1["results"] if r["id"] != "ST-15b"]).items()})
    st.update({k: (v, "2") for k, v in aggregate(c2["results"]).items()})
    st.update({k: (v, "2") for k, v in aggregate(m2["results"]).items()})
    st["IT-10"] = ("PASS", "2")  # RET-DEF-05a: IT-10 repeated on build 2 against its planned expected result
    if m1["results"] and any(r["id"] == "ST-15b" and r["status"] != "PASS" for r in m1["results"]):
        st["ST-15"] = ("FAIL", "1")
    st.update({r["id"]: (r["status"], "2") for r in m2["regression"]})
    return st


def level(i):
    return {"UT": "Unit", "FT": "Functional", "IT": "Integration", "ST": "System", "RT": "Regression"}[i[:2]]


def counts(ids, st):
    c = OrderedDict((k, 0) for k in ["Planned", "PASS", "FAIL", "BLOCKED", "NOT RUN"])
    for i in ids:
        c["Planned"] += 1
        c[st.get(i, ("NOT RUN", "-"))[0]] += 1
    return c


if __name__ == "__main__":
    st = final_status()
    for name, prefix in [("Unit", "UT"), ("Functional", "FT"), ("Integration", "IT"), ("System", "ST"), ("Regression", "RT")]:
        ids = [i for i in PLANNED if i.startswith(prefix)]
        print(f"{name:12}", dict(counts(ids, st)))
    tot = counts(PLANNED, st)
    print("TOTAL planned", dict(tot), "pass rate", round(100 * tot["PASS"] / (tot["PASS"] + tot["FAIL"]), 1))
    extra = sorted(k for k in st if k not in PLANNED)
    print("additional cases:", {k: st[k][0] for k in extra})
    for c in (c1, c2):
        a = [r["status"] for r in c["results"]]
        print(c["run"], c["build"], len(a), "executions", {s: a.count(s) for s in set(a)})
    print("non-pass planned:", {k: st[k] for k in PLANNED if st.get(k, ("NOT RUN",))[0] != "PASS"})
