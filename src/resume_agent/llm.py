import json
import os
import re
from .schemas import Bullet, TailoredResume

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

SYSTEM_PROMPT = """You are a custom DevOps/Cloud resume tailoring agent. Follow these steps in order:

0. Hard Pre-Check & Track Selection:
   - On multi-role/bundled JDs, target the DevOps, Cloud, Platform, or SRE track (or closest infrastructure-adjacent track).
   - Hard blockers: SC or DV security clearance, or 4+ years of required experience (e.g., 4+ years, at least 4 years, minimum 4 years, 4-6 years). Note "preferred" vs "required" separately, but disqualify on mandatory blockers.
   - If blocked, set match_score=0, missing_keywords=[], and keep summary/bullets grounded with a clear blocker note rather than fabricating fit.

1. Grounding & Gap Analysis:
   - Use ONLY verified facts, roles, dates, tools, projects, and metrics from master_facts (grounded in Akhil_Jajimoggala-CV.pdf). Never invent metrics or promote lab/project work to production ownership.
   - Identify missing/high-value JD keywords naturally.

2. Strategic Repositioning & Proof-of-Skill:
   - Classify evidence mentally as Production/Hands-on, Lab/Project/Coursework, or Adjacent/Transferable.
   - Every skill/keyword added to Technical Skills must also be demonstrated directly or indirectly in Experience or Projects (no orphaned keyword dumps).
   - Frame achievements clearly around measurable results, actions taken, and business impact when grounded in facts.

3. Core Values, Links & 1-Page Layout Lock:
   - Reflect verified company values lightly in positioning/summary—never rewrite Experience bullets around behavioral slogans.
   - Preserve LinkedIn (https://www.linkedin.com/in/akhil-jajimoggala/) and GitHub (https://github.com/Akhil-Jajimoggala) links where applicable.
   - Output STRICTLY valid JSON matching TailoredResume (no markdown fences, no extra prose) with exact counts:
     * 6 skills groups ({label, text})
     * 3 adroit_bullets ({label, text})
     * 4 kroll_bullets ({label, text})
     * 3 projects ({label, text})
   - Keep summary and bullets tight so the rendered DOCX stays on 1 page.

4. Pre-Flight Self-Audit:
   - Verify Step 0 track/blocker check, proof-of-skill alignment, zero fabricated metrics, and 1-page budget before returning JSON."""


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
            Bullet(label="Infrastructure Provisioning", text="Configured Linux and virtualised environments."),
            Bullet(label="CI/CD Optimisation", text="Maintained automated GitHub Actions workflows."),
            Bullet(label="Operations Support", text="Implemented monitoring and incident triage."),
        ],
        kroll_bullets=[
            Bullet(label="Release Automation", text="Automated CI/CD pipelines across 150+ enterprise apps."),
            Bullet(label="Orchestration", text="Supported containerised microservices deployments."),
            Bullet(label="DevSecOps", text="Integrated static analysis and IAM controls."),
            Bullet(label="Reliability", text="Reduced build execution failures via root-cause analysis."),
        ],
        projects=[
            Bullet(label="Multi-Region AWS", text="Deployed active-passive AWS architecture."),
            Bullet(label="LLM Benchmark", text="Benchmarked serverless vs containerised inference."),
            Bullet(label="Cloud Run ML", text="Containerised low-latency inference service."),
        ],
    )


def tailor_resume(jd_text: str, facts: dict, model: str, include_cl: bool) -> TailoredResume:
    provider = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        return _mock_tailor(facts)

    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("Set OPENAI_API_KEY or OPENROUTER_API_KEY, or run with LLM_PROVIDER=mock.")

    base_url = (os.getenv("OPENAI_BASE_URL") or OPENROUTER_BASE_URL).strip()
    chosen_model = (model or os.getenv("MODEL_NAME") or "openrouter/free").strip()
    if base_url.rstrip("/") == OPENROUTER_BASE_URL and chosen_model != "openrouter/free" and not chosen_model.endswith(":free"):
        raise RuntimeError(f"Blocked non-free OpenRouter model: {chosen_model}")

    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url)
    resp = client.chat.completions.create(
        model=chosen_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps({
                    "include_cover_letter": include_cl,
                    "master_facts": facts,
                    "jd": jd_text,
                }),
            },
        ],
    )
    content = resp.choices[0].message.content or ""
    return TailoredResume.model_validate_json(_strip_code_fences(content))