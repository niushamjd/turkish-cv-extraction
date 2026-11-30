import copy
import json

from evaluate import Counts, score, summary

GOLD = {
    "basic": {
        "basicInfo": {"name": "Ayşe Yılmaz", "email": "ayse@gmail.com", "phone": "+90 532 123 45 67",
                      "currentLocation": "İstanbul", "headline": "", "links": ["linkedin.com/in/ayse"]},
        "skills": ["Python", "SQL"],
        "languages": [{"language": "İngilizce", "level": "B2"}],
    },
    "education": {"education": [
        {"school": "Boğaziçi Üniversitesi", "degree": "Master", "major": "Veri Bilimi", "startDate": "2020-09",
         "endDate": "2022-06", "gpa": "", "location": ""},
        {"school": "Ege Üniversitesi", "degree": "Bachelor", "major": "İstatistik", "startDate": "2016-09",
         "endDate": "2020-06", "gpa": "3.10/4.00", "location": "İzmir"},
    ]},
    "work": {"workExperience": [
        {"company": "Getir", "position": "Veri Bilimci", "startDate": "2022-07", "endDate": "present",
         "location": "", "descriptionLines": [10, 12]},
        {"company": "Turkcell", "position": "Stajyer", "startDate": "2019-07", "endDate": "2019-08",
         "location": "", "descriptionLines": []},
    ]},
}


LINES = [f"satır {i}" for i in range(10)] + [
    "• Kampanya analizleri", "• Churn tahmin modeli geliştirilmesi ve", "izlenmesi", "EĞİTİM"]


def run(task, pred):
    c = Counts()
    score(c, task, GOLD[task], pred, LINES)
    return summary(c)


def test_perfect_prediction_scores_one():
    for task in GOLD:
        s = run(task, copy.deepcopy(GOLD[task]))
        assert s["overall"]["f1"] == 1.0, task


def test_raw_text_output_is_parsed():
    s = run("education", "Output:\n" + json.dumps(GOLD["education"], ensure_ascii=False) + "\nbitti")
    assert s["overall"]["f1"] == 1.0 and s["parse_failure_rate"]["education"] == 0.0


def test_entry_order_does_not_matter():
    pred = copy.deepcopy(GOLD["education"])
    pred["education"].reverse()
    assert run("education", pred)["overall"]["f1"] == 1.0


def test_turkish_case_and_formatting_are_normalized():
    pred = copy.deepcopy(GOLD["basic"])
    pred["basicInfo"].update(name="AYŞE YILMAZ", phone="0532 123 4567", currentLocation="İSTANBUL",
                             links=["https://www.linkedin.com/in/ayse/"])
    assert run("basic", pred)["overall"]["f1"] == 1.0


def test_dotless_i_is_not_dotted_i():
    pred = copy.deepcopy(GOLD["basic"])
    pred["basicInfo"]["currentLocation"] = "Istanbul"  # "I" lowercases to "ı" in Turkish
    assert run("basic", pred)["fields"]["basic.currentLocation"]["tp"] == 0


def test_wrong_value_is_fp_and_fn():
    pred = copy.deepcopy(GOLD["work"])
    pred["workExperience"][0]["position"] = "Veri Analisti"
    f = run("work", pred)["fields"]["work.position"]
    assert (f["tp"], f["fp"], f["fn"]) == (1, 1, 1)


def test_missing_entry_lowers_recall_only():
    pred = copy.deepcopy(GOLD["education"])
    pred["education"].pop()
    s = run("education", pred)
    assert s["overall"]["precision"] == 1.0 and s["overall"]["recall"] < 1.0
    assert s["fields"]["education.#entries"]["fn"] == 1


def test_hallucinated_value_is_counted():
    pred = copy.deepcopy(GOLD["basic"])
    pred["basicInfo"]["headline"] = "Veri Bilimci"
    f = run("basic", pred)["fields"]["basic.headline"]
    assert f["fp"] == 1 and f["halluc_rate"] == 1.0


def test_unparseable_output_counts_as_all_missed():
    s = run("work", "Üzgünüm, bunu yapamam.")
    assert s["parse_failure_rate"]["work"] == 1.0 and s["overall"]["recall"] == 0.0


def test_pointer_off_by_one_gets_iou_credit_only():
    pred = copy.deepcopy(GOLD["work"])
    pred["workExperience"][0]["descriptionLines"] = [10, 11]
    s = run("work", pred)
    assert s["pointer_exact"] == 0.0 and abs(s["pointer_iou"] - 2 / 3) < 1e-9
    f = s["fields"]["work.description"]
    assert (f["tp"], f["fp"], f["fn"]) == (0, 1, 1)  # the resolved text misses a line


def test_image_method_description_text_scores_like_pointers():
    pred = copy.deepcopy(GOLD["work"])
    for job in pred["workExperience"]:
        job.pop("descriptionLines")
    pred["workExperience"][0]["description"] = "- Kampanya analizleri\n- Churn tahmin modeli geliştirilmesi ve izlenmesi."
    s = run("work", pred)
    assert s["overall"]["f1"] == 1.0
    assert s["pointer_exact"] is None  # no pointers predicted, so no pointer score


def test_extra_entry_is_fp_but_not_hallucination():
    pred = copy.deepcopy(GOLD["education"])
    pred["education"].append({"school": "Uydurma Lisesi", "degree": "HighSchool", "major": "", "startDate": "",
                              "endDate": "2010", "gpa": "", "location": ""})
    s = run("education", pred)
    f = s["fields"]["education.school"]
    assert (f["fp"], f["halluc"], f["gold_empty"]) == (1, 0, 0)
    assert s["fields"]["education.#entries"]["fp"] == 1
