import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, Download, FileSignature, ShieldCheck, XCircle } from "lucide-react";
import { apiRequest, downloadUrl } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { Offer } from "../types";

interface OffersPageProps {
  isAuthenticated: boolean;
  activeToken: string | null;
  onSelectToken: (token: string | null) => void;
  onOpenOnboardingToken: (token: string) => void;
  announce: (msg: string) => void;
}

export function OffersPage({
  isAuthenticated,
  activeToken,
  onSelectToken,
  onOpenOnboardingToken,
  announce,
}: OffersPageProps) {
  const [offers, setOffers] = useState<Offer[]>([]);
  const [portalOffer, setPortalOffer] = useState<Offer | null>(null);
  const [lookupInput, setLookupInput] = useState(activeToken || "offer_demo_aarav_2026");
  const [signedName, setSignedName] = useState("");
  const [declineReason, setDeclineReason] = useState("");
  const [showDecline, setShowDecline] = useState(false);
  const [error, setError] = useState("");

  const loadOffers = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const data = await apiRequest<Offer[]>("/offers");
      setOffers(data);
    } catch {
      // ignore if unauthorized
    }
  }, [isAuthenticated]);

  const loadPortalOffer = useCallback(
    async (token: string) => {
      setError("");
      try {
        const data = await apiRequest<Offer>(`/public/offers/${encodeURIComponent(token)}`);
        setPortalOffer(data);
        setLookupInput(token);
      } catch (err) {
        setPortalOffer(null);
        setError(err instanceof Error ? err.message : "Offer not found");
      }
    },
    []
  );

  useEffect(() => {
    void loadOffers();
  }, [loadOffers]);

  useEffect(() => {
    if (activeToken) {
      void loadPortalOffer(activeToken);
    }
  }, [activeToken, loadPortalOffer]);

  const handleRespond = async (decision: "ACCEPTED" | "DECLINED", e: FormEvent) => {
    e.preventDefault();
    if (!portalOffer) return;
    setError("");
    try {
      const updated = await apiRequest<Offer>(`/public/offers/${portalOffer.token}/respond`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          signed_name: decision === "ACCEPTED" ? signedName : undefined,
          decline_reason: decision === "DECLINED" ? declineReason : undefined,
        }),
      });
      setPortalOffer(updated);
      announce(
        decision === "ACCEPTED"
          ? "Offer accepted! Paperless onboarding has been provisioned."
          : "Offer declined."
      );
      await loadOffers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit decision");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Digital Offer Letters &amp; E-Signature</h1>
          <p className="text-sm text-slate-600">
            Generate tamper-evident SHA-256 offer letters, download PDFs, and trigger automated onboarding on signature.
          </p>
        </div>

        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            onSelectToken(lookupInput.trim());
          }}
        >
          <label htmlFor="offer-token-lookup" className="visually-hidden">
            Offer portal token
          </label>
          <input
            id="offer-token-lookup"
            value={lookupInput}
            onChange={(e) => setLookupInput(e.target.value)}
            placeholder="offer_..."
            className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 font-mono text-xs"
          />
          <button
            type="submit"
            className="min-h-10 rounded-lg bg-slate-900 px-3.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Load Offer Portal
          </button>
        </form>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-800">
          {error}
        </p>
      )}

      {/* Candidate Digital Offer Portal Card */}
      {portalOffer && (
        <section className="rounded-2xl border border-indigo-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-5">
            <div>
              <span className="font-mono text-xs text-indigo-600">TOKEN: {portalOffer.token}</span>
              <h2 className="mt-1 text-xl font-bold text-slate-900">
                Offer of Employment: {portalOffer.role_title}
              </h2>
              <p className="text-sm text-slate-600">
                Prepared for <strong>{portalOffer.candidate_name}</strong> ({portalOffer.candidate_email})
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={portalOffer.status} />
              <a
                href={downloadUrl(`/public/offers/${portalOffer.token}/pdf`)}
                className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
              >
                <Download className="h-4 w-4" aria-hidden="true" />
                Download PDF Letter
              </a>
            </div>
          </div>

          {/* Compensation Breakdown */}
          <div className="mt-5 grid gap-3 sm:grid-cols-4">
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Base Compensation</p>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {portalOffer.currency} {portalOffer.base_salary.toLocaleString()}
              </p>
            </div>
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Bonus / Incentive</p>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {portalOffer.currency} {portalOffer.bonus.toLocaleString()}
              </p>
            </div>
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Equity / Benefits</p>
              <p className="mt-1 text-sm font-semibold text-slate-900">
                {portalOffer.equity_or_stipend || "Standard Benefits"}
              </p>
            </div>
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Day-1 Start Date</p>
              <p className="mt-1 text-lg font-bold text-slate-900">{portalOffer.start_date}</p>
            </div>
          </div>

          <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <h3 className="text-sm font-semibold text-slate-900">Employment Terms &amp; Conditions</h3>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700">
              {portalOffer.terms_markdown}
            </pre>
            <p className="mt-3 flex items-center gap-1.5 font-mono text-[11px] text-slate-500">
              <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              SHA-256 Digest: {portalOffer.document_hash}
            </p>
          </div>

          {portalOffer.status === "ACCEPTED" ? (
            <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-emerald-200 bg-emerald-50 p-4">
              <div className="flex items-start gap-3">
                <CheckCircle2 className="mt-0.5 h-5 w-5 text-emerald-600" aria-hidden="true" />
                <div>
                  <p className="text-sm font-bold text-emerald-950">
                    Digitally Signed by {portalOffer.signed_name}
                  </p>
                  <p className="text-xs text-emerald-800">
                    Signed at {portalOffer.signed_at ? new Date(portalOffer.signed_at).toLocaleString() : ""} •
                    IP: {portalOffer.signed_ip || "N/A"}
                  </p>
                </div>
              </div>
              {portalOffer.onboarding_token && (
                <button
                  type="button"
                  onClick={() => onOpenOnboardingToken(portalOffer.onboarding_token!)}
                  className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-emerald-700 px-4 text-sm font-semibold text-white hover:bg-emerald-800"
                >
                  Open Paperless Onboarding
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>
          ) : portalOffer.status === "DECLINED" ? (
            <div className="mt-5 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
              <XCircle className="h-5 w-5 text-rose-600" aria-hidden="true" />
              Offer declined: {portalOffer.decline_reason}
            </div>
          ) : (
            <div className="mt-6 rounded-xl border border-slate-200 p-5">
              <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
                <FileSignature className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Electronic Signature Acceptance
              </h3>
              <form onSubmit={(e) => void handleRespond("ACCEPTED", e)} className="mt-3 flex flex-wrap items-end gap-3">
                <div className="flex min-w-64 flex-1 flex-col gap-1">
                  <label htmlFor="esign-name" className="text-xs font-medium text-slate-700">
                    Type your full legal name to sign &amp; accept *
                  </label>
                  <input
                    id="esign-name"
                    required
                    minLength={2}
                    value={signedName}
                    onChange={(e) => setSignedName(e.target.value)}
                    placeholder={portalOffer.candidate_name || "Full Legal Name"}
                    className="tf-input min-h-11 rounded-lg border border-slate-300 px-3 font-serif text-base italic"
                  />
                </div>
                <button
                  type="submit"
                  className="min-h-11 rounded-lg bg-emerald-600 px-5 text-sm font-semibold text-white hover:bg-emerald-700"
                >
                  Accept &amp; Provision Onboarding
                </button>
                <button
                  type="button"
                  onClick={() => setShowDecline((v) => !v)}
                  className="min-h-11 rounded-lg border border-rose-300 px-4 text-sm font-medium text-rose-700 hover:bg-rose-50"
                >
                  Decline Offer
                </button>
              </form>

              {showDecline && (
                <form onSubmit={(e) => void handleRespond("DECLINED", e)} className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                  <label htmlFor="decline-reason" className="visually-hidden">
                    Reason for declining
                  </label>
                  <input
                    id="decline-reason"
                    value={declineReason}
                    onChange={(e) => setDeclineReason(e.target.value)}
                    placeholder="Optional reason for declining..."
                    className="min-h-10 flex-1 rounded-lg border border-slate-300 px-3 text-sm"
                  />
                  <button
                    type="submit"
                    className="min-h-10 rounded-lg bg-rose-600 px-4 text-sm font-semibold text-white hover:bg-rose-700"
                  >
                    Confirm Decline
                  </button>
                </form>
              )}
            </div>
          )}
        </section>
      )}

      {/* HR Offers List */}
      {isAuthenticated && (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <div tabIndex={0} role="region" aria-labelledby="offers-table-cap" className="table-wrapper">
            <table className="tf-table text-left text-sm">
              <caption id="offers-table-cap" className="visually-hidden">
                Issued Digital Offers
              </caption>
              <thead className="border-b border-slate-200 text-xs font-semibold tracking-wide text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Candidate</th>
                  <th scope="col" className="px-4 py-3">Role &amp; Compensation</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {offers.map((o) => (
                  <tr key={o.id} className="hover:bg-slate-50/70">
                    <td data-label="Candidate" className="px-4 py-3.5">
                      <p className="font-semibold text-slate-900">{o.candidate_name}</p>
                      <p className="font-mono text-xs text-slate-500">{o.token}</p>
                    </td>
                    <td data-label="Role" className="px-4 py-3.5">
                      <p className="font-medium text-slate-800">{o.role_title}</p>
                      <p className="text-xs text-slate-500">
                        {o.currency} {o.base_salary.toLocaleString()} + {o.bonus.toLocaleString()} bonus • Start {o.start_date}
                      </p>
                    </td>
                    <td data-label="Status" className="px-4 py-3.5">
                      <StatusBadge status={o.status} />
                    </td>
                    <td data-label="Actions" className="px-4 py-3.5">
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => onSelectToken(o.token)}
                          className="rounded-md bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
                        >
                          Open E-Sign Portal
                        </button>
                        <a
                          href={downloadUrl(`/public/offers/${o.token}/pdf`)}
                          className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          PDF
                        </a>
                      </div>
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
