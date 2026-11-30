import pytest

from postprocess import normalize_date, normalize_degree, normalize_prediction


@pytest.mark.parametrize("raw, want", [
    ("Eylül 2019", "2019-09"), ("EYLÜL 2019", "2019-09"), ("Eyl 2019", "2019-09"), ("Ağu 2018", "2018-08"),
    ("Subat 2021", "2021-02"), ("09/2019", "2019-09"), ("7/2014", "2014-07"), ("09.2026", "2026-09"),
    ("01/09/2019", "2019-09"), ("2019-9", "2019-09"), ("2019-09", "2019-09"), ("2019", "2019"),
    ("Halen", "present"), ("Devam ediyor", "present"), ("Günümüz", "present"), ("present", "present"),
    ("EKİ 2024-", "2024-10"), ("Yaz 2025", "2025"), ("", ""), ("4 yıl", "4 yıl"), (None, None),
])
def test_dates(raw, want):
    assert normalize_date(raw) == want


@pytest.mark.parametrize("raw, want", [
    ("Lisans", "Bachelor"), ("Yüksek Lisans", "Master"), ("Yükseklisans", "Master"), ("YÜKSEK LİSANS", "Master"),
    ("Önlisans", "Associate"), ("Ön Lisans", "Associate"), ("Lise", "HighSchool"), ("Anadolu Lisesi", "HighSchool"),
    ("Doktora", "PhD"), ("MBA", "Master"), ("İktisat (Lisans)", "Bachelor"), ("Finans (Yüksek Lisans)", "Master"),
    ("Bachelor", "Bachelor"), ("", ""), ("Bilgisayar Mühendisliği", "Bilgisayar Mühendisliği"),
])
def test_degrees(raw, want):
    assert normalize_degree(raw) == want


def test_prediction_is_copied_and_only_dates_degrees_change():
    pred = {"education": [{"school": "Ege Üniversitesi", "degree": "Lisans", "startDate": "Eylül 2016",
                           "endDate": "Halen", "major": "İstatistik"}]}
    out = normalize_prediction("education", pred)
    assert out["education"][0] == {"school": "Ege Üniversitesi", "degree": "Bachelor", "startDate": "2016-09",
                                   "endDate": "present", "major": "İstatistik"}
    assert pred["education"][0]["degree"] == "Lisans"
    assert normalize_prediction("work", None) is None
