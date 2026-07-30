# Portfolio Contact API

A backend service for a developer portfolio landing page. Its core feature is
a contact form endpoint that validates submissions, analyzes the message with
AI (sentiment, category, summary), persists it, and sends notification /
confirmation emails — all without a database.

## Features

- `POST /api/contact` — validated contact form submission with AI analysis
- `GET /api/health` — liveness check
- `GET /api/metrics` — basic usage statistics
- AI-powered comment analysis via OpenAI, with a safe fallback if the AI is unavailable
- Email notifications (owner + user), swappable between a file-based dev backend and real SMTP
- Per-IP rate limiting (429 on abuse)
- Configurable CORS so the API can be called from a portfolio site on another domain
- Structured logging to `logs/app.log`
- Consistent JSON error responses for every failure mode, including 404/405s
- Filesystem-based persistence (`data/contacts.json`, `data/metrics.json`) — no DB required

## Architecture

Layered architecture with a one-directional dependency flow:

```
controllers  → HTTP layer only: validate input, call a service, return a response
services     → business logic (ContactService orchestrates AI + email + persistence)
repositories → filesystem persistence
schemas      → Pydantic request/response contracts
middleware   → rate limiting, request logging
core         → exceptions and global exception handlers
config.py    → environment-driven settings (Pydantic Settings)
logger.py    → stdlib logging setup
```

**Why this shape?** Controllers must stay "dumb" — they translate HTTP ↔
domain objects and nothing else. All actual decisions (should we retry AI?
what happens if email fails?) live in `ContactService`, which is unit-testable
without spinning up FastAPI at all.

**Why no database?** The assessment describes it as optional, and a single
append-only JSON file behind a `ContactRepository` class keeps the project
runnable with zero setup while still demonstrating the Repository pattern.
Swapping in Postgres/SQLAlchemy later only means writing a new class that
satisfies the same `save()` contract — nothing else changes.

**Why in-memory rate limiting instead of a JSON file?** A file-based counter
would add disk I/O to every request and introduce race conditions the moment
there's more than one worker process. An in-memory sliding window (guarded by
a lock) is simpler and faster. The trade-off — limits reset on restart and
aren't shared across multiple worker processes — is listed under Future
Improvements.

**Why does `RateLimitMiddleware` return a response instead of raising?**
Starlette's `ExceptionMiddleware` — the component that dispatches handlers
registered via `app.add_exception_handler` — sits *inside* all user
middleware, not outside. An exception raised from a `BaseHTTPMiddleware`
subclass therefore skips past it entirely and would only ever reach the
catch-all `Exception` handler as a generic 500, instead of the specific 429.
`RateLimitMiddleware` sidesteps this by calling the shared
`rate_limit_exception_handler` directly and returning its response, so there's
still a single source of truth for the 429 body/headers without relying on
exception propagation that wouldn't actually work here.

## Project Structure

```
portfolio-contact-api/
├── app/
│   ├── main.py                       # App factory, middleware & router wiring, lifespan
│   ├── config.py                     # Pydantic Settings
│   ├── logger.py                     # Logging setup
│   ├── dependencies.py               # FastAPI DI providers (read services from app.state)
│   ├── controllers/
│   │   ├── contact_controller.py     # POST /api/contact
│   │   └── system_controller.py      # GET /api/health, /api/metrics
│   ├── services/
│   │   ├── ai_service.py             # OpenAI integration + fallback
│   │   ├── email_service.py          # EmailService protocol + File/SMTP implementations
│   │   ├── contact_service.py        # Orchestrates the submission workflow
│   │   └── metrics_service.py        # Thread-safe usage counters
│   ├── repositories/
│   │   └── contact_repository.py     # JSON file persistence
│   ├── schemas/
│   │   ├── contact.py                # ContactRequest / ContactResponse / AIAnalysis
│   │   └── common.py                 # ErrorResponse / HealthResponse / MetricsResponse
│   ├── middleware/
│   │   ├── rate_limit.py             # Per-IP sliding window limiter
│   │   └── request_logging.py        # Logs every request/response
│   └── core/
│       ├── exceptions.py             # Domain exception hierarchy
│       └── exception_handlers.py     # Translates exceptions → JSON responses
├── tests/
├── logs/                             # app.log written here at runtime
├── data/                             # contacts.json, metrics.json, emails/
├── .env.example
├── requirements.txt
└── README.md
```

## Installation

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY` if you want real AI analysis (the app
works fine without it — see Fallback Strategy below).

## Running Locally

```bash
uvicorn app.main:app --reload
```

The API is now available at `http://localhost:8000`. Interactive docs (Swagger UI)
at `http://localhost:8000/docs`, ReDoc at `http://localhost:8000/redoc`.

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `ENVIRONMENT` | `development` / `production` | `development` |
| `SECRET_KEY` | App secret (reserved for future use, e.g. signing) | `change-me-in-production` |
| `OPENAI_API_KEY` | OpenAI API key. If unset, AI analysis always falls back. | *(empty)* |
| `OPENAI_MODEL` | Model used for comment analysis | `gpt-4o-mini` |
| `OPENAI_TIMEOUT_SECONDS` | Timeout for AI requests | `10` |
| `EMAIL_BACKEND` | `file` (writes to `data/emails/`) or `smtp` | `file` |
| `OWNER_EMAIL` | Where owner notifications are sent | `owner@example.com` |
| `SMTP_HOST` / `SMTP_PORT` | SMTP server (used only if `EMAIL_BACKEND=smtp`) | `smtp.gmail.com` / `587` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | SMTP credentials | *(empty)* |
| `SMTP_USE_TLS` | Whether to use STARTTLS | `true` |
| `RATE_LIMIT_REQUESTS` | Max requests per window per IP | `5` |
| `RATE_LIMIT_WINDOW_SECONDS` | Window size in seconds | `60` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed origins, or `*` | `*` |

## API Documentation

### `POST /api/contact`

**Request body:**

```json
{
  "name": "Jane Doe",
  "phone": "+1 555 123 4567",
  "email": "jane.doe@example.com",
  "comment": "Hi, I'd love to know if you're available for freelance work in Q3."
}
```

Validation rules:
- `name`: 2-100 chars, trimmed, no line breaks or control characters (see Security below)
- `phone`: 7-20 chars; digits, spaces, dashes, parentheses, optional leading `+`; must contain at least one digit
- `email`: must be a valid email address
- `comment`: 10-2000 chars, trimmed

**Success response — `200 OK`:**

```json
{
  "id": "3f1b2c4e-...",
  "received_at": "2026-07-17T10:15:00Z",
  "analysis": {
    "sentiment": "positive",
    "category": "question",
    "summary": "User is asking about availability for freelance work."
  },
  "message": "Thank you for reaching out. A confirmation email has been sent."
}
```

**Example curl:**

```bash
curl -X POST http://localhost:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Jane Doe",
    "phone": "+1 555 123 4567",
    "email": "jane.doe@example.com",
    "comment": "Hi, I would love to know if you are available for freelance work in Q3."
  }'
```

### `GET /api/health`

```bash
curl http://localhost:8000/api/health
# {"status": "ok"}
```

### `GET /api/metrics`

```bash
curl http://localhost:8000/api/metrics
```

```json
{
  "total_requests": 12,
  "successful_requests": 10,
  "validation_errors": 2,
  "ai_calls": 10,
  "ai_failures": 1
}
```

## Error Responses

Every error follows the same shape:

```json
{
  "error": "VALIDATION_ERROR",
  "message": "One or more fields failed validation.",
  "details": { "email": "value is not a valid email address" }
}
```

| Status | `error` code | When |
|---|---|---|
| 404 / 405 / etc. | `HTTP_ERROR` | Unmatched route, wrong method, or any other built-in HTTPException |
| 422 | `VALIDATION_ERROR` | Request body fails Pydantic validation |
| 429 | `RATE_LIMIT_EXCEEDED` | Client exceeded the request limit (includes `Retry-After` header) |
| 500 | `INTERNAL_ERROR` | Persistence failure or any unhandled exception |

## AI Integration

`AIService` sends the comment to the OpenAI Chat Completions API (JSON mode)
with a system prompt instructing it to return `sentiment`, `category`, and a
one-sentence `summary`. The response is parsed into the `AIAnalysis` schema
so invalid enum values or malformed JSON are caught the same way a network
failure is.

## Fallback Strategy

If `OPENAI_API_KEY` is not set, the OpenAI request times out, the API errors,
or the response can't be parsed, `AIService.analyze()` never raises — it
returns:

```json
{ "sentiment": "unknown", "category": "other", "summary": "AI unavailable" }
```

The error is logged, the `ai_failures` metric is incremented, and the contact
submission still succeeds. AI availability is never a reason for the API to
fail a user's request. `ContactService` detects the fallback by comparing the
result against the shared `FALLBACK_ANALYSIS` constant (rather than matching
on the summary text), so the two stay in sync by construction.

## Logging

All logs go to `logs/app.log` (rotated at 5MB, 3 backups) and stdout, using
the standard `logging` module. Logged events include: every request/response
(method, path, status, duration), validation errors, unhandled exceptions,
AI requests and failures, email sends, and startup/shutdown.

## Rate Limiting

`RateLimitMiddleware` tracks request timestamps per client IP in memory using
a sliding window. Only `POST /api/contact` is protected — health checks and
metrics stay open. Exceeding the limit returns `429` with a `Retry-After`
header. See the Architecture section above for why this is in-memory rather
than file-backed.

**Known limitation:** the client IP is taken from the ASGI connection
(`request.client.host`), not from `X-Forwarded-For`. Behind a reverse proxy
this would show the proxy's IP for every client, effectively disabling
per-client limiting — and trusting `X-Forwarded-For` directly would let a
client spoof any IP it likes unless the proxy is configured to strip
client-supplied values for that header first. Fixing this properly requires
knowing your deployment topology, so it's left as a deployment-time concern
rather than guessed at here.

## Security

- **CORS** is enabled via `CORSMiddleware`, configured through
  `CORS_ALLOWED_ORIGINS`. It defaults to `*` for easy local development —
  restrict this to your actual portfolio domain(s) before deploying.
  `allow_credentials` is intentionally `False`, since browsers reject the
  combination of a wildcard origin with credentialed requests, and this API
  doesn't use cookies.
- **Email header injection:** `name` is interpolated into an email `Subject`
  header (see `EmailService`). The `ContactRequest` schema rejects any `name`
  containing `\r`, `\n`, or NUL, closing off header/line injection regardless
  of how the underlying email library handles those characters.
- **No auth on `/api/metrics`.** Anyone who can reach the API can read usage
  counts. Acceptable for this project's scope; see Future Improvements.

## Testing

```bash
pytest
```

- `test_contact_validation.py` — Pydantic schema rules (required fields, email/phone/length validation, trimming, control-character rejection)
- `test_contact_endpoint.py` — full request/response cycle, metrics tracking, error shapes (including 404s)
- `test_rate_limit.py` — limiter allows requests within the window, returns a real `429` (not a 500) beyond it, and leaves unprotected routes alone

Tests use FastAPI's `TestClient` with fake `AIService`/`EmailService`
implementations and temp-directory storage, so no network calls or real
emails happen during the test run.

## Future Improvements

- Swap the in-memory rate limiter for Redis if running multiple worker processes
- Move contact storage from JSON file to a real database once submission volume grows
- Add retry/backoff for transient OpenAI failures instead of failing fast to the fallback
- Add authentication for the `/api/metrics` endpoint
- Add request ID propagation for easier log correlation
