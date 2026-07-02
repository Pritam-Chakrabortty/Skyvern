# Skyvern Job Agent — FastAPI Backend

Automate job applications end-to-end: upload your resume + a JSON profile, and Skyvern's AI browser agent fills and submits the form on any site.

---

## Architecture

```
User
 │
 ├─ POST /api/v1/uploads/resume          ← upload PDF/DOCX resume
 ├─ POST /api/v1/uploads/document        ← upload cover letter, etc.
 │
 └─ POST /api/v1/applications            ← kick off Skyvern task
         │
         └──► Skyvern API ──► Browser Agent ──► Job Form ──► Submit
                    │
                    └──► POST /api/v1/applications/webhook/skyvern  (callback)
```

---

## Quick Start

### 1. Clone & install

```bash
git clone <your-repo>
cd skyvern-job-agent
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env and add your SKYVERN_API_KEY
# Get one at https://app.skyvern.com/settings
```

### 3. Run

```bash
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** for the interactive Swagger UI.

---

## API Usage

### Step 1 — Upload resume

```bash
curl -X POST http://localhost:8000/api/v1/uploads/resume \
  -F "file=@/path/to/resume.pdf" \
  -F "upload_to_skyvern=true"
```

Response:
```json
{
  "file_id": "abc-123",
  "filename": "resume.pdf",
  "file_type": "resume",
  ...
}
```

### Step 2 — (Optional) Upload supporting docs

```bash
curl -X POST http://localhost:8000/api/v1/uploads/document \
  -F "file=@cover_letter.pdf" \
  -F "doc_type=cover_letter"
```

### Step 3 — Submit application

```bash
curl -X POST http://localhost:8000/api/v1/applications \
  -H "Content-Type: application/json" \
  -d '{
    "job_url": "https://jobs.example.com/apply/senior-engineer",
    "resume_file_id": "abc-123",
    "application_data": { ...see example_application.json... },
    "webhook_url": "https://yourserver.com/api/v1/applications/webhook/skyvern"
  }'
```

### Step 4 — Track status

```bash
curl http://localhost:8000/api/v1/applications/{application_id}
```

Statuses: `pending` → `queued` → `running` → `completed` / `failed`

---

## application_data JSON Schema

See `example_application.json` for a complete example. Key fields:

| Field | Type | Description |
|---|---|---|
| `personal_info` | object | Name, email, phone, address, social links |
| `work_experience` | array | List of roles with company, title, dates |
| `education` | array | Degrees with institution, field, year |
| `skills` | string[] | Skills list |
| `custom_answers` | object | `{"Question": "Your answer"}` for essay questions |
| `extra_fields` | object | Any additional form fields by label |

---

## Endpoints Reference

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/uploads/resume` | Upload resume |
| `POST` | `/api/v1/uploads/document` | Upload supporting doc |
| `GET` | `/api/v1/uploads/{file_id}` | Get file metadata |
| `POST` | `/api/v1/applications` | Create application (launches Skyvern) |
| `GET` | `/api/v1/applications` | List all applications |
| `GET` | `/api/v1/applications/{id}` | Get application + live Skyvern status |
| `POST` | `/api/v1/applications/{id}/cancel` | Cancel running application |
| `POST` | `/api/v1/applications/webhook/skyvern` | Skyvern webhook receiver |
| `GET` | `/api/v1/agents` | List agent templates |

---

## Production Notes

- **Database**: Replace `app/services/store.py` with SQLAlchemy + PostgreSQL/SQLite
- **File storage**: Replace local disk with S3 / GCS
- **Auth**: Add OAuth2 / API key middleware
- **Queue**: Replace `BackgroundTasks` with Celery + Redis for reliable task execution
- **Webhook**: Deploy behind HTTPS so Skyvern can reach your callback URL

---

## Skyvern Resources

- Docs: https://docs.skyvern.com
- API keys: https://app.skyvern.com/settings
- Agent templates: https://app.skyvern.com/discover
- GitHub: https://github.com/Skyvern-AI/skyvern
