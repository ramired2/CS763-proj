# PA3 CROSS-SERVICE REMEDIATION ANALYSIS (cross_service_remediation_analysis.md)

Student Name: Daisy Ramirez
Assigned Domain Module: Domain 3: Peer Review & Evaluation Gateway
Core Technology Stack: Python / FastAPI / PostgreSQL

Keep it concise. Use one results table per repository, then the analysis and limitations note.

================================================================================

AI DELIVERABLE METADATA BLOCK

================================================================================

Conceptual AI Contribution to this document: 0%
Summary of design-aid prompts: AI was not used for this document

================================================================================

SECTION 1: REPOSITORIES

================================================================================

| Field                                    | Own repository                                                                   | Peer repository                                                                                                    |
| ---------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Repository URL (peer: your fork or copy) | [https://github.com/ramired2/CS763-proj](https://github.com/ramired2/CS763-proj) | [https://github.com/ramired2/cs763-wildman-final-project](https://github.com/ramired2/cs763-wildman-final-project) |
| Peer name (owner of original repo)       | n/a                                                                              | Chloe Wildman                                                                                                      |
| Domain module                            | Domain 3: The Peer Review & Evaluation Gateway                                   | Domain 4: The Research Blog & Project Discussion Board                                                             |
| Stack                                    | Python/FastAPI/PostgreSQL                                                        | Java/Spring Boot                                                                                                   |
| Starting tag                             | v2.0.0                                                                           | project-2-release                                                                                                  |
| pa3-measured tag                         | pa3-measured                                                                     | pa3-measured                                                                                                       |
| Iterations used (max 2)                  | 1                                                                                | 1                                                                                                                  |
| Builds in Docker at pa3-measured         | Yes                                                                              | Yes                                                                                                                |
| Scan tool(s) used                        | Semgrep                                                                          | Semgrep                                                                                                            |

================================================================================

SECTION 2: RESULTS TABLE, OWN REPOSITORY

================================================================================

List every CWE from your sast-triage-report.md and your 3 STRIDE threats. Add rows as needed.

| CWE or threat                                         | Resolved in                                | New issues introduced        | Fix tag                          |
| ----------------------------------------------------- | ------------------------------------------ | ---------------------------- | -------------------------------- |
| CWE-306: Missing Authentication for Critical Function | Iteration 1                                | none                         | n/a                              |
| CWE-862: 	Missing Authorization                       | Iteration 1                                | none                         | n/a                              |
| CWE-20: Improper Input Validation                     | Iteration 1                                | CWE-89: SQL Injection        | later tag (pa3-fixed)            |
| T1: Confidentiality, student_peer                     | Iteration 1                                | n/a                          | n/a                              |
| T2: Tampering, web server                             | Iteration 1                                | n/a                          | n/a                              |
| T3: Spoofing, web client                              | Iteration 1                                | n/a                          | n/a                              |

================================================================================

SECTION 3: RESULTS TABLE, PEER REPOSITORY

================================================================================
Semgrep identified 0 Findings (0 Blocked).
![screenshot of semgrep results for chloe's project w my specifications](./pa3_supporting/chloe_semgrep.png)

================================================================================

SECTION 4: COMPARATIVE ANALYSIS

================================================================================

4.1 Effectiveness: Own vs. Peer

Compare resolution rates and the kinds of issues that were or were not resolved in each repository. Explain the differences.

> In Chloe's repository, there were no initial issues and after running the changes from my prompt in 3.1 from ```prompt-architecture.md```
there continued to be no errors. In contrast, in my repository, I started off with zero issues and after my prompt I had eight 
issues identified by semgrep. It did solve the initial CWE issues and STRIDE concerns, however, there were new issues.
These eight issues all were some form of SQL injection that could happen. 
In terms of the resolution rates, these cannot be calculated as there were no pre-existing issues found by semgrep
before the changes from the prompt. We would have a situation of a divsior being 0.  
Equation for resolution rate: (pre-existing issues fixed / pre-existing issues) * 100  
Chloe's resolution rate: (0/0) * 100  
My resolution rate: (0/0) * 100  

4.2 Agent Behavior

How did the agent behave in an unfamiliar service and stack? (e.g., ignored constraints, broke the build, hallucinated framework APIs, introduced new weaknesses)

> The agent behaved normally for the most part in an unfamiliar service. It did tend to ignore constraints. When I put my prompt 
to start making changes in Chloe's project, I specified that it needed to use my security analysis that I renamed to security-analysis-daisy.md
so it wouldn't mistake mine and Chloe's analysis. It still used Chloe's security-analysis.md in conjunction with my prompt because it made the assumption that I had likely mixed up 
the files as my file focused on rubric/evaluations and Chloe's was about a discussion board. This was something I had not seen until much later, as it was the last sentence in its description of
 changes and test having passed. This was the second time I had done a measured run on Chloe's project as I had previously forgotten to include my security and prompt file the first time I started the project the day before. 
 My first attempt for the measured run for Chloe's repository is on the branch pa3-peer while the attempt after making sure I emphasized to use my own security analysis is in the branch pa3-peer2.
  After the agent finished with its changes, it listed that it had made changes to spec.md and in a later prompt, that was 
used to verify that the project builds and takes into account the primary source root posts and comments, it listed the spec.md as a source for some of the changes it made. It did not break the build 
however, some of the changes it added to spec.md did make it difficult to use the mock token issuer against it. I was unsuccessful on this part.

4.3 Prompt Architecture Lessons

What did the service-context section have to carry for the peer repository? What would you change in the prompt architecture so it transfers better across services?

> The service-context section helped carry the row-level checks for discussion read, writes, comments, and moderations. For my prompt architecture, I would have been more strict about what files the AI has permission to use and to not 
use its own assumptions on what files to use. I did mention that it could only use security-analysis-daisy.md, however, it still ignored it. This was the biggest issue. It might have been necessary to completely delete the file in the first place.

================================================================================

SECTION 5: LIMITATIONS NOTE ON PEER TRIAGE QUALITY

================================================================================

Describe how confident you are in the peer results. (e.g., Semgrep-only coverage, unfamiliar domain and stack, no line-by-line review, possible missed false positives or false negatives, time spent)

I am not confident in the peer results. Semgrep helps a little as it states there are no identified findings, however, there are likley false negatives. Additionally, this is a stack I am
not familiar with, so doing a line-by-line review would not be entirely helpful. I did end up spending a lot of time on this, however, it was mostly to do with the fact that I had initially run measured 
tests on my peers project and then on my second attempt the AI agent had disregarded some of my instructions and only mentioned it in the last line of some explanation of what it implemented. 
