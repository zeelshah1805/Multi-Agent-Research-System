"""Export research reports to Word (.docx) and PDF."""
from __future__ import annotations

import io
import re
import unicodedata
from datetime import datetime


# ── Shared markdown parser ─────────────────────────────────────────────────────

def _strip_inline_md(text: str) -> str:
    """Remove markdown bold/italic markers, keep readable text."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    return text


def _to_ascii_safe(text: str) -> str:
    """Normalize Unicode to closest ASCII equivalent (for PDF's Latin-1 font)."""
    replacements = {
        '—': '--', '–': '-', '‘': "'", '’': "'",
        '“': '"', '”': '"', '…': '...', '•': '-',
        '·': '-', '→': '->', '←': '<-', ' ': ' ',
    }
    for char, sub in replacements.items():
        text = text.replace(char, sub)
    return unicodedata.normalize('NFKD', text).encode('latin-1', 'replace').decode('latin-1')


def _classify_line(line: str) -> tuple[str, str]:
    """Return (kind, content) for a markdown line."""
    stripped = line.strip()
    if stripped.startswith('#### '):
        return 'h4', stripped[5:]
    if stripped.startswith('### '):
        return 'h3', stripped[4:]
    if stripped.startswith('## '):
        return 'h2', stripped[3:]
    if stripped.startswith('# '):
        return 'h1', stripped[2:]
    if stripped.startswith('- ') or stripped.startswith('* '):
        return 'bullet', stripped[2:]
    if re.match(r'^\d+\.\s', stripped):
        return 'numbered', re.sub(r'^\d+\.\s', '', stripped)
    if stripped.startswith('|'):
        return 'table_row', stripped
    if stripped.startswith('---') or stripped.startswith('==='):
        return 'hr', ''
    if not stripped:
        return 'blank', ''
    return 'para', stripped


# ── Word export ────────────────────────────────────────────────────────────────

def export_to_word(title: str, report: str, query: str) -> bytes:
    """Convert a markdown research report to a formatted .docx file."""
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()

    # ── Page margins ──
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1.2)
        section.right_margin = Inches(1.2)

    # ── Cover block ───
    t = doc.add_heading(title or 'Research Report', level=1)
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.runs[0].font.color.rgb = RGBColor(0x1A, 0x56, 0xDB)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    qr = meta.add_run(f'Query: {query}')
    qr.italic = True
    qr.font.size = Pt(10)
    qr.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)

    date_p = doc.add_paragraph()
    date_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    dr = date_p.add_run(f'Generated {datetime.now().strftime("%B %d, %Y")}')
    dr.font.size = Pt(9)
    dr.font.color.rgb = RGBColor(0x9C, 0xA3, 0xAF)

    doc.add_paragraph()  # spacer

    # ── Body ─────────────────────────────────────────────────────────────────
    lines = report.splitlines()
    pending_table: list[list[str]] = []

    def flush_table():
        if not pending_table:
            return
        max_cols = max(len(r) for r in pending_table)
        tbl = doc.add_table(rows=len(pending_table), cols=max_cols)
        tbl.style = 'Table Grid'
        for ri, row in enumerate(pending_table):
            for ci in range(max_cols):
                cell_text = row[ci] if ci < len(row) else ''
                cell_text = _strip_inline_md(cell_text)
                cell = tbl.cell(ri, ci)
                cell.text = cell_text
                if ri == 0:
                    for run in cell.paragraphs[0].runs:
                        run.bold = True
        doc.add_paragraph()
        pending_table.clear()

    for line in lines:
        kind, content = _classify_line(line)

        if kind != 'table_row' and pending_table:
            flush_table()

        if kind == 'blank':
            continue
        elif kind == 'hr':
            doc.add_paragraph()
        elif kind in ('h1', 'h2', 'h3', 'h4'):
            level = int(kind[1])
            doc.add_heading(_strip_inline_md(content), level=level)
        elif kind == 'bullet':
            p = doc.add_paragraph(style='List Bullet')
            _add_inline_runs(p, content)
        elif kind == 'numbered':
            p = doc.add_paragraph(style='List Number')
            _add_inline_runs(p, content)
        elif kind == 'table_row':
            if re.match(r'^\|[-: |]+\|$', line.strip()):
                pass  # separator row — skip
            else:
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                pending_table.append(cells)
        else:
            p = doc.add_paragraph()
            _add_inline_runs(p, content)

    flush_table()

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _add_inline_runs(paragraph, text: str):
    """Parse inline **bold** and [N] citation markers into Word runs."""
    pattern = re.compile(r'(\*\*[^*]+\*\*|\[\d+\])')
    for part in pattern.split(text):
        if part.startswith('**') and part.endswith('**'):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif re.match(r'^\[\d+\]$', part):
            run = paragraph.add_run(part)
            run.font.superscript = True
        else:
            paragraph.add_run(part)


# ── PDF export ─────────────────────────────────────────────────────────────────

def export_to_pdf(title: str, report: str, query: str) -> bytes:
    """Convert a markdown research report to a formatted PDF file."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    class ResearchPDF(FPDF):
        def header(self):
            if self.page_no() == 1:
                return  # no running header on the cover page
            self.set_font('Helvetica', 'I', 8)
            self.set_text_color(150, 150, 150)
            self.cell(0, 8, _to_ascii_safe(title or 'Research Report'),
                      align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_draw_color(220, 220, 220)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
            self.ln(4)

        def footer(self):
            self.set_y(-15)
            self.set_font('Helvetica', 'I', 8)
            self.set_text_color(150, 150, 150)
            self.cell(0, 10, f'Page {self.page_no()}', align='C')

    pdf = ResearchPDF(orientation='P', unit='mm', format='A4')
    pdf.set_margins(left=20, top=20, right=20)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pw = pdf.w - pdf.l_margin - pdf.r_margin  # usable page width

    def write_block(text, h=6, align='L', wrapmode='WORD'):
        """multi_cell that always advances to the next line and never overflows.

        Falls back to character-level wrapping for unbreakable tokens
        (e.g. long URLs in the Sources list) so nothing gets clipped.
        """
        text = text if text else ' '
        try:
            pdf.multi_cell(pw, h, text, align=align, wrapmode=wrapmode,
                           new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        except Exception:
            pdf.multi_cell(pw, h, text, align=align, wrapmode='CHAR',
                           new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # ── Cover ──────────────────────────────────────────────────────────────
    pdf.ln(4)
    pdf.set_font('Helvetica', 'B', 20)
    pdf.set_text_color(26, 86, 219)
    write_block(_to_ascii_safe(title or 'Research Report'), h=10, align='C')
    pdf.ln(2)

    pdf.set_font('Helvetica', 'I', 10)
    pdf.set_text_color(107, 114, 128)
    write_block(_to_ascii_safe(f'Query: {query}'), h=6, align='C')
    pdf.set_font('Helvetica', 'I', 9)
    write_block(f'Generated {datetime.now().strftime("%B %d, %Y")}', h=6, align='C')
    pdf.ln(6)

    pdf.set_draw_color(200, 200, 200)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    # ── Body ───────────────────────────────────────────────────────────────
    lines = report.splitlines()
    pending_table: list[list[str]] = []

    H_STYLES = {
        'h1': ('B', 16, (26, 86, 219), 8),
        'h2': ('B', 14, (30, 64, 175), 6),
        'h3': ('B', 12, (55, 65, 81), 4),
        'h4': ('B', 11, (75, 85, 99), 3),
    }

    def flush_table():
        """Render the buffered markdown table with fpdf2's auto-wrapping table API."""
        if not pending_table:
            return
        col_count = max(len(r) for r in pending_table)
        # normalize ragged rows to equal column counts
        rows = [r + [''] * (col_count - len(r)) for r in pending_table]

        pdf.set_font('Helvetica', '', 9)
        pdf.set_draw_color(210, 210, 210)
        with pdf.table(
            width=pw,
            text_align='LEFT',
            line_height=6,
            headings_style=__import__('fpdf').fonts.FontFace(
                emphasis='BOLD', color=(31, 41, 55), fill_color=(243, 244, 246)
            ),
        ) as table:
            for ri, row in enumerate(rows):
                trow = table.row()
                for cell in row:
                    pdf.set_text_color(31, 41, 55)
                    trow.cell(_to_ascii_safe(_strip_inline_md(cell)))
        pdf.ln(4)
        pending_table.clear()

    for line in lines:
        kind, content = _classify_line(line)

        if kind != 'table_row' and pending_table:
            flush_table()

        if kind == 'blank':
            pdf.ln(3)
        elif kind == 'hr':
            pdf.set_draw_color(200, 200, 200)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(4)
        elif kind in H_STYLES:
            style, size, color, spacing = H_STYLES[kind]
            pdf.ln(spacing)
            pdf.set_font('Helvetica', style, size)
            pdf.set_text_color(*color)
            write_block(_to_ascii_safe(_strip_inline_md(content)), h=size * 0.55)
            pdf.ln(2)
        elif kind == 'bullet':
            pdf.set_font('Helvetica', '', 10)
            pdf.set_text_color(31, 41, 55)
            safe = _to_ascii_safe(_strip_inline_md(content))
            write_block(f'-  {safe}', h=6)
        elif kind == 'numbered':
            pdf.set_font('Helvetica', '', 10)
            pdf.set_text_color(31, 41, 55)
            safe = _to_ascii_safe(_strip_inline_md(content))
            write_block(f'  {safe}', h=6)
        elif kind == 'table_row':
            if re.match(r'^\|[-: |]+\|$', line.strip()):
                pass  # separator — skip
            else:
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                pending_table.append(cells)
        else:
            pdf.set_font('Helvetica', '', 10)
            pdf.set_text_color(31, 41, 55)
            write_block(_to_ascii_safe(_strip_inline_md(content)), h=6)
            pdf.ln(1)

    flush_table()

    return bytes(pdf.output())
