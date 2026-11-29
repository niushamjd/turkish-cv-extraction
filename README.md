# turkish-cv-extraction

Layout-aware information extraction from Turkish CVs (Document AI seminar, Uni Heidelberg)

Seminar project by Niyousha Mojoudi and İpek Uzun. Follows Zhu et al. (2025), arXiv:2510.09722, adapted to Turkish.

## Structure
- `prompts.py`: the three extraction prompts (basic info + skills + languages, education, work experience) in the paper's instruction format, plus helpers: line indexing, SFT sample builder, JSON parsing, pointer resolution.
- `turkish.py`: Turkish-aware upper/lowercasing, ASCII folding, PDF text normalization (ligatures).
- `synth/`: synthetic CV generator. `profiles.py` makes random Turkish profiles (the label), `render.py` + `templates/` print them to PDF with varied layouts, date formats and headings, `generate.py` writes the dataset and checks every labeled value appears in the PDF text.

## Setup
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m synth.generate --n 500 --out data/synth
```

## Roadmap
1. [x] Schema and prompts
2. [ ] Synthetic CV generator: profiles -> HTML templates -> PDF, the JSON is the label
   - [x] rule-based profiles, 4 templates, grounding check
   - [ ] LLM-written profiles for more varied text
3. [ ] Text extraction (PyMuPDF text layer + OCR for image-only PDFs) and reading-order step
4. [ ] Baselines 1 to 3 (Tesseract + rules, naive LLM, VLM)
5. [ ] Evaluation: Hungarian alignment + per-field matching, Turkish-aware lowercasing
6. [ ] LoRA fine-tuning of Qwen3-0.6B with MLX
7. [ ] RAG search and demo app
