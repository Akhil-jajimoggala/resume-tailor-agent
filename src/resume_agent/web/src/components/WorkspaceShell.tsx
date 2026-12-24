import { useEffect, useState } from "react";
import { ApplicationSummary, listApplications, startRun } from "../api/client";

type NavSection = "applications" | "facts" | "settings";
type MobilePane = "list" | "detail";

export function WorkspaceShell() {
  const [section, setSection] = useState<NavSection>("applications");
  const [mobilePane, setMobilePane] = useState<MobilePane>("list");
  const [apps, setApps] = useState<ApplicationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>("Ready");

  useEffect(() => {
    listApplications()
      .then((items) => {
        setApps(items);
        if (items[0]) setSelectedId(items[0].id);
      })
      .catch((err: Error) => setStatusMsg(err.message));
  }, []);

  const selectedApp = apps.find((a) => a.id === selectedId) ?? null;

  async function handlePrimaryAction() {
    if (!selectedApp) return;
    try {
      const job = await startRun({ application_id: selectedApp.id });
      setStatusMsg(`Queued job ${job.job_id} for ${selectedApp.company}`);
    } catch (err) {
      setStatusMsg((err as Error).message);
    }
  }

  return (
    <div className="m3-shell">
      <nav className="m3-rail" aria-label="Primary sections">
        {(["applications", "facts", "settings"] as NavSection[]).map((key) => (
          <button
            key={key}
            type="button"
            className="m3-rail-btn"
            aria-current={section === key ? "page" : undefined}
            onClick={() => setSection(key)}
          >
            {key === "applications" ? "Apps" : key === "facts" ? "Facts" : "Cfg"}
          </button>
        ))}
      </nav>

      <div className="m3-mobile-tabs" role="tablist" aria-label="Workspace tabs">
        <button
          type="button"
          role="tab"
          aria-selected={section === "applications" && mobilePane === "list"}
          onClick={() => {
            setSection("applications");
            setMobilePane("list");
          }}
        >
          Applications
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={section === "applications" && mobilePane === "detail"}
          onClick={() => {
            setSection("applications");
            setMobilePane("detail");
          }}
        >
          Revision
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={section === "facts"}
          onClick={() => {
            setSection("facts");
            setMobilePane("detail");
          }}
        >
          Master Facts
        </button>
      </div>

      <aside className="m3-list-pane" data-mobile-hidden={mobilePane !== "list"}>
        <h2>{section === "facts" ? "Fact Sections" : "Applications"}</h2>
        <ul>
          {apps.map((app) => (
            <li key={app.id}>
              <button
                type="button"
                onClick={() => {
                  setSelectedId(app.id);
                  setMobilePane("detail");
                }}
              >
                <strong>{app.role}</strong> — {app.company}
                {app.locked ? " (locked)" : ""}
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <main className="m3-detail-pane" data-mobile-hidden={mobilePane !== "detail"}>
        <header>
          <h1>{selectedApp ? `${selectedApp.role} · ${selectedApp.company}` : "Workspace"}</h1>
          <p role="status">{statusMsg}</p>
        </header>

        <section aria-label="Active workspace content">
          {section === "applications" && (
            <p>
              Slot for <code>u2</code>: inline PDF viewer, verifier warnings, and gated download.
            </p>
          )}
          {section === "facts" && (
            <p>
              Slot for <code>u3</code>: Master Facts form editor and JSON toggle (future runs only).
            </p>
          )}
          {section === "settings" && (
            <p>Local API target: <code>http://127.0.0.1:8000</code></p>
          )}
        </section>

        <div className="m3-sticky-bar">
          <button type="button" className="m3-cta" onClick={handlePrimaryAction}>
            Tailor &amp; Queue Run
          </button>
        </div>
      </main>
    </div>
  );
}
