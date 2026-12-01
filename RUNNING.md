# Run locally

## Requirements

- Python 3.14 and `uv`
- Node.js 26 and pnpm 10.34.9

On this machine, select the installed Node 26 before continuing:

```bash
export PATH="$HOME/.local/opt/node-v26.14.0-linux-x64/bin:$HOME/.local/bin:$PATH"
node --version
```

## Setup once

Run Make commands from the project root:

```bash
cd ~/React/JobApply
make setup
```

## Start the app

Open two terminals. In **each** terminal, start from the project root:

Terminal 1 — backend:

```bash
cd ~/React/JobApply
make backend
```

Terminal 2 — frontend:

```bash
cd ~/React/JobApply
make frontend
```

Do not run `make backend` from `backend/` or `make frontend` from `frontend/`; those targets are only defined in the root Makefile.

Open <http://localhost:5173>. Backend health check: <http://localhost:8000/api/v1/health>.

The current app is a foundation page with a backend health endpoint; database and external-service credentials are not needed to run it.
