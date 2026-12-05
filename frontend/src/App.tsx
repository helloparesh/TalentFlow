import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Bell,
  Briefcase,
  CalendarClock,
  ClipboardCheck,
  FileSignature,
  Kanban,
  LogIn,
  LogOut,
} from "lucide-react";
import { apiRequest, getAuthToken, setAuthToken } from "./api/client";
import { ModalDialog } from "./components/ModalDialog";
import { AtsPipelinePage } from "./pages/AtsPipelinePage";
import { CareerPortalPage } from "./pages/CareerPortalPage";
import { InterviewsPage } from "./pages/InterviewsPage";
import { OffersPage } from "./pages/OffersPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import type { NotificationItem, User } from "./types";

type NavView = "careers" | "ats" | "interviews" | "offers" | "onboarding";

export function App() {
  const [view, setView] = useState<NavView>("careers");
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);

  const [preselectedAppId, setPreselectedAppId] = useState<number | null>(null);
  const [activeOfferToken, setActiveOfferToken] = useState<string | null>("offer_demo_aarav_2026");
  const [activeOnboardingToken, setActiveOnboardingToken] = useState<string | null>("onb_demo_priya_2026");

  // Login modal state
  const [showLogin, setShowLogin] = useState(false);
  const [loginEmail, setLoginEmail] = useState("hr@ravionics.dev");
  const [loginPassword, setLoginPassword] = useState("Ravionics@2026");
  const [loginError, setLoginError] = useState("");

  // Notifications modal
  const [showNotifs, setShowNotifs] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  // Live region status message
  const [toast, setToast] = useState("");
  const announce = useCallback((msg: string) => {
    setToast(msg);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 5000);
    return () => clearTimeout(t);
  }, [toast]);

  // Restore existing JWT session
  useEffect(() => {
    (async () => {
      if (!getAuthToken()) {
        setAuthChecked(true);
        return;
      }
      try {
        const me = await apiRequest<User>("/auth/me");
        setUser(me);
      } catch {
        setAuthToken(null);
      } finally {
        setAuthChecked(true);
      }
    })();
  }, []);

  // Update document title for accessibility
  useEffect(() => {
    const titles: Record<NavView, string> = {
      careers: "Careers | TalentFlow",
      ats: "ATS Pipeline | TalentFlow",
      interviews: "Interview Scheduler | TalentFlow",
      offers: "Digital Offers | TalentFlow",
      onboarding: "Paperless Onboarding | TalentFlow",
    };
    document.title = titles[view];
  }, [view]);

  const performLogin = async (email: string, password: string) => {
    setLoginError("");
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setAuthToken(res.access_token);
      setUser(res.user);
      setShowLogin(false);
      announce(`Signed in as ${res.user.full_name}`);
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Login failed");
    }
  };

  const handleLoginSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await performLogin(loginEmail, loginPassword);
  };

  const handleLogout = () => {
    setAuthToken(null);
    setUser(null);
    announce("Signed out");
  };

  const openNotifications = async () => {
    setShowNotifs(true);
    try {
      const data = await apiRequest<NotificationItem[]>("/notifications?limit=20");
      setNotifications(data);
    } catch {
      setNotifications([]);
    }
  };

  const openOfferPortal = (token: string) => {
    setActiveOfferToken(token);
    setView("offers");
  };

  const openOnboardingPortal = (token: string) => {
    setActiveOnboardingToken(token);
    setView("onboarding");
  };

  const navItems: Array<{ id: NavView; label: string; icon: typeof Briefcase }> = [
    { id: "careers", label: "Career Portal", icon: Briefcase },
    { id: "ats", label: "ATS Pipeline", icon: Kanban },
    { id: "interviews", label: "Interviews", icon: CalendarClock },
    { id: "offers", label: "Digital Offers", icon: FileSignature },
    { id: "onboarding", label: "Onboarding", icon: ClipboardCheck },
  ];

  const requiresAuth = view === "ats" || view === "interviews";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 font-bold text-white">
              TF
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-slate-900">TalentFlow</span>
              <p className="text-[11px] font-medium text-slate-500">
                Talent Acquisition &amp; Paperless Onboarding
              </p>
            </div>
          </div>

          <nav aria-label="Primary" className="flex flex-wrap items-center gap-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isCurrent = view === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-current={isCurrent ? "page" : undefined}
                  onClick={() => setView(item.id)}
                  className={`inline-flex min-h-10 items-center gap-1.5 border-b-2 px-3 py-1.5 text-sm font-medium transition ${
                    isCurrent
                      ? "border-indigo-600 text-indigo-700"
                      : "border-transparent text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            {user ? (
              <>
                <button
                  type="button"
                  onClick={() => void openNotifications()}
                  aria-label="View dispatched notifications"
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  Logs
                </button>
                <span className="hidden text-xs font-medium text-slate-600 sm:inline">
                  {user.full_name} ({user.role})
                </span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  Sign out
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setShowLogin(true)}
                className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                HR / Recruiter Sign In
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Centralized Polite Status Announcer */}
      <div aria-live="polite" className="mx-auto max-w-7xl px-4 pt-4 sm:px-6">
        {toast && (
          <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm font-medium text-indigo-900 shadow-xs">
            {toast}
          </div>
        )}
      </div>

      <main id="main-content" className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {!authChecked ? (
          <p className="text-sm text-slate-500">Initializing session...</p>
        ) : requiresAuth && !user ? (
          <section className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <h1 className="text-xl font-bold text-slate-900">HR &amp; Recruiter Workspace</h1>
            <p className="mt-1 text-sm text-slate-600">
              Sign in to manage the ATS pipeline, automated interview scheduling, offers, and onboarding verification.
            </p>
            <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50/70 p-3 text-xs text-indigo-900">
              <p className="font-semibold">Demo Admin Credentials:</p>
              <p className="mt-0.5 font-mono">hr@ravionics.dev / Ravionics@2026</p>
              <button
                type="button"
                onClick={() => void performLogin("hr@ravionics.dev", "Ravionics@2026")}
                className="mt-2.5 inline-flex min-h-10 w-full items-center justify-center rounded-lg bg-indigo-600 px-4 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                One-Click Demo HR Sign In
              </button>
            </div>
            <form onSubmit={handleLoginSubmit} className="mt-4 space-y-3">
              {loginError && (
                <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-800">
                  {loginError}
                </p>
              )}
              <div className="flex flex-col gap-1">
                <label htmlFor="inline-email" className="text-xs font-medium">Email</label>
                <input
                  id="inline-email"
                  type="email"
                  required
                  autoComplete="username"
                  value={loginEmail}
                  onChange={(e) => setLoginEmail(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="inline-pwd" className="text-xs font-medium">Password</label>
                <input
                  id="inline-pwd"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
                />
              </div>
              <button
                type="submit"
                className="min-h-11 w-full rounded-lg bg-slate-900 text-sm font-semibold text-white hover:bg-slate-800"
              >
                Sign In
              </button>
            </form>
          </section>
        ) : (
          <>
            {view === "careers" && (
              <CareerPortalPage
                onOpenOfferToken={openOfferPortal}
                onOpenOnboardingToken={openOnboardingPortal}
                announce={announce}
              />
            )}
            {view === "ats" && (
              <AtsPipelinePage
                onOpenOfferToken={openOfferPortal}
                onOpenOnboardingToken={openOnboardingPortal}
                onGoSchedule={(id) => {
                  setPreselectedAppId(id);
                  setView("interviews");
                }}
                announce={announce}
              />
            )}
            {view === "interviews" && (
              <InterviewsPage preselectedAppId={preselectedAppId} announce={announce} />
            )}
            {view === "offers" && (
              <OffersPage
                isAuthenticated={Boolean(user)}
                activeToken={activeOfferToken}
                onSelectToken={setActiveOfferToken}
                onOpenOnboardingToken={openOnboardingPortal}
                announce={announce}
              />
            )}
            {view === "onboarding" && (
              <OnboardingPage
                isAuthenticated={Boolean(user)}
                activeToken={activeOnboardingToken}
                onSelectToken={setActiveOnboardingToken}
                announce={announce}
              />
            )}
          </>
        )}
      </main>

      {/* Sign In Modal */}
      <ModalDialog open={showLogin} onClose={() => setShowLogin(false)} title="HR / Recruiter Sign In">
        <div className="space-y-4">
          <button
            type="button"
            onClick={() => void performLogin("hr@ravionics.dev", "Ravionics@2026")}
            className="min-h-11 w-full rounded-lg bg-indigo-600 px-4 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            One-Click Demo Sign In (hr@ravionics.dev)
          </button>
          <form onSubmit={handleLoginSubmit} className="space-y-3 border-t border-slate-200 pt-4">
            {loginError && (
              <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-800">
                {loginError}
              </p>
            )}
            <div className="flex flex-col gap-1">
              <label htmlFor="modal-email" className="text-sm font-medium">Email</label>
              <input
                id="modal-email"
                type="email"
                required
                autoComplete="username"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="modal-pwd" className="text-sm font-medium">Password</label>
              <input
                id="modal-pwd"
                type="password"
                required
                autoComplete="current-password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
            <button
              type="submit"
              className="min-h-11 w-full rounded-lg bg-slate-900 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Sign In
            </button>
          </form>
        </div>
      </ModalDialog>

      {/* Dispatched Notifications Modal */}
      <ModalDialog
        open={showNotifs}
        onClose={() => setShowNotifs(false)}
        title="Notification & Calendar Dispatch Log"
      >
        <ul className="space-y-3">
          {notifications.map((n) => (
            <li key={n.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="rounded bg-indigo-100 px-2 py-0.5 font-semibold text-indigo-800">
                  {n.channel}
                </span>
                <span className="text-slate-500">{new Date(n.created_at).toLocaleString()}</span>
              </div>
              <p className="mt-1.5 font-semibold text-slate-900">{n.subject}</p>
              <p className="text-slate-600">To: {n.recipient_email} ({n.status})</p>
              <p className="mt-1 whitespace-pre-wrap text-slate-500">{n.body_preview}</p>
            </li>
          ))}
        </ul>
      </ModalDialog>
    </div>
  );
}

export default App;
