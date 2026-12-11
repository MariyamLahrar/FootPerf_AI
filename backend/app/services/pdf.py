"""Generateur PDF minimal (texte, tableaux simples) sans dependance externe.

Utilise les polices standard Helvetica en encodage WinAnsi : les accents francais sont pris en
charge. Suffisant pour des rapports textuels sobres.
"""
from dataclasses import dataclass, field

PAGE_WIDTH, PAGE_HEIGHT = 595, 842  # A4 en points
MARGIN = 48


def _escape(text: str) -> bytes:
    encoded = text.encode("cp1252", errors="replace")
    return encoded.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _text_width(text: str, size: float) -> float:
    return len(text) * size * 0.5  # approximation suffisante pour Helvetica


@dataclass
class PdfDocument:
    title: str
    pages: list[list[bytes]] = field(default_factory=list)
    _y: float = 0

    def __post_init__(self) -> None:
        self._new_page()

    # ------------------------------------------------------------------ primitives
    def _new_page(self) -> None:
        self.pages.append([])
        self._y = PAGE_HEIGHT - MARGIN

    def _ensure_space(self, height: float) -> None:
        if self._y - height < MARGIN + 20:
            self._new_page()

    def _draw(self, command: bytes) -> None:
        self.pages[-1].append(command)

    def text(self, x: float, y: float, value: str, size: float = 10, bold: bool = False, color=(0.06, 0.09, 0.16)) -> None:
        font = b"/F2" if bold else b"/F1"
        r, g, b = color
        self._draw(
            b"BT %s %.1f Tf %.3f %.3f %.3f rg %.1f %.1f Td (" % (font, size, r, g, b, x, y)
            + _escape(value)
            + b") Tj ET"
        )

    def rect(self, x: float, y: float, width: float, height: float, color) -> None:
        r, g, b = color
        self._draw(b"%.3f %.3f %.3f rg %.1f %.1f %.1f %.1f re f" % (r, g, b, x, y, width, height))

    # ------------------------------------------------------------------ blocs
    def header(self, title: str, subtitle: str) -> None:
        self.rect(0, PAGE_HEIGHT - 92, PAGE_WIDTH, 92, (0.06, 0.09, 0.16))
        self.rect(MARGIN, PAGE_HEIGHT - 70, 6, 30, (0.06, 0.73, 0.51))
        self.text(MARGIN + 16, PAGE_HEIGHT - 52, title, 18, bold=True, color=(1, 1, 1))
        self.text(MARGIN + 16, PAGE_HEIGHT - 68, subtitle, 9, color=(0.8, 0.84, 0.9))
        self._y = PAGE_HEIGHT - 122

    def heading(self, value: str) -> None:
        self._ensure_space(40)
        self._y -= 10
        self.text(MARGIN, self._y, value, 12, bold=True)
        self.rect(MARGIN, self._y - 6, PAGE_WIDTH - 2 * MARGIN, 0.8, (0.06, 0.73, 0.51))
        self._y -= 22

    def paragraph(self, value: str, size: float = 9.5) -> None:
        max_chars = int((PAGE_WIDTH - 2 * MARGIN) / (size * 0.5))
        words, line = value.split(), ""
        for word in words:
            if len(line) + len(word) + 1 > max_chars:
                self._ensure_space(size + 4)
                self.text(MARGIN, self._y, line, size, color=(0.2, 0.25, 0.33))
                self._y -= size + 4
                line = word
            else:
                line = f"{line} {word}".strip()
        if line:
            self._ensure_space(size + 4)
            self.text(MARGIN, self._y, line, size, color=(0.2, 0.25, 0.33))
            self._y -= size + 4
        self._y -= 4

    def key_values(self, pairs: list[tuple[str, str]], columns: int = 3) -> None:
        width = (PAGE_WIDTH - 2 * MARGIN) / columns
        for index in range(0, len(pairs), columns):
            self._ensure_space(34)
            for column, (label, value) in enumerate(pairs[index : index + columns]):
                x = MARGIN + column * width
                self.text(x, self._y, label.upper(), 7, bold=True, color=(0.39, 0.45, 0.55))
                self.text(x, self._y - 14, value, 11, bold=True)
            self._y -= 34

    def table(self, headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
        total = sum(widths)
        scale = (PAGE_WIDTH - 2 * MARGIN) / total
        widths = [w * scale for w in widths]

        def draw_header() -> None:
            self.rect(MARGIN, self._y - 5, PAGE_WIDTH - 2 * MARGIN, 18, (0.95, 0.96, 0.98))
            x = MARGIN + 4
            for title, width in zip(headers, widths, strict=True):
                self.text(x, self._y, title, 7.5, bold=True, color=(0.39, 0.45, 0.55))
                x += width
            self._y -= 18

        self._ensure_space(40)
        draw_header()
        if not rows:
            self.text(MARGIN + 4, self._y, "Aucune donnee enregistree.", 9, color=(0.58, 0.64, 0.72))
            self._y -= 18
            return
        for row in rows:
            if self._y - 16 < MARGIN + 20:
                self._new_page()
                draw_header()
            x = MARGIN + 4
            for value, width in zip(row, widths, strict=True):
                max_chars = max(3, int(width / (8.5 * 0.5)) - 1)
                cell = value if len(value) <= max_chars else value[: max_chars - 1] + "…"
                self.text(x, self._y, cell, 8.5)
                x += width
            self.rect(MARGIN, self._y - 5, PAGE_WIDTH - 2 * MARGIN, 0.4, (0.89, 0.91, 0.94))
            self._y -= 16
        self._y -= 6

    def bar_chart(self, title: str, labels: list[str], values: list[float | None], unit: str = "",
                  color=(0.06, 0.73, 0.51), reference: float | None = None) -> None:
        """Histogramme horizontal vectoriel ; une valeur absente est affichee « — » (pas de barre)."""
        if not labels:
            return
        row_height = 14
        height = 24 + row_height * len(labels)
        self._ensure_space(height + 10)
        self.text(MARGIN, self._y, title, 9.5, bold=True, color=(0.2, 0.25, 0.33))
        self._y -= 16
        label_width, value_width = 150, 60
        area = PAGE_WIDTH - 2 * MARGIN - label_width - value_width
        present = [v for v in values if v is not None]
        top = max([*present, reference or 0, 1e-9])
        for label, value in zip(labels, values, strict=True):
            short = label if len(label) <= 30 else label[:29] + "…"
            self.text(MARGIN, self._y, short, 8, color=(0.2, 0.25, 0.33))
            self.rect(MARGIN + label_width, self._y - 3, area, 9, (0.95, 0.96, 0.98))
            if value is not None and value > 0:
                self.rect(MARGIN + label_width, self._y - 3, max(1.5, area * value / top), 9, color)
            shown = "—" if value is None else (f"{value:g}" if isinstance(value, float) else str(value))
            self.text(MARGIN + label_width + area + 6, self._y - 1, f"{shown}{unit if value is not None else ''}", 8, bold=True)
            self._y -= row_height
        if reference is not None:
            x = MARGIN + label_width + area * reference / top
            self.rect(x, self._y + 10, 0.8, row_height * len(labels), (0.94, 0.27, 0.27))
        self._y -= 8

    # ------------------------------------------------------------------ export
    def render(self, footer: str) -> bytes:
        objects: list[bytes] = []

        def add(obj: bytes) -> int:
            objects.append(obj)
            return len(objects)

        catalog_id = add(b"")  # rempli plus tard
        pages_id = add(b"")
        font_regular = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        font_bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        page_ids = []
        count = len(self.pages)
        for number, commands in enumerate(self.pages, start=1):
            footer_text = f"{footer}  -  page {number}/{count}"
            footer_cmd = (
                b"BT /F1 7.5 Tf 0.58 0.64 0.72 rg %.1f %.1f Td (" % (MARGIN, 26) + _escape(footer_text) + b") Tj ET"
            )
            stream = b"\n".join([*commands, footer_cmd])
            content_id = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
            page_ids.append(
                add(
                    b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                    b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> >>"
                    % (pages_id, PAGE_WIDTH, PAGE_HEIGHT, content_id, font_regular, font_bold)
                )
            )
        objects[catalog_id - 1] = b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id
        kids = b" ".join(b"%d 0 R" % page_id for page_id in page_ids)
        objects[pages_id - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, count)
        info_id = add(b"<< /Title (" + _escape(self.title) + b") /Producer (FootPerf AI) >>")

        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for index, obj in enumerate(objects, start=1):
            offsets.append(len(output))
            output += b"%d 0 obj\n" % index + obj + b"\nendobj\n"
        xref = len(output)
        output += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
        for offset in offsets:
            output += b"%010d 00000 n \n" % offset
        output += b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
            len(objects) + 1, catalog_id, info_id, xref,
        )
        return bytes(output)
