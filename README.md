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
- [x] **History scrubbing & secret scanning.** Scrubbed `templates/`, `examples/`, and `*.egg-info/` from remote history; added range-safe `.githooks/pre-push` (`gitleaks detect`) and GitHub Actions **Secret Scan**
- [ ] **Repo hygiene & tests.** Automated unit tests for gatekeeper, schema slots, and path resolution
- [ ] **CI workflow.** Expand GitHub Actions beyond Secret Scan to include lint and test checks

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
| Secret scanning | Gitleaks (`gitleaks detect` locally + GitHub Actions **Secret Scan**) |

## Repository layout

Only code, tests, hooks, and CI workflows are tracked; personal data, templates, and build outputs stay local and gitignored:

```text
resume-tailor-agent/
├── .github/
│   └── workflows/
│       └── secret-scan.yml      # GitHub Actions Secret Scan (Gitleaks)
├── .githooks/
│   └── pre-push                 # Range-safe local Gitleaks pre-push hook
├── config/
│   └── master_facts.json        # Grounded career facts and slugs (local/gitignored)
├── src/resume_agent/
│   ├── cli.py                   # CLI entrypoint, defaults, --dry-run, PDF & history hooks
│   ├── gatekeeper.py            # Pre-LLM JD blocker checks
│   ├── llm.py                   # Provider routing and slug normalization
│   ├── schemas.py               # Slot-count and payload validation
│   ├── verifier.py              # Post-tailoring payload checks
│   └── renderer.py              # Resume DOCX/PDF rendering
├── templates/                   # Local .docx templates (gitignored)
├── examples/                    # Local sample inputs (gitignored)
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

Enable the local pre-push secret scan hook (requires [Gitleaks](https://github.com/gitleaks/gitleaks)):

```bash
git config core.hooksPath .githooks
chmod +x .githooks/pre-push
```

Create `.env` in the repo root:

```env
LLM_PROVIDER=gemini
OPENAI_BASE_URL=[https://generativelanguage.googleapis.com/v1beta/openai/](https://generativelanguage.googleapis.com/v1beta/openai/)
MODEL_NAME=gemini-3.8-flash
GEMINI_API_KEY=your_api_key_here
```

Place your local `config/master_facts.json`, `templates/`, and `jd.txt` files on disk, then run:

```bash
set -a && source .env && set +a
resume-agent --dry-run --cover-letter
resume-agent --cover-letter
```

## Privacy, hooks, and Git hygiene

Keep personal data, secrets, templates, and generated artifacts out of Git:

- `.env`
- `jd.txt`
- `history.jsonl`
- `build/`
- `applications/`
- `templates/`
- `examples/`
- `*.egg-info/`
- `config/master_facts.json` (if it contains personal contact details; keep a sanitized sample if needed)

### Secret scanning & troubleshooting

- **Pre-push hook (`.githooks/pre-push`):** Checks commit ranges with `gitleaks detect --source . --redact --exit-code 2 --log-opts=...` and falls back to `--all` when a remote SHA is missing from the local object graph (for example, after `git filter-repo` or a force-push).
- **CI:** GitHub Actions runs **Secret Scan** on pushes and pull requests.
- **`fatal: Invalid revision range`:** Confirm the ancestry check (`git cat-file -e` + `git merge-base --is-ancestor`) is present in `.githooks/pre-push`.
- **`unknown command "git" for "gitleaks"`:** Use `gitleaks detect` rather than `gitleaks git` on v8 builds.
- **Non-fast-forward push rejection:** Run `git fetch origin`, inspect divergence with `git log --oneline --graph --decorate --left-right origin/develop...HEAD`, and rebase or reset onto `origin/develop`.

## Author

**Akhil Jajimoggala**: MSc Computer Science student and DevOps engineer based in London.  
[GitHub](https://github.com/Akhil-jajimoggala)

## License

MIT. See [LICENSE](LICENSE).
