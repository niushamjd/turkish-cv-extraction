from extract import Line, _clean_ocr_text, xy_cut
from turkish import tr_lower, tr_upper


def test_ocr_email_at_sign_repaired():
    assert _clean_ocr_text("marslan(©hotmail.com") == "marslan@hotmail.com"
    assert _clean_ocr_text("ayse.kaya ©gmail.com") == "ayse.kaya@gmail.com"


def test_ocr_percent_repaired_only_before_digits():
    assert _clean_ocr_text("sürelerinin »40 azaltılması") == "sürelerinin %40 azaltılması"
    assert _clean_ocr_text("Proje » detaylar") == "Proje » detaylar"


def test_ocr_bullet_normalized_but_words_kept():
    assert _clean_ocr_text("«* SAP PP ile tasarım") == "• SAP PP ile tasarım"
    assert _clean_ocr_text("e Kod inceleme") == "• Kod inceleme"
    assert _clean_ocr_text("Excel, SQL") == "Excel, SQL"
    assert _clean_ocr_text("eğitim planı") == "eğitim planı"  # "e" + letter is a word, not a bullet


def test_turkish_case():
    assert tr_upper("eğitim") == "EĞİTİM"
    assert tr_lower("IŞIK İZMİR") == "ışık izmir"


def _l(x0, y0, x1, y1, text, size=10.0):
    return Line(x0, y0, x1, y1, text, size)


def test_xycut_reads_sidebar_column_by_column():
    lines = [_l(220, 50, 500, 62, "Deneyim"), _l(50, 50, 180, 62, "İletişim"),
             _l(50, 64, 180, 76, "mail@x.com"), _l(220, 64, 500, 76, "Getir")]
    assert [l.text for l in xy_cut(lines)] == ["İletişim", "mail@x.com", "Deneyim", "Getir"]


def test_xycut_reads_table_rows_row_by_row():
    lines = [_l(50, 50, 120, 62, "2020 - 2022"), _l(150, 50, 500, 62, "Getir"), _l(150, 63, 500, 75, "Analist"),
             _l(50, 90, 120, 102, "2018 - 2020"), _l(150, 90, 500, 102, "Turkcell"), _l(150, 103, 500, 115, "Stajyer")]
    assert [l.text for l in xy_cut(lines)] == ["2020 - 2022", "Getir", "Analist", "2018 - 2020", "Turkcell", "Stajyer"]


def test_ocr_country_code_repaired():
    assert _clean_ocr_text("x@gmail.com * 490 505 137 3863 *") == "x@gmail.com * +90 505 137 3863 *"
    assert _clean_ocr_text("a * 4 90 (553) 133 7352") == "a * +90 (553) 133 7352"
    assert _clean_ocr_text("Telefon: 4 90 543 212 8456") == "Telefon: +90 543 212 8456"
    assert _clean_ocr_text("| -90 535 490 2523 |") == "| +90 535 490 2523 |"
    assert _clean_ocr_text("0532 490 12 34") == "0532 490 12 34"  # "490" inside a number stays
    assert _clean_ocr_text("2490 TL") == "2490 TL"


def test_two_columns_under_full_width_header():
    # The name spans the gutter, and the columns' line spacings differ, so their lines interleave.
    lines = [Line(200, 60, 350, 90, "AD SOYAD", 30)]
    lines += [Line(27, 180 + 11.3 * i, 210, 189 + 11.3 * i, f"sol {i}", 9) for i in range(30)]
    lines += [Line(240, 185 + 10.5 * i, 580, 194 + 10.5 * i, f"sağ {i}", 9) for i in range(32)]
    order = [l.text for l in xy_cut(lines)]
    assert order == ["AD SOYAD"] + [f"sol {i}" for i in range(30)] + [f"sağ {i}" for i in range(32)]


def test_europass_label_column_read_row_by_row():
    # Europass continuation page: section names and dates right-aligned at x=160, content at x=168.
    # Headings sit on their own row, dates share a baseline with the entry title.
    def left(y, text):
        return Line(160 - 6 * len(text), y, 160, y + 9, text, 9)

    def right(y, text):
        return Line(168, y, 540, y + 9, text, 9)

    lines = [left(40, "DİL BECERİLERİ"), right(56, "İngilizce"), right(69, "DİNLEME C2 | OKUMA C2"),
             left(90, "PROJELER"), left(107, "01/10/2022"), right(107, "Kelime Oyunu"), right(120, "geliştirdim."),
             right(133, "Bağlantı: example.com"), left(152, "01/09/2022"), right(152, "Bitirme Projesi"),
             right(165, "uygulama geliştirdik."), left(185, "ÖDÜLLER"), left(202, "01/06/2020"),
             right(202, "Onur Öğrencisi")]
    assert [l.text for l in xy_cut(lines)] == [l.text for l in sorted(lines, key=lambda l: (l.y0, l.x0))]


def test_europass_label_column_with_smaller_dates():
    # Dates 1 pt smaller than the content, top-aligned: baselines differ by more than 2 pt.
    def left(y, text, h=14):
        return Line(173 - 6 * len(text), y, 173, y + h, text, 10)

    def right(y, text):
        return Line(183, y, 520, y + 15.2, text, 11)

    lines = [left(42, "09/2004 – 06/2008", 13.8), right(43.1, "Endüstri Mühendisliği (Lisans)"),
             right(55.2, "Yıldız Teknik Üniversitesi"), left(92.7, "DİL BECERİLERİ"), right(111.8, "Ana dil: Türkçe"),
             right(130, "Diğer diller: İngilizce"), left(225, "DİJİTAL BECERİLER"), right(244, "NLP | SQL"),
             left(282, "ONUR VE ÖDÜLLER"), left(301.2, "2006", 13.8), right(302.1, "Onur Öğrencisi")]
    assert [l.text for l in xy_cut(lines)] == [l.text for l in sorted(lines, key=lambda l: (l.y0, l.x0))]
