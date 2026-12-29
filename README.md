# PR Sentinel
Reviews Python pull requests with Ruff, Bandit and an optional LLM, then posts non-blocking comments.

`GitHub webhook -> FastAPI -> Redis queue -> worker -> analyzers + LLM -> validate -> PR review`

## Run
1. Create a GitHub App (Contents: read, Pull requests: read/write, event: Pull request) and install it.
2. Copy `.env.example` to `.env` and fill it in.
3. `docker compose up --build`, then expose port 8000 `/webhook` through an HTTPS tunnel.

Tests: `pip install -e ".[dev]" && pytest`

## API
Send `Authorization: Bearer $API_TOKEN`. Interactive docs are at `/docs`.

| Endpoint | Purpose |
|---|---|
| `GET /health`, `GET /ready` | Liveness and readiness (no token) |
| `GET /jobs?limit=&offset=` | Review history |
| `GET /jobs/{id}` | Job status |
| `GET /jobs/{id}/findings` | Findings |
| `POST /jobs/{id}/retry` | Retry a failed or stale job |

## Design decisions
- PR code is analyzed, never executed; `noqa`/`nosec` are ignored.
- AI findings must quote the exact added line, or they are dropped.
- A unique (repo, PR, commit) key prevents duplicate jobs; failed jobs retry up to 3 times.

## Limitations
- A job stuck for 30 minutes is requeued only by redelivery or the retry endpoint.
- Duplicate reviews are detected by a marker, but two simultaneous workers could still race.
- Rate-limit waits over 60 seconds fail the attempt and rely on job retries.
- Python only; at most 30 files.
- Compose database credentials are for local development only.
- AI review sends added lines to the model provider.

## More
- [Architecture and schema](docs/architecture.md)
- [Sample review](docs/sample-review.md)
- [Evaluation](docs/evaluation.md): `python -m eval.run`

## Future work
More languages, more surrounding context for the AI, a findings table for querying, a larger benchmark.
