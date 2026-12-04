# TraceLab AI — Every Experiment. Every Subject. Every Language.

TraceLab AI is a full-stack **Laboratory Research & Universal Study Platform** built with **FastAPI**, **SQLAlchemy (SQLite)**, **Google Gen AI Python SDK (`google-genai`)**, **ReportLab**, **pypdf**, and a **React + TypeScript** workbench.

---

## Core Capabilities

### 1. Lab Intelligence & Handwritten Lab Notes Scanner
- **Structured Notebook Agent (`ExperimentUnderstandingAgent` + `GapDetectionAgent`)**: Converts raw laboratory notes into structured 10-pillar records (objective, materials, equipment, quantities, units, conditions, procedure, observations, results, date) while preserving verbatim `original_notes` and detecting missing parameters.
- **Handwritten Lab Notes Scanner (`LabScannerAgent` via `POST /api/lab/scan`)**: Accepts notebook page photos or PDFs using Gemini multimodal vision to extract handwritten text, flag unclear handwriting, correct spelling/grammar and scientific terminology, compare original vs corrected notes side-by-side, and optionally create a full Experiment record.
- **Multi-Turn Follow-Up & Reproducibility**: Answers to clarification questions update the existing experiment record directly (`POST /api/ai/follow-up`), maintain conversation memory, compare experiments (`POST /api/analysis/compare`), evaluate documentation reproducibility (`POST /api/analysis/reproducibility/{id}`), and export ReportLab PDFs (`POST /api/reports/{id}`).

### 2. Universal Study Assistant (All Subjects & Workflows)
- **Multimodal Ingestion (`StudyAgent` via `POST /api/study/process`)**: Accepts handwritten notes, textbook photos, PDFs, printed study sheets, typed notes, and mixed question papers across Mathematics, Physics, Chemistry, Biology, Computer Science, Engineering, Economics, History, Geography, and English.
- **Automatic Workflow Detection**:
  - **Workflow A (Solve)**: Solves unanswered questions step-by-step with formulas, explanations, and final answers.
  - **Workflow B (Verify)**: Preserves original student answers, evaluates correctness (`Correct` / `Incorrect` / `Needs Review` / `Unclear`), identifies mistakes, and writes corrected solutions.
  - **Mixed Mode**: Automatically handles both answered and unanswered questions in one upload.
- **Editable & Exportable Study Records**: Edit corrected notes before saving (`PATCH /api/study/{id}`), ask follow-up doubts grounded in the study record, and export ReportLab Study Report PDFs (`POST /api/study/{id}/export-pdf`).

### 3. 9 Universal Study Tools (`/api/study/tools/*`)
1. Smart Explanation (`/api/study/tools/explain`)
2. Short, Detailed & Chapter Summary Notes Generator (`/api/study/tools/notes`)
3. Important Questions & Answers Generator (`/api/study/tools/important-questions`)
4. Interactive AI Quiz Generator (`/api/study/tools/quiz`)
5. Flashcard Generator (`/api/study/tools/flashcards`)
6. Multimodal AI Doubt Solver (`/api/study/tools/doubt`)
7. Standalone Answer Verifier (`/api/study/tools/verify-answer`)
8. PDF Study Assistant (`/api/study/pdf/ask`)
9. Practice Mode Evaluator (`/api/study/tools/practice`)

### 4. Multilingual Intelligence
Supports `Auto-Detect` input and configurable output languages (`English`, `Telugu`, `Hindi`, `Tamil`, `Kannada`, `Malayalam`, `Bengali`, `Marathi`, `Spanish`, `French`, `Arabic`) with writing styles (`native`, `transliterated`, `bilingual`), `Retain English technical terms`, and `Translation mode`.

---

## Environment Configuration

Copy `.env.example` to `.env` and configure your credentials:

```bash
cp .env.example .env
```

```env
GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
GEMINI_MODEL="gemini-4-hydrogen"
DATABASE_URL="sqlite:///./tracelab.db"
```

- Never hardcode `GEMINI_API_KEY` or commit `.env`.
- If `GEMINI_API_KEY` is missing or invalid, AI endpoints explicitly return `503 GEMINI_NOT_CONFIGURED` rather than returning simulated responses.

---

## Running Locally

### Full-Stack Workbench (FastAPI + React UI on Port 3000)

```bash
npm install
npm run dev
```

Open `http://localhost:3000` (Swagger API docs available at `/docs`).

### Automated Tests

```bash
.venv/bin/pytest -v
```

Test coverage (`tests/`):
- `tests/test_health.py`: Health endpoint, missing API key `503` guard, upstream error propagation, validation errors.
- `tests/test_experiments.py`: Experiment CRUD, immutable `original_notes`, persistent SQLite retrieval.
- `tests/test_gap_detection.py`: Wire resistance demo workflow, gap detection, multi-turn follow-up updates, reproducibility, comparison, memory search, tool-calling chat.
- `tests/test_reports.py`: ReportLab PDF generation and warning retention.
- `tests/test_study_and_scanner.py`: Handwritten lab scanner, Mixed Study Assistant workflow, editable study records, Study PDF export, 9 Study Tools, multilingual Telugu output, and upload MIME/path-confinement validation.
