# FINAL TECHNICAL SECURITY ENGINEERING REPORT
**Title:** Empirical Security Evaluation of AI-Generated Microservices: Domain 3: The Peer Review & Evaluation Gateway
**Author:** Daisy Ramirez | **Tech Stack:** Python / FastAPI | **AI Agent:**  VS Code Copilot, Copilot Fusion

---

## 1. Executive Summary & AI Telemetry Disclosure
* Provide a brief overview of your assigned service domain, the AI tools utilized across Phases 1–4, and the overall security transformation achieved between your naive and hardened builds.
> Domain three's service focuses on builidng a service that focuses on facilitating a user's ability to write reviews for a written work, in addition 
to allowing faculty/admins to make rubrics for reviewing purposes. Between all phases, the same AI tool was used to mainly implement code and ocasionally 
provide some deeper explanation of terms or brainstorming purposes. VS Code Copilot was used, specifically Copilot Fusion which is the standard mode. Depending, on the 
scope or ask of the prompt, the AI would then complete the prompt with GBT-6 Luna. This was an automatic decision that 
it makes.   
Between the naive and secure phases, the naive version did not have any form of authentication or authorization. As such, a malicious invalid user could access the 
server. Additionally, a valid user A could delete or modify the review of another user B. After implementing the changed outlined in my security analysis, 
this was rectified, so now, in the secure version, users are authenticated before any actions are taken. Additionally, a user A would not be able to 
delete or modify a user B's review as they are not authorized to do so. Changes implemented to help achieve this was adding 
a decentralized authentication and authorization middleware layer, asymmetric key signature verification and deep row-level authorization for reviews, 
and using RS256 or ES256 verification for signature verifications.

* **Mandatory AI Contribution Summary:** State the overall percentage of AI-generated code vs. manual human security patches across the semester, 
and link your primary telemetry logs (`/.ai_logs/`).
> Across the entire project, over 95% of the code was produced by the AI agent. In terms of manual patches, it mainly dealt 
with minor errors detailed in the pipeline logs such as lint errors or some failed test/security check. 

---

## 2. Empirical Defect Density & Automated DAST Summary
### 2.1 Master Defect Density Comparison (SAST vs. DAST vs. Manual)
Complete the comparative telemetry matrix below using your Phase 2 (Naive) vs. Phase 3 (Secure) scan outputs:

| Metric / Testing Layer                                | Phase 2 (Naive Build) | Phase 3 (Secure Build) | Delta (% Reduction) |
| :---------------------------------------------------- | :-------------------: | :--------------------: | :-----------------: |
| **Total Lines of Code (LOC)**                         |          744          |          1316          |       176.88%       |
| **SAST True Positives (Semgrep CWEs)**                |           0           |           8            |         0%          |
| **Code Quality / Maintainability (SonarQube Smells)** |           0           |           0            |         0%          |
| **DAST Automated Alerts (OWASP ZAP High/Med)**        |         0 / 0         |         0 / 0          |         0%          |
| **Manually Verified Exploitable Flaws (PoCs)**        |           3           |           0            |                     |

### 2.2 Automated DAST Scan Triage (OWASP ZAP & Fuzzer Breakdown)
Summarize the raw findings exported into your `dast-scan-results/` directory by separating real runtime threats from scanner noise:

| DAST Alert Severity / Category                     | Phase 2 Count | Phase 3 Count | True Positives Confirmed | False Positives Filtered |
| :------------------------------------------------- | :-----------: | :-----------: | :----------------------: | :----------------------: |
| **High Risk** *(e.g., SQLi, Path Traversal)*       |       0       |       0       |            0             |            0             |
| **Medium Risk** *(e.g., Missing Security Headers)* |       0       |       0       |            0             |            0             |
| **Low / Informational**                            |      2/3      |      2/3      |            2             |            0             |

* **Confirmed True Positives:** Identify the exact runtime vulnerabilities OWASP ZAP and/or your API fuzzer successfully caught in the Phase 2 container and confirm if they dropped to zero in Phase 3.
> In the Phase 2 container there were two low risk level vulnerabilities found, one was a Cross-Origin-Resource-Policy Header Missing or Invalid and the other was X-Content-Type-Options Header Missing.
Both of these issues were also raised in Phase 3, although the instances it appeared at differed. In Phase 2, there were two instances of Cross-Origin-Resource-Policy Header Missing or Invalid 
while there was two in Phase 3. It is important to note that one of these, for both pases, is the /health check and the other is the /openapi.json call. As for X-Content-Type-Options Header Missing, in
 Phase 2, there were 3 instances and then 2 in Phase 3. Similarly to the previous issue, two of the instances are from the /health and /openai.json calls.

* **Filtered False Positives:** Explain which automated warnings were irrelevant to a headless REST API (e.g., ZAP flagging *"Absence of Anti-CSRF Tokens"* on stateless endpoints protected by Bearer JWTs).
> There were no identified false positives from either reports. That being said there were 3 Informational issues, one states a warning that some pathways were 
returning 400 type error which is necessary for invalid authentication/authorization or input validation purposes. There was another Informational issue detailing it 
would be useful to caching components if they to not contain sensitiv or user-specific data, however given the purpose of Domain three's service, this 
would not be advised. The final Informational warns of storable and cacheable content. The added authentication security should help with any potential issues on this 
part. 

---

## 3. Hybrid Penetration Testing & Root-Cause Analysis
### 3.1 Scanner-Guided vs. Threat-Model-Guided Exploitation
Summarize your manual Proof-of-Concept (PoC) exploits from `exploit-validation-log.md` across both testing tracks:
* **Track A — Scanner-Guided Exploits (1–2 PoCs):** 
Describe how you turned high-severity DAST alerts or fuzzer crashes into reproducible `cURL`/script exploits to prove actual runtime compromise.
> There were no high-secerity DAST alers, however, using previous issues identified in Phase 2, cURL exploits were built from there.
The first exploit explores what will happen if a student student-001 attempts to delete 
a review that faculty-501 wrote and submitted. The cURL was created by using the mock token issuer 
from Phase 3 for a student-001 to try deleting faculty-501's review. 

The second exploit explores input validation of when a student student-002 attempts to 
submit a review with w length of 1010 characters. The cURL was created using the mock token issuer 
from Phase 3 for a student-002 submitting a review. The general schema for a review is
```
"scores": [
    {
        "criterion_id": "criterion ID",
        "score": #,
        "feedback": "descriptive feedback"
    },
    {
        "criterion_id": "criterion ID",
        "score": #,
        "feedback": "descriptive feedback"
    }
]
```

The final exploit case explores what happens if a malicious user atempts 
to spoof as a user with an incorrect token. The cURL was created using a negative token from 
the mock token issuer from Phase 3 when trying to retrieve a user's review.

* **Track B — Threat-Model-Guided Exploits (2+ PoCs):** 
Describe how you manually exploited architectural blind spots that automated scanners missed—specifically 
**BOLA/IDOR cross-user access (`CWE-639`)**, **JWT signature/claim tampering (`CWE-347`)**, 
and **domain-specific business logic abuse** (e.g., negative balances, self-grading).
For phase two, it was much easier to take advantage of architectural blind spots that the scanners 
missed. For `CWE-639` there were no authorization checks for a valid user could access and delete 
another user's review. Anyone could also create, modify, or delete a rubric or generate report summaries. 
In phase three this was patched, there is likely still numerous complex ways to take advantage of server 
to circumvent this raised security.

Additionally, for `CWE-347` there was no signature checks at all so users and non-users could access anything 
on the server if they attempted to. For phase three, this was patched and there are various checks for 
signatures like the algorithms allowed and they are an appropriate length.

As for domain-specific business logic abuses, Phase two did have some checks put in place such as 
not allowing negative values for review scores or rubric criteria, at least one criteria per rubric, 
and at least one reviewed score for a review. What it failed to take into account was setting a max 
length for the feedback in a review and that a reviews scores are not above the max score, although it does set a minimum.
For phase three, there is a check that a score be within the range of 0-1000, but it doesn't 
necessarily check that the value is within 0- specific max score set in the rubric. 


### 3.2 Static vs. Dynamic Detection & Why the AI Agent Failed
* **SAST vs. DAST Blind Spots:** 
Compare what static scanners (Semgrep/SonarQube) caught early versus which vulnerabilities were *only* exposed during 
live container fuzzing and manual penetration testing.

> Both Semgrep and SonarQube resulted in 0 issues for Phase 2. For Phase 3, SonarQube indicated 0 issues and after the measured run 
it resulted in 8 errors that were related to SQL injection concerns. By the end of phase 3, these issues were patched so now 
it indicates 0 issues identified in Semgrep.

* **AI Root-Cause Analysis:**
From both phases, Phase 3 produced 8 Semgrep vulnerabilities that are all some gateway for possible SQL injections. 
Mainly it was concatenating dynamic string concatenation. I think the reason why this would have happened is because the AI 
focuses on the main purpose of the task. It does not necessarily care how it must achieve its task, it simply must achieve it. 
As such, it is our job to focus on how it should achieve the prompt, because we care. Given that, when I prompted the AI to 
incorporate a PostgreSQL database it focused one making it happen. Because I did not specify I wanted it implmented in a way to 
avoid possible SQL injection or to prevent concatenating a string with dynamic data, it did not do it. 
---

## 4. Cross-Service Remediation & Swap Evaluation
* Summarize your empirical findings from the Phase 3 **Closed-Loop Swap** (Track A vs. Track B). 
I found that the AI takes everything at face value. I did have to re-do Phase twice as the first iteration I did 
on my peers repository, Track A, I had not included my security or prompt file that had needed context. The AI agent 
did not ask me questions about what section 2.* was in my prompt file and generated the code I asked of it. It was not 
until much later did I realize this error. Even after re-starting and doing a new prompt where I specific to use my security file 
with a distinct name, it still used Track A's security file and only mentioned this as a last sentence in a list of changes it 
implemented. This is another finding I had, the AI agent thinks itself as an authority figure. Instead of explaining to me 
that the security file I provided focused on reviews and not discussions or to take the general idea of security implementations 
into consideration for Task A, it simply decided to go over my head and use the security file that dealt with discussions. 
Other than that, it was able to apply appropriate modifications to Track A and B's codebase.

* Evaluate how well your Secure-by-Design prompt architecture transferred from your own familiar codebase to your peer's 
unfamiliar service/domain, highlighting where prompts generalized cleanly and where human intervention remained mandatory.
As previously mentioned, there were issues with the AI agent taking direction from a specific course, however, it did 
produce appropriate code and implemented security checks without breaking the build. I was able to successfuly build 
the container for Track A, however, when I tried using the mock token issuer on it, I was unsuccessful. I am sure this is mainly an 
issue of me not being knowledgeable of Track A's tech stack. Given that, although the build did not break I am not 
confident in the results the AI produced, as I have had experience in my own repository where the AI agent made changes and it 
did build but did not work as expected. I think this is a key distinction for this phase, building something that works and 
building something that works _correctly_.

---

## 5. Architectural Recommendations for Autonomous DevSecOps
* Based on your semester-long data, provide **3 concrete engineering guardrails** organizations must enforce when integrating autonomous AI coding agents into production CI/CD pipelines.
* Effective prompt engineering guidelines (Company guidelines for security practices in excruitiating detail) -> if you write ineffective prompts you will get subpar responses
* Line by Line code reviews -> understand what is being generated and being able to explain it in laymen terms, if you don't have a baseline understanding of code you can't find errors. You don't know what you don't know
* Track prompts/ responses/ commands generated -> occasionally I had to go to a previous prompt to find a terminal command I needed 
