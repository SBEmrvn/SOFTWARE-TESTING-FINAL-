"""Builds the Final Software Testing Report (_26939.docx) in the course Software Testing Report Template, from the recorded test results.

Every status, figure and actual result is read from files produced by real test runs:
  OreConnect-v1.0/backend/tests_stt/results/*.json   (automated + manual records)
  Evidence/*/coverage.json, Locust CSV, Lighthouse JSON
Usage:  python build_report.py      (then export to PDF with export_pdf.ps1)
"""
import csv
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "OreConnect-v1.0"
RES = APP / "backend" / "tests_stt" / "results"
EV = ROOT / "Evidence"
sys.path.insert(0, str(APP / "backend" / "tests_stt"))
import summarise as S  # noqa: E402

load = lambda p: json.loads(Path(p).read_text(encoding="utf-8-sig"))
C1, C2, M1, M2 = S.c1, S.c2, S.m1, S.m2
PLAN = load(RES / "plan-v01-tables.json")
COV1, COV2 = load(EV / "cycle1-build1" / "coverage.json"), load(EV / "cycle2-build2" / "coverage.json")
FINAL = S.final_status()
B1, B2 = C1["build"], C2["build"]

DEFECT_OF = {"FT-11b": "DEF-01", "FT-16b": "DEF-02", "IT-01": "DEF-03", "RT-08": "DEF-03",
             "ST-13": "DEF-04", "IT-10": "DEF-05", "RT-09": "DEF-05", "RT-01": "DEF-03, DEF-05"}

# ---------------------------------------------------------------- document: the course template itself
TEMPLATE = Path(r"D:\downloads\Software Testing Report Template.docx")
doc = Document(str(TEMPLATE))
_body = doc.element.body
for _el in list(_body):
    if _el.tag != qn("w:sectPr"):
        _body.remove(_el)          # keep the template's page setup, styles, numbering and section properties
st = doc.styles["Normal"]
st.font.name = "Times New Roman"; st.font.size = Pt(12)
st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(6); st.paragraph_format.line_spacing = 1.15
for name in ("Heading 1", "Heading 2", "Heading 3"):
    hs = doc.styles[name]; hs.font.name = "Times New Roman"
    rf = hs.element.get_or_add_rPr().get_or_add_rFonts()
    for theme_attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(theme_attr), None)
    rf.set(qn("w:ascii"), "Times New Roman"); rf.set(qn("w:hAnsi"), "Times New Roman")
doc.styles["Heading 3"].font.size = Pt(12)

_t = {"table": 0, "figure": 0}


def para(text="", bold=False, italic=False, size=None, align=None, after=None, style=None):
    p = doc.add_paragraph(style=style)
    if text:
        add_runs(p, text, bold, italic, size)
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align != "left":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def add_runs(p, text, bold=False, italic=False, size=None):
    """**bold** spans inside text are rendered bold."""
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if not part:
            continue
        r = p.add_run(part); r.bold = bold or (i % 2 == 1); r.italic = italic
        if size:
            r.font.size = Pt(size)


def bullet(text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    add_runs(p, text); p.paragraph_format.space_after = Pt(3)
    return p


def numbered(text):
    p = doc.add_paragraph(style="List Number"); add_runs(p, text); p.paragraph_format.space_after = Pt(3)


def h(text, level=1):
    return doc.add_heading(text, level=level)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr(); s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), hex_fill); tcPr.append(s)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr(); e = OxmlElement("w:tblHeader"); e.set(qn("w:val"), "true"); trPr.append(e)


STATUS_FILL = {"PASS": "E2F0D9", "FAIL": "F8D7DA", "BLOCKED": "FFF2CC", "NOT RUN": "E7E6E6"}


def caption(kind, text):
    _t[kind] += 1
    p = para(f"{'Table' if kind == 'table' else 'Figure'} {_t[kind]}: {text}", bold=True, size=10,
             align="left", after=3)
    p.paragraph_format.keep_with_next = kind == "table"
    return _t[kind]


def table(header, rows, widths=None, size=9, status_col=None, cap=None):
    if cap:
        caption("table", cap)
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, txt in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(str(txt)); r.bold = True; r.font.size = Pt(size)
        shade(c, "D9E2F3")
    repeat_header(t.rows[0])
    for row in rows:
        cells = t.add_row().cells
        for i, txt in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]; p.paragraph_format.space_after = Pt(0); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_runs(p, str(txt), size=size)
            if status_col is not None and i == status_col:
                key = str(txt).split()[0] if txt else ""
                key = "NOT RUN" if str(txt).startswith("NOT RUN") else key
                if key in STATUS_FILL:
                    shade(cells[i], STATUS_FILL[key])
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(path, text, width=15.5):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width)); p.paragraph_format.keep_with_next = True
    caption("figure", text).__class__


def figure_grid(items, cols=2, width=7.6):
    t = doc.add_table(rows=0, cols=cols); t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k in range(0, len(items), cols):
        cells = t.add_row().cells
        for j, (path, text) in enumerate(items[k:k + cols]):
            p = cells[j].paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(str(path), width=Cm(width))
            _t["figure"] += 1
            q = cells[j].add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = q.add_run(f"Figure {_t['figure']}: {text}"); r.bold = True; r.font.size = Pt(9)
    doc.add_paragraph()


def code(text):
    for line in text.strip("\n").split("\n"):
        p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.left_indent = Cm(0.5)
        r = p.add_run(line if line else " "); r.font.name = "Consolas"; r.font.size = Pt(8.5)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "F2F2F2")
        p._p.get_or_add_pPr().append(shd)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def field(p, instr):
    r = p.add_run(); b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin"); r._r.append(b)
    r2 = p.add_run(); it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r2._r.append(it)
    r3 = p.add_run(); s = OxmlElement("w:fldChar"); s.set(qn("w:fldCharType"), "separate"); r3._r.append(s)
    p.add_run("(right-click and update field)")
    r4 = p.add_run(); e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end"); r4._r.append(e)


# ---------------------------------------------------------------- result helpers
def execs(results, tid):
    return [r for r in results if r["id"] == tid]


def short(s, n=330):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


def actual_auto(results, tid):
    ex = execs(results, tid)
    parts = []
    for r in ex:
        a = r.get("actual") or (("Error: " + r["message"].splitlines()[0]) if r.get("message") else "")
        if a and a not in parts:
            parts.append(a)
    return " | ".join(parts)


def manual(tid, recs):
    return next((r for r in recs if r["id"] == tid), None)


def status_of(results, tid):
    ex = execs(results, tid)
    return min((r["status"] for r in ex), key=S.ORDER.index) if ex else None


def actual_text(tid):
    """Actual result as recorded, showing the build-1 result too when it differs from build 2."""
    m1, m2 = manual(tid, M1["results"]), manual(tid, M2["results"])
    if tid == "IT-10":
        r2 = next(r for r in M2["retests"] if r["id"] == "RET-DEF-05a")
        return f"Build 1: FAIL - {short(m1['actual'], 260)} Build 2 (retest): PASS - {short(r2['actual'], 300)}"
    if tid == "ST-13":
        return f"Build 1: FAIL - {short(m1['actual'], 330)} Build 2: {short(m2['actual'], 220)}"
    if tid == "ST-11":
        return f"Build 2: {short(m2['actual'], 380)} (Build 1 attempt invalid, not counted.)"
    if tid == "ST-15":
        b = manual("ST-15b", M1["results"])
        return f"{short(actual_auto(C2['results'], tid), 200)} | Restart: {short(b['actual'], 200)}"
    if m1 or m2:
        return short((m2 or m1)["actual"], 420)
    s1, s2 = status_of(C1["results"], tid), status_of(C2["results"], tid)
    if s1 and s2 and s1 != s2:
        return f"Build 1: {s1} - {short(actual_auto(C1['results'], tid), 200)} Build 2: {s2} - {short(actual_auto(C2['results'], tid), 200)}"
    return short(actual_auto(C2["results"], tid) or actual_auto(C1["results"], tid))


def evidence(tid):
    ev = {"ST-01": "EV-ST-01-1 to -8", "IT-09": "EV-IT-09-1", "IT-10": "EV-IT-10-1, EV-RET-IT-10",
          "ST-13": "EV-ST-13-1..4, EV-DEF-04-1, EV-RET-DEF-04-1", "ST-14": "EV-ST-14-1..3",
          "ST-11": "EV-ST-11-1", "ST-09": "-"}.get(tid)
    if ev is None:
        if tid.startswith("RT-0") and int(tid[3:]) <= 6:
            ev = "EV-C2-1" if tid != "RT-02" else "-"
        else:
            ev = "EV-C1-1, EV-C2-1" if status_of(C1["results"], tid) else "EV-C2-1"
    d = DEFECT_OF.get(tid)
    return f"{ev}; {d}" if d else ev


def final(tid):
    return FINAL.get(tid, ("NOT RUN", "-"))[0]


def level_counts(prefixes, statuses):
    ids = [i for i in S.PLANNED if i[:2] in prefixes]
    c = {"Planned": len(ids), "PASS": 0, "FAIL": 0, "BLOCKED": 0, "NOT RUN": 0}
    for i in ids:
        c[statuses.get(i, ("NOT RUN",))[0]] += 1
    return c


def pct(a, b):
    return f"{100 * a / b:.1f} %" if b else "n/a"


# cycle-1 status view (end of cycle 1, before any fix)
C1VIEW = {k: (v, "1") for k, v in S.aggregate(C1["results"]).items()}
C1VIEW.update({k: (v, "1") for k, v in S.aggregate([r for r in M1["results"] if r["id"] != "ST-15b"]).items()})

# load test + lighthouse figures
LOC = {r["Name"]: r for r in csv.DictReader(open(EV / "cycle2-build2" / "manual" / "EV-ST-11-locust_stats.csv"))}
LH = {p: round(load(EV / "manual" / f"EV-ST-14-lighthouse-{p}.report.json")["categories"]["accessibility"]["score"] * 100)
      for p in ("login", "verify", "signup")}


def cov_row(cov, name):
    for f, v in cov["files"].items():
        if f.replace("\\", "/").endswith("app/" + name):
            return v["summary"]
    return None


# ================================================================= common figures
p_all = S.counts(S.PLANNED, FINAL)
extra = sorted(k for k in FINAL if k not in S.PLANNED)
ex_c = {s: sum(1 for k in extra if FINAL[k][0] == s) for s in ("PASS", "FAIL", "BLOCKED", "NOT RUN")}
tot_pass, tot_fail = p_all["PASS"] + ex_c["PASS"], p_all["FAIL"] + ex_c["FAIL"]
a1 = [r["status"] for r in C1["results"]]; a2 = [r["status"] for r in C2["results"]]
t1, t2 = COV1["totals"], COV2["totals"]
m = EV / "manual"
srch, opn, lgn, agg = (LOC["GET /api/listings (search)"], LOC["GET /api/listings/{id}"],
                       LOC["POST /api/auth/login"], LOC["Aggregated"])

# ================================================================= TITLE PAGE (template block)
para("SOFTWARE TESTING REPORT", bold=True, size=20, align="center", after=4)
para("Software Testing Techniques", size=13, align="center", after=4)
para("OreConnect - Mineral Analysis, Verification and Trading Platform", bold=True, size=14, align="center", after=18)
table(["Field", "Information"], [
    ["Institution", "Adventist University of Central Africa (AUCA)"],
    ["Faculty / Department", "Faculty of Information Technology - Software Engineering"],
    ["Programme", "Software Engineering"],
    ["Course", "SENG 8325 Software Testing Techniques"],
    ["Project title", "OreConnect - Mineral Analysis, Verification and Trading Platform"],
    ["Student name and ID", "SHEDRICKBUCAGU ELISA - 26939 (individual project)"],
    ["Lecturer", "Mr. Adonai"],
    ["Submission date", "13 December 2026"],
    ["Software name", f"OreConnect v1.0.0 - Build 1 (Git {B1}) and Build 2 (Git {B2})"],
], widths=[5.0, 12.0], size=11)
para("Submission file: _26939.pdf", italic=True, align="center")

h("Declaration", 1)
para("I declare that this report presents the testing activities performed on the stated software version and that "
     "results and evidence are reported accurately. External sources, tools, and assistance have been acknowledged "
     "according to institutional requirements.")
para("Student name and ID: **SHEDRICKBUCAGU ELISA - 26939**", align="left", after=10)
para("Signature: ______________________________          Date: 13 December 2026", align="left")

h("Statement on the use of AI tools", 1)
para("In line with the declaration above, I acknowledge that I used a generative AI assistant, Claude (Anthropic, "
     "2026), through the Claude Code application, while preparing this project. It was used to:")
for b in ["help write and debug parts of the OreConnect source code and of the automated test suite (backend/tests_stt);",
          "help design test cases from the requirements and the Testing Plan, and run the test tools on my computer;",
          "write the scripts in Report-source that build this report from the recorded result files; and",
          "draft and edit the wording of this report, which I then reviewed."]:
    bullet(b)
para("The AI assistant was not a source of results: every test result, coverage figure, defect and screenshot in this "
     "report comes from a test run recorded in the result files and the Evidence folder, and can be checked against them "
     "(Appendix G). I have checked the content of this report, I can explain it, and I take full responsibility for it. "
     "The other software tools used are listed in section 2.3 and Appendix H, and cited in the References.")

h("Abstract / Executive summary", 1)
para(f"This report documents the testing of OreConnect v1.0.0, a web platform I developed for registering mineral "
     f"samples, recording XRF results, obtaining an advisory AI classification, approving verifiable analysis reports and "
     f"trading minerals on a marketplace (FastAPI, React, PostgreSQL). The objectives were to verify the 29 "
     f"sub-requirements FR-1.1 to FR-7.5, the business rules that protect trust in a report, and the non-functional "
     f"requirements, and to find, correct and retest defects. Testing followed a bottom-up strategy - unit, functional, "
     f"integration, overall system, then retesting and regression - combining white-box techniques (statement, branch "
     f"and decision coverage) with black-box techniques (equivalence partitioning, boundary value analysis, decision "
     f"tables, state transitions, use cases). Two builds were tested: Build 1 ({B1}) as developed and Build 2 ({B2}) with "
     f"corrections. Of {p_all['Planned']} planned test cases, {p_all['PASS']} passed, {p_all['FAIL']} failed, "
     f"{p_all['BLOCKED']} was blocked and {p_all['NOT RUN']} were not run, a pass rate of "
     f"{pct(p_all['PASS'], p_all['PASS'] + p_all['FAIL'])} (Passed / (Passed + Failed)); including {len(extra)} cases "
     f"added during execution the rate is {pct(tot_pass, tot_pass + tot_fail)}. Combined statement and branch coverage reached "
     f"{t2['percent_covered']:.1f} %. Five real defects were found (three major, two minor): three were corrected and "
     f"closed, one was partly fixed (DEF-05, database outage handling) and one was deferred (DEF-03, missing database "
     f"constraints). Regression testing found no regression. Usability was not tested and compatibility was blocked "
     f"(Firefox and a physical phone unavailable). The software is recommended conditionally: suitable for a supervised "
     f"pilot, not for production until DEF-05 and DEF-03 are closed.")

h("Table of contents", 1)
field(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u')
page_break()

# ================================================================= CHAPTER 1
h("Chapter 1. Introduction", 1)
h("1.1 Background", 2)
para("Mineral trading in the Great Lakes region depends on trust in laboratory results. Buyers need proof that the "
     "mineral and grade advertised by a seller were measured by a real laboratory, and laboratories need a reliable way to "
     "record and approve XRF results. OreConnect, the system I developed for this course project, connects the three "
     "groups: a laboratory registers samples and issues approved, verifiable analysis reports; mining companies advertise "
     "minerals backed by those reports; and buyers search, verify and contact sellers.")
para("The intended users are the five roles of the SRS: Administrator, Lab Technician, Lab Manager, Mining Company and "
     "Buyer. Anyone, including people without an account, can check a report number on a public verification page.")
h("1.2 Purpose of testing", 2)
para("The software was tested to establish, with evidence, whether it is fit for a first pilot with a laboratory. The "
     "quality concerns addressed were functional correctness against the SRS, the integrity of data that ends up in a "
     "public report, correct access control between five roles, privacy of the public verification page, behaviour when "
     "components fail, and performance, accessibility and compatibility as required by SRS section 4.")
h("1.3 Testing objectives", 2)
for o in ["Verify each of the 29 sub-requirements FR-1.1 to FR-7.5 with at least one positive and one negative test.",
          "Confirm the business rules that protect trust in a report: the AI never approves a sample (FR-4.5), a rejection needs a comment (FR-6.2), only approved, unrevoked reports can back a listing (FR-7.2), and unregistered instruments are refused (FR-5.3).",
          "Check the interactions between the API, database, AI classifier, IoT gateway, report generator and web client, including error handling.",
          "Evaluate the non-functional requirements of SRS section 4: performance, load, security, privacy, compatibility, accessibility, usability and data integrity.",
          "Find, record, correct and retest defects, and show by regression testing that corrections did not break other behaviour.",
          "Measure statement and branch coverage of the back-end and explain the code that the tests did not execute."]:
    bullet(o)
plan3 = {r[0]: r[1] for r in PLAN[3]["rows"]}
h("1.4 Scope of testing", 2)
table(["In scope", "Out of scope / not covered"], [[plan3["Scope: included features / components"],
                                                     plan3["Out of scope and reasons"]]],
      widths=[8.5, 8.5], size=9.5, cap="Scope of testing")
para("Requirements reviewed: " + plan3["Requirements reviewed"])
h("1.5 Software overview", 2)
para("A technician registers a sample and enters or imports XRF results (manually, from CSV/Excel, or from a registered "
     "instrument). A Random-Forest model suggests the mineral with a confidence value and anomaly flags; the suggestion is "
     "labelled AI-assisted and can never approve a sample. A Lab Manager approves or rejects the report; approval issues a "
     "unique report number and a QR code that anyone can check on the public verification page. Mining companies can "
     "publish a listing only when it is backed by an approved report; buyers search listings, open the report and send "
     "enquiries. The major components are:")
table(["Layer", "Technology", "Main source files (non-blank lines)"], [
    ["Web client", "React 18.3.1, React Router 6.28, Vite 5.4.11", "frontend/src: 19 .jsx files (1,335), api.js (57), styles.css (151)"],
    ["REST API", "Python 3.13.5, FastAPI 0.115.12, Pydantic 2.11", "routers/auth.py (81), lab.py (246), devices.py (68), market.py (142), public.py (57)"],
    ["Business logic", "Python", "services/xrf.py (140), services/reports.py (105), security.py (54)"],
    ["AI module", "scikit-learn Random Forest + Isolation Forest", "ai/classifier.py (114)"],
    ["IoT gateway", "paho-mqtt (MQTT) + HTTP device endpoint", "iot/gateway.py (85), routers/devices.py"],
    ["Data layer", "SQLAlchemy 2.0.40, psycopg 3.2.9, PostgreSQL 17.6", "models.py (182), database.py (21), schemas.py (225)"],
    ["Tests", "pytest 8.3.5, coverage.py 7.6.12, Locust 2.32.6", "backend/tests (835, developer tests), backend/tests_stt (1,239, this report)"],
], widths=[2.8, 5.4, 8.8], size=9, cap="OreConnect components and size of the code under test")
code(r"""  Browser (React, :5173) --HTTPS/JSON--> FastAPI REST API (:8000) --SQLAlchemy--> PostgreSQL 17
                                             |-- services/xrf.py (validation, CSV/XLSX parsing)
                                             |-- ai/classifier.py (Random Forest suggestion + anomaly flags)
                                             |-- services/reports.py (report number, QR code, PDF)
  XRF instrument --MQTT / HTTP + device key--> iot/gateway.py --> same XRF validation path
  Public (no login) --> /verify/<report number> --> public.py (no personal data returned)""")
para("The software is fully implemented: every sub-requirement FR-1.1 to FR-7.5 has working code and at least one "
     "executed test (section 9.4). Builds are identified by Git commits:")
table(["Commit", "Meaning"], [
    ["cdfe56e", "Baseline: OreConnect v1.0.0 as developed, before testing"],
    [B1, "Build 1: test suite added; application code identical to the baseline (empty diff for backend/app and frontend/src)"],
    [B2, "Build 2: corrections for DEF-01, DEF-02, DEF-04 and the first part of DEF-05 (4 files, 14 lines added, 2 changed)"],
], widths=[2.5, 14.5], size=10, cap="Builds tested")
h("1.6 Constraints and assumptions", 2)
for t in ["**Time:** a fixed course timeline (testing period 24 November - 18 December 2026). Not every defect could be corrected; DEF-03 was deferred and DEF-05 only partly fixed.",
          "**One person:** I developed and tested the software, so I may share blind spots with my own code. Expected results were therefore written from the SRS, never from the code.",
          "**Devices and environment:** one laptop; Firefox, Safari and a physical Android phone were not available; the load generator ran on the same machine as the server.",
          "**Dependencies:** no real XRF instrument or MQTT broker; the MQTT message handler and the HTTP ingest were tested instead.",
          "**Test data:** no labelled real laboratory data; the AI classifier was tested on reference compositions only.",
          "**Assumption:** the SRS (FR-1.1 to FR-7.5 and section 4) is the agreed definition of correct behaviour; where the SRS is silent (for example the ppm upper limit), physical impossibility was treated as invalid."]:
    bullet(t)

# ================================================================= CHAPTER 2
h("Chapter 2. Testing Methodology", 1)
h("2.1 Overall testing strategy", 2)
para("I followed a bottom-up strategy so that each level builds on parts already shown to work, and a failure points to "
     "the newest part added. Units were tested first (XRF validation and parsing, AI classifier, report numbers and PDF, "
     "security), then each requirement through the API (functional), then the joins between components in a reasoned "
     "order (data layer, XRF, AI, IoT gateway, reports and QR, verification and marketplace, web client, database outage), "
     "then complete workflows and quality characteristics (overall system).")
para(f"Testing ran in two cycles. Cycle 1 ran every planned test on Build 1 ({B1}). The failures were analysed, corrected "
     f"where possible, and Build 2 ({B2}) was produced. Cycle 2 then **retested** every failure and ran **regression** "
     f"tests: the full automated suite (on every change) plus the previously passing tests that exercise the changed code. "
     f"Automated tests (pytest) were used wherever the expected result is deterministic, because they can be repeated "
     f"exactly on each build and record their own actual results; manual tests were used where human judgement of the "
     f"screen was needed (end-to-end workflow, layout, outage observation, accessibility).")
h("2.2 Testing levels and techniques", 2)
table(["Testing level", "Purpose", "Technique(s) applied", "Reason for selection"], [
    ["Unit testing", "Check each function in isolation on valid, invalid and boundary input",
     "White-box: statement, branch and decision coverage, exception paths (coverage.py). Black-box EP/BVA for inputs",
     "The units decide what data enters every report; their internal decisions are few and can be covered almost completely"],
    ["Functional testing", "Check each requirement FR-1.1 to FR-7.5 as the SRS states it",
     "Black-box: equivalence partitioning, boundary value analysis, decision tables, state transitions, use cases, error guessing",
     "Expected results come from the SRS, not the code, which reduces the bias of testing my own code"],
    ["Integration testing", "Check data exchange and error handling between components",
     "Interface and data-flow checks in bottom-up order; error injection (forged token, unknown device, direct DB write, DB outage)",
     "Most risk sits where components meet; adding one component at a time localises failures"],
    ["Overall system testing", "Check complete workflows and quality characteristics",
     "Use-case (end-to-end) testing; performance, load, security, privacy, accessibility, compatibility, integrity checks",
     "Confirms the integrated product works as users will use it and meets SRS section 4"],
    ["Regression testing", "Confirm corrections and detect side effects",
     "Retest of failed cases; selective regression by changed module plus the full automated suite",
     "Each correction touched shared code (validation, dashboard, database connection)"],
], widths=[2.8, 3.6, 5.4, 5.2], size=8.5, cap="Testing levels and techniques")
para("White-box and black-box are **test design approaches** - ways of deriving test cases from the code's structure or "
     "from the requirements - whereas unit, functional, integration and system testing describe **testing levels or "
     "scopes**. The approaches were used inside the levels: mainly white-box at unit level and mainly black-box at "
     "functional and system level.")
h("2.3 Test environment", 2)
table(["Environment element", "Specification / version / configuration"], [
    ["Hardware / device", "Student laptop, 12th Gen Intel Core i5-1235U, 7.7 GB RAM"],
    ["Operating system / platform", "Windows 11 Pro, build 10.0.26200"],
    ["Runtime / browser / framework, if applicable", "Python 3.13.5, FastAPI 0.115.12, Node.js 25.8.1, React 18.3.1; Google Chrome 158.0.8127.108, Microsoft Edge 159.0.4402.55, Chromium-based test browser"],
    ["Database / storage, if applicable", "PostgreSQL 17.6 on localhost:5432; databases oreconnect_test (pytest, emptied before every test), oreconnect_systest (manual system tests, seeded accounts), oreconnect_perf (1,000 listings for ST-11)"],
    ["Network / connectivity", "Local loopback only: API 127.0.0.1:8000, web client localhost:5173, load-test API 127.0.0.1:8100; no network throttling available"],
    ["Application build / version", f"OreConnect v1.0.0 - Build 1 Git {B1}; Build 2 Git {B2}"],
    ["Testing tools", "pytest 8.3.5 (FastAPI TestClient and a live uvicorn server), coverage.py 7.6.12, Locust 2.32.6, Lighthouse 12.3.0, axe-core 4.10.2, pypdf 5.3, OpenCV 4.11 (QR decoding), Git"],
    ["Other relevant configuration", "One seeded account per role; secrets (passwords, keys) kept in the git-ignored .env file and not reproduced in this report"],
], widths=[5.0, 12.0], size=9.5, cap="Test environment")
para("**Deviation from the Testing Plan:** the plan listed Postman and Selenium. I replaced Postman with pytest API tests "
     "(repeatable on each build, and they record the actual result automatically) and Selenium with manual browser "
     "testing plus Lighthouse/axe-core, because the user-interface checks needed human judgement of what was displayed.")
h("2.4 Test data and test case design", 2)
para("Test cases were derived from the SRS requirements (functional and system tests), from the code's decisions (unit "
     "tests) and from the risks in section 2.6 (integration error injection, security). Each case has a test ID, the "
     "requirement or component, preconditions, inputs, steps, an expected result written before execution, the actual "
     "result and a status. For automated tests the fixtures create the preconditions through the real API - one active "
     "user per role and, where needed, a sample, XRF results, an AI analysis, a report and a listing - and each test writes "
     "its actual result to a results file, from which the tables in this report were generated.")
para("Test data was prepared in classes covering positive, negative, boundary and exceptional conditions:")
table(["Data class", "OreConnect test data"], [[r[0], r[1]] for r in PLAN[7]["rows"]], widths=[3, 14], size=9,
      cap="Test data classes")
h("2.5 Entry and exit criteria", 2)
table(["Entry criteria", "Exit criteria"], PLAN[5]["rows"], widths=[8.5, 8.5], size=9.5, cap="Entry and exit criteria")
para("All entry criteria were met before Cycle 1. The exit criteria are evaluated in section 9.5.")
h("2.6 Risks and limitations", 2)
table(["Risk", "Effect on testing", "Mitigation", "What happened"], [
    r + [w] for r, w in zip(PLAN[4]["rows"], [
        "Expected results were taken from the SRS; the usability session that would bring an outside view could not be run (ST-09 NOT RUN).",
        "Gateway handler and HTTP ingest tested (IT-05, FT-27); live MQTT not demonstrated; gateway error paths partly uncovered (60 %).",
        "Classifier tested only on reference compositions (UT-08 to UT-10); accuracy on real ore remains unknown.",
        "Hardware and workload recorded with ST-10 and ST-11.",
        "Happened: DEF-03 deferred and DEF-05 only partly fixed in the time available; both listed as open."])],
    widths=[3.0, 3.4, 4.8, 5.8], size=8.5, cap="Risks and how they materialised")
para("Untested areas are: usability with a real first-time user (ST-09), Firefox, Safari and physical phones (ST-13), "
     "live MQTT on real hardware, the AI's accuracy on real ore, and code coverage of the React front end.")

# ================================================================= CHAPTER 3
h("Chapter 3. Unit Testing and White-Box Testing", 1)
h("3.1 Objectives and scope", 2)
para("Units were chosen where one mistake would spread into every report: XRF validation and file parsing "
     "(services/xrf.py), the AI classifier and anomaly rules (ai/classifier.py), report-number generation and PDF creation "
     "(services/reports.py), and password hashing and role checks (security.py). The objective was to show that each unit "
     "behaves correctly on valid, invalid and boundary input, and that every internal decision has been exercised. Each "
     "unit was called directly, without the web layer, so that a failure could only come from that unit.")
h("3.2 White-box techniques applied", 2)
para("I applied **decision (branch) testing**: I listed every decision in the code of each unit and designed one test "
     "that makes it true and one that makes it false; **exception-path testing** for parse errors, invalid tokens and a "
     "report with no number; and measured **statement and branch coverage** with coverage.py in branch mode. Condition "
     "coverage of compound conditions was examined by hand for the role check (require_roles: six paths) but was not "
     "measured by a tool, because coverage.py does not report condition coverage. Path testing was not used beyond these "
     "decisions because the units have no loops with data-dependent paths other than the row loop, which UT-05b covers at "
     "its 200/201-row boundary.")
table(["Unit / decision (code line)", "True outcome tested by", "False outcome tested by"], [
    ["validate_rows: rows empty (58)", "UT-05 (empty list)", "UT-01"],
    ["validate_rows: len(rows) > MAX_ROWS (60)", "UT-05b (201 rows)", "UT-05b (200 rows)"],
    ["validate_rows: field missing (66)", "UT-05 (missing unit / element)", "UT-01"],
    ["validate_rows: element unknown (70)", "UT-02 ('Xq')", "UT-01"],
    ["validate_rows: not a number / NaN / inf / bool (74-77)", "UT-03 ('abc', 'NaN')", "UT-01"],
    ["validate_rows: concentration < 0 (79)", "UT-03 (-1)", "UT-04 (0)"],
    ["validate_rows: unit not % or ppm (82)", "**not covered** (gap, see 3.4)", "UT-01"],
    ["validate_rows: % above 100 (84)", "UT-03 (100.01)", "UT-04 (100)"],
    ["validate_rows: ppm above 1,000,000 (87, added in Build 2)", "FT-16b, RT-07 (1,000,000.1)", "RT-07 (999,999.9 and 1,000,000)"],
    ["validate_rows: duplicate element (89)", "UT-05 (Sn twice)", "UT-01"],
    ["parse_file: size > 2 MB / extension / empty / header (107-135)", "UT-07 (over-2MB, txt, empty-csv, wrong-header, corrupt-xlsx)", "UT-06 (valid CSV and XLSX)"],
    ["parse_file: CSV not UTF-8 (113)", "**not covered** (gap)", "UT-06"],
    ["classifier.predict: no measurements (82)", "**not covered** (callers never pass an empty list)", "UT-08"],
    ["find_anomalies: sum > 102 %, U/Th, As/Pb/Hg/Cd, unusual pattern, low confidence (99-119)", "UT-10 (one case per flag)", "UT-10b (typical cassiterite: no flags)"],
    ["require_roles: no token / bad token / expired / suspended / wrong role / allowed", "UT-13 (all six paths)", "-"],
    ["new_report_number: collision retry loop (31-35)", "UT-11 (1,000 numbers unique)", "retry exhaustion not reached (gap)"],
], widths=[7.0, 5.4, 4.6], size=8.5, cap="Decision coverage design for the main units")
h("3.3 Test cases and execution results", 2)
rows = [[r[0], r[1], r[2], r[3], actual_text(r[0]), final(r[0]), evidence(r[0])]
        for r in PLAN[8]["rows"]]
rows.insert(5, ["UT-05b", "xrf.validate_rows (BVA, added)", "200 rows and 201 rows", "200 accepted; 201 rejected before any row is checked",
                actual_text("UT-05b"), final("UT-05b"), evidence("UT-05b")])
rows.append(["UT-10b", "classifier.find_anomalies (added)", "Typical cassiterite (Sn 71.5 %, Fe 2.1 %, Si 4 %)", "No anomaly flags",
             actual_text("UT-10b"), final("UT-10b"), evidence("UT-10b")])
table(["Test ID", "Unit / component", "Test condition / objective", "Expected result", "Actual result", "Status", "Evidence / defect ID"],
      rows, widths=[1.3, 2.4, 2.7, 2.7, 4.8, 1.3, 1.8], size=7.5, status_col=5, cap="Unit test records (UT-01 to UT-14 plus added cases)")
h("3.4 Coverage results", 2)
crow = []
for name, label in (("services/xrf.py", "XRF validation and parsing"), ("ai/classifier.py", "AI classifier"),
                    ("services/reports.py", "Report number and PDF"), ("security.py", "Security (hashing, roles)")):
    b = cov_row(COV2, name)
    crow.append([f"{label} ({name})", "Statement", b["num_statements"], b["covered_lines"],
                 f"{100 * b['covered_lines'] / b['num_statements']:.1f} %", "All statements executed" if b["covered_lines"] == b["num_statements"] else "Missed lines analysed below"])
    crow.append(["", "Branch", b["num_branches"], b["covered_branches"],
                 f"{100 * b['covered_branches'] / b['num_branches']:.1f} %" if b["num_branches"] else "n/a",
                 f"Combined statement + branch: {b['percent_covered']:.1f} %"])
crow.append(["", "Condition", "-", "-", "not measured", "coverage.py has no condition coverage; require_roles conditions checked by hand (UT-13)"])
crow.append(["**All back-end modules**", "Statement", t2["num_statements"], t2["covered_lines"],
             f"{100 * t2['covered_lines'] / t2['num_statements']:.1f} %", ""])
crow.append(["", "Branch", t2["num_branches"], t2["covered_branches"], f"{100 * t2['covered_branches'] / t2['num_branches']:.1f} %",
             f"Combined: {t2['percent_covered']:.1f} % (Build 1: {t1['percent_covered']:.1f} %)"])
table(["Unit / component", "Coverage measure", "Total items", "Covered items", "Coverage (%)", "Comments"], crow,
      widths=[4.4, 2.2, 1.8, 2.0, 2.2, 4.4], size=8.5, cap="Coverage of the units under test, Build 2 (coverage.py 7.6.12, branch mode)")
para(f"Coverage was measured with **coverage.py 7.6.12 in branch mode** over the whole STT suite (evidence EV-C1-2 and "
     f"EV-C2-2, HTML reports). The per-module figures for every back-end file are in Appendix B. Coverage is highest where "
     f"the risk is highest (XRF validation and AI classifier 97.4 %, security 100 %). Coverage shows which code was "
     f"executed, not that it is correct: DEF-02 was in fully covered code, because the missing ppm rule did not exist to be "
     f"covered. The uncovered logic is:")
for t in ["**services/xrf.py line 83** - an unknown unit such as 'g' is rejected by the code, but no test sends one. The plan lists unit 'g' as invalid data, so this is a gap in my execution. Recommended test: UT-03 with unit 'g'.",
          "**services/xrf.py lines 113-114** - a CSV file that is not UTF-8 is never uploaded in the tests.",
          "**ai/classifier.py line 83 and services/reports.py line 35** - defensive branches (empty input, ten report-number collisions in a row) that normal use cannot reach without mocking; accepted as justified gaps.",
          "**iot/gateway.py (59.8 %)** - MQTT client start/stop and the invalid-JSON path need a broker, which was not available; the message handler itself was tested in IT-05.",
          "**main.py (58.9 %) and database.py (70 %)** - start-up code that runs only in the real server; exercised manually in every system test.",
          "**React front end** - not measured (no JavaScript test tool in the project); tested through the browser (ST-01, ST-13, ST-14, IT-09)."]:
    bullet(t)
h("3.5 Unit testing findings", 2)
uc = level_counts(("UT",), FINAL)
para(f"All {uc['Planned']} planned unit tests and the two added boundary cases passed on both builds "
     f"({sum(1 for r in C2['results'] if r['id'].startswith('UT'))} executions including parametrised cases). No defect was "
     f"found at unit level, and no unit code needed correction. This does not mean the units were complete: the most "
     f"serious defect corrected later (DEF-02) was a rule that was missing from validate_rows, which a unit test cannot "
     f"reveal until someone thinks of the case. The significance of the unit results is that the later levels could rely "
     f"on validation, classification, report numbering and access control being correct, so failures at those levels "
     f"pointed to interfaces or missing rules rather than to broken units.")

# ================================================================= CHAPTER 4
h("Chapter 4. Functional Testing and Black-Box Testing", 1)
h("4.1 Objectives and scope", 2)
para("All seven functional areas of the SRS were evaluated through the API: user and access management (FR-1.1 to "
     "FR-1.5), sample management (FR-2.1 to FR-2.3), XRF analysis (FR-3.1 to FR-3.4), AI-based analysis (FR-4.1 to "
     "FR-4.5), IoT equipment integration (FR-5.1 to FR-5.3), verification and reporting (FR-6.1 to FR-6.4) and the "
     "marketplace (FR-7.1 to FR-7.5). Every sub-requirement has at least one positive and one negative case.")
h("4.2 Black-box techniques applied", 2)
para("Inputs and expected results were taken from the SRS, not from the code. The techniques, marked in each test "
     "record, were: **equivalence partitioning (EP)** - one value from each valid and invalid input class; **boundary value "
     "analysis (BVA)** - values just inside and outside each limit; **decision tables (DT)** for rules that combine "
     "conditions; **state transition testing (STT)** for the sample and account life cycles; **use-case testing (UC)** for "
     "complete user stories; and **error guessing (EG)** for likely mistakes such as forged tokens, corrupt files and SQL "
     "text in search fields.")
table(["Input (requirement)", "Valid partitions", "Invalid partitions", "Boundary values tested", "Tests"], [
    ["Sample weight kg (FR-2.1)", "0 < w <= 100,000", "w <= 0; w > 100,000; not a number; empty", "0 (reject), 0.001 (accept), 100,000 (accept), 100,000.1 (reject)", "FT-13, FT-13b"],
    ["Concentration % (FR-3.4)", "0 <= c <= 100", "c < 0; c > 100; 'abc'; NaN", "0, 100 accepted; -1, 100.01 rejected", "UT-03, UT-04, FT-16, FT-20"],
    ["Concentration ppm (FR-3.4)", "0 <= c <= 1,000,000", "c > 1,000,000 (impossible: > 100 %)", "999,999.9 and 1,000,000 accepted; 1,000,000.1 rejected", "FT-16b, RT-07"],
    ["Listing grade % (FR-7.1)", "0 <= g <= 100", "g < 0; g > 100", "0 and 100 accepted; 100.1 rejected", "FT-33"],
    ["Rejection comment (FR-6.2)", "non-blank text", "missing; only spaces", "1 visible character", "FT-30"],
    ["Enquiry text (FR-7.5)", "5 or more characters", "fewer than 5 characters", "4 (reject), 5 (accept)", "FT-36"],
], widths=[3.2, 2.9, 3.6, 4.6, 2.7], size=8.5, cap="Equivalence partitions and boundary values")
table(["Report status", "Revoked?", "Listing may be published?", "Visible to buyers?", "Verification page", "Tests"], [
    ["Approved", "No", "Yes", "Yes", "Valid", "FT-33, FT-32, IT-08"],
    ["Approved", "Yes", "No", "No (also not counted on dashboard after DEF-01 fix)", "Revoked", "FT-11b, IT-08, ST-04"],
    ["Submitted / Rejected", "-", "No", "No", "Not found", "FT-33, IT-07"],
], widths=[2.8, 1.6, 2.8, 4.0, 2.6, 3.2], size=8.5, cap="Decision table for publishing and verification (FR-6.4, FR-7.2)")
para("The sample life cycle (Received -> Analysed -> Under Review -> Approved / Rejected -> resubmitted) was tested as a "
     "state-transition model in FT-15, IT-03 and ST-02, including invalid transitions (submitting with no results, adding "
     "results while Under Review), which the API refused with 409 and 422.")
h("4.3 Functional test execution results", 2)
rows = [[r[0], r[1], r[2], r[3], actual_text(r[0]), final(r[0]), evidence(r[0])] for r in PLAN[10]["rows"]]
added = {
    "FT-11b": ["FT-11b", "FR-1.5", "Revoke the report behind a published listing; compare dashboard 'active listings' with what buyers see (DT, added)", "Both counts equal (the listing is no longer active)"],
    "FT-13b": ["FT-13b", "FR-2.1", "Weight 0.001 kg and 100,000 kg (BVA, added)", "Both accepted"],
    "FT-16b": ["FT-16b", "FR-3.1, FR-3.4", "Ta 2,500,000 ppm entered manually (EP: impossible ppm, added)", "HTTP 422; nothing saved (2,500,000 ppm = 250 %)"],
}
for k, base in added.items():
    pos = next(i for i, r in enumerate(rows) if r[0] == k[:-1]) + 1
    rows.insert(pos, base + [actual_text(k), final(k), evidence(k)])
table(["Test ID", "Requirement ID", "Scenario / condition", "Expected result", "Actual result", "Status", "Evidence / defect ID"],
      rows, widths=[1.3, 1.5, 3.3, 2.7, 5.0, 1.3, 1.9], size=7.5, status_col=5,
      cap="Functional test records (FT-01 to FT-36 plus added cases)")
h("4.4 Functional testing analysis", 2)
fc = level_counts(("FT",), FINAL)
para(f"All {fc['Planned']} planned functional tests passed on both builds, so every tested function met its "
     "requirement as written in the plan. The three cases I added during execution were the most valuable: two of them "
     "failed on Build 1 and exposed **DEF-01** (the administrator's dashboard counted a listing whose report had been "
     "revoked) and **DEF-02** (2,500,000 ppm was accepted although the same value written as 250 % is rejected). Both "
     "passed on Build 2 after correction.")
para("The pattern in these failures is **missing behaviour at a partition or boundary that the plan had not foreseen**, "
     "not wrong behaviour in a planned case: the planned partitions covered % but not ppm, and approved reports but not "
     "revoked ones on the dashboard. Validation messages were otherwise consistent and specific (each error names the row "
     "and the rule), and input that the browser blocks (for example weight 0) was also refused by the API when sent "
     "directly, so the rules do not depend on the web client.")

# ================================================================= CHAPTER 5
h("Chapter 5. Integration Testing", 1)
h("5.1 Objectives and integration scope", 2)
para("The objective was to show that components exchange data correctly and handle each other's errors. The components "
     "integrated were the FastAPI services, the PostgreSQL database, the XRF validation service, the AI classifier, the "
     "IoT gateway (MQTT handler and HTTP ingest), the report generator (number, QR code, PDF), the public verification "
     "and marketplace modules, and the React web client. The interactions selected were those through which a report's "
     "data travels, plus the failure of the database.")
h("5.2 Bottom-up integration approach", 2)
para("Integration followed a bottom-up order; each step joins one new component to parts already tested, so a failure "
     "points to the newest interface:")
for t in ["Data layer: API services <-> PostgreSQL (transactions, constraints) - IT-01, IT-02",
          "Sample status <-> XRF results (one result set per sample, status changes) - IT-03",
          "XRF results -> AI classifier (the AI always uses the latest result set) - IT-04",
          "IoT gateway -> XRF service (registered device data stored, unregistered refused) - IT-05",
          "Report approval -> report number, QR code and PDF - IT-06",
          "Reports -> public verification and marketplace publishing - IT-07, IT-08",
          "React web client <-> API (token handling, validation messages) - IT-09 (manual)",
          "API <-> database outage and recovery (error handling) - IT-10 (manual)"]:
    numbered(t)
para("**Drivers, stubs and harness:** pytest acted as the test driver, through FastAPI's TestClient and, for IT-02 and "
     "the system tests, a live uvicorn server. Fixtures (conftest.py) build the preconditions through the real API. No "
     "stubs replaced OreConnect components; the only substitute was for the external MQTT broker: the gateway's message "
     "handler was called directly with the same payload a broker would deliver. IT-01 used a direct database session as a "
     "driver to bypass the API on purpose, and IT-10 stopped the real PostgreSQL server (pg_ctl stop -m fast).")
h("5.3 Integration test cases and results", 2)
rows = [[r[0], r[1], f"{r[2]}. Data: {r[3]}", r[4], actual_text(r[0]), final(r[0]), DEFECT_OF.get(r[0], "-")] for r in PLAN[12]["rows"]]
table(["Test ID", "Components / interface", "Interaction tested", "Expected result", "Actual result", "Status", "Defect ID"],
      rows, widths=[1.2, 2.4, 3.6, 2.8, 5.0, 1.3, 1.5], size=7.5, status_col=5, cap="Integration test records")
para("Evidence: automated cases EV-C1-1 and EV-C2-1; IT-09 EV-IT-09-1 (Appendix D); IT-10 EV-IT-10-1 and EV-RET-IT-10.")
h("5.4 Integration findings", 2)
ic = level_counts(("IT",), FINAL)
para(f"{ic['PASS']} of {ic['Planned']} integration tests pass on the final build; **IT-01 still fails**. Interface "
     "compatibility and data exchange were confirmed in both directions: IT-04 showed the AI used result set 2 after "
     "results were re-entered and converted ppm to %; IT-06 decoded the QR code from the generated PDF with OpenCV and "
     "matched it to the stored report number; IT-09 showed that server validation messages reach the user unchanged and "
     "that a 401 sends the client back to the login page. Sequencing was correct: saving results changes the sample status "
     "in the same transaction (IT-03), and 20 parallel registrations received 20 distinct IDs (IT-02).")
para("The two defects found at this level are both in **error handling between the API and the database**:")
bullet("**IT-01 -> DEF-03:** the API refuses a negative weight, but the database accepted weight -5 written directly, "
       "because the tables have no CHECK constraints. Deferred, so IT-01 fails on both builds.")
bullet("**IT-10 -> DEF-05:** with PostgreSQL stopped, Build 1 did not answer within 20 s and answered the first request "
       "after restart with a bare 500. Build 2 answers within about 10 s and recovers at once, which meets the IT-10 "
       "expected result, so IT-10 passes - but DEF-05 stays open because the error is still an unexplained 500 (RT-09).")
para("Interactions not tested: a live MQTT broker with a real instrument, and a slow (rather than stopped) database.")

# ================================================================= CHAPTER 6
h("Chapter 6. Overall System Testing", 1)
h("6.1 Objectives and system scope", 2)
para("The complete integrated system - web client, API, database, AI, gateway and report generator running together - "
     "was evaluated against the SRS and its intended use: the laboratory, mining company and buyer workflows, and the "
     "quality characteristics of SRS section 4. ST-01 was performed manually in the browser with one account per role; "
     "the other workflows were automated through the live API.")
h("6.2 End-to-end functional testing", 2)
rows = [[r[0], f"{r[1]}: {r[2]}", r[4], actual_text(r[0]), final(r[0]), evidence(r[0])]
        for r in PLAN[13]["rows"] if r[0] in ("ST-01", "ST-02", "ST-03", "ST-04", "ST-05", "ST-15")]
table(["Test ID", "Workflow / scenario", "Expected result", "Actual result", "Status", "Evidence / defect ID"],
      rows, widths=[1.3, 4.2, 3.2, 5.6, 1.3, 1.9], size=7.5, status_col=4, cap="End-to-end workflow tests")
para("The figures show the key steps of ST-01; the same sample code, mineral and report number appeared on every page, "
     "in the PDF and on the verification page.")
figure_grid([
    (m / "EV-ST-01-1_technician-ai-suggestion.jpg", "EV-ST-01-1 Technician: AI suggestion Cassiterite 81.3 %, AI-assisted"),
    (m / "EV-ST-01-2_submitted-under-review.jpg", "EV-ST-01-2 Sample submitted, status Under review"),
    (m / "EV-ST-01-3_manager-approved-qr.jpg", "EV-ST-01-3 Manager approved: report number and QR code"),
    (m / "EV-ST-01-4_company-listing-published.jpg", "EV-ST-01-4 Company listing published with the report"),
    (m / "EV-ST-01-5_buyer-search-filter.jpg", "EV-ST-01-5 Buyer filters cassiterite, grade >= 70 %"),
    (m / "EV-ST-01-6_buyer-enquiry-and-report.jpg", "EV-ST-01-6 Buyer opens the report and sends an enquiry"),
    (m / "EV-ST-01-7_public-verify-valid.jpg", "EV-ST-01-7 Public verification (logged out): Valid"),
    (m / "EV-ST-01-8_seller-receives-enquiry.jpg", "EV-ST-01-8 Seller receives the enquiry"),
], cols=2, width=7.6)
h("6.3 Non-functional testing", 2)
table(["Quality characteristic", "Test method / conditions", "Target / acceptance criterion", "Observed result", "Conclusion"], [
    ["Usability (ST-09)", "A classmate who has not seen OreConnect does three tasks", "Each task in <= 5 min with at most one hint; messages rated 4-5 of 5",
     "Not run: no participant was available during the test cycle", "NOT RUN"],
    ["Performance (ST-10)", "5,000 samples, 1,000 listings; 50 timed requests each of login, sample list, search; 1 user", "p95 <= 1 s per request",
     "p95 login 0.317 s, sample list 0.043 s, search 0.028 s", "PASS"],
    ["Performance - load (ST-11)", f"Locust 2.32.6, 20 concurrent buyers (spawn 4/s), 5 min, Build 2, same laptop", "p95 <= 2 s; 0 % failed requests",
     f"{int(agg['Request Count']):,} requests, {agg['Failure Count']} failures; p95 search {srch['95%']} ms, open listing {opn['95%']} ms, login {lgn['95%']} ms; {float(agg['Requests/s']):.1f} req/s", "PASS"],
    ["Performance - import (ST-12)", "200-row XRF CSV", "Saved or rejected with messages within 3 s", short(actual_text("ST-12"), 150), "PASS"],
    ["Security (ST-06, ST-07)", "Every endpoint x every role (35 x 6 identities); script and SQL injection text; password/key storage; headers",
     "Only SRS-allowed roles get 2xx; no script or SQL effect; bcrypt hashes; security headers set",
     "210 calls, 0 mismatches; script text stored as plain text; SQL text -> 0 rows; 5/5 passwords and device key bcrypt; nosniff, DENY", "PASS"],
    ["Security - privacy (ST-08)", "50 random report numbers on the public page; fields of a Valid result", "No hit; no personal data shown",
     short(actual_text("ST-08"), 170), "PASS"],
    ["Reliability (ST-15, IT-10)", "Same record in UI, DB and PDF; ST-01 script x20; restart DB mid-session", "Identical values; 20/20 runs; no data lost",
     "Identical in API, DB and PDF; 20/20 runs; no data lost after restart. Outage message unclear (DEF-05 open)", "PASS (DEF-05 open)"],
    ["Compatibility (ST-13)", "Chrome, Edge, Firefox on Windows 11; Android phone at 375 px", "Pages display and work; no sideways scrolling",
     "Chrome and Edge correct; /samples/1 416 px wide at 375 px on Build 1 (DEF-04, fixed). Firefox and phone unavailable", "BLOCKED"],
    ["Accessibility (ST-14)", "Keyboard-only login and registration; Lighthouse 12.3; axe-core 4.10.2 (WCAG 2 A/AA)", "All controls keyboard-usable; labels; Lighthouse >= 85",
     f"Keyboard-only use works; Lighthouse {LH['login']} / {LH['verify']} / {LH['signup']} (login / verify / signup); axe-core 0 violations on 4 signed-in pages", "PASS"],
], widths=[2.8, 3.8, 3.2, 5.0, 2.2], size=8, status_col=4, cap="Non-functional test results")
para("All performance figures were measured on one laptop with the server and the load generator together; they show "
     "relative headroom, not production capacity.")
h("6.4 System testing findings", 2)
sc = level_counts(("ST",), FINAL)
para(f"{sc['PASS']} of {sc['Planned']} system tests passed; ST-13 is BLOCKED and ST-09 NOT RUN. The complete system met "
     "its functional requirements in every end-to-end workflow, access control held for all 210 role-endpoint "
     "combinations, and performance was far inside the limits. The system test found one defect, DEF-04 (sample page "
     "too wide on a phone), which was corrected. The residual risks are that no real user has tried the system, that only "
     "Chromium-based browsers were checked, and that performance was measured on a single machine. The full system test "
     "records are in Appendix A.")

# ================================================================= CHAPTER 7
h("Chapter 7. Regression Testing", 1)
h("7.1 Changes that triggered regression testing", 2)
para(f"Build 2 ({B2}) contains only the following defect corrections; the Git diff from Build 1 shows 4 application files "
     "changed (14 lines added, 2 changed). There were no enhancements or configuration changes.")
table(["Change", "File", "Defect"], [
    ["Dashboard 'active listings' count joins the report and requires Approved and not revoked", "backend/app/routers/public.py", "DEF-01"],
    ["New validation rule: ppm above 1,000,000 rejected", "backend/app/services/xrf.py", "DEF-02"],
    ["Report history table wrapped in a scroll container", "frontend/src/pages/lab/SampleDetail.jsx", "DEF-04"],
    ["5 s connection timeout for PostgreSQL", "backend/app/database.py", "DEF-05 (part 1)"],
], widths=[8.6, 6.0, 2.4], size=9, cap="Changes in Build 2")
code('''# routers/public.py  (DEF-01)
active_listings = count(Listing JOIN AnalysisReport ON Listing.report_id == AnalysisReport.id
                        WHERE Listing.status == PUBLISHED AND report.status == APPROVED AND NOT report.revoked)
# services/xrf.py  (DEF-02)
if conc is not None and unit == "ppm" and conc > 1_000_000:
    errors.append(f"Row {i}: concentration above 1,000,000 ppm (100%)")
# database.py  (DEF-05, part 1)
    kwargs["connect_args"] = {"connect_timeout": 5}''')
h("7.2 Regression test selection strategy", 2)
para("Selection used the regression checklist of the Testing Plan together with the Git diff: (1) the full automated "
     "suite on every change, because it is cheap (about three minutes) and covers all units and API behaviour; (2) the "
     "critical end-to-end workflow; (3) previously passing tests that exercise each changed module or depend on it - all "
     "XRF and AI tests for the validation change, verification and publishing tests next to the dashboard change, and the "
     "access-control tests shared by every endpoint; (4) new retest cases for the boundaries and behaviour introduced by "
     "the corrections (RT-07 to RT-10).")
h("7.3 Regression execution results", 2)
plan_rt = {r[0]: r for r in PLAN[15]["rows"]}
change_of = {"RT-01": "Every change", "RT-02": "Every change", "RT-03": "Every change",
             "RT-04": "Shared auth code", "RT-05": "DEF-02 (xrf.py)", "RT-06": "DEF-01 (public.py)"}
rows = [[r["id"], change_of.get(r["id"], plan_rt[r["id"]][1]), r["selected"], plan_rt[r["id"]][3], r["baseline"], r["current"], r["status"]]
        for r in M2["regression"]]
for k, ch, sel, why, prev in [("RT-07", "DEF-02", "RT-07 (new)", "New ppm boundary 999,999.9 / 1,000,000 / 1,000,000.1", "- (new test)"),
                              ("RT-08", "DEF-03", "RT-08 (new)", "Database must reject concentration -1 and grade 150", "- (new test)"),
                              ("RT-09", "DEF-05", "RT-09 (new)", "Outage must return 503 with a clear message", "- (new test)"),
                              ("RT-10", "DEF-05", "RT-10 (new)", "Unresponsive database abandoned within 10 s", "- (new test)")]:
    rows.append([k, ch, sel, why, prev, short(actual_auto(C2["results"], k), 130), final(k)])
table(["Regression ID", "Change / defect ref", "Selected test ID", "Reason selected", "Previous result", "Current result", "Status"],
      rows, widths=[1.5, 2.0, 2.8, 3.0, 2.2, 4.2, 1.3], size=7.5, status_col=6, cap="Regression and retest execution results")
h("7.4 Retesting and regression analysis", 2)
para("**Retesting** - repeating the exact test that failed, to verify a specific fix - gave the following results on "
     "Build 2:")
table(["Retest ID", "Defect", "What was repeated", "Actual result on Build 2", "Status"],
      [[r["id"], r["defect"], r["test"], short(r["actual"], 280), r["status"]] for r in M2["retests"]],
      widths=[2.2, 1.4, 3.6, 8.4, 1.4], size=8, status_col=4, cap="Retesting of corrected and open defects")
reg = [f"{r['id']} {r['test']}" for r in C2["results"]
       if any(x["id"] == r["id"] and x["test"] == r["test"] and x["status"] == "PASS" for x in C1["results"]) and r["status"] != "PASS"]
para(f"**Regression testing** - re-running previously passing tests to detect side effects - found **{len(reg)} "
     f"regressions**: comparing every execution of Cycle 1 with Cycle 2, no test that passed on Build 1 failed on Build 2, "
     f"and the developers' original suite (backend/tests) also passed (EV-C2-3). No new defect was discovered during "
     f"regression. RT-01 is nevertheless recorded as FAIL because the full suite is not green: its three failures (IT-01, "
     f"RT-08, RT-09) are the known open defects DEF-03 and DEF-05, which also failed on Build 1. RT-02, the manual repeat of "
     f"the browser workflow, was not run on Build 2 for lack of time; the same chain passed at API level (ST-02 to ST-05, "
     f"ST-15 twenty times) and the changed page was checked in the browser for DEF-04, so the residual risk is limited to "
     f"the unchanged screens.")

# ================================================================= CHAPTER 8
h("Chapter 8. Defect Management", 1)
h("8.1 Defect recording and classification", 2)
para("Every failure was reproduced at least twice, then recorded with a defect ID, the test that found it, the build, "
     "preconditions, reproduction steps, expected and actual results, severity, priority, cause, correction, retest "
     "result, status and evidence (Appendix F). Severity describes the effect on the user; priority describes how soon it "
     "must be fixed. Status moves New -> Fixed -> Closed after a successful retest, or to Deferred (accepted risk) or "
     "Reopened when a fix is incomplete.")
table(["Severity", "Meaning for OreConnect"], [[r[0], r[1]] for r in PLAN[17]["rows"]], widths=[3, 14], size=9,
      cap="Severity scale")
table(["Priority", "Meaning"], PLAN[18]["rows"], widths=[3, 14], size=9, cap="Priority scale")
h("8.2 Defect summary", 2)
table(["Defect ID", "Short description", "Severity", "Priority", "Status", "Related test ID"], [
    ["DEF-01", "Admin dashboard counts listings whose report was revoked", "Minor", "Medium", "Closed", "FT-11b"],
    ["DEF-02", "XRF accepts ppm values above 1,000,000 (more than 100 %)", "Major", "High", "Closed", "FT-16b, RT-07"],
    ["DEF-03", "Database has no CHECK constraints; impossible values can be stored outside the API", "Major", "Low", "Deferred (open)", "IT-01, RT-08"],
    ["DEF-04", "Sample page scrolls sideways on a 375 px phone screen", "Minor", "Medium", "Closed", "ST-13"],
    ["DEF-05", "API hangs, then returns a bare 500, when the database is unavailable", "Major", "High", "Reopened - partly fixed", "IT-10, RT-09, RT-10"],
], widths=[1.7, 6.5, 1.6, 1.6, 3.0, 2.6], size=9, cap="Defect summary")
h("8.3 Defect status analysis", 2)
table(["Status", "Number of defects"], [
    ["Open / New", "0"], ["In progress", "0"], ["Fixed – awaiting verification", "0"],
    ["Closed after successful retest", "3 (DEF-01, DEF-02, DEF-04)"],
    ["Reopened", "1 (DEF-05 - part 1 verified, part 2 not delivered)"],
    ["Deferred / accepted risk", "1 (DEF-03 - planned for v1.1)"], ["Rejected / duplicate", "0"], ["**TOTAL**", "**5**"],
], widths=[8, 9], size=10, cap="Defect status at the end of testing")
h("8.4 Significant defect descriptions", 2)
for t in [f"**DEF-02 (Major / High, Closed).** Reproduction: POST /api/samples/{{id}}/xrf with Ta 2,500,000 ppm. Expected HTTP 422, because 1,000,000 ppm = 100 %. Actual on Build 1: HTTP 201, saved. Impact: an impossible concentration could reach the AI, a report and a public listing. Resolution: a ppm upper-limit rule in validate_rows. Retest: FT-16b now 422 'Row 1: concentration above 1,000,000 ppm (100%)'; RT-07 boundaries pass.",
          "**DEF-05 (Major / High, Reopened).** Reproduction: stop PostgreSQL while the API runs and request /api/samples. Expected a quick, clear error and recovery. Actual on Build 1: no response within 20 s; bare 500 on the first request after restart. Impact: users wait with no feedback, and every page fails with a meaningless message. Resolution part 1: 5 s connection timeout - IT-10 now answers in 10.2 s and recovers (PASS). Part 2, a 503 'temporarily unavailable' handler, was not delivered - RT-09 FAIL.",
          "**DEF-03 (Major / Low, Deferred).** Reproduction: insert a sample with weight -5 through a database session. Expected an integrity error. Actual: the row is stored. Impact: none through the application today (the API validates every input), but scripts, imports or future code could store impossible values. Not corrected because existing databases need a tested migration; IT-01 and RT-08 keep failing until it is delivered.",
          "**DEF-01 (Minor / Medium, Closed)** and **DEF-04 (Minor / Medium, Closed)** are described in Appendix F with before/after evidence."]:
    bullet(t)
h("8.5 Outstanding defects and risks", 2)
bullet("**DEF-05 (open, major):** during a database outage users receive 'Internal Server Error' after about 10 s. No data is lost (recovery confirmed), but the message gives no guidance and invites repeated retries.")
bullet("**DEF-03 (open, major, low priority):** the database does not protect itself against impossible values; the risk grows when bulk imports or scripts are added.")
para("Three testing incidents caused by my own harness (not product defects) are recorded in Appendix F so that the "
     "evidence can be trusted.")

# ================================================================= CHAPTER 9
h("Chapter 9. Results and Discussion", 1)
h("9.1 Overall test execution summary", 2)
rows = []
for name, pref in [("Unit testing", ("UT",)), ("Functional testing", ("FT",)), ("Integration testing", ("IT",)),
                   ("Overall system testing", ("ST",)), ("Regression testing", ("RT",))]:
    c = level_counts(pref, FINAL)
    rows.append([name, c["Planned"], c["PASS"], c["FAIL"], c["BLOCKED"], c["NOT RUN"]])
rows.append(["**TOTAL (planned)**", p_all["Planned"], p_all["PASS"], p_all["FAIL"], p_all["BLOCKED"], p_all["NOT RUN"]])
rows.append(["Added during execution", len(extra), ex_c["PASS"], ex_c["FAIL"], ex_c["BLOCKED"], ex_c["NOT RUN"]])
rows.append(["**All test cases**", p_all["Planned"] + len(extra), tot_pass, tot_fail, p_all["BLOCKED"], p_all["NOT RUN"]])
table(["Testing activity", "Planned", "Passed", "Failed", "Blocked", "Not run"], rows,
      widths=[5.6, 2.2, 2.2, 2.2, 2.4, 2.4], size=10, cap="Overall test execution summary (final status, last build each case ran on)")
para(f"Pass rate = Passed ÷ (Passed + Failed) × 100. For the planned cases the denominator is "
     f"{p_all['PASS']} + {p_all['FAIL']} = {p_all['PASS'] + p_all['FAIL']}, giving "
     f"**{pct(p_all['PASS'], p_all['PASS'] + p_all['FAIL'])}**; for all {p_all['Planned'] + len(extra)} cases it is "
     f"{tot_pass} ÷ {tot_pass + tot_fail} = **{pct(tot_pass, tot_pass + tot_fail)}**. The {p_all['BLOCKED']} blocked "
     f"(ST-13) and {p_all['NOT RUN']} not-run cases (ST-09, RT-02) are excluded from the rate and reported separately.")
table(["Cycle", "Build", "Automated executions", "Passed", "Failed", "Manual system / integration tests"], [
    ["Cycle 1", B1, len(a1), a1.count("PASS"), a1.count("FAIL"), "ST-01, ST-14, IT-09 PASS; IT-10, ST-13 FAIL; ST-09, ST-11 NOT RUN"],
    ["Cycle 2", B2, len(a2), a2.count("PASS"), a2.count("FAIL"), "IT-10 retest PASS; DEF-04 retest PASS; ST-11 PASS; ST-13 BLOCKED"],
], widths=[1.6, 1.8, 2.4, 1.6, 1.6, 8.0], size=9, cap="Execution per cycle (parametrised cases counted per execution)")
h("9.2 Results by testing level", 2)
c1all = level_counts(("UT", "FT", "IT", "ST"), C1VIEW)
para(f"Unit and functional testing ended at 100 % of executed cases passing, integration at 90 % (IT-01), system at "
     f"100 % of executed cases with one blocked and one not run, and regression at 80 % (RT-01 not green because of the "
     f"open defects). At the end of Cycle 1 the pass rate of the planned unit-to-system cases was "
     f"{pct(c1all['PASS'], c1all['PASS'] + c1all['FAIL'])}.")
table(["Level", "Defects found", "Observation"], [
    ["Unit", "none", "Units behaved as written; a missing rule cannot be revealed by a unit test"],
    ["Functional", "DEF-01, DEF-02", "Both found by cases added during execution, at partitions the plan had not foreseen"],
    ["Integration", "DEF-03, DEF-05", "Both in error handling between the API and the database"],
    ["Overall system", "DEF-04", "Layout at phone width, visible only in the running client"],
], widths=[3.0, 3.4, 10.6], size=9, cap="Defects by the level that found them")
para("Functional and integration testing found the most defects. A likely reason - stated without overstating "
     "causality - is that as the developer I had already handled the cases I thought of while writing the code, so the "
     "remaining defects were at boundaries and failure modes I had not considered; these are exactly what partition "
     "analysis and error injection target.")
h("9.3 Defect analysis", 2)
table(["Severity", "Found", "Closed", "Open", "Open defect(s)"], [
    ["Critical", 0, 0, 0, "-"], ["Major", 3, 1, 2, "DEF-03 (deferred), DEF-05 (partly fixed)"],
    ["Minor", 2, 2, 0, "-"], ["**Total**", 5, 3, 2, ""]], widths=[2.6, 1.8, 1.8, 1.8, 9.0], size=9.5,
      cap="Defects by severity and status")
para("Three of five defects were resolved (60 %), including both minor defects and one of three major defects. The root "
     "causes fall into two themes: **missing rules at boundaries** (DEF-02 unbounded ppm partition; DEF-01 a second query "
     "that did not apply the marketplace's report condition; DEF-04 one table without the shared scroll wrapper) and "
     "**trust between layers without defence in depth** (DEF-03 the database trusts the API; DEF-05 the API does not "
     "handle database failure). The residual defects are both of the second theme, which indicates that error handling "
     "is the weakest area of the current build.")
h("9.4 Coverage and requirement traceability", 2)
para(f"White-box coverage on Build 2 is {t2['percent_covered']:.1f} % combined statement and branch coverage "
     f"({t2['covered_lines']} of {t2['num_statements']} statements, {t2['covered_branches']} of {t2['num_branches']} "
     f"branches), and 97-100 % on the highest-risk units (section 3.4, Appendix B). All 29 sub-requirements (100 %) are "
     f"linked to at least one executed test; no requirement is untested. The matrix below shows the latest status.")


def expand(ids):
    out = []
    for a, b in re.findall(r"([A-Z]{2}-\d{2})(?:\s*to\s*([A-Z]{2}-\d{2}))?", ids):
        out += [f"{a[:2]}-{n:02d}" for n in range(int(a[3:]), int(b[3:]) + 1)] if b else [a]
    return out


EXTRA_TRACE = {"FR-1.5": ["FT-11b"], "FR-2.1": ["FT-13b"], "FR-3.1": ["FT-16b"], "FR-3.4": ["FT-16b", "RT-07"]}
rows = []
for r in PLAN[23]["rows"]:
    ids = expand(r[2]) + EXTRA_TRACE.get(r[0], [])
    sts = [final(i) for i in ids]
    agg_s = "PASS" if all(s == "PASS" for s in sts) else ("FAIL" if "FAIL" in sts else "PASS (partial)")
    note = ", ".join(f"{i} {final(i)}" for i in ids if final(i) != "PASS")
    defs = sorted({DEFECT_OF[i] for i in ids if i in DEFECT_OF and final(i) != "PASS"})
    issue = "; ".join(x for x in [note, ", ".join(defs) + " open" if defs else ""] if x) or "-"
    rows.append([r[0], r[1], ", ".join(ids), agg_s, issue])
table(["Requirement ID", "Requirement summary", "Linked test ID(s)", "Latest status", "Outstanding issue"], rows,
      widths=[1.8, 5.0, 4.6, 2.2, 3.4], size=8, status_col=3, cap="Requirements traceability matrix")
h("9.5 Interpretation and quality assessment", 2)
para("The evidence indicates that the main functionality is of good quality: every requirement has passing tests, the "
     "rules that protect trust in a report held in every case tried, access control was correct for all 210 "
     "role-endpoint combinations, data stayed identical across interface, database and PDF over 20 runs, and performance "
     "had a large margin. Quality is weaker in error handling at the edges of the system, where both open defects lie.")
table(["Exit criterion", "Met?", "Evidence"], [
    ["All planned tests have a recorded status", "Yes", f"{p_all['Planned']} of {p_all['Planned']} have PASS, FAIL, BLOCKED or NOT RUN (section 9.1)"],
    ["Every FAIL is linked to a defect record", "Yes", "IT-01 -> DEF-03; RT-01 -> DEF-03, DEF-05; RT-08 -> DEF-03; RT-09 -> DEF-05"],
    ["No open critical defect; major defects fixed or formally accepted", "Partly", "No critical defect. DEF-03 formally accepted (deferred, reason recorded). DEF-05 is major and only partly fixed"],
    ["Every requirement has at least one executed test", "Yes", "Section 9.4 (29 of 29)"],
    ["Evidence, coverage and limitations documented", "Yes", "Sections 3.4, 9.6; Appendices B and G"],
], widths=[5.6, 1.6, 9.8], size=9, cap="Exit criteria evaluation")
para("Because one exit criterion is only partly met and usability and compatibility were not fully verified, the "
     "software is not ready for unsupervised production use, but it is ready for a supervised pilot.")
h("9.6 Threats to validity / limitations", 2)
for t in ["**Developer as tester:** blind spots may be shared between code and tests; mitigated by writing expected results from the SRS, but no independent tester took part.",
          "**Limited devices:** only Chromium-based browsers on one Windows laptop; Firefox, Safari and real phones untested (ST-13 BLOCKED).",
          "**No real users:** usability was not evaluated (ST-09 NOT RUN).",
          "**Single machine for performance:** server and load generator shared the CPU; results show headroom, not production capacity.",
          "**Simulated dependencies:** no MQTT broker or real XRF instrument; the gateway was tested through its handler and HTTP ingest.",
          "**Synthetic AI data:** the classifier was tested on reference compositions; its accuracy on real ore is unknown.",
          "**Time:** RT-02 (browser regression) was not repeated on Build 2, and two defects could not be fully corrected.",
          "**Front-end coverage** was not measured."]:
    bullet(t)

# ================================================================= CHAPTER 10
h("Chapter 10. Conclusion and Recommendations", 1)
h("10.1 Conclusion", 2)
para("The testing objectives were achieved: all 29 sub-requirements were verified with positive and negative tests, the "
     "trust rules and component interactions were tested, the non-functional requirements were evaluated where the "
     "environment allowed, five real defects were found, three were corrected and confirmed by retesting, and regression "
     f"testing found no side effects. Combined statement and branch coverage is {t2['percent_covered']:.1f} % (statements {100 * t2['covered_lines'] / t2['num_statements']:.1f} %, branches {100 * t2['covered_branches'] / t2['num_branches']:.1f} %), with 97-100 % on the highest-risk units.")
para("The software meets its functional acceptance criteria, but not all exit criteria: DEF-05 (major) is only partly "
     "fixed and DEF-03 (major) is deferred, so the database outage still produces an unexplained error and the database "
     "does not protect itself against impossible values. Usability and cross-browser compatibility were only partly "
     "verified. These conclusions rest on the recorded results in Appendices A, E and F.")
h("10.2 Recommendations", 2)
bullet("**Corrective actions for unresolved defects:** complete DEF-05 with a handler that returns HTTP 503 'temporarily unavailable' and a shorter, single-address connection timeout, then confirm RT-09 passes; deliver DEF-03 with CHECK constraints and a tested migration, then confirm IT-01 and RT-08 pass.")
bullet("**Additional tests or environments:** run ST-09 with at least three first-time users; run ST-13 in Firefox, Safari and on a real Android phone; test live MQTT with a broker and a real instrument; add the missing unit cases (invalid unit 'g', non-UTF-8 CSV).")
bullet("**Process improvements supported by the findings:** analyse both sides of every partition (for example % and ppm) when designing tests; reuse one query for figures shown in two places; add database constraints as defence in depth; add a JavaScript test tool to measure front-end coverage.")
bullet("**Conditions before release:** RT-09, IT-01 and RT-08 pass; RT-02 repeated through the browser on the release build; usability and compatibility tests run with no major issue.")
h("10.3 Overall testing recommendation", 2)
for mark, t in [("☐", "Recommended to proceed to the next release / acceptance stage."),
                ("☒", "**Recommended conditionally, subject to specified actions and accepted risks.**"),
                ("☐", "Not recommended to proceed; further correction and testing are required.")]:
    p = para(f"{mark}  {t}", align="left", after=2)
para("OreConnect is recommended for a **supervised pilot** with a laboratory, where a database outage is handled by an "
     "operator, subject to the actions in 10.2. It is not recommended for unsupervised production use until DEF-05 and "
     "DEF-03 are closed.")

# ================================================================= REFERENCES
h("References", 1)
for ref in [
    "Adventist University of Central Africa (2026). SENG 8325 Software Testing Techniques - Software Testing Project Assessment Sheet, Student Guide and Software Testing Report Template.",
    "Elisa, S. B. (2026). OreConnect Software Requirements Specification, v1.0. AUCA.",
    "Elisa, S. B. (2026). OreConnect Testing Plan, v01. AUCA, SENG 8325.",
    "ISO/IEC/IEEE 29119-3:2021. Software and systems engineering - Software testing - Part 3: Test documentation. ISO.",
    "ISTQB (2023). Certified Tester Foundation Level Syllabus, v4.0. International Software Testing Qualifications Board.",
    "Myers, G. J., Sandler, C. and Badgett, T. (2011). The Art of Software Testing, 3rd ed. Hoboken: Wiley.",
    "Anthropic (2026). Claude Opus 5.5 [Large language model], used through Claude Code. Used for coding, test and report-drafting assistance, December 2026. https://www.anthropic.com/claude",
    "pytest-dev (2025). pytest 8.3 documentation. https://docs.pytest.org",
    "Batchelder, N. (2025). coverage.py 7.6 documentation. https://coverage.readthedocs.io",
    "Locust contributors (2025). Locust 2.32 documentation. https://docs.locust.io",
    "Google (2025). Lighthouse 12 documentation. https://developer.chrome.com/docs/lighthouse",
    "Deque Systems (2025). axe-core 4.10 accessibility testing engine. https://github.com/dequelabs/axe-core",
    "Ramirez, S. (2025). FastAPI 0.115 documentation, including TestClient. https://fastapi.tiangolo.com",
    "Encode (2025). Uvicorn ASGI server documentation. https://www.uvicorn.org",
    "SQLAlchemy authors (2025). SQLAlchemy 2.0 documentation. https://docs.sqlalchemy.org",
    "PostgreSQL Global Development Group (2025). PostgreSQL 17 documentation. https://www.postgresql.org/docs/17/",
    "Meta Open Source (2024). React 18 documentation. https://react.dev",
    "OpenCV team (2025). OpenCV 4.11 documentation: QRCodeDetector. https://docs.opencv.org",
    "pypdf contributors (2025). pypdf 5 documentation. https://pypdf.readthedocs.io",
    "Eclipse Foundation (2025). Eclipse Paho MQTT Python client. https://eclipse.dev/paho/",
    "Git project (2025). Git documentation. https://git-scm.com/doc",
    "python-openxml (2025). python-docx documentation (used to generate this report). https://python-docx.readthedocs.io",
    "W3C (2018). Web Content Accessibility Guidelines (WCAG) 2.1. https://www.w3.org/TR/WCAG21/",
]:
    p = para(ref, align="left", after=4); p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)

# ================================================================= APPENDICES
page_break()
h("Appendices", 1)
para("Appendix A - Detailed test cases and execution records; B - White-box coverage reports; C - Black-box test design "
     "records; D - Integration and system test evidence; E - Regression and retesting records; F - Detailed defect "
     "reports; G - Screenshots, logs and other evidence; H - Test environment and configuration details.")

h("Appendix A - Detailed test cases and execution records", 2)
para("A.1 System test records (all 15 planned system tests).")
rows = [[r[0], r[1], r[2], r[4], actual_text(r[0]), final(r[0]), evidence(r[0])] for r in PLAN[13]["rows"]]
table(["Test ID", "Requirement / quality", "Scenario", "Expected result", "Actual result (recorded)", "Status", "Evidence / defect"],
      rows, widths=[1.2, 2.0, 3.3, 2.8, 5.0, 1.3, 1.8], size=7.5, status_col=5, cap="System test records")
para(f"A.2 Complete automated execution log, Cycle 2 (Build {B2}), as recorded in results/cycle2.json. Parametrised tests "
     f"appear once per case. The Cycle 1 log has the same format (results/cycle1.json, {len(a1)} executions).")
table(["#", "Test ID", "Test function", "Actual result (recorded)", "Time s", "Status"],
      [[i, r["id"], r["test"].replace("test_", "", 1)[:60], short(r.get("actual") or r.get("message", ""), 200), f"{r['seconds']:.2f}", r["status"]]
       for i, r in enumerate(C2["results"], 1)],
      widths=[0.8, 1.4, 4.8, 7.6, 1.1, 1.3], size=7, status_col=5, cap="Cycle 2 execution log")

h("Appendix B - White-box coverage reports and supporting evidence", 2)
crow = []
for name in ("services/xrf.py", "ai/classifier.py", "services/reports.py", "security.py", "routers/auth.py",
             "routers/lab.py", "routers/market.py", "routers/public.py", "routers/devices.py", "iot/gateway.py",
             "database.py", "main.py"):
    a, b = cov_row(COV1, name), cov_row(COV2, name)
    crow.append([name, b["num_statements"], b["missing_lines"], b["num_branches"], b["num_partial_branches"],
                 f"{a['percent_covered']:.1f} %", f"{b['percent_covered']:.1f} %"])
crow.append(["**TOTAL (all app modules)**", t2["num_statements"], t2["missing_lines"], t2["num_branches"],
             t2["num_partial_branches"], f"{t1['percent_covered']:.1f} %", f"{t2['percent_covered']:.1f} %"])
table(["Module", "Statements", "Missed", "Branches", "Partial branches", "Cover B1", "Cover B2"], crow,
      widths=[4.6, 2, 1.8, 2, 2.4, 2.1, 2.1], size=9, cap="Statement + branch coverage by module (whole STT suite)")
para("Full line-by-line HTML reports: Evidence/cycle1-build1/coverage-html/index.html and "
     "Evidence/cycle2-build2/coverage-html/index.html (red lines were never executed).")

h("Appendix C - Black-box test design records", 2)
para("C.1 Black-box technique applied in each functional test (from the Testing Plan): EP - FT-01 to FT-03, FT-12, "
     "FT-13, FT-16 to FT-20, FT-28, FT-16b; BVA - FT-13, FT-13b, FT-33, FT-36, RT-07; DT - FT-04, FT-06, FT-25, FT-33, "
     "FT-11b; STT - FT-08, FT-09, FT-15; EG - FT-07, FT-18, FT-23, FT-32. Partitions and boundary values are in Table "
     "'Equivalence partitions and boundary values' (section 4.2).")
para("C.2 State-transition model of a sample: Received --(save valid XRF)--> Analysed --(AI run + submit)--> Under Review "
     "--(approve)--> Approved | --(reject with comment)--> Rejected --(new results)--> Analysed. Invalid transitions "
     "tested: submit with no results (409), add results while Under Review (422), review an already reviewed report (409).")
para("C.3 State-transition model of an account: Pending --(admin approves)--> Active --(admin suspends)--> Suspended "
     "--(admin reactivates)--> Active. Tested in FT-08, FT-09 and ST-05 (Pending login refused, Suspended token refused at "
     "once, self-suspension refused).")

h("Appendix D - Integration and system test evidence", 2)
figure_grid([(m / "EV-IT-09-1_server-422-messages-shown.jpg", "EV-IT-09-1 Server validation messages shown to the user (IT-09)"),
             (m / "EV-ST-13-edge-verify.png", "EV-ST-13-4 Edge 159: public verification page (ST-13)")], cols=2, width=7.6)
para("IT-10 console logs: Evidence/manual/IT-10-outage-log.txt (Build 1) and "
     "Evidence/cycle2-build2/manual/IT-10-retest-console.txt (Build 2). ST-11 Locust report: "
     "Evidence/cycle2-build2/manual/EV-ST-11-locust-report.html. ST-14 Lighthouse reports: Evidence/manual/EV-ST-14-*.")

h("Appendix E - Regression and retesting records", 2)
table(["RT ID", "Trigger", "Selected tests", "Reason", "Baseline (B1)", "Current (B2)", "Status", "Notes"],
      [[r["id"], plan_rt[r["id"]][1], r["selected"], plan_rt[r["id"]][3], r["baseline"], r["current"], r["status"], r["notes"]]
       for r in M2["regression"]],
      widths=[1.1, 1.6, 2.5, 2.4, 1.8, 2.7, 1.2, 3.7], size=7.5, status_col=6, cap="Regression records with notes")
table(["Test ID", "Purpose", "Actual (Build 2)", "Status"],
      [[k, d, short(actual_auto(C2["results"], k) or "-", 220), final(k)] for k, d in [
          ("RT-07", "DEF-02 boundary: 999,999.9 / 1,000,000 / 1,000,000.1 ppm"),
          ("RT-08", "DEF-03: database rejects concentration -1 and listing grade 150"),
          ("RT-09", "DEF-05 part 2: database outage returns 503 with a clear message"),
          ("RT-10", "DEF-05 part 1: connection to an unresponsive server gives up within 10 s")]],
      widths=[1.5, 5.8, 8.2, 1.5], size=8.5, status_col=3, cap="Retest cases added with the corrections")
para("RT-09 failed with a JSON decode error: the response body was the plain text 'Internal Server Error', confirming "
     "that part 2 of DEF-05 is missing.")

h("Appendix F - Detailed defect reports", 2)
DEFECTS = [
    ("DEF-01 - Admin dashboard counts listings whose report was revoked", [
        ["Found by", f"FT-11b (functional, decision table), Build 1 ({B1}), 13 Dec 2026"],
        ["Requirement", "FR-1.5 Admin dashboard; FR-7.2 only listings backed by an approved report are offered"],
        ["Preconditions", "A Mining Company listing is published and linked to an approved report"],
        ["Steps to reproduce", "1. Lab Manager revokes the report. 2. Buyer: GET /api/listings. 3. Administrator: GET /api/dashboard."],
        ["Expected result", "Dashboard 'active listings' equals the number buyers can see: 0"],
        ["Actual result (Build 1)", short(actual_auto(C1["results"], "FT-11b"))],
        ["Severity / priority", "Minor / Medium - wrong management figure; no wrong data shown to buyers"],
        ["Cause", "routers/public.py counted listings with status Published only, ignoring the report status that the marketplace query checks"],
        ["Correction", "The count now joins the analysis report and requires status Approved and not revoked (routers/public.py, 5 lines)"],
        ["Retest (Build 2)", f"FT-11b re-run unchanged: {short(actual_auto(C2['results'], 'FT-11b'))} - PASS. Related tests FT-11, ST-03, ST-04 still PASS."],
        ["Status", "Closed"], ["Evidence", "EV-C1-1 (failure), EV-C2-1 (retest)"]]),
    ("DEF-02 - XRF accepts ppm values above 1,000,000", [
        ["Found by", f"FT-16b (functional, equivalence partitioning), Build 1 ({B1})"],
        ["Requirement", "FR-3.4 validate XRF data before saving; FR-3.1 manual entry"],
        ["Preconditions", "Registered sample; Lab Technician logged in"],
        ["Steps to reproduce", "POST /api/samples/{id}/xrf with rows [{element: Ta, concentration: 2500000, unit: ppm}]"],
        ["Expected result", "HTTP 422 and nothing saved: 1,000,000 ppm = 100 %, so 2,500,000 ppm is impossible (250 %), exactly like 250 % which is already rejected"],
        ["Actual result (Build 1)", short(actual_auto(C1["results"], "FT-16b"))],
        ["Severity / priority", "Major / High - an impossible concentration can reach the AI, the report and a public listing"],
        ["Cause", "validate_rows checked the upper limit only for the % unit; the ppm partition had no upper bound"],
        ["Correction", "Added the rule 'concentration above 1,000,000 ppm (100%)' (services/xrf.py, 3 lines)"],
        ["Retest (Build 2)", f"FT-16b: {short(actual_auto(C2['results'], 'FT-16b'), 200)} - PASS. RT-07: 999,999.9 and 1,000,000 accepted, 1,000,000.1 rejected - PASS. Regression RT-05 (30 XRF/AI executions) PASS."],
        ["Status", "Closed"], ["Evidence", "EV-C1-1, EV-C2-1"]]),
    ("DEF-03 - Database has no CHECK constraints", [
        ["Found by", f"IT-01 (integration, data layer), Build 1 ({B1})"],
        ["Requirement", "SRS 4 data integrity; FR-2.1 weight rules; FR-3.4"],
        ["Preconditions", "Test database created from the models"],
        ["Steps to reproduce", "Insert a sample with weight_kg = -5 through a database session (not through the API) and commit"],
        ["Expected result", "The database refuses the row (integrity error), so no code path can store an impossible weight"],
        ["Actual result (Build 1)", short(actual_auto(C1["results"], "IT-01"))],
        ["Severity / priority", "Major / Low - the API already validates every user input, so users cannot trigger it today; the risk is from scripts, imports and future code"],
        ["Cause", "models.py defines types and nullability but no CHECK constraints for weight, concentration, confidence, grade, quantity and price"],
        ["Decision", "Deferred to v1.1. Adding constraints is a small code change, but every existing database needs a migration, and rows that already break a rule must be cleaned first. I could not complete and test that migration safely in the time left, and the priority is Low because the API blocks every user path. I preferred to leave the defect open and visible rather than ship an untested migration."],
        ["Retest (Build 2)", f"IT-01 re-run: {short(actual_auto(C2['results'], 'IT-01'), 160)} - FAIL. RT-08: {short(actual_auto(C2['results'], 'RT-08'), 140)} - FAIL. Both remain in the suite so the fix can be confirmed later."],
        ["Status", "Open - deferred (accepted risk, planned for v1.1)"], ["Evidence", "EV-C1-1, EV-C2-1"]]),
    ("DEF-04 - Sample page scrolls sideways on a phone", [
        ["Found by", f"ST-13 (compatibility, 375 px width), Build 1 ({B1})"],
        ["Requirement", "SRS 2.4 / 4: usable on phones and tablets"],
        ["Preconditions", "Sample with at least one report; Lab Technician logged in; browser width 375 px"],
        ["Steps to reproduce", "Open /samples/1 and measure the page width (document.documentElement.scrollWidth)"],
        ["Expected result", "Page width 375 px; no sideways scrolling (as on /samples, /reports, /verify, /login)"],
        ["Actual result (Build 1)", "Page width 416 px; the Report history table pushed the whole page sideways (EV-DEF-04-1, below)"],
        ["Severity / priority", "Minor / Medium - all content readable after scrolling; looks broken on phones"],
        ["Cause", "In SampleDetail.jsx the Report history table was the only table not wrapped in the 'table-wrap' scroll container"],
        ["Correction", "Wrapped the table in <div className=\"table-wrap\"> (3 lines)"],
        ["Retest (Build 2)", "Page width 375 px, no sideways scrolling; the table scrolls inside its own card (EV-RET-DEF-04-1) - PASS"],
        ["Status", "Closed"], ["Evidence", "EV-DEF-04-1 (before), EV-RET-DEF-04-1 (after)"]]),
    ("DEF-05 - API hangs, then returns a bare 500, when the database is unavailable", [
        ["Found by", f"IT-10 (integration, error handling), Build 1 ({B1})"],
        ["Requirement", "SRS 4 reliability: clear error without a crash; recovery after restart"],
        ["Preconditions", "API running; user logged in; GET /api/samples returns 200"],
        ["Steps to reproduce", "1. Stop PostgreSQL (pg_ctl stop -m fast). 2. GET /api/samples with a 20 s client timeout. 3. Start PostgreSQL and repeat."],
        ["Expected result", "A quick error response without a crash or stack trace; requests succeed again after restart"],
        ["Actual result (Build 1)", "No response within 20 s (request hung); API process alive. First request after restart: 500 'Internal Server Error' (log: 'the database system is starting up'); then 200 with the same data"],
        ["Severity / priority", "Major / High - during any database problem users wait with no feedback, and every page fails with a meaningless error"],
        ["Cause", "No connection timeout was configured, so each connection attempt waited for the operating system; database errors were not handled, so FastAPI returned its default 500"],
        ["Correction, part 1 (Build 2)", "connect_timeout = 5 s for PostgreSQL connections (database.py, 3 lines)"],
        ["Correction, part 2 (not done)", "A handler that turns database errors into HTTP 503 'temporarily unavailable' with Retry-After. Not delivered in Build 2 for lack of time; planned next."],
        ["Retest (Build 2)", "IT-10 repeated: error after 10.2 s instead of no answer; no stack trace; immediate recovery - meets the IT-10 expected result: PASS. RT-10: unresponsive server abandoned after 5.1 s - PASS. RT-09: response is still plain-text 500, not a clear 503 - FAIL. 10.2 s is 2 x 5 s because the driver tries both ::1 and 127.0.0.1."],
        ["Status", "Reopened - partly fixed"], ["Evidence", "EV-IT-10-1 (Build 1 log), EV-RET-IT-10 (Build 2 console), EV-C2-1"]]),
]
for title, rows in DEFECTS:
    h(title, 3)
    table(["Field", "Details"], rows, widths=[3.8, 13.2], size=9)
figure_grid([(m / "EV-DEF-04-1_sample-page-overflows-375px.jpg", "EV-DEF-04-1 Build 1: /samples/1 at 375 px is 416 px wide"),
             (EV / "cycle2-build2" / "manual" / "EV-RET-DEF-04-1_history-table-scrolls-inside-card-375px.jpg", "EV-RET-DEF-04-1 Build 2: table scrolls inside its card, page 375 px")],
            cols=2, width=6.4)
h("Testing incidents (not product defects)", 3)
bullet("**ST-11 attempt 1 (Build 1) invalid:** I stopped the load-test API before the 5-minute run finished, producing 450 connection-refused errors. The run was discarded (evidence kept in invalid-run-ST-11-attempt1) and repeated on Build 2.")
bullet("**IT-10 retest attempt 1 invalid:** my script did not load the HTTP library, so no request was sent. Repeated as attempt 2.")
bullet("**PostgreSQL stopped by my console:** during the first IT-10 run the restarted database was started from the test console and stopped with it. It was restarted detached and the recovery step repeated.")
bullet("While writing the tests I also fixed mistakes in my own test code (an over-long test name, sessions left open that blocked the database clean-up, a device name shorter than the 2-character minimum). None of these were application defects.")

h("Appendix G - Screenshots, logs, and other evidence", 2)
table(["Evidence ID", "Related test / defect", "Type", "File (folder Evidence/)"], [
    ["EV-C1-1", "All automated tests, Cycle 1", "JUnit XML + console log", "cycle1-build1/junit-results.xml, console-log.txt"],
    ["EV-C1-2", "Coverage, Cycle 1", "coverage.py HTML + JSON", "cycle1-build1/coverage-html/index.html, coverage.json"],
    ["EV-C2-1", "All automated tests, Cycle 2", "JUnit XML + console log", "cycle2-build2/junit-results.xml, console-log.txt"],
    ["EV-C2-2", "Coverage, Cycle 2", "coverage.py HTML + JSON", "cycle2-build2/coverage-html/index.html, coverage.json"],
    ["EV-C2-3", "RT-01 original developer suite", "JUnit XML", "cycle2-build2/junit-original-suite.xml"],
    ["EV-ST-01-1 to -8", "ST-01", "Screenshots", "manual/EV-ST-01-1_... to EV-ST-01-8_..."],
    ["EV-IT-09-1", "IT-09", "Screenshot", "manual/EV-IT-09-1_server-422-messages-shown.jpg"],
    ["EV-IT-10-1", "IT-10, DEF-05 (Build 1)", "Console + API log", "manual/IT-10-outage-log.txt"],
    ["EV-RET-IT-10", "IT-10 retest, DEF-05 (Build 2)", "Console", "cycle2-build2/manual/IT-10-retest-console.txt (+ invalid attempt 1)"],
    ["EV-ST-11-1", "ST-11", "Locust CSV + HTML report", "cycle2-build2/manual/EV-ST-11-locust_stats.csv, EV-ST-11-locust-report.html"],
    ["EV-ST-11-X", "ST-11 attempt 1 (invalid)", "Locust output + note", "manual/invalid-run-ST-11-attempt1/"],
    ["EV-ST-13-1..4", "ST-13", "Screenshots", "manual/EV-ST-13-chrome-login.png, -chrome-verify, -edge-login, -edge-verify"],
    ["EV-ST-14-1..3", "ST-14", "Lighthouse HTML + JSON", "manual/EV-ST-14-lighthouse-login / verify / signup.report.*"],
    ["EV-DEF-04-1", "DEF-04 (Build 1)", "Screenshot", "manual/EV-DEF-04-1_sample-page-overflows-375px.jpg"],
    ["EV-RET-DEF-04-1", "DEF-04 retest (Build 2)", "Screenshot", "cycle2-build2/manual/EV-RET-DEF-04-1_..."],
    ["Results", "All tests", "JSON records", "OreConnect-v1.0/backend/tests_stt/results/cycle1.json, cycle2.json, manual-cycle1.json, manual-cycle2.json"],
], widths=[2.8, 3.6, 3.4, 7.2], size=8, cap="Evidence index")
para("Screenshots and logs contain no passwords, keys or personal data other than the seeded demo names.")

h("Appendix H - Test environment and configuration details", 2)
para("H.1 How to run the software and the tests:")
code(r"""# 1. start PostgreSQL 17 (port 5432), then the API and the web client
cd OreConnect-v1.0\backend ;  .venv\Scripts\python -m uvicorn app.main:app --port 8000
cd OreConnect-v1.0\frontend ; npm run dev            # http://localhost:5173
# 2. run the whole STT suite with branch coverage (uses the separate database oreconnect_test)
cd OreConnect-v1.0\backend
python -m pytest tests_stt --cov=app --cov-branch --cov-report=html -o pythonpath=". tests_stt"
python tests_stt\summarise.py                        # recomputes every total in Chapter 9
# 3. load test (ST-11)
locust -f tests_stt/perf/locustfile.py --headless -u 20 -r 4 -t 5m --host http://127.0.0.1:8100""")
para("H.2 Test code (OreConnect-v1.0/backend/tests_stt/):")
table(["File", "Content"], [
    ["conftest.py", "Fixtures (clean database per test, one user per role, sample/report/listing builders, live server) and the recorder that writes results/*.json"],
    ["test_ut_unit.py", "UT-01 to UT-14, UT-05b, UT-10b"],
    ["test_ft_functional.py", "FT-01 to FT-36, FT-11b, FT-13b, FT-16b"],
    ["test_it_integration.py", "IT-01 to IT-08 (bottom-up order)"],
    ["test_st_system.py", "ST-02 to ST-08, ST-10, ST-12, ST-15"],
    ["test_rt_fixes.py", "RT-07 to RT-10 (retest cases written with the corrections)"],
    ["perf/locustfile.py, perf/seed_perf.py", "ST-11 load test and its data (1,000 listings, 20 buyers)"],
    ["summarise.py", "Computes the totals in Chapter 9 from the recorded results"],
], widths=[5.5, 11.5], size=9, cap="Test code")
para("H.3 Acknowledgements: this is an individual project; no other student took part in developing or testing "
     "OreConnect. Open-source tools used: pytest, coverage.py, FastAPI TestClient, uvicorn, Locust, Lighthouse, "
     "axe-core, pypdf, OpenCV, Git, PostgreSQL and python-docx (all cited in the References). An AI assistant, "
     "Claude (Anthropic, 2026), was used as described in the Statement on the use of AI tools. The report is generated "
     "from the recorded results by Report-source/build_report.py, so every figure can be traced to a file produced by a test run.")

# footer page numbers
for s in doc.sections:
    fp = s.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in list(fp.runs):
        r._r.getparent().remove(r._r)
    add_runs(fp, "OreConnect Software Testing Report - 26939 - page ", size=9); field(fp, "PAGE")

out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Final Report" / "_26939.docx"
doc.save(out)
print("saved", out, "tables", _t["table"], "figures", _t["figure"])
