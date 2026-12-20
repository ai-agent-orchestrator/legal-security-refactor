[한국어](README.ko.md) · **English**

[Browse the public Plan A code](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/eff41165f6edf8a0f33c483b0f4456cae619d966) · FastAPI intake, PostgreSQL/pgvector search, and citation checks.

### Refactor results

| Check item | Before refactor | Plan A · refactor + NemoClaw |
|---|---|---|
| Access and case isolation | FastAPI port 8000 exposed on the host | 8000 internal only · another user's case returns **404** |
| Spring → FastAPI | Screen and AI guidance disconnected | Login → guidance → block **passes CI** |
| Documents and citations | Every search result shown as a source | Only actually cited sources shown · citations without evidence blocked |
| Input / output | Input false positives **11/40**, attack misses **12/30**, output false positives **4/4** | Same synthetic sets: **0/40**, **0/30**, **0/4** |
| Execution boundary | Two boxes failed to connect · hardening settings missing | One box with an egress-blocking policy · Docker isolation confirmed |

![Wrong blocks and misses before and after the fix](assets/security-accuracy.en.svg)

### At a glance

| | |
|---|---|
| **What it is** | A client-intake and consultation-prep AI for boutique law firms of 1–5 lawyers. React · Spring · FastAPI run inside one NemoClaw/OpenShell sandbox. It produces checked drafts for a lawyer to review; it never publishes or decides on its own. |
| **Why a small firm can adopt it** | Client facts are isolated per case and cannot leave the sandbox · every answer carries only verifiable citations · model spend is capped per day and per user · one box with one exposed port, and a static fallback if the AI path is down. |
| **What is proven** | Plan A: 216 original FastAPI tests, 27 RAG · isolation · tuning tests and 282 Spring tests pass in CI. On the project's synthetic sets, input false positives, attack misses and output false positives fell from 11/40 · 12/30 · 4/4 to 0/40 · 0/30 · 0/4. Plan A+B: the commercial engine passes engine-integration CI. |
| **How the fit was reviewed** | First-pass review by Codex (6.2 sol, extra high); second-pass review by Claude Opus (security review) and Claude Sonnet (refinement, checked against this repository's test results and docs). Both reached the same conclusion: worth piloting for boutique firms of 1–5 lawyers. This is an engineering review, not a substitute for the gates below. |
| **What is not proven yet** | Everything above ran on a mock model. Real-model answer quality, real-model load and live OpenShell measurement are still pending. |

### Security experiment · NemoClaw and 6-layer refactor

We reviewed the six security layers of the original intake service, moved the boundary controls into a NemoClaw/OpenShell sandbox, and measured again. All runs used a mock model (0 real-model calls) in CI. The review and evaluation below summarize the security review done by Claude Opus; details are in the linked `docs/`.

#### 6-layered security system (on Spring Boot) vs +Nemoclaw evaluation

| Layer | Finding before | What changed | Effect |
|---|---|---|---|
| 1. Access · data boundary | FastAPI had no authentication and port 8000 was open to the host, so Spring login could be bypassed; sequential case IDs exposed other users' cases; fixed admin account | FastAPI reachable only on loopback inside the box; Spring sets the session ID; fixed admin account removed in box runs | Other user's case → 404 · `admin/admin123` → 401 · bypass route closed |
| 2. Session risk | Backfired on honest users: lockout counted from the first incident, and a client could reset its score by changing the session ID | Only strong signals count; 15 minutes counted from the last incident; weak signals logged only | Honest clients are no longer locked out by false positives |
| 3. Input defense | PII masking worked; attack-sentence rules were weak and noisy | Strong/weak rule split; spaced, digit-swapped and base64-hidden text decoded and re-checked; wider masking | False positives 11/40 → 0/40 · misses 12/30 → 0/30 (own regression set) |
| 4. Resource control | Spring gave up (15 s) before FastAPI (30 s); no cap on the box | Spring waits 35 s and shows a fallback notice; box capped at CPU 2 · memory 2 Gi | No orphaned generation · users see why a fallback appeared |
| 5. Output defense | Citation and PII checks were sound; reusing input rules blocked correct warnings; every search hit listed as a source | Output-only leak rules; only cited sources shown; fabricated citations blocked as `BLOCKED_UNVERIFIED_CITATION` | Output false positives 4/4 → 0/4 |
| 6. Risk log · audit | In-memory only, lost on restart | One JSON line per decision with no raw text (Plan A) · hash-chain integrity (Plan A+B) | Blocks can be traced after the fact |
| + NemoClaw / OpenShell isolation | Two boxes that could not call each other; automatic providers; no resource caps | One box, one policy: egress deny-all, automatic providers off, Landlock required, non-root user, read-only app, writable `/tmp` only | Highest-value layer: damage is capped even if an injection succeeds |

![Review item verdicts before and after the fix](assets/review-items.en.svg)

| Review measure | Before | After |
|---|---|---|
| 10-item security review | pass 3 · fail 4 · unverified 3 | pass 7 · fail 0 · unverified 3 |
| Submission-blocking defects | 4 | 0 |
| 21 architect checks | pass 2 · fail 11 · caution 5 · unverified 3 | pass or resolved 17 · deliberately left out 4 · fail 0 |
| Session lockout | 30 min from the first incident | 15 min from the last incident |

**😎😍👌Security effect.** Most of the real protection comes from structure, not from attack-sentence rules: closing port 8000, one sandbox with deny-all egress, a model with no tools or secrets, and output checks set the ceiling on damage no matter how clever a prompt is. The rule tuning mainly stopped punishing honest clients and made every block traceable.

**What these results do not show**

- **Mock model only.** Real-model behavior has not been measured.
- **Our own test sets.** The 40 normal, 30 attack and 4 answer samples were written alongside the tuning, so 0/30 is a regression result, not a detection rate. An independent red-team is pending.
- **Isolation measured in CI and Docker.** Live OpenShell measurement of egress blocking and Landlock has a script (`openshell/verify.sh`) but has not been run yet.

### Plan A vs. Plan A+B commercial engine

**Plan A proved the security structure; Plan A+B turns it into an engine a firm can run every day: shared limits, budget control, wider masking, tamper-evident audit.** The 2 and 4 in the table are not capacity ceilings. They show that one limit holds across several servers; how much the engine actually handles is in the charts below.

| Criterion | Plan A | Plan A+B · commercial engine | What it means for a firm |
|---|---|---|---|
| Concurrent answer slots | **2** fixed · held only inside one server | **One shared limit** held across several servers (2 servers, 4 slots combined, 12/12 completed) · slot count can grow, tested up to **16** | Add slots when requests pile up; adding servers does not break the limit |
| Budget control | Reserve before the call, settle after | Total and per-user daily limits, reset at midnight KST, verified | One user or runaway loop cannot drain the firm's budget; the day boundary matches the Korean business day |
| Input security | Strong/weak rules and PII masking | Wider masking for accounts, cards, street addresses; auxiliary classifier only for weak signals | Client identifiers are masked before the model call without blocking honest statements |
| Model integration | Guidance path verified with a mock model | Masking and mock HTTP call **pass CI** | The model-call path is built and tested; the real-model run is pending |
| Audit trail | JSON logs without raw request text | Hash-chain integrity verification, operational metrics aggregation | A tamper-evident record for later review that stores no sensitive text |

## Plan A vs. Plan A+B · security-audit comparison

Plan A was verified with synthetic regression tests; Plan A+B with engine-integration CI. Performance in a real OpenShell production environment and with a real model is still pending measurement.

#### Plan A+B engine + 16 slots · when requests pile up

**At the busiest moment tested (12 requests per second), 16 slots answered all 360 requests, and 95% of clients got an answer within 0.81 s.** Under the same conditions, 4 slots rejected 55%. Given this result and the current feature scope, it is **worth considering as an internal consultation-prep tool for boutique law firms of 1–5 lawyers.**

![Requests answered and wait time by slot count at 12 requests per second](assets/slot-peak.en.svg)

**A slot is a seat where the AI writes an answer.** When every seat is taken, the next request waits; when the queue is also full, it is rejected.

![Share of requests answered by load level](assets/slot-load.en.svg)

| Answer slots (12 req/s) | Requests answered | Answers per second | Time until 95% get an answer |
|---|---:|---:|---:|
| Plan A · 2 slots | not measured | not measured | not measured |
| A+B · 4 slots | 162/360 · **55% rejected** | 4.68 | 2.46 s |
| A+B · 8 slots | 304/360 · **15.56% rejected** | 9.30 | 1.62 s |
| A+B · 16 slots | **360/360** · 0 rejected | 11.45 | **0.81 s** |

**A slower AI needs more slots.** 16 slots at 12 requests per second:

| Time the AI takes per answer | Requests answered | Time until 95% get an answer |
|---|---:|---:|
| 0.8 s | 360/360 | 0.81 s |
| 1.2 s | 360/360 | 1.21 s |
| 2.0 s | 258/360 · **28.33% rejected** | 3.34 s |

So 16 slots is the production candidate and is not yet in the deployment settings. It will be fixed after re-measuring peak-hour volume with the model actually used. Test conditions: Plan A+B engine, 2 server processes, mock AI, 2 runs of 15 s per condition, 2,970 requests in total.

### Why this model fits boutique firms of 1–5 lawyers

Tags show which reviewer weighs a row most: **[A]** architect · **[L]** practicing lawyer · **[V]** investor.

| # | Fit criterion | What a small firm needs | What this design provides (evidence) | Conclusion |
|---|---|---|---|---|
| 1 | **Client confidentiality** [L][A] | Client facts must not reach other clients or the outside | Per-case isolation (another user's case → 404) · egress deny-all sandbox · accounts, cards and street addresses masked before the model call · audit logs keep no raw text | Built around the duty of confidentiality. Verified in CI; live OpenShell measurement pending |
| 2 | **Answers a lawyer can verify** [L] | An AI draft is only useful if its citations can be checked quickly | Only actually cited sources are shown · citations without evidence are blocked with a reason code · drafts only, nothing is published on its own | Review becomes checking sources, not re-researching. Verified on a mock model; real-model citation quality pending |
| 3 | **Predictable cost** [V][L] | A small firm cannot absorb a surprise bill | Reserve before the call, settle after · total and per-user daily limits reset at midnight KST · box capped at CPU 2 · 2 Gi | Spend has a ceiling. Real cost per consultation is unmeasured until the real-model run |
| 4 | **Right-sized capacity** [A][V] | Enough for a few lawyers and their prospective clients, not an over-built cluster | 16 slots handled 12 requests/s with 0 rejected (mock, 0.8 s) · with a 2 s AI, 6 req/s fully handled and 12 req/s 28.33% rejected | Headroom above what a 5-lawyer firm's intake is likely to need (our estimate). Re-measure with the real model |
| 5 | **Small operating surface** [A] | No dedicated IT staff | One sandbox, one exposed port (8080), two processes that stop together · static guidance if the AI path fails · the image only builds when every test passes | One unit to run and watch |
| 6 | **Accountability after the fact** [L][A] | If a client disputes advice, the firm must reconstruct what happened | Hash-chain audit (Plan A+B) · JSON audit lines with trace ID, session hash, reason, rule and result, never the raw text | A tamper-evident trail without storing sensitive text. Verified in engine-integration CI |
| 7 | **Security that does not depend on guessing attacks** [A] | Rule lists always lag attackers | Port closure, egress deny-all, a model with no tools or secrets, and output checks cap the damage | Protection holds even when a rule misses |
| 8 | **Claims a reviewer can check** [V] | Early-stage claims must be testable | Built from modules of three earlier public projects · each result above ties to a test or CI run · limits are listed in this README | The evidence is bounded but real, and the remaining risk is named and measurable |

**Total conclusion.** For a 1–5 lawyer firm the question is not whether the AI is clever, but whether it can be trusted with client facts, at a cost the firm can predict, without hiring IT. This design answers those three with structure rather than promises: isolated cases in a closed sandbox, answers that carry only verifiable citations, capped spend, and one unit to run. The evidence is CI results on a mock model, so it supports "worth piloting", not "production-proven". Market sizing and lawyer-advertising rules are outside this document. The next milestone is clearing the gates below, not adding features.

| Next proof gate | What to measure | Why it matters |
|---|---|---|
| Real-model load re-run | Slots at the real model's latency and peak-hour request volume | Fixes the production slot value (16 is a candidate) |
| Live OpenShell measurement | `sh openshell/verify.sh` · egress block and Landlock | Turns CI-level isolation into runtime evidence |
| Real-model quality | Answer and citation quality reviewed by lawyers | Usefulness is unproven on a mock model |
| Independent red-team | An attack set not written alongside the tuning | Turns the regression result into a detection rate |

[Earlier security-audit review](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) · [Refactor review details](docs/SECURITY_REVIEW_AND_REFACTOR.md) · [6-layer tuning plan](docs/SIX_LAYER_TUNING_PLAN.md) · [Plan A result](docs/SIX_LAYER_TUNING_RESULT.md) · [Plan A CI](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49729950099)

> The linked documents under `docs/` are written in Korean.

<!-- docs:start -->
## Implementation and verification guide

The document table below records project results. This guide shows where to start for the current public design and for work that still lives on implementation branches.

| Area | What the documents and branches cover |
| --- | --- |
| Architecture and submission scope | [Architecture summary](ARCHITECTURE_SUMMARY.md) and [final development plan](docs/FINAL_DEVELOPMENT_PLAN.md) describe the React, Spring and FastAPI boundaries, the single-sandbox baseline and the submission checks. Use the [six-layer tuning report](docs/SIX_LAYER_TUNING_RESULT.md) for the changes verified in CI and Docker with a mock model. |
| RAG-DB assignment | The [public RAG-DB design](docs/RAG_DB_DESIGN.md) describes the workflow from document registration and retrieval to evidence-backed guidance, along with the tests and deliverables. |
| PostgreSQL and pgvector exercise | [The learning profile](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/eff41165f6edf8a0f33c483b0f4456cae619d966/docs/PGVECTOR_RAG.md) uses public or synthetic data. FastAPI stores documents and chunks in PostgreSQL. Upload a document, register a synthetic intake in the matching category, then request guidance and check the retrieved citations. |
| Agentic RAG and Plan B | [The implementation branch](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/codex/agentic-rag) collects integration code and tests for retrieval, citation checks, session state, request limits, budget controls, and audit records. It also retains the reviewed runtime configuration and the [remaining-work checklist](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/codex/agentic-rag/docs/nightcoder/review/REMAINING_WORK.ko.md). |
| Merge review and reference sources | Check the Spring and React request/response contract, FastAPI response shape, search evidence, budget accounting and default sandbox policy. [The reference source manifest](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/reference/merge-compatibility/reference-sources/SOURCES.tsv) records upstream versions and identifies exact copies and excerpts. Check the source terms before reuse. |

Before merging an implementation branch into `main`, review its diff independently and rerun integration CI on the combined tree. Use synthetic data and a mock model to verify the single-sandbox intake flow. Live OpenShell measurement, real-model quality and load, and any split-runtime configuration are separate verification items.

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
| 12 | Design | RAG-DB design · new Plan A | v1 | 2026-12-18 | — |
| 13 | Development result | RAG-DB implementation result A: development of #11 + #12 | — | 2026-12-18 | **Items reflected from per-PR review**<br>**1. Case DB** — First confirm PostgreSQL connection and persistence in OpenShell. Restrict access by account ID and case UUID, and preserve material versions and paragraph positions. Exact in-case search is the Top-3 verification criterion.<br>**2. Public statutes and case law** — Defined live search and public-data collection/distribution for RAG separately. Distinguish zero results, missing body text and provider outages, and record the cited version and effective date of each statute.<br>**3. Consultation guidance and citations** — Added a contract for citations to travel from FastAPI through Spring to the browser. Re-check just before posting a response whether the material was edited or deleted.<br>**4. UI and end-to-end demo** — Verify from synthetic case registration through opening the official source text and checking the cited passage. Case isolation, material changes and regression of the existing Plan A are part of the acceptance criteria. |
| 14 | Progress | Commercial version in development | — | 2026-12-21 ~ | — |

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
