import { useEffect, useState, type FormEvent } from "react";
import { Briefcase, Calendar, CheckCircle2, ExternalLink, MapPin, Search, Upload } from "lucide-react";
import { apiRequest, downloadUrl } from "../api/client";
import { ModalDialog } from "../components/ModalDialog";
import { SkillTagInput } from "../components/SkillTagInput";
import { StatusBadge } from "../components/StatusBadge";
import type { Application, Job, PublicTracking } from "../types";

interface CareerPortalPageProps {
  onOpenOfferToken: (token: string) => void;
  onOpenOnboardingToken: (token: string) => void;
  announce: (msg: string) => void;
}

export function CareerPortalPage({
  onOpenOfferToken,
  onOpenOnboardingToken,
  announce,
}: CareerPortalPageProps) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);

  // Application form state
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [yearsExp, setYearsExp] = useState("1");
  const [skills, setSkills] = useState<string[]>(["Python", "FastAPI", "MySQL"]);
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [applyError, setApplyError] = useState("");
  const [submittedApp, setSubmittedApp] = useState<Application | null>(null);

  // Self-service tracker state
  const [trackingQuery, setTrackingQuery] = useState("");
  const [trackingResult, setTrackingResult] = useState<PublicTracking | null>(null);
  const [trackingError, setTrackingError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const data = await apiRequest<Job[]>("/public/jobs");
        setJobs(data);
      } catch (err) {
        announce(err instanceof Error ? err.message : "Failed to load open jobs");
      } finally {
        setLoading(false);
      }
    })();
  }, [announce]);

  const handleApplySubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedJob) return;
    setSubmitting(true);
    setApplyError("");

    try {
      const form = new FormData();
      form.append("full_name", fullName);
      form.append("email", email);
      form.append("phone", phone);
      form.append("location", location);
      form.append("years_experience", yearsExp);
      form.append("skills", JSON.stringify(skills));
      form.append("portfolio_url", portfolioUrl);
      form.append("notes", notes);
      if (resumeFile) {
        form.append("resume", resumeFile);
      }
      const created = await apiRequest<Application>(`/public/jobs/${selectedJob.id}/apply`, {
        method: "POST",
        body: form,
      });
      setSubmittedApp(created);
      setTrackingQuery(created.tracking_code);
      announce(`Application submitted. Tracking code ${created.tracking_code}`);
      setJobs((prev) =>
        prev.map((j) => (j.id === selectedJob.id ? { ...j, applicant_count: j.applicant_count + 1 } : j))
      );
    } catch (err) {
      setApplyError(err instanceof Error ? err.message : "Submission failed");
    } finally {
      setSubmitting(false);
    }
  };

  const lookupTracking = async (codeOverride?: string) => {
    const code = (codeOverride ?? trackingQuery).trim().toUpperCase();
    if (!code) return;
    setTrackingQuery(code);
    setTrackingError("");
    try {
      const data = await apiRequest<PublicTracking>(`/public/applications/track/${encodeURIComponent(code)}`);
      setTrackingResult(data);
      announce(`Loaded application status for ${data.candidate_name}`);
    } catch (err) {
      setTrackingResult(null);
      setTrackingError(err instanceof Error ? err.message : "Tracking code not found");
    }
  };

  const openApplyModal = (job: Job) => {
    setSelectedJob(job);
    setSubmittedApp(null);
    setApplyError("");
  };

  return (
    <div className="space-y-8">
      {/* Hero + Self-Service Tracker */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
          <div className="space-y-3 lg:col-span-7">
            <span className="inline-flex items-center rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
              Ravionics Career Portal
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              From First Application to Day-1 Readiness
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-base">
              Explore open engineering roles, submit your application with instant ATS skill matching,
              self-track interviews, sign digital offers, and complete paperless onboarding online.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 lg:col-span-5">
            <h2 className="text-sm font-semibold text-slate-900">Track Your Application</h2>
            <p className="mt-1 text-xs text-slate-600">
              Enter your tracking code or click a seeded sample to inspect the candidate journey.
            </p>
            <search>
              <form
                className="mt-3 flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  void lookupTracking();
                }}
              >
                <label htmlFor="tracking-code-input" className="visually-hidden">
                  Application tracking code
                </label>
                <input
                  id="tracking-code-input"
                  name="tracking_code"
                  type="search"
                  value={trackingQuery}
                  onChange={(e) => setTrackingQuery(e.target.value)}
                  placeholder="e.g. TRK-AARAV01"
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  className="min-h-11 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
                />
                <button
                  type="submit"
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-lg bg-slate-900 px-4 text-sm font-semibold text-white hover:bg-slate-800"
                >
                  <Search className="h-4 w-4" aria-hidden="true" />
                  Track
                </button>
              </form>
            </search>
            <div className="mt-2.5 flex flex-wrap gap-1.5 text-xs">
              <span className="text-slate-500">Samples:</span>
              {["TRK-AARAV01", "TRK-KABIR03", "TRK-PRIYA02"].map((code) => (
                <button
                  key={code}
                  type="button"
                  onClick={() => void lookupTracking(code)}
                  className="rounded border border-slate-300 bg-white px-2 py-0.5 font-mono text-slate-700 hover:bg-slate-100"
                >
                  {code}
                </button>
              ))}
            </div>
          </div>
        </div>

        {trackingError && (
          <p role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-800">
            {trackingError}
          </p>
        )}

        {trackingResult && (
          <div className="mt-6 rounded-xl border border-indigo-200 bg-indigo-50/40 p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="font-mono text-xs text-indigo-700">{trackingResult.tracking_code}</p>
                <h3 className="text-lg font-semibold text-slate-900">
                  {trackingResult.candidate_name} — {trackingResult.job_title}
                </h3>
                <p className="text-xs text-slate-600">
                  Department: {trackingResult.department} • ATS Match: {trackingResult.match_score}%
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={trackingResult.stage} />
                {trackingResult.offer_token && (
                  <button
                    type="button"
                    onClick={() => onOpenOfferToken(trackingResult.offer_token!)}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    Open Digital Offer ({trackingResult.offer_status})
                  </button>
                )}
                {trackingResult.onboarding_token && (
                  <button
                    type="button"
                    onClick={() => onOpenOnboardingToken(trackingResult.onboarding_token!)}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-emerald-600 px-3 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    Open Onboarding Portal ({trackingResult.onboarding_status})
                  </button>
                )}
              </div>
            </div>

            {trackingResult.interviews.length > 0 && (
              <div className="mt-4 space-y-2">
                <h4 className="text-xs font-semibold tracking-wide text-slate-700 uppercase">
                  Scheduled Interviews
                </h4>
                <ul className="grid gap-2 sm:grid-cols-2">
                  {trackingResult.interviews.map((iv) => (
                    <li
                      key={iv.id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">{iv.round_name}</p>
                        <p className="text-slate-600">
                          {new Date(iv.scheduled_start).toLocaleString()} • {iv.status}
                        </p>
                      </div>
                      <a
                        href={downloadUrl(`/interviews/${iv.id}/ics`)}
                        className="rounded border border-slate-300 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50"
                      >
                        .ICS
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Open Job Postings */}
      <section aria-labelledby="open-roles-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 id="open-roles-heading" className="text-xl font-bold text-slate-900">
            Open Requisitions ({jobs.length})
          </h2>
        </div>

        {loading ? (
          <p className="text-sm text-slate-500">Loading open positions...</p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {jobs.map((job) => (
              <article
                key={job.id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-indigo-300"
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
                      {job.department}
                    </span>
                    <StatusBadge status={job.status} />
                  </div>
                  <h3 className="text-lg font-bold text-slate-900">{job.title}</h3>
                  <div className="flex flex-wrap gap-3 text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                      {job.location}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                      {job.employment_type.replaceAll("_", " ")}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                      {job.experience_min}-{job.experience_max} yrs
                    </span>
                  </div>
                  <p className="text-sm leading-relaxed text-slate-600">{job.description}</p>
                  <p className="text-xs font-semibold text-slate-800">
                    Compensation: {job.currency} {job.salary_min.toLocaleString()} – {job.salary_max.toLocaleString()}
                  </p>
                  <ul className="flex flex-wrap gap-1.5" aria-label="Required skills">
                    {job.required_skills.map((skill) => (
                      <li
                        key={skill}
                        className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-800"
                      >
                        {skill}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
                  <span className="text-xs text-slate-500">{job.applicant_count} applicants</span>
                  <button
                    type="button"
                    onClick={() => openApplyModal(job)}
                    className="inline-flex min-h-11 items-center rounded-lg bg-indigo-600 px-4 text-sm font-semibold text-white hover:bg-indigo-700"
                  >
                    Apply Now
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Application Modal Dialog */}
      <ModalDialog
        open={selectedJob !== null}
        onClose={() => setSelectedJob(null)}
        title={selectedJob ? `Apply for ${selectedJob.title}` : "Apply"}
      >
        {submittedApp ? (
          <div className="space-y-4">
            <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4">
              <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-emerald-600" aria-hidden="true" />
              <div>
                <h2 className="text-base font-semibold text-emerald-950">Application Submitted!</h2>
                <p className="mt-1 text-sm text-emerald-900">
                  Your ATS match score is <strong>{submittedApp.match_score}%</strong>. Save your
                  tracking code to monitor interviews, offer letters, and onboarding:
                </p>
                <p className="mt-2 inline-block rounded bg-white px-3 py-1 font-mono text-sm font-bold text-slate-900 shadow-xs">
                  {submittedApp.tracking_code}
                </p>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  const code = submittedApp.tracking_code;
                  setSelectedJob(null);
                  void lookupTracking(code);
                }}
                className="min-h-11 rounded-lg bg-indigo-600 px-4 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                View Live Status
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleApplySubmit} className="space-y-4">
            {applyError && (
              <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
                {applyError}
              </p>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-name" className="text-sm font-medium text-slate-800">
                  Full name <span aria-hidden="true">*</span>
                </label>
                <input
                  id="apply-name"
                  name="full_name"
                  type="text"
                  required
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-email" className="text-sm font-medium text-slate-800">
                  Email <span aria-hidden="true">*</span>
                </label>
                <input
                  id="apply-email"
                  name="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-phone" className="text-sm font-medium text-slate-800">
                  Phone
                </label>
                <input
                  id="apply-phone"
                  name="phone"
                  type="tel"
                  autoComplete="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-location" className="text-sm font-medium text-slate-800">
                  Location
                </label>
                <input
                  id="apply-location"
                  name="location"
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-exp" className="text-sm font-medium text-slate-800">
                  Years experience
                </label>
                <input
                  id="apply-exp"
                  name="years_experience"
                  type="number"
                  min={0}
                  max={40}
                  step="0.5"
                  value={yearsExp}
                  onChange={(e) => setYearsExp(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
            </div>

            <SkillTagInput
              label="Technical Skills (Trie Autocomplete)"
              skills={skills}
              onChange={setSkills}
              hint="Used by the ATS scoring engine to calculate role fit."
            />

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-portfolio" className="text-sm font-medium text-slate-800">
                  GitHub / Portfolio URL
                </label>
                <input
                  id="apply-portfolio"
                  name="portfolio_url"
                  type="url"
                  value={portfolioUrl}
                  onChange={(e) => setPortfolioUrl(e.target.value)}
                  placeholder="https://github.com/username"
                  className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="apply-resume" className="text-sm font-medium text-slate-800">
                  Resume (PDF / DOCX)
                </label>
                <label className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 text-sm text-slate-700 hover:bg-slate-100">
                  <Upload className="h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
                  <span className="truncate">{resumeFile ? resumeFile.name : "Choose resume file..."}</span>
                  <input
                    id="apply-resume"
                    name="resume"
                    type="file"
                    accept=".pdf,.doc,.docx,.txt"
                    className="visually-hidden"
                    onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                  />
                </label>
              </div>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="apply-notes" className="text-sm font-medium text-slate-800">
                Cover note
              </label>
              <textarea
                id="apply-notes"
                name="notes"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="rounded-lg border border-slate-300 p-3 text-sm"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setSelectedJob(null)}
                className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="min-h-11 rounded-lg bg-indigo-600 px-5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {submitting ? "Submitting..." : "Submit Application"}
              </button>
            </div>
          </form>
        )}
      </ModalDialog>
    </div>
  );
}
