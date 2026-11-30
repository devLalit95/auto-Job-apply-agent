# JobApply AI

JobApply AI is a modular, security-first job-application assistant. It converts
job-post text or uploads into reviewed, approved emails sent through the user's
Gmail account.

## Development baseline

- Python 3.14.10 managed with `uv`
- FastAPI 0.162.x and Pydantic 2.14.x
- Node.js 26 LTS and pnpm
- React 19.3.x and Vite 8.4.x
- Supabase for PostgreSQL, Auth, and private Storage

## Setup

1. Install Python 3.14, `uv`, Node.js 26, pnpm, and Docker.
2. Copy `.env.example` to `.env` and fill values only for services used by the
   module currently being implemented.
3. Install dependencies:
   ```bash
   make setup
   ```
4. Start the backend:
   ```bash
   make backend
   ```
5. Start the frontend:
   ```bash
   make frontend
   ```

Frontend: `http://localhost:5173`  
Backend API: `http://localhost:8000`  
Health: `http://localhost:8000/api/v1/health`

## Validation

```bash
make check
make test
```

Secrets must remain uncommitted. See `.env.example` for backend-only variables.

