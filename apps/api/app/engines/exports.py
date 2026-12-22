"""NAAC / NIRF report (PDF and Excel) and the evidence-only student resume."""

import io
from typing import Any
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

Sheets = dict[str, list[list[Any]]]  # sheet name -> rows, header first
NAVY, AMBER = "#111827", "#B45309"


def _cell(value: Any) -> Any:
    """Stop spreadsheet formula injection from stored text."""
    if isinstance(value, str) and value[:1] in "=+-@\t\r":
        return "'" + value
    return value


def workbook(sheets: Sheets) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append([_cell(v) for v in row])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=NAVY[1:])
        for i, column in enumerate(zip(*rows, strict=True), 1):
            width = max(len(str(v)) for v in column) + 3
            sheet.column_dimensions[get_column_letter(i)].width = min(width, 60)
        sheet.freeze_panes = "A2"
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], alignment=0, fontSize=20, leading=25),
        "h": ParagraphStyle("h", parent=base["Heading2"], textColor=AMBER, spaceBefore=10),
        "p": ParagraphStyle("p", parent=base["BodyText"], fontSize=9.5, leading=13.5),
        "small": ParagraphStyle("s", parent=base["BodyText"], fontSize=8, textColor="#4B5563"),
        "cell": ParagraphStyle("c", parent=base["BodyText"], fontSize=8.5, leading=11),
    }


def _build(story: list[Any], title: str) -> bytes:
    buffer = io.BytesIO()
    margin = 18 * mm
    SimpleDocTemplate(
        buffer, pagesize=A4, title=title, author="VeriPlace",
        leftMargin=margin, rightMargin=margin, topMargin=margin, bottomMargin=margin,
    ).build(story)  # fmt: skip
    return buffer.getvalue()


def report_pdf(college: str, generated: str, notes: list[str], sheets: Sheets) -> bytes:
    st = _styles()
    story: list[Any] = [
        Paragraph("NAAC / NIRF Placement Summary", st["title"]),
        Paragraph(f"{escape(college)}. Generated {generated}.", st["p"]),
    ]
    story += [Paragraph(escape(n), st["small"]) for n in notes]
    for title, rows in sheets.items():
        story.append(Paragraph(escape(title), st["h"]))
        body = [[Paragraph(escape(str(v)), st["cell"]) for v in row] for row in rows[1:]]
        table = Table(
            [rows[0], *body], repeatRows=1, colWidths=[174 * mm / len(rows[0])] * len(rows[0])
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story += [table, Spacer(1, 6)]
    return _build(story, "NAAC / NIRF Placement Summary")


def resume_pdf(profile: dict[str, Any], role: str | None) -> bytes:
    """Lists only verified and evidence-linked skills, each marked as what it is."""
    st = _styles()

    def skills(state: str) -> list[dict[str, Any]]:
        return [s for s in profile["skills"] if s["state"] == state]

    story: list[Any] = [
        Paragraph(escape(profile["name"]), st["title"]),
        Paragraph(
            escape(
                f"{profile['branch']}, class of {profile['graduation_year']}. "
                f"{profile['college']}. CGPA {profile['cgpa']:.2f}."
            ),
            st["p"],
        ),
    ]
    if role:
        story.append(Paragraph(f"Prepared for: {escape(role)}", st["p"]))
    story.append(Paragraph("Verified skills", st["h"]))
    for s in skills("VERIFIED"):
        text = (
            f"<b>{escape(s['name'])}</b>: {escape(s['evidence_label'])}, valid to {s['expires']}."
        )
        story.append(Paragraph(text, st["p"]))
    if not skills("VERIFIED"):
        story.append(Paragraph("None yet.", st["p"]))
    if skills("EVIDENCE_LINKED"):
        story.append(Paragraph("Evidence linked, not yet verified", st["h"]))
        names = ", ".join(s["name"] for s in skills("EVIDENCE_LINKED"))
        story.append(Paragraph(escape(names), st["p"]))
    story += [
        Paragraph("Practice", st["h"]),
        Paragraph(
            f"{profile['projects_count']} projects and {profile['leetcode_solved']} LeetCode "
            "problems (self-reported).",
            st["p"],
        ),
        Spacer(1, 10),
        Paragraph("Built from the student's VeriPlace skill graph.", st["small"]),
    ]
    return _build(story, f"Resume - {profile['name']}")
