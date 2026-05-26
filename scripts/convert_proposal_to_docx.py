from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE_MD = ROOT / "docs" / "project_proposal.md"
OUTPUT_DOCX = ROOT / "docs" / "FinReport_Analyst_Project_Proposal.docx"
WORKFLOW_PNG = ROOT / "outputs" / "proposal_workflow.png"

ACCENT = RGBColor(31, 78, 121)
MUTED = RGBColor(102, 112, 133)
LIGHT_BLUE = "D9EAF7"
LIGHT_GRAY = "F2F4F7"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_border(cell, color: str = "D0D5DD") -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_width(cell, width_cm: float) -> None:
    cell.width = Cm(width_cm)
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.first_child_found_in("w:tcW")
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width_cm * 567)))
    tc_w.set(qn("w:type"), "dxa")


def set_table_grid(table, widths_cm: list[float]) -> None:
    tbl_pr = table._tbl.tblPr
    layout = tbl_pr.first_child_found_in("w:tblLayout")
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")

    existing_grid = table._tbl.tblGrid
    if existing_grid is not None:
        table._tbl.remove(existing_grid)
    grid = OxmlElement("w:tblGrid")
    for width in widths_cm:
        grid_col = OxmlElement("w:gridCol")
        grid_col.set(qn("w:w"), str(int(width * 567)))
        grid.append(grid_col)
    table._tbl.insert(1, grid)


def add_mixed_runs(paragraph, text: str) -> None:
    pattern = re.compile(r"(\*\*.*?\*\*|`.*?`)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos : match.start()])
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
        elif token.startswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            run.font.size = Pt(9.5)
            run.font.color.rgb = RGBColor(52, 64, 84)
        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def add_paragraph(document: Document, text: str, style: str = "Body Text") -> None:
    paragraph = document.add_paragraph(style=style)
    paragraph.paragraph_format.space_after = Pt(7)
    paragraph.paragraph_format.line_spacing = 1.08
    add_mixed_runs(paragraph, text)


def add_bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.left_indent = Cm(0.7)
    paragraph.paragraph_format.space_after = Pt(4)
    add_mixed_runs(paragraph, text)


def add_code_block(document: Document, code: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.45)
    paragraph.paragraph_format.right_indent = Cm(0.25)
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(8)
    run = paragraph.add_run(code.strip())
    run.font.name = "Consolas"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    run.font.size = Pt(8.7)
    run.font.color.rgb = RGBColor(52, 64, 84)


def add_heading(document: Document, text: str, level: int) -> None:
    paragraph = document.add_heading(text, level=level)
    paragraph.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    paragraph.paragraph_format.space_after = Pt(5)
    for run in paragraph.runs:
        run.font.name = "Aptos Display"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos Display")
        run.font.color.rgb = ACCENT
        if level == 1:
            run.font.size = Pt(16)
        elif level == 2:
            run.font.size = Pt(13)


def create_workflow_diagram() -> None:
    WORKFLOW_PNG.parent.mkdir(exist_ok=True)
    width, height = 1500, 700
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
        small_font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    boxes = [
        ("User uploads\nCSV or Excel", 60, 90),
        ("Data validation\nand cleaning", 390, 90),
        ("Financial ratio\ncalculation", 720, 90),
        ("Rule-based risk\ndetection", 1050, 90),
        ("Report mode", 580, 365),
        ("Rule-based\nreport", 250, 535),
        ("OpenAI-assisted\nreport", 720, 535),
        ("Streamlit display\nand Markdown download", 1050, 535),
    ]

    box_w, box_h = 260, 120
    for text, x, y in boxes:
        fill = "#EAF4FF" if "Report mode" not in text else "#F4F3FF"
        outline = "#1F4E79" if "Report mode" not in text else "#6941C6"
        draw.rounded_rectangle((x, y, x + box_w, y + box_h), radius=22, fill=fill, outline=outline, width=4)
        lines = text.split("\n")
        line_height = 38
        total_h = line_height * len(lines)
        for idx, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font if len(line) < 17 else small_font)
            tx = x + (box_w - (bbox[2] - bbox[0])) / 2
            ty = y + (box_h - total_h) / 2 + idx * line_height
            draw.text((tx, ty), line, fill="#101828", font=font if len(line) < 17 else small_font)

    def arrow(start, end):
        draw.line((start, end), fill="#1F4E79", width=5)
        ex, ey = end
        sx, sy = start
        if abs(ex - sx) > abs(ey - sy):
            direction = 1 if ex > sx else -1
            points = [(ex, ey), (ex - 18 * direction, ey - 11), (ex - 18 * direction, ey + 11)]
        else:
            direction = 1 if ey > sy else -1
            points = [(ex, ey), (ex - 11, ey - 18 * direction), (ex + 11, ey - 18 * direction)]
        draw.polygon(points, fill="#1F4E79")

    arrow((320, 150), (390, 150))
    arrow((650, 150), (720, 150))
    arrow((980, 150), (1050, 150))
    arrow((1180, 210), (710, 365))
    arrow((690, 485), (380, 535))
    arrow((710, 485), (850, 535))
    arrow((510, 595), (1050, 595))
    arrow((980, 595), (1050, 595))

    image.save(WORKFLOW_PNG)


def configure_document(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(29, 41, 57)

    body = styles["Body Text"]
    body.font.name = "Aptos"
    body._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos")
    body.font.size = Pt(10.5)
    body.paragraph_format.line_spacing = 1.08

    for style_name in ("List Bullet", "List Number"):
        style = styles[style_name]
        style.font.name = "Aptos"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos")
        style.font.size = Pt(10.2)


def add_cover_page(document: Document) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(90)
    run = paragraph.add_run("FinReport Analyst")
    run.bold = True
    run.font.name = "Aptos Display"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos Display")
    run.font.size = Pt(30)
    run.font.color.rgb = ACCENT

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(30)
    run = subtitle.add_run("An AI-Assisted Financial Statement Analysis and Report Generation System")
    run.font.name = "Aptos"
    run.font.size = Pt(14)
    run.font.color.rgb = MUTED

    table = document.add_table(rows=4, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    rows = [
        ("Course Project", "Python for Finance / Auditing"),
        ("Prepared By", "Replace with your group members"),
        ("Project Type", "LLM & Agent Solution Proposal"),
        ("Output", "Financial dashboard, risk flags, and report generator"),
    ]
    for row, (label, value) in zip(table.rows, rows):
        row.cells[0].text = label
        row.cells[1].text = value
        set_cell_width(row.cells[0], 4.0)
        set_cell_width(row.cells[1], 10.5)
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_border(cell)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                for run in paragraph.runs:
                    run.font.size = Pt(10.2)
        set_cell_shading(row.cells[0], LIGHT_BLUE)

    note = document.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note.paragraph_format.space_before = Pt(35)
    run = note.add_run("Generated from docs/project_proposal.md")
    run.italic = True
    run.font.color.rgb = MUTED
    run.font.size = Pt(9.5)

    document.add_section(WD_SECTION.NEW_PAGE)


def add_roles_table(document: Document) -> None:
    table = document.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_grid(table, [4.4, 10.2])
    headers = ["Role", "Responsibility"]
    for idx, header in enumerate(headers):
        cell = table.rows[0].cells[idx]
        cell.text = header
        set_cell_shading(cell, "1F4E79")
        set_cell_border(cell, "1F4E79")
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                run.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
    rows = [
        ("Project Manager", "Coordinates project schedule and final presentation."),
        ("Lead Developer", "Implements Python data processing, Streamlit UI, and report generation."),
        ("Domain Analyst", "Designs financial ratio logic and risk rules."),
        ("QA and Documentation", "Tests sample data and writes the user guide."),
    ]
    for role, responsibility in rows:
        cells = table.add_row().cells
        cells[0].text = role
        cells[1].text = responsibility
        set_cell_width(cells[0], 4.4)
        set_cell_width(cells[1], 10.2)
        for cell in cells:
            set_cell_border(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
    document.add_paragraph()


def add_workflow_image(document: Document) -> None:
    caption = document.add_paragraph("Workflow and Agent Logic")
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(6)
    for run in caption.runs:
        run.bold = True
        run.font.color.rgb = ACCENT

    steps = [
        ("1", "User uploads CSV or Excel", "Financial statement data is provided by the user."),
        ("2", "Data validation and cleaning", "Python checks required columns and normalizes numeric fields."),
        ("3", "Financial ratio calculation", "Deterministic code calculates profitability, liquidity, solvency, growth, and cash-flow metrics."),
        ("4", "Rule-based risk detection", "Explainable thresholds flag liquidity, leverage, profitability, and cash-flow quality risks."),
        ("5", "Report mode", "The user selects either an offline rule-based report or an OpenAI-assisted report."),
        ("6", "Streamlit display and Markdown download", "The dashboard shows charts, risk flags, calculated metrics, and a downloadable report."),
    ]
    table = document.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    headers = ["No.", "Process", "Description"]
    widths = [1.2, 4.3, 9.4]
    set_table_grid(table, widths)
    for idx, header in enumerate(headers):
        cell = table.rows[0].cells[idx]
        cell.text = header
        set_cell_width(cell, widths[idx])
        set_cell_shading(cell, "1F4E79")
        set_cell_border(cell, "1F4E79")
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(0)
            for run in paragraph.runs:
                run.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)

    for step, process, description in steps:
        cells = table.add_row().cells
        values = [step, process, description]
        for idx, value in enumerate(values):
            cells[idx].text = value
            set_cell_width(cells[idx], widths[idx])
            set_cell_border(cells[idx])
            cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if idx == 0:
                set_cell_shading(cells[idx], LIGHT_BLUE)
            for paragraph in cells[idx].paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
                for run in paragraph.runs:
                    run.font.size = Pt(9.5)
    document.add_paragraph()


def convert_markdown(document: Document, markdown: str) -> None:
    lines = markdown.splitlines()
    in_code = False
    code_lines: list[str] = []
    skip_role_bullets = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                code = "\n".join(code_lines)
                if "flowchart TD" in code:
                    add_workflow_image(document)
                else:
                    add_code_block(document, code)
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue

        if in_code:
            code_lines.append(line)
            continue

        if not stripped:
            continue

        if stripped.startswith("# "):
            continue
        if stripped.startswith("## "):
            skip_role_bullets = False
            heading = stripped[3:]
            if heading.startswith("6. Workflow") or heading.startswith("8. Expected"):
                document.add_page_break()
            add_heading(document, heading, 1)
            continue

        if stripped.startswith("- "):
            if skip_role_bullets:
                continue
            add_bullet(document, stripped[2:])
            continue

        add_paragraph(document, stripped)
        if stripped.startswith("**Group Members and Roles:**"):
            add_roles_table(document)
            skip_role_bullets = True


def add_footer(document: Document) -> None:
    for section in document.sections:
        section.footer.is_linked_to_previous = False
        footer = section.footer.paragraphs[0]
        footer.clear()
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = footer.add_run("FinReport Analyst Project Proposal")
        run.font.size = Pt(8.5)
        run.font.color.rgb = MUTED


def build_docx() -> None:
    markdown = SOURCE_MD.read_text(encoding="utf-8")
    document = Document()
    configure_document(document)
    add_cover_page(document)
    convert_markdown(document, markdown)
    add_footer(document)
    OUTPUT_DOCX.parent.mkdir(exist_ok=True)
    document.save(OUTPUT_DOCX)
    print(OUTPUT_DOCX)


if __name__ == "__main__":
    build_docx()
