"""Writing an Excel file (.xlsx) with the standard library: a zip of a few XML parts.

Only what our files need: text and numbers, bold, fills, borders, merged cells, frozen headings and printing on one
page's width. Text always goes to the shared strings, so a name like "=1+1" is a word and never a formula, and the
previews on an iPhone show it (they skip strings written straight into the cells)."""

import io
import re
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from xml.sax.saxutils import escape, quoteattr

CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
# Characters XML cannot hold at all; a file with one of them would not open.
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

LINE = "BFC5CC"
STRONG_LINE = "1F2937"


@dataclass(frozen=True)
class Style:
    bold: bool = False
    size: int = 11
    color: str = "000000"
    fill: str = ""  # RRGGBB; "" = none
    align: str = "left"  # left, center, right
    wrap: bool = False
    framed: bool = False  # thin lines around the cell
    top: bool = False  # a strong line above it


@dataclass(frozen=True)
class Cell:
    value: str | float | int | None = None
    style: Style = Style()


@dataclass
class Sheet:
    name: str  # at most 31 characters, without []:*?/\\
    rows: list[list[Cell | None]] = field(default_factory=list)
    widths: Sequence[float] = ()  # of the columns from the first one, in characters
    heights: dict[int, float] = field(default_factory=dict)  # row index -> points
    merged: list[tuple[int, int, int, int]] = field(
        default_factory=list
    )  # first row, first column, last row, last column
    frozen: tuple[int, int] = (0, 0)  # rows at the top and columns at the left that stay in view
    # The first and last heading row (indexes) printed again on every page.
    repeated_rows: tuple[int, int] | None = None
    # At the bottom of every printed page, on the left and in the middle; the page number goes on the right.
    footer: tuple[str, str] | None = None


def column_letters(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def _ref(row: int, column: int) -> str:
    return f"{column_letters(column)}{row + 1}"


class _Styles:
    """Styles of the whole file: each different font, fill, border and their combination is written once."""

    def __init__(self) -> None:
        self.fonts: dict[str, int] = {}
        self.fills: dict[str, int] = {}
        self.borders: dict[str, int] = {}
        self.formats: dict[str, int] = {}
        self._known: dict[Style, int] = {}
        for pattern in ("none", "gray125"):  # Excel expects these two first
            self._place(self.fills, f'<fill><patternFill patternType="{pattern}"/></fill>')
        self.index(Style())

    @staticmethod
    def _place(known: dict[str, int], xml: str) -> int:
        return known.setdefault(xml, len(known))

    def index(self, style: Style) -> int:
        if style not in self._known:
            self._known[style] = self._place(self.formats, self._format(style))
        return self._known[style]

    def _format(self, style: Style) -> str:
        bold = "<b/>" if style.bold else ""
        font = self._place(
            self.fonts,
            f'<font>{bold}<sz val="{style.size}"/><color rgb="FF{style.color}"/><name val="Calibri"/>'
            '<family val="2"/></font>',
        )
        fill = 0
        if style.fill:
            fill = self._place(
                self.fills,
                f'<fill><patternFill patternType="solid"><fgColor rgb="FF{style.fill}"/><bgColor indexed="64"/>'
                "</patternFill></fill>",
            )
        thin = f' style="thin"><color rgb="FF{LINE}"/></' if style.framed else None
        sides = "".join(f"<{side}{thin}{side}>" if thin else f"<{side}/>" for side in ("left", "right"))
        top = f'<top style="thin"><color rgb="FF{STRONG_LINE}"/></top>' if style.top else None
        sides += top or (f"<top{thin}top>" if thin else "<top/>")
        sides += f"<bottom{thin}bottom>" if thin else "<bottom/>"
        border = self._place(self.borders, f"<border>{sides}<diagonal/></border>")
        wrap = ' wrapText="1"' if style.wrap else ""
        return (
            f'<xf numFmtId="0" fontId="{font}" fillId="{fill}" borderId="{border}" xfId="0" applyFont="1" '
            f'applyFill="1" applyBorder="1" applyAlignment="1">'
            f'<alignment horizontal="{style.align}" vertical="center"{wrap}/></xf>'
        )

    def xml(self) -> str:
        def group(tag: str, items: Iterable[str]) -> str:
            items = list(items)
            return f'<{tag} count="{len(items)}">{"".join(items)}</{tag}>'

        return (
            f'{_HEAD}<styleSheet xmlns="{_MAIN}">'
            + group("fonts", self.fonts)
            + group("fills", self.fills)
            + group("borders", self.borders)
            + '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            + group("cellXfs", self.formats)
            + '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
        )


def _text(value: str) -> str:
    return escape(_NOT_XML.sub("", value))


def _sheet_xml(sheet: Sheet, styles: _Styles, strings: dict[str, int], first: bool) -> str:
    rows = []
    for r, row in enumerate(sheet.rows):
        cells = []
        for c, cell in enumerate(row):
            if cell is None:
                continue
            start = f'<c r="{_ref(r, c)}" s="{styles.index(cell.style)}"'
            if cell.value is None or cell.value == "":
                cells.append(f"{start}/>")
            elif isinstance(cell.value, str):
                place = strings.setdefault(_text(cell.value), len(strings))
                cells.append(f'{start} t="s"><v>{place}</v></c>')
            else:
                cells.append(f"{start}><v>{cell.value}</v></c>")
        height = f' ht="{sheet.heights[r]}" customHeight="1"' if r in sheet.heights else ""
        rows.append(f'<row r="{r + 1}"{height}>{"".join(cells)}</row>')

    top, left = sheet.frozen
    pane = ""
    if top or left:
        where = "bottomRight" if top and left else "bottomLeft" if top else "topRight"
        x, y = (f' xSplit="{left}"' if left else ""), (f' ySplit="{top}"' if top else "")
        pane = (
            f'<pane{x}{y} topLeftCell="{_ref(top, left)}" activePane="{where}" state="frozen"/>'
            f'<selection pane="{where}" activeCell="{_ref(top, left)}" sqref="{_ref(top, left)}"/>'
        )
    columns = "".join(
        f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>' for i, width in enumerate(sheet.widths, 1)
    )
    merged = "".join(f'<mergeCell ref="{_ref(a, b)}:{_ref(c, d)}"/>' for a, b, c, d in sheet.merged)
    return (
        f'{_HEAD}<worksheet xmlns="{_MAIN}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>'
        f'<sheetViews><sheetView tabSelected="{int(first)}" workbookViewId="0">{pane}</sheetView></sheetViews>'
        '<sheetFormatPr defaultRowHeight="15"/>'
        + (f"<cols>{columns}</cols>" if columns else "")
        + f"<sheetData>{''.join(rows)}</sheetData>"
        + (f'<mergeCells count="{len(sheet.merged)}">{merged}</mergeCells>' if merged else "")
        + '<pageMargins left="0.4" right="0.4" top="0.4" bottom="0.5" header="0.2" footer="0.2"/>'
        # A4 lying on its side, as wide as the page and as many pages down as it takes.
        '<pageSetup paperSize="9" orientation="landscape" fitToWidth="1" fitToHeight="0"/>'
        + _footer_xml(sheet.footer)  # Excel refuses the file when it stands anywhere but after `pageSetup`
        + "</worksheet>"
    )


FOOTER_PART = 110  # characters of one part: Excel takes at most 255 in the whole footer, codes included


def _footer_xml(footer: tuple[str, str] | None) -> str:
    if footer is None:
        return ""
    left, middle = map(_footer_part, footer)
    return f"<headerFooter><oddFooter>{escape(f'&L{left}&C{middle}&Rstrona &P z &N')}</oddFooter></headerFooter>"


def _footer_part(text: str) -> str:
    """ "&" starts a code there (`&P` = the page, `&N` = how many), so one in a name is written twice."""
    text = _NOT_XML.sub("", text)
    while len(text) + text.count("&") > FOOTER_PART:
        text = text[:-1]
    return text.replace("&", "&&")


def workbook(sheets: Sequence[Sheet]) -> bytes:
    styles, strings = _Styles(), {}
    bodies = [_sheet_xml(sheet, styles, strings, first=i == 0) for i, sheet in enumerate(sheets)]
    numbers = range(1, len(sheets) + 1)
    repeated = "".join(
        f'<definedName name="_xlnm.Print_Titles" localSheetId="{i}">'
        f"{escape(_quoted(sheet.name))}!${sheet.repeated_rows[0] + 1}:${sheet.repeated_rows[1] + 1}</definedName>"
        for i, sheet in enumerate(sheets)
        if sheet.repeated_rows
    )
    listed = "".join(
        f'<sheet name={quoteattr(sheet.name)} sheetId="{n}" r:id="rId{n}"/>'
        for n, sheet in zip(numbers, sheets, strict=True)
    )
    styles_id, strings_id = len(sheets) + 1, len(sheets) + 2
    parts = {
        "[Content_Types].xml": f'{_HEAD}<Types xmlns="{_PACKAGE}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{CONTENT_TYPE}.main+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="{_part_type("worksheet")}"/>'
            for n in numbers
        )
        + f'<Override PartName="/xl/styles.xml" ContentType="{_part_type("styles")}"/>'
        f'<Override PartName="/xl/sharedStrings.xml" ContentType="{_part_type("sharedStrings")}"/></Types>',
        "_rels/.rels": f'{_HEAD}<Relationships xmlns="{_PACKAGE}/relationships">'
        f'<Relationship Id="rId1" Type="{_REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{_HEAD}<workbook xmlns="{_MAIN}" xmlns:r="{_REL}">'
        f"<bookViews><workbookView/></bookViews><sheets>{listed}</sheets>"
        + (f"<definedNames>{repeated}</definedNames>" if repeated else "")
        + "</workbook>",
        "xl/_rels/workbook.xml.rels": f'{_HEAD}<Relationships xmlns="{_PACKAGE}/relationships">'
        + "".join(
            f'<Relationship Id="rId{n}" Type="{_REL}/worksheet" Target="worksheets/sheet{n}.xml"/>' for n in numbers
        )
        + f'<Relationship Id="rId{styles_id}" Type="{_REL}/styles" Target="styles.xml"/>'
        f'<Relationship Id="rId{strings_id}" Type="{_REL}/sharedStrings" Target="sharedStrings.xml"/></Relationships>',
        "xl/styles.xml": styles.xml(),
        "xl/sharedStrings.xml": f'{_HEAD}<sst xmlns="{_MAIN}" uniqueCount="{len(strings)}">'
        + "".join(f'<si><t xml:space="preserve">{text}</t></si>' for text in strings)
        + "</sst>",
        **{f"xl/worksheets/sheet{n}.xml": body for n, body in zip(numbers, bodies, strict=True)},
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as book:
        for name, xml in parts.items():
            book.writestr(name, xml)
    return buffer.getvalue()


def _part_type(part: str) -> str:
    return f"application/vnd.openxmlformats-officedocument.spreadsheetml.{part}+xml"


def _quoted(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"
