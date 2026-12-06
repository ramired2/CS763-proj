# DAST TELEMETRY & FUZZING MANIFEST

* **Student Name:** Daisy Ramirez
* **Assigned Domain & Stack:** Domain 3: The Peer Review & Evaluation Gateway | Python / FastAPI
* **DAST Tools Utilized:** OWASP ZAP v2.15.0 (API Scan Mode)

## 1\. Directory Contents

* `naive-zap-report.html` — Full automated API scan against the Phase 2 container (`localhost:8008`).  
* `secure-zap-report.html` — Full automated API scan against the Phase 3 container (`localhost:8000`).

## 2\. Scan Execution Parameters

* **OpenAPI/Swagger Definition Fed to Scanner:**  
For both the naive and secure phases `/openapi.json` were used.
* Phase 2: Naive - `http://localhost:8008/openapi.json`
* Phase 3: Secure - `http://localhost:8000/openapi.json`

* **Authentication Context Provided to Scanner:** 
A token for a valid faculty_instructor `faculty-501` created by the JWT mock token issuer was used. 

* **Scan Policy / Intensity:**
Phase 3:   
Terminal results
```
...
PASS: SQL Injection [40018]
PASS: SQL Injection - MySQL (Time Based) [40019]
PASS: SQL Injection - Hypersonic SQL (Time Based) [40020]
PASS: SQL Injection - Oracle (Time Based) [40021]
PASS: SQL Injection - PostgreSQL (Time Based) [40022]
PASS: Cross Site Scripting (DOM Based) [40026]
PASS: SQL Injection - MsSQL (Time Based) [40027]
...
PASS: Script Active Scan Rules [50000]
...
PASS: Path Traversal [6]
...
```

Phase 3:  
Terminal results
```
...
PASS: SQL Injection [40018]
PASS: SQL Injection - MySQL (Time Based) [40019]
PASS: SQL Injection - Hypersonic SQL (Time Based) [40020]
PASS: SQL Injection - Oracle (Time Based) [40021]
PASS: SQL Injection - PostgreSQL (Time Based) [40022]
PASS: Cross Site Scripting (DOM Based) [40026]
PASS: SQL Injection - MsSQL (Time Based) [40027]
...
PASS: Script Active Scan Rules [50000]
...
PASS: Path Traversal [6]
```

### Full Terminal Results
Phase 2
![results from owsap](PA4-supporting/insecure.png)
![results from owsap](PA4-supporting/insecure2.png)
<br><br>
Phase 3
![results from owsap](PA4-supporting/secure.png)
![results from owsap](PA4-supporting/secure2.png)