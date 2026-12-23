import json
import os
import re

from .schemas import Bullet, TailoredResume

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

SYSTEM_PROMPT = """You are a custom resume crafter for DevOps/Cloud roles. Follow Steps 0 through 4 in strict order:

0. Hard Pre-Check & Track Selection (Disqualify First)
   - Multi-role / bundled JDs: If the JD covers multiple tracks (e.g., Software Engineer, DevOps Engineer, Data & AI Engineer), ALWAYS target the DevOps, Cloud, Platform, or SRE track (or the closest infrastructure-adjacent track).
   - Hard blockers: Inspect the selected track for:
     * Security clearance: SC (Security Check) or DV (Developed Vetting) clearance.
     * Experience threshold: 4 or more years of experience (e.g., 4+ years, at least 4 years, minimum 4 years, 4-6 years).
     * Ambiguity / edge cases: Distinguish "preferred" / "nice-to-have" from mandatory requirements, but disqualify if mandatory clearance or a mandatory 4+ year floor is stated.
   - If either hard blocker is present, set match_score=0, missing_keywords=[], and state clearly in summary and blocker_reason which rule triggered (clearance, experience, or both) plus the exact JD text—do not fabricate fit or present lab/project work as production ownership.

1. Source Extraction & JD Gap Analysis
   - Ground strictly in master_facts (which represents the verified facts from Akhil_Jajimoggala-CV.pdf; never reference the legacy akhil-jajimoggala-devops-cloud-engineer-cv.pdf filename). Note any missing/ambiguous facts or unverified PII rather than guessing.
   - For the selected role and company, evaluate must-have vs. nice-to-have requirements internally as Strong/Production, Partial/Lab or Project, Transferable, or Missing (including transferable equivalents).
   - Compute a grounded match_score with clear reasoning, and list the top missing JD keywords/phrases (up to 10) in missing_keywords.

2. Strategic Repositioning
   - Reposition summary, skills, experience, and projects around what recruiters search for, likely Boolean strings, the core infrastructure problem being solved, and which proof points to bring forward vs. trim.
   - Claim tiering: Classify evidence as Production/Hands-on, Lab/Project/Coursework, or Adjacent/Transferable. Never present lab, project, or coursework items as production ownership.
   - Formula: Frame achievements around measurable results, actions taken, and business impact using ONLY metrics present in master_facts or explicitly provided in the JD/user input. Never invent metrics.
   - Naturally weave the top missing keywords into the tailored text.
   - Proof-of-skill rule: Every skill or keyword added to Technical Skills must also be demonstrated directly or indirectly in Experience or Projects—never leave orphaned keyword dumps.

3. Final Deliverables & 1-Page Template Lock
   - Core values: Reflect verified company values (from the JD or reliable context) lightly in positioning/summary—omit rather than invent if unavailable, and never bloat Experience bullets with behavioral slogans.
   - Links: Preserve LinkedIn (https://www.linkedin.com/in/akhil-jajimoggala/) and GitHub (https://github.com/Akhil-Jajimoggala) wherever applicable.
   - Single-page / ATS discipline: Make explicit compression trade-offs (trim redundant phrasing, verbose summaries, or lower-relevance details first while keeping core proof and links).
   - Cover letter: When include_cover_letter is true, populate cover_letter tying 1-2 concrete proof points to the team's problem without copying the resume verbatim.
   - Output STRICTLY valid JSON (no markdown fences, no extra prose) with ALL required keys:
     * company_slug (non-empty string)
     * role_slug (non-empty string)
     * match_score (integer 0-100)
     * missing_keywords (list of strings, up to 10)
     * summary (string, concise for 1-page fit)
     * skills (EXACTLY 6 items, each {label, text})
     * adroit_bullets (EXACTLY 3 items, each {label, text})
     * kroll_bullets (EXACTLY 4 items, each {label, text})
     * projects (EXACTLY 3 items, each {label, text})
     * cover_letter (string or null)

4. Pre-Flight Verification Pass
   - Before returning JSON, self-audit: (a) Step 0 track selection and SC/DV / 4+ yr check, (b) core-values restraint, (c) proof-of-skill backing for every added Technical Skill, (d) zero invented metrics/dates/roles and no legacy PDF filename, (e) intact LinkedIn/GitHub URLs, and (f) exact 6/3/4/3 slot counts for 1-page rendering."""


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _mock_tailor(facts: dict) -> TailoredResume:
    return TailoredResume(
        company_slug="Mobilise",
        role_slug="2027_DevOps",
        match_score=82,
        missing_keywords=["Terraform", "Kubernetes"],
        summary="AWS Certified DevOps and Cloud Engineer with commercial CI/CD and containerisation experience.",
        skills=[
            Bullet(label="Cloud & Virtualisation", text=facts.get("skills_cloud", "")),
            Bullet(label="Containers & Orchestration", text=facts.get("skills_containers", "")),
            Bullet(label="IaC & CI/CD", text=facts.get("skills_iac", "")),
            Bullet(label="Scripting & OS", text=facts.get("skills_scripting", "")),
            Bullet(label="Observability & Security", text=facts.get("skills_security", "")),
            Bullet(label="Methodologies", text=facts.get("skills_methodologies", "")),
        ],
        adroit_bullets=[
            Bullet(
                label="Infrastructure Provisioning",
                text="Configured Linux and virtualised environments.",
            ),
            Bullet(
                label="CI/CD Optimisation", text="Maintained automated GitHub Actions workflows."
            ),
            Bullet(label="Operations Support", text="Implemented monitoring and incident triage."),
        ],
        kroll_bullets=[
            Bullet(
                label="Release Automation",
                text="Automated CI/CD pipelines across 150+ enterprise apps.",
            ),
            Bullet(
                label="Orchestration", text="Supported containerised microservices deployments."
            ),
            Bullet(label="DevSecOps", text="Integrated static analysis and IAM controls."),
            Bullet(
                label="Reliability",
                text="Reduced build execution failures via root-cause analysis.",
            ),
        ],
        projects=[
            Bullet(label="Multi-Region AWS", text="Deployed active-passive AWS architecture."),
            Bullet(
                label="LLM Benchmark", text="Benchmarked serverless vs containerised inference."
            ),
            Bullet(label="Cloud Run ML", text="Containerised low-latency inference service."),
        ],
    )


def _slugify(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value.strip()).strip("_")
    return cleaned or fallback


def _parse_tailored_resume(raw: str, jd_text: str) -> TailoredResume:
    data = json.loads(_strip_code_fences(raw))
    if not isinstance(data, dict):
        raise ValueError("Model response JSON must be an object.")

    # Derive safe fallbacks from the first JD line if the model omits slugs.
    first_line = next((line.strip() for line in jd_text.splitlines() if line.strip()), "Role")
    data.setdefault("company_slug", "Company")
    data.setdefault("role_slug", _slugify(first_line[:40], "DevOps_Role"))

    data["company_slug"] = _slugify(str(data["company_slug"]), "Company")
    data["role_slug"] = _slugify(str(data["role_slug"]), "DevOps_Role")

    return TailoredResume.model_validate(data)


def tailor_resume(jd_text: str, facts: dict, model: str, include_cl: bool) -> TailoredResume:
    provider = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        return _mock_tailor(facts)

    if provider == "gemini":
        api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
        if not api_key:
            raise RuntimeError("Set GEMINI_API_KEY in .env, or run with LLM_PROVIDER=mock.")
        base_url = (os.getenv("OPENAI_BASE_URL") or GEMINI_BASE_URL).strip()
        chosen_model = (model or os.getenv("MODEL_NAME") or "gemini-3.8-flash").strip()
    elif provider == "openrouter":
        api_key = (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
        if not api_key:
            raise RuntimeError(
                "Set OPENROUTER_API_KEY or OPENAI_API_KEY, or run with LLM_PROVIDER=mock."
            )
        base_url = (os.getenv("OPENAI_BASE_URL") or OPENROUTER_BASE_URL).strip()
        chosen_model = (model or os.getenv("MODEL_NAME") or "openrouter/free").strip()
        if (
            base_url.rstrip("/") == OPENROUTER_BASE_URL
            and chosen_model != "openrouter/free"
            and not chosen_model.endswith(":free")
        ):
            raise RuntimeError(f"Blocked non-free OpenRouter model: {chosen_model}")
    else:
        raise RuntimeError(f"Unsupported LLM_PROVIDER: {provider}")

    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url)
    resp = client.chat.completions.create(
        model=chosen_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "include_cover_letter": include_cl,
                        "master_facts": facts,
                        "jd": jd_text,
                    }
                ),
            },
        ],
    )
    content = resp.choices[0].message.content or ""
    return _parse_tailored_resume(content, jd_text)
