import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Calendar, CalendarCheck, Download, MessageSquarePlus, Sparkles, XCircle } from "lucide-react";
import { apiRequest, downloadUrl } from "../api/client";
import { ModalDialog } from "../components/ModalDialog";
import { StatusBadge } from "../components/StatusBadge";
import type { Application, AvailabilitySlot, Interview, SuggestedSlot, User } from "../types";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

interface InterviewsPageProps {
  preselectedAppId?: number | null;
  announce: (msg: string) => void;
}

export function InterviewsPage({ preselectedAppId, announce }: InterviewsPageProps) {
  const [apps, setApps] = useState<Application[]>([]);
  const [interviewers, setInterviewers] = useState<User[]>([]);
  const [availability, setAvailability] = useState<AvailabilitySlot[]>([]);
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [suggestions, setSuggestions] = useState<SuggestedSlot[]>([]);

  // Scheduler form
  const [appId, setAppId] = useState<string>(preselectedAppId ? String(preselectedAppId) : "");
  const [interviewerId, setInterviewerId] = useState<string>("");
  const [roundName, setRoundName] = useState("Technical & DSA Round");
  const [interviewType, setInterviewType] = useState("TECHNICAL");
  const [duration, setDuration] = useState("45");
  const [schedError, setSchedError] = useState("");
  const [busy, setBusy] = useState(false);

  // Feedback modal
  const [feedbackTarget, setFeedbackTarget] = useState<Interview | null>(null);
  const [score, setScore] = useState("5");
  const [feedbackText, setFeedbackText] = useState("");

  useEffect(() => {
    if (preselectedAppId) setAppId(String(preselectedAppId));
  }, [preselectedAppId]);

  const loadAll = useCallback(async () => {
    try {
      const [aData, uData, avData, ivData] = await Promise.all([
        apiRequest<Application[]>("/applications"),
        apiRequest<User[]>("/auth/interviewers"),
        apiRequest<AvailabilitySlot[]>("/interviewers/availability"),
        apiRequest<Interview[]>("/interviews"),
      ]);
      setApps(aData);
      setInterviewers(uData);
      setAvailability(avData);
      setInterviews(ivData);
      if (!appId && aData.length > 0) {
        setAppId(String(aData[0].id));
      }
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to load interviews");
    }
  }, [appId, announce]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleFindSlots = async () => {
    setSchedError("");
    setBusy(true);
    try {
      const res = await apiRequest<SuggestedSlot[]>("/interviews/suggest-slots", {
        method: "POST",
        body: JSON.stringify({
          interviewer_ids: interviewerId ? [Number(interviewerId)] : null,
          duration_minutes: Number(duration),
          days_ahead: 7,
          max_suggestions: 6,
        }),
      });
      setSuggestions(res);
      announce(`Found ${res.length} conflict-free interview slots`);
    } catch (err) {
      setSchedError(err instanceof Error ? err.message : "Failed to compute slots");
    } finally {
      setBusy(false);
    }
  };

  const handleBook = async (slot?: SuggestedSlot) => {
    if (!appId) return;
    setSchedError("");
    setBusy(true);
    try {
      await apiRequest<Interview>("/interviews/auto-schedule", {
        method: "POST",
        body: JSON.stringify({
          application_id: Number(appId),
          interviewer_id: slot ? slot.interviewer_id : interviewerId ? Number(interviewerId) : null,
          round_name: roundName,
          interview_type: interviewType,
          scheduled_start: slot ? slot.start : null,
          duration_minutes: Number(duration),
          auto_pick_earliest: !slot,
        }),
      });
      setSuggestions([]);
      announce("Interview scheduled and ICS invite logged");
      await loadAll();
    } catch (err) {
      setSchedError(err instanceof Error ? err.message : "Scheduling failed");
    } finally {
      setBusy(false);
    }
  };

  const handleFeedbackSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!feedbackTarget) return;
    try {
      await apiRequest<Interview>(`/interviews/${feedbackTarget.id}/feedback`, {
        method: "PATCH",
        body: JSON.stringify({
          score: Number(score),
          feedback: feedbackText,
          status: "COMPLETED",
        }),
      });
      setFeedbackTarget(null);
      setFeedbackText("");
      announce("Interview scorecard saved");
      await loadAll();
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to save feedback");
    }
  };

  const handleCancel = async (id: number) => {
    try {
      await apiRequest<Interview>(`/interviews/${id}/cancel`, { method: "POST" });
      announce("Interview cancelled");
      await loadAll();
    } catch (err) {
      announce(err instanceof Error ? err.message : "Failed to cancel");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Automated Interview Scheduling</h1>
        <p className="text-sm text-slate-600">
          Conflict-free interval matching with binary-search overlap detection, min-heap load balancing, and .ics calendar invites.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Auto-Scheduler Form */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-8">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            DSA Slot Finder &amp; Auto-Booker
          </h2>

          {schedError && (
            <p role="alert" className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
              {schedError}
            </p>
          )}

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="sched-app" className="text-xs font-medium text-slate-700">
                Candidate Application
              </label>
              <select
                id="sched-app"
                value={appId}
                onChange={(e) => setAppId(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                {apps.map((a) => (
                  <option key={a.id} value={String(a.id)}>
                    {a.candidate.full_name} — {a.job_title} ({a.stage})
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="sched-interviewer" className="text-xs font-medium text-slate-700">
                Interviewer Preference
              </label>
              <select
                id="sched-interviewer"
                value={interviewerId}
                onChange={(e) => setInterviewerId(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">Auto-Balance Across All Interviewers</option>
                {interviewers.map((u) => (
                  <option key={u.id} value={String(u.id)}>
                    {u.full_name} ({u.role})
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="sched-round" className="text-xs font-medium text-slate-700">
                Round Name
              </label>
              <input
                id="sched-round"
                value={roundName}
                onChange={(e) => setRoundName(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1">
                <label htmlFor="sched-type" className="text-xs font-medium text-slate-700">
                  Type
                </label>
                <select
                  id="sched-type"
                  value={interviewType}
                  onChange={(e) => setInterviewType(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="TECHNICAL">Technical</option>
                  <option value="SYSTEM_DESIGN">System Design</option>
                  <option value="HR">HR</option>
                  <option value="CULTURE">Culture</option>
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="sched-dur" className="text-xs font-medium text-slate-700">
                  Duration
                </label>
                <select
                  id="sched-dur"
                  value={duration}
                  onChange={(e) => setDuration(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="30">30 min</option>
                  <option value="45">45 min</option>
                  <option value="60">60 min</option>
                </select>
              </div>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleFindSlots()}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-indigo-600 bg-white px-4 text-sm font-semibold text-indigo-700 hover:bg-indigo-50"
            >
              <Calendar className="h-4 w-4" aria-hidden="true" />
              Find Conflict-Free Slots
            </button>
            <button
              type="button"
              disabled={busy || !appId}
              onClick={() => void handleBook()}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-indigo-600 px-4 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              <CalendarCheck className="h-4 w-4" aria-hidden="true" />
              One-Click Auto-Schedule Earliest
            </button>
          </div>

          {suggestions.length > 0 && (
            <div className="mt-5 space-y-2 border-t border-slate-100 pt-4">
              <p className="text-xs font-semibold tracking-wide text-slate-600 uppercase">
                Optimal Conflict-Free Suggestions (Click to Book)
              </p>
              <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3">
                {suggestions.map((slot) => (
                  <button
                    key={`${slot.interviewer_id}-${slot.start}`}
                    type="button"
                    onClick={() => void handleBook(slot)}
                    className="flex flex-col items-start rounded-xl border border-indigo-200 bg-indigo-50/50 p-3 text-left transition hover:border-indigo-500 hover:bg-indigo-50"
                  >
                    <span className="text-xs font-bold text-indigo-900">{slot.interviewer_name}</span>
                    <span className="mt-1 text-xs text-slate-700">
                      {new Date(slot.start).toLocaleString()}
                    </span>
                    <span className="mt-1 text-[11px] font-medium text-indigo-700">Book this slot →</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* Interviewer Weekly Availability */}
        <aside className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-4">
          <h2 className="text-base font-bold text-slate-900">Interviewer Availability</h2>
          <p className="mt-1 text-xs text-slate-500">
            Weekly recurring windows used by the interval scheduler.
          </p>
          <ul className="mt-4 space-y-2.5 text-xs">
            {interviewers
              .filter((u) => availability.some((a) => a.interviewer_id === u.id))
              .map((u) => {
                const slots = availability.filter((a) => a.interviewer_id === u.id);
                return (
                  <li key={u.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="font-semibold text-slate-900">{u.full_name}</p>
                    <p className="text-slate-500">{u.department || u.role}</p>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {slots.slice(0, 5).map((s) => (
                        <span key={s.id} className="rounded bg-white px-2 py-0.5 text-[11px] text-slate-700 border border-slate-200">
                          {DAYS[s.day_of_week]} {s.start_time.slice(0, 5)}-{s.end_time.slice(0, 5)}
                        </span>
                      ))}
                    </div>
                  </li>
                );
              })}
          </ul>
        </aside>
      </div>

      {/* Scheduled Interviews Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div tabIndex={0} role="region" aria-labelledby="interviews-caption" className="table-wrapper">
          <table className="tf-table text-left text-sm">
            <caption id="interviews-caption" className="visually-hidden">
              Scheduled Interviews and Feedback Scorecards
            </caption>
            <thead className="border-b border-slate-200 text-xs font-semibold tracking-wide text-slate-600 uppercase">
              <tr>
                <th scope="col" className="px-4 py-3">Candidate &amp; Role</th>
                <th scope="col" className="px-4 py-3">Round &amp; Interviewer</th>
                <th scope="col" className="px-4 py-3">Window (UTC)</th>
                <th scope="col" className="px-4 py-3">Status &amp; Score</th>
                <th scope="col" className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {interviews.map((iv) => (
                <tr key={iv.id} className="hover:bg-slate-50/70">
                  <td data-label="Candidate" className="px-4 py-3.5">
                    <p className="font-semibold text-slate-900">{iv.candidate_name}</p>
                    <p className="text-xs text-slate-500">{iv.job_title}</p>
                  </td>
                  <td data-label="Round" className="px-4 py-3.5">
                    <p className="font-medium text-slate-800">{iv.round_name}</p>
                    <p className="text-xs text-slate-500">With {iv.interviewer_name}</p>
                  </td>
                  <td data-label="Window" className="px-4 py-3.5 text-xs text-slate-700">
                    <p>{new Date(iv.scheduled_start).toLocaleString()}</p>
                    <a
                      href={iv.meeting_link}
                      target="_blank"
                      rel="noreferrer"
                      className="text-indigo-600 hover:underline"
                    >
                      Join Meeting Room
                    </a>
                  </td>
                  <td data-label="Status" className="px-4 py-3.5">
                    <div className="flex flex-col gap-1">
                      <StatusBadge status={iv.status} />
                      {iv.score !== null && (
                        <span className="text-xs font-semibold text-slate-700">Score: {iv.score}/5</span>
                      )}
                    </div>
                  </td>
                  <td data-label="Actions" className="px-4 py-3.5">
                    <div className="flex flex-wrap gap-1.5">
                      <a
                        href={downloadUrl(`/interviews/${iv.id}/ics`)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Download className="h-3.5 w-3.5" aria-hidden="true" />
                        .ICS
                      </a>
                      {iv.status === "SCHEDULED" && (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              setFeedbackTarget(iv);
                              setFeedbackText(iv.feedback || "");
                            }}
                            className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-medium text-indigo-800 hover:bg-indigo-100"
                          >
                            <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                            Scorecard
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleCancel(iv.id)}
                            className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
                          >
                            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                            Cancel
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Scorecard Modal */}
      <ModalDialog
        open={feedbackTarget !== null}
        onClose={() => setFeedbackTarget(null)}
        title={feedbackTarget ? `Interview Scorecard — ${feedbackTarget.candidate_name}` : "Scorecard"}
      >
        <form onSubmit={handleFeedbackSubmit} className="space-y-4">
          <div className="flex flex-col gap-1">
            <label htmlFor="fb-score" className="text-sm font-medium">
              Rating (1 = Strong No, 5 = Strong Hire)
            </label>
            <select
              id="fb-score"
              value={score}
              onChange={(e) => setScore(e.target.value)}
              className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              {[5, 4, 3, 2, 1].map((n) => (
                <option key={n} value={String(n)}>
                  {n} / 5
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="fb-notes" className="text-sm font-medium">
              Technical &amp; problem-solving evaluation *
            </label>
            <textarea
              id="fb-notes"
              required
              minLength={3}
              rows={4}
              value={feedbackText}
              onChange={(e) => setFeedbackText(e.target.value)}
              className="tf-input rounded-lg border border-slate-300 p-3 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setFeedbackTarget(null)} className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm">
              Cancel
            </button>
            <button type="submit" className="min-h-11 rounded-lg bg-indigo-600 px-5 text-sm font-semibold text-white">
              Submit Evaluation
            </button>
          </div>
        </form>
      </ModalDialog>
    </div>
  );
}
