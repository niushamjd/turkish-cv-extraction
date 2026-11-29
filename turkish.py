"""Turkish-aware string helpers (shared by the generator and the evaluation)."""

from __future__ import annotations

import unicodedata

_UPPER = str.maketrans({"i": "İ", "ı": "I"})
_LOWER = str.maketrans({"İ": "i", "I": "ı"})
_ASCII = str.maketrans({
    "ç": "c", "Ç": "C", "ğ": "g", "Ğ": "G", "ı": "i", "İ": "I",
    "ö": "o", "Ö": "O", "ş": "s", "Ş": "S", "ü": "u", "Ü": "U",
})

MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
          "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
MONTHS_SHORT = ["Oca", "Şub", "Mar", "Nis", "May", "Haz",
                "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def tr_upper(s: str) -> str:
    """Uppercase with Turkish dotted/dotless i ("eğitim" -> "EĞİTİM", not "EĞITIM")."""
    return s.translate(_UPPER).upper()


def tr_lower(s: str) -> str:
    """Lowercase with Turkish dotted/dotless i ("IŞIK" -> "ışık", "İZMİR" -> "izmir")."""
    return s.translate(_LOWER).lower()


def ascii_fold(s: str) -> str:
    """Strip Turkish diacritics, e.g. for email addresses ("Şükrü Öztürk" -> "Sukru Ozturk")."""
    s = s.translate(_ASCII)
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def normalize_pdf_text(s: str) -> str:
    """Undo PDF typography: NFKC expands ligatures ("ﬁ" -> "fi", "ﬃ" -> "ffi") and composes
    Turkish letters that some PDFs store as base + combining mark ("ş" -> "ş")."""
    return unicodedata.normalize("NFKC", s)
