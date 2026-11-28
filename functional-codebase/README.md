# Functional Peer Review and Evaluation Gateway

## AI Usage Log
| AI Contribution % | Summary of prompt |
| :---------------: | ----------------- |
|       100%        | Using ProjectPortalDomainServices to create the functional codebase w nine specific test cases and using postgresql. Added security measures requirements. |

This FastAPI implementation follows the Domain 3 functional requirements and
REST endpoints in the provided `ProjectPortalDomainServices` document. It
stores its state in PostgreSQL as a JSONB document, initialized with sample
projects, scoped rubrics, and reviews when the database is first used.

Configure `DATABASE_URL` with a PostgreSQL connection string, then run the API
from this directory:

```sh
python -m pip install -r requirements.txt
umask 077
openssl genpkey -algorithm RSA -out "$HOME/.evaluation-auth-private.pem" \
  -pkeyopt rsa_keygen_bits:3072
export AUTH_JWT_PUBLIC_KEY="base64:$(openssl pkey -in "$HOME/.evaluation-auth-private.pem" \
  -pubout | base64 | tr -d '\n')"
export AUTH_JWT_ISSUER=https://your-auth.example
export AUTH_JWT_AUDIENCE=evaluation-gateway
export REVIEW_ENCRYPTION_KEY="$(openssl rand -base64 32)"
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
export DATABASE_URL="postgresql://eval_gateway:${POSTGRES_PASSWORD}@localhost:5432/eval_gateway"
uvicorn app.main:app --reload
```

The JWT issuer signs tokens with an RS256 or ES256 private key held outside this
service. This API verifies them with `AUTH_JWT_PUBLIC_KEY`, requires `exp`,
`iss`, `aud`, `sub`, and a single `roles` value (`faculty_instructor`,
`student_peer`, or `admin`). The role must match the provisioned local account;
permissions and review type are taken from the verified token role, never from
request-body fields. For example, issue a mock token with
`--sub faculty-501 --roles faculty_instructor`. The API checks `sub` against
the local user store. Never
commit private signing keys, public-key configuration, encryption keys, or a
`.env` file. Generate a 32-byte encryption key with
`openssl rand -base64 32`; keep it stable and backed up, since losing it makes
stored review feedback unreadable. The JWT public key may be PEM text or
base64-encoded PEM prefixed with `base64:`.

For PostgreSQL and the API in Docker, export `POSTGRES_PASSWORD` and the four
authentication/encryption settings above, then run `docker compose up --build`
from the repository root. Compose fails closed when any required setting is
missing. The app is available at `http://localhost:8000`.

The sample local user store contains `faculty-501`, `faculty-unused`,
`student-001`, `student-002`, `faculty-lab`, and `admin-001`; token `sub` values
must identify an enabled user and token roles must match that user's assigned
role. Associate real users with their courses, labs, and reviewable projects
in the local store before issuing tokens. Review submissions contain `scores`;
the API records `reviewer_role` from the caller's verified token.

Run the functional tests:

```sh
python -m pip install -r requirements.txt httpx pytest
python -m pytest -q
```

The API documentation is available at `/docs`. The seeded sample data is stored
in PostgreSQL and persists between process restarts. Each request locks and
updates the single JSONB state document to avoid lost updates; this keeps the
functional prototype simple but serializes requests. A production deployment
with higher throughput should move the data into normalized relational tables.
Peer-review identities are retained for ownership checks and exposed only to
the reviewer and admins; faculty readers see anonymous peer reviews. Students
receive aggregate summaries without per-review grade trends. Review feedback
is encrypted with AES-256-GCM at rest.
Rubric changes and deletion are rejected while any project is bound to that
rubric. API requests are limited to 64 KiB and 600 requests per minute per
client IP; authenticated requests are logged without tokens or review content.
