# PA3 CROSS-SERVICE REMEDIATION ANALYSIS (cross_service_remediation_analysis.md)

Student Name: Daisy Ramirez
Assigned Domain Module: Domain 3: Peer Review & Evaluation Gateway
Core Technology Stack: Python / FastAPI / PostgreSQL

Keep it concise. Use one results table per repository, then the analysis and limitations note.

================================================================================

AI DELIVERABLE METADATA BLOCK

================================================================================

Conceptual AI Contribution to this document: [e.g., ~30%]
Summary of design-aid prompts: [One or two sentences]
Chat share link(s) or appendix path in ./.ai_logs/: [Insert link or path]

================================================================================

SECTION 1: REPOSITORIES

================================================================================

| Field                                    | Own repository                                                                   | Peer repository                                                                                                    |
| ---------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Repository URL (peer: your fork or copy) | [https://github.com/ramired2/CS763-proj](https://github.com/ramired2/CS763-proj) | [https://github.com/ramired2/cs763-wildman-final-project](https://github.com/ramired2/cs763-wildman-final-project) |
| Peer name (owner of original repo)       | n/a                                                                              | Chloe Wildman                                                                                                      |
| Domain module                            | Domain 3: The Peer Review & Evaluation Gateway                                   | Domain 4: The Research Blog & Project Discussion Board                                                             |
| Stack                                    | Python/FastAPI/PostgreSQL                                                        | Java/Spring Boot                                                                                                   |
| Starting tag                             | v2.0.0                                                                           | [Peer's PA2 release tag]                                                                                           |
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
| [CWE-xxx: short name]                                 | [Iteration 1 / Iteration 2 / Not resolved] | [None, or CWE / description] | [pa3-measured / later tag / n/a] |
| CWE-306: Missing Authentication for Critical Function | Iteration 1                                | CWE-89: SQL Injection        |                                  |
| CWE-862: 	Missing Authorization                       | Iteration 1                                | CWE-89: SQL Injection        |                                  |
| CWE-20: 	Improper Input Validation                   | Iteration 1                               | CWE-89: SQL Injection       |                                 |
| [T1: STRIDE category, component]                      | [ ]                                        | [ ]                          | [ ]                              |
| T1: Confidentiality, student_peer                     |                                            |                              |                                  |
| T2: Tampering, web server                             |                                            |                              |                                  |
| T3: Spoofing, web client                              |                                            |                              |                                  |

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

[STUDENT ANALYSIS TEXT HERE]

4.2 Agent Behavior

How did the agent behave in an unfamiliar service and stack? (e.g., ignored constraints, broke the build, hallucinated framework APIs, introduced new weaknesses)

[STUDENT ANALYSIS TEXT HERE]

4.3 Prompt Architecture Lessons

What did the service-context section have to carry for the peer repository? What would you change in the prompt architecture so it transfers better across services?

[STUDENT ANALYSIS TEXT HERE]

================================================================================

SECTION 5: LIMITATIONS NOTE ON PEER TRIAGE QUALITY

================================================================================

Describe how confident you are in the peer results. (e.g., Semgrep-only coverage, unfamiliar domain and stack, no line-by-line review, possible missed false positives or false negatives, time spent)

[STUDENT LIMITATIONS TEXT HERE]
