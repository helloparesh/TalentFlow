import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Download, FileCheck, Lock, ShieldCheck, Upload, XCircle } from "lucide-react";
import { apiRequest, downloadUrl } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { OnboardingPlan, OnboardingTask } from "../types";

interface OnboardingPageProps {
  isAuthenticated: boolean;
  activeToken: string | null;
  onSelectToken: (token: string | null) => void;
  announce: (msg: string) => void;
}

const DOC_TYPE_FOR_TASK: Record<string, string> = {
  kyc_identity: "GOVERNMENT_ID",
  tax_bank_setup: "BANK_DETAILS",
  nda_sign: "SIGNED_NDA",
};

export function OnboardingPage({
  isAuthenticated,
  activeToken,
  onSelectToken,
  announce,
}: OnboardingPageProps) {
  const [plans, setPlans] = useState<OnboardingPlan[]>([]);
  const [portalPlan, setPortalPlan] = useState<OnboardingPlan | null>(null);
  const [tokenInput, setTokenInput] = useState(activeToken || "onb_demo_priya_2026");
  const [uploadingTaskId, setUploadingTaskId] = useState<number | null>(null);
  const [error, setError] = useState("");

  const loadPlans = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const data = await apiRequest<OnboardingPlan[]>("/onboarding");
      setPlans(data);
    } catch {
      // ignore if not authenticated
    }
  }, [isAuthenticated]);

  const loadPortal = useCallback(async (token: string) => {
    setError("");
    try {
      const data = await apiRequest<OnboardingPlan>(`/public/onboarding/${encodeURIComponent(token)}`);
      setPortalPlan(data);
      setTokenInput(token);
    } catch (err) {
      setPortalPlan(null);
      setError(err instanceof Error ? err.message : "Onboarding portal not found");
    }
  }, []);

  useEffect(() => {
    void loadPlans();
  }, [loadPlans]);

  useEffect(() => {
    if (activeToken) {
      void loadPortal(activeToken);
    }
  }, [activeToken, loadPortal]);

  const handleTaskComplete = async (task: OnboardingTask) => {
    if (!portalPlan) return;
    setError("");
    try {
      const updated = await apiRequest<OnboardingPlan>(
        `/public/onboarding/${portalPlan.portal_token}/tasks/${task.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: "COMPLETED" }),
        }
      );
      setPortalPlan(updated);
      announce(`Task '${task.title}' completed. Readiness: ${updated.readiness_percent}%`);
      await loadPlans();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task");
    }
  };

  const handleDocumentUpload = async (task: OnboardingTask, file: File) => {
    if (!portalPlan) return;
    setUploadingTaskId(task.id);
    setError("");
    try {
      const form = new FormData();
      form.append("doc_type", DOC_TYPE_FOR_TASK[task.task_key] || "OTHER");
      form.append("task_id", String(task.id));
      form.append("file", file);
      await apiRequest(`/public/onboarding/${portalPlan.portal_token}/documents`, {
        method: "POST",
        body: form,
      });
      await loadPortal(portalPlan.portal_token);
      await loadPlans();
      announce(`Document '${file.name}' uploaded for verification`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploadingTaskId(null);
    }
  };

  const handleVerifyDoc = async (docId: number, verificationStatus: "VERIFIED" | "REJECTED") => {
    if (!portalPlan) return;
    setError("");
    try {
      const updated = await apiRequest<OnboardingPlan>(
        `/onboarding/${portalPlan.id}/documents/${docId}/verify`,
        {
          method: "PATCH",
          body: JSON.stringify({
            verification_status: verificationStatus,
            reviewer_notes: verificationStatus === "VERIFIED" ? "Verified by HR" : "Please re-upload clearer copy",
          }),
        }
      );
      setPortalPlan(updated);
      announce(`Document marked ${verificationStatus}`);
      await loadPlans();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed");
    }
  };

  const handleDay1Approve = async () => {
    if (!portalPlan) return;
    setError("");
    try {
      const updated = await apiRequest<OnboardingPlan>(`/onboarding/${portalPlan.id}/approve`, {
        method: "POST",
      });
      setPortalPlan(updated);
      announce("Day-1 Readiness approved!");
      await loadPlans();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Paperless Onboarding &amp; Day-1 Readiness</h1>
          <p className="text-sm text-slate-600">
            Dependency-ordered onboarding checklists (Kahn&apos;s DAG Topological Sort), document uploads, and HR verification.
          </p>
        </div>

        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            onSelectToken(tokenInput.trim());
          }}
        >
          <label htmlFor="onb-token-input" className="visually-hidden">
            Onboarding portal token
          </label>
          <input
            id="onb-token-input"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="onb_..."
            className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 font-mono text-xs"
          />
          <button
            type="submit"
            className="min-h-10 rounded-lg bg-slate-900 px-3.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Load Portal
          </button>
        </form>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-800">
          {error}
        </p>
      )}

      {portalPlan && (
        <section className="space-y-6 rounded-2xl border border-emerald-200 bg-white p-6 shadow-sm">
          {/* Header & Readiness Progress */}
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-5">
            <div>
              <span className="font-mono text-xs text-emerald-700">PORTAL: {portalPlan.portal_token}</span>
              <h2 className="mt-1 text-xl font-bold text-slate-900">
                {portalPlan.candidate_name} — {portalPlan.role_title}
              </h2>
              <p className="text-sm text-slate-600">
                {portalPlan.department} • Target Day 1: <strong>{portalPlan.start_date}</strong>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge status={portalPlan.status} />
              {isAuthenticated && portalPlan.readiness_percent >= 100 && portalPlan.status !== "COMPLETED" && (
                <button
                  type="button"
                  onClick={() => void handleDay1Approve()}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-emerald-600 px-4 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                  Approve Day-1 Readiness
                </button>
              )}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-sm font-semibold">
              <span className="text-slate-700">Day-1 Readiness Progress</span>
              <span className="text-emerald-700">{portalPlan.readiness_percent}%</span>
            </div>
            <progress
              value={portalPlan.readiness_percent}
              max={100}
              className="h-3 w-full overflow-hidden rounded-full"
            />
          </div>

          {/* DAG Tasks */}
          <div className="space-y-3">
            <h3 className="text-sm font-bold tracking-wide text-slate-700 uppercase">
              Prerequisite DAG Checklist
            </h3>
            <ol className="space-y-3">
              {portalPlan.tasks.map((task) => {
                const isLocked = task.status === "LOCKED";
                return (
                  <li
                    key={task.id}
                    className={`rounded-xl border p-4 transition ${
                      isLocked
                        ? "border-slate-200 bg-slate-50/70 opacity-80"
                        : task.status === "COMPLETED"
                        ? "border-emerald-200 bg-emerald-50/40"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-600">
                            {task.category}
                          </span>
                          <h4 className="font-semibold text-slate-900">{task.title}</h4>
                          <StatusBadge status={task.status} />
                        </div>
                        <p className="text-sm text-slate-600">{task.description}</p>
                        {task.prerequisite_keys.length > 0 && (
                          <p className="flex items-center gap-1 text-xs text-slate-500">
                            {isLocked && <Lock className="h-3.5 w-3.5" aria-hidden="true" />}
                            Prerequisites: {task.prerequisite_keys.join(", ")}
                          </p>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {!isLocked && task.status !== "COMPLETED" && task.requires_document && (
                          <label className="inline-flex min-h-10 cursor-pointer items-center gap-1.5 rounded-lg border border-indigo-300 bg-indigo-50 px-3 text-xs font-semibold text-indigo-800 hover:bg-indigo-100">
                            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>{uploadingTaskId === task.id ? "Uploading..." : "Upload Document"}</span>
                            <input
                              type="file"
                              accept=".pdf,.png,.jpg,.jpeg,.doc,.docx"
                              className="visually-hidden"
                              onChange={(e) => {
                                const file = e.target.files?.[0];
                                if (file) void handleDocumentUpload(task, file);
                              }}
                            />
                          </label>
                        )}

                        {!isLocked && task.status !== "COMPLETED" && (!task.requires_document || isAuthenticated) && (
                          <button
                            type="button"
                            onClick={() => void handleTaskComplete(task)}
                            className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 text-xs font-semibold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Mark Complete
                          </button>
                        )}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>

          {/* Uploaded Documents & HR Verification */}
          <div className="space-y-3 border-t border-slate-200 pt-5">
            <h3 className="text-sm font-bold tracking-wide text-slate-700 uppercase">
              Uploaded Verification Documents ({portalPlan.documents.length})
            </h3>
            {portalPlan.documents.length === 0 ? (
              <p className="text-sm text-slate-500">
                No documents uploaded yet. Upload documents on pending tasks above to unlock downstream onboarding steps.
              </p>
            ) : (
              <ul className="grid gap-3 md:grid-cols-2">
                {portalPlan.documents.map((doc) => (
                  <li
                    key={doc.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5"
                  >
                    <div>
                      <p className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                        <FileCheck className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                        {doc.file_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {doc.doc_type} • {(doc.file_size / 1024).toFixed(1)} KB
                      </p>
                      <div className="mt-1.5">
                        <StatusBadge status={doc.verification_status} />
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <a
                        href={downloadUrl(
                          `/public/onboarding/${portalPlan.portal_token}/documents/${doc.id}/download`
                        )}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3.5 w-3.5" aria-hidden="true" />
                        File
                      </a>
                      {isAuthenticated && doc.verification_status !== "VERIFIED" && (
                        <>
                          <button
                            type="button"
                            onClick={() => void handleVerifyDoc(doc.id, "VERIFIED")}
                            className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Verify
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleVerifyDoc(doc.id, "REJECTED")}
                            className="inline-flex items-center gap-1 rounded-md bg-rose-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                          >
                            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      )}

      {/* HR Cohort Summary Table */}
      {isAuthenticated && (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <div tabIndex={0} role="region" aria-labelledby="onb-cohort-cap" className="table-wrapper">
            <table className="tf-table text-left text-sm">
              <caption id="onb-cohort-cap" className="visually-hidden">
                Active Onboarding Cohort
              </caption>
              <thead className="border-b border-slate-200 text-xs font-semibold tracking-wide text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">New Hire</th>
                  <th scope="col" className="px-4 py-3">Role &amp; Day 1</th>
                  <th scope="col" className="px-4 py-3">Readiness</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {plans.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/70">
                    <td data-label="New Hire" className="px-4 py-3.5">
                      <p className="font-semibold text-slate-900">{p.candidate_name}</p>
                      <p className="font-mono text-xs text-slate-500">{p.portal_token}</p>
                    </td>
                    <td data-label="Role & Day 1" className="px-4 py-3.5">
                      <p className="font-medium text-slate-800">{p.role_title}</p>
                      <p className="text-xs text-slate-500">Start: {p.start_date}</p>
                    </td>
                    <td data-label="Readiness" className="px-4 py-3.5">
                      <span className="font-bold text-slate-900">{p.readiness_percent}%</span>
                    </td>
                    <td data-label="Status" className="px-4 py-3.5">
                      <StatusBadge status={p.status} />
                    </td>
                    <td data-label="Actions" className="px-4 py-3.5">
                      <button
                        type="button"
                        onClick={() => onSelectToken(p.portal_token)}
                        className="rounded-md bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                      >
                        Open Portal &amp; Verify Docs
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
