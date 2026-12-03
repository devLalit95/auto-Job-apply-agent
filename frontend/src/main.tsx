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

type JobPost = {
  id: string;
  input_type: "TEXT" | "IMAGE" | "PDF";
  original_text: string;
  extracted_text: string | null;
  extraction_status: string;
  created_at: string;
};

type RecruiterContact = {
  id: string;
  email: string;
  contact_type: string | null;
  source_excerpt: string;
  source_location: string | null;
  syntax_valid: boolean;
  user_verified: boolean;
};

type JobUnderstanding = {
  id: string;
  job_post_id: string;
  company_name: string | null;
  job_title: string | null;
  location: string | null;
  work_mode: string | null;
  application_method: string | null;
  risk_flags: string[];
  extraction_confidence: number | null;
};

type JobDetails = {
  job: JobUnderstanding;
  recruiter_contacts: RecruiterContact[];
};

type ResumeMatch = {
  id: string;
  resume_id: string;
  resume_version: number;
  overall_score: number;
  hard_eligible: boolean;
  score_breakdown: Record<string, number>;
  matched_evidence: Array<{
    requirement: string;
    resume_evidence: string;
  }>;
  missing_requirements: string[];
  warnings: string[];
  matcher_version: string;
  manual_override: boolean;
  override_reason: string | null;
};

type ApplicationDraft = {
  id: string;
  application_id: string;
  to_email: string;
  subject: string;
  body_text: string;
  draft_version: number;
  content_hash: string;
  source_metadata: Record<string, unknown>;
};

type ApplicationWithDraft = {
  application: { id: string };
  draft: ApplicationDraft;
  warnings: string[];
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
  const [jobPosts, setJobPosts] = React.useState<JobPost[]>([]);
  const [jobPostText, setJobPostText] = React.useState("");
  const [jobPostFile, setJobPostFile] = React.useState<File | null>(null);
  const [jobPostError, setJobPostError] = React.useState("");
  const [jobPostBusy, setJobPostBusy] = React.useState(false);
  const [jobDetails, setJobDetails] = React.useState<Record<string, JobDetails>>(
    {},
  );
  const [jobDetailBusy, setJobDetailBusy] = React.useState("");
  const [jobMatches, setJobMatches] = React.useState<
    Record<string, ResumeMatch[]>
  >({});
  const [applicationDrafts, setApplicationDrafts] = React.useState<
    Record<string, ApplicationWithDraft>
  >({});

  const loadResumes = React.useCallback(async () => {
    const response = await fetch(`${API_URL}/api/v1/resumes`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    if (!response.ok) {
      throw new Error("Unable to load resumes");
    }
    setResumes((await response.json()) as Resume[]);
  }, [session.access_token]);

  const loadJobPosts = React.useCallback(async () => {
    const response = await fetch(`${API_URL}/api/v1/job-posts`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    });
    if (!response.ok) throw new Error("Unable to load saved job posts");
    setJobPosts((await response.json()) as JobPost[]);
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

  React.useEffect(() => {
    void loadJobPosts().catch((caught: unknown) => {
      setJobPostError(
        caught instanceof Error ? caught.message : "Unable to load saved job posts",
      );
    });
  }, [loadJobPosts]);

  async function uploadResume(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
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
      form.reset();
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

  async function saveJobPostText(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setJobPostBusy(true);
    setJobPostError("");
    try {
      const response = await fetch(`${API_URL}/api/v1/job-posts`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${session.access_token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ text: jobPostText }),
      });
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to save job post");
      }
      setJobPostText("");
      form.reset();
      await loadJobPosts();
    } catch (caught) {
      setJobPostError(
        caught instanceof Error ? caught.message : "Unable to save job post",
      );
    } finally {
      setJobPostBusy(false);
    }
  }

  async function uploadJobPost(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!jobPostFile) {
      setJobPostError("Choose a PDF, PNG, or JPEG job-post file.");
      return;
    }
    setJobPostBusy(true);
    setJobPostError("");
    try {
      const body = new FormData();
      body.append("file", jobPostFile);
      const response = await fetch(`${API_URL}/api/v1/job-posts/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${session.access_token}` },
        body,
      });
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to upload job post");
      }
      setJobPostFile(null);
      form.reset();
      await loadJobPosts();
    } catch (caught) {
      setJobPostError(
        caught instanceof Error ? caught.message : "Unable to upload job post",
      );
    } finally {
      setJobPostBusy(false);
    }
  }

  async function understandJobPost(postId: string) {
    setJobDetailBusy(postId);
    setJobPostError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/jobs/job-posts/${postId}/understand`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${session.access_token}` },
        },
      );
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to understand job post");
      }
      const details = (await response.json()) as JobDetails;
      setJobDetails((current) => ({
        ...current,
        [postId]: details,
      }));
    } catch (caught) {
      setJobPostError(
        caught instanceof Error
          ? caught.message
          : "Unable to understand job post",
      );
    } finally {
      setJobDetailBusy("");
    }
  }

  async function correctJobUnderstanding(
    postId: string,
    event: React.FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    const details = jobDetails[postId];
    if (!details) return;

    const form = new FormData(event.currentTarget);
    const companyName = String(form.get("company_name") ?? "").trim();
    const jobTitle = String(form.get("job_title") ?? "").trim();
    setJobDetailBusy(postId);
    setJobPostError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/jobs/${details.job.id}`,
        {
          method: "PATCH",
          headers: {
            Authorization: `Bearer ${session.access_token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            company_name: companyName || null,
            job_title: jobTitle || null,
          }),
        },
      );
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to correct job understanding");
      }
      const corrected = (await response.json()) as JobDetails;
      setJobDetails((current) => ({
        ...current,
        [postId]: corrected,
      }));
    } catch (caught) {
      setJobPostError(
        caught instanceof Error
          ? caught.message
          : "Unable to correct job understanding",
      );
    } finally {
      setJobDetailBusy("");
    }
  }

  async function matchJobResumes(postId: string) {
    const details = jobDetails[postId];
    if (!details) {
      setJobPostError("Analyze the job before matching resumes.");
      return;
    }
    setJobDetailBusy(postId);
    setJobPostError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/jobs/${details.job.id}/match`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${session.access_token}` },
        },
      );
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to match resumes");
      }
      const matches = (await response.json()) as ResumeMatch[];
      setJobMatches((current) => ({
        ...current,
        [postId]: matches,
      }));
    } catch (caught) {
      setJobPostError(
        caught instanceof Error ? caught.message : "Unable to match resumes",
      );
    } finally {
      setJobDetailBusy("");
    }
  }

  async function createApplicationDraft(
    postId: string,
    event: React.FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const resumeId = String(form.get("resume_id") ?? "");
    const recipientEmail = String(form.get("recipient_email") ?? "");
    if (!resumeId || !recipientEmail) {
      setJobPostError("Select an active resume and source-backed recipient.");
      return;
    }

    setJobDetailBusy(postId);
    setJobPostError("");
    try {
      const response = await fetch(`${API_URL}/api/v1/applications`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${session.access_token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          job_id: jobDetails[postId].job.id,
          resume_id: resumeId,
          recipient_email: recipientEmail,
          override_no_reply:
            form.get("override_no_reply") === "true",
        }),
      });
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to create email draft");
      }
      const result = (await response.json()) as ApplicationWithDraft;
      setApplicationDrafts((current) => ({ ...current, [postId]: result }));
    } catch (caught) {
      setJobPostError(
        caught instanceof Error ? caught.message : "Unable to create email draft",
      );
    } finally {
      setJobDetailBusy("");
    }
  }

  async function saveApplicationDraft(
    postId: string,
    event: React.FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    const existing = applicationDrafts[postId];
    if (!existing) return;
    const form = new FormData(event.currentTarget);
    setJobDetailBusy(postId);
    setJobPostError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/applications/${existing.application.id}/draft`,
        {
          method: "PATCH",
          headers: {
            Authorization: `Bearer ${session.access_token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            subject: String(form.get("subject") ?? ""),
            body_text: String(form.get("body_text") ?? ""),
          }),
        },
      );
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to save edited email draft");
      }
      const updated = (await response.json()) as ApplicationDraft;
      setApplicationDrafts((current) => ({
        ...current,
        [postId]: {
          ...existing,
          draft: updated,
        },
      }));
    } catch (caught) {
      setJobPostError(
        caught instanceof Error
          ? caught.message
          : "Unable to save edited email draft",
      );
    } finally {
      setJobDetailBusy("");
    }
  }

  async function regenerateApplicationDraft(postId: string) {
    const existing = applicationDrafts[postId];
    if (!existing) return;
    setJobDetailBusy(postId);
    setJobPostError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/applications/${existing.application.id}/draft/regenerate`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${session.access_token}` },
        },
      );
      if (!response.ok) {
        const payload = (await response.json()) as { detail?: string };
        throw new Error(payload.detail ?? "Unable to regenerate email draft");
      }
      const draft = (await response.json()) as ApplicationDraft;
      setApplicationDrafts((current) => ({
        ...current,
        [postId]: { ...existing, draft },
      }));
    } catch (caught) {
      setJobPostError(
        caught instanceof Error
          ? caught.message
          : "Unable to regenerate email draft",
      );
    } finally {
      setJobDetailBusy("");
    }
  }


  async function downloadJobPost(postId: string) {
    setJobPostError("");
    try {
      const response = await fetch(
        `${API_URL}/api/v1/job-posts/${postId}/download`,
        { headers: { Authorization: `Bearer ${session.access_token}` } },
      );
      if (!response.ok) throw new Error("Unable to download job-post file");
      const result = (await response.json()) as { signed_url: string };
      window.open(result.signed_url, "_blank", "noopener,noreferrer");
    } catch (caught) {
      setJobPostError(
        caught instanceof Error ? caught.message : "Unable to download job post",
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
          <article className="panel wide job-post-manager">
            <p className="eyebrow">Job-post intake</p>
            <h2>Save a job post</h2>
            <p>
              Paste the description or upload a text-based PDF or image.
              Images are processed with local OCR.
            </p>
            {jobPostError && <div className="alert error">{jobPostError}</div>}
            <form onSubmit={saveJobPostText}>
              <label>
                Job-post text
                <textarea
                  value={jobPostText}
                  onChange={(event) => setJobPostText(event.target.value)}
                  minLength={10}
                  maxLength={100000}
                  rows={6}
                  placeholder="Paste the job description here..."
                  required
                />
              </label>
              <button type="submit" disabled={jobPostBusy}>
                {jobPostBusy ? "Saving..." : "Save pasted text"}
              </button>
            </form>
            <form onSubmit={uploadJobPost}>
              <label>
                PDF, PNG, or JPEG file
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg"
                  onChange={(event) =>
                    setJobPostFile(event.target.files?.[0] ?? null)
                  }
                  required
                />
              </label>
              <button type="submit" disabled={jobPostBusy}>
                {jobPostBusy ? "Processing..." : "Upload and extract"}
              </button>
            </form>
            {jobPosts.length === 0 ? (
              <p className="empty-state">No job posts saved yet.</p>
            ) : (
              <ul className="job-post-list">
                {jobPosts.map((post) => (
                  <li key={post.id}>
                    <div className="job-post-copy">
                      <strong>
                        {post.input_type} · {post.extraction_status}
                      </strong>
                      <p>
                        {post.extracted_text || post.original_text}
                      </p>
                    </div>
                    <div className="resume-actions">
                      <button
                        type="button"
                        className="secondary-button"
                        disabled={jobDetailBusy === post.id}
                        onClick={() => void understandJobPost(post.id)}
                      >
                        {jobDetailBusy === post.id
                          ? "Analyzing..."
                          : "Analyze job"}
                      </button>
                      {post.input_type !== "TEXT" && (
                        <button
                          type="button"
                          className="secondary-button"
                          onClick={() => void downloadJobPost(post.id)}
                        >
                          Download source
                        </button>
                      )}
                    </div>
                    {jobDetails[post.id] && (
                      <div className="job-understanding">
                        <p>
                          <strong>
                            {jobDetails[post.id].job.job_title ||
                              "Job title not identified"}
                          </strong>
                          {jobDetails[post.id].job.company_name &&
                            ` · ${jobDetails[post.id].job.company_name}`}
                        </p>
                        {jobDetails[post.id].job.risk_flags.length > 0 && (
                          <p className="alert error">
                            Risk flags:{" "}
                            {jobDetails[post.id].job.risk_flags.join(", ")}
                          </p>
                        )}
                        {jobDetails[post.id].recruiter_contacts.map(
                          (contact) => (
                            <p key={contact.id}>
                              <strong>{contact.email}</strong>
                              {" — "}
                              {contact.contact_type || "unknown"}
                              {!contact.user_verified &&
                                " (candidate; requires confirmation)"}
                              <br />
                              Evidence: {contact.source_excerpt}
                            </p>
                          ),
                        )}
                        {jobDetails[post.id].recruiter_contacts.length === 0 && (
                          <p>
                            No reliable recruiter email found. A portal or
                            manual route may be required.
                          </p>
                        )}
                        <form
                          onSubmit={(event) =>
                            void correctJobUnderstanding(post.id, event)
                          }
                        >
                          <label>
                            Company
                            <input
                              name="company_name"
                              defaultValue={
                                jobDetails[post.id].job.company_name || ""
                              }
                            />
                          </label>
                          <label>
                            Job title
                            <input
                              name="job_title"
                              defaultValue={
                                jobDetails[post.id].job.job_title || ""
                              }
                            />
                          </label>
                          <button type="submit" className="secondary-button">
                            Save corrections
                          </button>
                        </form>
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={jobDetailBusy === post.id}
                          onClick={() => void matchJobResumes(post.id)}
                        >
                          {jobDetailBusy === post.id
                            ? "Matching..."
                            : "Match resumes"}
                        </button>
                        {jobMatches[post.id] &&
                          jobMatches[post.id].length > 0 && (
                            <div className="match-results">
                              {jobMatches[post.id].map((match) => (
                                <article
                                  key={match.id}
                                  className={
                                    match.hard_eligible
                                      ? "match-result eligible"
                                      : "match-result blocked"
                                  }
                                >
                                  <strong>
                                    {(match.overall_score * 100).toFixed(1)}%
                                  </strong>
                                  <p>
                                    {match.hard_eligible
                                      ? "Hard-eligible"
                                      : "Hard eligibility failed"}
                                    {" · Resume v"}
                                    {match.resume_version}
                                  </p>
                                  <p>
                                    Score:{" "}
                                    {Object.entries(match.score_breakdown)
                                      .map(
                                        ([name, score]) =>
                                          `${name} ${(score * 100).toFixed(0)}%`,
                                      )
                                      .join(" · ")}
                                  </p>
                                  {match.missing_requirements.length > 0 && (
                                    <p>
                                      Missing:{" "}
                                      {match.missing_requirements.join(", ")}
                                    </p>
                                  )}
                                  {match.matched_evidence.length > 0 && (
                                    <ul>
                                      {match.matched_evidence.map((item) => (
                                        <li key={item.requirement}>
                                          <strong>{item.requirement}:</strong>{" "}
                                          {item.resume_evidence}
                                        </li>
                                      ))}
                                    </ul>
                                  )}
                                  {match.warnings.length > 0 && (
                                    <p className="match-warning">
                                      {match.warnings.join(" ")}
                                    </p>
                                  )}
                                </article>
                              ))}
                            </div>
                          )}
                        {applicationDrafts[post.id] ? (
                          <form
                            key={applicationDrafts[post.id].draft.id}
                            className="email-draft-editor"
                            onSubmit={(event) =>
                              void saveApplicationDraft(post.id, event)
                            }
                          >
                            <h3>
                              Email draft · v
                              {applicationDrafts[post.id].draft.draft_version}
                            </h3>
                            <p>
                              To: {applicationDrafts[post.id].draft.to_email}
                            </p>
                            <label>
                              Subject
                              <input
                                name="subject"
                                defaultValue={
                                  applicationDrafts[post.id].draft.subject
                                }
                                maxLength={180}
                                required
                              />
                            </label>
                            <label>
                              Message
                              <textarea
                                name="body_text"
                                defaultValue={
                                  applicationDrafts[post.id].draft.body_text
                                }
                                maxLength={10000}
                                rows={8}
                                required
                              />
                            </label>
                            <p className="match-warning">
                              Review for accuracy. Draft changes are versioned;
                              sending is not available in this module.
                            </p>
                            <button
                              type="submit"
                              className="secondary-button"
                              disabled={jobDetailBusy === post.id}
                            >
                              Save new draft version
                            </button>
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={jobDetailBusy === post.id}
                              onClick={() =>
                                void regenerateApplicationDraft(post.id)
                              }
                            >
                              Regenerate from job
                            </button>
                          </form>
                        ) : (
                          <form
                            className="application-draft-create"
                            onSubmit={(event) =>
                              void createApplicationDraft(post.id, event)
                            }
                          >
                            <h3>Create an email draft</h3>
                            <label>
                              Active resume
                              <select name="resume_id" required defaultValue="">
                                <option value="" disabled>
                                  Select a resume
                                </option>
                                {resumes
                                  .filter(
                                    (resume) =>
                                      resume.status === "READY" &&
                                      resume.is_active,
                                  )
                                  .map((resume) => (
                                    <option
                                      key={resume.id}
                                      value={resume.id}
                                    >
                                      {resume.original_filename} · v
                                      {resume.version_number}
                                    </option>
                                  ))}
                              </select>
                            </label>
                            <label>
                              Source-backed recipient
                              <select
                                name="recipient_email"
                                required
                                defaultValue=""
                              >
                                <option value="" disabled>
                                  Confirm recipient
                                </option>
                                {jobDetails[post.id].recruiter_contacts
                                  .filter((contact) => contact.syntax_valid)
                                  .map((contact) => (
                                    <option
                                      key={contact.id}
                                      value={contact.email}
                                    >
                                      {contact.email} ·{" "}
                                      {contact.contact_type || "contact"}
                                    </option>
                                  ))}
                              </select>
                            </label>
                            <label className="no-reply-override">
                              <input
                                type="checkbox"
                                name="override_no_reply"
                                value="true"
                              />
                              I explicitly want to use a no-reply address if
                              selected
                            </label>
                            <button
                              type="submit"
                              className="secondary-button"
                              disabled={
                                jobDetailBusy === post.id ||
                                resumes.every(
                                  (resume) =>
                                    resume.status !== "READY" ||
                                    !resume.is_active,
                                ) ||
                                !jobDetails[post.id].recruiter_contacts.some(
                                  (contact) => contact.syntax_valid,
                                )
                              }
                            >
                              Create editable draft
                            </button>
                          </form>
                        )}
                      </div>
                    )}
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

