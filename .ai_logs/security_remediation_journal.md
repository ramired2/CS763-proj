# PHASE 3 SECURITY REMEDIATION & AI TELEMETRY LOG

* **Student Name :** Daisy Ramirez
* **Track A (Own Service):** Domain 3: The Peer Review & Evaluation Gateway | Python/FastAPI/PostgreSQL
* **Track B (Swapped Service):** Domain 4: The Research Blog
& Project
Discussion Board | (Java/Spring Boot)
* **AI Tools / Models Used (if changed from Phase 2):** Same as PA2
* **Telemetry Log Files / Links:** `/.ai_logs/phase3_trackA.[json/md]` \| `/.ai_logs/phase3_trackB.[json/md]`

---

* ### 1\. Defensive Architecture & Crypto Verification (How the Fixes Work)

*Briefly explain how your AI agent implemented your new security controls (asymmetric JWT signature verification, row-level BOLA checks, and input sanitization/database locks). Confirm how you manually verified that no hardcoded keys or weak algorithms were left behind.*

> **\[STUDENT EXPLANATION HERE\]**

---

### 2\. Manual Security Verification & Negative Testing Log

*\*Log the manual exploit re-tests (e.g., forged JWTs, cross-user BOLA attempts) and SAST re-scans you ran by hand to prove your Phase 2 CWEs are closed.\**

> **\[STUDENT REFLECTION HERE\]**

---

| Date             | Target Endpoint / CWE                                               | Negative Test / Re-Scan Method                                                                                                              | Verified Outcome                                                       |
| :--------------- | :------------------------------------------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------ | :--------------------------------------------------------------------- |
| *\[2026-11-28\]* | *`PUT /projects/{id}` (CWE-639)*                                    | *Sent User A's JWT to edit User B's project.*                                                                                               | *Blocked (`403 Forbidden`)*                                            |
| *\[2026-11-28\]* | *`JWT Middleware` (CWE-347)*                                        | *Sent forged `alg: none` JWT token.*                                                                                                        | *Blocked (`401 Unauthorized`)*                                         |
| *\[2026-11-29\]* | *`Semgrep & SonarQube`*                                             | *Ran full CI/CD pipeline on secure code.*                                                                                                   | *0 High/Critical CWEs remaining*                                       |
| *\[2026-11-27\]* | Semgrep (peer)                                                      | Semgrep                                                                                                                                     | 0 findings (0 Blocking)                                                |
| *\[2026-11-27\]* | Semgrep (own)                                                       | Semgrep scan                                                                                                                                | 8 findings (8 Blocking)                                                |
| *\[2026-11-27\]* | *`GET /api/v1/discussions/posts`*                                   | Manual Semgrep scan                                                                                                                         | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/discussions/posts/1`*                                 | Manual cURL request to get specific post using mock-token issuer                                                                            | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/evaluations/projects/project-101/reviews/review-101`* | Manual cURL request for faculty to get a specific review from a project using mock-token issuer                                             | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/evaluations/projects/project-101/reviews/review-101`* | Manual cURL request for faculty to get a specific review from a project using a modified cURL (AI modified the cURL) from mock-token issuer | Sucess: was able to get the review and its information                 |
| *\[2026-11-27\]* | *`GET http://127.0.0.1:18080/`*                                     | Manual cURL request to check the app was running                                                                                            | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /health`*                                                     | Manual cURL request to check the app was running                                                                                            | Sucess: was able to get an OK message                                  |
| *\[2026-11-28\]* | Test (own)                                                          | Manually check the project passes all tests                                                                                                 | All tests pass                                                         |
| *\[2026-11-28\]* | peer project                                                        | Manual Semgrep scan                                                                                                                         | 0 findings (0 Blocking)                                                |
| *\[2026-11-28\]* | Dockerfile                                                          | Manual check image builds for project                                                                                                       | Success: was able to build the image                                   |
| *\[2026-11-28\]* | *`GET /api/v1/evaluations/reports`*                                 | Manual cURL request for a student to generate a report                                                                                      | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/evaluations/projects/project-101/reviews/review-101`* | Manual cURL request for student to get a specific review from a project using a modified cURL (AI modified the cURL) from mock-token issuer | Blocked (`403 Not Found`) (student has a review with the same project) |
|                  |                                                                     |                                                                                                                                             |                                                                        |

&nbsp;