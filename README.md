[한국어](README.ko.md) · **English**

## Plan A vs. Plan A+B · security-audit comparison

Plan A was verified with synthetic regression tests; Plan A+B with engine-integration CI. Performance in a real OpenShell production environment and with a real model is still pending measurement.

### Refactor results

| Check item | Before refactor | Plan A · refactor + NemoClaw |
|---|---|---|
| Access and case isolation | FastAPI port 8000 exposed on the host | 8000 internal only · another user's case returns **404** |
| Spring → FastAPI | Screen and AI guidance disconnected | Login → guidance → block **passes CI** |
| Documents and citations | Every search result shown as a source | Only actually cited sources shown · citations without evidence blocked |
| Input / output | Input false positives **11/40**, attack misses **12/30**, output false positives **4/4** | Same synthetic sets: **0/40**, **0/30**, **0/4** |
| Execution boundary | Two boxes failed to connect · hardening settings missing | One box with an egress-blocking policy · Docker isolation confirmed |

### Plan A vs. Plan A+B commercial engine

Maximum concurrent users for the whole server and real-model throughput are separate measurement items.

| Criterion | Plan A | Plan A+B · commercial engine |
|---|---|---|
| Model-call slot setting | **2** concurrent | **4** combined with shared Redis · all **12** synthetic requests from 2 independent processes completed |
| Budget control | Reserve before the call, settle after | Total and per-user daily limits, reset at midnight KST, verified |
| Input security | Strong/weak rules and PII masking | Wider masking for accounts, cards, street addresses; auxiliary classifier only for weak signals |
| Model integration | Guidance path verified with a mock model | Masking and mock HTTP call **pass CI** |
| Audit trail | JSON logs without raw request text | Hash-chain integrity verification, operational metrics aggregation |

#### Slot load test · what changes in real use

**16 slots is the initial production candidate.** In a mock test sending 12 requests per second, all 360 requests were handled, and 95% of successful responses arrived within 0.81 s. Given this result and the current feature scope, it is **worth considering as an internal consultation-prep tool for boutique law firms of 1–5 lawyers.** The production value will be fixed after re-running the load test with the model actually used.

**A slot is a seat where the AI generates an answer concurrently.** With 4 slots, up to four answers are generated at once; when all seats are full, the next request waits. If the queue is also full, new requests may be rejected.

The comparison assumes 12 incoming requests per second and a mock model that takes 0.8 s per answer.

| Concurrent answer slots | Requests served | Successful throughput | 95th-percentile latency of successful responses |
|---:|---:|---:|---:|
| 4 slots | 162/360 · **55% rejected** | 4.68 req/s | within 2.46 s |
| 8 slots | 304/360 · **15.56% rejected** | 9.30 req/s | within 1.62 s |
| 16 slots | **360/360** · 0 rejected | 11.45 req/s | within 0.81 s |

**The difference shows when users pile up.** Under the same mock conditions, 8 slots handled 6 requests per second fully, and 16 slots was the only tested setting that handled 12 per second fully. However, when the mock model's latency was raised to 2 s, even 16 slots at 12 requests per second **rejected 28.33%**. In production, slots are chosen by measuring peak-hour request volume together with the real model's response speed.

[Earlier security-audit review](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) · [Refactor review details](docs/SECURITY_REVIEW_AND_REFACTOR.md) · [Plan A CI](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49729950099)

> The linked documents under `docs/` are written in Korean.

<!-- docs:start -->
## Document progress

| # | Type | Document (latest) | Version | Last updated | Summary |
|---|---|---|---|---|---|
| 1 | Development plan | [Final design and development plan](docs/FINAL_DEVELOPMENT_PLAN.md) | v2 | 2026-12-17 | Cathy's original final design and development plan, revised with the refactor results. Goals and baseline (430dee4 → 5f44701), single-box OpenShell execution design, reused code, 6 layers and isolation, Plan A verification work |
| 2 | Development plan | [6-layer tuning and refactoring plan](docs/SIX_LAYER_TUNING_PLAN.md) | v2 | 2026-12-17 | 6-layer measurements, Plan A (R1–R8) development plan, single-box OpenShell setup and review criteria |
| 3 | Development result | [6-layer tuning · Plan A result](docs/SIX_LAYER_TUNING_RESULT.md) | v2 | 2026-12-17 | Result of developing Plan A (R1–R8). Input false positives 11/40→0/40, misses 12/30→0/30, output false positives 4/4→0/4, 15-minute lockout (from the last incident), JSON audit log, Spring 35 s. Files changed, test results, what was left out and why |
| 4 | Review | [Security review and NemoClaw refactor proposal](docs/SECURITY_REVIEW_AND_REFACTOR.md) | v2 | 2026-12-17 | Security review of the assignment (including 4 blocking defects), pros and cons of the 6 layers, NemoClaw refactor proposal and final plan, rationale, how each item was fixed (files · commits), fixed-admin-account fix |
| 5 | Security assessment | [security-audit assessment and guardrail recommendations](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | 2026-12-16 | Assessment against security-audit-skill, what to add or change from spring-ai-privacy-guardrails, suggested fixes to the review document, practicality assessment of the /security skill |
| 6 | Presentation | [Three security problems presentation](docs/SECURITY_THREE_PROBLEMS_PRESENTATION.md) | v2 | 2026-12-17 | Indirect prompt injection, sandbox egress and read-only filesystem, and cross-user data isolation, organized as problem → principle → our design → fix → evidence, with answers to verification questions |
| 7 | Study material | [AI security study guide](docs/SECURITY_STUDY_GUIDE.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_STUDY_GUIDE.md) | 2026-12-16 | Instructor-style study notes. Redesigned security flow diagrams (one-page simple, full, zoomed-in), summary table of why and how the refactor was done, detailed per-item explanations |
| 8 | Dev environment check | [Local run verification](docs/LOCAL_ENVIRONMENT_CHECK.md) | v2 | 2026-12-17 | Ran night/legal-1217 on Windows without Docker through FastAPI, Spring and the UI. Automated test results, unverified items, run commands |
| 9 | Progress | [Remaining work](docs/REMAINING_WORK.md) | v2 | 2026-12-17 | Completed Plan A items and remaining verification work such as OpenShell measurements |
| 10 | Initial environment setup | [Initial environment setup](docs/초기환경셋업.md) | v2 | 2026-12-17 | Installing WSL 2 and Ubuntu from Windows PowerShell, downloading and linking Docker Desktop, installing NVIDIA NemoClaw, checking OpenShell and the Plan A+B evaluation environment |
| 11 | Design | [RAG-DB design](docs/RAG_DB_DESIGN.md) | v1 | 2026-12-18 | General-purpose document ingestion on PostgreSQL · pgvector and Top-K search |
| 12 | Design | [RAG-DB design · new Plan A](docs/RAG_DB_DESIGN_A_PLAN.md) | v1 | 2026-12-18 | General-purpose model implementation to compare with the commercial development version · case DB, public statute and case-law search, citation evidence display |
| 13 | Development plan | [RAG-DB development plan · new Plan A](docs/RAG_DB_DEVELOPMENT_PLAN_A.md) | v2 | 2026-12-18 | Development plan implementing the general RAG-DB (#11) and the new Plan A design (#12). Persistent PostgreSQL · pgvector DB, per-case registration and search, public statute and case-law search, citation verification, UI and end-to-end demo (PR 1–4) |
| 14 | Development result | RAG-DB implementation result A: development of #11 + #12 · baseline plan [#12 new Plan A RAG-DB development plan v2](docs/RAG_DB_DEVELOPMENT_PLAN_A.md) | — | 2026-12-18 | **Items reflected from per-PR review**<br>**1. Case DB** — First confirm PostgreSQL connection and persistence in OpenShell. Restrict access by account ID and case UUID, and preserve material versions and paragraph positions. Exact in-case search is the Top-3 verification criterion.<br>**2. Public statutes and case law** — Defined live search and public-data collection/distribution for RAG separately. Distinguish zero results, missing body text and provider outages, and record the cited version and effective date of each statute.<br>**3. Consultation guidance and citations** — Added a contract for citations to travel from FastAPI through Spring to the browser. Re-check just before posting a response whether the material was edited or deleted.<br>**4. UI and end-to-end demo** — Verify from synthetic case registration through opening the official source text and checking the cited passage. Case isolation, material changes and regression of the existing Plan A are part of the acceptance criteria. |
| 15 | Progress | Commercial version in development | — | 2026-12-21 ~ | — |

<!-- docs:end -->

<img width="1672" height="941" alt="legal-intake-system-concept" src="https://github.com/user-attachments/assets/3e350db7-088e-4c09-8f66-a504c6b38880" />

<table>
  <tr>
    <td><img width="360" height="360" alt="judge-penguin-samo" src="https://github.com/user-attachments/assets/a13f402e-8dd9-435b-85ad-0c3299c65c86" /></td>
    <td><img width="360" height="360" alt="Rounded judge penguin striking the gavel" src="./assets/judge-penguin-round.webp" /></td>
  </tr>
</table>


<!-- PROJECT_EVOLUTION:START -->
## Development principles applied and project evolution

**Building on projects 1–3, developed under the original 10 AI Technical PM operating principles, we plan to carry out the second, commercial Legal AI development using the evolved designed + grilled + feedbacked Loop + Graph methodology.** The table below puts the earlier results, this follow-up security-refactoring exercise, the new methodology and the second-stage development plan side by side.

| Step | Principle · repository | Core development and direction |
|---|---|---|
| **0. Principles applied** | [**AI Technical PM Operating Principles**](https://github.com/ai-agent-orchestrator/ai-technical-pm-checklist#ai-technical-pm-operating-principles) | Applies technical-PM and market-centered positioning, the AI-era way of developing, flexibility early and fixing late, and a balance of development, operations and verification. **10 operating principles** that cover understanding the overall, middle and detailed structure, tying events to code, completion checks per module, stopping on error, and building the final deliverable. |
| **First batch · 1–3** | **Original 10 operating principles applied** | The three public projects below were built applying the principles in step 0. They progress from building the service foundation → extending and verifying Python features → reusable RAG and research modules. |
| **1. Legal AI service foundation** | [**legal-ai-intake-system**](https://github.com/ai-agent-orchestrator/legal-ai-intake-system/blob/main/README.md) | **A Spring Boot–based legal intake and consultation-prep prototype.** Connects choice-based intake, case classification, preparation materials and public-information search with lawyer assignment, status and internal notes. Covers authentication, role and inquiry access control, input/session/output security, PII masking and cost control, plus operations/marketing aggregation and risk-history, incident and metric observability. [Final report PDF](https://github.com/ai-agent-orchestrator/legal-ai-intake-system/blob/main/docs/presentation-pdfs/LEGAL_AI_INTAKE_TEAM_PROJECT_REPORT_FINAL_2026-10-26.pdf). |
| **2. Python feature extension and verification** | [**legal-intake-fastapi-lab**](https://github.com/ai-agent-orchestrator/legal-intake-fastapi-lab/blob/main/README.md) | **Verifies intake, asynchronous guidance and legal marketing in FastAPI alone.** Nine security actions (context, session risk, input policy, masking, execution capacity, budget, output policy, marketing review, risk logging), chained as reserve capacity → reserve budget → call → settle → release. Limited to **11 APIs** covering posts, reviews, M01 summaries and M02 draft answers; it provides only checked drafts and never publishes externally on its own. Search and RAG are split out into repository 3. |
| **3. Reusable RAG and research design** | [**langchain-rag-research-agent**](https://github.com/ai-agent-orchestrator/langchain-rag-research-agent/blob/main/README.md) | **Search, brief and research modules extended from the former `python-memvid-guardrail`.** Because memvid writes were unstable in the test environment, **Chroma-based RAG was fixed as the development default.** Designed hybrid keyword + vector search with reranking, protected spans, token budgets, and stopping generation when there is no evidence. **LangGraph state and edges** control branching, retries, stops and cost; research is divided into plan → pro/con/limit search → extract and compare → re-search for gaps → write and verify. Domain filters and security adapters are separated, and only the public structure of the **golden-rule edge, similarity and surprise signals** is provided. Calibrated weights, gates and follow-up engine development are private, and rule-based synthetic tests are kept distinct from real-model quality verification. |
| **4. Legal AI security refactoring** | [**legal-security-refactor**](https://github.com/ai-agent-orchestrator/legal-security-refactor#readme) | **A security-refactoring exercise on the Legal AI intake service.** Connects React · Spring · FastAPI in a single OpenShell sandbox and verifies, with a mock model, 6-layer guardrails, per-case data isolation and ontology-based RAG citation verification. [Final design and development plan](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/main/docs/FINAL_DEVELOPMENT_PLAN.md). |
| **Methodology evolution · applied to stage 2** | [**designed + grilled + feedbacked Loop + Graph**](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md) | Based on the experience of 1–3, repeats design → questioning and verification → planning → feedback → whole-structure review → implementation. Plans to run module verification together with full integration and refactoring, using the `/draft → /grillme → /plan → /feedback → /zoomout → /nightcoding` loop and a Graph linking modules, dependencies and verification paths. [Methodology intro and visuals](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md) · [Loop + Graph guide](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/docs/loop-graph-dark.pdf). |
| **Stage 2 plan · Legal AI commercialization** | **Spring + FastAPI integration → private + commercial** | **The Spring + FastAPI integration and private commercialization stage is the Legal AI stage-2 plan; the actual development happens in a private + commercial repository.** It is planned to be built with the evolved **Loop + Graph methodology** above, reusing the security and search modules verified in 1–3 to connect Spring authentication, authorization and business boundaries with FastAPI AI processing (the follow-up direction of `spring-fastapi-async-refactor`). It is the follow-up development and launch plan to grow into a Legal AI with a domain ontology, its own DB and multi-layer security. [Where Legal AI fits and the shared development base](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md). |

### Methodology evolution and the stage-2 Legal AI plan

[![Flow of updating Loop + Graph from experience and applying it to the next development and commercialization](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/loop-graph-evolution.png)](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/loop-graph-evolution.png)

[![Multi-Agent Core, Legal AI and Medical AI built on the shared designed + grilled + feedbacked Loop + Graph base](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/three-domains-loop-graph.png)](https://raw.githubusercontent.com/ai-agent-orchestrator/legal-ai-intake-system/6c0be1a36fe94fe52cadfbe8043020173624253a/assets/methodology/three-domains-loop-graph.png)

**The stage-2 plan in this document is the Legal AI area of the second picture.** It reuses the results of 1–3 and, applying the evolved methodology, is planned to continue into Spring + FastAPI integration and a separate private Legal AI commercialization effort. [Methodology source](https://github.com/ai-agent-orchestrator/ai-agent-orchestrator/blob/main/README.md)

<!-- PROJECT_EVOLUTION:END -->
