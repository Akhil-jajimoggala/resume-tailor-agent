const API_BASE = "http://127.0.0.1:8000";

export interface ApplicationSummary {
  id: string;
  role: string;
  company: string;
  locked: boolean;
  latest_revision?: string;
}

export async function listApplications(): Promise<ApplicationSummary[]> {
  const res = await fetch(`${API_BASE}/applications`);
  if (!res.ok) {
    throw new Error(`Failed to load applications (${res.status})`);
  }
  return res.json();
}

export async function startRun(payload: {
  application_id: string;
  force_blockers?: boolean;
}): Promise<{ job_id: string }> {
  const res = await fetch(`${API_BASE}/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Failed to start run (${res.status})`);
  }
  return res.json();
}
