# Report notes

Running log of design decisions, measured results and problems found, for the seminar report.
Numbers are from the commit noted next to them; rerun the commands to reproduce.

## 1. Prompts and schema

- Three tasks as in Zhu et al. (2025): basic info (+ skills, languages), education, work experience.
- Removed the paper-style instruction "if the CV has Turkish and English versions, extract only the
  Turkish one". Our training data is Turkish only, so a 0.6B model would never see that rule applied;
  untrained prompt rules are unreliable for small models. If bilingual CVs appear, filter English
  sections before extraction instead.

## 2. Synthetic data generator

Pipeline: random profile (JSON = label) -> HTML template -> PDF (PyMuPDF `Story`, no browser needed).

**Variation in the printed form** (the label stays normalized, so the model must learn the mapping):
- 4 layouts: single column (classic), two-column sidebar, date-column table (timeline), coloured header with right-aligned dates (banner).
- Dates: "Eylül 2019", "Eyl 2019", "09/2019", "9/2019", "09.2019", "2019-09", year only; ongoing as "Halen", "Devam ediyor", "Günümüz", "Present".
- Section headings (5 variants each, 40% in Turkish uppercase), GPA formats ("3.45/4.00", "3,45/4,00", "85/100"), 8 phone formats, language levels (CEFR, Turkish words, per-skill), degree phrasing.
- 6 fields (software, data, marketing, finance, mechanical, HR) with field-specific schools, companies, titles, skills and bullet points.

**Grounding check.** Every labeled string must occur in the PDF text (whitespace-insensitive).
The first run failed on 151/300 CVs, for two reasons:
1. Ligatures: the PDF font merges "fi", "fl", "ffi" into one glyph, so "Microsoft Office" extracts as "Microsoft Oﬃce". Fixed by NFKC normalization of extracted text (also needed for real PDFs).
2. Names printed in uppercase ("AHMET KOÇ") while the label said "Ahmet Koç". Fixed by making the label follow the printed form.
After the fixes: 0/2000 ungrounded.

**Rendering pitfalls found** (MuPDF `Story`):
- A table row cannot be split across pages; a two-column sidebar CV longer than one page looped forever. Fix: page cap, retry with smaller font, fall back to another template.
- In about 1/2000 CVs MuPDF silently drops a block at a page break (no error; the text is simply missing from the PDF). Only the grounding check caught it. Fix: the grounding check is now the acceptance test for every rendered PDF; a rejected render is retried with a smaller font (moves the page break) or another template.
- Full font embedding made PDFs ~210 KB; font subsetting brings them to ~45 KB with identical text.

**Known limitation:** bullet points come from ~10 templates per field, so about a third of CVs repeat a bullet across jobs. LLM-written profiles (Gemini) should fix this.

Throughput: 2000 CVs in ~40 s on a laptop CPU.

## 3. Text extraction and reading order

- PyMuPDF text layer; pages that are mostly image are OCR'd with Tesseract (Turkish model).
- Reading order is computed from geometry (recursive XY-cut over line boxes), not taken from the
  PDF's internal text order, because real PDFs (Canva, Word exports) often store text out of order and OCR output has no order at all.

**Evaluation of the reading order.** Our generated PDFs store text in true reading order (HTML order), so the PDF's internal order is free ground truth. Exact-match rate of the full line sequence, 2000 CVs:

| Template | Exact order match |
|---|---|
| classic | 504/504 (100%) |
| timeline | 507/507 (100%) |
| sidebar | 467/468 (99.8%) |
| banner | 493/521 (94.6%) |
| **all** | **1971/2000 (98.6%)** |

**What went wrong on the way and how it was fixed** (banner went from 23/127 to 122/127):
1. Plain XY-cut cannot tell two columns from table rows (dates | content). Rule: a vertical split is a table if most lines of the smaller side share a baseline with the other side AND at least two body bands contain both sides.
2. Side-by-side lists under headings on one baseline ("Skills | Languages") look like a table row. Heading bands are now ignored in that test, and a band of headings is merged with the band below when both share a gutter.
3. Headings were first detected by line-box height, which failed because the "▪" bullet glyph makes body lines tall. Font size from the PDF spans works.
4. With a 2+2 split of heading/body lines the median font size was the heading size; the lower median fixes this.
5. Narrow date columns (timeline) needed a smaller minimum column gap (10 pt -> 5 pt).

**Known limitation (kept on purpose):** a short side-by-side pair followed by full-width sections is read column by column. A fix (cut off text below the region where both columns have lines) repaired banner but broke 13 sidebar CVs, because a sidebar's longer column looks the same geometrically. Sidebars are far more common in real CVs, so the fix was reverted.

**Description pointers.** Each job's description is matched to the extracted lines (bullet-, ligature- and whitespace-insensitive, in CV order) to get `descriptionLines = [first, last]`; every pointer is verified by resolving it back to text. 2000/2000 aligned.

## 5. Evaluation protocol

- Normalization before comparison: NFKC, Turkish-aware lowercasing (İ->i, I->ı, so "ISTANBUL" does not match "İstanbul"), whitespace collapsed, edge punctuation stripped; phone numbers compared as national digits; links without scheme, "www." and trailing slash.
- Scalar fields: exact match after normalization. TP = correct non-empty value; a wrong value counts as FP and FN; a value where gold is empty is FP and counted as a hallucination (hallucination rate = hallucinated / gold-empty).
- Skills and links: set precision/recall.
- Education, work and languages: entries aligned one-to-one with the Hungarian algorithm on key-field similarity (education: school, major, degree, dates; work: company, position, dates; languages: language), pairs below 0.3 similarity left unmatched. Unmatched gold entries -> FN for every non-empty field; unmatched predictions -> FP. Entry detection reported separately (`#entries`).
- descriptionLines: exact range (as a field) and mean line-level IoU (partial credit).
- Unparseable outputs (no valid JSON between the first "{" and the last "}") count as empty predictions; parse-failure rate reported.
- Micro-averaged over all CVs; reported per field, per task and overall.

## 3b. OCR path (scanned CVs)

Setup: `synth/scan.py` rasterizes generated CVs and wraps the images in PDFs without a text layer, at three levels: clean (200 dpi), light (150 dpi, ±0.6° rotation, slight blur, JPEG q70), heavy (110 dpi, ±1.5°, more blur, speckle noise, JPEG q40; still readable by a human). OCR: Tesseract 5, Turkish model (`tur.traineddata`, standard), 300 dpi, psm 3. `experiments/ocr_quality.py` compares against the text layer of the same CV, 100 CVs per level, ~1.4 s/CV:

| Level | CER (reading order incl.) | Label values recoverable | Email | Phone | Description pointers alignable (exact) |
|---|---|---|---|---|---|
| clean | 3.3% | 89.3% | 34% | 77% | 33% |
| light | 3.7% | 89.0% | 30% | 56% | 32% |
| heavy | 42.2% | 39.6% | 1% | 13% | 23% |

"Label values recoverable" = share of labeled strings found verbatim (whitespace-insensitive) in the OCR text, an upper bound for a model that copies from OCR output. Company, position and school are ~99% on clean/light scans; contact fields are the weak spot.

**Problems found and fixes:**
1. PyMuPDF's built-in OCR (`get_textpage_ocr`) gave 21.6% CER on light scans. Horizontal rules under headings and the grey sidebar background produce 1-2 pt wide garbage "lines" ("BA", "LELE", ";") that land in the column gutter, so XY-cut no longer finds the columns and reads the sidebar interleaved. Fix: call Tesseract directly (TSV output) to get word confidences, drop short (≤3 chars) words with confidence < 40, rebuild lines from Tesseract's block/paragraph/line ids. CER on light scans 21.6% -> 3.7%.
2. A plain confidence filter also removed real emails: Tesseract gives "marslan(©hotmail.com" confidence 1.7. Hence the filter only applies to short tokens.
3. Systematic character confusions, repaired with narrow rules (unit-tested so they cannot alter correct text): "@" -> "©"/"(©" inside an email pattern; "%40" -> "»40"; "+90" -> "490", "4 90", "- 90" (only when a valid Turkish area/operator code follows). The "+90" rule raised phone recovery on clean scans from 32% to 77%.
4. Not fixed (left for the LLM / VLM): further "@" variants ("yildizPgmail.com", "sari(dDhotmail.com", "isikkOgmail.com"), "_" read as space, and white text on the coloured banner header, which Tesseract skips entirely.
5. A median filter before OCR (3 or 5 px) only moved heavy-scan CER from 54% to 47% and slightly hurt clean scans; off by default. Heavy-scan results are the motivation for the VLM baseline, which reads the image directly.

Exact pointer alignment fails on most OCR'd CVs because one wrong character in a description breaks the exact match; training labels are therefore built from the text-layer version of each CV. If scanned CVs are added to training, a fuzzy alignment is needed.

**Generator bug found by the OCR experiment:** emails were built with Turkish lowercasing after ASCII folding, so "Işık" became "ısik" with a dotless ı ("eren.ısik14@yandex.com"), which is not a valid email address. Fixed (plain ASCII lowercasing for emails/handles); 0/2000 non-ASCII emails after the fix.

## 4. Benchmark protocol (shared by all baselines)

- Data: 2000 synthetic CVs (seed 0). Split stratified by layout: test 100 (25 per template), val 100, train 1800 (`splits/`). The 100 test PDFs and their gold labels are frozen in `benchmark/synth_test/` so every method sees identical files.
- Text methods get the frozen extracted `lines` as input, so line pointers are comparable; image methods get the PDF pages (150 dpi).
- One result file per CV and method (`results/<method>/<cv_id>.json`) with parsed prediction, raw output and seconds per task; one evaluation script (`evaluate.py`). Missing results count as failures.
- Work descriptions are scored as text for all methods (pointers resolved against the gold lines), correct at ≥ 0.95 similarity after removing bullets and whitespace. The threshold was raised from 0.9 because dropping a short wrapped last line still scored 0.92.
- Settings: temperature 0, one call per task, prompts only from `prompts.py`.
- Reproducibility pitfall: PyMuPDF 2.2 (pulled in by a fresh install) builds text lines differently (single words as lines, sidebar interleaved); 545/2000 CVs then failed pointer alignment. All results use PyMuPDF 1.26.5, now pinned in `requirements.txt`.

## 6. VLM baseline: Qwen2.5-VL-3B (4-bit, MLX)

Setup: `mlx-community/Qwen2.5-VL-3B-Instruct-4bit` via mlx-vlm 0.8.1 on an M1 Pro (16 GB), pages rendered at 150 dpi, all pages in one call, three calls per CV, greedy decoding, max 2048 new tokens. Image prompts are the text prompts without line indices; the work task asks for description text instead of pointers (`prompts.build_image_prompt`).

**Results on the 100 test CVs** (`results/vlm-qwen2.5vl-3b/`, scores in `results/vlm-qwen2.5vl-3b.score.json`):

| | F1 |
|---|---|
| basic (name, contact, skills, languages) | 0.837 |
| education | 0.544 |
| work | 0.623 |
| **overall** (P 0.692, R 0.665) | **0.678** |

- Speed: 42.9 s per one-page CV, 83.5 s per two-page CV (mean 55.5 s, median 44.8 s); ~3.2k prompt tokens per page; peak memory 4.1 GB. Model load 71 s (once).
- Reading is good: phone 0.96, name 0.90, school 0.90, links 0.91, language 0.97; entries are found reliably (#entries F1 0.98 for education and work); descriptions 0.956 mean similarity, 0.88 F1 at the 0.95 threshold.
- Instruction following is the problem, not reading:
  - degree F1 0.00: always the printed Turkish word ("Lisans") instead of the requested label ("Bachelor").
  - dates F1 0.24-0.43: copied in the printed format ("03.2022", "Eylül 2019") instead of normalized.
  - hallucinations 17.5% overall: currentLocation guessed when the CV states none (78% of empty cases), start dates invented for schools that show only a graduation year (80%).
- Parse failures 3% (basic task only): all three are greedy repetition loops (the same language or contact entry repeated until the 2048-token limit). Not mitigated, to keep decoding identical across methods.

Interpretation: the 3B VLM extracts the right text but ignores the output conventions, which is what task-specific fine-tuning should fix. A cheap follow-up is rule-based post-normalization of dates and degrees, to separate reading errors from formatting errors.

**Evaluation fix found with these results:** fields of predicted entries with no gold match were counted as hallucinations, giving meaningless rates like 100% for `education.school`. They now count only as FP (and in `#entries`); the hallucination rate covers fields the CV leaves empty. F1 is unaffected; overall hallucination rate 23.3% -> 17.5%.

### 6b. Rule-based post-normalization of dates and degrees

`postprocess.py` rewrites only the format of values the model already extracted: dates to `YYYY-MM` / `YYYY` / `present` (Turkish full and short month names, ASCII-folded spellings, `MM/YYYY`, `MM.YYYY`, `DD/MM/YYYY`, "Halen"/"Devam ediyor"/"Günümüz"; a lone year in "Yaz 2025" is kept as the year), degrees to the schema labels ("Yüksek Lisans"/"MBA" -> Master, "Önlisans" -> Associate, "Lisans" -> Bachelor, "Lise" -> HighSchool, "Doktora" -> PhD; checked in that order since several contain "lisans"). Unrecognized values are left unchanged. Scored as a separate method (`results/vlm-qwen2.5vl-3b+norm/`) so raw and cleaned numbers are both reported.

| | raw | +norm |
|---|---|---|
| education.degree | 0.00 | 0.79 |
| education start / end date | 0.24-0.43 | 0.83 / 0.79 |
| work start / end date | 0.24-0.43 | 0.80 / 0.82 |
| education | 0.544 | 0.817 |
| work | 0.623 | 0.835 |
| **overall** | **0.678** | **0.832** (P 0.849, R 0.815) |

So most of the education/work gap was formatting, not reading. The remaining date errors are model errors that no rule can fix: a month invented when only the year is printed (often "-01" or "-12"), wrong years, start/end swapped. The hallucination rate is unchanged (17.5%), as expected. Rules like these are brittle on unseen formats, which is the argument for fine-tuning rather than ever-longer rule lists.

## 7. First real CVs (4, anonymized, in `data/real/`, git-ignored)

All four are digital PDFs (no OCR needed): 1, 1, 3 and 3 pages. First look at text extraction:

- **Fix:** Word's Symbol-font bullets come out as private-use glyphs (U+F0B7) on their own line: 27 junk lines in one CV. `page_lines` now drops lines consisting only of such icons (106 -> 79 lines). The frozen benchmark lines are unchanged (checked on all 100 test CVs).
- **Reading-order failure, fixed:** on a two-column CV (left: about/education/skills/languages, right: contact/experience/projects) XY-cut interleaved the columns, e.g. the "EĞİTİM" heading landed between two experience bullets. Cause: the full-width name bridges the gutter, so the page has no column gap at the top level, and the 1-2 pt gaps between interleaved lines of the two columns cut it into thin strips. Fix: when a level has no column gap, first cut only at the widest row gap if that uncovers real columns (gutter, ≥10 lines per side, both sides spanning ≥75% of the height, not table rows). The span condition was needed: without it, 2 of 2000 synthetic CVs (date | content tables) were read as columns. With it, the line order of all 2000 synthetic CVs and the 100 benchmark CVs is unchanged, and the real CV reads column by column. Synthetic layouts had no full-width header above two columns, so this is an argument for real CVs in the test set.
- **Formats not in the generator:** Europass layout, dates as `DD/MM/YYYY` ("01/02/2022 – 01/07/2022"), seasons and durations instead of dates ("Yaz 2025", "4 yıl"), an open range written "EKİ 2024-", academic sections (thesis, conference talks). Worth adding to the synthetic generator.

## 8. Gemini 3.5 Flash on numbered text lines (İpek), partial

Setup: `models/gemini-3.5-flash` via the OpenAI-compatible endpoint, free tier, `prompts.build_prompt` on the frozen lines, temperature 0, reasoning effort "none". As of 2026-12-06, 14/100 test CVs done (the first 14 of `splits/test.txt`: 6 classic, 4 banner, 3 sidebar, 1 timeline); the free daily quota stops each run after a few CVs.

Scored on those 14 CVs only (missing CVs excluded; not comparable to a full run):

| | Gemini 3.5 Flash | Qwen2.5-VL-3B | Qwen + norm |
|---|---|---|---|
| overall F1 | 0.993 | 0.639 | 0.783 |
| hallucination rate | 0.0% | 14.3% | |

- 0 parse failures; description pointers 100% exact.
- Only errors: currentLocation 4/14 with extra detail ("Sakarya, Türkiye", "Beşiktaş / İstanbul") where the label is the city; one missed degree. Arguably a label-convention issue rather than a reading error.
- Latency on the free tier is not usable as a speed result: 4.6 s to 770 s per CV (median 15 s) with no recorded rate-limit retries, so the time is server-side queueing.

## 9. Qwen3-0.6B zero-shot on numbered text lines (the "before" score for fine-tuning)

Setup: `Qwen/Qwen3-0.6B` (bf16) via mlx-lm 0.32.2 on the M1 Pro, `baselines/qwen3_text.py`, same input and prompts as Gemini (`prompts.build_prompt` on the frozen lines), chat template with thinking off, greedy, max 2048 new tokens. The same script loads a LoRA adapter for the fine-tuned run.

| 100 test CVs | raw | + postprocess |
|---|---|---|
| basic | 0.709 | 0.709 |
| education | 0.311 | 0.405 |
| work | 0.338 | 0.379 |
| **overall** | **0.455** (P 0.43, R 0.49) | **0.497** |

- Speed: 10 s per CV (median 9.6 s), 1.9 GB peak memory; model load 41 s.
- Easy fields work: name 0.92, email 0.88, languages found 0.94, skills 0.75.
- Typical zero-shot errors of a 0.6B model:
  - education entries duplicated: 416 predicted vs 183 gold (#entries P 0.42), e.g. the same school repeated four times;
  - fields merged or misplaced: phone and city put into the email field, section headings ("BİLGİSAYAR BİLGİSİ") and schools listed as skills, school and city in one string ("TOBB ... – Ankara");
  - description pointers mostly not given (324/433 predicted jobs have empty `descriptionLines`; exact 3.8%);
  - same format problems as the VLM (degree "Lisans", dates as printed), but post-normalization helps less here (+0.04) because the values themselves are often wrong;
  - hallucination rate 28.8% (headline 79%, language level 80% of empty cases).
- 1% parse failures.

This is the baseline the LoRA fine-tuning has to beat; most of these errors (format, entry structure, pointers) are exactly what supervised examples teach.

## 10. Qwen3-0.6B + LoRA fine-tuned (the "after" score)

- Training: `training/lora_qwen3.yaml`, 5,400 examples (1,800 train CVs × 3 tasks), 1 epoch = 2,700 steps (batch 2, grad. accumulation 2), LoRA rank 16 on all layers, lr 1e-4 cosine, max length 2,560 tokens. Test CVs never in training.
- Took about 4 h on M1 Pro (≈5 s/step), 6.4 GB peak memory; adapter 40 MB.
- Validation loss: 0.32 (start) → 0.035 (step 300) → 0.005 (600) → ≈0.001 from step 1,200 on: the model learned the output format early.
- Same script and prompts as the zero-shot run, only `--adapter` added.

| task | zero-shot | fine-tuned |
|---|---|---|
| basic | 0.709 | 0.999 |
| education | 0.311 | 0.999 |
| work | 0.338 | 1.000 |
| **overall** | **0.455** | **0.999** (P 1.000, R 0.999) |

- Hallucination 28.8% → 0.0%; description pointers exact 3.8% → 99.7%; 0 parse failures; 11 s per CV.
- Only remaining errors: basic.email 0.98, education.location 0.99. Post-normalization changes nothing (output already in the schema format).
- **Caveat:** the test CVs come from the same generator and templates as the training CVs, so this mostly shows the model learned our synthetic distribution and format. The real test is the real CVs (labels pending), plus unseen layouts.

### 10b. Fine-tuned model on the 4 real CVs (by eye, no labels yet)

Same model and prompts; lines from `extract.py`; outputs kept out of git (real data). About 15 s per CV. Checked by eye against the CV text:

- **Real CVs are much harder than the synthetic test set.** The 0.999 does not carry over.
- Works well on clear one-column parts:
  - names, emails and phones in a header line;
  - school, degree ("Lisans"/"Yüksek Lisans" → Bachelor/Master), start/end years, GPA;
  - most company and position pairs in the Europass CV, with the right start months.
- Errors seen:
  - **Broken JSON (CV 2, basic task):** a thesis title with “quotes” was copied without escaping, so the whole basic task was lost. The skills list there was mostly conference and thesis text.
  - **Sidebar layout (CV 1):** the email split over two lines and was missed ("HAKKIMDA" given as the email); phone, city and link were missed.
  - **Unseen layouts:**
    - the month abbreviation "EKİ 2024-" was read as a company;
    - projects were listed as jobs, plus one invented entry;
    - one job was split into two (CV 3), and another job ("4 yıl", no date) was missed.
  - **Dates:**
    - DD/MM/YYYY ranges came out wrong ("01/02/2022 – 01/07/2022" → end 2022-01);
    - an internship with only "2021" got end "present";
    - an end year was invented.
  - **Wrong majors:** "Takı üretimi uzmanlık eğitimi" (a training course) given as the major; a minor certificate labeled HighSchool.
  - **Misspelled copies of Turkish words** ("TEKNOLOGYSİ", "haedenleme", "yazey"). The grounding check would catch these as not in the CV.
  - **Europass reading order:** the language block is scrambled across columns, so languages and skills come out wrong. This one is an extraction problem, not a model problem.
- **Conclusion:**
  - fine-tuning fixed the format on data like the training data, but the model overfits to our 4 templates (classic, timeline, banner, sidebar);
  - next: add these layouts and date styles to the generator (sidebar contact, Europass, DD/MM/YYYY ranges, "Yaz 2025", durations, projects next to jobs), escape quotes, and score the real CVs once they're labeled.

## 11. Generator v2: layouts from the real CVs, and a second test set

- `python -m synth.generate --v2` (`synth/v2.py`, own random generator, so v1 data is reproduced byte-for-byte; checked 40/40).
- 4 new templates, each modeled on one real CV:
  - europass: "Şehir: X | Ülke: Y" lines, CEFR grids;
  - sidebar_bottom: contact at the bottom of a narrow column; e-mail and links broken over two lines; name over two lines;
  - compact: "Company | City | Yaz 2025" on one line, birth date in the header;
  - stacked: school, dates, degree and city each on their own line.
- New unlabeled sections in all templates: projects, theses/conference talks with quoted titles, awards.
- New date forms:
  - DD/MM/YYYY and DD.MM.YYYY;
  - "EKİ 2024";
  - "2024 –" with nothing after the dash (= present);
  - "2021" alone for a same-year range;
  - "Yaz 2025" (label: 2025–2025);
  - a job with only a duration "4 yıl" (label: empty dates).
- 2,000 CVs (seed 1), 0 ungrounded labels, 0 alignment failures. Frozen second test set `benchmark/synth_test_v2` (15 per template = 120 CVs); splits in `splits/v2/` (1,760 train / 120 val / 120 test).

**First fine-tuned model (run 1, v1 data only) on the v2 test set:** overall F1 **0.869** (basic 0.955, education 0.874, work 0.800), hallucination 7.5%, description pointers exact 90.9%.

| template | F1 |
|---|---|
| classic / timeline / banner / sidebar (old layouts, new content) | 0.91–0.92 |
| compact (new) | 0.91 |
| europass (new) | 0.80 |
| sidebar_bottom (new) | 0.80 |
| stacked (new) | 0.79 |

So the 0.999 of run 1 drops to 0.87 on unseen layouts and content, as the real CVs suggested.

**Run 2** (`training/lora_qwen3_mix.yaml`): same settings, data = half of the v1 training CVs (900) + half of the v2 ones (880), shuffled; 5,340 examples, 2,670 steps, max length 2,600 tokens.

### 11b. Run 2 results (half v1 + half v2 training data)

Training: 2,670 steps, about 3 h 50 min; validation loss 0.29 → 0.001, the same as run 1.

| test set | run 1 (v1 data) | run 2 (v1 + v2 data) |
|---|---|---|
| v1 test (100 CVs, old layouts) | 0.999 | **1.000** |
| v2 test (120 CVs, new layouts and content) | 0.869 | **0.997** |
| hallucination on v2 test | 7.5% | 0.0% |
| description pointers exact (v2) | 90.9% | 99.4% |

Per template (v2 test), run 1 → run 2:
- europass 0.80 → 0.99, sidebar_bottom 0.80 → 0.99, stacked 0.79 → 1.00, compact 0.91 → 1.00;
- old templates 0.91–0.92 → 1.00.

Using half of the v1 data did not hurt the v1 test score.

**4 real CVs, by eye, run 1 → run 2.** Clearly better:

- CV 1 (sidebar with contact at the bottom):
  - the e-mail split over two lines is now joined correctly; phone and city are found;
  - the major is right; "EKİ 2024 –" → 2024-10 / present;
  - exactly the 3 real jobs, with projects no longer counted as jobs.
  - Still wrong: education months invented (2020-02 / 2024-04 instead of 2020 / 2024).
- CV 2:
  - the basic task parses now (run 1 broke on a quoted title); the internship is 2021–2021 instead of "present".
  - New error: a second, invented job ("Bolu", 2022–2025, built from the education block). "Bolu" also stuck to the school name.
- CV 3:
  - city, major and the internship are right; the "4 yıl" job is found with empty dates, as intended.
  - Still wrong: one invented entry built from a bullet line; the company of the jewelry job is given as the district name; skills taken from the soft-skills list instead of the technical one.
- CV 4 (Europass):
  - "Europass" is no longer in the name;
  - all three jobs have correct start **and** end dates (01/02/2022 – 01/07/2022 → 2022-02 / 2022-07);
  - education dates are right.
  - Still wrong:
    - languages, because our reading order scrambles that block (an extraction problem);
    - the minor certificate is labeled HighSchool;
    - one misspelled copy ("Yazı Zamanlı" for "Yarı Zamanlı");
    - "+90) 555 ..." with half a bracket.

**Conclusion:** adding layouts seen in real CVs to the generator fixed most real-CV errors. What remains:
- invented extra job entries;
- small copy errors;
- invented months;
- school and city run together;
- the Europass reading order.

A labeled real-CV score is still needed to put a number on this.

### 11c. Reading-order fix: Europass label column

- **Problem (real CV 4):** Europass puts section names and dates in a narrow column, right-aligned against the content. On pages 2–3 there is no full-width header, so XY-cut saw two columns. It read all labels first ("DİL BECERİLERİ, DİJİTAL BECERİLER, PROJELER, 01/10/2022 – …, ONUR VE ÖDÜLLER, …"), then all content. Languages and project dates were scrambled. The table-row check did not catch it: the section names sit on rows of their own, so fewer than 60% of the left lines share a baseline with the content.
- **Fix (`extract._is_label_column`):**
  - a left side whose lines are right-aligned (x1 within 2 pt, x0 varying);
  - and where every left line either shares a baseline with a content line or has nothing beside it;
  - is read row by row like a table, not column by column.
  - Sidebars are left-aligned and run beside the content, so they do not match.
- **Check:**
  - real CVs 1–3 unchanged;
  - 0 of 2,000 v1 and 0 of 2,000 v2 synthetic CVs changed (so both test sets and all scores stay valid);
  - new unit test (fails without the fix); 58 tests pass.
- **Effect on real CV 4 (run 2 model):** languages go from wrong ("Almanca C2", "A1 ve A2 → B1") to correct (Türkçe Ana dil, İngilizce C2, Almanca B1). The skills list is cleaner. Education and jobs are unchanged.
- Our synthetic Europass template is one column, so the generator never produced this label-column layout. A label-column variant would be a useful addition.

### 11d. Label-column Europass in the generator

- New template `europass_labels` (like real CV 4):
  - section names and dates right-aligned in a narrow left column, content on the right;
  - headings on a row of their own; dates 1.5 pt smaller than the content.
  - It is only used with `--template europass_labels`, so the random v2 pool (and the seed-1 data) is unchanged (40/40 regenerated identically).
- **It found a gap in the 11c fix:** with dates 1 pt smaller and top-aligned, label and content baselines differ by 2.3 pt (2.0 allowed), so generated page 2 scrambled exactly like the real CV. The rule now accepts a match at the top **or** the baseline (new unit test).
  - Checks: real CVs unchanged (CV 4 as after 11c); 0 of 4,000 v1/v2 synthetic CVs changed; 59 tests pass.
- About a quarter of the CVs have a date range wrapped over two lines in the narrow column ("Eylül 2004 – Haziran" / "2009"). This is kept as realistic variation; reading order keeps both halves together.
- 400 CVs (seed 2), 0 ungrounded labels, 0 alignment failures. Split `splits/europass/` (370 train / 15 val / 15 test); frozen test `benchmark/synth_test_europass`.
- **Run 2 model (never saw this layout) on the 15 test CVs:** overall F1 0.987 (basic 1.000, education 1.000, work 0.967), hallucination 1.7%. With the reading order fixed, the layout reads like the one-column Europass the model was trained on. So most of the real-CV 4 problem was reading order, not the model. The remaining errors are in work entries. The mean time of 74 s per CV is from one or two very slow CVs (median 11 s; all outputs ended normally), probably the machine pausing.
