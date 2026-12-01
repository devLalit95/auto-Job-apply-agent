import * as React from "react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type AuthSession = {
  access_token: string;
  refresh_token: string;
  user: {
    id: string;
    email?: string;
  };
};

type Profile = {
  id: string;
  display_name: string | null;
  timezone: string;
  daily_application_limit: number;
  created_at: string;
  updated_at: string;
};

type Resume = {
  id: string;
  series_id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  version_number: number;
  parser_version: string | null;
  status: string;
  is_active: boolean;
  created_at: string;
};

const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL as string | undefined;
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY as
  | string
  | undefined;
const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ??
  "http://localhost:8000";
const SESSION_KEY = "jobapply-session";

function readSession(): AuthSession | null {
  const value = localStorage.getItem(SESSION_KEY);
  if (!value) return null;

  try {
    return JSON.parse(value) as AuthSession;
  } catch {
    localStorage.removeItem(SESSION_KEY);
    return null;
  }
}

function saveSession(session: AuthSession) {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

async function authRequest(
  path: string,
  body: object,
): Promise<Record<string, unknown>> {
  if (!SUPABASE_URL || !SUPABASE_ANON_KEY) {
    throw new Error(
      "Supabase frontend variables are missing. Configure VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.",
    );
  }

  const response = await fetch(`${SUPABASE_URL}${path}`, {
    method: "POST",
    headers: {
      apikey: SUPABASE_ANON_KEY,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });

  const payload = (await response.json()) as Record<string, unknown>;
  if (!response.ok) {
    throw new Error(
      (payload.msg as string | undefined) ??
        (payload.message as string | undefined) ??
        "Authentication failed",
    );
  }
  return payload;
}

export function AuthPage({
  onAuthenticated,
}: {
  onAuthenticated: (session: AuthSession) => void;
}) {
  const [mode, setMode] = React.useState<"login" | "register">("login");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [displayName, setDisplayName] = React.useState("");
  const [error, setError] = React.useState("");
  const [notice, setNotice] = React.useState("");
  const [loading, setLoading] = React.useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setNotice("");
    setLoading(true);

    try {
      if (mode === "register") {
        const payload = await authRequest("/auth/v1/signup", {
          email,
          password,
          data: { display_name: displayName },
        });

        if (payload.access_token) {
          onAuthenticated(payload as unknown as AuthSession);
        } else {
          setNotice(
            "Account created. Check your email to confirm it, then log in.",
          );
          setMode("login");
        }
      } else {
        const payload = await authRequest(
          "/auth/v1/token?grant_type=password",
          { email, password },
        );
        onAuthenticated(payload as unknown as AuthSession);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-card" aria-labelledby="auth-title">
        <p className="brand">JobApply AI</p>
        <h1 id="auth-title">
          {mode === "login" ? "Welcome back" : "Create your account"}
        </h1>
        <p className="subtitle">
          {mode === "login"
            ? "Sign in to manage your job applications."
            : "Register to start building your application workspace."}
        </p>

        {error && <div className="alert error">{error}</div>}
        {notice && <div className="alert success">{notice}</div>}

        <form onSubmit={submit}>
          {mode === "register" && (
            <label>
              Display name
              <input
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
                autoComplete="name"
                required
              />
            </label>
          )}
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              minLength={6}
              required
            />
          </label>
          <button type="submit" disabled={loading}>
            {loading
              ? "Please wait..."
              : mode === "login"
                ? "Sign in"
                : "Create account"}
          </button>
        </form>

        <button
          type="button"
          className="text-button"
          onClick={() => {
            setError("");
            setNotice("");
            setMode(mode === "login" ? "register" : "login");
          }}
        >
          {mode === "login"
            ? "New here? Create an account"
            : "Already registered? Sign in"}
        </button>
      </section>
    </main>
  );
}

export function Dashboard({
  session,
  onLogout,
}: {
  session: AuthSession;
  onLogout: () => void;
}) {
  const [profile, setProfile] = React.useState<Profile | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState("");
  const [resumes, setResumes] = React.useState<Resume[]>([]);
  const [resumeFile, setResumeFile] = React.useState<File | null>(null);
  const [resumeSeriesId, setResumeSeriesId] = React.useState("");
  const [resumeError, setResumeError] = React.useState("");
  const [resumeBusy, setResumeBusy] = React.useState(false);

  const loadResumes = React.useCallback(async () => {
    const response = await fetch(`${API_URL}/api/v1/resumes`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    if (!response.ok) {
      throw new Error("Unable to load resumes");
    }
    setResumes((await response.json()) as Resume[]);
  }, [session.access_token]);

  React.useEffect(() => {
    let cancelled = false;

    async function loadProfile() {
      try {
        const response = await fetch(`${API_URL}/api/v1/profiles/me`, {
          headers: { Authorization: `Bearer ${session.access_token}` },
        });
        if (!response.ok) {
          throw new Error(
            response.status === 401
              ? "Your session has expired. Please sign in again."
              : "Unable to load profile",
          );
        }
        const data = (await response.json()) as Profile;
        if (!cancelled) setProfile(data);
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof Error ? caught.message : "Unable to load profile");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void loadProfile();
    return () => {
      cancelled = true;
    };
  }, [session.access_token]);

  React.useEffect(() => {
    void loadResumes().catch((caught: unknown) => {
      setResumeError(
        caught instanceof Error ? caught.message : "Unable to load resumes",
      );
    });
  }, [loadResumes]);

  async function uploadResume(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!resumeFile) {
      setResumeError("Choose a PDF, DOCX, or TXT resume first.");
      return;
    }

    setResumeBusy(true);
    setResumeError("");
    try {
      const body = new FormData();
      body.append("file", resumeFile);
      const query = resumeSeriesId
        ? `?series_id=${encodeURIComponent(resumeSeriesId)}`
        : "";
      const response = await fetch(`${API_URL}/api/v1/resumes${query}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${session.access_token}` },
        body,
      });
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to upload resume");
      }
      setResumeFile(null);
      setResumeSeriesId("");
      event.currentTarget.reset();
      await loadResumes();
    } catch (caught) {
      setResumeError(
        caught instanceof Error ? caught.message : "Unable to upload resume",
      );
    } finally {
      setResumeBusy(false);
    }
  }

  async function downloadResume(resumeId: string) {
    setResumeError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/resumes/${resumeId}/download`,
        { headers: { Authorization: `Bearer ${session.access_token}` } },
      );
      if (!response.ok) throw new Error("Unable to download resume");
      const result = (await response.json()) as { signed_url: string };
      window.open(result.signed_url, "_blank", "noopener,noreferrer");
    } catch (caught) {
      setResumeError(
        caught instanceof Error ? caught.message : "Unable to download resume",
      );
    }
  }

  async function archiveResume(resumeId: string) {
    setResumeError("");
    try {
      const response = await fetch(`${API_URL}/api/v1/resumes/${resumeId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      if (!response.ok) throw new Error("Unable to archive resume");
      await loadResumes();
    } catch (caught) {
      setResumeError(
        caught instanceof Error ? caught.message : "Unable to archive resume",
      );
    }
  }

  const resumeSeries = Array.from(
    new Map(
      [...resumes]
        .sort((left, right) => right.version_number - left.version_number)
        .map((resume) => [resume.series_id, resume]),
    ).values(),
  );

  return (
    <main className="dashboard">
      <header>
        <div>
          <p className="brand">JobApply AI</p>
          <h1>Dashboard</h1>
        </div>
        <button type="button" className="logout" onClick={onLogout}>
          Sign out
        </button>
      </header>

      {loading && <div className="panel">Loading profile...</div>}
      {error && <div className="alert error">{error}</div>}

      {profile && (
        <section className="dashboard-grid">
          <article className="panel profile">
            <p className="eyebrow">Profile</p>
            <h2>{profile.display_name || session.user.email || "User"}</h2>
            <p>{session.user.email}</p>
          </article>
          <article className="panel">
            <p className="eyebrow">Daily application limit</p>
            <strong>{profile.daily_application_limit}</strong>
          </article>
          <article className="panel">
            <p className="eyebrow">Timezone</p>
            <strong>{profile.timezone}</strong>
          </article>
          <article className="panel wide">
            <p className="eyebrow">Getting started</p>
            <h2>Your workspace is ready</h2>
            <p>
              Job intake, matching, and application history will appear here as
              the remaining modules are completed.
            </p>
          </article>
          <article className="panel wide resume-manager">
            <p className="eyebrow">Resume management</p>
            <h2>Your resumes</h2>
            <p>Upload a PDF, DOCX, or text file up to 15 MB.</p>
            {resumeError && <div className="alert error">{resumeError}</div>}
            <form onSubmit={uploadResume}>
              <label>
                Add to
                <select
                  value={resumeSeriesId}
                  onChange={(event) => setResumeSeriesId(event.target.value)}
                >
                  <option value="">New resume</option>
                  {resumeSeries.map((resume) => (
                    <option key={resume.series_id} value={resume.series_id}>
                      New version of {resume.original_filename}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Resume file
                <input
                  type="file"
                  accept=".pdf,.docx,.txt"
                  onChange={(event) =>
                    setResumeFile(event.target.files?.[0] ?? null)
                  }
                  required
                />
              </label>
              <button type="submit" disabled={resumeBusy}>
                {resumeBusy ? "Uploading..." : "Upload resume"}
              </button>
            </form>

            {resumes.length === 0 ? (
              <p className="empty-state">No resumes uploaded yet.</p>
            ) : (
              <ul className="resume-list">
                {resumes.map((resume) => (
                  <li key={resume.id}>
                    <div>
                      <strong>{resume.original_filename}</strong>
                      <span>
                        Version {resume.version_number} · {resume.status}
                        {resume.is_active ? " · Current" : ""}
                      </span>
                    </div>
                    <div className="resume-actions">
                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => void downloadResume(resume.id)}
                      >
                        Download
                      </button>
                      {resume.status !== "ARCHIVED" && (
                        <button
                          type="button"
                          className="secondary-button"
                          onClick={() => void archiveResume(resume.id)}
                        >
                          Archive
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </article>
        </section>
      )}
    </main>
  );
}

export function App() {
  const [session, setSession] = React.useState<AuthSession | null>(() =>
    readSession(),
  );

  function logout() {
    localStorage.removeItem(SESSION_KEY);
    setSession(null);
  }

  return session ? (
    <Dashboard session={session} onLogout={logout} />
  ) : (
    <AuthPage
      onAuthenticated={(newSession) => {
        saveSession(newSession);
        setSession(newSession);
      }}
    />
  );
}

const rootElement = document.getElementById("root");
if (rootElement) {
  createRoot(rootElement).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}

