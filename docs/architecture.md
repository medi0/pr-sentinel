# Architecture

```mermaid
flowchart LR
  GH[GitHub] -->|signed webhook| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API -->|job id| Q[(Redis)]
  Q --> W[Worker]
  W -->|fetch diff and files| GH
  W --> S[Ruff and Bandit]
  W --> L[LLM, optional]
  S --> V[Validate, dedupe, rank]
  L --> V
  V --> DB
  V -->|review comments| GH
```

## Database: `jobs`
One row per (repo, PR, commit): `id, repo, pr, sha, installation, status, updated_at, error, findings`.
Status moves from `queued` to `running` to `done` or `failed`. Findings are stored as JSON.
