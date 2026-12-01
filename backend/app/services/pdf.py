"""PDF documents: payment receipts (RSW 3.1.5) and report tables (RSW 8.1.3)."""
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from .formatting import fdatetime

BRAND = (190, 30, 45)
NEXT_LINE = {'new_x': XPos.LMARGIN, 'new_y': YPos.NEXT}


class _Doc(FPDF):
    def __init__(self, title: str, subtitle: str = '', landscape: bool = False):
        super().__init__(orientation='L' if landscape else 'P', format='A4')
        self.title_text, self.subtitle = title, subtitle
        self.set_auto_page_break(True, margin=15)
        self.add_page()

    def header(self):
        self.set_fill_color(*BRAND)
        self.rect(0, 0, self.w, 4, 'F')
        self.set_y(10)
        self.set_font('Helvetica', 'B', 16)
        self.cell(0, 8, 'SquatGym Manager', **NEXT_LINE)
        self.set_font('Helvetica', 'B', 12)
        self.cell(0, 7, self.title_text, **NEXT_LINE)
        if self.subtitle:
            self.set_font('Helvetica', '', 9)
            self.set_text_color(90)
            self.cell(0, 5, self.subtitle, **NEXT_LINE)
            self.set_text_color(0)
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font('Helvetica', '', 8)
        self.set_text_color(120)
        self.cell(0, 5, f'Página {self.page_no()}', align='C')


def _safe(text) -> str:
    # The core PDF fonts only cover Latin-1.
    return str(text if text is not None else '').encode('latin-1', 'replace').decode('latin-1')


def receipt(number: int, member: str, dni: str, period: str, amount: str, method: str, paid_at, branch: str,
            registered_by: str, voided: bool, extra: list[tuple[str, str]] = ()) -> bytes:
    doc = _Doc(f'Comprobante de pago N.º {number:06d}', f'Emitido el {fdatetime(paid_at)} en {branch}')
    rows = [('Socio', member), ('DNI', dni), ('Período', period), ('Importe', amount), ('Medio de pago', method),
            ('Registrado por', registered_by), *extra]
    for label, value in rows:
        doc.set_font('Helvetica', 'B', 11)
        doc.cell(45, 9, _safe(label))
        doc.set_font('Helvetica', '', 11)
        doc.cell(0, 9, _safe(value), **NEXT_LINE)
    if voided:
        doc.ln(6)
        doc.set_text_color(*BRAND)
        doc.set_font('Helvetica', 'B', 20)
        doc.cell(0, 12, 'ANULADO', align='C')
    return bytes(doc.output())


def table(title: str, subtitle: str, columns: list[str], rows: list[list], widths: list[float] | None = None,
          totals: list | None = None, emphasis: list[int] | None = None) -> bytes:
    """emphasis: indexes of the rows printed in bold (the subtotals of a grouped report)."""
    bold = set(emphasis or [])
    landscape = len(columns) > 6
    doc = _Doc(title, subtitle, landscape)
    usable = doc.w - doc.l_margin - doc.r_margin
    widths = widths or [usable / len(columns)] * len(columns)
    scale = usable / sum(widths)
    widths = [w * scale for w in widths]

    def head():
        doc.set_font('Helvetica', 'B', 9)
        doc.set_fill_color(235)
        for col, w in zip(columns, widths):
            doc.cell(w, 7, _safe(col), border=1, fill=True)
        doc.ln()

    head()
    doc.set_font('Helvetica', '', 8.5)
    for index, row in enumerate(rows):
        if doc.get_y() > doc.h - 22:
            doc.add_page()
            head()
        doc.set_font('Helvetica', 'B' if index in bold else '', 8.5)
        for value, w in zip(row, widths):
            doc.cell(w, 6, _safe(value)[:int(w / 1.7)], border=1)
        doc.ln()
    if totals:
        doc.set_font('Helvetica', 'B', 9)
        for value, w in zip(totals, widths):
            doc.cell(w, 7, _safe(value), border=1)
        doc.ln()
    if not rows:
        doc.set_font('Helvetica', 'I', 9)
        doc.cell(0, 8, 'Sin datos para los filtros elegidos.')
    return bytes(doc.output())
