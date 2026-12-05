import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Award, CalendarPlus, FileSignature, History, Plus, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { ModalDialog } from "../components/ModalDialog";
import { SkillTagInput } from "../components/SkillTagInput";
import { StatusBadge } from "../components/StatusBadge";
import type { Application, DashboardMetrics, Job, StageType } from "../types";

const STAGES: StageType[] = ["APPLIED", "SCREENING", "INTERVIEW", "OFFER", "HIRED", "REJECTED"];

interface AtsPipelinePageProps {
  onOpenOfferToken: (token: string) => void;
  onOpenOnboardingToken: (token: string) => void;
  onGoSchedule: (appId: number) => void;
  announce: (msg: string) => void;
}

export function AtsPipelinePage({
  onOpenOfferToken,
  onOpenOnboardingToken,
  onGoSchedule,
  announce,
}: AtsPipelinePageProps) {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [apps, setApps] = useState<Application[]>([]);
  const [jobFilter, setJobFilter] = useState<string>("");
  const [stageFilter, setStageFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState("");
  const [topKMode, setTopKMode] = useState(false);
  const [loading, setLoading] = useState(true);

  // Create job modal state
  const [showCreateJob, setShowCreateJob] = useState(false);
  const [jobTitle, setJobTitle] = useState("");
  const [jobDept, setJobDept] = useState("Engineering");
  const [jobLoc, setJobLoc] = useState("Remote");
  const [jobType, setJobType] = useState<"FULL_TIME" | "INTERNSHIP" | "CONTRACT">("FULL_TIME");
  const [jobSkills, setJobSkills] = useState<string[]>(["Python", "FastAPI", "MySQL", "Docker"]);
  const [jobSalaryMin, setJobSalaryMin] = useState("800000");
  const [jobSalaryMax, setJobSalaryMax] = useState("1400000");
  const [jobDesc, setJobDesc] = useState("");

  // Timeline modal
  const [timelineApp, setTimelineApp] = useState<Application | null>(null);

  // Offer creation modal
  const [offerApp, setOfferApp] = useState<Application | null>(null);
  const [offerRole, setOfferRole] = useState("");
  const [offerDept, setOfferDept] = useState("Engineering");
  const [offerBase, setOfferBase] = useState("1200000");
  const [offerBonus, setOfferBonus] = useState("100000");
  const [offerEquity, setOfferEquity] = useState("ESOPs + Medical Insurance");
  const [offerStart, setOfferStart] = useState(
    new Date(Date.now() + 14 * 86400_000).toISOString().slice(0, 10)
  );

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [mData, jData] = await Promise.all([
        apiRequest<DashboardMetrics>("/dashboard/metrics"),
        apiRequest<Job[]>("/jobs"),
      ]);
      setMetrics(mData);
      setJobs(jData);

      if (topKMode && jobFilter) {
        const ranked = await apiRequest<Application[]>(`/jobs/${jobFilter}/ranked-candidates?top_k=20`);
        setApps(ranked);
      } else {
        const params = new URLSearchParams();
        if (jobFilter) params.set("job_id", jobFilter);
        if (stageFilter) params.set("stage", stageFilter);
        if (searchQuery.trim()) params.set("q", searchQuery.trim());
        const qs = params.toString() ? `?${params.toString()}` : "";
        const aData = await apiRequest<Application[]>(`/applications${qs}`);
        setApps(aData);
      }
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to load ATS data");
    } finally {
      setLoading(false);
    }
  }, [jobFilter, stageFilter, searchQuery, topKMode, announce]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleStageChange = async (appId: number, stage: StageType) => {
    try {
      await apiRequest<Application>(`/applications/${appId}/stage`, {
        method: "PATCH",
        body: JSON.stringify({ stage }),
      });
      announce(`Candidate stage updated to ${stage}`);
      await loadData();
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to update stage");
    }
  };

  const handleCreateJob = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<Job>("/jobs", {
        method: "POST",
        body: JSON.stringify({
          title: jobTitle,
          department: jobDept,
          location: jobLoc,
          employment_type: jobType,
          experience_min: 0,
          experience_max: 4,
          salary_min: Number(jobSalaryMin),
          salary_max: Number(jobSalaryMax),
          currency: "INR",
          required_skills: jobSkills,
          description: jobDesc,
          status: "OPEN",
        }),
      });
      setShowCreateJob(false);
      setJobTitle("");
      setJobDesc("");
      announce("New job requisition published");
      await loadData();
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to create job");
    }
  };

  const handleSendOffer = async (e: FormEvent) => {
    e.preventDefault();
    if (!offerApp) return;
    try {
      const created = await apiRequest<{ token: string }>("/offers", {
        method: "POST",
        body: JSON.stringify({
          application_id: offerApp.id,
          role_title: offerRole,
          department: offerDept,
          base_salary: Number(offerBase),
          bonus: Number(offerBonus),
          equity_or_stipend: offerEquity,
          currency: "INR",
          start_date: offerStart,
          expires_in_days: 7,
        }),
      });
      setOfferApp(null);
      announce("Digital offer generated and sent");
      await loadData();
      onOpenOfferToken(created.token);
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to create offer");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Applicant Tracking System (ATS)</h1>
          <p className="text-sm text-slate-600">
            Score applicants with Trie + Min-Heap ranking, manage pipeline stages, and launch offers.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreateJob(true)}
          className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-indigo-600 px-4 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          New Job Posting
        </button>
      </div>

      {/* KPI Metrics */}
      {metrics && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: "Open Roles", value: metrics.open_jobs },
            { label: "Total Applicants", value: metrics.total_applications },
            { label: "Interviews Booked", value: metrics.interviews_scheduled },
            { label: "Offers Pending", value: metrics.offers_pending },
            { label: "Offers Accepted", value: metrics.offers_accepted },
            { label: "Day-1 Ready", value: metrics.day1_ready_count },
          ].map((stat) => (
            <div key={stat.label} className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs font-medium text-slate-500">{stat.label}</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">{stat.value}</p>
            </div>
          ))}
        </div>
      )}

      {/* Filter & DSA Top-K Bar */}
      <search>
        <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex min-w-44 flex-1 flex-col gap-1">
            <label htmlFor="ats-search" className="text-xs font-medium text-slate-700">
              Search candidate or tracking code
            </label>
            <input
              id="ats-search"
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Name, email, or TRK-..."
              className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>

          <div className="flex min-w-48 flex-col gap-1">
            <label htmlFor="ats-job-filter" className="text-xs font-medium text-slate-700">
              Job Requisition
            </label>
            <select
              id="ats-job-filter"
              value={jobFilter}
              onChange={(e) => {
                setJobFilter(e.target.value);
                if (!e.target.value) setTopKMode(false);
              }}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All Requisitions</option>
              {jobs.map((j) => (
                <option key={j.id} value={String(j.id)}>
                  {j.title} ({j.applicant_count})
                </option>
              ))}
            </select>
          </div>

          <div className="flex min-w-40 flex-col gap-1">
            <label htmlFor="ats-stage-filter" className="text-xs font-medium text-slate-700">
              Pipeline Stage
            </label>
            <select
              id="ats-stage-filter"
              value={stageFilter}
              onChange={(e) => setStageFilter(e.target.value)}
              disabled={topKMode}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm disabled:opacity-50"
            >
              <option value="">All Stages</option>
              {STAGES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            disabled={!jobFilter}
            aria-pressed={topKMode}
            onClick={() => setTopKMode((v) => !v)}
            className={`inline-flex min-h-10 items-center gap-1.5 rounded-lg border px-3.5 text-sm font-semibold transition ${
              topKMode
                ? "border-indigo-600 bg-indigo-600 text-white"
                : "border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100"
            } disabled:cursor-not-allowed disabled:opacity-50`}
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            DSA Min-Heap Top-K
          </button>
        </div>
      </search>

      {/* Responsive Semantic Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div tabIndex={0} role="region" aria-labelledby="ats-table-caption" className="table-wrapper">
          <table className="tf-table text-left text-sm">
            <caption id="ats-table-caption" className="visually-hidden">
              Candidate Applications and ATS Matching Pipeline
            </caption>
            <thead className="border-b border-slate-200 text-xs font-semibold tracking-wide text-slate-600 uppercase">
              <tr>
                <th scope="col" className="px-4 py-3">Candidate</th>
                <th scope="col" className="px-4 py-3">Role</th>
                <th scope="col" className="px-4 py-3">ATS Fit</th>
                <th scope="col" className="px-4 py-3">Stage</th>
                <th scope="col" className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                    Loading applications...
                  </td>
                </tr>
              ) : apps.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                    No applications match the selected filters.
                  </td>
                </tr>
              ) : (
                apps.map((app) => (
                  <tr key={app.id} className="hover:bg-slate-50/70">
                    <td data-label="Candidate" className="px-4 py-3.5 align-top">
                      <p className="font-semibold text-slate-900">{app.candidate.full_name}</p>
                      <p className="text-xs text-slate-500">{app.candidate.email}</p>
                      <p className="mt-1 font-mono text-[11px] text-slate-400">
                        {app.tracking_code} • {app.candidate.years_experience} yrs
                      </p>
                    </td>
                    <td data-label="Role" className="px-4 py-3.5 align-top">
                      <p className="font-medium text-slate-800">{app.job_title}</p>
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {app.matched_skills.slice(0, 4).map((sk) => (
                          <span
                            key={sk}
                            className="rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700"
                          >
                            {sk}
                          </span>
                        ))}
                        {app.missing_skills.slice(0, 2).map((sk) => (
                          <span
                            key={sk}
                            className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-500 line-through"
                          >
                            {sk}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td data-label="ATS Fit" className="px-4 py-3.5 align-top">
                      <div className="flex items-center gap-2">
                        <Award className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                        <span className="font-bold text-slate-900">{app.match_score}%</span>
                      </div>
                      <progress value={app.match_score} max={100} className="mt-1.5 h-1.5 w-20" />
                    </td>
                    <td data-label="Stage" className="px-4 py-3.5 align-top">
                      <div className="flex flex-col gap-1.5">
                        <StatusBadge status={app.stage} />
                        <label htmlFor={`stage-${app.id}`} className="visually-hidden">
                          Change stage for {app.candidate.full_name}
                        </label>
                        <select
                          id={`stage-${app.id}`}
                          value={app.stage}
                          onChange={(e) => void handleStageChange(app.id, e.target.value as StageType)}
                          className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800"
                        >
                          {STAGES.map((st) => (
                            <option key={st} value={st}>
                              Move to {st}
                            </option>
                          ))}
                        </select>
                      </div>
                    </td>
                    <td data-label="Actions" className="px-4 py-3.5 align-top">
                      <div className="flex flex-wrap gap-1.5">
                        <button
                          type="button"
                          onClick={() => onGoSchedule(app.id)}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          <CalendarPlus className="h-3.5 w-3.5" aria-hidden="true" />
                          Schedule
                        </button>
                        {app.offer_token ? (
                          <button
                            type="button"
                            onClick={() => onOpenOfferToken(app.offer_token!)}
                            className="inline-flex items-center gap-1 rounded-md border border-purple-200 bg-purple-50 px-2.5 py-1.5 text-xs font-medium text-purple-800 hover:bg-purple-100"
                          >
                            <FileSignature className="h-3.5 w-3.5" aria-hidden="true" />
                            Offer ({app.offer_status})
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => {
                              setOfferApp(app);
                              setOfferRole(app.job_title || "Software Engineer");
                            }}
                            className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-medium text-indigo-800 hover:bg-indigo-100"
                          >
                            <FileSignature className="h-3.5 w-3.5" aria-hidden="true" />
                            Send Offer
                          </button>
                        )}
                        {app.onboarding_token && (
                          <button
                            type="button"
                            onClick={() => onOpenOnboardingToken(app.onboarding_token!)}
                            className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-medium text-emerald-800 hover:bg-emerald-100"
                          >
                            Onboarding
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setTimelineApp(app)}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
                        >
                          <History className="h-3.5 w-3.5" aria-hidden="true" />
                          Timeline
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Job Modal */}
      <ModalDialog open={showCreateJob} onClose={() => setShowCreateJob(false)} title="Publish New Job Requisition">
        <form onSubmit={handleCreateJob} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="job-title" className="text-sm font-medium">Job title *</label>
              <input
                id="job-title"
                required
                value={jobTitle}
                onChange={(e) => setJobTitle(e.target.value)}
                className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="job-dept" className="text-sm font-medium">Department *</label>
              <input
                id="job-dept"
                required
                value={jobDept}
                onChange={(e) => setJobDept(e.target.value)}
                className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="job-loc" className="text-sm font-medium">Location *</label>
              <input
                id="job-loc"
                required
                value={jobLoc}
                onChange={(e) => setJobLoc(e.target.value)}
                className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="job-type" className="text-sm font-medium">Employment type</label>
              <select
                id="job-type"
                value={jobType}
                onChange={(e) => setJobType(e.target.value as "FULL_TIME" | "INTERNSHIP" | "CONTRACT")}
                className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="FULL_TIME">Full Time</option>
                <option value="INTERNSHIP">Internship</option>
                <option value="CONTRACT">Contract</option>
              </select>
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="job-smin" className="text-sm font-medium">Salary min (INR)</label>
              <input
                id="job-smin"
                type="number"
                value={jobSalaryMin}
                onChange={(e) => setJobSalaryMin(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="job-smax" className="text-sm font-medium">Salary max (INR)</label>
              <input
                id="job-smax"
                type="number"
                value={jobSalaryMax}
                onChange={(e) => setJobSalaryMax(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
          </div>
          <SkillTagInput label="Required Skills" skills={jobSkills} onChange={setJobSkills} />
          <div className="flex flex-col gap-1">
            <label htmlFor="job-desc" className="text-sm font-medium">Role description *</label>
            <textarea
              id="job-desc"
              required
              minLength={10}
              rows={3}
              value={jobDesc}
              onChange={(e) => setJobDesc(e.target.value)}
              className="tf-input rounded-lg border border-slate-300 p-3 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreateJob(false)} className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm">
              Cancel
            </button>
            <button type="submit" className="min-h-11 rounded-lg bg-indigo-600 px-5 text-sm font-semibold text-white">
              Publish Role
            </button>
          </div>
        </form>
      </ModalDialog>

      {/* Send Digital Offer Modal */}
      <ModalDialog
        open={offerApp !== null}
        onClose={() => setOfferApp(null)}
        title={offerApp ? `Generate Digital Offer for ${offerApp.candidate.full_name}` : "Send Offer"}
      >
        <form onSubmit={handleSendOffer} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="off-role" className="text-sm font-medium">Offer role title *</label>
              <input
                id="off-role"
                required
                value={offerRole}
                onChange={(e) => setOfferRole(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="off-dept" className="text-sm font-medium">Department *</label>
              <input
                id="off-dept"
                required
                value={offerDept}
                onChange={(e) => setOfferDept(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="flex flex-col gap-1">
              <label htmlFor="off-base" className="text-sm font-medium">Base salary (INR) *</label>
              <input
                id="off-base"
                type="number"
                required
                min={1}
                value={offerBase}
                onChange={(e) => setOfferBase(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="off-bonus" className="text-sm font-medium">Bonus</label>
              <input
                id="off-bonus"
                type="number"
                min={0}
                value={offerBonus}
                onChange={(e) => setOfferBonus(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="off-start" className="text-sm font-medium">Day-1 start date *</label>
              <input
                id="off-start"
                type="date"
                required
                value={offerStart}
                onChange={(e) => setOfferStart(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="off-eq" className="text-sm font-medium">Equity / Stipend / Benefits</label>
            <input
              id="off-eq"
              value={offerEquity}
              onChange={(e) => setOfferEquity(e.target.value)}
              className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOfferApp(null)} className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm">
              Cancel
            </button>
            <button type="submit" className="min-h-11 rounded-lg bg-indigo-600 px-5 text-sm font-semibold text-white">
              Generate &amp; Send Offer
            </button>
          </div>
        </form>
      </ModalDialog>

      {/* Audit Timeline Modal */}
      <ModalDialog
        open={timelineApp !== null}
        onClose={() => setTimelineApp(null)}
        title={timelineApp ? `Hiring Audit Log — ${timelineApp.candidate.full_name}` : "Timeline"}
      >
        {timelineApp && (
          <ol className="space-y-3 border-l-2 border-indigo-200 pl-4">
            {timelineApp.events.map((ev) => (
              <li key={ev.id} className="space-y-0.5">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-indigo-700">{ev.event_type.replaceAll("_", " ")}</span>
                  <span className="text-slate-400">{new Date(ev.created_at).toLocaleString()}</span>
                </div>
                <p className="text-sm text-slate-800">{ev.details}</p>
                <p className="text-xs text-slate-500">Actor: {ev.actor}</p>
              </li>
            ))}
          </ol>
        )}
      </ModalDialog>
    </div>
  );
}
