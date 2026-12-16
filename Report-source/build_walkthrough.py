import sys
"""Builds OreConnect_STT_Assessment_Walkthrough.docx: each assessment component of the STT guide mapped to the
report page, the evidence file and the test code line that demonstrates it. Page and line numbers are looked up
in the generated _26939.pdf and the test files, so they stay correct after the report is regenerated."""
import re
from pathlib import Path

import pypdfium2
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "OreConnect-v1.0" / "backend" / "tests_stt"
APPSRC = ROOT / "OreConnect-v1.0"

pdf = pypdfium2.PdfDocument(str(ROOT / "Final Report" / "_26939.pdf"))
PAGES = [p.get_textpage().get_text_range() for p in pdf]


def page_of(heading):
    for i, t in enumerate(PAGES):
        if i > 3 and heading in t:  # skip title page + contents
            return i + 1
    return "?"


def line_of(file, pattern):
    for n, line in enumerate((TESTS / file if not file.startswith("..") else APPSRC / file[3:]).read_text(encoding="utf-8").splitlines(), 1):
        if re.search(pattern, line):
            return f"{file.replace('../', '')}:{n}"
    return f"{file}:?"


doc = Document()
st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman"); st.paragraph_format.space_after = Pt(6)
for name, size in (("Heading 1", 15), ("Heading 2", 12.5)):
    hs = doc.styles[name]; hs.font.name = "Times New Roman"; hs.font.size = Pt(size); hs.font.color.rgb = RGBColor(0, 0, 0)
    rf = hs.element.rPr.rFonts
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(a), None)
    rf.set(qn("w:ascii"), "Times New Roman"); rf.set(qn("w:hAnsi"), "Times New Roman")
s = doc.sections[0]; s.page_height, s.page_width = Cm(29.7), Cm(21.0)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(s, side, Cm(2.2))


def para(text, bold=False, size=None, center=False):
    p = doc.add_paragraph()
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            r = p.add_run(part); r.bold = bold or i % 2 == 1
            if size:
                r.font.size = Pt(size)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def shade(cell, fill):
    pr = cell._tc.get_or_add_tcPr(); e = OxmlElement("w:shd"); e.set(qn("w:val"), "clear"); e.set(qn("w:fill"), fill); pr.append(e)


def table(rows, widths, header=("Item", "Details"), size=10):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"
    for i, hd in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(hd); r.bold = True; r.font.size = Pt(size); shade(c, "D9E2F3")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; p = cells[i].paragraphs[0]
            for k, part in enumerate(re.split(r"\*\*(.+?)\*\*", str(v))):
                if part:
                    r = p.add_run(part); r.font.size = Pt(size); r.bold = k % 2 == 1
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph()


def code(text):
    for line in text.strip("\n").split("\n"):
        p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0)
        r = p.add_run(line or " "); r.font.name = "Consolas"; r.font.size = Pt(9)
        e = OxmlElement("w:shd"); e.set(qn("w:val"), "clear"); e.set(qn("w:fill"), "F2F2F2"); p._p.get_or_add_pPr().append(e)
    doc.add_paragraph()


R = "_26939.pdf"
para("SENG 8325 SOFTWARE TESTING TECHNIQUES", bold=True, size=14, center=True)
para("Assessment Walkthrough - how the model solution meets each requirement", bold=True, size=16, center=True)
para("OreConnect v1.0.0 - SHEDRICKBUCAGU ELISA (26939) - report file _26939.pdf", center=True)
para("How to use this document: each assessment component of the guide is listed with what it asks for, what was "
     "done, where it is in the report (page numbers of _26939.pdf), the evidence file (folder Evidence\\) and the test "
     "code that performs it (file:line in OreConnect-v1.0\\backend\\tests_stt, as shown in VS Code or Visual Studio). "
     "The last section shows how to re-run everything from scratch.")

table([
    ["Final Report\\_26939.pdf", "The Final Software Testing Report (the submission)"],
    ["Final Report\\_26939.docx", "Editable version of the same report"],
    ["OreConnect-v1.0\\", "The software under test with its Git history (3 commits: baseline, Build 1, Build 2) and the test suite"],
    ["OreConnect-v1.0\\backend\\tests_stt\\", "All test code; results\\ holds the recorded JSON results of every run"],
    ["Evidence\\", "Coverage reports, JUnit logs, screenshots, Locust and Lighthouse reports, outage logs"],
    ["Report-source\\", "Scripts that generate the report and this walkthrough from the recorded results"],
], [5.5, 11], header=("File / folder", "Purpose"))

COMPONENTS = [
    ("1. Testing preparation, methodology and source code demonstration (5 marks)",
     "Objectives, scope, requirements, environment, test data, risks, entry/exit criteria, clear bottom-up strategy, fully implemented software.",
     [["Purpose, objectives, scope, requirements", f"Chapter 1, sections 1.2-1.4, page {page_of('1.3 Testing objectives')}"],
      ["Constraints and assumptions", f"Section 1.6, page {page_of('1.6 Constraints and assumptions')}"],
      ["Bottom-up strategy; levels and techniques with reasons", f"Sections 2.1-2.2, page {page_of('2.1 Overall testing strategy')}"],
      ["Environment (exact versions, hardware)", f"Section 2.3, page {page_of('2.3 Test environment')} - deviations from the plan stated"],
      ["Test data and test case design", f"Section 2.4, page {page_of('2.4 Test data and test case design')}"],
      ["Entry / exit criteria", f"Section 2.5 (page {page_of('2.5 Entry and exit criteria')}) and the evaluation in 9.5 (page {page_of('Exit criteria evaluation')})"],
      ["Risks and what actually happened", f"Section 2.6, page {page_of('2.6 Risks and limitations')}"],
      ["Source code demonstration", f"Section 1.5 (page {page_of('1.5 Software overview')}): components, file sizes, diagram, Git builds; run commands in Appendix H. Code in OreConnect-v1.0\\backend\\app and frontend\\src; all 29 requirements traced in section 9.4"]]),
    ("2. Unit testing and white-box testing (5 marks)",
     "Relevant units tested, internal logic and decision paths examined, coverage evidence or justified limitations, results analysed.",
     [["Units chosen and why", f"Section 3.1, page {page_of('3.1 Objectives and scope')}"],
      ["White-box techniques; decision coverage design (each decision -> test)", f"Section 3.2, page {page_of('3.2 White-box techniques applied')}"],
      ["Unit test records UT-01..UT-14 (+ UT-05b, UT-10b)", f"Section 3.3, page {page_of('3.3 Test cases and execution results')}"],
      ["Coverage (statement, branch; condition not measured) and uncovered code explained", f"Section 3.4, page {page_of('3.4 Coverage results')}; per-module table in Appendix B; Evidence\\cycle2-build2\\coverage-html\\index.html"],
      ["Findings", f"Section 3.5, page {page_of('3.5 Unit testing findings')}"],
      ["Code: XRF validation tests", line_of("test_ut_unit.py", r"def test_UT_01_")],
      ["Code: boundary value test of the row limit", line_of("test_ut_unit.py", r"def test_UT_05b_")],
      ["Code: all six role-check paths", line_of("test_ut_unit.py", r"def test_UT_13_")]]),
    ("3. Functional testing and black-box testing (5 marks)",
     "Requirement-based tests, positive and negative cases, suitable black-box techniques, expected vs actual, feature coverage.",
     [["Black-box techniques; EP and BVA design table; decision table", f"Section 4.2, page {page_of('4.2 Black-box techniques applied')}; state-transition models in Appendix C"],
      ["Functional records FT-01..FT-36 (+ FT-11b, FT-13b, FT-16b)", f"Section 4.3, page {page_of('4.3 Functional test execution results')}"],
      ["Analysis of failures and patterns", f"Section 4.4, page {page_of('4.4 Functional testing analysis')}"],
      ["Code: test that found DEF-01", line_of("test_ft_functional.py", r"def test_FT_11b_")],
      ["Code: test that found DEF-02", line_of("test_ft_functional.py", r"def test_FT_16b_")],
      ["Code: QR code decoded from the PDF", line_of("test_ft_functional.py", r"QRCodeDetector")]]),
    ("4. Integration testing (5 marks)",
     "Reasoned integration order, interface and interaction tests, data exchange and error handling, results recorded.",
     [["Bottom-up order with reasons; drivers and harness", f"Section 5.2, page {page_of('5.2 Bottom-up integration approach')}"],
      ["Integration records IT-01..IT-10", f"Section 5.3, page {page_of('5.3 Integration test cases and results')}"],
      ["Findings (data exchange, error handling, interactions not tested)", f"Section 5.4, page {page_of('5.4 Integration findings')}"],
      ["Error handling (database outage) evidence", "Evidence\\manual\\IT-10-outage-log.txt (Build 1), Evidence\\cycle2-build2\\manual\\IT-10-retest-console.txt (Build 2)"],
      ["Code: data-layer test that found DEF-03", line_of("test_it_integration.py", r"def test_IT_01_")],
      ["Code: AI uses latest result set", line_of("test_it_integration.py", r"def test_IT_04_")]]),
    ("5. Overall system testing (5 marks)",
     "End-to-end workflows, functional and non-functional checks, results and limitations explained.",
     [["End-to-end workflows; ST-01 with 8 screenshots", f"Section 6.2, page {page_of('6.2 End-to-end functional testing')}; Evidence\\manual\\EV-ST-01-*.jpg"],
      ["Non-functional results by quality characteristic", f"Section 6.3, page {page_of('6.3 Non-functional testing')}"],
      ["Findings and limitations; all 15 system records", f"Section 6.4 (page {page_of('6.4 System testing findings')}); records in Appendix A"],
      ["Load test report", "Evidence\\cycle2-build2\\manual\\EV-ST-11-locust-report.html (open in a browser)"],
      ["Accessibility reports", "Evidence\\manual\\EV-ST-14-lighthouse-*.report.html"],
      ["Code: access sweep 35 endpoints x 6 roles", line_of("test_st_system.py", r"def test_ST_06_")],
      ["Code: performance with 5,000 samples", line_of("test_st_system.py", r"def test_ST_10_")],
      ["Honest gaps", "ST-09 NOT RUN (no participant), ST-13 BLOCKED (no Firefox / phone) - explained in the report"]]),
    ("6. Regression testing and retesting (5 marks)",
     "Changes identified, original failures retested, related passing tests selected, outcomes documented.",
     [["Exact changes (Git diff Build 1 -> Build 2)", f"Section 7.1, page {page_of('7.1 Changes that triggered')}; run: git diff 2b54997 2051067 -- backend/app frontend/src"],
      ["Selection strategy", f"Section 7.2, page {page_of('7.2 Regression test selection strategy')}"],
      ["Regression and retest results (previous vs current)", f"Section 7.3, page {page_of('7.3 Regression execution results')}"],
      ["Retesting vs regression analysis (0 regressions; RT-01 FAIL and RT-02 NOT RUN explained)", f"Section 7.4, page {page_of('7.4 Retesting and regression analysis')}; full records in Appendix E"],
      ["Code: retest cases written with the fixes", line_of("test_rt_fixes.py", r"def test_RT_07_")]]),
    ("7. Defect management and evidence (2 marks)",
     "Reproducible, traceable defects with severity, priority, status, labelled evidence, fixes and retest tracked.",
     [["Recording process; severity and priority scales", f"Section 8.1, page {page_of('8.1 Defect recording and classification')}"],
      ["Defect summary and status analysis", f"Sections 8.2-8.3, page {page_of('8.2 Defect summary')}"],
      ["Significant defects and outstanding risks", f"Sections 8.4-8.5, page {page_of('8.4 Significant defect descriptions')}"],
      ["Full defect reports (steps, expected, actual, cause, fix or deferral reason, retest)", f"Appendix F, page {page_of('Appendix F - Detailed defect reports')}"],
      ["Before / after evidence", "EV-DEF-04-1 and EV-RET-DEF-04-1 (screenshots in Appendix F), outage logs for DEF-05"],
      ["Testing incidents (tester mistakes, invalid runs) disclosed", f"Appendix F, page {page_of('Testing incidents (not product defects)')}"]]),
    ("8. Results analysis and conclusion (2 marks)",
     "Accurate totals and pass rate, interpretation, unresolved risks disclosed, conclusion supported by evidence.",
     [["Totals by level and per cycle; pass rate with its denominator", f"Section 9.1, page {page_of('9.1 Overall test execution summary')} (computed by tests_stt\\summarise.py)"],
      ["Results by level; defect analysis", f"Sections 9.2-9.3, page {page_of('9.2 Results by testing level')}"],
      ["Coverage and requirement traceability (29 of 29)", f"Section 9.4, page {page_of('9.4 Coverage and requirement traceability')}"],
      ["Quality assessment, exit criteria, threats to validity", f"Sections 9.5-9.6, page {page_of('9.5 Interpretation and quality assessment')}"],
      ["Conclusion and recommendation (conditional)", f"Chapter 10, page {page_of('10.1 Conclusion')}"]]),
    ("9. Report organisation and presentation (6 marks)",
     "Complete coherent report, template used, readable tables/figures, consistent identifiers, clear writing, appendices.",
     [["Course template followed", "Built on the supplied Software Testing Report Template: title block, declaration, abstract, contents, Chapters 1-10 with the template's section and table headings, references, Appendices A-H"],
      ["Consistent identifiers", "UT/FT/IT/ST/RT test IDs, DEF-xx defects, EV-xx evidence used the same way in every table"],
      ["Appendices", f"A execution records (page {page_of('Appendix A - Detailed')}), B coverage, C black-box design, D evidence, E regression, F defect reports, G evidence index, H environment (page {page_of('Appendix H')})"],
      ["Format", "Template styles, Times New Roman 12, numbered tables and figures, page numbers, file named _26939.pdf"]]),
]
for title, ask, rows in COMPONENTS:
    doc.add_heading(title, 1)
    para("**The guide asks for:** " + ask)
    table(rows, [6.0, 10.5], header=("What was done", "Where to find it"), size=9.5)

doc.add_heading("Defects in one view (what was improved and what still fails)", 1)
table([
    ["DEF-01", "Dashboard counted listings with a revoked report", "Fixed in Build 2", "FT-11b PASS", "Closed"],
    ["DEF-02", "ppm values above 1,000,000 accepted", "Fixed in Build 2", "FT-16b, RT-07 PASS", "Closed"],
    ["DEF-03", "No database CHECK constraints", "Deferred (needs migration)", "IT-01, RT-08 still FAIL", "Open"],
    ["DEF-04", "Sample page too wide on a phone", "Fixed in Build 2", "375 px check PASS", "Closed"],
    ["DEF-05", "Database outage: hang, then bare 500", "Part 1 fixed (timeout); part 2 (503 message) not done", "IT-10, RT-10 PASS; RT-09 FAIL", "Open - partly fixed"],
], [1.6, 4.6, 4.0, 3.6, 2.7], header=("ID", "Defect", "Action", "Retest", "Status"), size=9.5)

doc.add_heading("Running everything from scratch", 1)
para("1. Start PostgreSQL 17 (installed in D:\\PostgreSQL):")
code(r'powershell -ExecutionPolicy Bypass -File "E:\STT ass\scripts\start-db.ps1"')
para("2. Create backend\\.env from backend\\.env.example (database URL, SECRET_KEY, TEST_DATABASE_URL pointing to oreconnect_test) "
     "and install the backend once:")
code(r'''cd OreConnect-v1.0\backend
python -m venv .venv ; .venv\Scripts\pip install -r requirements.txt''')
para("3. Run the whole test suite with coverage (about 3 minutes); results go to tests_stt\\results\\<STT_RUN>.json:")
code(r'''$env:STT_RUN = "rerun"
.venv\Scripts\python -m pytest tests_stt --cov=app --cov-branch --cov-report=html -o pythonpath=". tests_stt"
.venv\Scripts\python tests_stt\summarise.py''')
para("Expected on Build 2: 101 passed, 3 failed (IT-01, RT-08, RT-09 - the open defects). To see Build 1's failures, run "
     "git checkout 2b54997 -- backend/app frontend/src first (and git checkout 2051067 -- backend/app frontend/src to return).")
para("4. Start the application for the manual system tests:")
code(r'''.venv\Scripts\python -m uvicorn app.main:app --port 8000
cd ..\frontend ; npm install ; npm run dev        # open http://localhost:5173''')
para("5. Load test (ST-11): seed the performance database, start an API on port 8100, then:")
code(r'''$env:DATABASE_URL = "<url of database oreconnect_perf>" ; .venv\Scripts\python -m tests_stt.perf.seed_perf
.venv\Scripts\locust -f tests_stt/perf/locustfile.py --headless -u 20 -r 4 -t 5m --host http://127.0.0.1:8100''')
para("6. Regenerate the report and this walkthrough from the recorded results:")
code(r'''cd ..\..\Report-source
python build_report.py ; powershell -File export_pdf.ps1 "..\Final Report\_26939.docx"
python build_walkthrough.py ; powershell -File export_pdf.ps1 "..\OreConnect_STT_Assessment_Walkthrough.docx"''')

out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "OreConnect_STT_Assessment_Walkthrough.docx"
doc.save(out); print("saved", out)