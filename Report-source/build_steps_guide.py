"""Builds OreConnect_Step_by_Step_Testing_Guide.docx: how to perform each test by hand (open, click, type),
what result appears, and why. Code line numbers are looked up in the source so they stay correct."""
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "OreConnect-v1.0"
EV = ROOT / "Evidence"


def L(rel, pattern):
    """'file:line' of the first line matching pattern (path relative to OreConnect-v1.0)."""
    for n, line in enumerate((APP / rel).read_text(encoding="utf-8").splitlines(), 1):
        if re.search(pattern, line):
            return f"{rel.split('/')[-1]} line {n}"
    raise SystemExit(f"pattern not found: {rel} {pattern}")


B = "backend/app/"
REF = {
    "login": L(B + "routers/auth.py", "Incorrect email or password"),
    "pending": L(B + "routers/auth.py", "waiting for Administrator approval"),
    "suspended": L(B + "routers/auth.py", "has been suspended"),
    "role": L(B + "security.py", "not allowed to use this feature"),
    "guard": L("frontend/src/App.jsx", "Your role cannot use this page"),
    "weight": L(B + "schemas.py", r"weight_kg: float = Field"),
    "future": L(B + "schemas.py", "cannot be in the future"),
    "known": L(B + "services/xrf.py", "is not a known element"),
    "neg": L(B + "services/xrf.py", "must not be negative"),
    "pct": L(B + "services/xrf.py", r"concentration above 100%\"\)"),
    "ppm": L(B + "services/xrf.py", "above 1,000,000 ppm"),
    "dup": L(B + "services/xrf.py", "appears more than once"),
    "ext": L(B + "services/xrf.py", "Only .csv and .xlsx"),
    "radio": L(B + "ai/classifier.py", r'"RADIOACTIVE"'),
    "toxic": L(B + "ai/classifier.py", r'"TOXIC_ELEMENT"'),
    "predict": L(B + "ai/classifier.py", "def predict"),
    "comment_ui": L("frontend/src/pages/lab/ReportPage.jsx", "Write a comment telling"),
    "comment_api": L(B + "routers/lab.py", "A comment is required when rejecting"),
    "submit_ai": L(B + "routers/lab.py", "Run AI analysis on the latest XRF results"),
    "publish": L(B + "routers/market.py", "Link an approved analysis report before publishing"),
    "dashboard": L(B + "routers/public.py", "active_listings="),
    "device": L(B + "iot/gateway.py", "Device is not registered or credentials are invalid"),
    "timeout": L(B + "database.py", "connect_timeout"),
    "tablewrap": L("frontend/src/pages/lab/SampleDetail.jsx", "DEF-04"),
}

doc = Document()
st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(5); st.paragraph_format.line_spacing = 1.12
for name, size in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 12)):
    hs = doc.styles[name]; hs.font.name = "Times New Roman"; hs.font.size = Pt(size); hs.font.bold = True
    hs.font.color.rgb = RGBColor(0, 0, 0)
    rf = hs.element.rPr.rFonts
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(a), None)
    rf.set(qn("w:ascii"), "Times New Roman"); rf.set(qn("w:hAnsi"), "Times New Roman")
sec = doc.sections[0]; sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2.2))


def runs(p, text, size=None, italic=False):
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            r = p.add_run(part); r.bold = i % 2 == 1; r.italic = italic
            if size:
                r.font.size = Pt(size)


def para(text="", size=None, center=False, italic=False, after=None):
    p = doc.add_paragraph(); runs(p, text, size, italic)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def shade_par(p, fill):
    e = OxmlElement("w:shd"); e.set(qn("w:val"), "clear"); e.set(qn("w:fill"), fill); p._p.get_or_add_pPr().append(e)


def shade(cell, fill):
    pr = cell._tc.get_or_add_tcPr(); e = OxmlElement("w:shd"); e.set(qn("w:val"), "clear"); e.set(qn("w:fill"), fill); pr.append(e)


def box(label, text, fill):
    t = doc.add_table(rows=1, cols=1); t.style = "Table Grid"
    c = t.rows[0].cells[0]; shade(c, fill); c.text = ""
    p = c.paragraphs[0]; r = p.add_run(label + "  "); r.bold = True
    runs(p, text)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def table(header, rows, widths, size=10):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(size); shade(c, "D9E2F3")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; runs(cells[i].paragraphs[0], str(v), size)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def code(text):
    for line in text.strip("\n").split("\n"):
        p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0); p.paragraph_format.left_indent = Cm(0.4)
        r = p.add_run(line or " "); r.font.name = "Consolas"; r.font.size = Pt(9)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas"); shade_par(p, "F2F2F2")
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def test(tid, title, info, steps, expect, why, build_note=None):
    doc.add_heading(f"{tid} - {title}", 3)
    p = doc.add_paragraph(); runs(p, info, 10, italic=True); p.paragraph_format.space_after = Pt(3)
    for i, s in enumerate(steps, 1):
        lines = s.split("\n")
        q = doc.add_paragraph(); runs(q, f"{i}.\t" + lines[0]); q.paragraph_format.space_after = Pt(1)
        q.paragraph_format.left_indent = Cm(0.8); q.paragraph_format.first_line_indent = Cm(-0.6)
        q.paragraph_format.tab_stops.add_tab_stop(Cm(0.8))
        if len(lines) > 1:
            code("\n".join(lines[1:]))
    box("You should see:", expect, "E2F0D9")
    box("Why:", why, "FFF8E1")
    if build_note:
        box("Build 1 vs Build 2:", build_note, "FDE9E7")


# =================================================================== COVER
para("SENG 8325 SOFTWARE TESTING TECHNIQUES", size=13, center=True, after=2).runs[0].bold = True
p = para("OreConnect - Step-by-Step Testing Guide", size=22, center=True, after=4); p.runs[0].bold = True
para("How to perform each test by hand: what to open, what to click, what to type, what appears - and why", size=13, center=True, after=14)
para("SHEDRICKBUCAGU ELISA - 26939 - AUCA 2026/2027 - Lecturer: Mr. Adonai", center=True, after=2)
para("Companion to the Final Software Testing Report (_26939.pdf). Test IDs (FT-xx, ST-xx, DEF-xx) are the same as in the report.", center=True, italic=True, after=14)

doc.add_heading("How to read this guide", 1)
para("Every test has the same four parts:")
for t in ["**Steps** - exactly what to open, click and type. Text in **bold** is a button, menu or field label as it appears on the screen.",
          "**You should see** (green box) - the result that proves the test passed.",
          "**Why** (yellow box) - the reason the system behaves this way: the rule in the requirements and the line of code that enforces it, so you can open the file and see it.",
          "**Build 1 vs Build 2** (red box, only for defects) - what happened on the original build and what happens after my corrections. Some defects are still open, so on Build 2 the test still fails; that is expected and is explained."]:
    q = doc.add_paragraph(style="List Bullet"); runs(q, t)
para("The tests are in the same order as a real user would meet the features, so doing them from top to bottom also "
     "builds the data that later tests need (a sample, results, a report, a listing).")

# =================================================================== PART 0
doc.add_heading("Part 0 - Getting ready (do this once)", 1)
doc.add_heading("0.1 Start the database, the API and the website", 2)
para("1. Open **PowerShell** and start PostgreSQL (installed in D:\\PostgreSQL):")
code(r'powershell -ExecutionPolicy Bypass -File "E:\STT ass\scripts\start-db.ps1"')
para("2. Make sure **OreConnect-v1.0\\backend\\.env** exists (copy **.env.example**, fill in the database password, a "
     "SECRET_KEY, BOOTSTRAP_ADMIN_PASSWORD and DEMO_PASSWORD). Then create the demo accounts and start the API:")
code(r'''cd "C:\Users\PAVILION\Desktop\FINAL EXAM\SOFTTECH\OreConnect-v1.0\backend"
.venv\Scripts\python -m app.seed
.venv\Scripts\python -m uvicorn app.main:app --port 8000''')
para("Leave that window open. You should see **Uvicorn running on http://127.0.0.1:8000**.")
para("3. Open a **second** PowerShell window and start the website:")
code(r'''cd "C:\Users\PAVILION\Desktop\FINAL EXAM\SOFTTECH\OreConnect-v1.0\frontend"
npm install        # first time only
npm run dev''')
para("4. Open **Google Chrome** and go to **http://localhost:5173**. The **Log in** page appears.")
box("Why two servers?", "OreConnect has two parts: the API (Python/FastAPI, port 8000) holds the rules and talks to the "
    "database; the website (React, port 5173) is only the screens. Every rule in this guide is checked by the API, even "
    "if the website also checks it. That is why some tests are repeated through the API documentation page (0.3).", "EAF1FB")
doc.add_heading("0.2 Accounts", 2)
table(["Role", "Email", "Password", "Lands on"], [
    ["Administrator", "admin@oreconnect.example.com", "BOOTSTRAP_ADMIN_PASSWORD in .env", "Platform overview"],
    ["Lab Technician", "tech@oreconnect.example.com (Aline Uwase)", "DEMO_PASSWORD in .env", "Samples"],
    ["Lab Manager", "manager@oreconnect.example.com (Jean Habimana)", "DEMO_PASSWORD in .env", "Review queue"],
    ["Mining Company", "company@oreconnect.example.com (Eric Mugisha)", "DEMO_PASSWORD in .env", "My reports"],
    ["Buyer", "buyer@oreconnect.example.com (Grace Mensah)", "DEMO_PASSWORD in .env", "Marketplace"],
], [3.0, 6.4, 4.4, 2.8], size=9.5)
para("Tip: to switch user click **Log out** (top right). To be logged in as two people at once, use a normal Chrome "
     "window for one and an **Incognito** window (Ctrl+Shift+N) for the other.")
doc.add_heading("0.3 Two helpers you will use", 2)
for t in ["**API documentation page - http://localhost:8000/docs.** Lists every API endpoint. Click an endpoint, then "
          "**Try it out**, fill in the body and click **Execute**: you see the exact status code and message. To act as a "
          "user, first run **POST /api/auth/login**, copy the access_token, click **Authorize** (top right) and paste it. "
          "Use this when the website stops you from sending a wrong value (for example weight 0) and you want to prove the "
          "server rejects it too.",
          "**Chrome DevTools (F12).** The **Network** tab shows each request and its status (200 = OK, 401 = not logged in, "
          "403 = not allowed, 409 = wrong moment, 422 = invalid data). The **device toolbar** (Ctrl+Shift+M) shows the page "
          "at phone width."]:
    q = doc.add_paragraph(style="List Bullet"); runs(q, t)

# =================================================================== PART A
doc.add_heading("Part A - Logging in and accounts (FR-1)", 1)
test("FT-01", "Log in with a correct email and password", "Requirement FR-1.1 - technique: equivalence partitioning (valid class) - account: Lab Technician",
     ["Go to **http://localhost:5173**.", "In **Email** type **tech@oreconnect.example.com**.",
      "In **Password** type the DEMO_PASSWORD.", "Click **Log in**."],
     "The **Samples** page opens. Top right shows **Aline Uwase** and **Lab Technician**. The menu shows only **Samples**, **Reports** and **Verify a report**.",
     "The API checks the email and the hashed password, then returns a signed token that the browser keeps for this tab. "
     "Each role has its own home page and menu (App.jsx, NAV and HOME), so a technician never sees admin or marketplace menus.")
test("FT-02", "Log in with a wrong password", "FR-1.1 - EP (invalid class) - no account needed",
     ["Click **Log out**.", "Email: **tech@oreconnect.example.com**; Password: **wrongpass1**.", "Click **Log in**."],
     "A red box: **Incorrect email or password**. You stay on the Log in page.",
     f"The password does not match the stored hash, so the API answers 401 ({REF['login']}). The same message is used "
     "for an unknown email on purpose: it does not tell an attacker which emails exist.")
test("FT-03 / FT-08", "Request an account, try to log in, then approve it", "FR-1.1, FR-1.4 - state transition Pending -> Active - accounts: new user + Administrator",
     ["On the Log in page click **Request access**.",
      "Full name **Test Buyer**; Email **testbuyer@example.com**; Password **TestBuyer123**; I am a **Buyer**; Organisation **AUCA**. Click **Send request**.",
      "Go back to **Log in** and log in as testbuyer@example.com / TestBuyer123.",
      "Now log in as the **Administrator**, click **Users**, then the **Pending** filter.",
      "On the Test Buyer row click **Approve**.",
      "Log out and log in again as testbuyer@example.com / TestBuyer123."],
     "Step 3: red box **Your account is waiting for Administrator approval**. Step 5: green message **Test Buyer: approved** and the status becomes **Active**. Step 6: the **Marketplace** opens.",
     f"New accounts are created with status Pending, and login refuses Pending accounts ({REF['pending']}). Only an "
     "Administrator can change the status. The role list on the sign-up form has no Administrator option, so nobody can "
     "make themselves an administrator.")
test("FT-09", "Suspend an account", "FR-1.4 - account: Administrator",
     ["As Administrator open **Users**.", "On the **Test Buyer** row click **Suspend**.", "Log out and try to log in as testbuyer@example.com."],
     "Status changes to **Suspended**; the login shows **Your account has been suspended**. (Click **Reactivate** to undo.)",
     f"Login checks the status before issuing a token ({REF['suspended']}). Tokens already issued also stop working, "
     "because every request re-reads the user and refuses suspended accounts.")
test("FT-06 / FT-07", "A role cannot use another role's pages", "FR-1.3 - account: Buyer",
     ["Log in as **buyer@oreconnect.example.com**.", "In the address bar type **http://localhost:5173/samples** and press Enter.",
      "Open **http://localhost:8000/docs**, log in as the buyer there (**POST /api/auth/login**, then **Authorize**), and execute **GET /api/samples**."],
     "Step 2: red box **Your role cannot use this page.** Step 3: response code **403** with **Your role is not allowed to use this feature**.",
     f"There are two locks. The website hides pages a role may not use ({REF['guard']}), but a website can be bypassed, so "
     f"the API checks the role again on every request ({REF['role']}). Test ST-06 repeats this for all 35 endpoints and all "
     "roles (210 combinations) automatically.")

# =================================================================== PART B
doc.add_heading("Part B - Registering a sample (FR-2)", 1)
test("FT-12", "Register a valid sample", "FR-2.1, FR-2.2 - EP (valid) - account: Lab Technician",
     ["Log in as the technician. On **Samples** click **Register sample**.",
      "Client account: **Rutsiro Tin Mining Ltd** (fills Client name). Source location **Rutsiro pit 3, Western Province**. Date received: today. Weight (kg) **2.5**. Sample type **Ore concentrate**.",
      "Click **Register and assign ID**."],
     "The sample page opens with a new ID such as **OC-2026-000003** and the status **Received**. The progress steps show Received highlighted.",
     "The API validates every field, then gives the next number in the format OC-year-six digits. The ID is generated by "
     "the server, never typed, so two samples can never share an ID (FR-2.2, test FT-14).")
test("FT-13", "Weight boundary values: 0 and 100,000.1 kg", "FR-2.1 - boundary value analysis - account: Lab Technician",
     ["Click **Register sample** again and fill the form as in FT-12, but Weight **0**. Click **Register and assign ID**.",
      "Change Weight to **0.001** and submit. (Then register another with **100000**.)",
      "Prove the server rule too: in **http://localhost:8000/docs** (logged in as the technician) open **POST /api/samples**, "
      "**Try it out**, and send weight_kg **0** and then **100000.1**."],
     "Step 1: Chrome shows a bubble **Value must be greater than or equal to 0.001** and nothing is sent. Step 2: both samples are created. "
     "Step 3: code **422** with a message such as **Input should be greater than 0** / **less than or equal to 100000**.",
     f"Boundary value analysis tests just inside and just outside each limit. The rule is weight > 0 and <= 100,000 kg "
     f"({REF['weight']}). The website blocks 0 with min=\"0.001\", but only the API decides, which is why step 3 is needed. "
     "FT-13b recorded 0.001 and 100,000 as accepted.")
test("FT-12 (negative)", "Date received in the future", "FR-2.1 - EP (invalid) - account: Lab Technician",
     ["In /docs, **POST /api/samples** with date_received set to tomorrow (for example 2026-12-31)."],
     "Code **422** with **Date received cannot be in the future**.",
     f"A sample cannot arrive at the laboratory tomorrow ({REF['future']}). The website's date picker already blocks future dates (max=today).")

# =================================================================== PART C
doc.add_heading("Part C - XRF results (FR-3)", 1)
para("Open the sample you registered in FT-12. The card **Enter results manually** has three empty rows: **Element**, "
     "**Concentration**, **Unit** (% or ppm). Use **Add row** for more rows and **Save results** to send.")
test("FT-16", "Enter valid results", "FR-3.1, FR-3.3 - EP (valid) - account: Lab Technician",
     ["Row 1: **Sn**, **71.5**, **%**. Row 2: **Fe**, **2.1**, **%**. Row 3: **Si**, **4**, **%**.", "Click **Save results**."],
     "Green message **XRF results saved.** The **XRF results** card lists Sn 71.5, Fe 2.1, Si 4 (source Manual) and the status changes to **Analysed**.",
     "All three rows pass every rule, so the result set is saved, linked to this one sample (FR-3.3) and the status moves "
     "Received -> Analysed, which unlocks the AI analysis.")
test("FT-20", "Unknown element and negative value (several errors at once)", "FR-3.4 - EP (invalid) - account: Lab Technician",
     ["Use a sample in status Received or Analysed. Row 1: **Xq**, **5**, **%**. Row 2: **Fe**, **-3**, **%**.", "Click **Save results**."],
     "A red box **XRF data is not valid** listing **Row 1: 'Xq' is not a known element** and **Row 2: concentration must not be negative**. Nothing is saved.",
     f"Each row is checked against a list of real element symbols ({REF['known']}) and concentrations must be >= 0 "
     f"({REF['neg']}). All problems are collected and shown together, so the technician fixes everything in one go, and "
     "if any row is wrong no row is saved (all-or-nothing). Test IT-09 recorded this exact screen (EV-IT-09-1).")
test("UT-03 / UT-04", "The 100 % boundary", "FR-3.4 - BVA - account: Lab Technician",
     ["Enter one row **Sn**, **100**, **%** and save.", "Then one row **Sn**, **100.01**, **%** and save."],
     "100 is accepted. 100.01 gives **Row 1: concentration above 100%**.",
     f"A percentage cannot exceed 100 ({REF['pct']}). 100 itself is valid (pure element), so the boundary is 'greater than 100', not 'greater than or equal'.")
test("FT-16b / DEF-02", "A ppm value above 1,000,000 (more than 100 %)", "FR-3.4 - EP: the ppm partition - account: Lab Technician",
     ["Enter one row **Ta**, **2500000**, **ppm**.", "Click **Save results**."],
     "On **Build 2**: red box **Row 1: concentration above 1,000,000 ppm (100%)** and nothing is saved.",
     f"ppm means parts per million: 1,000,000 ppm = 100 %. 2,500,000 ppm would be 250 % - impossible, exactly like 250 %. "
     f"The rule added in Build 2 is at {REF['ppm']}. Boundaries tested in RT-07: 999,999.9 and 1,000,000 accepted, 1,000,000.1 rejected.",
     "On Build 1 the value was **saved** (HTTP 201) because only the % unit had an upper limit - this was defect DEF-02. Fixed in Build 2, retest PASS, defect closed.")
test("UT-05", "The same element twice", "FR-3.4 - EP (unusual) - account: Lab Technician",
     ["Row 1: **Sn**, **70**, **%**. Row 2: **sn**, **1**, **%** (lower case on purpose).", "Click **Save results**."],
     "**Row 2: element Sn appears more than once**.",
     f"Symbols are normalised (sn -> Sn) before checking, so a lower-case duplicate is still caught ({REF['dup']}). Two values for one element in one measurement would make the report ambiguous.")
test("FT-17", "Import results from a CSV file", "FR-3.2 - EP (valid file) - account: Lab Technician",
     ["Register a new sample (as FT-12). In **Import from file** click **Download template** and save it.",
      "Open the CSV in Notepad. It has the header **element,concentration,unit**. Make it:\nelement,concentration,unit\nSn,68.2,%\nFe,3.4,%\nTa,1200,ppm",
      "Save. Click **Choose file**, pick the CSV, then click **Import**."],
     "Green message **Imported <file name>.** The XRF card shows the three rows with source **File** and the file name. Status **Analysed**.",
     "The file is read row by row and then goes through exactly the same rules as manual entry (one validation function "
     "for all input paths), so a file cannot sneak in data the form would refuse.")
test("FT-18", "Import a wrong file type", "FR-3.2 - EP (invalid file) - account: Lab Technician",
     ["Create **notes.txt** with any text. In **Import from file** click **Choose file**; in the file dialog change the "
      "filter to **All files** and pick notes.txt.", "Click **Import**."],
     "Red box **Only .csv and .xlsx files are supported**.",
     f"The picker only suggests .csv/.xlsx, but the user can override it, so the server checks the extension ({REF['ext']}). "
     "Other bad files give their own message: empty file, missing header columns, corrupt Excel, or larger than 2 MB (UT-07).")

# =================================================================== PART D
doc.add_heading("Part D - AI analysis (FR-4)", 1)
test("FT-21 / FT-22 / FT-24", "Run the AI and read its suggestion", "FR-4.1, 4.2, 4.4 - account: Lab Technician",
     ["Open the sample with Sn 71.5 / Fe 2.1 / Si 4 (FT-16).", "In **AI-assisted analysis** click **Run AI analysis**."],
     "Message **AI analysis complete.** The panel shows the label **AI-ASSISTED**, the badge **Pending**, the mineral "
     "**Cassiterite (tin ore)**, a green bar and **Confidence 81.3%** (recorded in ST-01), **Other candidates**, and "
     "**No unusual patterns flagged.**",
     f"The classifier ({REF['predict']}) is a Random Forest trained on reference compositions of each mineral. Tin at 71.5 % "
     "with little iron and silica matches the cassiterite profile most closely, so it gets the highest probability; the "
     "confidence is that probability as a percentage (always 0-100). The label 'AI-assisted' and the Pending badge are "
     "always shown because the suggestion is advisory: only a Lab Manager can accept it (FR-4.5).")
test("FT-23 / UT-10", "Unusual patterns are flagged", "FR-4.3 - EP (unusual data) - account: Lab Technician",
     ["Register a new sample and enter: **Sn** 65 %, **U** 0.2 %, **As** 1.5 %. Save.", "Click **Run AI analysis**."],
     "Red/orange flags such as **radioactive: U at 0.200% is above 0.05% (radioactive)** and **toxic element: As at 1.500% is above 1.0%**, and **unusual pattern: Composition does not match any known mineral profile** (verified on Build 2).",
     f"Besides suggesting a mineral, the AI applies safety limits: uranium or thorium above 0.05 % ({REF['radio']}) and "
     f"arsenic above 1 %, lead above 2 %, mercury or cadmium above 0.01 % ({REF['toxic']}). The third flag appears because the mix does not fit the profile of the suggested mineral (cassiterite normally carries some silica, and uranium/arsenic are foreign to it). These warnings reach the Lab Manager before approval.")
test("FT-25", "The AI never approves on its own", "FR-4.5 - account: Lab Technician, then Lab Manager",
     ["On the analysed sample (FT-21) the **Submit report** button is active only after the AI ran. Add an optional note and click **Submit report**.",
      "Look at the AI panel and the status."],
     "Message **Submitted to the Lab Manager for review.** Status **Under Review**; the AI badge is still **Pending**. Nothing is approved until the manager decides (Part E).",
     f"The API refuses a submission without an AI analysis of the latest results ({REF['submit_ai']}) and has no code path where "
     "the AI changes a report's status. Approval exists only in the manager's review endpoint.")

# =================================================================== PART E
doc.add_heading("Part E - Lab Manager review (FR-6)", 1)
test("FT-30", "Reject without a comment, then with a comment", "FR-6.2 - decision table - account: Lab Manager",
     ["Log in as **manager@oreconnect.example.com**. The **Review queue** lists the submitted report; click **Review**.",
      "Leave **Comment** empty and click **Reject and return**.",
      "Type the comment **Fe value looks wrong, re-run** and click **Reject and return** again.",
      "Log in as the technician and open the sample."],
     "Step 2: red box **Write a comment telling the technician what to fix.** Step 3: **Report rejected and returned to the "
     "technician.** Step 4: a yellow box **Returned by the Lab Manager: Fe value looks wrong, re-run**; status **Rejected**; "
     "the technician can enter new results, run the AI again and resubmit (ST-02).",
     f"The SRS requires a reason for every rejection. The website checks it first ({REF['comment_ui']}) and the API checks "
     f"again, rejecting empty or spaces-only comments ({REF['comment_api']}). A rejected report never gets a number.")
test("FT-29 / FT-31", "Approve: report number and QR code", "FR-6.1, FR-6.3 - account: Lab Manager",
     ["Open a submitted report from the **Review queue**.", "Keep **Accept the suggestion** selected (or choose **Override with my classification** and pick a mineral).",
      "Click **Approve and issue report**.", "Click **Open PDF**."],
     "Message **Report approved. A report number and QR code were issued.** The title becomes a number like **OCR-2026-EJNMXULU**, "
     "a QR code and a verification link appear, and the PDF shows the same number, composition, classification and QR.",
     "Approval is the only moment a report number is created: OCR-year-8 random characters, checked to be unique (UT-11). "
     "The QR code encodes the public verification address of that number; FT-31 decodes it from the PDF to prove it matches.")

# =================================================================== PART F
doc.add_heading("Part F - Public verification (FR-6.4)", 1)
test("FT-32", "Verify a report without logging in", "FR-6.4 - EP (valid / unknown / revoked) - no account",
     ["Log out (or use an Incognito window). Click **Verify a report** in the top menu.",
      "Type the approved number (e.g. **OCR-2026-EJNMXULU**) and click **Verify**.",
      "Try **OCR-2026-AAAAAAAA** (a number that does not exist).",
      "As the manager open an approved report, click **Revoke this report...**, give a reason (e.g. **Calibration error**), click **Revoke** and confirm. Verify that number again."],
     "Step 2: badge **Valid** with sample ID, mineral, type, source and approval date - and **no** names, emails or prices. "
     "Step 3: **Not Found** - 'No approved report has this number.' Step 4: **Revoked** - 'This report was revoked by the laboratory and must not be relied on.'",
     "Buyers and partners must be able to check a paper report without an account. The page shows only what is needed to "
     "trust the report and hides personal data (ST-08). Revoking keeps the number but changes its status, so an old printout can no longer be trusted.")

# =================================================================== PART G
doc.add_heading("Part G - Marketplace (FR-7)", 1)
test("FT-33", "A listing cannot be published without an approved report", "FR-7.1, FR-7.2 - decision table - account: Mining Company",
     ["Log in as **company@oreconnect.example.com** and open **My listings**. Click **New listing**.",
      "Leave **Approved analysis report** on **None yet**. Mineral type **Cassiterite**, Quantity **20**, Grade **71.5**, Location **Rutsiro, Rwanda**, Price **18500**. Click **Save**.",
      "Look at the **Publish** button on the new card.",
      "Click **Edit**, choose the approved report in **Approved analysis report**, click **Save**, then **Publish**."],
     "Step 2: **Listing saved as a draft.** and the card says Report **Not linked**. Step 3: **Publish** is greyed out (hover: "
     "'Link an approved report first'). Step 4: **Listing published.**, status **Published**.",
     f"The whole marketplace is built on trust: a listing goes public only with an approved, unrevoked report. The API "
     f"enforces it even if someone calls it directly ({REF['publish']}); only the company's own approved reports appear in the list.")
test("FT-33 (boundary)", "Grade above 100 %", "FR-7.1 - BVA - account: Mining Company",
     ["In **New listing** type Grade **100.1** and click **Save**. Then try **100**."],
     "100.1: Chrome bubble **Value must be less than or equal to 100**. 100: saved.",
     "Grade is a percentage (0-100). The browser blocks it, and the API has the same limit (grade_percent between 0 and 100).")
test("FT-34", "Buyer searches and filters", "FR-7.3 - account: Buyer",
     ["Log in as **buyer@oreconnect.example.com** - the **Marketplace** opens.",
      "Mineral **cassiterite**, Grade min **70**. Click **Search**.", "Change Grade min to **80** and search again. Click **Clear**."],
     "With min 70 the cassiterite listing (71.5 %) appears with **Verified**; with min 80 it disappears and **No listings match these filters.** is shown.",
     "Filters are applied by the database query on the server, and only published listings with a valid report are ever returned.")
test("FT-35 / FT-36", "Open a listing, read its report and send an enquiry", "FR-7.4, FR-7.5 - BVA on message length - account: Buyer, then Mining Company",
     ["Click the listing card. Scroll to **Verified analysis report** (same composition and AI panel as the lab sees). Click **Check on verification page**.",
      "Go back. In **Contact the seller** type **Hi!!** (4 characters) and click **Send enquiry**.",
      "Type **Interested in 5 t, please send terms.** and Quantity **5**. Click **Send enquiry**.",
      "Log in as the company and open **Enquiries**."],
     "Step 1: verification shows **Valid**. Step 2: Chrome bubble asking to lengthen the text to 5 characters. Step 3: "
     "**Enquiry sent to the seller.** Step 4: the enquiry with **Grace Mensah**, her email, the message and 5 t.",
     "A buyer can only judge a mineral by its report, so the report travels with the listing. Messages need at least 5 "
     "characters (BVA: 4 rejected, 5 accepted) and the buyer is told their name and email are shared with the seller.")

# =================================================================== PART H
doc.add_heading("Part H - Laboratory instruments (FR-5)", 1)
test("FT-26 / FT-27 / FT-28", "Register an instrument and send data from it", "FR-5.1, 5.2, 5.3 - account: Administrator",
     ["As Administrator open **Devices**. Device ID **XRF-LAB-01**, Name **Bench XRF**, Model **Olympus Vanta C**. Click **Register**.",
      "Copy the key shown in the yellow box (it is shown only once), then click **Done**.",
      "Register a sample as the technician and note its ID (e.g. OC-2026-000005). In PowerShell run the command below with your key and sample ID.",
      "Run the same command again with a wrong key (change one character)."],
     "Step 1-2: the device appears as **Active**, Last data **Never**. Step 3: the response lists the saved measurements; "
     "on the sample page the XRF card shows source **Device**; on the dashboard Last data is now filled. Step 4: error "
     "**401** - **Device is not registered or credentials are invalid**, and nothing is saved.",
     f"Each instrument has its own secret key, stored only as a hash. Data is accepted only when the device ID and key match "
     f"an active device ({REF['device']}); the check happens before anything touches the database. The same check protects the MQTT path.")
code(r'''$h = @{ "X-Device-Id" = "XRF-LAB-01"; "X-Device-Key" = "<paste the key>" }
$b = '{"sample_code":"OC-2026-000005","measurements":[{"element":"Sn","concentration":70.2,"unit":"%"}]}'
Invoke-RestMethod -Method Post http://localhost:8000/api/iot/ingest -Headers $h -ContentType application/json -Body $b''')

# =================================================================== PART I
doc.add_heading("Part I - Demonstrating the defects (what was fixed and what still fails)", 1)
para("These are the five defects from section 8 of the report. Run them on **Build 2** (the current code). To see a "
     "defect as it was on Build 1, you can temporarily switch the application code (from OreConnect-v1.0):")
code(r'''git checkout 2b54997 -- backend/app frontend/src     # Build 1 (before the fixes)
git checkout 2051067 -- backend/app frontend/src     # back to Build 2''')
para("Restart the API after switching (Ctrl+C in its window, then run uvicorn again).")
test("DEF-01", "Dashboard 'Active listings' after a report is revoked", "FT-11b - FR-1.5 - accounts: Administrator, Lab Manager, Buyer",
     ["As Administrator open **Dashboard** and note **Active listings** (e.g. 1).",
      "As Lab Manager revoke the report behind the published listing (Part F step 4).",
      "As Buyer open **Marketplace** - the listing is gone.", "As Administrator reload **Dashboard**."],
     "Build 2: **Active listings** goes down to **0**, matching what buyers can see.",
     f"A listing whose report was revoked is still marked Published in the database but must not be offered. The marketplace "
     f"query already excluded it; the dashboard count now uses the same condition ({REF['dashboard']}).",
     "Build 1 still showed **1** (the count ignored the report status). Fixed, retest PASS, **closed**.")
test("DEF-02", "ppm above 1,000,000", "FT-16b - see Part C", ["Repeat the FT-16b test in Part C."],
     "Build 2: rejected with **Row 1: concentration above 1,000,000 ppm (100%)**.", f"Rule added at {REF['ppm']}.",
     "Build 1 saved the value. Fixed, **closed**.")
test("DEF-03", "The database accepts an impossible weight", "IT-01 - data integrity - needs the psql tool",
     ["In the website, open any sample and note its ID number in the address bar (e.g. /samples/**1**) and its weight.",
      "In PowerShell run (it asks for the postgres password):",
      "Reload the sample page.", "Put the weight back (second command)."],
     "**On both builds:** psql answers **UPDATE 1** and the sample page shows **-5 kg**. The test **still FAILS**.",
     "The API refuses -5 (Part B), but the database itself has no CHECK constraint, so anything that writes to it directly "
     "- a script, an import, a future bug - can store impossible values.",
     "Not fixed: **deferred to v1.1**, because adding constraints needs a migration of existing databases and cleaning of old "
     "rows, which I could not complete and test safely in time; priority Low because users cannot reach it through the "
     "application. Status **Open - deferred**. Tests IT-01 and RT-08 stay red until it is done.")
code(r'''& "D:\PostgreSQL\pgsql\bin\psql.exe" -U postgres -h localhost -d oreconnect -c "UPDATE samples SET weight_kg = -5 WHERE id = 1;"
& "D:\PostgreSQL\pgsql\bin\psql.exe" -U postgres -h localhost -d oreconnect -c "UPDATE samples SET weight_kg = 2.5 WHERE id = 1;"''')
test("DEF-04", "Sample page on a phone screen", "ST-13 - compatibility - account: Lab Technician",
     ["Open a sample that has a report (e.g. **/samples/1**).", "Press **F12**, then **Ctrl+Shift+M**; choose a width of **375** (e.g. iPhone SE) or type 375.",
      "Scroll to **Report history** and try to scroll the page sideways."],
     "Build 2: the page fits the screen; only the Report history table scrolls sideways inside its own card.",
     f"Wide tables need a scroll container; the other tables had one, this one did not. It was wrapped in a 'table-wrap' box ({REF['tablewrap']}).",
     "Build 1: the whole page was 416 px wide and moved sideways (EV-DEF-04-1). Fixed, **closed**.")
test("DEF-05", "The database stops while the system is in use", "IT-10 - reliability - account: any",
     ["Log in as the technician and open **Samples** (works).",
      "Stop PostgreSQL: **& \"D:\\PostgreSQL\\pgsql\\bin\\pg_ctl.exe\" -D \"D:\\PostgreSQL\\data\" stop -m fast**",
      "Click **Samples** again and count the seconds.", "Start PostgreSQL again (Part 0 step 1) and click **Samples**."],
     "Build 2: after about **10 seconds** a red box **Internal Server Error** appears; the website keeps working. After the "
     "restart the samples load again with no data lost.",
     f"Build 2 added a 5-second connection timeout ({REF['timeout']}); the driver tries the address twice (IPv6 and IPv4), "
     "hence about 10 s. But database errors are still not turned into a clear message, so the user sees a meaningless 'Internal Server Error'.",
     "Build 1 gave **no answer at all** for over 20 s. Build 2 is better (IT-10 now passes its planned expected result) but "
     "the clear 'database temporarily unavailable' message (RT-09) **still fails**. Status **Open - partly fixed**.")

# =================================================================== PART J
doc.add_heading("Part J - Running the automated tests", 1)
para("Most of the 104 test executions in the report are automated, so they can be repeated in three minutes. They use a "
     "separate database (oreconnect_test) that is emptied before every test, so they never touch your demo data.")
code(r'''cd "C:\Users\PAVILION\Desktop\FINAL EXAM\SOFTTECH\OreConnect-v1.0\backend"
$env:STT_RUN = "demo"
.venv\Scripts\python -m pytest tests_stt -v -o pythonpath=". tests_stt" --cov=app --cov-branch --cov-report=html
.venv\Scripts\python tests_stt\summarise.py''')
table(["What you see", "What it means"], [
    ["tests_stt/test_ut_unit.py::test_UT_01_valid_rows_accepted PASSED", "One test ran and its expected result happened"],
    ["...::test_IT_01_transactions_and_constraints FAILED", "Expected on Build 2: DEF-03 is still open"],
    ["...::test_RT_09_database_outage_returns_503 FAILED", "Expected on Build 2: DEF-05 part 2 is not done"],
    ["3 failed, 101 passed in ~170 s", "The Build 2 result recorded in the report"],
    ["htmlcov\\index.html", "Coverage report: open it, click a file, red lines were never executed by any test"],
    ["tests_stt\\results\\demo.json", "Every test's actual result, used to build the report"],
], [8.8, 7.8], size=9.5)
para("Load test (ST-11, 20 buyers for 5 minutes) and accessibility audit (ST-14) are described with their commands in the report, section 7.2 and the walkthrough.")

out = ROOT / "Step-by-Step Testing Guide" / "OreConnect_Step_by_Step_Testing_Guide.docx"
for s_ in doc.sections:
    fp = s_.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    runs(fp, "OreConnect step-by-step testing guide - 26939", 9)
doc.save(out); print("saved", out)
