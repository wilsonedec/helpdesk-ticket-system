"""CSV and PDF exports. Both take a list of column headers and a list of rows of text.

The PDF is written by hand (no extra library to install). It is a plain table: a title, the header row,
and the rows, with the header repeated on every page and a page number at the bottom.
"""
import csv
import io
from datetime import datetime

PAGE_WIDTH, PAGE_HEIGHT = 842, 595          # A4 landscape, in points
MARGIN = 36
ROW_HEIGHT = 18
FONT_SIZE = 9
CELL_PADDING = 4

# Width of each character in Helvetica, in 1/1000 of the font size (characters 32 to 126).
_HELVETICA = [
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
]


def rows_to_csv(headers, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue()


def _clean(text):
    """Keep only what the PDF font can show (Latin-1). Other characters become '?'."""
    text = "".join(c if c >= " " and c != "\x7f" else " " for c in str(text))
    return text.encode("cp1252", "replace").decode("cp1252")


def _width(text, size, bold=False):
    total = 0
    for c in text:
        code = ord(c)
        total += _HELVETICA[code - 32] if 32 <= code <= 126 else 556
    return total * size / 1000 * (1.06 if bold else 1)


def _fit(text, limit, size, bold=False):
    """Cut the text (and add '...') so it fits in `limit` points."""
    text = _clean(text)
    if _width(text, size, bold) <= limit:
        return text
    while text and _width(text + "...", size, bold) > limit:
        text = text[:-1]
    return text + "..."


def _escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _text(x, y, text, size=FONT_SIZE, bold=False, gray=0.0):
    data = _escape(text).encode("cp1252", "replace")
    font = "F2" if bold else "F1"
    return (b"%.2f g BT /%s %d Tf %.2f %.2f Td (" % (gray, font.encode(), size, x, y)) + data + b") Tj ET\n"


def _line(x1, x2, y, gray=0.85):
    return b"%.2f G 0.5 w %.2f %.2f m %.2f %.2f l S\n" % (gray, x1, y, x2, y)


class _PdfFile:
    """Collects numbered objects and writes them with the table of positions a PDF needs."""

    def __init__(self):
        self.bodies = []

    def add(self, body=None):
        self.bodies.append(body)
        return len(self.bodies)

    def render(self):
        """Write the whole PDF file as bytes: every object, the table of positions and the trailer."""
        out = bytearray(b"%PDF-1.4\n")
        offsets = []
        for number, body in enumerate(self.bodies, start=1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(self.bodies) + 1)
        for offset in offsets:
            out += b"%010d 00000 n \n" % offset
        out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(self.bodies) + 1, xref)
        return bytes(out)


USABLE_WIDTH = PAGE_WIDTH - 2 * MARGIN
FOOTER_SPACE = MARGIN + 22                          # room for the page number at the bottom
TITLE_SPACE = 44                                    # room for the title on the first page


def _column_positions(weights):
    """Where each column starts and how wide it is. `weights` says how wide each column is compared with the others."""
    widths = [USABLE_WIDTH * w / sum(weights) for w in weights]
    starts = [MARGIN]
    for width in widths[:-1]:
        starts.append(starts[-1] + width)
    return starts, widths


def _draw_page(first_page, title, subtitle, headers, rows, start, starts, widths):
    """The drawing commands of one page, and the index of the first row that did not fit on it."""
    top = PAGE_HEIGHT - MARGIN - (TITLE_SPACE if first_page else 0)
    ops = []
    if first_page:
        ops.append(_text(MARGIN, PAGE_HEIGHT - MARGIN - 14, _fit(title, USABLE_WIDTH, 16, True), 16, True))
        ops.append(_text(MARGIN, PAGE_HEIGHT - MARGIN - 30, _fit(subtitle, USABLE_WIDTH, 9), 9, False, 0.4))
    ops.append(b"0.93 g %.2f %.2f %.2f %.2f re f\n" % (MARGIN, top - ROW_HEIGHT, USABLE_WIDTH, ROW_HEIGHT))      # the header row
    for x, width, header in zip(starts, widths, headers):
        ops.append(_text(x + CELL_PADDING, top - 12, _fit(header, width - 2 * CELL_PADDING, FONT_SIZE, True), FONT_SIZE, True))
    y = top - ROW_HEIGHT
    index = start
    while index < len(rows) and y - ROW_HEIGHT >= FOOTER_SPACE:
        ops.append(_line(MARGIN, MARGIN + USABLE_WIDTH, y))
        for x, width, cell in zip(starts, widths, rows[index]):
            ops.append(_text(x + CELL_PADDING, y - 12, _fit(cell, width - 2 * CELL_PADDING, FONT_SIZE)))
        y -= ROW_HEIGHT
        index += 1
    ops.append(_line(MARGIN, MARGIN + USABLE_WIDTH, y))
    if not rows:
        ops.append(_text(MARGIN + CELL_PADDING, y - 14, "No records.", FONT_SIZE, False, 0.4))
    return ops, index


def _paginate(title, subtitle, headers, rows, weights):
    """All the pages of the table. Each page is a list of drawing commands."""
    starts, widths = _column_positions(weights)
    pages = []
    next_row = 0
    while True:
        ops, next_row = _draw_page(not pages, title, subtitle, headers, rows, next_row, starts, widths)
        pages.append(ops)
        if next_row >= len(rows):
            return pages


def _write_pdf(pages):
    """Put the pages into a PDF file: the two fonts, the page numbers at the bottom, and the table of positions."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    pdf = _PdfFile()
    catalog = pdf.add()
    page_tree = pdf.add()
    regular = pdf.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    bold = pdf.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    page_numbers = []
    for number, ops in enumerate(pages, start=1):
        label = f"Page {number} of {len(pages)}"
        ops.append(_text(MARGIN, MARGIN, f"Generated {stamp}", 8, False, 0.4))
        ops.append(_text(PAGE_WIDTH - MARGIN - _width(label, 8), MARGIN, label, 8, False, 0.4))
        stream = b"".join(ops)
        content = pdf.add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        page_numbers.append(pdf.add(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> "
            b"/Contents %d 0 R >>" % (page_tree, PAGE_WIDTH, PAGE_HEIGHT, regular, bold, content)))
    kids = b" ".join(b"%d 0 R" % n for n in page_numbers)
    pdf.bodies[page_tree - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(page_numbers))
    pdf.bodies[catalog - 1] = b"<< /Type /Catalog /Pages %d 0 R >>" % page_tree
    return pdf.render()


def rows_to_pdf(title, subtitle, headers, rows, weights):
    """Build a PDF table. `weights` says how wide each column is compared with the others."""
    return _write_pdf(_paginate(title, subtitle, headers, rows, weights))
