# resume-tailor-agent

> A CLI pipeline that tailors a 1-page DevOps/Cloud resume (and optional cover letter) to a job description using grounded facts, enforces hard disqualification checks before calling an LLM, validates slot counts, and exports PDFs via LibreOffice.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Pydantic](https://img.shields.io/badge/Validation-Pydantic-E92063?logo=pydantic&logoColor=white)
![Gemini](https://img.shields.io/badge/LLM-Gemini%20OpenAI%20Compat-4285F4?logo=googlegemini&logoColor=white)
![LibreOffice](https://img.shields.io/badge/Export-LibreOffice%20PDF-18A303?logo=libreoffice&logoColor=white)
![Status](https://img.shields.io/badge/status-active-brightgreen)

---

## Why this project exists

Tailoring a resume by hand for every role is slow and easy to over-claim on. This tool keeps my career facts in one JSON file, drops bad-fit job descriptions before any API call, and produces a 1-page resume PDF plus an optional cover letter PDF from a single `jd.txt` paste.

## What it does

- Block unsuitable JDs early (e.g., hard clearance or experience thresholds) with exit code `2`
- Tailor resume slots and an optional cover letter from `config/master_facts.json`
- Normalize slugs and enforce exact slot counts (`6` skills, `3` Adroit bullets, `4` Kroll bullets, `3` projects)
- Verify payloads before rendering so ungrounded claims are caught early
- Support `--dry-run` to check blockers, resolve paths, and estimate input tokens without spending quota
- Render DOCX/PDF outputs via LibreOffice (`soffice`) and append run metadata to `history.jsonl`

## Project status

- [x] **Core CLI & gatekeeper.** `jd.txt` and `config/master_facts.json` defaults, blocker exit codes, `--dry-run`
- [x] **Gemini & schema wiring.** OpenAI-compatible endpoint support, slug normalization, payload verification
- [x] **PDF & history export.** Resume PDF, cover letter PDF conversion, `history.jsonl` logging
- [ ] **Repo hygiene & tests.** Automated unit tests for gatekeeper, schema slots, and path resolution
- [ ] **CI workflow.** GitHub Actions lint and test checks

## Architecture

```mermaid
flowchart LR
    JD[jd.txt] --> CLI[resume-agent CLI]
    Facts[config/master_facts.json] --> CLI
    CLI --> Gate{gatekeeper.py}
    Gate -->|hard match| Exit[Exit 2 - no LLM call]
    Gate -->|pass| Dry{--dry-run?}
    Dry -->|yes| Est[Print paths & token estimate]
    Dry -->|no| LLM[llm.py -> schemas.py -> verifier.py]
    LLM --> Render[renderer.py + write_cover_letter]
    Render --> PDF[applications/*.pdf]
    Render --> Log[history.jsonl]
```

## Tech stack

| Area | Choice |
|---|---|
| Language | Python 3.12 |
| CLI & packaging | `argparse`, `pipx` / editable install |
| LLM routing | Google AI Studio OpenAI-compatible endpoint (`gemini`), `openrouter/free`, `mock` |
| Document generation | `python-docx`, `docxtpl` |
| PDF export | LibreOffice (`soffice --headless`) |

## Repository layout

```text
resume-tailor-agent/
├── config/
│   └── master_facts.json        # Grounded career facts and slugs
├── src/resume_agent/
│   ├── cli.py                   # CLI entrypoint, defaults, --dry-run, PDF & history hooks
│   ├── gatekeeper.py            # Pre-LLM JD blocker checks
│   ├── llm.py                   # Provider routing and slug normalization
│   ├── schemas.py               # Slot-count and payload validation
│   ├── verifier.py              # Post-tailoring payload checks
│   └── renderer.py              # Resume DOCX/PDF rendering
├── build/                       # Intermediate files (gitignored)
├── applications/                # Generated resume & cover letter PDFs (gitignored)
├── jd.txt                       # Pasted job description (gitignored)
├── history.jsonl                # Run log (gitignored)
└── README.md
```

## Getting started (local)

```bash
git clone [https://github.com/Akhil-jajimoggala/resume-tailor-agent.git](https://github.com/Akhil-jajimoggala/resume-tailor-agent.git)
cd resume-tailor-agent
pipx install -e .
```

Create `.env` in the repo root:

```env
LLM_PROVIDER=gemini
OPENAI_BASE_URL=[https://generativelanguage.googleapis.com/v1beta/openai/](https://generativelanguage.googleapis.com/v1beta/openai/)
MODEL_NAME=gemini-3.8-flash
GEMINI_API_KEY=your_api_key_here
```

Paste a job description into `jd.txt`, then run:

```bash
set -a && source .env && set +a
resume-agent --dry-run --cover-letter
resume-agent --cover-letter
```

## Privacy and Git hygiene

Keep personal data, secrets, and generated artifacts out of Git:

- `.env`
- `jd.txt`
- `history.jsonl`
- `build/`
- `applications/`
- `config/master_facts.json` (if it contains personal contact details; keep a sanitized sample if needed)

## Author

**Akhil Jajimoggala**: MSc Computer Science student and DevOps engineer based in London.  
[GitHub](https://github.com/Akhil-jajimoggala)

## License

MIT. See [LICENSE](LICENSE).
