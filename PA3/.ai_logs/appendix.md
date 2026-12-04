# AI Prompt Appendix — Security Implementation Session

This appendix records the user prompts and assistant explanations from this
session, with representative commands and code snippets. Generated credentials,
private keys, and bearer tokens are intentionally not included.

================================================================================

AI DELIVERABLE METADATA BLOCK

================================================================================

Conceptual AI Contribution to this document: 99%
Summary of design-aid prompts: Take all the prompts I asked and put the explanations/code spinets in appendix.md.
My modifications: On my peers repository I had the AI export the prompts I had and simply copy/pasted it here.

# Numbered Session Prompts and Responses

This transcript records the user prompts and assistant responses available in the session context. Code changes from the last Dockerfile attempt are included as historical snippets; those changes were subsequently undone by the user, and the current Dockerfile and Compose file were left unchanged.

## 1. Security implementation request

### Prompt

> Use security-analysis-daisy.md to implement security focused code to functional-codebase. Ensure, there is input validation on all write endpoints. You must also implement a decentralized, local authentication and authorization middleware layer using modern JSON web token cryptographic APIs. You must enforce asymmetric key signature verification and deep row-level authorization on the primary resource. Additionally, ensure there is application-layer encryption of the sensitive field and keys from environment variables are never committed. Moreover, remedy each of the CWEs in section 2.1 and implement mitigations for each threat in 2.2.
>
> For JSON web token cryptographic APIs:
> - use RS256 or ES256 verification for any signature verifications with algorithm allowlist (reject `none` and HS256)
> - ensure there are `exp`, `iss`, and `aud` claim validations

### Response

The security changes were implemented in `functional-codebase`. The session summary records stateless RS256 JWT verification, claim validation, validated writes, ownership and role checks, hidden-content filtering, and encryption for moderation notes. The analysis-document mismatch was noted: `security-analysis-daisy.md` did not match the discussion-board application, and `security-analysis.md` was used alongside the explicit requirements.

## 2. Authorization, encryption, and verification requirements

### Prompt

> Verify that the docker compose still buils and that PA2 integration tests are updated for authentication. Moreover, verify that the primary source Root post (`/api/v1/discussions/posts/{post_id}`) and its comments has the following role-level authorization
>
> Row-level authorization:
> Any authenticated caller may create posts and comments and read active content.
> Only the author (`author_sub`) or admin may update or delete a post or comment.
> Only `faculty_instructor` or admin may create an Academic Announcement post or change moderation status (`active`, `reported`, `hidden_by_moderator`), as the spec gives flagging to faculty roles.
> Content with status `hidden_by_moderator` is returned only to its author, `faculty_instructor`, and admin, including in timelines, searches, and the comment manifest download.
> Designated sensitive field: Moderation note (the reason a moderator records when flagging or hiding a post or comment).
> Why: A moderation note is a faculty judgment about a student's conduct and should be readable only by moderators.
> Notes: If your PA2 data model has no field for this, add a moderation note (and the moderator's sub) to the status change on posts and comments. Post and comment bodies, titles, tags, and author handles stay unencrypted, because the spec requires keyword and author search over them.

### Response

Verification passed: Maven tests completed with 11 tests (9 API integration tests and 2 rate-limit tests), and `docker compose config && docker compose build` succeeded. The implementation and tests cover bearer authentication, author/admin edit-delete permissions, faculty/admin moderation and announcements, hidden-content filtering, encrypted moderation notes, and plaintext searchable discussion content. Runtime configuration was documented in `functional-codebase/spec.md`.

## Prompt 1 — Implement security requirements

**Prompt**

> Use security-analysis.md to implement security focused code to functional-codebase. Ensure, there is input validation on all write endpoints. You must also implement a decentralized, local authentication and authorization middleware layer using modern JSON web token cryptographic APIs. You must enforce asymmetric key signature verification and deep row-level authorization on the primary resource. Additionally, ensure there is application-layer encryption of the sensitive field and keys from environment variables are never committed. Moreover, remedy each of the CWEs in section 2.1 and implement mitigations for each threat in 2.2.
>
> For JSON web token cryptographic APIs:
> - use RS256 or ES256 verification for any signature verifications with algorithm allowlist (reject `none` and HS256)
> - ensure there are `exp`, `iss`, and `aud` claim validations

**Assistant response / work summary**

Inspected the security analysis, triage report, API, tests, and deployment files.
Implemented asymmetric JWT verification, required JWT claims, local-user and
role checks, row-level authorization, feedback encryption, request/input
validation, rate and body-size limits, and audit logging. Added focused security
tests and documented the required environment variables.

The implementation was verified with the functional test suite and Ruff. Later
authorization requirements in Prompt 4 refined the initial role behavior; see
that entry for the final policy and additional test results.

**Representative configuration**

```sh
export AUTH_JWT_ISSUER=https://your-auth.example
export AUTH_JWT_AUDIENCE=evaluation-gateway
export REVIEW_ENCRYPTION_KEY="$(openssl rand -base64 32)"
```

The API reads the verification key from `AUTH_JWT_PUBLIC_KEY`. Private signing
keys and encryption keys remain outside source control.

## Prompt 2 — Verify Compose and PA2 integration tests

**Prompt**

> Verify that the docker compose still buils and that PA2 integration tests are updated for authentication.

**Assistant response**

Located the PA2-derived integration suite at
[`functional-codebase/tests/test_api.py`](../functional-codebase/tests/test_api.py).
Added signed test tokens to authenticated requests, validated the Compose
configuration, and built the app image successfully. The suite passed at that
stage.

**Verification commands**

```sh
python -m pytest -q
docker compose config --quiet
docker compose build app
```

## Prompt 3 — Test an endpoint using the mock token issuer

**Prompt**

> I want to test the authentication for [http://localhost:8000/api/v1/evaluations/projects/project-101/reviews/review-101](http://localhost:8000/api/v1/evaluations/projects/project-101/reviews/review-101) but am getting a "authentication required" message. I am using code from a separate folder cs763-mock-token-issuer in cs763_PA3

**Assistant response / explanation**

Explained that opening a protected URL directly in a browser does not attach
the required `Authorization: Bearer ...` header. Inspected the local mock
issuer’s default issuer/audience and the API’s local user mapping, then tested
the endpoint with a freshly issued token. The request succeeded with HTTP 200.
The token subject must match an enabled local user; the roles claim must also
match that user's provisioned role.

**Example request**

Run this from the mock issuer directory. It keeps the token in a shell variable
instead of printing it:

```sh
TOKEN="$(python mock_issuer.py issue --sub faculty-501 \
  --iss http://localhost:9000 --aud cs763-api \
  --roles faculty_instructor)"
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/evaluations/projects/project-101/reviews/review-101
```

## Prompt 4 — Verify Compose, integration tests, and detailed role authorization

**Prompt**

> Verify that the docker compose still buils and that PA2 integration tests are updated for authentication. Moreover, verify that the primary source review (`/api/v1/evaluations/projects/{project_id}/reviews/{review_id}`) has the following role-level authorization:
>
> - A `faculty_instructor` or `student_peer` may submit reviews. The review's type (faculty evaluation or peer review) comes from the caller's token role, not from the request body.
> - A reviewer may read, update, or delete only their own reviews (`reviewer_sub`).
> - A `faculty_instructor` of the project's course or lab may read all reviews for that project and the reports for their courses and labs.
> - A `student_peer` may not read other reviewers' raw reviews. Students see only the aggregated project summary, and peer reviews stay anonymous: never return `reviewer_sub` for a `student_peer` review to anyone except the reviewer and admin.
> - Only `faculty_instructor` or `admin` may create, update, or delete rubrics.

**Assistant response / work summary**

Updated the API and PA2-derived integration tests to enforce the listed
authorization rules. The verified token must contain a supported single role
that matches the local account. Review submissions no longer accept a
caller-selected role in the body; stored review type and owner are derived from
the authenticated user. Reviewer ownership uses `reviewer_sub`.

Faculty access is checked against the project's course or lab. Students can
read aggregate summaries and their own raw reviews only. Faculty responses
anonymize student reviewers, while the review owner and admins may see
`reviewer_sub`. Faculty and admins can manage rubrics; students cannot.

Compose configuration validation and app image build succeeded. The expanded
API suite passed **20 tests**, and Ruff checks passed.

**Representative request-body shape for review submission**

```json
{
  "scores": [
    {
      "criterion_id": "criterion-analysis",
      "score": 3,
      "feedback": "Clear and concise feedback."
    }
  ]
}
```

The request intentionally does not include `reviewer_role`; the API assigns
the role from the verified token.

**Representative test assertions**

```python
assert response.json()["reviewer_role"] == "student_peer"
assert response.json()["reviewer_sub"] == "student-001"

assert student_summary.status_code == 200
assert student_other_review.status_code == 404
assert "reviewer_sub" not in faculty_peer_review.json()
```

## Prompt 5 — Fix SQL injection concerns in `load_database_state`

**Prompt**

> There are possible SQL injections like
> - concatenation with a non-literal variable

> There are possible SQL injections in `load_database_state` like
> - SQL string concatenation
> - possible formatted SQL query
>
> Fix `load_database_state` so there is no possible SQL injection attacks

**Assistant response / work summary**

Inspected all SQL construction in
[`functional-codebase/app/main.py`](../functional-codebase/app/main.py),
especially `load_database_state` and `finish_database_request`. The first pass
used Psycopg SQL identifier composition for `STATE_TABLE`; although identifiers
were safely quoted, the review identified that the remaining concern could be
eliminated more completely.

The final implementation uses static SQL text for the fixed table name and
passes state IDs and JSON payloads as parameters. It does not concatenate a
variable into a query string or dynamically format a table identifier.

**Representative static SQL and bound parameters**

```python
connection.execute(
    """
    CREATE TABLE IF NOT EXISTS evaluation_gateway_state (
        state_id SMALLINT PRIMARY KEY CHECK (state_id = 1),
        payload JSONB NOT NULL
    )
    """
)

connection.execute(
    """
    INSERT INTO evaluation_gateway_state (state_id, payload)
    VALUES (%s, %s)
    ON CONFLICT (state_id) DO NOTHING
    """,
    (1, Jsonb(create_store())),
)

row = connection.execute(
    "SELECT payload FROM evaluation_gateway_state "
    "WHERE state_id = %s FOR UPDATE",
    (1,),
).fetchone()
```

The persistence query follows the same parameter-binding pattern:

```python
connection.execute(
    "UPDATE evaluation_gateway_state "
    "SET payload = %s WHERE state_id = %s",
    (Jsonb(store), 1),
)
```

## Prompt 6 — Remove remaining dynamic SQL and raw-query concatenation

**Prompt**

> There are still inputs being concatenated with raw SQL query which can result in SQLInjection and string concatenation with a non-literal variable. Fix these issues.

**Assistant response / work summary**

Removed the remaining dynamic table-name implementation and
Psycopg `sql.Identifier`/`sql.SQL` composition from the database-state code.
All SQL statements in `load_database_state` and `finish_database_request`
now contain only literal table and column names. Runtime values are supplied as
Psycopg placeholders and bound parameters.

This also prevents an attacker-controlled value or a mutable `STATE_TABLE`
setting from becoming part of executable SQL. The API and SQL regression tests
were rerun; 21 tests passed and Ruff checks passed.

**Representative regression test**

```python
def test_database_state_queries_use_static_sql_and_bound_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    malicious_value = "value'); DROP TABLE users; --"
    payload = {"users": {}, "reviews": {}, "untrusted": malicious_value}
    monkeypatch.setattr("app.main.create_store", lambda: payload)

    assert all(isinstance(query, str) for query, _ in connection.executed)
    assert all(
        malicious_value not in query
        for query, _ in connection.executed
        if isinstance(query, str)
    )
    assert (
        "CREATE TABLE IF NOT EXISTS evaluation_gateway_state"
        in connection.executed[0][0]
    )
    assert "INSERT INTO evaluation_gateway_state" in connection.executed[2][0]
    assert "SELECT payload FROM evaluation_gateway_state" in connection.executed[3][0]
    assert insert_params[0] == 1
    assert insert_params[1].obj == payload
    assert select_params == (1,)
```
