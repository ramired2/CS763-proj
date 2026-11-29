# PHASE 3 SECURITY REMEDIATION & AI TELEMETRY LOG

* **Student Name :** Daisy Ramirez
* **Track A (Own Service):** Domain 3: The Peer Review & Evaluation Gateway | Python/FastAPI/PostgreSQL
* **Track B (Swapped Service):** Domain 4: The Research Blog
& Project
Discussion Board | (Java/Spring Boot)
* **AI Tools / Models Used (if changed from Phase 2):** Same as PA2
* **Pipeline Log File:** `../pipeline_log.txt`

---

* ### 1\. Defensive Architecture & Crypto Verification (How the Fixes Work)

*Briefly explain how your AI agent implemented your new security controls 
(asymmetric JWT signature verification, row-level BOLA checks, and input sanitization/database locks). 
Confirm how you manually verified that no hardcoded keys or weak algorithms were left behind.*

#### Asymmetric JWT signature verification
> In terms of asymmetric JWT signature verification, this is done in the definition 
authenticate (main.py Lines 241-328), specifically lines 255-305. First, it tries to get 
the public key and tries to validate the public_key. It if fails, then an authentication has not 
been confifured message is displayed. A similar message is displayed if there is a missing 
JWT issuer or JWT audience. From here it tries to get the verification key from the 
public key and checks if the verification key is an RSA public key and has a key size larger than 
2048 then 'RS256' is added to a list of acceptable algorithms. Similarly, if theverification key 
is an elliptic curve public key and an instance of SECP256R1, then 'ED256' is an acceptable 
algorithm. Once this is done, it then tries to decode the token with the allowed algorithms. 
If it results as an invalid tokenm then a 401 unauthorized message will be displayed.

#### Row-level BOLA checks
> As for row-level authorization checks, there are a couple of functions that help with this.
For rubrics, require_faculty_or_admin on line 338 helps check that the user attempting to make a request is 
an admin or faculty_instructor. If it is not, then a 403 error stating user must be a faculty 
instructor or admin is required. This is then used in require_rubric_scope_access (line 375),
 which is used to check the user attempting to access the rubric is an admin or faculty_instructor. 
 require_rubric_scope_access is then called in the /rubrics/{rurbic_id} for the methods 
 GET, PUT, and DELETE.  

For reviews, serialize_review (line 383) first removes any review reviewer_id and reviewer_sub from 
fields that could be returned from serialized. If the person attempting to access this is an 
admin or the person who made the review, reviewer_sub, their review is retrieved and the 
feedback is decrypted and sent with the scores. This is called in /projects/{project_id}/reviews with 
methods POST and GET, /projects/{project_id}/reviews/{review_id} for methods GET and PUT. 
There are additional checks to ensure that it is an authenticated user that is attempting 
to make these calls. When a user is trying to submit a review by calling /projects/{project_id}/reviews, 
it first authenticates the user is a faculty_instructor or student. 

Then stores the review making sure to encrypt the feedback that is later decrypted by serialize_review.
To update or delete a review, /projects/{project_id}/reviews/{review_id} has checks that ensure 
the reviewer_sub is the user attempting to update or delete the review. For reading /projects/{project_id}/reviews/{review_id},
if the user attempting to access it is not an admin, faculty instructor, or the reviewer_sub, there is a 404 error that the 
review was not found.
For a single summary review, project_summary in line 1063, ensures that sudent_peer IDs are not included and only 
faculty_instructors or admins are included. submit_review in 1088 then calls project_summary to make a report of reviews. 

#### Input sanitization/Database locks
> For load_database_state (line 607), the database gets locked when the database JSONB is being inserted 
into the database. As for input sanitation, pydantic has some build in sanitization methods already 
included. For classes, the model validator ensures that the class specifications are met. 
This applies to RubricCreate, RubricUpdate, and ReviewUpdate. Both RubricCreate and RubricUpdate 
set that criteria weights must be less than 1 and ReviewUpdate must not be empty. Additionally, 
class InputModel (line 84) configurates the model to exclude extra, strip whitespace, and do not 
allow negatice numbers (ref: https://pydantic.dev/docs/validation/latest/get-started/). 


Additionally, there are three middleware functinos to help add other security.
* RequestSizeLimitMiddleware is a class that checks content length does not exceed 413 

* AuthenticationMiddleware is a class that calls authenticate (line 241) to ensure the user 
making a call is a student_peer, admin, or faculty_instructor. Otherwise, it sends an error message.

* postgres_state_middleware checks that requests start with the API prefix and if the length of 
the rate_limit_buckets exceed 10_000 and the APIs request client is unknown, then 
an error message woth status 429 describing exceeded reuqest rate limit is displayed. 
Additionally, if the length of the bucket which contains the rate limit buckets of the client ip, 
exceeds the rate limit request in seconds of 60 seconds. postgres_state_middleware further has checks 
to make sure that database is configured.    

#### Manual Verification
For assymetric signature verification, I looked at the algorithms that are accepted and other lines that 
had anything hardcoded for the keys. I additionally used the search function for specific algorithms that 
are not accepted. For row-level checks, I went through the code manually looking for different permissions and comparing that 
with the row-level requirements from the document. As for input sanization/database locks, I looked at where 
the locks at the beginning of main.py are used and for input sanitization I first went through the classes that are used 
and looked at what imports they used. The common denominator was InputModel which uses BaseModel which uses pydantic. 
From here I did research of what pydantic includes (https://pydantic.dev/docs/validation/latest/get-started/) and what the purpose is of the specific imports from it. 
I found that Field helps set restrictions with the content of variables, ConfigDict helps forbid whitespace and extra content, 
and model_validator ensures the restrictions are checked and follow what was set such as weights summing to 1 for criteria weights.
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