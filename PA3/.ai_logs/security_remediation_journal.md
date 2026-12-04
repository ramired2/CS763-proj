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

#### Asymmetric JWT signature verification
> In terms of asymmetric JWT signature verification, this is done in the definition 
authenticate (main.py Lines 241-328), specifically lines 255-305. First, it tries to get 
the public key and tries to validate the public_key. It if fails, then an authentication has not 
been confifured message is displayed. A similar message is displayed if there is a missing 
JWT issuer or JWT audience. From here it tries to get the verification key from the 
public key and checks if the verification key is an RSA public key and has a key size larger than 
2048. If it is, then 'RS256' is added to a list of acceptable algorithms. Similarly, if the verification key 
is an elliptic curve public key and an instance of SECP256R1, then the 'ED256' is an acceptable 
algorithm. Once this is done, it then tries to decode the token with the allowed algorithms. 
If it results as an invalid token then a 401 unauthorized message will be displayed.

#### Row-level BOLA checks
> As for row-level authorization checks, there are a couple of functions that help with this.
For rubrics, ```require_faculty_or_admin``` (line 338) helps check that the user attempting to make a request is 
an ```admin``` or ```faculty_instructor```. If it is not, then a ```403 error``` stating that a user must be a faculty 
instructor or admin is required. This is then used in ```require_rubric_scope_access``` (line 375),
 which is used to check the user attempting to access the rubric is an ```admin``` or ```faculty_instructor```. 
 ```require_rubric_scope_access``` is then called in ```/rubrics/{rurbic_id}``` (Lines 1015, 1023, 1043) for the methods 
 GET, PUT, and DELETE.  

For reviews, ```serialize_review``` (line 383) first removes any reviews ```reviewer_id``` and ```reviewer_sub``` from 
fields that could be returned from serialized. If the person attempting to access this is an 
admin or the person who made the review, ```reviewer_sub```, their review is retrieved and the 
feedback is decrypted and sent with the scores. This is called in ```/projects/{project_id}/reviews``` (Lines 1084, 1122, ) with 
methods POST and GET and ```/projects/{project_id}/reviews/{review_id}``` (Lines 1160, 1183) for methods GET and PUT. 
There are additional checks to ensure that it is an authenticated user that is attempting 
to make these calls. When a user is trying to submit a review by calling ```/projects/{project_id}/reviews``` (Line 1088), 
it first authenticates the user is a ```faculty_instructor``` or ```student``` before attempting anything. 
The review is then stored where the feedback is encrypted and is later decrypted by ```serialize_review```.
To update or delete a review, ```/projects/{project_id}/reviews/{review_id}``` (Lines 1186, 1219) has checks that ensure 
the ```reviewer_sub``` is the user attempting to update or delete the review. For reading ```/projects/{project_id}/reviews/{review_id}```,
if the user attempting to access it is not an ``admin``, ```faculty instructor```, or the ```reviewer_sub```, there is a 404 error that the 
review was not found.
For a single summary review, ``project_summary`` (line 1063), ensures that ```sudent_peer``` IDs are not included and only 
```faculty_instructors``` or ```admins``` are included. ```submit_review``` (line 1088) then calls project_summary to make a report of reviews 
only after checking the authenticity of a user with ```require_faculty_or_admin``` (Line 338). 

#### Input sanitization/Database locks
> For ```load_database_state``` (line 607), the database gets locked when the database JSONB is being inserted 
into the database. As for input sanitation, pydantic has some build in sanitization methods already 
included. For classes, the model validator ensures that the class specifications are met. 
This applies to ```RubricCreate``` (Line 109), ```RubricUpdate``` (Line 124), and ```ReviewUpdate``` (Line 154). Both ```RubricCreate``` and ```RubricUpdate``` 
set that criteria weights must be less than 1 and ```ReviewUpdate``` must not be empty. Additionally, 
class ```InputModel``` (line 84) configurates the model to exclude extra, strip whitespace, and do not 
allow negatice numbers (ref: https://pydantic.dev/docs/validation/latest/get-started/). This ```InputModel``` is used for all classes
```Criterion```, ```RubricCreate```, ```RubricUpdate```, ```ScoreInput```, ```ReviewCreate```, and ```ReviewUpdate```.


Additionally, there are three middleware functinos to help add other security.
* ```RequestSizeLimitMiddleware``` (Line 400) is a class that checks content length does not exceed 413. If the content of a request 
exceeds this amount, then there is an error message ```413 Content Too Large``` that is sent. It also ensures that 
requests sent are http.

* ```AuthenticationMiddleware``` (Line 459) is a class that calls ```authenticate``` (line 241) to ensure the user 
making a call is a ```student_peer```, ```admin```, or ```faculty_instructor```, all of which are valid users for the server. Otherwise, it sends an error message.

* ```postgres_state_middleware``` (Line 660) checks that requests start with the API prefix, are http, and if the length of 
the rate_limit_buckets exceed 10_000 and the APIs request client is unknown, then 
an error message with status ```429 Too Many Requests``` is sent back as a response. 
A same status code is sent if the length of the bucket which contains the rate limit buckets of the client ip, 
exceeds the rate limit request in seconds of 60 seconds. ```postgres_state_middleware``` further has checks 
to make sure that database is configured correctly.    

#### Manual Verification
For assymetric signature verification, I looked at the algorithms that are accepted and uset ctrl-f to search other lines that 
had anything hardcoded for the keys. For row-level checks, I went through the code manually looking for different permissions and comparing that 
with the row-level requirements from the document. As for input sanization/database locks, I looked at where 
the locks at the beginning of main.py are used and for input sanitization I first went through the classes that are used 
and looked at what imports they used. The common denominator was InputModel which uses BaseModel which uses pydantic. 
From here I did research of what pydantic includes (https://pydantic.dev/docs/validation/latest/get-started/) and what the purpose is of the specific imports from it. 
I found that Field helps set restrictions with the content of variables, ConfigDict helps forbid whitespace and extra content, 
and model_validator ensures the restrictions are checked and follow what was set such as weights summing to 1 for criteria weights.
---

### 2\. Manual Security Verification & Negative Testing Log

*\*Log the manual exploit re-tests (e.g., forged JWTs, cross-user BOLA attempts) and SAST re-scans you ran by hand to prove your Phase 2 CWEs are closed.\**

> Doing the manual verifications, I was initially surprised at how many issues were introduced to my repository after making the security changes.
Going from 0 to 8 findings was a big leap. I was also surpised after doing a semgrep scan on Chloe's repository as it did not have 
any new findings. I did have to re-do the measured run, and even on my second attempt it produced 0 new findings. 
I did manual cURL requests to see if the server was running correctly and checking if the authentications were working.
I did have to modify the cURL requests from what was suggested in the mock token issuer given with the help of the AI agent. 
From here I was then able to get a success message using the correct user to access their specific review. I also did manual 
reviews of the tests for my repository and it passed att 21 tests. Due to the fact many issues were found after making changes to my 
repository, I did have AI modify the project to get rid of the possible SQL injection risks. Due to this, I ran a new semgrep scan 
and found the AI agent was able to reduce the issues from 8 to 5. After another interatin of trying to fix these issues with the AI 
agent, I was finally down to 0 findings (0 Blocking). From here I did more vigorous checks for checking the authorization and 
authentication of users to make sure valid users were doing actions they had permission to. Additionally, there was a check to 
ensure that the server was correctly handling data sanitization. 

---

| Date             | Target Endpoint / CWE                                                         | Negative Test / Re-Scan Method                                                                                                              | Verified Outcome                                                       |
| :--------------- | :---------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------ | :--------------------------------------------------------------------- |
| *\[2026-11-27\]* | Semgrep (peer)                                                                | Semgrep                                                                                                                                     | 0 findings (0 Blocking)                                                |
| *\[2026-11-27\]* | Semgrep (own)                                                                 | Semgrep scan                                                                                                                                | 8 findings (8 Blocking)                                                |
| *\[2026-11-27\]* | *`GET /api/v1/discussions/posts`*                                             | Manual Semgrep scan                                                                                                                         | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/discussions/posts/1`*                                           | Manual cURL request to get specific post using mock-token issuer                                                                            | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/evaluations/projects/project-101/reviews/review-101`* / CWE-306 | Manual cURL request for faculty to get a specific review from a project using mock-token issuer                                             | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /api/v1/evaluations/projects/project-101/reviews/review-101`* / CWE-306 | Manual cURL request for faculty to get a specific review from a project using a modified cURL (AI modified the cURL) from mock-token issuer | Sucess: was able to get the review and its information                 |
| *\[2026-11-27\]* | *`GET http://127.0.0.1:18080/`*                                               | Manual cURL request to check the app was running                                                                                            | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-27\]* | *`GET /health`*                                                               | Manual cURL request to check the app was running                                                                                            | Sucess: was able to get an OK message                                  |
| *\[2026-11-28\]* | Test (own)                                                                    | Manually check the project passes all tests                                                                                                 | All tests pass                                                         |
| *\[2026-11-28\]* | peer project                                                                  | Manual Semgrep scan                                                                                                                         | 5 findings (5 Blocking)                                                |
| *\[2026-11-28\]* | peer project                                                                  | Manual Semgrep scan                                                                                                                         | 0 findings (0 Blocking)                                                |
| *\[2026-11-28\]* | Dockerfile                                                                    | Manual check image builds for project                                                                                                       | Success: was able to build the image                                   |
| *\[2026-11-28\]* | *`GET /api/v1/evaluations/reports`*                                           | Manual cURL request for a student to generate a report                                                                                      | Blocked (`401 Unauthorized`)                                           |
| *\[2026-11-28\]* | *`GET /api/v1/evaluations/projects/project-101/reviews/review-101`* / CWE-306 | Manual cURL request for student to get a specific review from a project using a modified cURL (AI modified the cURL) from mock-token issuer | Blocked (`403 Not Found`) (student has a review with the same project) |
| *\[2026-11-28\]* | *`POST /api/v1/evaluations/projects/project-101/reviews`* / CWE-862           | ManualcURL request for a student to submit a review                                                                                         | Success (`200 OK`)                                                     |
| *\[2026-11-28\]* | *`POST /api/v1/evaluations/projects/project-101/reviews`* / CWE-20            | ManualcURL request for a student to submit a review with a score above the max score possible                                               | Blocked (`422 Unprocessable Entity`)                                   |
| *\[2026-11-28\]* | *`DELETE /api/v1/evaluations/projects/project-101/reviews`* / CWE-306         | ManualcURL request for a student trying to delete someone else's review                                                                     | Blocked (`403 Forbidden`)                                              |
|                  |                                                                               |                                                                                                                                             |                                                                        |

&nbsp;
