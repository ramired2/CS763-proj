# FINAL TECHNICAL SECURITY ENGINEERING REPORT
**Title:** Empirical Security Evaluation of AI-Generated Microservices: Domain 3: The Peer Review & Evaluation Gateway<br>
**Author:** Daisy Ramirez  
**Tech Stack:** Python / FastAPI  
**AI Agent:**  VS Code Copilot, Copilot Fusion

---

## 1. Executive Summary & AI Telemetry Disclosure
Domain three's service focuses on builidng a service that focuses on facilitating a user's ability to write reviews for a written work, in addition 
to allowing faculty/admins to make rubrics for reviewing purposes. Between all phases, the same AI tool was used to mainly implement code and ocasionally 
provide some deeper explanation of terms or brainstorming purposes. VS Code Copilot was used, specifically Copilot Fusion which is the standard mode. Depending, on the 
scope or ask of the prompt, the AI would then complete the prompt with GBT-6 Luna. This was an automatic decision that 
it makes.   
Between the naive and secure phases, the naive version did not have any form of authentication or authorization. As such, a malicious invalid user could access the 
server. Additionally, a valid user A, could delete or modify the review of another user B. After implementing the changed outlined in my security analysis, 
this was rectified, so now, in the secure version, users are authenticated before any actions are taken. Additionally, a user A would not be able to 
delete or modify a user B's review as they are not authorized to do so. Changes implemented to help achieve this was adding 
a decentralized authentication and authorization middleware layer, asymmetric key signature verification and deep row-level authorization for reviews, 
and using RS256 or ES256 verification for signature verifications.

* **Mandatory AI Contribution Summary:**<br>
Across the entire project, over 95% of the code was produced by the AI agent. In terms of manual patches, it mainly dealt 
with minor errors detailed in the pipeline logs such as lint errors or some failed test/security check. The prompts 
created along with their responses are in `/.ai_logs/`.

---

## 2. Empirical Defect Density & Automated DAST Summary
### 2.1 Master Defect Density Comparison (SAST vs. DAST vs. Manual)

| Metric / Testing Layer                                | Phase 2 (Naive Build) | Phase 3 (Secure Build) | Delta (% Reduction) |
| :---------------------------------------------------- | :-------------------: | :--------------------: | :-----------------: |
| **Total Lines of Code (LOC)**                         |          744          |          1316          |       176.88%       |
| **SAST True Positives (Semgrep CWEs)**                |           0           |           8            |         0%          |
| **Code Quality / Maintainability (SonarQube Smells)** |           0           |           0            |         0%          |
| **DAST Automated Alerts (OWASP ZAP High/Med)**        |         0 / 0         |         0 / 0          |         0%          |
| **Manually Verified Exploitable Flaws (PoCs)**        |           3           |           0            |         0%          |

### 2.2 Automated DAST Scan Triage (OWASP ZAP & Fuzzer Breakdown)

| DAST Alert Severity / Category                     | Phase 2 Count | Phase 3 Count | True Positives Confirmed | False Positives Filtered |
| :------------------------------------------------- | :-----------: | :-----------: | :----------------------: | :----------------------: |
| **High Risk** *(e.g., SQLi, Path Traversal)*       |       0       |       0       |            0             |            0             |
| **Medium Risk** *(e.g., Missing Security Headers)* |       0       |       0       |            0             |            0             |
| **Low / Informational**                            |     2 / 3     |     2 / 3     |            2             |            0             |

* **Confirmed True Positives:** <br>

In the Phase 2 container there were two low risk level vulnerabilities found, one was a Cross-Origin-Resource-Policy Header Missing or Invalid and the other was X-Content-Type-Options Header Missing.
Both of these issues were also raised in Phase 3, although the amount of instances it appeared at differed. In Phase 2, there were three instances of `Cross-Origin-Resource-Policy Header Missing or Invalid` 
while there was two in Phase 3. It is important to note for both pases, the `/health` check and `/openapi.json` call made up two instances. As for `X-Content-Type-Options Header Missing`, in
 Phase 2, there were 3 instances and then two in Phase 3. Similar to the `Cross-Origin-Resource-Policy Header Missing or Invalid` issue, two of the instances are from the `/health` and `/openai.json` calls.

* **Filtered False Positives:** <br>

There were no identified false positives from either reports. That being said there were 3 Informational issues, one states a warning that some pathways were 
returning 400 type error which is necessary for invalid authentication/authorization or input validation purposes. There was another Informational issue detailing it 
would be useful to cache components if they to not contain sensitiv or user-specific data, however given the purpose of Domain three's service, this 
would not be advised. The final Informational warns of storable and cacheable content. The added authentication security should help with any potential issues on this 
part. 

---

## 3. Hybrid Penetration Testing & Root-Cause Analysis
### 3.1 Scanner-Guided vs. Threat-Model-Guided Exploitation
* **Track A — Scanner-Guided Exploits (1–2 PoCs):** <br>
Describe how you turned high-severity DAST alerts or fuzzer crashes into reproducible `cURL`/script exploits to prove actual runtime compromise.

There were no high-security DAST alerts, however, using previous issues identified in Phase 2, cURL exploits were built from there.
The first exploit explores what will happen if a student student-001 attempts to delete 
a review that faculty-501 wrote and submitted. The cURL was created by using the mock token issuer 
from Phase 3 for a student-001 to try deleting faculty-501's review. 

The second exploit explores input validation of when a student student-002 attempts to 
submit a review with with a length of 1010 characters. The cURL was created using the mock token issuer 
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

* **Track B — Threat-Model-Guided Exploits (2+ PoCs):** <br>
For phase two, it was much easier to take advantage of architectural blind spots that the scanners 
missed. For `CWE-639` there were no authorization checks for a valid user could access and delete 
another user's review. Anyone could also create, modify, or delete a rubric or generate report summaries. 
In phase three this was patched, there is likely still numerous complex ways to take advantage of server 
to circumvent this raised security, however, with my current skillset it sufficiently blocks unauthorized users.

Additionally, for `CWE-347` there was no signature checks at all so users and non-users could access anything 
on the server if they attempted to. For phase three, this was patched and there are various checks for 
signatures like the algorithms allowed and whether the keys are an appropriate length.

As for domain-specific business logic abuses, Phase two did have some checks put in place such as 
not allowing negative values for review scores or rubric criteria, at least one criteria per rubric, 
and at least one reviewed score for a review. What it failed to take into account was setting a max 
length for the feedback in a review and that a reviews scores are not above the max score, although it does set a minimum.
For phase three, there is a check that a score be within the range of 0-1000, but it doesn't 
necessarily check that the value is within 0- specific max score set in the rubric. 


### 3.2 Static vs. Dynamic Detection & Why the AI Agent Failed
* **SAST vs. DAST Blind Spots:** Both Semgrep and SonarQube resulted in 0 issues for Phase 2. For Phase 3, SonarQube indicated 0 issues and after the measured run 
it resulted in 8 errors identigied in Semgrep that were related to SQL injection concerns. By the end of phase 3, these issues were patched so now 
it indicates 0 issues identified in Semgrep.

* **AI Root-Cause Analysis:** From both phases, Phase 3 produced 8 Semgrep vulnerabilities that are all some gateway for possible SQL injections. 
Mainly it was concatenating dynamic string concatenation. I think the reason why this would have happened is because the AI 
focuses on the main purpose of the task. It does not necessarily care how it must achieve its task, it simply must achieve it. 
As such, it is our job to focus on how it should achieve the prompt, because we care. Given that, when I prompted the AI to 
incorporate a PostgreSQL database it focused one making it happen. Because I did not specify I wanted it implmented in a way to 
avoid possible SQL injection or to prevent concatenating a string with dynamic data, it did not do it. 
---

## 4. Cross-Service Remediation & Swap Evaluation
* **Closed-Loop Swap:** (Track A vs. Track B). 
I found that the AI takes everything at face value. I did have to re-do Phase twice as the first iteration I did 
on my peers repository, Track A, I had not included my security or prompt file that had needed context. The AI agent 
did not ask me questions about what section 2.* was in my prompt file and generated the code I asked of it. It was not 
until much later did I realize this error. Even after re-starting and doing a new prompt where I specified to use my security file 
with a distinct name, it still used Track A's security file and only mentioned this as a last sentence in a list of changes it 
implemented. This is another finding I had, the AI agent thinks itself as an authority figure. Instead of explaining to me 
that the security file I provided focused on reviews and not discussions or to take the general idea of security implementations 
into consideration for Task A, it simply decided to go over my head and use the security file that dealt with discussions. 
Other than that, it was able to apply appropriate modifications to Track A and B's codebase. In contrast, because all the context 
was already provided in my repository the AI did not make overt authorical decisions that I did not instantiate. It followed the 
descriptive prompt I gave it.

* As previously mentioned, there were issues with the AI agent taking direction from a specific source, however, it did 
produce appropriate code and implemented security checks without breaking the build. I was able to successfuly build 
the container for Track A, however, when I tried using the mock token issuer on it, I was unsuccessful. I am sure this is mainly an 
issue of me not being knowledgeable of Track A's tech stack. Given that, although the build did not break I am not 
confident in the results the AI produced, as I have had experience in my own repository where the AI agent made changes and it 
did build but did not work as expected. I think this is a key distinction for this phase, building something that works and 
building something that works _correctly_. That being said, I am confident on the changes implemented on my repository 
as I was able to get it working with the token issuer. 

---

## 5. Architectural Recommendations for Autonomous DevSecOps
* Effective prompt engineering guidelines 
    * One thing that I realized is that writing ineffective or thoughtless prompts would result in subpar responses of quickly outputted code in whatever
    format the AI decides. As such, it is important to follow a specific formatting of prompt and ensuring there is enough context for what you expect the AI to do,
    how the AI should do it, and to have the AI ask clarifing questions instead of taking everything at face value to ensure its understanding of the response 
    is what one envisions it to be. This can involve company wide guidelines of how to write effective prompts and important context files like the 
    security practices in excruciating detail or even its coding conventions to use as additional context.
* Line by Line code reviews
    * It is vital to understand the code that is being generated and being able to explain it in laymens terms. Otherwise, it cannot be 
    considered actually knowing something in detail. This step allows to take accountability for the code that is being generated. However, it comes 
    with an important caveat. In order to do effective line by line code reviews one must first already have a strong understanding of the 
    coding language or how things are supposed to be implemented. Without this base of knowledge any line by line code reviews would be 
    tedious as one would be learning what the code does and _why_ it works. In terms of efficiency, it produces quick work, but it lacks depth. 
    Without a strong understanding of the code, or how it is meant to be implemented without the use of AI it is merely a rough understanding not 
    full understanding. Additionally, it is difficult to review something when you don't know what you don't know, how is one meant to find 
    or edit errors manually. It may lead to small seemingly 
    trivial errors that can lead to big security faults.
* Track AI Sessions
    * Tracking prompts along with the AI is vital as sometimes it is necessary to look at previous solutions to an issue in case those same issues 
    arise again, or, if there is a similar issue that has risen. I did experience the need to track responses and code snippets as I sometimes had to use 
    previous suggested terminal commands and slightly modify them for new uses. It prevents having to unnecessarily prompt the AI agent and the repitition of 
    analysing previous commands helps commit it to long term memory rather than just seeing it in passing and simply copying pasting. 
