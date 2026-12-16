"""Builds the oral defence script for the STT project (Oral Defence/OreConnect_Oral_Defence_Script.docx).
All figures come from the Final Software Testing Report (_26939.pdf) and tests_stt/results/*.json."""
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Oral Defence"
OUT.mkdir(exist_ok=True)

doc = Document()
st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(6); st.paragraph_format.line_spacing = 1.15
for name, size in (("Heading 1", 16), ("Heading 2", 13.5), ("Heading 3", 12)):
    hs = doc.styles[name]; hs.font.name = "Times New Roman"; hs.font.size = Pt(size); hs.font.bold = True
    hs.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F) if name != "Heading 3" else RGBColor(0, 0, 0)
    rf = hs.element.rPr.rFonts
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(a), None)
    rf.set(qn("w:ascii"), "Times New Roman"); rf.set(qn("w:hAnsi"), "Times New Roman")
sec = doc.sections[0]; sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2.3))


def runs(p, text, size=None, italic=False, color=None):
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            r = p.add_run(part); r.bold = i % 2 == 1; r.italic = italic
            if size: r.font.size = Pt(size)
            if color: r.font.color.rgb = color


def para(text, size=None, center=False, italic=False, after=None, indent=None):
    p = doc.add_paragraph(); runs(p, text, size, italic)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if indent: p.paragraph_format.left_indent = Cm(indent)
    return p


def shade(cell, fill):
    pr = cell._tc.get_or_add_tcPr(); e = OxmlElement("w:shd"); e.set(qn("w:val"), "clear"); e.set(qn("w:fill"), fill); pr.append(e)


def say(*paras):
    """Spoken text: a light-blue bar on the left, as a script to read aloud."""
    for t in paras:
        p = doc.add_paragraph(); runs(p, t)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.left_indent = Cm(0.5)
        pPr = p._p.get_or_add_pPr(); b = OxmlElement("w:pBdr"); l = OxmlElement("w:left")
        for k, v in (("w:val", "single"), ("w:sz", "18"), ("w:space", "10"), ("w:color", "8EAADB")):
            l.set(qn(k), v)
        b.append(l); pPr.append(b)


def box(label, text, fill="FFF8E1"):
    t = doc.add_table(rows=1, cols=1); t.style = "Table Grid"
    c = t.rows[0].cells[0]; shade(c, fill); c.text = ""
    p = c.paragraphs[0]; r = p.add_run(label + "  "); r.bold = True; runs(p, text)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def bullets(items, style="List Bullet"):
    for t in items:
        q = doc.add_paragraph(style=style); runs(q, t); q.paragraph_format.space_after = Pt(2)


def table(header, rows, widths, size=10):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(size); shade(c, "D9E2F3")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; runs(cells[i].paragraphs[0], str(v), size)
            fill = {"PASS": "E2F0D9", "FAIL": "F8D7DA", "BLOCKED": "FFF3CD", "NOT RUN": "EDEDED",
                    "Closed": "E2F0D9"}.get(str(v))
            if fill: shade(cells[i], fill)
    for row in t.rows:
        for i, w in enumerate(widths): row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def qa(q, a, follow=None):
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(2); p.paragraph_format.keep_with_next = True
    runs(p, "Q: " + q, color=RGBColor(0x9C, 0x27, 0x27)); p.runs[0].bold = True
    for t in (a if isinstance(a, list) else [a]):
        say(t)
    if follow:
        f = doc.add_paragraph(); f.paragraph_format.left_indent = Cm(0.5)
        runs(f, "Follow-up: " + follow[0], italic=True, color=RGBColor(0x9C, 0x27, 0x27)); f.runs[0].bold = True
        say(follow[1])


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def toc():
    p = doc.add_paragraph()
    def fld(t):
        r = p.add_run(); e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), t); r._r.append(e)
    fld("begin")
    r = p.add_run(); it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = 'TOC \\o "1-2" \\h \\z \\u'; r._r.append(it)
    fld("separate"); p.add_run("Contents - update field"); fld("end")

# ================================================================ COVER
para("ADVENTIST UNIVERSITY OF CENTRAL AFRICA (AUCA)", 12, center=True, after=0).runs[0].bold = True
para("SENG 8325 Software Testing Techniques", 12, center=True, after=40)
p = para("ORAL PROJECT DEFENCE", 26, center=True, after=4); p.runs[0].bold = True
para("OreConnect - Mineral Analysis, Verification and Trading Platform", 15, center=True, after=4)
para("v1.0.0 - Build 1 (Git 2b54997) and Build 2 (Git 2051067)", 12, center=True, italic=True, after=40)
table(["", ""], [["Student", "SHEDRICKBUCAGU ELISA - 26939"], ["Lecturer", "Mr. Adonai"],
                 ["Report defended", "_26939.pdf - Final Software Testing Report (43 pages)"],
                 ["Companion documents", "Assessment Walkthrough; Step-by-Step Testing Guide"]], [4.5, 11.5], 11)
para("", after=20)
box("How to use this document.", "Text with a **blue bar on the left** is meant to be **spoken** - rehearse it aloud until it "
    "sounds like your own words; do not read it word for word in front of the lecturer. Plain text and boxes are background "
    "for you. Every number in this script comes from the report and the recorded results (tests_stt/results); if the lecturer "
    "asks for proof, the box 'Show' tells you which page, figure or file to open.", "EAF1FB")
page_break()
p = para("Contents", 16, after=6); p.runs[0].bold = True; toc(); page_break()

# ================================================================ KEY FACTS (one page)
doc.add_heading("The ten facts to have in your head", 1)
table(["#", "Fact", "Value"], [
    ["1", "What was tested", "OreConnect v1.0.0 - FastAPI + React + PostgreSQL 17.6; 5 roles; 29 sub-requirements FR-1.1 to FR-7.5"],
    ["2", "Builds", "Build 1 = 2b54997 (as developed); Build 2 = 2051067 (4 files, +14 / -2 lines of fixes)"],
    ["3", "Planned tests", "81 (14 unit, 36 functional, 10 integration, 15 system, 6 regression) + 9 added = 90"],
    ["4", "Final status (planned)", "76 PASS, 2 FAIL (IT-01, RT-01), 1 BLOCKED (ST-13), 2 NOT RUN (ST-09, RT-02)"],
    ["5", "Pass rate", "97.4 % planned (76 / 78); 95.4 % all 90 cases (83 / 87). Formula: Passed / (Passed + Failed)"],
    ["6", "Automated runs", "Cycle 1: 98 executions, 95 pass / 3 fail. Cycle 2: 104 executions, 101 pass / 3 fail"],
    ["7", "Coverage", "89.0 % statement + branch (Build 2); xrf 97.4 %, classifier 97.4 %, security 100 %"],
    ["8", "Defects", "5 found: 0 critical, 3 major, 2 minor. Closed DEF-01, 02, 04; DEF-05 partly fixed; DEF-03 deferred"],
    ["9", "Regressions", "0 - no test that passed on Build 1 failed on Build 2"],
    ["10", "Recommendation", "Conditionally ready: supervised pilot yes, production no (until DEF-05 and DEF-03 closed)"],
], [0.8, 4.2, 11.0], 10)

# ================================================================ PART 1
page_break()
doc.add_heading("PART 1 - The Oral Defence Script", 1)
para("About 12-15 minutes when spoken at a normal pace. Each section matches one assessment area (A-H) of the "
     "Software Testing Project Assessment Sheet, in the same order, so the lecturer can follow the sheet while you speak.", italic=True)

doc.add_heading("Opening", 2)
say("Good morning, sir. My name is Shedrickbucagu Elisa, student ID 26939. Today I am going to defend the testing work I "
    "carried out on my own project, OreConnect - a web platform for registering mineral samples, recording their XRF "
    "analysis, getting an AI-assisted classification, approving verifiable laboratory reports, and trading minerals on a "
    "marketplace.",
    "I will follow the order of the assessment sheet: first how I prepared and what strategy I chose, then each testing "
    "level from the bottom up - unit, functional, integration and system - then the defects I found, how I corrected and "
    "retested them, and finally what the results tell us about the quality of the software. I want to say from the start "
    "that not everything passed. Some defects are still open and some tests could not be run, and I will explain each one honestly.")

doc.add_heading("A. Testing preparation and methodology", 2)
say("After I finished developing OreConnect, I moved to the testing phase. The first thing I did was to fix exactly what I "
    "was testing. The software is OreConnect version 1.0.0. I identify builds by their Git commit, because a commit cannot "
    "change after the fact. Build 1, commit 2b54997, is the application exactly as I developed it - I only added the test "
    "suite, and the Git diff of the application folders is empty. Build 2, commit 2051067, is the same code plus my "
    "corrections: four files, fourteen lines added and two changed.",
    "My objectives were four. First, to verify every one of the 29 sub-requirements in my SRS, FR-1.1 to FR-7.5, with "
    "positive and negative tests. Second, to confirm the business rules that protect trust in a report: the AI can never "
    "approve a sample, a rejection always needs a comment, only an approved and unrevoked report can back a marketplace "
    "listing, and an unregistered instrument is always refused. Third, to check the non-functional requirements - "
    "performance, security, privacy, accessibility, compatibility, usability and data integrity. And fourth, to find, record, "
    "correct and retest defects, and prove through regression that my corrections did not break anything else.",
    "For scope, all seven functional areas were in scope: accounts, samples, XRF analysis, the AI, the IoT instruments, "
    "reports with PDF and QR code, and the marketplace. I put some things out of scope and wrote down why: features the SRS "
    "excludes from version 1, like password reset and payments; a live MQTT broker on real XRF hardware, because I have no "
    "instrument or broker, so I tested the gateway handler and the HTTP ingest instead; and the accuracy of the AI on real "
    "laboratory data, because no labelled real data exists yet.",
    "The environment was my laptop - an Intel Core i5 twelfth generation with 7.7 gigabytes of RAM, Windows 11 - with "
    "Python 3.13, Node 25, and PostgreSQL 17.6. I used three separate databases so tests could not contaminate each other: "
    "oreconnect_test for the automated tests, emptied before every single test; oreconnect_systest for the manual system "
    "tests with one seeded account per role; and oreconnect_perf with one thousand listings for the load test.",
    "My test data was organised in classes: valid data such as a cassiterite sample with tin 71.5 percent; invalid data such "
    "as the element 'Xq' or a concentration of 'abc'; boundary values such as a weight of 0, 0.001, 100,000 and 100,000.1 "
    "kilograms; missing data such as an empty rejection comment; unusual data such as a lower-case element 'sn' or uranium "
    "0.2 percent; and volume data - five thousand samples and one thousand listings.",
    "I identified five risks before testing and I recorded what actually happened to each. The most important one is that "
    "I wrote the code and I test it, so I have blind spots. To reduce that, I wrote expected results from the SRS, never from "
    "the code. Another risk, the fixed timeline, actually happened: I could not fix every defect in time, and I will come back to that.",
    "My entry criteria were a committed build that starts without errors, a reviewed SRS, prepared data and tools. My exit "
    "criteria were that every planned test has a status, every failure is linked to a defect, no critical defect is open, "
    "major defects are fixed or formally accepted, and every requirement has at least one executed test.",
    "Finally, the strategy. I followed a bottom-up order: units first, then features through the API, then the joins between "
    "components, then the complete system, and after the corrections, retesting and regression. The reason is simple: if "
    "each level builds on parts already shown to work, then when something fails I know it is in the newest piece I added. "
    "And I want to be precise on one point: white-box and black-box are not levels. They are approaches - ways of designing "
    "tests - and I used them inside the levels. Mostly white-box at unit level, mostly black-box at functional and system level.")
box("Show if asked:", "Report Chapters 1-2 (pages 5-9): Table 1 scope, Table 4 levels and techniques, Table 5 environment, Table 6 test data, "
    "Table 7 entry/exit criteria, Table 8 risks; exit criteria evaluated in Table 30 (p.28). Git: run  git log --oneline  in OreConnect-v1.0.")

doc.add_heading("B. Unit testing and white-box testing", 2)
say("When I began unit testing, I focused on the individual components where one mistake would spread into every report. "
    "I chose five units: the XRF validation and file parsing in services/xrf.py; the AI classifier in ai/classifier.py; "
    "report-number generation and PDF creation in services/reports.py; and password hashing and role checks in security.py. "
    "I called each unit directly, without the web layer, so that a failure could only come from that unit.",
    "This is where I used white-box testing. I opened the code and listed every decision in it. For example, the function "
    "validate_rows, between lines 58 and 97 of xrf.py, has a decision for an empty list, for more than 200 rows, for a "
    "missing field, for an unknown element, for a value that is not a number, for a negative value, for a percentage above "
    "100, and for a duplicate element. For each decision I designed one test that makes it true and one that makes it "
    "false. That is decision coverage - Table 9 in my report shows each decision, its line, and the test that drives each outcome.",
    "Let me give one concrete example. For the 100 percent rule, UT-04 sends exactly 100 percent and expects it accepted, "
    "and UT-03 sends 100.01 percent and expects 'Row 1: concentration above 100%'. Both happened. That tells me the "
    "comparison in the code is 'greater than', not 'greater than or equal', which is correct because a pure element is 100 percent.",
    "I had 14 planned unit tests, and I added two boundary cases while executing: UT-05b, which sends 200 rows and then 201 "
    "rows, and UT-10b, which checks that a typical cassiterite sample raises no anomaly flag. All of them passed on both "
    "builds - 32 executions counting the parametrised cases.",
    "To measure how much of the code my tests actually executed, I used coverage.py in branch mode. Branch mode is "
    "stricter than statement coverage, because it checks that every 'if' was taken both ways, not just that each line ran. "
    "Overall coverage on Build 2 is 89.0 percent combined - 91.0 percent of statements and 78.1 percent of branches. More importantly, coverage is highest where the risk is highest: 97.4 "
    "percent for XRF validation, 97.4 percent for the classifier, and 100 percent for security and the public verification router.",
    "I also analysed what was not covered, because the guide asks for justified limitations. Line 83 of xrf.py - an unknown "
    "unit such as 'g' - is never tested. My plan lists 'g' as invalid data, so that is a gap in my execution, and I say so. "
    "The non-UTF-8 CSV branch is also not covered. Two defensive branches - an empty input to the classifier and ten "
    "report-number collisions in a row - cannot be reached in normal use without mocking. The IoT gateway is only at 59.8 "
    "percent because no MQTT broker was installed. And the React code has no coverage figure at all, because the project has "
    "no JavaScript test tool; I tested it through the browser instead.",
    "Unit testing found no defect. I do not see that as a weakness. The defects I found later were in places where units "
    "are combined, or where a rule was missing completely - and a unit test cannot reveal a missing rule until someone thinks of the case.")
box("Show if asked:", "Report Chapter 3: Table 9 (decisions, p.10), Table 10 (unit records, p.11), Table 11 (coverage by type, p.12), "
    "Appendix B Table 33 (coverage by module, p.36); Evidence/cycle2-build2/coverage-html/index.html - click xrf.py to see the red uncovered line 83.")

doc.add_heading("C. Functional testing and black-box testing", 2)
say("Once the units were trustworthy, I tested the features against the requirements. Here I deliberately switched to "
    "black-box thinking: I derived every functional test from the SRS and the observable behaviour, not from the code. "
    "I had 36 planned functional tests, FT-01 to FT-36, and every requirement has at least one positive and one negative case.",
    "I used five black-box techniques, and I chose each one for a reason. Equivalence partitioning, where I divide the inputs "
    "into classes that should behave the same and test one value from each. For login, the classes are a valid password, a "
    "wrong password and an unknown email - FT-02 confirmed that both invalid classes return the same message 'Incorrect email "
    "or password', which is also a security property, because an attacker cannot learn which emails exist.",
    "Boundary value analysis, because errors cluster at limits. The sample weight must be greater than zero and at most "
    "100,000 kilograms, so I tested 0, 0.001, 100,000 and 100,000.1. Zero and 100,000.1 were refused with HTTP 422, and "
    "0.001 and 100,000 were accepted.",
    "Decision tables, for rules that combine conditions. Publishing a listing depends on the report status, whether it is "
    "revoked, and whether it belongs to the same company. FT-33 tried each combination - no report, an unapproved report, "
    "another company's report, a revoked report and an approved report - and only the last one published.",
    "State transitions, for the sample life cycle: Received, Analysed, Under Review, then Approved or Rejected. FT-15 walked "
    "the valid path and also tried invalid transitions - submitting with no results returned 409, and adding results while "
    "Under Review returned 422. And use-case testing for the complete user stories at system level.",
    "All 36 planned functional tests passed. But the most valuable tests were the three I added while executing. When I "
    "tested the concentration rules, I realised my partitions covered percent but not parts per million. One million ppm is "
    "100 percent, so 2,500,000 ppm is 250 percent - impossible. I added FT-16b, and on Build 1 the system saved it with HTTP "
    "201. That became defect DEF-02. Similarly, for the decision table I asked: what happens to the dashboard when a report "
    "behind a published listing is revoked? FT-11b showed that buyers saw 0 listings but the administrator's dashboard still "
    "counted 1. That became DEF-01. Both passed on Build 2 after correction.",
    "What this taught me is the limit of testing only what the plan foresaw. Thinking about the other side of each partition - "
    "ppm as well as percent, revoked as well as approved - found defects that the planned cases had missed.")
box("Show if asked:", "Report Chapter 4: Table 12 (partitions and boundaries, p.13), Table 13 (decision table, p.14), Table 14 (functional "
    "records, pp.14-17); state-transition models in Appendix C (p.37); test code tests_stt/test_ft_functional.py.")

doc.add_heading("D. Integration testing", 2)
say("Next I tested how the components work together. I used a reasoned bottom-up order, joining one new component at a "
    "time to parts already tested, so that a failure would point to the newest interface. The order was: first the API with "
    "PostgreSQL, then the sample status with the XRF results, then the XRF results feeding the AI, then the IoT gateway, then "
    "report approval producing the number, QR code and PDF, then reports feeding verification and the marketplace, then the "
    "React client with the API, and last the error handling when the database goes down.",
    "I checked data exchange in both directions, not only that calls succeed. In IT-04 I entered results twice and confirmed "
    "the AI used the latest result set, number 2, and converted ppm to percent correctly. In IT-06 I approved a report, "
    "generated the PDF, decoded its QR code with OpenCV, and compared the decoded address with the stored report number - "
    "they matched. In IT-09 I tested the browser against the API: I placed a forged token in the browser storage and "
    "reloaded; the client got 401, cleared the token and went back to the login page. Then I submitted the invalid row 'Xq' "
    "and minus 3, and both server messages appeared unchanged in the red box on screen.",
    "Nine of the ten integration tests pass on the final build. Two defects came from this level, and both are about error "
    "handling between components rather than the main data flow.",
    "IT-01 exposed DEF-03. The API refuses a negative weight, but when I wrote a weight of minus 5 directly into the "
    "database, the database accepted it, because my tables have no CHECK constraints. So any future script or import that "
    "bypasses the API could store impossible values. This defect is deferred, so IT-01 fails on both builds - and I left it "
    "failing on purpose, so the fix can be confirmed later.",
    "IT-10 exposed DEF-05. I stopped PostgreSQL while the API was running. On Build 1 the request got no answer within 20 "
    "seconds, and after the restart the first request returned a bare 500. On Build 2, after my partial fix, the API answers "
    "after 10.2 seconds and recovers immediately. That meets the expected result I wrote in the plan, so IT-10 passes on "
    "Build 2 - but the defect stays open, because the user still sees a meaningless 'Internal Server Error'.")
box("Show if asked:", "Report Chapter 5 (pp.17-19), Table 15; Figure 9 (EV-IT-09-1, Appendix D p.37); Evidence/manual/IT-10-outage-log.txt "
    "(Build 1) and Evidence/cycle2-build2/manual/IT-10-retest-console.txt (Build 2).")

doc.add_heading("E. Overall system testing", 2)
say("At system level I tested the complete software the way real users would use it. The central test, ST-01, I performed "
    "manually in the browser with one account per role. As the technician I registered sample OC-2026-000001 and entered tin "
    "71.5, iron 2.1 and silicon 4 percent. The AI suggested Cassiterite, tin ore, with 81.3 percent confidence, labelled "
    "AI-assisted. I submitted it. As the manager I approved it, and the system issued report number OCR-2026-EJNMXULU with "
    "a QR code. As the company I published a listing linked to that report. As the buyer I filtered cassiterite with grade at "
    "least 70 percent, found the listing, opened its report and sent an enquiry. Then, logged out, I verified the report "
    "number on the public page and it showed Valid. The same sample code, mineral and report number appeared on every page, "
    "in the PDF and on the verification page. I captured eight screenshots of these steps - Figures 1 to 8.",
    "ST-02 to ST-05 automated the other workflows through the live API: the rejection and resubmission loop, an instrument "
    "sending results, revoking a report, and the account life cycle.",
    "Then the non-functional checks. For performance, with 5,000 samples and 1,000 listings, the 95th-percentile response "
    "time was 0.317 seconds for login and 28 milliseconds for a search - the limit was 1 second. For load, I ran Locust "
    "with 20 concurrent buyers for 5 minutes on Build 2: 2,953 requests, zero failures, 95th percentile 28 milliseconds for "
    "search and 410 for login - login is slower because bcrypt is deliberately slow. For security, I called every one of "
    "35 endpoints with each of 6 identities - 210 calls - and there was no mismatch with the role rules in my SRS. Script and "
    "SQL injection text was stored as plain text with no effect, and all passwords and device keys are stored only as bcrypt "
    "hashes. For privacy, 50 random report numbers on the public page found nothing, and a valid result shows only the "
    "sample, mineral, type, source, date and laboratory - no names, emails or prices. For accessibility, Lighthouse scored "
    "100 on the login, signup and verify pages, and axe-core found zero violations on the signed-in pages. For integrity, "
    "the same values appeared in the API, the database and the PDF, over 20 consecutive runs.",
    "Thirteen of fifteen system tests passed. Two did not. ST-13, compatibility, is BLOCKED: Chrome and Edge worked, and at "
    "phone width I found DEF-04, which I fixed - but Firefox was not installed and I had no physical Android phone, so I "
    "cannot claim the test passed. ST-09, usability, was NOT RUN: the plan requires a classmate who has never seen "
    "OreConnect, and none was available. I did not substitute my own opinion for a real user, because that would not be a usability result.")
box("Show if asked:", "Report Chapter 6 (pp.19-22): Table 16 end-to-end tests, Figures 1-8 (ST-01), Table 17 non-functional; all 15 system records in Table 31 (Appendix A, p.32); "
    "Evidence/cycle2-build2/manual/EV-ST-11-locust* (load), Evidence/manual/EV-ST-14* (Lighthouse).")

doc.add_heading("F. Regression testing and retesting", 2)
say("When I encountered a defect, I documented it, examined its cause, applied a correction, and then performed retesting "
    "to verify whether the correction had resolved the problem. I want to separate two ideas here, because they are often "
    "confused. Retesting means repeating the exact test that failed, to confirm the defect is fixed. Regression testing means "
    "re-running tests that previously passed, to make sure the fix did not break something else.",
    "Build 2 contains only four changes, and knowing exactly what changed is what allowed me to choose regression tests. "
    "For DEF-01, the dashboard count in routers/public.py now joins the report table and requires an approved, unrevoked "
    "report. For DEF-02, xrf.py rejects ppm above 1,000,000. For DEF-05 part one, database.py sets a 5-second connection "
    "timeout. For DEF-04, the report history table is wrapped in a scroll container.",
    "For retesting, I re-ran each failed test unchanged. FT-11b now shows 0 and 0 - pass. FT-16b now returns 422 with "
    "'concentration above 1,000,000 ppm' - pass. And because a new rule has a new boundary, I wrote RT-07: 999,999.9 and "
    "exactly 1,000,000 are accepted, 1,000,000.1 is rejected - pass. The phone-width check of the sample page now measures "
    "375 pixels instead of 416 - pass. IT-10 now answers in 10.2 seconds - pass. But RT-09, which expects a clear 503 message "
    "during an outage, fails, because I did not deliver part two of DEF-05. And IT-01 and RT-08 still fail, because DEF-03 was deferred.",
    "For regression, I re-ran the whole automated suite - 104 executions - plus the developers' original suite, and I "
    "selected related previously passing tests: all XRF and AI tests for the validation change, the dashboard and publishing "
    "tests for the dashboard change, and the access-control sweep because it is shared by every endpoint. Comparing every "
    "execution of Cycle 1 with Cycle 2, there were zero regressions.",
    "Two honest points. RT-01, the full suite, is recorded as FAIL, because the suite is not fully green - its three failures "
    "are the known open defects, not side effects. And RT-02, repeating the full browser workflow on Build 2, was NOT RUN for "
    "lack of time. The same chain passed at API level twenty times in a row, and the one page I changed was checked in the "
    "browser, so the remaining risk is limited to the screens that did not change.")
box("Show if asked:", "Report Chapter 7 (pp.22-24): Table 18 changes, Table 19 regression and retest results, Table 20 retests; Appendix E Tables 34-35 "
    "(p.38). Git:  git diff 2b54997 2051067 -- backend/app frontend/src")

doc.add_heading("G. Defect management and evidence", 2)
say("I found five real defects. Each one was reproduced at least twice, recorded with its steps, expected and actual result, "
    "evidence, severity, priority and status, and linked to the test that found it. I used two separate scales: severity is "
    "the effect on the user, and priority is how soon it must be fixed. They are not the same thing, and DEF-03 is the best "
    "example: it is major in severity, because impossible data could be stored, but low in priority, because no user can "
    "trigger it today - the API blocks every user path.")
table(["Defect", "What", "Sev. / Prio.", "Status"], [
    ["DEF-01", "Dashboard counted listings whose report was revoked", "Minor / Medium", "Closed"],
    ["DEF-02", "XRF accepted ppm above 1,000,000 (more than 100 %)", "Major / High", "Closed"],
    ["DEF-03", "Database has no CHECK constraints (weight -5 stored)", "Major / Low", "Open - deferred"],
    ["DEF-04", "Sample page 416 px wide on a 375 px phone", "Minor / Medium", "Closed"],
    ["DEF-05", "Database outage: hang, then bare 500", "Major / High", "Open - partly fixed"],
], [1.8, 8.0, 3.0, 3.4], 10)
say("I want to explain my decisions on the two open defects, because I think that is where the real engineering judgement is.",
    "For DEF-03, adding CHECK constraints is a small code change, but every existing database - the demo database and any "
    "pilot data - needs a migration, and rows that already break a rule must be cleaned first. I could not complete and test "
    "that migration safely in the time left. I preferred to leave the defect open and visible rather than ship an untested migration.",
    "For DEF-05, part one - the timeout - is done and retested. Part two - turning database errors into a clear 503 "
    "'temporarily unavailable' message - was not delivered in Build 2. I reopened the defect for part two instead of closing it.",
    "I also recorded three testing incidents that were my own mistakes, not product defects, so the evidence can be trusted. "
    "The first load-test attempt was invalid because I stopped the server mid-run, causing 450 connection errors; I discarded "
    "it and repeated it on Build 2. The first IT-10 retest was invalid because my script did not load the HTTP library. And "
    "PostgreSQL was once stopped by my own console. All three are archived and labelled INVALID in the evidence folder.")
box("Show if asked:", "Report Chapter 8 (pp.24-26): Tables 21-22 scales, Table 23 defect summary, Table 24 status; full reports in Appendix F (pp.38-41) with Figures 11-12 (DEF-04 "
    "before/after) and the testing incidents; Evidence/manual/invalid-run-ST-11-attempt1/WHY-INVALID.txt.")

doc.add_heading("H. Results analysis and conclusion", 2)
say("To conclude with the results. I had 81 planned tests. At the end, 76 passed, 2 failed, 1 is blocked and 2 were not "
    "run. I compute the pass rate as passed divided by passed plus failed, so 76 out of 78, which is 97.4 percent. Blocked "
    "and not-run tests are excluded from the rate and reported separately, because they tell us nothing about whether the "
    "software works - but I do not hide them. Including the nine cases I added, it is 83 out of 87, or 95.4 percent.",
    "But a high pass rate alone does not prove good testing, so let me interpret it. Unit tests found no defects; functional "
    "tests found two, both through cases I added; integration found two, both in error handling between the API and the "
    "database; system testing found one layout problem. All five defects are at the edges of the system - an unbounded "
    "partition, a second query that disagreed with the first, a database that trusted the API, an unhandled outage, a narrow "
    "screen - and not in the main path, which every level confirmed. That is what I would expect when testing my own code: "
    "I had already handled the cases I thought of while writing it, so the defects were in the cases I had not thought of.",
    "The unresolved risks are: DEF-05 and DEF-03 open; usability not validated with a real user; compatibility unknown in "
    "Firefox, Safari and real phones; the AI's accuracy on real ore unknown, although it is advisory only and FT-25 proved it "
    "can never approve a sample; live MQTT not shown end to end; and front-end coverage not measured.",
    "Against my exit criteria: every test has a status, every failure is linked to a defect, there is no critical defect, and "
    "every requirement has an executed test. But one criterion is only partly met, because DEF-05 is major and only partly fixed.",
    "So my recommendation is: conditionally ready. OreConnect can be used for a supervised pilot with a laboratory, where an "
    "operator handles a database outage. It is not ready for production until DEF-05 and DEF-03 are closed, RT-09, IT-01 and "
    "RT-08 pass, and the usability and compatibility tests are run. Thank you, sir. I am ready for your questions.")
box("Show if asked:", "Report Chapter 9 (pp.26-28): Table 25 totals, Table 26 cycles, Table 28 defects, Table 29 traceability, Table 30 exit "
    "criteria; Chapter 10 recommendation (pp.29-30). Run  python tests_stt\\summarise.py  to recompute every total live.")

# ================================================================ PART 2
page_break()
doc.add_heading("PART 2 - What I actually did, and why: technical decisions explained", 1)
para("Use this part to understand the reasoning behind each choice, so you can answer 'why' questions in your own words.", italic=True)

doc.add_heading("2.1 How a test was executed and how expected was compared with actual", 2)
say("Every automated test follows the same pattern. Before the test, the database oreconnect_test is emptied, and fixtures "
    "create one active user per role and, if needed, a sample, results, an AI analysis, a report and a listing - all through "
    "the real API, not by writing to the database. The test then sends the input, and asserts on the result. The expected "
    "result was written in my Testing Plan before execution, from the SRS.",
    "The important detail is how the actual result was recorded. Each test writes what it actually observed - the status "
    "code and the message - into a results JSON file. My report tables were generated from those files, so no actual result "
    "was typed by hand. That is why, for example, the FT-16b row shows the exact text 'Build 1: FAIL - 2,500,000 ppm: HTTP 201 saved'.")
box("Where:", "backend/tests_stt/conftest.py (fixtures and recording), tests_stt/results/cycle1.json and cycle2.json; "
    "Report-source/build_report.py reads them.", "EAF1FB")

doc.add_heading("2.2 Why automation for most tests, and manual testing for some", 2)
say("I automated everything that has a deterministic answer through the API, because an automated test can be repeated "
    "exactly on Build 2 - which is the whole point of regression testing - and it records its actual result itself. I kept "
    "manual testing where human judgement of the screen was needed: the end-to-end workflow ST-01, the client-to-API test "
    "IT-09, the phone layout check, the database outage IT-10, and the accessibility review. The guide recommends both, "
    "provided the procedure and evidence are clear, and each manual test has screenshots or a console log.")

doc.add_heading("2.3 Deviations from my Testing Plan, and why", 2)
table(["Plan said", "What I did", "Why"], [
    ["Postman for API tests (ST-06, ST-10)", "pytest with FastAPI TestClient and a live uvicorn server",
     "Repeatable on Build 2 in one command, and records actual results automatically; Postman runs would have to be exported by hand"],
    ["Selenium for UI tests", "Manual browser testing + Lighthouse + axe-core",
     "UI checks needed human judgement of what was displayed; Lighthouse/axe give an objective accessibility measure"],
    ["Firefox + Android phone (ST-13)", "Chrome, Edge, and 375 px emulation", "Firefox not installed, no phone available - test marked BLOCKED, not PASS"],
    ["Usability with a classmate (ST-09)", "Not run", "No participant available - NOT RUN, listed as a limitation"],
], [4.2, 5.0, 6.8], 9.5)

doc.add_heading("2.4 How I selected the regression tests", 2)
say("I used the regression checklist from my plan, together with the Git diff. The rule is: the full automated suite on "
    "every change, because it is cheap - about three minutes - plus the previously passing tests that exercise the changed "
    "code. The XRF change could affect every validation rule, so I selected UT-01 to UT-10 and FT-20 and FT-25 - 30 "
    "executions. The dashboard change sits next to verification and publishing, so I selected FT-31 to FT-35, IT-07 and "
    "IT-08. And access control is shared by every endpoint, so FT-06, FT-07 and the 210-call sweep ST-06. All passed.")

doc.add_heading("2.5 How I decided severity and priority", 2)
say("Severity comes from the scale in my plan: critical blocks a main workflow, loses data or breaks a security rule; "
    "major means a requirement fails but a workaround exists; minor is cosmetic. DEF-02 is major because an impossible "
    "concentration could flow into the AI, the report and a public listing - but a careful technician can avoid it. DEF-01 "
    "is minor because only a management figure was wrong; buyers never saw wrong data. Priority depends on exposure and "
    "timing. DEF-02 and DEF-05 were high because users can hit them. DEF-03 was low because no user path reaches it.")

doc.add_heading("2.6 Why 10.2 seconds, when the timeout is 5 seconds", 2)
say("The timeout applies to each connection attempt. 'localhost' resolves to two addresses, the IPv6 address ::1 and the "
    "IPv4 address 127.0.0.1, and the driver tries both, so 2 times 5 seconds is about 10 seconds. That is still within the "
    "IT-10 expected result, but I recorded in the report that a single-address, shorter timeout is part of the recommended "
    "fix. RT-10 tested the timeout alone against an unresponsive socket: it gave up after 5.1 seconds.")

doc.add_heading("2.7 Why IT-10 passes but DEF-05 is still open", 2)
say("These are two different expected results. IT-10's expected result, written in the plan before testing, was 'an error "
    "response without a crash or stack trace, and requests succeed again after restart'. Build 2 meets that: an error after "
    "10.2 seconds, no stack trace, immediate recovery. But the defect report for DEF-05 asked for more - a clear, explained "
    "message - and I added RT-09 to test exactly that. RT-09 fails. So the test passes against the plan, and the defect "
    "stays honestly open. I did not change the plan's expected result after seeing the outcome.")

doc.add_heading("2.8 The source code behind each defect fix", 2)
table(["Defect", "File", "Change in Build 2"], [
    ["DEF-01", "backend/app/routers/public.py", "active_listings counts Listing JOIN AnalysisReport WHERE status = Approved AND NOT revoked"],
    ["DEF-02", "backend/app/services/xrf.py", "if unit == 'ppm' and conc > 1,000,000: error 'Row i: concentration above 1,000,000 ppm (100%)'"],
    ["DEF-04", "frontend/src/pages/lab/SampleDetail.jsx", "Report history table wrapped in <div className=\"table-wrap\">"],
    ["DEF-05 (1)", "backend/app/database.py", "connect_args = {\"connect_timeout\": 5} for PostgreSQL"],
    ["DEF-05 (2)", "backend/app/main.py", "NOT done - main.py is unchanged from the baseline (planned 503 handler)"],
    ["DEF-03", "backend/app/models.py", "NOT done - no CHECK constraints (deferred to v1.1 with a migration)"],
], [2.0, 5.3, 8.7], 9.5)

# ================================================================ PART 3
page_break()
doc.add_heading("PART 3 - Questions the lecturer may ask, with answers", 1)
para("Answers are written to be spoken. Keep them short in the room: give the first two sentences, then stop and let the "
     "lecturer ask for more.", italic=True)

doc.add_heading("3.1 The project and its objectives", 2)
qa("What exactly did you test, and which version?",
   "I tested OreConnect version 1.0.0, my own web platform. I tested two builds identified by Git commits: Build 1, "
   "2b54997, which is the application as developed with only the test suite added, and Build 2, 2051067, which adds my "
   "corrections. Using commits means anyone can check out exactly the code I tested.")
qa("Why did you need two builds?",
   "Because you cannot retest or do regression testing without a change to test against. Build 1 is where I found the "
   "defects; Build 2 is where I verified the corrections and checked that nothing else broke. Cycle 1 ran on Build 1, Cycle 2 on Build 2.")
qa("What was your main testing objective?",
   "To establish, with evidence, whether OreConnect meets its 29 sub-requirements and its quality requirements - and in "
   "particular the rules that make a report trustworthy: the AI cannot approve, a rejection needs a comment, only approved "
   "reports can back a listing, and unregistered instruments are refused.")
qa("What did you leave out of scope, and isn't that avoiding hard tests?",
   "I left out features the SRS excludes from version 1, live MQTT on real hardware, and the AI's accuracy on real lab "
   "data. It is not avoidance - I had no XRF instrument, no broker and no labelled real data. Where I could, I used an "
   "alternative: I tested the MQTT handler directly and through HTTP ingest. And I listed each of these as an unresolved risk in the conclusion.")

doc.add_heading("3.2 Methodology", 2)
qa("What is the difference between a testing level and a testing approach?",
   "A level is the size of the thing under test - a unit, a feature, the joins between components, or the whole system. An "
   "approach is how I design the test - white-box from the code's structure, or black-box from the requirements. So they "
   "combine: at unit level I used mostly white-box, and at functional and system level mostly black-box.",
   ("Can you use black-box at unit level?", "Yes, and I did. UT-04 tests the boundaries 0 and 100 percent - that is boundary value "
    "analysis, a black-box technique, applied to a unit. The white-box part was choosing the cases so every decision in the code went both ways."))
qa("Why bottom-up?",
   "Because each level then rests on parts already shown to work. If a unit test passes and an integration test fails, the "
   "problem is in the interface I just added, not deep inside a unit. That made diagnosis faster - for example, when IT-01 "
   "failed I knew immediately it was the database layer, because the API validation had already passed its own tests.")
qa("How did you write expected results without bias, since you wrote the code?",
   "I wrote them from the SRS before execution, never by running the code first and copying what it did. That is exactly "
   "how I found DEF-02: the SRS says data must be valid, and 250 percent expressed as ppm is not valid, even though my code accepted it.")
qa("What were your entry and exit criteria, and were they met?",
   "Entry: a committed build that starts, a reviewed SRS, prepared data and tools - all met before Cycle 1. Exit: every "
   "test has a status, every failure has a defect, no open critical defect, major defects fixed or accepted, every "
   "requirement tested. All were met except one: DEF-05 is major and only partly fixed, so that criterion is only partly met, and I say so in the report.")

doc.add_heading("3.3 Unit and white-box testing", 2)
qa("What is the difference between statement coverage and branch coverage?",
   "Statement coverage asks whether each line ran at least once. Branch coverage asks whether each decision went both ways - "
   "true and false. An 'if' with no 'else' can have 100 percent statement coverage with only the true case tested, but only "
   "50 percent branch coverage. I measured branch coverage, which is stricter.")
qa("Your coverage is 89 percent. Why not 100?",
   "Because some code cannot be reached in a test without artificial mocking, and some I simply did not test. I explained "
   "each gap: the unknown-unit branch and the non-UTF-8 CSV branch are real gaps in my execution; the two defensive branches "
   "are unreachable in normal use; the MQTT start-up code needs a broker; and main.py's start-up hook only runs in the real "
   "server. I'd rather report 89 percent with every gap explained than chase 100 percent with meaningless tests.",
   ("Does 100 percent coverage mean no defects?", "No. DEF-02 is the proof: the % rule was fully covered, but the ppm rule did not "
    "exist, and coverage cannot measure code that was never written. Coverage tells you what you did not test, not that what you tested is correct."))
qa("Show me one decision you tested both ways.",
   "In validate_rows, line 84: 'if unit is percent and concentration is above 100'. UT-04 sends exactly 100 - false outcome, "
   "accepted. UT-03 sends 100.01 - true outcome, error 'concentration above 100%'. Both are in Table 9.")
qa("Why did unit testing find no defects - were the tests too weak?",
   "I don't think so. The units do exactly what they were written to do, and the coverage confirms the tests reached nearly "
   "all of their logic. The defects were either in interactions - like the dashboard query disagreeing with the marketplace "
   "query - or in a rule that was missing. A unit test checks the code that exists; it cannot reveal a rule nobody wrote.")
qa("Why did you choose those particular units?",
   "By risk. XRF validation decides what data enters every report; the classifier produces the suggestion; report numbers "
   "and the PDF are what the public verifies; and security protects everything. A mistake in any of those spreads everywhere.")

doc.add_heading("3.4 Functional and black-box testing", 2)
qa("Explain equivalence partitioning with your own example.",
   "I divide inputs into classes where the system should behave the same way, and test one value per class. For the "
   "concentration, the classes were: valid percent, negative, above 100 percent, not a number - and, which I added later, "
   "valid ppm and ppm above one million. Testing that last class is what found DEF-02.")
qa("Explain boundary value analysis with your own example.",
   "Errors cluster at the edges, so I test just inside and just outside each limit. Weight must be above 0 and at most "
   "100,000 kg: I tested 0 and 100,000.1, which were refused, and 0.001 and 100,000, which were accepted. After the DEF-02 "
   "fix I did the same for the new limit: 999,999.9 and 1,000,000 accepted, 1,000,000.1 refused.")
qa("When did you use a decision table?",
   "When a result depends on a combination of conditions. Publishing a listing depends on whether a report is linked, "
   "approved, revoked, and owned by the same company. FT-33 tested each combination; only an approved, unrevoked, own report allowed publishing.")
qa("Give an example of a negative test.",
   "FT-30: the manager rejects a report with no comment, then with only spaces. Both must be refused, and they were - HTTP "
   "422 'A comment is required when rejecting a report'. Then with a real comment, the rejection works and the technician sees the comment.")
qa("Some inputs are blocked by the browser. How did you test the server rule then?",
   "The browser stops, for example, a weight of 0 before sending it. But a browser can be bypassed, so I tested the API "
   "directly: the functional tests send the request to the API, and FT-13 confirmed the server refuses 0 with HTTP 422 even without the browser check.")
qa("You added tests during execution. Isn't that changing the plan?",
   "It is extending it, and I recorded it openly as nine added cases with their own IDs, counted separately. Good testing "
   "reacts to what you learn. Two of those added tests found real defects the planned ones missed, so I think it was the right call.")

doc.add_heading("3.5 Integration testing", 2)
qa("What is the difference between functional and integration testing in your project?",
   "Functional testing asks whether a feature meets its requirement from the user's view. Integration testing asks whether "
   "two components exchange data correctly and handle each other's errors. For example, FT-21 checks that the AI suggests "
   "cassiterite; IT-04 checks that the AI reads the latest result set from the XRF service and converts ppm to percent on the way.")
qa("Why that integration order?",
   "Each step adds one component on top of parts already tested: data layer first, because everything depends on it; then "
   "XRF into the sample; then XRF into the AI; then the gateway; then reports, QR and PDF; then verification and the "
   "marketplace; then the browser; then the failure case. If a step fails, the newest interface is the suspect.")
qa("How did you test error handling between components?",
   "By injecting failures: a forged token between browser and API in IT-09, an unregistered device in IT-05, a direct "
   "invalid write in IT-01, and stopping the database in IT-10. Two of those exposed defects - DEF-03 and DEF-05.")
qa("How did you prove the QR code is correct, not just present?",
   "In IT-06 I decoded the QR image from the generated PDF with OpenCV and compared the decoded address with the stored "
   "report number. They matched: it decodes to the verify page of that exact number.")

doc.add_heading("3.6 System testing", 2)
qa("What was your most important system test and why?",
   "ST-01, the complete workflow through the browser with all four business roles: sample, results, AI, submission, "
   "approval, listing, search, report, enquiry and public verification. It is the reason the platform exists, and it "
   "passed - same sample code, mineral and report number OCR-2026-EJNMXULU everywhere.")
qa("Your load test ran on the same laptop as the server. Is that valid?",
   "It is valid for what it claims, and I state the limitation. The load generator and the server competed for the same "
   "CPU, which, if anything, makes the results pessimistic. With 20 users, the 95th percentile search was 28 milliseconds "
   "against a limit of 2 seconds, so there is a large margin. But it does not prove behaviour on a production server or with hundreds of users.")
qa("Why is login so much slower than search?",
   "Because passwords are checked with bcrypt, which is deliberately slow to resist brute-force attacks. 410 milliseconds "
   "at the 95th percentile is still well inside the limit, and it is a security feature, not a defect.")
qa("ST-13 found a defect and you fixed it. Why is it still BLOCKED and not PASS?",
   "Because the test required Chrome, Edge, Firefox and a real Android phone. I could only run Chrome, Edge and phone-width "
   "emulation. Marking it PASS would claim compatibility I did not verify. The DEF-04 retest itself passed.")
qa("Why didn't you just do the usability test yourself?",
   "Because I designed the screens, so I know where everything is. A usability test measures whether a first-time user can "
   "do the tasks. My own opinion would not be a usability result, so I reported it as NOT RUN.")

doc.add_heading("3.7 Regression and retesting", 2)
qa("What is the difference between retesting and regression testing?",
   "Retesting repeats the test that failed, to confirm the fix works - for example FT-16b on Build 2. Regression re-runs "
   "tests that already passed, to check the fix did not break anything else - for example all the XRF validation tests after I changed xrf.py.")
qa("How do you know there were no regressions?",
   "I compared every execution in Cycle 1 with Cycle 2. No test that passed on Build 1 failed on Build 2. The original "
   "developer suite also passed on Build 2.")
qa("RT-01 shows FAIL. Doesn't that mean your fixes broke something?",
   "No. RT-01 is the full suite, and its three failures are IT-01, RT-08 and RT-09 - the tests for the two defects I did not "
   "fully fix. None of them passed on Build 1 either. I recorded RT-01 as FAIL because the suite is genuinely not green, "
   "and calling it PASS would hide the open defects.")
qa("Why did you write new tests RT-07 to RT-10 instead of only re-running old ones?",
   "Because a correction can introduce a new boundary or a new behaviour. The DEF-02 fix created a new limit at one million "
   "ppm, so RT-07 tests its edges. RT-08 and RT-09 describe what 'fixed' means for the two open defects, so they will turn "
   "green the day the fixes land. RT-10 checks the timeout on its own.")
qa("Why wasn't RT-02 run?",
   "Time. It is the full manual browser workflow on Build 2. The same chain passed at API level twenty times, and the only "
   "page I changed was checked in the browser, so the remaining risk is in the browser screens that did not change. I marked it NOT RUN rather than assume it would pass.")

doc.add_heading("3.8 Defects", 2)
qa("What is the difference between severity and priority?",
   "Severity is how bad the effect is for the user; priority is how soon it should be fixed. DEF-03 is major severity - "
   "impossible values can be stored - but low priority, because no user can reach it through the application today.")
qa("Walk me through one defect from discovery to closure.",
   "DEF-02. While designing partitions for concentration I realised ppm had no upper limit. I added FT-16b: 2,500,000 ppm. "
   "On Build 1 it returned 201 and was saved. I recorded the steps, expected and actual result, and classified it major, "
   "high. The cause was that validate_rows only checked the upper limit for percent. I added a three-line rule in Build 2. "
   "I re-ran FT-16b - now 422 with 'concentration above 1,000,000 ppm' - added RT-07 for the new boundary, ran the 30 XRF and "
   "AI regression executions, all passed. Then I closed it.")
qa("Why didn't you fix DEF-03? It sounds easy.",
   "The code is easy; the safe deployment is not. Existing databases need a migration, and existing rows that break a rule "
   "must be cleaned first. I couldn't build and test that migration in time, and the priority is low because the API blocks "
   "every user path. Shipping an untested migration could damage data, which is worse than the defect. So I deferred it to "
   "v1.1, kept IT-01 and RT-08 failing as reminders, and disclosed it.")
qa("Is an open defect a sign of poor testing?",
   "No - finding it is a sign the testing worked. The guide itself says an unresolved defect does not mean poor testing, "
   "as long as it is identified, documented, prioritised and its impact explained. Both open defects are fully documented with their impact.")
qa("Were any of your 'defects' actually your own testing mistakes?",
   "Yes, three incidents, and I separated them from product defects: the first load run was invalid because I stopped the "
   "server; the first IT-10 retest script didn't load its HTTP library; and PostgreSQL was once stopped by my console. They "
   "are archived and labelled INVALID, and the tests were repeated properly.")

doc.add_heading("3.9 Results and pass rate", 2)
qa("How did you compute 97.4 percent?",
   "Passed divided by passed plus failed, over the 81 planned tests: 76 out of 78. The blocked test and the two not-run "
   "tests are excluded from the rate because they don't tell us whether the software works, but they are reported next to it.")
qa("Isn't excluding blocked and not-run tests a way to inflate the rate?",
   "It would be if I hid them. I don't - the table shows 76 pass, 2 fail, 1 blocked, 2 not run on the same line. If you count "
   "them as failures, it's 76 out of 81, 93.8 percent. Either way, the conclusion is the same: conditionally ready.")
qa("Your pass rate is high. Does that mean the software is good?",
   "Not by itself. A high pass rate can come from easy tests. What gives me more confidence is that the tests found five "
   "real defects, coverage is highest in the riskiest code, and access control held for all 210 role-endpoint combinations. "
   "And I'm still not recommending production, because of the open issues.")
qa("Why 'conditionally ready' and not 'ready'?",
   "Because one exit criterion isn't fully met - DEF-05 is major and only partly fixed - and usability and compatibility "
   "weren't fully verified. It's fine for a supervised pilot where an operator handles outages, not for unsupervised production use.")

doc.add_heading("3.10 Hard follow-up questions", 2)
qa("If I stop the database right now in a demo, what will the user see?",
   "On Build 2, after about ten seconds, a red box 'Internal Server Error'. When I start the database again, the next request "
   "works with no data lost. That message is exactly why DEF-05 is still open.")
qa("Your AI was trained on synthetic data. How can you say it works?",
   "I don't claim it is accurate on real ore - I state that as a limitation. What I tested is that it behaves correctly: it "
   "suggests the expected mineral for each reference composition, confidence is always between 0 and 100, the label "
   "'AI-assisted' appears everywhere, the safety flags fire at the right limits, and above all it can never approve a sample - FT-25 proved that.")
qa("How do I know your actual results weren't edited?",
   "The tests write their actual results to JSON files automatically, and the report tables are generated from those files. "
   "You can run the suite yourself - about three minutes - and summarise.py recomputes every total. The JUnit logs and "
   "coverage HTML for both cycles are in the Evidence folder.")
qa("Your plan said Postman and Selenium. Why didn't you use them?",
   "I replaced Postman with pytest API tests because they're repeatable in one command on each build and record their own "
   "results, which is essential for regression. I replaced Selenium with manual browser testing plus Lighthouse and axe-core, "
   "because the UI checks needed human judgement. The deviation is recorded in section 2.3 of the report.")
qa("If you had one more week, what would you do first?",
   "First, complete DEF-05 with a 503 handler and a single-address timeout, and make RT-09 pass, because users can hit it. "
   "Second, write and test the migration for DEF-03. Third, run the usability test with three first-time users and the "
   "compatibility test in Firefox and on a real phone. Then add the two missing unit cases and repeat RT-02 in the browser.")
qa("Which technique was the most useful in your project?",
   "Equivalence partitioning, applied carefully to both sides of each input. It found DEF-02, the most serious defect I "
   "fixed. And the integration error injection found the two defects I couldn't fully fix, which tells me the error paths "
   "are the weakest part of my system.")

# ================================================================ PART 4
page_break()
doc.add_heading("PART 4 - Concepts and results you must understand", 1)
doc.add_heading("4.1 Core concepts, each with my project example", 2)
table(["Concept", "Meaning", "My example"], [
    ["Testing level", "Size of what is tested: unit, functional, integration, system", "14 UT, 36 FT, 10 IT, 15 ST"],
    ["Testing approach", "How tests are designed: white-box or black-box", "White-box on validate_rows; black-box from the SRS"],
    ["White-box", "Tests designed from the code's internal structure", "Table 9: each decision in xrf.py true and false"],
    ["Black-box", "Tests designed from requirements, code unseen", "FT-01..FT-36 from FR-1.1..FR-7.5"],
    ["Statement coverage", "Each line executed at least once", "Part of the 89.0 % figure"],
    ["Branch coverage", "Each decision taken both ways", "189 of 242 branches; xrf 97.4 %"],
    ["Equivalence partitioning", "One test per class of equivalent inputs", "% vs ppm partitions -> DEF-02"],
    ["Boundary value analysis", "Test just inside / outside each limit", "Weight 0 / 0.001 / 100,000 / 100,000.1"],
    ["Decision table", "Test each combination of conditions", "FT-33 publishing rules"],
    ["State transition", "Test valid and invalid moves between states", "FT-15 Received -> Analysed -> Under Review"],
    ["Use case testing", "Test a full user story end to end", "ST-01 main workflow"],
    ["Error guessing (EG)", "Tests from experience of likely mistakes", "Forged token FT-07; SQL text FT-32"],
    ["Retesting", "Repeat the failed test after a fix", "FT-16b on Build 2"],
    ["Regression", "Repeat passing tests to catch side effects", "RT-01..RT-06; 0 regressions"],
    ["Severity", "Effect on the user", "DEF-03 Major"],
    ["Priority", "Urgency of the fix", "DEF-03 Low"],
    ["BLOCKED", "Could not run because something needed was missing", "ST-13: no Firefox / phone"],
    ["NOT RUN", "Not executed (time, resources)", "ST-09, RT-02"],
], [3.6, 6.0, 6.4], 9.5)

doc.add_heading("4.2 Results by level", 2)
table(["Level", "Planned", "Pass", "Fail", "Blocked", "Not run", "Pass rate"], [
    ["Unit", "14", "14", "0", "0", "0", "100 %"], ["Functional", "36", "36", "0", "0", "0", "100 %"],
    ["Integration", "10", "9", "1 (IT-01)", "0", "0", "90.0 %"], ["System", "15", "13", "0", "1 (ST-13)", "1 (ST-09)", "100 %"],
    ["Regression", "6", "4", "1 (RT-01)", "0", "1 (RT-02)", "80.0 %"], ["Total planned", "81", "76", "2", "1", "2", "97.4 %"],
    ["Added cases", "9", "7", "2 (RT-08, RT-09)", "0", "0", "77.8 %"], ["All", "90", "83", "4", "1", "2", "95.4 %"],
], [3.0, 1.8, 1.4, 3.2, 2.1, 2.1, 2.4], 9.5)
para("Note: the system pass rate is 100 % because the formula excludes the blocked and not-run tests - 13 of 13 executed passed.", italic=True, size=10)

doc.add_heading("4.3 Where defects were found", 2)
table(["Level", "Defects found", "Insight"], [
    ["Unit", "none", "Units correct; a missing rule cannot be found by a unit test"],
    ["Functional", "DEF-01, DEF-02", "Both by cases added during execution"],
    ["Integration", "DEF-03, DEF-05", "Both in error handling between API and database"],
    ["System", "DEF-04", "Layout at phone width"],
], [3.0, 3.5, 9.5], 10)

doc.add_heading("4.4 Numbers you may be asked for", 2)
bullets(["AI on the ST-01 sample (Sn 71.5 / Fe 2.1 / Si 4 %): **Cassiterite (tin ore) 81.3 %**; ST-01 report **OCR-2026-EJNMXULU**.",
         "ST-10: p95 login **0.317 s**, sample list **0.043 s**, search **0.028 s** (limit 1 s; 5,000 samples, 1,000 listings).",
         "ST-11: **2,953** requests, **0** failures, p95 search **28 ms**, open listing **24 ms**, login **410 ms**, 9.9 req/s (limit 2 s).",
         "ST-06: **210** calls = 35 endpoints x 6 identities (5 roles + no token), **0** mismatches.",
         "ST-14: Lighthouse **100** (login, signup, verify); axe-core **0** violations on 4 signed-in pages.",
         "DEF-04: page **416 px** wide on Build 1, **375 px** on Build 2.",
         "DEF-05: Build 1 no answer in **20 s**; Build 2 error after **10.2 s** (2 x 5 s timeout, IPv6 + IPv4); RT-10 gave up after **5.1 s**.",
         "Build 2 change: **4 files, +14 / -2 lines**. Original developer suite: passed on Build 2.",
         "Coverage Build 1 **88.9 %**, Build 2 **89.0 %** (the new ppm branch is covered)."])

doc.add_heading("4.5 What the results show about the software", 2)
say("The main paths are solid: every requirement has a passing test, the trust rules held in every case, access control was "
    "perfect across 210 combinations, and performance had a large margin. The weak area is error handling at the edges - "
    "what happens when data comes from outside the API, or when the database fails. That is exactly where the two open defects are.")

# ================================================================ PART 5
page_break()
doc.add_heading("PART 5 - Final defence preparation checklist", 1)
doc.add_heading("The day before", 2)
bullets(["Rehearse Part 1 aloud twice, with a timer (target 12-15 minutes). Then once more using only the section headings A-H.",
         "Say the ten facts (page 4) from memory: version, builds, 81 tests, 76/2/1/2, 97.4 %, 89 %, 5 defects, 0 regressions, recommendation.",
         "Practise the four 'why' answers: why bottom-up; why IT-10 passes but DEF-05 is open; why DEF-03 was deferred; why ST-13 is BLOCKED.",
         "Practise explaining one defect end to end (DEF-02) in under a minute.",
         "Re-read the open-defect and limitation list so you never sound surprised by it."], "List Number")
doc.add_heading("Laptop ready to demonstrate", 2)
bullets(["Open _26939.pdf and the Assessment Walkthrough (it maps every assessment area to a page).",
         "Open Evidence/cycle2-build2/coverage-html/index.html in the browser (coverage by file).",
         "Terminal in OreConnect-v1.0:  git log --oneline  and  git diff --stat 2b54997 2051067 -- backend/app frontend/src",
         "Optional live run (3 min): in backend,  .venv\\Scripts\\python -m pytest tests_stt -q -o pythonpath=\". tests_stt\"  - expect 3 failed, 101 passed.",
         "Optional live app: start PostgreSQL, the API and the web client (Step-by-Step Testing Guide, Part 0) and keep one sample ready.",
         "Prepared demos: XRF row Xq / -3 (two errors at once); Ta 2,500,000 ppm (DEF-02 rejected); verify OCR-2026-AAAAAAAA (Not Found).",
         "Never show the .env file or type a password while the screen is visible."])
doc.add_heading("In the room", 2)
bullets(["Answer first, then explain: one or two sentences, then stop and let the lecturer go deeper.",
         "Use project examples, not definitions alone: 'for example, in FT-16b...'.",
         "Say 'I' and 'I found', and give exact IDs (FT-16b, DEF-02, RT-07) - it shows the work is yours.",
         "If you don't know: 'I didn't test that; it would be a good additional case - for example...'. Never invent a result.",
         "Own the failures calmly: open defects and blocked tests are documented findings, not embarrassments.",
         "Close every answer that touches quality with the recommendation: conditionally ready, pilot yes, production not yet."])
doc.add_heading("Self-check: can you answer these without looking?", 2)
table(["Question", "Answer"], [
    ["Build 1 and Build 2 commits?", "2b54997 and 2051067"], ["Planned / added tests?", "81 / 9"],
    ["Final status of planned tests?", "76 PASS, 2 FAIL, 1 BLOCKED, 2 NOT RUN"], ["Pass rate and formula?", "97.4 % = 76 / (76 + 2)"],
    ["Overall branch coverage?", "89.0 % (Build 2)"], ["Defects closed / open?", "3 closed (01, 02, 04) / 2 open (03 deferred, 05 partly fixed)"],
    ["Which tests still fail?", "IT-01, RT-08 (DEF-03); RT-09 (DEF-05); RT-01 (suite not green)"],
    ["Regressions found?", "0"], ["Recommendation?", "Conditionally ready - supervised pilot only"],
], [7.0, 9.0], 10)

for s_ in doc.sections:
    fp = s_.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    runs(fp, "OreConnect - Oral defence script - 26939", 9)
out = OUT / "OreConnect_Oral_Defence_Script.docx"
doc.save(out); print("saved", out)