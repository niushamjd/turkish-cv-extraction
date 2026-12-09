"""PDF -> ordered text lines (the "[i]: ..." input of prompts.py).

1. Text layer via PyMuPDF; pages with (almost) no text go through Tesseract OCR (Turkish).
2. Reading order by recursive XY-cut over line boxes, so the order comes from the geometry and
   not from the PDF's internal stream (which is arbitrary in many real PDFs and absent for OCR).

XY-cut: at each node, split at a vertical gap (columns, left before right) or at horizontal gaps
(bands, top to bottom), then recurse. A vertical gap whose two sides line up row by row is a
table row (dates | content), not a column, so horizontal bands are cut first in that case.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz

from turkish import normalize_pdf_text

MIN_COL_GAP = 5.0    # pt, minimum empty vertical strip between columns
MIN_ROW_GAP = 1.0    # pt, minimum empty horizontal strip between bands
OCR_MIN_CHARS = 20   # pages with fewer extracted characters are OCR'd


@dataclass
class Line:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    size: float = 0.0  # largest font size in the line (headings are larger than body text)

    @property
    def baseline(self) -> float:
        return self.y1


# Word's Symbol-font bullets come out as private-use glyphs (U+F0B7, U+F0A7, ...) on their own line
_ICON_ONLY = re.compile(r"[\ue000-\uf8ff•▪●◦·\-–]+")


def page_lines(page: fitz.Page) -> list[Line]:
    out = []
    data = page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT & ~fitz.TEXT_PRESERVE_LIGATURES)
    for block in data["blocks"]:
        for line in block.get("lines", []):
            text = normalize_pdf_text("".join(s["text"] for s in line["spans"]))
            text = re.sub(r"\s+", " ", text).strip()
            if text and not _ICON_ONLY.fullmatch(text):
                out.append(Line(*line["bbox"], text, max(s["size"] for s in line["spans"])))
    return out


def _gaps(intervals: list[tuple[float, float]], min_gap: float) -> list[tuple[float, float]]:
    """Empty stretches of at least min_gap between the union of the intervals."""
    gaps, end = [], None
    for a, b in sorted(intervals):
        if end is not None and a - end >= min_gap:
            gaps.append((end, a))
        end = b if end is None else max(end, b)
    return gaps


def _body_size(lines: list[Line]) -> float:
    """Median font size plus a small tolerance; anything larger counts as a heading."""
    sizes = sorted(l.size for l in lines)
    return sizes[(len(sizes) - 1) // 2] + 0.5  # lower median: a 2+2 heading/body split counts as body


def _is_table_row_split(left: list[Line], right: list[Line], row_gaps: list[tuple[float, float]]) -> bool:
    """True if the two sides look like cells of repeated table rows (dates | content) rather than
    two columns: most lines of the smaller side share a baseline with the other side, AND at least
    two body bands (not heading bands) have lines on both sides. Two side-by-side lists under
    headings on one baseline ("Skills" | "Languages") have only one such body band."""
    small, big = sorted((left, right), key=len)
    aligned = sum(any(abs(a.baseline - b.baseline) < 2.0 for b in big) for a in small)
    if aligned < 0.6 * len(small):
        return False
    body = _body_size(left + right)
    # Only clear row separations count; 1-2 pt gaps also occur between wrapped lines of one paragraph.
    cuts = [float("-inf")] + [(a + b) / 2 for a, b in row_gaps if b - a >= 3.0] + [float("inf")]
    both = 0
    for lo, hi in zip(cuts, cuts[1:]):
        inside = lambda l: lo <= (l.y0 + l.y1) / 2 < hi  # noqa: E731
        lb, rb = [l for l in left if inside(l)], [l for l in right if inside(l)]
        if lb and rb and any(l.size <= body for l in lb + rb):
            both += 1
    return both >= 2


def _is_label_column(left: list[Line], right: list[Line]) -> bool:
    """True for a Europass-style label column: section names and dates set right-aligned against the
    gutter, each either on the same line (top or baseline) as a content line or on a row of its own (a section
    heading above its content). Such a page is read row by row, not column by column. Sidebars are
    left-aligned and run beside the content, so they do not match."""
    if len(left) < 2 or len(right) < len(left):
        return False
    x1s, x0s = [l.x1 for l in left], [l.x0 for l in left]
    if max(x1s) - min(x1s) > 2.0 or max(x0s) - min(x0s) < 5.0:
        return False
    for a in left:
        beside = [b for b in right if b.y0 < a.y1 - 1 and a.y0 + 1 < b.y1]
        # Smaller date labels sit top-aligned with their entry, so their baselines can differ by 2+ pt.
        if beside and not any(abs(a.baseline - b.baseline) < 2.0 or abs(a.y0 - b.y0) < 2.0 for b in beside):
            return False
    return True


def _merge_heading_bands(bands: list[list[Line]], lines: list[Line]) -> list[list[Line]]:
    """Join a band of side-by-side headings with the band below it when both have a gutter at
    the same x, so "Skills | Languages" headings stay on top of their own column."""
    body = _body_size(lines)
    out: list[list[Line]] = []
    for band in bands:
        prev = out[-1] if out else None
        if prev and all(l.size > body for l in prev):
            g_prev = _gaps([(l.x0, l.x1) for l in prev], MIN_COL_GAP)
            g_this = _gaps([(l.x0, l.x1) for l in band], MIN_COL_GAP)
            if any(a < d and c < b for a, b in g_prev for c, d in g_this):
                out[-1] = prev + band
                continue
        out.append(band)
    return out


def _has_column_split(lines: list[Line], min_lines: int = 10, min_span: float = 0.75) -> bool:
    """True if the lines form two real columns: a gutter, several lines on each side, both sides
    running most of the height (a date | content table under a short heading list does not), and
    not table rows."""
    col_gaps = _gaps([(l.x0, l.x1) for l in lines], MIN_COL_GAP)
    row_gaps = _gaps([(l.y0, l.y1) for l in lines], MIN_ROW_GAP)
    if not col_gaps:
        return False
    a, b = max(col_gaps, key=lambda g: g[1] - g[0])
    cut = (a + b) / 2
    left, right = [l for l in lines if l.x1 <= cut], [l for l in lines if l.x0 >= cut]
    top, bottom = min(l.y0 for l in lines), max(l.y1 for l in lines)
    span = lambda side: (max(l.y1 for l in side) - min(l.y0 for l in side)) / (bottom - top)  # noqa: E731
    return (min(len(left), len(right)) >= min_lines and min(span(left), span(right)) >= min_span
            and not (row_gaps and (_is_table_row_split(left, right, row_gaps) or _is_label_column(left, right))))


def xy_cut(lines: list[Line]) -> list[Line]:
    if len(lines) <= 1:
        return lines
    col_gaps = _gaps([(l.x0, l.x1) for l in lines], MIN_COL_GAP)
    row_gaps = _gaps([(l.y0, l.y1) for l in lines], MIN_ROW_GAP)

    if col_gaps:
        a, b = max(col_gaps, key=lambda g: g[1] - g[0])
        cut = (a + b) / 2
        left = [l for l in lines if l.x1 <= cut]
        right = [l for l in lines if l.x0 >= cut]
        if not (row_gaps and (_is_table_row_split(left, right, row_gaps) or _is_label_column(left, right))):
            # Known limitation: a column that runs longer is read as one column, which is right
            # for sidebars but wrong when full-width sections follow a short side-by-side pair.
            return xy_cut(left) + xy_cut(right)

    if row_gaps and not col_gaps:
        # Two columns under a full-width header: the header bridges the gutter, so there is no column
        # gap at this level, and the small gaps between interleaved column lines would cut the page
        # into strips. Cut only at the widest row gap first when that uncovers real columns below/above.
        a, b = max(row_gaps, key=lambda g: g[1] - g[0])
        cut = (a + b) / 2
        parts = [[l for l in lines if (l.y0 + l.y1) / 2 < cut], [l for l in lines if (l.y0 + l.y1) / 2 >= cut]]
        if any(_has_column_split(p) for p in parts):
            return xy_cut(parts[0]) + xy_cut(parts[1])

    if row_gaps:
        bands, cuts = [], [(a + b) / 2 for a, b in row_gaps]
        bounds = [float("-inf")] + cuts + [float("inf")]
        for lo, hi in zip(bounds, bounds[1:]):
            band = [l for l in lines if lo <= (l.y0 + l.y1) / 2 < hi]
            if band:
                bands.append(band)
        bands = _merge_heading_bands(bands, lines)
        if len(bands) > 1:
            return [l for band in bands for l in xy_cut(band)]

    if col_gaps:  # table row without horizontal gaps: left cell, then right cell
        a, b = max(col_gaps, key=lambda g: g[1] - g[0])
        cut = (a + b) / 2
        return xy_cut([l for l in lines if l.x1 <= cut]) + xy_cut([l for l in lines if l.x0 >= cut])

    return sorted(lines, key=lambda l: (round(l.y0), l.x0))


def extract_lines(pdf_path: str | Path, ocr: bool = True, order: str = "xycut") -> list[str]:
    """Ordered text lines of a PDF. order="stream" keeps PyMuPDF's internal order (for comparison)."""
    lines: list[str] = []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            if ocr and len(page.get_text().strip()) < OCR_MIN_CHARS and page.get_images():
                pl = ocr_page_lines(page)
            else:
                pl = page_lines(page)
            if order == "xycut":
                pl = xy_cut(pl)
            lines += [l.text for l in pl]
    return lines


# ---------------------------------------------------------------- OCR

OCR_DENOISE = 0  # median filter size before OCR (0 = off)
OCR_MIN_CONF = 40  # short words below this Tesseract confidence (0-100) are noise from rules/backgrounds
_EMAIL_AT = re.compile(r"([\w.+-]+)\s?\(?[©®@]\s?([\w-]+(?:\.[\w-]+)+)")
_PERCENT = re.compile(r"»\s?(?=\d)")
_PLUS90 = re.compile(r"(?<![\w+])(?:4\s?|-\s?|\+\s)90(?=\s?\(?[2-5]\d\d\)?[\s-]?\d{3})")  # "+90" read as "490", "4 90", "- 90"
_OCR_BULLET = re.compile(r"^[«»*•▪■◆●oe]{1,2}\s+(?=\S)")


def _clean_ocr_text(text: str) -> str:
    text = _EMAIL_AT.sub(r"\1@\2", text)      # Tesseract reads "@" as "©" / "(©" and adds spaces
    text = _PERCENT.sub("%", text)              # "%40" comes out as "»40"
    text = _PLUS90.sub("+90", text)             # Turkish country code: the "+" is misread
    return _OCR_BULLET.sub("• ", text)        # bullet glyphs come out as "«*", "*", "e", ...


def ocr_page_lines(page: fitz.Page, dpi: int = 300, lang: str = "tur", denoise: int = OCR_DENOISE) -> list[Line]:
    """OCR a page with the Tesseract CLI and rebuild lines from confident words.

    PyMuPDF's built-in OCR hides word confidences; without them, fragments from horizontal
    rules and coloured backgrounds end up as tiny "lines" inside column gutters and break the
    reading order. Needs `brew install tesseract` plus tur.traineddata.
    """
    import csv
    import io
    import subprocess

    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
    png = pix.tobytes("png")
    if denoise:
        from PIL import Image, ImageFilter

        img = Image.open(io.BytesIO(png)).filter(ImageFilter.MedianFilter(denoise))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        png = buf.getvalue()
    try:
        tsv = subprocess.run(["tesseract", "stdin", "stdout", "-l", lang, "--psm", "3", "tsv"],
                             input=png, capture_output=True, check=True).stdout.decode("utf-8")
    except FileNotFoundError as e:
        raise RuntimeError("OCR needs Tesseract: brew install tesseract (+ tur.traineddata)") from e

    scale = 72 / dpi
    groups: dict[tuple, list[dict]] = {}
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] != "5" or not row["text"].strip():
            continue
        # Garbage fragments are short; long low-confidence words (emails, URLs) are usually real.
        if float(row["conf"]) < OCR_MIN_CONF and len(row["text"].strip()) <= 3:
            continue
        key = (row["block_num"], row["par_num"], row["line_num"])
        groups.setdefault(key, []).append(row)

    out = []
    for words in groups.values():
        x0 = min(int(w["left"]) for w in words) * scale
        y0 = min(int(w["top"]) for w in words) * scale
        x1 = max(int(w["left"]) + int(w["width"]) for w in words) * scale
        y1 = max(int(w["top"]) + int(w["height"]) for w in words) * scale
        text = _clean_ocr_text(normalize_pdf_text(" ".join(w["text"] for w in words)))
        if sum(ch.isalnum() for ch in text) < 2 and not text.startswith("•"):
            continue  # stray marks
        heights = sorted(int(w["height"]) for w in words)
        out.append(Line(x0, y0, x1, y1, text, size=heights[len(heights) // 2] * scale))
    return out


if __name__ == "__main__":
    import sys

    for i, line in enumerate(extract_lines(sys.argv[1])):
        print(f"[{i}]: {line}")
