"""Generate the Cloud Busterz Hackathon Evaluation PPTX for ABC Motors."""

import pathlib
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

# Corporate Navy / Teal / Slate palette
NAVY = RGBColor(15, 44, 89)
BLUE = RGBColor(15, 76, 129)
TEAL = RGBColor(0, 137, 123)
AMBER = RGBColor(217, 119, 6)
RED = RGBColor(200, 35, 51)
GREEN = RGBColor(21, 128, 61)
BG_LIGHT = RGBColor(244, 246, 250)
WHITE = RGBColor(255, 255, 255)
INK = RGBColor(17, 24, 39)
MUTED = RGBColor(71, 85, 105)
BORDER = RGBColor(203, 213, 225)
SOFT_BLUE = RGBColor(235, 243, 252)
SOFT_TEAL = RGBColor(230, 247, 244)
SOFT_AMBER = RGBColor(254, 243, 199)

FONT = "Segoe UI"


def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title, subtitle, page_num):
    set_bg(slide, BG_LIGHT)
    # Top accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.1))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()

    # Title
    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.22), Inches(10.8), Inches(0.55))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = FONT
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = NAVY

    # Subtitle
    sb = slide.shapes.add_textbox(Inches(0.55), Inches(0.73), Inches(11.5), Inches(0.32))
    stf = sb.text_frame
    stf.word_wrap = True
    stf.margin_left = stf.margin_top = stf.margin_right = stf.margin_bottom = 0
    sp = stf.paragraphs[0]
    sp.text = subtitle
    sp.font.name = FONT
    sp.font.size = Pt(12.5)
    sp.font.color.rgb = MUTED

    # Team badge top right
    badge = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(11.1), Inches(0.24), Inches(1.75), Inches(0.36))
    badge.fill.solid()
    badge.fill.fore_color.rgb = SOFT_BLUE
    badge.line.color.rgb = BLUE
    btf = badge.text_frame
    btf.margin_left = btf.margin_right = btf.margin_top = btf.margin_bottom = 0
    btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]
    bp.alignment = PP_ALIGN.CENTER
    bp.text = "CLOUD BUSTERZ"
    bp.font.name = FONT
    bp.font.size = Pt(10)
    bp.font.bold = True
    bp.font.color.rgb = BLUE

    # Divider line
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(1.08), Inches(12.23), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = BORDER
    line.line.fill.background()

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(9.5), Inches(0.25))
    ftf = ft.text_frame
    ftf.margin_left = ftf.margin_top = ftf.margin_right = ftf.margin_bottom = 0
    fp = ftf.paragraphs[0]
    fp.text = "ABC Motors | Cloud Data Engineering Hackathon — Team CLOUD BUSTERZ (Rohit, Prabhath, Prasanth, Abhishek)"
    fp.font.name = FONT
    fp.font.size = Pt(9.5)
    fp.font.color.rgb = MUTED

    pg = slide.shapes.add_textbox(Inches(11.8), Inches(7.12), Inches(0.98), Inches(0.25))
    ptf = pg.text_frame
    ptf.margin_left = ptf.margin_top = ptf.margin_right = ptf.margin_bottom = 0
    pp = ptf.paragraphs[0]
    pp.alignment = PP_ALIGN.RIGHT
    pp.text = f"{page_num} / 12"
    pp.font.name = FONT
    pp.font.size = Pt(9.5)
    pp.font.bold = True
    pp.font.color.rgb = NAVY


def add_card(slide, x, y, w, h, title=None, body_lines=None, fill_color=WHITE, accent_color=None, title_size=13, body_size=11):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    if accent_color:
        acc = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y + 0.06), Inches(0.08), Inches(h - 0.12))
        acc.fill.solid()
        acc.fill.fore_color.rgb = accent_color
        acc.line.fill.background()

    pad_l = 0.22 if accent_color else 0.16
    tb = slide.shapes.add_textbox(Inches(x + pad_l), Inches(y + 0.12), Inches(w - pad_l - 0.14), Inches(h - 0.22))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    first = True
    if title:
        p = tf.paragraphs[0]
        p.text = title
        p.font.name = FONT
        p.font.size = Pt(title_size)
        p.font.bold = True
        p.font.color.rgb = NAVY
        p.space_after = Pt(5)
        first = False
    if body_lines:
        for line in body_lines:
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            if isinstance(line, tuple):
                lead, rest = line
                r1 = p.add_run()
                r1.text = lead + " "
                r1.font.name = FONT
                r1.font.size = Pt(body_size)
                r1.font.bold = True
                r1.font.color.rgb = INK
                r2 = p.add_run()
                r2.text = rest
                r2.font.name = FONT
                r2.font.size = Pt(body_size)
                r2.font.color.rgb = MUTED
            else:
                p.text = line
                p.font.name = FONT
                p.font.size = Pt(body_size)
                p.font.color.rgb = INK
            p.space_after = Pt(3.5)
    return card


def add_table(slide, x, y, w, h, headers, rows, col_widths=None, font_size=10):
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = tbl_shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Inches(cw)

    for c_idx, head in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.text = head
        p.font.name = FONT
        p.font.size = Pt(font_size)
        p.font.bold = True
        p.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows, start=1):
        bg = WHITE if r_idx % 2 == 1 else RGBColor(248, 250, 252)
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.text = str(val)
            p.font.name = FONT
            p.font.size = Pt(font_size - 0.5)
            p.font.bold = (c_idx == 0)
            p.font.color.rgb = INK
    return tbl_shape


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def build_deck(out_path: pathlib.Path):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---------------------------------------------------------
    # SLIDE 1: TITLE SLIDE
    # ---------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, NAVY)
    stripe = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = TEAL
    stripe.line.fill.background()

    pill = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(0.85), Inches(3.2), Inches(0.45))
    pill.fill.solid()
    pill.fill.fore_color.rgb = TEAL
    pill.line.fill.background()
    ptf = pill.text_frame
    ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = ptf.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    pp.text = "HACKATHON EVALUATION DECK"
    pp.font.name = FONT
    pp.font.size = Pt(12)
    pp.font.bold = True
    pp.font.color.rgb = WHITE

    tbox = s1.shapes.add_textbox(Inches(0.9), Inches(1.55), Inches(11.4), Inches(2.0))
    ttf = tbox.text_frame
    ttf.word_wrap = True
    p1 = ttf.paragraphs[0]
    p1.text = "ABC Motors | Serverless Cloud Data\nEngineering & BI Platform"
    p1.font.name = FONT
    p1.font.size = Pt(40)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p2 = ttf.add_paragraph()
    p2.text = "Production-Ready Bronze -> Silver -> Gold Lakehouse on AWS (ap-south-1) + Athena + Power BI"
    p2.font.name = FONT
    p2.font.size = Pt(17)
    p2.font.color.rgb = RGBColor(186, 230, 253)
    p2.space_before = Pt(12)

    # Team Card
    tcard = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(4.25), Inches(11.5), Inches(2.35))
    tcard.adjustments[0] = 0.05
    tcard.fill.solid()
    tcard.fill.fore_color.rgb = RGBColor(23, 59, 114)
    tcard.line.color.rgb = RGBColor(56, 189, 248)
    tctf = tcard.text_frame
    tctf.margin_left = Inches(0.35)
    tctf.margin_top = Inches(0.22)
    tp0 = tctf.paragraphs[0]
    tp0.alignment = PP_ALIGN.LEFT
    tp0.text = "TEAM: CLOUD BUSTERZ"
    tp0.font.name = FONT
    tp0.font.size = Pt(16)
    tp0.font.bold = True
    tp0.font.color.rgb = RGBColor(103, 232, 249)
    tp0.space_after = Pt(10)

    members = [
        ("ROHIT (Rohitsunkara14):", "Cloud Infrastructure, Security Hardening & AWS Event Orchestration"),
        ("PRABHATH (PRABHATHVEMULA):", "Data Ingestion, CDC Processing, JSON Inspection & Glue Catalog Registration"),
        ("PRASANTH (prasanthrenamgi):", "Gold Star Schema, Surrogate Keys, Business Rules & Reconciliation"),
        ("ABHISHEK (abhishek209-hoop):", "Athena Analytics Views, Automated Result Namer, Testing & Power BI Dashboards"),
    ]
    for lead, desc in members:
        mp = tctf.add_paragraph()
        r1 = mp.add_run()
        r1.text = "• " + lead + " "
        r1.font.name = FONT
        r1.font.size = Pt(13)
        r1.font.bold = True
        r1.font.color.rgb = WHITE
        r2 = mp.add_run()
        r2.text = desc
        r2.font.name = FONT
        r2.font.size = Pt(13)
        r2.font.color.rgb = RGBColor(226, 232, 240)
        mp.space_after = Pt(5)

    set_notes(s1, "Welcome judges! Team CLOUD BUSTERZ built a live, end-to-end serverless data lakehouse on AWS for ABC Motors, complete with automated CDC merges, quarantine handling, reconciliation, Athena views, and an executive Power BI dashboard.")

    # ---------------------------------------------------------
    # SLIDE 2: PROBLEM STATEMENT & OBJECTIVES
    # ---------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "1. Problem Statement & Core Objectives", "Unifying fragmented vehicle manufacturing, inspection, and dealership sales data into a governed cloud warehouse", 2)

    add_card(
        s2, 0.55, 1.3, 5.95, 2.7,
        "Business Problem (ABC Motors)",
        [
            ("Multi-Plant & Dealer Silos:", "Chennai (PL01) & Pune (PL02) assembly plants plus 3 regional dealerships (South, West, North) emit disconnected CSV, JSON & CDC extracts."),
            ("Data Quality Risks:", "Raw feeds risk invalid/non-17-char VINs, duplicate keys, mismatched net sales, and in-progress orders polluting completed KPIs."),
            ("Incremental CDC Reality:", "Day 2 & Day 3 batches contain late updates, newly completed orders, and physical cancellations (DELETEs) requiring idempotent merges."),
        ],
        accent_color=AMBER, title_size=14, body_size=11.5
    )

    add_card(
        s2, 6.75, 1.3, 6.03, 2.7,
        "Solution Objectives Achieved",
        [
            ("Medallion Lakehouse:", "Hardened S3 Bronze -> Silver -> Gold + Quarantine + Audit layers in ap-south-1."),
            ("Exact Star Schema:", "5 conformed dimensions (Dim_Date, Dim_Vehicle, Dim_Plant, Dim_Dealer, Dim_Defect) + 2 fact tables (Fact_Production, Fact_Sales)."),
            ("Zero-Touch Orchestration:", "S3 & EventBridge triggers automate ingestion, schema registration, Gold transforms & KPI report exports."),
            ("100% Reconciliation:", "Day-over-day CDC logs & SQL reconciliation views prove zero silent drops."),
        ],
        accent_color=TEAL, title_size=14, body_size=11.5
    )

    add_card(
        s2, 0.55, 4.2, 12.23, 2.65,
        "Source Systems & Multi-Day Processing Scope",
        [
            ("Day 1 Master & Baseline:", "calendar.csv (75), dealer_master.csv (3), plant_master.csv (2), model_catalog.csv (4), vehicle_master.csv (20), production_orders_cdc.csv (20: 18 Completed + 2 In Progress), dealer_sales.csv (13)."),
            ("Day 2 Incremental CDC:", "fact_production_day2_incremental.csv (2 newly completed orders PO00019/PO00020 + 1 rework/defect update PO00006) & fact_sales_day2_incremental.csv (2 INSERTs, 1 UPDATE, 1 DELETE INV00008)."),
            ("Day 3 Incremental CDC:", "fact_production_day3_incremental.csv (2 UPDATEs PO00020/PO00012 + 1 DELETE PO00018) & fact_sales_day3_incremental.csv (2 INSERTs, 1 UPDATE INV00014, 1 DELETE INV00010)."),
            ("Quality Inspections (JSON):", "Supported via bronze/*/quality_inspection/*.json — retained at inspection grain in Silver and aggregated at (order, VIN) grain to prevent Gold double-counting."),
        ],
        fill_color=SOFT_BLUE, accent_color=BLUE, title_size=14, body_size=11
    )
    set_notes(s2, "Explain the domain challenge: manufacturing orders can start In Progress on Day 1 and complete on Day 2, while invoices get discounted or cancelled on Day 2/3. Our pipeline handles all of this automatically.")

    # ---------------------------------------------------------
    # SLIDE 3: LIVE DEPLOYED AWS ARCHITECTURE
    # ---------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "2. Live Deployed Serverless Architecture (AWS ap-south-1)", "Fully automated event-driven pipeline — live in Account 346982419604 (no manual scripts needed on new uploads)", 3)

    stages = [
        (0.55, "1. BRONZE LAYER", BLUE, ["S3: bronze/day1..3/", "CSV & JSON Sources", "Immutable raw landing", "S3 Triggers: .csv & .json"]),
        (2.98, "2. BRONZE -> SILVER", TEAL, ["Lambda (Py 3.13 ARM64)", "abc-motors-bronze-to-silver", "VIN, PK, Net Sales checks", "CDC INSERT/UPD/DEL", "Bad/Dup -> quarantine/"]),
        (5.41, "3. SILVER LAYER", BLUE, ["S3: silver/<entity>/", "Enriched: cycle_time_hrs,", "sales_realization_pct", "JSON rollup to orders", "S3 Trigger -> Gold"]),
        (7.84, "4. SILVER -> GOLD", TEAL, ["Lambda (Py 3.13 ARM64)", "abc-motors-silver-to-gold", "5 Conformed Dims", "2 Fact Tables (Completed)", "Surrogate Keys + (-1)"]),
        (10.27, "5. SERVE & BI", NAVY, ["Glue Catalog: abc_motors_db", "Athena WG: abc_motors_wg", "EventBridge Result Namer", "6 Saved KPI Queries", "Power BI (.pbip) + HTML"]),
    ]
    for idx, (sx, title, col, items) in enumerate(stages):
        box = s3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(sx), Inches(1.42), Inches(2.22), Inches(3.2))
        box.adjustments[0] = 0.05
        box.fill.solid()
        box.fill.fore_color.rgb = WHITE
        box.line.color.rgb = col
        box.line.width = Pt(1.75)

        hdr = s3.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(sx), Inches(1.42), Inches(2.22), Inches(0.45))
        hdr.fill.solid()
        hdr.fill.fore_color.rgb = col
        hdr.line.fill.background()
        htf = hdr.text_frame
        htf.vertical_anchor = MSO_ANCHOR.MIDDLE
        hp = htf.paragraphs[0]
        hp.alignment = PP_ALIGN.CENTER
        hp.text = title
        hp.font.name = FONT
        hp.font.size = Pt(10.5)
        hp.font.bold = True
        hp.font.color.rgb = WHITE

        btb = s3.shapes.add_textbox(Inches(sx + 0.1), Inches(1.98), Inches(2.02), Inches(2.5))
        btf = btb.text_frame
        btf.word_wrap = True
        btf.margin_left = btf.margin_right = 0
        for i, it in enumerate(items):
            p = btf.paragraphs[0] if i == 0 else btf.add_paragraph()
            p.text = "• " + it
            p.font.name = FONT
            p.font.size = Pt(10)
            p.font.color.rgb = INK
            p.space_after = Pt(5)

        if idx < 4:
            arr = s3.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(sx + 2.24), Inches(2.85), Inches(0.17), Inches(0.28))
            arr.fill.solid()
            arr.fill.fore_color.rgb = AMBER
            arr.line.fill.background()

    add_card(
        s3, 0.55, 4.88, 6.0, 2.0,
        "Cross-Cutting Governance & Audit (audit/)",
        [
            ("audit/cdc_reconciliation/:", "Cumulative Day 1–3 CDC counts queried via Athena table audit_cdc_reconciliation."),
            ("audit/bronze_to_silver & silver_to_gold:", "Immutable JSON run receipts with run_id, source/target paths, and late-arriving FK counts."),
            ("CloudWatch CMK SAL:", "S3 server access logs encrypted with Customer Managed KMS Key (365-day retention)."),
        ],
        accent_color=NAVY, title_size=13, body_size=10.5
    )
    add_card(
        s3, 6.78, 4.88, 6.0, 2.0,
        "Live Deployment Proof (Verified Dec 19, 2026)",
        [
            ("S3 Bucket:", "abc-motors-data-lake-346982419604-ap-south-1-an (account-regional)"),
            ("3 Active Lambdas:", "abc-motors-bronze-to-silver, abc-motors-silver-to-gold, abc-motors-athena-result-namer"),
            ("Glue + Athena:", "14 registered tables + 4 views + 6 Saved Queries in abc_motors_wg (1 GB cutoff)"),
        ],
        fill_color=SOFT_TEAL, accent_color=TEAL, title_size=13, body_size=10.5
    )
    set_notes(s3, "Walk judges left-to-right: uploading a CSV or JSON to Bronze automatically fires S3 Event Notification -> Bronze-to-Silver Lambda -> writes Silver CSV + updates Glue table -> fires Silver-to-Gold Lambda -> updates Gold dimensions/facts + Glue -> EventBridge renames Athena query CSVs cleanly.")

    # ---------------------------------------------------------
    # SLIDE 4: TEAM OWNERSHIP & GIT WORKFLOW
    # ---------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "3. Team CLOUD BUSTERZ — Division of Work & Git Flow", "Clean modular ownership across 4 feature branches off main in Rohitsunkara14/HCL_Ai_Cloud_Engineer", 4)

    add_table(
        s4, 0.55, 1.32, 12.23, 3.6,
        ["Team Member", "GitHub Branch", "Core Responsibility", "Key Deliverables Pushed"],
        [
            ["ROHIT", "Rohitsunkara14", "Cloud Infrastructure & AWS Orchestration", "Hardened S3 bucket (account-regional, TLS, ABAC), CMK CloudWatch SAL, least-privilege IAM roles, S3 & EventBridge rules (infra/aws_setup.ps1, architecture.md)"],
            ["PRABHATH", "PRABHATHVEMULA", "Data Ingestion & Processing", "Bronze->Silver Lambda, JSON inspection rollup, schema harmonization, Glue Catalog helper, Glue 5.1 PySpark migration script (lambda_bronze_to_silver.py, bronze_to_silver.py)"],
            ["PRASANTH", "prasanthrenamgi", "Reconciliation & Business Logic", "Silver->Gold 5 Dims + 2 Facts Lambda, deterministic surrogate keys + (-1) unknown fallback, business rules doc, SQL reconciliation views (lambda_silver_to_gold.py, reconciliation_views.sql)"],
            ["ABHISHEK", "abhishek209-hoop", "Analytics, Testing & Power BI", "Athena KPI views & 6 Saved Queries, EventBridge result-namer Lambda, automated unit test suite, Power BI .pbip + TMDL + HTML dashboard (powerbi/, tests/, athena_kpi_views.sql)"],
        ],
        col_widths=[1.45, 1.95, 3.25, 5.58], font_size=10.5
    )

    add_card(
        s4, 0.55, 5.15, 12.23, 1.7,
        "Engineering Discipline & Repo Hygiene",
        [
            ("Zero-Conflict Branching:", "All 4 member branches fork cleanly from a shared main base commit (.gitignore + README.md) with non-overlapping modules for clean Pull Request merges."),
            ("Security Hygiene:", ".gitignore excludes __pycache__, credentials, keys, and local agent configs; no IAM access keys or secrets are committed anywhere."),
            ("Automated Regression Testing:", "tests/test_etl_lambdas.py verifies CDC merges, VIN & Net Sales quarantine, duplicate detection, JSON aggregation, and late-arriving -1 handling on every change."),
        ],
        fill_color=SOFT_BLUE, accent_color=BLUE, title_size=13, body_size=11
    )
    set_notes(s4, "Highlight how each team member owns a clean vertical slice of the architecture on their own Git branch, making code reviews and CI/CD integration seamless.")

    # ---------------------------------------------------------
    # SLIDE 5: DIMENSIONAL DATA MODEL (GOLD)
    # ---------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "4. Gold Dimensional Model — 5 Conformed Dimensions + 2 Facts", "Strict star-schema alignment matching every attribute, grain, and surrogate key rule from the case study", 5)

    add_table(
        s5, 0.55, 1.3, 12.23, 4.35,
        ["Table (Gold)", "Type & Grain", "Primary / Foreign Keys", "Verified Attributes & Row Count"],
        [
            ["Dim_Date", "Conformed Dimension", "PK: date_key", "date_key, full_date, day, month, quarter, year, week (75 rows)"],
            ["Dim_Vehicle", "Conformed Dimension (enriched w/ model_catalog)", "PK: vehicle_key (det. int), BK: vin", "vehicle_key, vin, model_code, model_name, variant, fuel_type, model_year (20 rows)"],
            ["Dim_Plant", "Conformed Dimension", "PK: plant_key (det. int), BK: plant_code", "plant_key, plant_code, plant_name, city, state, country, capacity (2 rows)"],
            ["Dim_Dealer", "Conformed Dimension", "PK: dealer_key (det. int), BK: dealer_code", "dealer_key, dealer_code, dealer_name, region, city, state (3 rows)"],
            ["Dim_Defect", "Conformed Dimension", "PK: defect_key (0=NONE, 1=PAINT)", "defect_key, defect_code, defect_category, severity, defect_description (2 rows)"],
            ["Fact_Production", "Fact: 1 row / order / VIN (Completed only)", "FK: date_key, vehicle_key, plant_key, defect_key", "production_order_id (deg.), units_produced, actual_hours, rework_hours, defect_count, first_pass_flag (19 rows)"],
            ["Fact_Sales", "Fact: 1 row / invoice line / VIN", "FK: date_key, vehicle_key, dealer_key", "invoice_id, line_no (deg.), units_sold, gross_amount, discount_amount, net_sales_amount (15 rows)"],
        ],
        col_widths=[1.75, 2.75, 2.95, 4.78], font_size=10
    )

    add_card(
        s5, 0.55, 5.82, 12.23, 1.08,
        "Key Modeling Highlights",
        [
            ("No Redundant Natural Keys in Facts:", "Raw VIN, plant_code, dealer_code, and dates stay in dimensions/Silver; Fact tables stay lean for fast star joins."),
            ("Late-Arriving Dimensions:", "Unmatched natural keys automatically map to surrogate key -1 (Unknown) and materialize the -1 dimension member so inner joins never drop facts."),
        ],
        fill_color=SOFT_TEAL, accent_color=TEAL, title_size=12, body_size=10.5
    )
    set_notes(s5, "Point out that we matched every single attribute name in the Word document — e.g. daily_capacity_units mapped to capacity in Dim_Plant, and invoice_line_no mapped to line_no in Fact_Sales.")

    # ---------------------------------------------------------
    # SLIDE 6: DATA QUALITY, QUARANTINE & BUSINESS RULES
    # ---------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "5. Data Quality, Quarantine & Business Rule Engine", "Invalid and duplicate records are isolated automatically without halting valid pipeline processing", 6)

    add_table(
        s6, 0.55, 1.32, 7.65, 4.2,
        ["Validation Rule", "Logic Enforced in Bronze -> Silver", "Quarantine Reason Code"],
        [
            ["17-Char VIN Standard", "Strip spaces, uppercase; reject null or len != 17 or non-alnum", "INVALID_VIN:<val>"],
            ["Composite PK Integrity", "Enforce non-null (production_order_id, vin) & (invoice_id, line_no)", "EMPTY_PRIMARY_KEY:<col>"],
            ["All-Empty Row Guard", "Reject blank/trailing empty CSV lines", "ALL_BUSINESS_COLUMNS_EMPTY"],
            ["Batch Deduplication", "Quarantine duplicate (key, change_timestamp, op) in same batch", "DUPLICATE_KEY:<pk>"],
            ["Net Sales Equation", "Verify | (Gross_Amount - Discount_Amount) - Net_Sales_Amount | <= 0.01", "NET_SALES_MISMATCH:..."],
            ["Quantity & Numeric", "Reject zero sales qty, non-numeric or negative hours/defects/discounts", "ZERO_SALES_QUANTITY / NEGATIVE_VALUE"],
            ["First-Pass Consistency", "Set First_Pass_Flag = 1 iff Completed & rework == 0 & defect == 0", "Normalized in Silver"],
        ],
        col_widths=[1.85, 3.45, 2.35], font_size=10
    )

    add_card(
        s6, 8.4, 1.32, 4.38, 2.45,
        "Live Quarantine Verification",
        [
            ("Test Performed:", "Uploaded invalid CSV with BAD_VIN and Net Sales mismatch (1000 - 100 != 999) to bronze/day2/sales_incremental/."),
            ("Result:", "S3 trigger auto-routed both rows to quarantine/sales/load_day=day2/.../sales_quarantine.csv within 2 seconds."),
            ("Impact:", "Gold Fact_Sales remained pristine at 15 valid rows."),
        ],
        fill_color=SOFT_AMBER, accent_color=AMBER, title_size=13, body_size=10.5
    )
    add_card(
        s6, 8.4, 3.92, 4.38, 1.6,
        "Why User Day 1-3 Quarantine Is 0",
        [
            ("Scanned 154 / 154 Rows:", "All 11 provided Day 1, Day 2, and Day 3 CSV files passed every rule (0 corrupt rows in synthetic dataset)."),
            ("Ready for Production:", "quarantine_<entity> auto-registers in Athena as soon as bad rows arrive."),
        ],
        fill_color=WHITE, accent_color=TEAL, title_size=12.5, body_size=10.5
    )
    add_card(
        s6, 0.55, 5.7, 12.23, 1.15,
        "Schema Harmonization Across Day 1 vs Day 2/3 Batches",
        [
            ("Production:", "Maps Day 1 actual_completion -> completion_date; defaults rework_hours=0, defect_count=0, primary_defect_code=NONE; derives cycle_time_hours."),
            ("Sales:", "Harmonizes Day 1 quantity -> units_sold & gross_sales_amount -> gross_amount; derives sales_realization_pct = 100 * Net / Gross."),
        ],
        fill_color=SOFT_BLUE, accent_color=BLUE, title_size=12, body_size=10.5
    )
    set_notes(s6, "Explain to judges why quarantine/ has 0 rows on the clean synthetic zip AND show the live test proof we ran with BAD_VIN and NET_SALES_MISMATCH.")

    # ---------------------------------------------------------
    # SLIDE 7: CDC & RECONCILIATION PROOF
    # ---------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "6. Incremental CDC Merges & Source-to-Target Reconciliation", "Chronological INSERT / UPDATE / DELETE processing with 100% Silver-to-Gold reconciliation", 7)

    add_table(
        s7, 0.55, 1.32, 12.23, 3.7,
        ["Batch", "Entity", "Read", "Inserted", "Updated", "Deleted", "Quarantined", "Silver Rows", "Gold Rows & Notes"],
        [
            ["Day 1", "Dimensions (5)", "104", "104", "0", "0", "0", "104", "Date(75), Veh(20), Plant(2), Dealer(3), Defect(1)"],
            ["Day 1", "production", "20", "20", "0", "0", "0", "20", "18 Completed in Gold (2 In Progress held in Silver)"],
            ["Day 1", "sales", "13", "13", "0", "0", "0", "13", "13 posted invoice lines"],
            ["Day 2", "production", "3", "0", "3", "0", "0", "20", "20 (+PO00019, +PO00020 completed; PO00006 PAINT defect)"],
            ["Day 2", "sales", "4", "2", "1", "1", "0", "14", "14 (+INV00014/15, upd INV00005, del INV00008)"],
            ["Day 3", "production", "3", "0", "2", "1", "0", "19", "19 (upd PO00020/PO00012, deleted PO00018)"],
            ["Day 3", "sales", "4", "2", "1", "1", "0", "15", "15 (+INV00016/17, upd INV00014, del INV00010)"],
        ],
        col_widths=[0.8, 1.55, 0.65, 0.85, 0.85, 0.8, 1.05, 1.05, 4.63], font_size=10
    )

    add_card(
        s7, 0.55, 5.2, 6.0, 1.65,
        "Athena vw_reconciliation (Live Verified)",
        [
            ("production_completed:", "Silver = 19  |  Gold = 19  (0 variance)"),
            ("sales_posted:", "Silver = 15  |  Gold = 15  (0 variance)"),
            ("Net Sales Total (INR):", "Silver = ₹22,059,000.00  |  Gold = ₹22,059,000.00"),
        ],
        fill_color=SOFT_TEAL, accent_color=GREEN, title_size=13, body_size=11
    )
    add_card(
        s7, 6.78, 5.2, 6.0, 1.65,
        "Important Reconciliation Finding Caught",
        [
            ("README_Day3.txt Typo Caught:", "Day 3 README noted '14 sales', whereas Day 1(13) + Day 2(+2 -1 = 14) + Day 3(+2 -1) mathematically equals 15 active invoices."),
            ("Verified Row-by-Row:", "INV00001..INV00017 minus deleted INV00008 & INV00010 = 15 exact rows."),
        ],
        fill_color=SOFT_AMBER, accent_color=AMBER, title_size=13, body_size=10.5
    )
    set_notes(s7, "Point out that catching the Day 3 sales arithmetic (13 + 2 - 1 + 2 - 1 = 15) shows genuine data verification rather than blindly trusting readme text.")

    # ---------------------------------------------------------
    # SLIDE 8: SECURITY & GOVERNANCE
    # ---------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "7. Security, Compliance & Operational Governance", "Defense-in-depth AWS security controls applied from Day 0 (not bolted on later)", 8)

    sec_cards = [
        (0.55, 1.35, "Account-Regional Namespace", "Bucket created with --bucket-namespace account-regional (<prefix>-346982419604-ap-south-1-an), preventing external bucket squatting.", BLUE),
        (4.65, 1.35, "Zero Public Exposure", "All 4 S3 Block Public Access flags enabled; ACLs disabled via BucketOwnerEnforced so ownership is unambiguous.", TEAL),
        (8.75, 1.35, "Encryption at Rest & Transit", "SSE-S3 (AES256) + S3 Bucket Keys + BlockedEncryptionTypes=[SSE-C]. Bucket policy DenyInsecureTransport blocks non-HTTPS.", NAVY),
        (0.55, 4.1, "CMK-Encrypted Access Logs", "S3 Server Access Logs vended to CloudWatch Log Group encrypted with Customer Managed KMS Key (scoped via EncryptionContext).", AMBER),
        (4.65, 4.1, "Least-Privilege IAM Roles", "3 separate Lambda roles: Bronze->Silver, Silver->Gold (no Bronze write), Athena Result Namer (audit/athena_results/* only).", GREEN),
        (8.75, 4.1, "Cost & Query Guardrails", "Athena workgroup abc_motors_wg enforces 1 GB BytesScannedCutoffPerQuery; ARM64 Lambdas scale to zero when idle.", BLUE),
    ]
    for cx, cy, ct, cb, ac in sec_cards:
        add_card(s8, cx, cy, 3.95, 2.5, ct, [cb], accent_color=ac, title_size=13, body_size=11)

    set_notes(s8, "Judges love seeing real security hygiene in a hackathon: account-regional namespace, SSE-C blocked, HTTPS-only policy, CMK CloudWatch logging, and separate least-privilege roles per Lambda.")

    # ---------------------------------------------------------
    # SLIDE 9: DEFENDING CHOICES & ALTERNATIVES (PART 1)
    # ---------------------------------------------------------
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "8. Architecture Choices & Alternatives Defended (Compute & Storage)", "Why we chose each AWS service over alternatives — and when we would switch", 9)

    add_table(
        s9, 0.55, 1.32, 12.23, 5.45,
        ["Layer", "Our Choice", "Alternatives Considered", "Why Our Choice Wins (Defense & Trade-Off)"],
        [
            [
                "ETL Compute",
                "AWS Lambda (Python 3.13, ARM64 Graviton2)",
                "AWS Glue 5.1 PySpark / Amazon EMR / EC2",
                "1) AWS Glue ETL returned AccessDeniedException on this Free Tier account; Lambda ran natively.\n2) Sub-second execution (~550ms billed) & $0 idle cost vs Glue 1-min minimum DPU billing.\n3) Trade-off: Lambda fits <100-200 MB/batch; we ALSO built & uploaded scripts/bronze_to_silver.py (Glue 5.1 Iceberg) for seamless TB-scale upgrade."
            ],
            [
                "Table & File Format",
                "S3 General Purpose + OpenCSVSerde + Glue Catalog",
                "Amazon S3 Tables / Apache Iceberg / Parquet",
                "1) Zero external dependency & 100% Free-Tier compatible.\n2) OpenCSVSerde handles quoted commas safely without HIVE_BAD_DATA crashes.\n3) Trade-off: Higher scan bytes than Parquet at scale; Athena 1 GB cutoff protects costs now, and Iceberg DDL is ready for Phase 2."
            ],
            [
                "Orchestration",
                "S3 Event Notifications + EventBridge",
                "Step Functions / Apache Airflow (MWAA) / Cron",
                "1) True event-driven (<2s Bronze->Silver->Gold chain) with zero idle polling cost.\n2) MWAA has fixed hourly environment cost overkill for batch file arrivals.\n3) Trade-off: Multi-file joins (vehicle + model_catalog) wait cleanly via Silver trigger re-evaluation."
            ],
        ],
        col_widths=[1.45, 2.55, 2.35, 5.88], font_size=10
    )
    set_notes(s9, "If a judge asks 'Why Lambda instead of Glue/Spark?', answer confidently: Glue ETL is blocked on the Free Tier account, Lambda gives $0 idle cost and <1s latency for small/medium batches, AND we already wrote the Glue 5.1 Iceberg PySpark script (bronze_to_silver.py) for scale-out!")

    # ---------------------------------------------------------
    # SLIDE 10: DEFENDING CHOICES & ALTERNATIVES (PART 2)
    # ---------------------------------------------------------
    s10 = prs.slides.add_slide(blank)
    add_header(s10, "9. Architecture Choices & Alternatives Defended (Modeling & Analytics)", "Defending surrogate keys, Athena result naming, and Power BI integration decisions", 10)

    add_table(
        s10, 0.55, 1.32, 12.23, 5.45,
        ["Design Area", "Our Choice", "Alternatives Considered", "Why Our Choice Wins (Defense & Trade-Off)"],
        [
            [
                "Surrogate Keys & Late Dims",
                "Deterministic SHA1-based integer keys + (-1) Unknown fallback",
                "Auto-increment IDENTITY / Natural string keys / Drop unmatched facts",
                "1) Deterministic keys guarantee idempotent reruns (Day 1->2->3) without maintaining a stateful sequence DB.\n2) (-1) Unknown member avoids silently dropping late-arriving facts during BI inner joins.\n3) Trade-off: Minimal hash-collision check needed if scaling to tens of millions of unique keys."
            ],
            [
                "Athena Result Naming",
                "EventBridge Rule + Result-Namer Lambda -> Named CSVs",
                "Accept Athena <QueryExecutionId>.csv / Manual S3 copy",
                "1) Athena service hardcodes <UUID>.csv output filenames with no native rename setting.\n2) EventBridge on SUCCEEDED queries automatically outputs business-named CSVs (Manufacturing_Efficiency_and_Quality_KPIs.csv).\n3) Trade-off: Deleting .metadata clears old console result previews, while S3 files stay clean."
            ],
            [
                "BI & Reporting Layer",
                "Power BI Project (.pbip / TMDL) + Interactive HTML Dashboard",
                "DirectQuery via Athena ODBC only / Static screenshots",
                "1) .pbip stores semantic model (TMDL) & visuals as clean Git-diffable code instead of binary .pbix blobs.\n2) Import over synced Gold CSVs gives sub-second slicing; easily switches to Athena ODBC Connector.\n3) Embedded HTML widget enables instant interactive demo anywhere."
            ],
        ],
        col_widths=[1.55, 2.55, 2.4, 5.73], font_size=10
    )
    set_notes(s10, "Explain why deterministic surrogate keys beat auto-increment in serverless pipelines (no state DB needed, 100% idempotent), and how we solved Athena's UUID filename limitation cleanly with EventBridge.")

    # ---------------------------------------------------------
    # SLIDE 11: BUSINESS KPIS & PERFORMANCE INSIGHTS
    # ---------------------------------------------------------
    s11 = prs.slides.add_slide(blank)
    add_header(s11, "10. Business KPIs & Executive Performance Insights", "Live metrics computed in Amazon Athena (abc_motors_wg) and Power BI (ABC_Motors_Executive.pbip)", 11)

    kpis = [
        (0.55, "19 Units", "Production Volume", "18 Day 1 + 2 Day 2 - 1 Day 3", BLUE),
        (2.6, "84.21%", "First-Pass Yield", "16 pass / 3 PAINT rework", GREEN),
        (4.65, "26.32", "Defects / 100 Veh", "5 total defects (0.39 rework h/v)", RED),
        (6.7, "₹22.06M", "Net Revenue (15 Sold)", "₹1.47M Avg Selling Price", TEAL),
        (8.75, "3.04%", "Discount Rate", "96.96% Sales Realization", AMBER),
        (10.8, "9.67 Days", "Avg Lead Time", "Min 5d / Max 17d Prod->Sale", NAVY),
    ]
    for kx, kval, ktitle, ksub, kcol in kpis:
        add_card(s11, kx, 1.32, 1.95, 1.32, None, None, fill_color=WHITE, accent_color=kcol)
        tb = s11.shapes.add_textbox(Inches(kx + 0.16), Inches(1.4), Inches(1.7), Inches(1.15))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p0 = tf.paragraphs[0]
        p0.text = ktitle
        p0.font.name = FONT; p0.font.size = Pt(10); p0.font.color.rgb = MUTED
        p1 = tf.add_paragraph()
        p1.text = kval
        p1.font.name = FONT; p1.font.size = Pt(20); p1.font.bold = True; p1.font.color.rgb = NAVY
        p2 = tf.add_paragraph()
        p2.text = ksub
        p2.font.name = FONT; p2.font.size = Pt(9.5); p2.font.color.rgb = MUTED

    add_card(
        s11, 0.55, 2.85, 6.0, 2.05,
        "Plant Performance Gap (Chennai vs Pune)",
        [
            ("PL02 — Pune Assembly (Benchmark):", "10 units | 16.50 avg hrs | 100.0% First-Pass Yield | 0.0 defects/100."),
            ("PL01 — Chennai Assembly (Action Needed):", "9 units | 17.82 avg hrs | 66.67% First-Pass Yield | 55.56 defects/100 (0.83 rework hrs/veh)."),
            ("Root Cause:", "All 3 non-first-pass orders (PO00006, PO00012, PO00020) occurred at Chennai with PAINT defects — clear ROI target for paint-shop calibration."),
        ],
        accent_color=RED, title_size=13, body_size=10.5
    )

    add_card(
        s11, 6.78, 2.85, 6.0, 2.05,
        "Regional Dealership & Model Insights",
        [
            ("Top Region (South — DL01 Metro Auto Chennai):", "6 vehicles sold | ₹8.55M Net Revenue | lowest discount rate (2.0%–2.8%)."),
            ("West (DL02 Western Motors Pune):", "5 vehicles sold | ₹7.08M Net Revenue | consistent 3.0% discount."),
            ("North (DL03 Capital Cars Delhi):", "4 vehicles sold | ₹6.43M Net Revenue | highest discount (4.0%–4.37% on Aster)."),
            ("Top Revenue Model:", "Volt (EV003) & Aster (SED01) drive highest combined volume and realization."),
        ],
        accent_color=TEAL, title_size=13, body_size=10.5
    )

    add_card(
        s11, 0.55, 5.1, 12.23, 1.75,
        "Power BI Deliverables Built for Stakeholders",
        [
            ("Native Power BI Project:", "powerbi/ABC_Motors_Executive.pbip (TMDL semantic model + 17 DAX measures + 4 report pages: Executive Overview, Manufacturing & Quality, Sales & Distribution, CDC & Lead Time)."),
            ("Interactive HTML Executive Widget:", "Embedded live dashboard with real-time Plant, Region, Model & Month slicers powered directly by the verified Day 1–3 Gold dataset."),
        ],
        fill_color=SOFT_BLUE, accent_color=BLUE, title_size=13, body_size=11
    )
    set_notes(s11, "Use this slide to tell the business story! A data pipeline only matters for decisions: our Gold KPIs immediately expose that Chennai's paint shop has a 33% rework rate vs Pune's 100% FPY, and Delhi discounts are double Chennai's.")

    # ---------------------------------------------------------
    # SLIDE 12: FUTURE SCOPE & ROADMAP
    # ---------------------------------------------------------
    s12 = prs.slides.add_slide(blank)
    add_header(s12, "11. Future Scope, Scalability Roadmap & Production Evolution", "Clear phased path from Free-Tier serverless MVP to enterprise TB-scale lakehouse & predictive AI", 12)

    phases = [
        (0.55, "Phase 1: Enterprise Table Format", BLUE, [
            "Upgrade to Paid Plan -> activate AWS Glue 5.1.",
            "Deploy already-written scripts/bronze_to_silver.py.",
            "Migrate CSVs to Apache Iceberg / S3 Tables for ACID MERGE, time travel & automatic compaction.",
            "Cuts Athena scan costs by 80–90% via columnar Parquet + partition pruning."
        ]),
        (3.65, "Phase 2: Real-Time Streaming", TEAL, [
            "Ingest live assembly-line IoT & shop-floor quality events via Amazon Kinesis Data Streams / MSK.",
            "Use EventBridge Scheduler & Step Functions for multi-branch SLAs.",
            "Real-time paint-defect alerting when rolling FPY drops below 85%."
        ]),
        (6.75, "Phase 3: Resilience & CI/CD", AMBER, [
            "Attach SQS Dead-Letter Queues (DLQ) to all 3 Lambdas for zero lost events.",
            "Add CloudWatch Alarms on Lambda Errors & SAL IncomingLogEvents.",
            "Add S3 Lifecycle rules (expire noncurrent versions) & Deny s3:DeleteBucket guard.",
            "GitHub Actions CI/CD running unittest + automated deployments."
        ]),
        (9.85, "Phase 4: Predictive AI & BI", NAVY, [
            "Train Amazon SageMaker models on Silver/Gold history to predict paint defect risk & vehicle lead time.",
            "Connect Power BI Service / Amazon QuickSight via Athena ODBC for scheduled daily auto-refresh.",
            "Row-Level Security (RLS) per regional dealership."
        ]),
    ]
    for px, ptitle, pcol, pitems in phases:
        add_card(s12, px, 1.35, 2.93, 4.3, ptitle, ["• " + x for x in pitems], accent_color=pcol, title_size=12.5, body_size=10.5)

    add_card(
        s12, 0.55, 5.82, 12.23, 1.08,
        "Thank You — Questions & Live Demo Ready (Team CLOUD BUSTERZ)",
        [
            ("Live AWS Account:", "ap-south-1 (S3, 3 Lambdas, EventBridge, Glue Catalog, Athena abc_motors_wg)  |  GitHub: Rohitsunkara14/HCL_Ai_Cloud_Engineer (4 member branches)"),
            ("Ready to Demo:", "Live S3 upload -> Lambda -> Quarantine/Silver/Gold -> Athena KPI query -> Power BI Executive Dashboard."),
        ],
        fill_color=SOFT_TEAL, accent_color=TEAL, title_size=12.5, body_size=10.5
    )
    set_notes(s12, "Close strong: summarize the phased roadmap (Iceberg/Glue script already staged, streaming IoT, DLQ/CI-CD hardening, SageMaker predictive quality) and invite the judges for Q&A or a live demo.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    print(f"Saved presentation: {out_path} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build_deck(pathlib.Path(r"c:\Users\ABHISHEK\OneDrive\Desktop\AWS_demo\docs\ABC_Motors_Cloud_Busterz_Hackathon.pptx"))
