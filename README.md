# Meridian

Meridian shows how well one resume fits each job you are considering. Add a resume and any number of job postings: each job gets a score, the skills you have, and the skills you are missing. You can also ask questions, and every answer links to the exact passage it came from.

Scores are calculated from the text, not guessed by a model. The chat is not allowed to claim a skill the resume does not contain.

The sample data (Alex Rivera and three postings) is fictional.

**Demo video:** [Watch the 5-minute demo walkthrough on Google Drive](https://drive.google.com/file/d/1I6NiiKZhH9gtmJgSbniOvXsRk10UHacD/view?usp=drivesdk)

![Fit scores for the sample resume against three jobs](docs/screenshots/01-fit-matrix.png)

## Quick start

**Docker** (simplest):

```bash
docker compose up --build
```

Open http://localhost:8000. The sample resume and three postings load on first launch.

**Local development** (Python 3.11+ and Node 26):

```bash
# Terminal 1: API on port 8000
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

# Terminal 2: web app on port 5173
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Port 8000 must be free, because the web app forwards API calls there.

**Tests:**

```bash
cd backend && ruff check . && pytest              # 27 tests, including an 8-case grounding eval
cd frontend && npm test && npm run typecheck      # 5 tests
```

CI runs the same commands on every push.

## Offline mode vs. an API key

The app works with no API key. A key only changes how chat answers are written. Scores, search, and the source check are the same either way.

**Offline (default).** No model is called and nothing leaves the server. The engine (`backend/app/llm/local.py`) works out what kind of question was asked (missing skills, interview prep, "do I have X", experience alignment, or general), then builds the answer from sentence templates filled with facts that are already verified: the gap list, the closest passages, and search results. Every sentence carries a citation. It cannot invent a skill, but answers read like a structured report and open-ended questions get quoted passages back.

**With a key.** The same search runs, then up to 10 matching passages go to the model with instructions to use only those passages and cite every factual sentence. The model writes a natural answer. That draft is checked before it is shown. If a citation is wrong, a quote is not real, or a skill is claimed without support, the draft is discarded and the offline answer is shown instead, with a note. The same happens if the provider is down, times out, or declines.

| | Offline | With an API key |
|---|---|---|
| Cost | Free | Paid per token |
| Speed | Milliseconds | A few seconds |
| Privacy | Nothing leaves the server | Matching passages are sent to the provider |
| Answers | Templated, structured | Natural language, handles open-ended questions |
| Scores | Same | Same |

**Setup.** Copy `.env.example` to `backend/.env` (or to the repo root for Docker) and add one key. With `LLM_PROVIDER=auto`, the first key found is used:

| Provider | Key | Default model |
|---|---|---|
| OpenAI | `OPENAI_API_KEY` | `gpt-6.1-terra` |
| Anthropic | `ANTHROPIC_API_KEY` | `claude-opus-5-5` |
| OpenRouter | `OPENROUTER_API_KEY` | `openai/gpt-6.1-terra` |

`LLM_MODEL` overrides the default. `LLM_PROVIDER=local` forces offline mode. The **Details** button in the app shows which engine answered, timings, and token counts.

## Architecture

```mermaid
flowchart LR
  UI["React app"] --> API["FastAPI"]
  API --> Parse["Parse PDF, DOCX, TXT, MD"]
  Parse --> Chunk["Split by section"]
  Chunk --> DB["SQLite (demo storage)"]
  DB --> Search["BM25 + TF-IDF search"]
  API --> Fit["Score each job"]
  API --> Chat["Answer a question"]
  Chat --> Search
  Chat --> Engine{"Engine"}
  Engine --> Local["Offline templates"]
  Engine --> Remote["OpenAI, Anthropic, or OpenRouter"]
  Remote --> Check["Source check"]
  Check -->|fails| Local
```

| Part | Code | What it does |
|---|---|---|
| Parse | `backend/app/ingestion/parse.py` | Reads PDF, DOCX, TXT, Markdown. Scanned PDFs are rejected with a clear error. |
| Chunk | `backend/app/ingestion/chunking.py` | Splits on section headings, about 900 characters per chunk. |
| Store | `backend/app/store/db.py` | SQLite. Fine for a demo, not for production (see below). |
| Search | `backend/app/retrieval/` | 0.6 x BM25 + 0.4 x TF-IDF, in memory. |
| Score | `backend/app/analysis/` | 80% skill coverage + 20% experience wording overlap. No model. |
| Answer | `backend/app/services/workspace.py`, `backend/app/llm/` | Offline templates or one model call. |
| Check | `backend/app/guardrails/grounding.py` | Citations exist, quotes are real, claimed skills appear in the cited passage. |
| UI | `frontend/src/` | Score cards, chat with numbered sources, side-by-side passages. |

`GET /health` and `GET /metrics` report status, counts, timings, and grounding results. Logs are JSON on stdout.

## Deploying on AWS

The app is one Docker image. It serves the web app and the API on port 8000, keeps data in `DATA_DIR`, and uses `GET /health` as its health check.

### Demo: one EC2 instance

Good for showing the app. Not production.

1. Launch an EC2 instance (Amazon Linux 2023, `t3.small`). Allow inbound port 8000 from your own IP only, since the app has no login.
2. Install Docker and the Compose plugin, clone the repo, and start it:

   ```bash
   sudo dnf install -y docker git && sudo systemctl enable --now docker
   sudo mkdir -p /usr/local/lib/docker/cli-plugins
   sudo curl -SL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 \
     -o /usr/local/lib/docker/cli-plugins/docker-compose && sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
   git clone https://github.com/HamzaElSousi/Meridian-Career-Intelligence-Assistant.git meridian && cd meridian
   cp .env.example .env   # optional: add an API key
   sudo docker compose up -d --build
   ```

3. Open `http://<public-ip>:8000`.

This runs SQLite on the instance disk. That is acceptable for a demo and nothing more.

### Production

**SQLite is not a production database.** It allows one writer at a time, cannot be shared between servers, and lives on one machine's disk, so it blocks scaling, failover, and safe backups. A production deployment must replace it:

- **Database:** Amazon RDS for PostgreSQL with the `pgvector` extension, for documents, chunks, and vectors.
- **Files:** Amazon S3 for the original uploads (encrypted, private, with a retention policy).
- **Code change required:** the storage layer (`backend/app/store/db.py`) and the search index (`backend/app/retrieval/`) are the two places to swap. The rest of the app does not depend on SQLite.

Target setup once that change is made:

```mermaid
flowchart LR
  User["Browser"] --> ALB["Load balancer (HTTPS, ACM)"]
  ALB --> ECS["ECS Fargate: 2+ Meridian tasks"]
  ECR["ECR image"] --> ECS
  ECS --> RDS["RDS PostgreSQL + pgvector"]
  ECS --> S3["S3: uploaded files"]
  SM["Secrets Manager: API keys, DB password"] --> ECS
  ECS --> CW["CloudWatch logs and alarms"]
  ECS -.optional.-> LLM["Model provider"]
```

1. Push the image to ECR (`docker build --platform linux/amd64`, `docker push`).
2. Create RDS PostgreSQL with pgvector, and an S3 bucket, in a private VPC.
3. Put API keys and the database password in Secrets Manager.
4. Create an ECS Fargate service with two or more tasks behind an Application Load Balancer (health check `/health`, HTTPS with an ACM certificate). Logs go to CloudWatch.
5. Add sign-in (for example Amazon Cognito on the load balancer). Resumes are personal data.
6. Deploy updates by pushing a new image and running `aws ecs update-service --force-new-deployment`.

The same design works on GCP (Cloud Run, Cloud SQL, Cloud Storage) and Azure (Container Apps, Azure Database for PostgreSQL, Blob Storage).

**Also needed for production:** authentication and per-user data, rate limits and spend caps on model calls, upload virus scanning, and a non-root container user.

## Key technical decisions

- **Scores do not use a model.** A score you cannot recompute is not a score. Skill matching uses a catalog with aliases, so "Java" does not match inside "JavaScript".
- **Offline mode is the core path, not a stub.** The evals run against it. A remote model is optional and must pass the same check or it is thrown away.
- **No agent framework.** The flow is one search, an optional model call, and a check. A framework would hide that.
- **SQLite and an in-memory index for the demo.** Anyone can run it with one command and no accounts. Production needs Postgres, as described above.
- **TF-IDF instead of neural embeddings.** No model download, deterministic, and good at the main job: finding the posting that literally says "FHIR". It does not understand paraphrases; semantic embeddings are the planned upgrade.

## Engineering standards

- Config from environment variables, `.env.example` provided, no secrets in the repo.
- Typed boundaries between parsing, chunking, search, scoring, answering, and HTTP.
- `ruff`, `pytest`, `vitest`, and `tsc` in CI.
- Request IDs, JSON logs, `/health`, `/metrics`.
- 5 MB upload limit and a file type allow-list.
- Tests target the failures that matter: invented skills, wrong employers, parsing errors.

Left out on purpose for this demo: authentication, multi-user data, encryption at rest, OCR for scanned PDFs, and production infrastructure code.

## How AI tools were used

- I used Claude Code to improve and simplify the UI: one card per job with a clear score, a chat that shows its sources, and proper empty, loading, and error states. I set the goal and the limits, and the backend and scoring were off limits.
- I kept the code to my preferences by writing the rules into each request: don't change backend behavior or scoring, use plain labels, no em dashes, no extra notes files, and no commits or pushes without my OK.
- After each round of changes I reran the same checks (`ruff check`, `pytest`, `npm test`, `npm run typecheck`) and checked the running app.
- My do's: give the assistant clear limits, verify its work with tests and in the running app, and read the changes before keeping them. My don'ts: don't let it touch the scoring, make up facts, or commit and push without asking me first.

## What to do next

- Postgres with pgvector and S3, replacing SQLite (required for production).
- Semantic embeddings alongside TF-IDF, then a reranker on the top results.
- Sign-in and per-user libraries.
- A broader skill source (such as ESCO or O*NET) so unknown tools show up as gaps.
- Layout-aware PDF parsing, with OCR only when a PDF has no text layer.
- A larger eval set from real, anonymized resume and job pairs.

## Screenshots

![An answer with numbered sources](docs/screenshots/02-grounded-chat.png)

![Resume passage beside the posting passage](docs/screenshots/03-side-by-side.png)

![Scores after a fourth posting is added](docs/screenshots/04-added-posting.png)
