"""Вспомогательные функции оформления пояснительной записки."""
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Times New Roman"
MONO = "Consolas"
NAVY = RGBColor(0x17, 0x23, 0x3F)
BLACK = RGBColor(0, 0, 0)


def _set_run_font(run, name=FONT, size=None, bold=None, color=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:cs"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def _shade(cell_or_paragraph, fill):
    if hasattr(cell_or_paragraph, "_tc"):
        pr = cell_or_paragraph._tc.get_or_add_tcPr()
    else:
        pr = cell_or_paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pr.append(shd)


class ReportBuilder:
    def __init__(self, path):
        self.path = path
        self.doc = Document()
        self.table_no = 0
        self.figure_no = 0
        self._setup_page()
        self._setup_styles()

    # ---------- настройка документа ----------
    def _setup_page(self):
        section = self.doc.sections[0]
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.left_margin = Cm(3)
        section.right_margin = Cm(1.5)
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.different_first_page_header_footer = True
        self._add_page_number(section)

    def _add_page_number(self, section):
        footer = section.footer
        paragraph = footer.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), "PAGE")
        run = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        rfonts = OxmlElement("w:rFonts")
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(attr), FONT)
        rpr.append(rfonts)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "24")
        rpr.append(sz)
        run.append(rpr)
        text = OxmlElement("w:t")
        text.text = "1"
        run.append(text)
        fld.append(run)
        paragraph._p.append(fld)

    def _setup_styles(self):
        styles = self.doc.styles

        normal = styles["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(14)
        normal.font.color.rgb = BLACK
        rpr = normal.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(attr), FONT)
        pf = normal.paragraph_format
        pf.line_spacing = 1.5
        pf.first_line_indent = Cm(1.25)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        h1 = styles["Heading 1"]
        h1.font.name = FONT
        h1.font.size = Pt(16)
        h1.font.bold = True
        h1.font.color.rgb = NAVY
        h1.paragraph_format.first_line_indent = Cm(0)
        h1.paragraph_format.space_before = Pt(0)
        h1.paragraph_format.space_after = Pt(18)
        h1.paragraph_format.line_spacing = 1.5
        h1.paragraph_format.keep_with_next = True
        h1.paragraph_format.page_break_before = True
        h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        h1_rpr = h1.element.get_or_add_rPr()
        h1_fonts = h1_rpr.find(qn("w:rFonts"))
        if h1_fonts is None:
            h1_fonts = OxmlElement("w:rFonts")
            h1_rpr.append(h1_fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            h1_fonts.set(qn(attr), FONT)

        h2 = styles["Heading 2"]
        h2.font.name = FONT
        h2.font.size = Pt(14)
        h2.font.bold = True
        h2.font.color.rgb = NAVY
        h2.paragraph_format.first_line_indent = Cm(1.25)
        h2.paragraph_format.space_before = Pt(12)
        h2.paragraph_format.space_after = Pt(6)
        h2.paragraph_format.line_spacing = 1.5
        h2.paragraph_format.keep_with_next = True
        h2.paragraph_format.page_break_before = False
        h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        h2_rpr = h2.element.get_or_add_rPr()
        h2_fonts = h2_rpr.find(qn("w:rFonts"))
        if h2_fonts is None:
            h2_fonts = OxmlElement("w:rFonts")
            h2_rpr.append(h2_fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            h2_fonts.set(qn(attr), FONT)

    # ---------- титульный лист ----------
    def _centered(self, text, size=14, bold=False, before=0, after=0):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(text)
        _set_run_font(run, size=size, bold=bold)
        return p

    def title_page(self):
        self._centered("[Наименование образовательной организации]", size=12)
        self._centered("[Факультет / институт]", size=12)
        self._centered("[Кафедра]", size=12)
        for _ in range(5):
            self.doc.add_paragraph()
        self._centered("КУРСОВАЯ РАБОТА", size=20, bold=True)
        self._centered("по дисциплине «[Наименование дисциплины]»", size=14, before=6)
        self.doc.add_paragraph()
        self._centered("на тему:", size=14)
        self._centered(
            "«Система разграничения ответственности Data Owner и Data Steward "
            "в проектной организации»",
            size=16,
            bold=True,
            before=6,
        )
        for _ in range(4):
            self.doc.add_paragraph()

        info = [
            "Выполнил(а): студент(ка) группы [номер группы]",
            "[Фамилия Имя Отчество]",
            "",
            "Руководитель: [учёная степень, звание]",
            "[Фамилия Имя Отчество]",
        ]
        for line in info:
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.left_indent = Cm(8)
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.15
            run = p.add_run(line)
            _set_run_font(run, size=13)

        for _ in range(4):
            self.doc.add_paragraph()
        self._centered("[Город] — 2026", size=14)

        self.doc.add_page_break()

    def toc(self):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(18)
        run = p.add_run("СОДЕРЖАНИЕ")
        _set_run_font(run, size=16, bold=True, color=NAVY)

        placeholder = self.doc.add_paragraph()
        placeholder.paragraph_format.first_line_indent = Cm(0)
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), 'TOC \\o "1-2" \\h \\z \\u')
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = "Оглавление будет построено после обновления полей (Ctrl+A, затем F9)."
        r.append(t)
        fld.append(r)
        placeholder._p.append(fld)

        settings = self.doc.settings.element
        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        settings.append(update)

    # ---------- блоки ----------
    def h1(self, text):
        p = self.doc.add_paragraph(style="Heading 1")
        run = p.add_run(text)
        _set_run_font(run, size=16, bold=True, color=NAVY)

    def h2(self, text):
        p = self.doc.add_paragraph(style="Heading 2")
        run = p.add_run(text)
        _set_run_font(run, size=14, bold=True, color=NAVY)

    def p(self, text, first_indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=14):
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(1.25) if first_indent else Cm(0)
        paragraph.paragraph_format.alignment = align
        paragraph.paragraph_format.line_spacing = 1.5
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run(text)
        _set_run_font(run, size=size)

    def ref(self, text):
        self.p(text, first_indent=False, align=WD_ALIGN_PARAGRAPH.LEFT)

    def bullets(self, items):
        for item in items:
            paragraph = self.doc.add_paragraph(style="List Bullet")
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.left_indent = Cm(1.25)
            paragraph.paragraph_format.line_spacing = 1.5
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            run = paragraph.add_run(item)
            _set_run_font(run, size=14)

    def numbers(self, items):
        for i, item in enumerate(items, start=1):
            paragraph = self.doc.add_paragraph()
            paragraph.paragraph_format.first_line_indent = Cm(1.25)
            paragraph.paragraph_format.line_spacing = 1.5
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            run = paragraph.add_run(f"{i}. {item}")
            _set_run_font(run, size=14)

    def table(self, headers, rows, widths=None, caption=None, font_size=11):
        if caption:
            self.table_no += 1
            cap = self.doc.add_paragraph()
            cap.paragraph_format.first_line_indent = Cm(0)
            cap.paragraph_format.space_before = Pt(8)
            cap.paragraph_format.space_after = Pt(4)
            cap.paragraph_format.keep_with_next = True
            cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = cap.add_run(f"Таблица {self.table_no} — {caption}")
            _set_run_font(run, size=12)

        table = self.doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False

        header_cells = table.rows[0].cells
        for i, header in enumerate(headers):
            cell = header_cells[i]
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.line_spacing = 1.0
            paragraph.paragraph_format.space_after = Pt(0)
            run = paragraph.add_run(header)
            _set_run_font(run, size=font_size, bold=True)
            _shade(cell, "E8EDF7")

        tr_pr = table.rows[0]._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)

        for row in rows:
            cells = table.add_row().cells
            for i, value in enumerate(row):
                cell = cells[i]
                cell.text = ""
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.first_line_indent = Cm(0)
                paragraph.paragraph_format.line_spacing = 1.0
                paragraph.paragraph_format.space_after = Pt(0)
                run = paragraph.add_run(str(value))
                _set_run_font(run, size=font_size)

        if widths:
            for i, width in enumerate(widths):
                for row in table.rows:
                    row.cells[i].width = Cm(width)

        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.first_line_indent = Cm(0)
        spacer.paragraph_format.space_after = Pt(0)
        spacer.paragraph_format.line_spacing = 1.0
        run = spacer.add_run("")
        _set_run_font(run, size=6)

    def figure(self, path, caption, width_cm=16):
        paragraph = self.doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.space_before = Pt(8)
        paragraph.paragraph_format.space_after = Pt(4)
        paragraph.paragraph_format.keep_with_next = True
        paragraph.add_run().add_picture(path, width=Cm(width_cm))

        self.figure_no += 1
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.first_line_indent = Cm(0)
        cap.paragraph_format.space_after = Pt(10)
        run = cap.add_run(f"Рисунок {self.figure_no} — {caption}")
        _set_run_font(run, size=12)

    def code(self, text, size=9):
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.left_indent = Cm(0.4)
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.space_before = Pt(4)
        paragraph.paragraph_format.space_after = Pt(8)
        _shade(paragraph, "F4F6F9")

        lines = text.strip("\n").split("\n")
        paragraph.paragraph_format.keep_together = len(lines) <= 45
        for i, line in enumerate(lines):
            run = paragraph.add_run(line)
            _set_run_font(run, name=MONO, size=size)
            if i < len(lines) - 1:
                run.add_break()

    def code_file(self, path, max_lines=None, size=9):
        with open(path, "r", encoding="utf-8") as handle:
            content = handle.read()
        if max_lines:
            content = "\n".join(content.split("\n")[:max_lines])
        self.code(content, size=size)

    def page_break(self):
        self.doc.add_page_break()

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.doc.save(self.path)
