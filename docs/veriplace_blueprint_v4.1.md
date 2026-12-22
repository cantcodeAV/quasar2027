# Claude Code Operating Instructions — VeriPlace

> **Read this section before working on the blueprint.** These instructions govern how Claude Code should inspect, plan, implement, test, and explain the VeriPlace project. The project specification below remains the source of truth for product requirements. Where later sections explicitly override earlier sections, preserve the stated override (especially Sections 11 and 12).

## A. Operating Principles

1. **Understand before editing.** Read this entire blueprint and inspect the actual repository before proposing or changing implementation.
2. **Treat the repository as the implementation truth.** Do not claim a feature, dependency, endpoint, test, security control, or integration exists until you have verified it in source code and configuration.
3. **Blueprint is the requirements source.** Use this document for intended behavior. If the code conflicts with it, report the difference; do not silently rewrite the requirement or assume the code is correct.
4. **Protect working functionality.** Do not perform broad rewrites, mass formatting, dependency upgrades, or unrelated refactors while implementing a focused task.
5. **Deterministic core first.** Eligibility, offer policy, fairness, recourse, evidence state transitions, and other invariant-sensitive logic must remain deterministic and must not depend on an LLM.
6. **Security is not a demo decoration.** Never weaken authentication, authorization, tenant isolation, consent, sandbox isolation, audit integrity, or evidence requirements to make a demo pass.
7. **No fake completion.** Never create dead buttons, placeholder success responses, fake metrics, mocked security, or tests that merely assert the implementation's own assumptions.
8. **Be explicit about uncertainty.** If a requirement is ambiguous, a dependency is unavailable, or a test cannot be run, state that clearly and explain the impact.

## B. Efficient Repository Exploration

Use a targeted, progressive inspection strategy instead of dumping the entire repository into context.

1. Start with `pwd`, `git status --short`, and a shallow directory listing.
2. Read this blueprint fully before implementation.
3. Inspect the root configuration and project entry points: `README`, `pyproject.toml`, `package.json`, lockfiles, Docker Compose, environment examples, Makefile, and application entry points.
4. Build a concise map of the relevant modules, routes, models, migrations, tests, and frontend pages.
5. For a task, inspect only the files on its dependency path, then expand the search when references or tests lead elsewhere.
6. Prefer targeted search (`rg`) and focused file reads over opening every file or generating huge terminal dumps.
7. Do not read generated or bulky directories unless the task requires them: `.git`, `node_modules`, `.next`, `.venv`, `venv`, `dist`, `build`, `coverage`, caches, generated exports, and large binary assets.
8. Never print or expose secret values. Inspect environment variable names and configuration wiring, but do not output `.env` contents, API keys, passwords, tokens, or private credentials.
9. Before changing a file, inspect its current contents and relevant callers/tests. Do not overwrite existing work or assume a clean Git tree.

## C. Plan Before Implementation

For every non-trivial task:

1. Restate the requested outcome and acceptance criteria.
2. Identify the relevant files and dependencies.
3. Check the existing implementation and tests.
4. Present a short implementation plan, including risks and how the change will be verified.
5. Wait for approval when the task is broad, destructive, security-sensitive, database-affecting, or changes public API contracts. For a small, clearly scoped and explicitly requested change, proceed without unnecessary confirmation.
6. Implement in small, reviewable steps. Avoid changing unrelated files.
7. After each meaningful step, run the narrowest relevant test or type/lint check before moving on.

Do not start by rewriting the whole application. Do not create parallel implementations of an existing service or component without first checking whether one already exists.

## D. Code Quality and Efficiency Rules

### Backend — Python / FastAPI

- Use type hints and Pydantic v2 schemas at API boundaries.
- Keep routers thin: validate input, enforce authorization, call service/engine logic, and shape the response.
- Keep business rules in focused service or engine modules, not duplicated across endpoints.
- Use SQLAlchemy 2.0 async patterns consistently; avoid blocking database or network calls in async request paths.
- Use explicit transaction boundaries and handle rollback/commit behavior deliberately.
- Avoid N+1 queries; use appropriate eager loading and bounded pagination.
- Validate tenant and object ownership on every relevant read and write. PostgreSQL RLS is an additional enforcement layer, not a replacement for application-level authorization.
- Do not use a superuser or `BYPASSRLS` role for normal application traffic.
- Use parameterized SQL; never interpolate user-controlled values into SQL strings.
- Keep deterministic engines pure where practical: same validated input and rule version should produce the same output.
- Use structured errors and safe logging. Never log passwords, tokens, secrets, private student data, or raw sensitive evidence.
- Add database constraints and indexes for important invariants and query paths; do not rely only on frontend validation.

### Frontend — Next.js / TypeScript

- Use strict TypeScript; avoid `any` unless there is a documented, narrowly justified reason.
- Prefer small, reusable components and typed API functions. Keep API calls out of presentation components where a shared data-access layer is appropriate.
- Reuse the existing design tokens and shared components before creating new ones.
- Handle loading, empty, error, unauthorized, submitting, and success states explicitly.
- Prevent duplicate submissions and stale async responses. Debounce only where appropriate.
- Keep secrets server-side. Never place private API keys or privileged credentials in `NEXT_PUBLIC_*` variables.
- Make forms accessible, provide labels and validation messages, support keyboard navigation, and do not rely on color alone for status.
- Preserve responsive behavior at the blueprint's required viewport sizes.

### Database, Security, and Privacy

- Make schema changes through Alembic migrations; do not modify a live schema manually as the final solution.
- Make migrations reversible where practical and safe. Review generated SQL before applying it.
- Use tenant-scoped composite foreign keys where required to prevent cross-tenant references.
- Set tenant context transaction-locally and ensure it cannot leak between pooled connections or requests.
- Test RLS using the real non-superuser application role.
- Keep audit events append-only and make concurrent hash-chain writes safe using the blueprint's required locking strategy.
- Enforce evidence ownership and matching tenant/student/skill relationships before a skill can become `VERIFIED`.
- Treat expired skills as expired in every relevant query and engine.
- Enforce consent and minor protections on the server. Do not load behavioral or keystroke tracking for minors; for adults, require the applicable consent.
- Treat submitted code as untrusted. Do not describe a local subprocess as a secure sandbox. Use the specified Docker isolation controls for untrusted execution.

### Dependencies and Performance

- Reuse installed dependencies and existing utilities where possible.
- Do not add a package for functionality already available in the current stack.
- Before adding or upgrading a dependency, explain why it is needed, its size/security/compatibility implications, and whether an existing dependency can do the job.
- Avoid premature abstraction and unnecessary caching. Measure or identify the actual bottleneck first.
- Keep database queries bounded, paginate large lists, and avoid loading whole datasets into memory without a reason.
- Do not introduce background jobs, Redis usage, or external services unless the task and blueprint require them.

## E. VeriPlace-Specific Non-Negotiables

The following requirements must never be weakened:

- A skill cannot be `VERIFIED` without valid, linked evidence belonging to the same tenant, student, and skill.
- AI-generated-code detection must never be used to penalize students.
- AI agents may create `PENDING` HITL proposals only; only authorized human officers can approve or override the relevant live changes.
- Minor onboarding, parental consent, and behavioral-tracking restrictions must be enforced server-side.
- Four-Fifths fairness results must be computed from actual cohort data. Never hardcode a passing ratio or display `PASS` for insufficient or undefined data.
- Every tenant-scoped table must have correctly enforced PostgreSQL RLS, and application authorization must also check object ownership.
- Audit integrity must be verifiable, append-only, and safe under concurrent writes.
- Blind recruiter mode must not leak identity through proof, GitHub, credential, or other indirect links.
- Never expose secrets to browser code, logs, code-execution environments, or generated reports.
- Do not claim legal compliance as certified. Use the blueprint's qualified wording and flag the need for legal review.

## F. Testing and Verification Discipline

- Run the narrowest relevant test first, then the relevant module suite, then the broader suite when practical.
- For backend changes, use the project's configured test environment and real PostgreSQL for RLS, constraints, triggers, and transaction behavior. SQLite is not an acceptable substitute for those checks.
- For frontend changes, run the relevant tests plus `tsc --noEmit`, ESLint, and `next build` when available.
- For user journeys, use the specified Playwright flows when configured.
- Add or update tests for every bug fix and behavior change, especially authorization, tenant isolation, evidence, consent, fairness, HITL, and audit invariants.
- Never weaken, delete, skip, or rewrite a failing test merely to get a green result. If a test is wrong, explain why and propose the correction.
- Report the exact commands run and their outcomes. Distinguish **passed**, **failed**, **not run**, and **blocked**.
- Do not say "all tests pass" unless the relevant full test command actually completed successfully.

## G. Git and Change Safety

- Begin by checking `git status`; preserve all pre-existing user changes.
- Do not run destructive commands such as `git reset --hard`, `git clean -fd`, force-push, or bulk deletion unless the user explicitly requests the exact operation and its consequences are clear.
- Do not commit, push, create branches, or alter remote configuration unless explicitly asked.
- Before finishing, inspect `git diff --check` and `git diff --stat`, then review the actual diff for unintended changes.
- Keep changes focused and explain any new files, migrations, dependencies, or environment variables.

## H. Response Format After Each Task

At the end of each task, provide:

1. **What changed** — concise summary.
2. **Files touched** — exact paths and purpose.
3. **Verification** — commands run and pass/fail/not-run status.
4. **Risks or follow-ups** — unresolved issues, assumptions, or manual steps.
5. **Next recommended step** — one concrete action.

When explaining the implementation, cite actual file paths and relevant function/class names. Clearly distinguish what the blueprint specifies from what the repository currently implements.

## I. Recommended Claude Code Workflow

Use this repeatable sequence:

1. Start Claude Code from the repository root.
2. Ask it to read this blueprint and inspect the repository without editing.
3. Ask for a verified architecture map and a blueprint-versus-code gap report.
4. Choose one small, high-priority task.
5. Ask for a plan and acceptance criteria before substantial changes.
6. Approve the plan, then let Claude implement only that scope.
7. Run tests and inspect the diff.
8. Update documentation only after the implementation is verified.
9. Start a fresh focused task when the previous task is complete; use `/compact` when a long session needs context compression, and `/clear` when switching to an unrelated task.

### First Claude Code Prompt

After opening Claude Code in the repository root, use this prompt:

> Read `veriplace_blueprint_v4.1.md` completely, including this opening operating-instructions section. Then inspect the repository without modifying any files. First check the Git working tree and project structure. Build a verified architecture map covering the frontend, backend, database, engines, API routes, tests, and infrastructure. Compare the actual implementation against the blueprint, especially the hard invariants and v4.1 changes in Section 11. List implemented, partially implemented, missing, and unverifiable requirements with file-path evidence. Identify the highest-risk gaps and propose a phased, testable plan. Do not install dependencies, run migrations, alter data, or edit files during this initial assessment. Do not assume a feature exists just because it is documented. Finish with a concise report and wait for my next instruction.

---

# VeriPlace — Antigravity Master Prototype Build Blueprint (v4.1)

**Project:** VeriPlace — Agentic Placement Intelligence Platform  
**Hackathon:** Quasar 5.0 (36 Hours International Hackathon — VPPCOE & VA, Mumbai)  
**Problem Statement:** `PS03 – EDTECH`  
**Team:** Kachuaa (Aditya Vartak, Aarya Gorivale, Nishit Rathod, Tanish Gothi)  
**Target Environment:** Google Antigravity Agentic IDE (Local-First Full-Stack Prototype)

---

## 1. Instructions for Antigravity Agent

> **Read Sections 11 and 12 first.** They contain v4.1 fixes and the front-end layout, and override earlier sections where they differ.

You are building **VeriPlace**, a multi-tenant, evidence-gated, human-controlled college placement intelligence prototype. Follow these execution rules strictly:

1. **Build Phase by Phase:** Complete Phases 1 through 6 in order (Section 10). Do not advance to the next phase until the current phase's verification commands pass cleanly.
2. **Zero Fake Security or Stubbed Invariants:** Use a real **PostgreSQL 16** container (via Docker Compose) with real **Row-Level Security (RLS)** policies—do not substitute SQLite for the primary database. All 7 PS03 Hard Invariants (Section 2) must be enforced in code and verified by automated `pytest` tests.
3. **Deterministic Core First, AI Agents Second:** Layer 1 (JSON-Logic Eligibility, Rule Simulator, Dream/Super-Dream Offer Policy, Counterfactual Recourse, Four-Fifths Fairness, Skill Expiry) must execute with **zero LLM calls** and 100% deterministic math.
4. **LLM & Sandbox Graceful Fallback:** Support real LLM calls (`GEMINI_API_KEY` or `OPENAI_API_KEY`) for LangGraph agents and Role Interviews, with a deterministic `MOCK_LLM=true` mode so the entire demo works offline or under hackathon Wi-Fi congestion without crashing. Similarly, support Docker/Judge0 code execution with an isolated local Python/Node subprocess runner fallback (`SANDBOX_MODE=local_isolated`).
5. **Exact Grounded Demo Data:** Seed the database using the exact PS03 benchmark numbers in Section 8 so the UI matches the team's pitch deck and live demo script.

---

## 2. Non-Negotiable PS03 Hard Invariants

Every PR, migration, endpoint, and UI screen must uphold these 7 invariants. Breaking any of them is a critical bug.

| # | Hard Invariant | Enforcement Layer | Verification Test |
| :--- | :--- | :--- | :--- |
| 1 | **Never display a skill as `Verified` without linked proof** | PostgreSQL `CHECK` constraint on `student_skills` + Pydantic validator | `test_no_verified_skill_without_evidence` |
| 2 | **Never penalize students on AI-generated-code detection scores** | Zero AI-detector dependencies or scoring weights anywhere in codebase | `test_zero_ai_code_detector_penalty` |
| 3 | **AI suggests, human decides (Mandatory HITL Gate)** | All LangGraph agents write only to `hitl_proposals` (`PENDING`); only T&P Officer endpoints can mutate live student flags, rules, or drive slots | `test_hitl_blocks_autonomous_mutation` |
| 4 | **India DPDP Act 2023 + Rules 2025 Compliance** | Explicit, revocable consent records; if `is_minor = true` (age < 18), require `parental_consent_verified = true` before onboarding and strictly disable behavioral tracking | `test_dpdp_minor_consent_and_tracking_block` |
| 5 | **Four-Fifths (80%) Fairness Benchmark** | Deterministic impact-ratio calculation across `gender`, `category`, and `branch` in Pre-Publish Rule Simulator and live shortlists | `test_rule_simulator_four_fifths_and_offer_tiers` |
| 6 | **Strict Multi-Tenant Isolation (PostgreSQL RLS)** | `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` on all tenant-scoped tables using `current_setting('app.current_tenant_id', true)` | `test_rls_cross_tenant_isolation` |
| 7 | **Tamper-Evident Audit Trail** | Append-only `audit_log` with SHA-256 hash chain (`entry_hash = sha256(prev_hash + canonical_json)`) + DB trigger rejecting `UPDATE`/`DELETE` | `test_audit_log_hash_chain_tamper_detection` |

---

## 3. Monorepo Structure & Tech Stack

### 3.1 Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 15 (App Router, TypeScript), Tailwind CSS, Recharts, Lucide React | 3 role portals (T&P Officer, Student, Recruiter) + interactive Rule Simulator & AST Sandbox IDE |
| **Backend API** | FastAPI (Python 3.11+), Pydantic v2, SQLAlchemy 2.0 (async), `asyncpg`, Alembic | REST API, RBAC, tenant context middleware, deterministic engines |
| **Database & Cache** | PostgreSQL 16 (with RLS), Redis 7 | Multi-tenant relational store, hash-chained audit trail, session/rate-limit cache |
| **Deterministic Engine** | Python JSON-Logic evaluator + AST Counterfactual Solver + SciPy/NumPy | Rule Simulator, Dream/Super-Dream offer policy, "How to Become Eligible" recourse, Four-Fifths fairness |
| **ML & Explainability** | `lightgbm`, `shap`, `scikit-learn`, `pandas` | Two-Phase Readiness Predictor (deterministic cold-start -> LightGBM + SHAP at >=200 outcomes) |
| **Agentic & Verification** | `langgraph`, `tree-sitter`, `tree-sitter-python`, `tree-sitter-javascript`, Docker/Judge0 | Industry Skill-Gap Profiler, Drive Auto-Allocator, Company Playbooks, AST Live Fork-and-Mutate |
| **Exports & Credentials** | `reportlab` or `weasyprint`, `openpyxl`, W3C VC JSON-LD builder | 1-Click NAAC/NIRF PDF & Excel export, 1-Click Student Resume PDF, W3C VC / Open Badges 3.0 |

### 3.2 Directory Layout

```text
veriplace/
├── docker-compose.yml
├── .env.example
├── Makefile
├── apps/
│   ├── api/
│   │   ├── pyproject.toml
│   │   ├── alembic.ini
│   │   ├── alembic/
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── core/
│   │   │   │   ├── config.py
│   │   │   │   ├── database.py          # Async engine + RLS SET LOCAL middleware
│   │   │   │   ├── security.py          # JWT auth + hierarchical RBAC
│   │   │   │   └── audit.py             # SHA-256 hash-chained audit writer & verifier
│   │   │   ├── models/                  # SQLAlchemy ORM models
│   │   │   ├── schemas/                 # Pydantic v2 request/response schemas
│   │   │   ├── engines/
│   │   │   │   ├── eligibility.py       # JSON-Logic + Dream/Super-Dream policy engine
│   │   │   │   ├── simulator.py         # Pre-Publish Rule Simulator + Four-Fifths math
│   │   │   │   ├── counterfactual.py    # "How to Become Eligible" AST recourse solver
│   │   │   │   ├── ast_sandbox.py       # Tree-sitter extraction + Fork-and-Mutate runner
│   │   │   │   ├── predictor.py         # Two-Phase Predictor (Deterministic -> LightGBM+SHAP)
│   │   │   │   ├── skill_graph.py       # 5-state machine, half-lives, W3C VC minter
│   │   │   │   ├── mock_drive.py        # 3-round Mock Drive + weak-topic analyzer
│   │   │   │   ├── agents.py            # LangGraph agents (HITL-only outputs)
│   │   │   │   └── exports.py           # 1-Click NAAC/NIRF PDF+XLSX & 1-Click Resume PDF
│   │   │   ├── routers/
│   │   │   │   ├── auth.py
│   │   │   │   ├── students.py
│   │   │   │   ├── skills.py
│   │   │   │   ├── verification.py
│   │   │   │   ├── eligibility.py
│   │   │   │   ├── mock_drives.py
│   │   │   │   ├── playbooks.py
│   │   │   │   ├── tpo.py
│   │   │   │   ├── recruiters.py
│   │   │   │   ├── privacy.py
│   │   │   │   └── exports.py
│   │   │   └── scripts/
│   │   │       └── seed_demo.py         # Grounded PS03 demo data seeder
│   │   └── tests/
│   │       ├── conftest.py
│   │       ├── test_rls_isolation.py
│   │       ├── test_invariants.py
│   │       ├── test_eligibility_and_recourse.py
│   │       ├── test_ast_sandbox.py
│   │       └── test_audit_chain.py
│   └── web/
│       ├── package.json
│       ├── next.config.ts
│       ├── tailwind.config.ts
│       └── src/
│           ├── app/
│           │   ├── layout.tsx
│           │   ├── page.tsx             # Role switcher / Demo login landing
│           │   ├── tpo/                 # T&P Officer Command Center
│           │   ├── student/             # Student Workspace + AST Sandbox + Mock Drive
│           │   └── recruiter/           # Recruiter Blind Discovery + Playbooks
│           ├── components/
│           │   ├── tpo/
│           │   ├── student/
│           │   ├── recruiter/
│           │   └── shared/
│           └── lib/
│               └── api.ts               # Typed API client
└── infra/
    └── postgres/
        └── init_rls.sql                 # Non-superuser app role + RLS bootstrap
```

### 3.3 Environment Variables (`.env.example`)

```env
DATABASE_URL=postgresql+asyncpg://veriplace_app:veriplace_pass@localhost:5432/veriplace
DATABASE_ADMIN_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/veriplace
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=dev-hackathon-secret-change-in-prod
MOCK_LLM=true
GEMINI_API_KEY=
SANDBOX_MODE=local_isolated
JUDGE0_URL=
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

> **Critical PostgreSQL RLS Detail:** PostgreSQL superusers (`postgres`) bypass RLS by default. `infra/postgres/init_rls.sql` MUST create a non-superuser role `veriplace_app` (`NOSUPERUSER NOBYPASSRLS`) and FastAPI MUST connect as `veriplace_app` so RLS policies are genuinely enforced at the database engine level.

---

## 4. PostgreSQL 16 Schema, RLS Policies & Audit Trigger

Create the following tables in Alembic migration `0001_initial_schema.py` (using UUID primary keys):

### 4.1 Core Tables

1. **`tenants`**: `id`, `name`, `tenant_type` (`UNIVERSITY`, `COLLEGE`, `DEPARTMENT`), `parent_tenant_id`, `kms_key_alias`, `created_at`.
2. **`users`**: `id`, `tenant_id`, `email`, `full_name`, `role` (`UNIVERSITY_ADMIN`, `COLLEGE_ADMIN`, `DEPT_ADMIN`, `TPO_OFFICER`, `FACULTY`, `STUDENT`, `RECRUITER`), `password_hash`, `created_at`.
3. **`students`**:
   - `id`, `tenant_id`, `user_id`, `roll_number`, `branch` (`CSE`, `IT`, `EXTC`, `MECH`, `POLYTECHNIC`), `graduation_year`, `cgpa` (`NUMERIC(4,2)`), `active_backlogs` (`INT`), `gender`, `category` (`OPEN`, `OBC`, `SC`, `ST`, `EWS`), `college_tier`.
   - **DPDP Minor Guard Columns:** `date_of_birth`, `is_minor` (`BOOLEAN`), `parental_consent_verified` (`BOOLEAN DEFAULT FALSE`), `behavioral_tracking_blocked` (`BOOLEAN GENERATED ALWAYS AS (is_minor) STORED`).
   - **Indian Campus Offer Policy Columns:** `current_offer_tier` (`NONE`, `STANDARD`, `DREAM`, `SUPER_DREAM`), `current_ctc_lpa` (`NUMERIC(5,2) DEFAULT 0`), `offer_count` (`INT DEFAULT 0`).
   - **Profile Metrics:** `github_username`, `github_oauth_active` (`BOOLEAN`), `leetcode_solved` (`INT DEFAULT 0`), `projects_count` (`INT DEFAULT 0`), `readiness_score` (`NUMERIC(5,2)`), `at_risk_flag` (`BOOLEAN DEFAULT FALSE` — mutable only after HITL approval).
4. **`skills_catalog`**: `id`, `name`, `taxonomy_esco_uri`, `taxonomy_onet_code`, `taxonomy_nsqf_level`, `skill_category` (`CORE_CS`, `FRAMEWORK`, `AI_ML`, `DOMAIN_NON_CS`), `half_life_days` (`INT`: `540` for Core CS, `270` for Frameworks, `180` for AI/ML, `365` for Non-CS).
5. **`skill_evidence`**: `id`, `tenant_id`, `student_id`, `skill_id`, `evidence_type` (`GITHUB_COMMIT`, `AST_MUTATION`, `CODE_DIFF_WALKTHROUGH`, `MOCK_DRIVE`, `FACULTY_COSIGN`, `BASELINE_DIAGNOSTIC`, `DELTA_CHECK`), `artifact_uri`, `score`, `metadata_json`, `verified_by_user_id`, `created_at`.
6. **`student_skills`**:
   - `id`, `tenant_id`, `student_id`, `skill_id`, `state` (`CLAIMED`, `OBSERVED`, `EVIDENCE_LINKED`, `VERIFIED`, `EXPIRED`), `confidence_score` (`NUMERIC(4,3)`), `primary_evidence_id` (FK `skill_evidence`), `verified_at`, `expires_at`, `w3c_vc_json` (`JSONB`), `updated_at`.
   - **Hard DB Invariant Constraint:**
     ```sql
     ALTER TABLE student_skills
     ADD CONSTRAINT chk_verified_requires_evidence
     CHECK (
       state <> 'VERIFIED'
       OR (primary_evidence_id IS NOT NULL AND verified_at IS NOT NULL AND expires_at IS NOT NULL)
     );
     ```
7. **`company_playbooks`**: `id`, `tenant_id`, `company_name`, `role_title`, `offer_tier` (`STANDARD`, `DREAM`, `SUPER_DREAM`), `ctc_lpa`, `rounds_json` (aptitude, coding, interview structure), `recurring_topics_json`, `past_rule_versions_json`, `hired_alumni_skill_baseline_json`, `updated_at`.
8. **`drives`**: `id`, `tenant_id`, `company_name`, `role_title`, `playbook_id`, `offer_tier`, `ctc_lpa`, `drive_date`, `slot_start`, `slot_end`, `status` (`DRAFT`, `SIMULATED`, `PUBLISHED`, `COMPLETED`), `active_rule_version_id`.
9. **`eligibility_rule_versions`**: `id`, `tenant_id`, `drive_id`, `version_tag` (e.g. `v2.4`), `json_logic_rule` (`JSONB`), `offer_policy_json` (`JSONB`), `simulated_qualified_count`, `simulated_excluded_count`, `four_fifths_ratio`, `four_fifths_pass`, `published_by_user_id`, `published_at`.
10. **`eligibility_appeals`**: `id`, `tenant_id`, `drive_id`, `student_id`, `rule_version_id`, `frozen_evaluation_json`, `student_note`, `status` (`OPEN`, `APPROVED`, `REJECTED`), `resolved_by_user_id`, `resolved_at`.
11. **`mock_drive_attempts`**: `id`, `tenant_id`, `student_id`, `playbook_id`, `role_title`, `aptitude_score` (`0-30`), `machine_test_score` (`0-20`), `ai_interview_score` (`0-50`), `weak_topics_json`, `generated_learning_path_json`, `completed_at`.
12. **`hitl_proposals`**: `id`, `tenant_id`, `agent_name` (`INDUSTRY_GAP_PROFILER`, `PREDICTIVE_ANALYTICS`, `DRIVE_AUTO_ALLOCATOR`, `AST_REVIEW_FLAG`), `proposal_type`, `title`, `rationale`, `payload_json`, `status` (`PENDING`, `APPROVED`, `OVERRIDDEN`), `reviewer_user_id`, `reviewer_note`, `created_at`, `decided_at`.
13. **`consent_records`**: `id`, `tenant_id`, `student_id`, `scope` (`GITHUB_READONLY`, `RECRUITER_DISCOVERY`, `MOCK_ANALYTICS`, `PARENTAL_CONSENT`), `granted` (`BOOLEAN`), `granted_at`, `revoked_at`, `retention_until`.
14. **`audit_log`**:
    - `id` (`BIGSERIAL`), `tenant_id`, `actor_user_id`, `actor_role`, `action_type`, `entity_type`, `entity_id`, `payload_json` (`JSONB`), `prev_hash` (`CHAR(64)`), `entry_hash` (`CHAR(64)`), `created_at`.
    - **Immutability Trigger:**
      ```sql
      CREATE OR REPLACE FUNCTION prevent_audit_mutation() RETURNS trigger AS $$
      BEGIN
        RAISE EXCEPTION 'audit_log is append-only; UPDATE and DELETE are prohibited';
      END;
      $$ LANGUAGE plpgsql;

      CREATE TRIGGER trg_audit_log_immutable
      BEFORE UPDATE OR DELETE ON audit_log
      FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
      ```

### 4.2 Row-Level Security (RLS) Policy Pattern

Apply to **every** tenant-scoped table (`users`, `students`, `skill_evidence`, `student_skills`, `company_playbooks`, `drives`, `eligibility_rule_versions`, `eligibility_appeals`, `mock_drive_attempts`, `hitl_proposals`, `consent_records`, `audit_log`):

```sql
ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <table_name> FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_<table_name> ON <table_name>
  USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
```

In FastAPI (`app/core/database.py`), every authenticated request opens a DB transaction and executes:
```python
await session.execute(
    text("SELECT set_config('app.current_tenant_id', :tid, true)"),
    {"tid": str(current_user.tenant_id)},
)
```

---

## 5. Core Engines Specification

### 5.1 Engine A: Deterministic Eligibility + Pre-Publish Rule Simulator + Indian Campus Offer Policy

- **Zero LLM Calls:** Pure Python evaluator operating on versioned `json_logic_rule` + `offer_policy_json`.
- **Example Rule Payload:**
  ```json
  {
    "and": [
      { ">=": [{ "var": "cgpa" }, 7.0] },
      { "<=": [{ "var": "active_backlogs" }, 0] },
      { "in": [{ "var": "branch" }, ["CSE", "IT", "EXTC"]] },
      { "in": ["SQL", { "var": "verified_skills" }] }
    ]
  }
  ```
- **Indian Campus Dream / Super-Dream Offer Policy Layer (`offer_policy_json`):**
  ```json
  {
    "drive_tier": "DREAM",
    "drive_ctc_lpa": 12.0,
    "max_total_offers": 2,
    "allow_upgrade_from_tiers": ["NONE", "STANDARD"],
    "min_ctc_upgrade_multiplier": 1.5
  }
  ```
  - If a student already holds `SUPER_DREAM` -> ineligible (`BLOCKED_BY_OFFER_POLICY: Already holds Super-Dream offer`).
  - If a student holds `STANDARD` at 6.0 LPA and drive is `DREAM` at 12.0 LPA (`12.0 >= 6.0 * 1.5`) -> eligible for upgrade.
- **Four-Fifths (80%) Fairness Check:**
  - For each protected group axis (`gender`, `category`, `branch`) with group size `>= 5`:
    - Compute `selection_rate(g) = qualified_in_g / total_in_g`.
    - `impact_ratio = min(selection_rate) / max(selection_rate)` (skipping zero-max edge cases).
    - `four_fifths_pass = impact_ratio >= 0.80`.
  - Return exact per-group breakdown and overall `min_impact_ratio` *before* the rule is published.

### 5.2 Engine B: "How to Become Eligible" Counterfactual Recourse Solver

- **Input:** Student profile dict + `json_logic_rule` + `offer_policy_json`.
- **Algorithm:**
  1. Evaluate every leaf clause of the `and` tree and collect `failed_clauses`.
  2. Filter out immutable attributes (`branch`, `gender`, `category`) — mark those as `"Non-actionable structural criterion (eligible for T&P appeal only)"`.
  3. For actionable failed clauses, compute exact minimal deltas:
     - `active_backlogs > max_backlogs` -> `"Clear {delta} active backlog(s)"`
     - `skill not in verified_skills` -> `"Verify {skill} via AST Fork-and-Mutate or 3-Round Mock Drive"` + attach direct deep link `/student/verify?skill={skill}` and auto-generated **Proof-Generating Learning Path** mini-project.
     - `cgpa < min_cgpa` -> `"Raise CGPA by {delta:.2f} in next semester"`
  4. Aggregate across all upcoming published drives so the student sees: *"Verify SQL to unlock 4 upcoming Backend drives."*

### 5.3 Engine C: Cheat-Resistant AST-Targeted "Live Fork-and-Mutate" Sandbox

1. **Commit-History Coherence Check:** Inspect commit metadata (count, spread across timestamps, diff size). Flag single-commit bulk dumps for mandatory AST micro-mutation (never auto-reject; never run AI-code detectors).
2. **Tree-sitter Function Extraction:** Parse the student's submitted/imported Python or JS file using `tree-sitter`, extract a self-contained function (`10–50` lines) with zero external DB/cloud dependencies.
3. **Randomized Edge-Case Mutation Prompt:** Generate a deterministic or LLM-assisted 10-minute micro-modification task with a **per-attempt randomized edge-case seed** (e.g., changing boundary condition, handling null/duplicate input, or adding an O(n) memoization constraint) plus 4 hidden unit tests.
4. **Isolated Execution:** Run student's modified code against the 4 unit tests inside Docker/Judge0 (or `local_isolated` subprocess with `timeout=5s`, no network, restricted imports).
5. **60-Second Line-Anchored Micro-Defense:** Prompt 1 targeted question anchored to a specific line number of their own modified function (*"Why did you guard line 14 with `if not items:`?"*).
6. **Soft Integrity Signal (Anti-Gaming Without False-Positive Penalties):** Track keystroke/paste burst ratio in the frontend editor. If an unusual full-file paste burst occurs, attach a **soft review flag** (`hitl_proposals` -> `AST_REVIEW_FLAG`) for faculty/T&P inspection; **never** auto-fail or penalize on AI-detection heuristics.
7. **Fallbacks:**
   - *Heavy-Dependency Repo:* Interactive Line-Anchored Code-Diff Walkthrough.
   - *Non-CS / Polytechnic:* Artifact Walkthrough Upload + Faculty/Mentor Co-Sign button.
   - *Day-1 Freshers:* 15-minute Baseline Diagnostic.
8. **Outcome:** Passing transitions `student_skills.state` -> `VERIFIED`, sets `expires_at = now + half_life_days`, links `primary_evidence_id`, and mints a signed **W3C Verifiable Credential / Open Badge 3.0** JSON-LD payload.
9. **Freshness & Renewal:** Passive GitHub commits touching a verified skill extend `expires_at` by 90 days; expired skills renew via a **5-minute Delta Check**.

### 5.4 Engine D: Two-Phase Readiness Predictor (Cold-Start -> LightGBM + SHAP)

- **Phase 1 (Cold-Start, `< 200` historical college placement outcomes):**
  - Transparent deterministic weighted readiness score:
    - `40%` Verified Skill Match vs. active JD demand
    - `25%` Latest 3-Round Mock Drive normalized score
    - `20%` Academic eligibility standing (CGPA + 0 backlogs)
    - `15%` Proof freshness & project evidence count
  - Outputs explicit additive factor contributions (same JSON contract as SHAP).
- **Phase 2 (Calibrated ML, `>= 200` historical outcomes):**
  - Trains a `LightGBMClassifier` on historical batch outcomes and computes exact `shap.TreeExplainer` feature attributions per student.
- **Output:** 6-month pre-season cohort placement forecast (seeded demo: **68.0%** batch forecast, **45** at-risk students). Any newly flagged at-risk student is written to `hitl_proposals` (`PENDING`)—never directly mutating `students.at_risk_flag`.

### 5.5 Engine E: LangGraph Agents (Strict HITL Output)

Implement 3 lightweight LangGraph state graphs in `app/engines/agents.py`:
1. **`IndustryGapProfilerAgent`**: Compares live/seeded JDs against `student_skills` (`VERIFIED`). Detects gaps (e.g., *40% of new tech JDs ask for Docker, only 10% of batch verified*) -> inserts `hitl_proposals` (`Schedule Pre-Season Docker Bootcamp`).
2. **`DriveAutoAllocatorAgent`**: Parses recruiter email/availability text, checks `drives` calendar for date/room/branch clashes, proposes clash-free slots -> inserts `hitl_proposals`.
3. **`CompanyPlaybookBuilderAgent`**: Synthesizes historical JDs and recruiter feedback into structured `company_playbooks` updates -> inserts `hitl_proposals`.

### 5.6 Engine F: 3-Round Mock Drive Engine

- **Round 1 (Aptitude):** Draws **30 unique randomized questions** per student from the tenant's question bank (tagged by topic: Quant, Logical, SQL/CS Basics).
- **Round 2 (Machine Test):** Serves **2 coding questions (10 marks each = 20 marks)** evaluated against hidden unit tests in the sandbox.
- **Round 3 (Role-Based AI Interview):** Uses officer-reviewed prompt bank tailored to the selected `company_playbook` (or role).
- **Output:** Weak-topic loss report (e.g., Rahul Sharma: Aptitude `21/30`, Machine Test `12/20`, weak in `SQL`) + auto-assigned **Proof-Generating Learning Path**.

### 5.7 Engine G: 1-Click NAAC / NIRF Export & 6 KPIs

Computes all 6 PS03 KPIs live from PostgreSQL:
1. `Placement Rate`
2. `Verified Skill Coverage`
3. `Skill-Gap Closure Rate` (e.g., SQL weak rate `60% -> 25%`)
4. `Shortlist-to-Offer Ratio`
5. `Time-to-Shortlist`
6. `Recruiter Engagement Score`

Exports both a formatted **PDF Accreditation Summary** and multi-sheet **Excel (`.xlsx`) Workbook** (Branch Outcomes, Salary Bands, Higher Studies, Verified Skill Coverage, Fairness & Audit Summary).

---

## 6. FastAPI REST API Contract (`/api/v1`)

| Domain | Method & Path | Role | Key Function |
| :--- | :--- | :--- | :--- |
| **Auth** | `POST /auth/demo-login` | Public | Instant role + tenant switcher JWT for hackathon demo (`TPO_OFFICER`, `STUDENT`, `RECRUITER`, `TENANT_B_ADMIN`) |
| **Student** | `GET /students/me/profile` | Student | Dynamic Zero-PDF Skill Profile, 5-state skill graph, W3C VCs, readiness score |
| **Student** | `GET /students/me/recourse` | Student | Upcoming drives + exact failed rules + "How to Become Eligible" counterfactual paths |
| **Student** | `POST /students/me/appeals` | Student | Submit 1-click eligibility appeal with frozen rule snapshot |
| **Student** | `GET /students/me/resume.pdf` | Student | On-demand role-tailored 1-click PDF resume built strictly from verified/linked graph |
| **AST Verify** | `POST /verify/ast/start` | Student | Parse uploaded/GitHub code with Tree-sitter, return 10-min randomized mutation challenge |
| **AST Verify** | `POST /verify/ast/submit` | Student | Run unit tests + 60s micro-defense; if passed, upgrade skill to `VERIFIED` + mint W3C VC |
| **AST Verify** | `POST /verify/faculty-cosign` | Faculty/TPO | Non-CS / Polytechnic artifact walkthrough co-sign -> `VERIFIED` |
| **Mock Drive** | `POST /mock-drives/start` | Student | Start 3-round company/playbook-specific Mock Drive (30 Qs + 2x10m coding + AI interview) |
| **Mock Drive** | `POST /mock-drives/{id}/submit` | Student | Grade rounds, output weak-topic report & proof-generating learning path |
| **Playbooks** | `GET /playbooks` | All | List tenant-scoped Company Playbooks (rounds, recurring topics, hired baselines) |
| **Eligibility** | `POST /eligibility/simulate` | TPO | **Pre-Publish Rule Simulator** dry-run (qualified/excluded counts, branch split, Four-Fifths ratio, offer-policy check) |
| **Eligibility** | `POST /eligibility/publish` | TPO | Publish versioned JSON-Logic rule + log to SHA-256 `audit_log` |
| **T&P Admin** | `GET /tpo/dashboard` | TPO | 6 KPIs, 6-mo readiness forecast, cohort heatmap (`SQL 60%->25%`, `Docker 40% vs 10%`), HITL queue, audit chain |
| **T&P Admin** | `POST /tpo/hitl/{id}/decide` | TPO | Approve or Override an AI agent proposal (`APPROVED` / `OVERRIDDEN`) + hash-chained audit log |
| **T&P Admin** | `POST /tpo/agents/run-gap-profiler` | TPO | Trigger Industry Skill-Gap Profiler LangGraph agent (writes to HITL queue only) |
| **T&P Admin** | `GET /tpo/audit/verify` | TPO | Recompute entire SHA-256 hash chain and return `{ valid: true, entries_checked: N }` |
| **Recruiter** | `POST /recruiters/search` | Recruiter | Officer-approved verified-skill search with `blind_mode: true/false` + explainable match reason codes |
| **Recruiter** | `POST /recruiters/feedback` | Recruiter | Log structured interview feedback (feeds Company Playbooks & T&P gap profiler) |
| **Privacy** | `GET /privacy/consents` | Student | View granular DPDP consent toggles, under-18 status, and data-sharing log |
| **Privacy** | `POST /privacy/consents/{scope}/toggle` | Student | Grant or immediately revoke consent (e.g., GitHub read-only OAuth) |
| **Exports** | `GET /exports/naac-nirf?format=pdf\|xlsx` | TPO | 1-Click NAAC/NIRF accreditation report download |

---

## 7. Frontend UI/UX Architecture (Next.js App Router)

### 7.1 Visual Design Tokens (Matched to Final Pitch Deck Dashboard)

- **Canvas Background:** `#0B1120` (Deep Slate Navy)
- **Card Surface:** `#111827` with `1px solid #1F2937` border and `rounded-xl`
- **Primary Brand Accent:** `#F59E0B` (VeriPlace Amber — CTAs, active tabs, sliders)
- **Semantic Status Colors:**
  - Verified / Pass (`>= 0.80`): `#10B981` (Emerald)
  - Warning / Gap / At-Risk: `#EF4444` (Rose Red) and `#F59E0B` (Amber)
  - Info / Evidence / Sandbox: `#38BDF8` (Sky Blue)
- **Typography:** `Inter` (UI) + `JetBrains Mono` (SHA-256 hashes, AST code editor, JSON-Logic previews)

### 7.2 Portals and Page Layouts

See Section 12.

---

## 8. Grounded Demo Seed Data (`apps/api/app/scripts/seed_demo.py`)

The seed script must be idempotent and populate these exact records:

- **Tenant A:** `VPPCOE & VA, Mumbai` (`320` synthetic students across `CSE`, `IT`, `EXTC`, `MECH`, `POLYTECHNIC`).
- **Tenant B:** `Demo Engineering College B` (`20` students — used strictly to prove PostgreSQL RLS cross-tenant isolation returns `0` rows across tenants).
- **Flagship Student:** **Rahul Sharma** (`CSE`, CGPA `7.40`, `0` active backlogs, `200` LeetCode solved, `5` projects, Mock Drive Aptitude `21/30`, Machine Test `12/20`, `Python: VERIFIED`, `REST APIs: VERIFIED`, `SQL: EVIDENCE_LINKED` [weak], `Docker: CLAIMED`).
- **Minor Student (DPDP Demo):** **Aarav Kulkarni** (`POLYTECHNIC`, age `17`, `is_minor = true`, `parental_consent_verified = false`, `behavioral_tracking_blocked = true`).
- **Cohort Aggregates:** Seed student skills and historical workshop snapshots so the dashboard renders exact PS03 benchmarks:
  - SQL weakness: `60%` pre-workshop -> `25%` post-workshop
  - Docker: `40%` of seeded JDs require Docker, `10%` (`32/320`) of batch verified
  - Forecast placement rate: `68.0%` with `45` at-risk students pending HITL review
- **3 Seeded Company Playbooks & Drives:**
  1. `FinStack Systems` — Backend Engineer (`DREAM`, `12.0 LPA`, requires `CGPA >= 7.0`, `0 backlogs`, `Verified SQL`)
  2. `CloudNova Labs` — DevOps / Cloud Intern (`STANDARD`, `6.5 LPA`, requires `Verified Docker`)
  3. `QuantEdge India` — SDE-1 (`SUPER_DREAM`, `18.0 LPA`, requires `CGPA >= 7.5`, `Verified Python`, `Verified SQL`)
- **2 Pending HITL Proposals:**
  1. `Schedule Pre-Season Docker Bootcamp (CSE & IT)` — Industry Gap Profiler (`40%` JD demand vs `10%` batch verified)
  2. `Confirm 45 At-Risk Student Mentorship Flags` — Predictive Placement Analytics (`6-month forecast: 68.0%`)

---

## 9. Automated Verification Test Suite (`apps/api/tests/`)

Antigravity must implement and pass all 8 tests via `pytest -v`:

1. `test_rls_cross_tenant_isolation`: Connect as `veriplace_app`, set `app.current_tenant_id = Tenant A`, query `students`, assert `0` rows from Tenant B are returned; attempt cross-tenant `INSERT` and assert PostgreSQL RLS blocks it.
2. `test_no_verified_skill_without_evidence`: Attempt to insert/update a `student_skills` row to `state='VERIFIED'` with `primary_evidence_id=NULL`; assert DB `CHECK` constraint raises `IntegrityError`.
3. `test_zero_ai_code_detector_penalty`: Verify AST verification scoring uses only unit-test pass rate + micro-defense completeness and contains zero AI-detection penalty terms.
4. `test_rule_simulator_four_fifths_and_offer_tiers`: Run `POST /eligibility/simulate` with an intentionally skewed cutoff and assert `four_fifths_pass == False` with exact ratio `< 0.80`; test `SUPER_DREAM` holder blocked from `STANDARD` drive and `STANDARD` holder allowed to upgrade to `DREAM` at `>= 1.5x` CTC.
5. `test_counterfactual_recourse_minimal_flips`: Evaluate Rahul Sharma against `FinStack Systems` (requires `Verified SQL`); assert counterfactual engine returns exact actionable flip `"Verify SQL"` with learning path link and excludes immutable attributes.
6. `test_hitl_blocks_autonomous_mutation`: Run `IndustryGapProfilerAgent`; assert a `PENDING` row appears in `hitl_proposals` and no live `drives` or `students.at_risk_flag` rows are mutated until `POST /tpo/hitl/{id}/decide` is called by `TPO_OFFICER`.
7. `test_dpdp_minor_consent_and_tracking_block`: Query `Aarav Kulkarni` (`is_minor=True`); assert `behavioral_tracking_blocked == True` and recruiter discovery excludes him while `parental_consent_verified == False`.
8. `test_audit_log_hash_chain_tamper_detection`: Append 3 audit events, assert `verify_chain()` returns `True`, attempt `UPDATE audit_log` and assert PostgreSQL immutability trigger raises an error.

---

## 10. Antigravity Phased Execution Plan & 4-Person 36-Hour Split

### 10.1 Phased Build Order (Give One Phase at a Time to Antigravity)

| Phase | Target Hours | Deliverables | Done-When Gate |
| :--- | :--- | :--- | :--- |
| **Phase 1: Infra, DB & RLS** | Hrs 0–4 | `docker-compose.yml` (Postgres 16 + Redis 7), `init_rls.sql`, Alembic schema, RLS middleware, `audit.py`, `seed_demo.py` | `docker compose up -d`, migrations apply, `seed_demo.py` runs, `test_rls_isolation.py` & `test_audit_chain.py` PASS |
| **Phase 2: Deterministic Core** | Hrs 4–10 | JSON-Logic engine, Dream/Super-Dream offer policy, Pre-Publish Rule Simulator, Four-Fifths fairness, Counterfactual Recourse solver | `test_eligibility_and_recourse.py` PASS; `POST /eligibility/simulate` returns live counts in `< 100ms` |
| **Phase 3: AST Sandbox & Skill Graph** | Hrs 10–16 | Tree-sitter extractor, randomized mutation runner, 60s micro-defense, W3C VC minter, 5-state machine, Faculty co-sign, DPDP consent endpoints | `test_ast_sandbox.py` plus the evidence, DPDP and AI-penalty tests in `test_invariants.py` PASS; passing a mutation upgrades Rahul's `SQL` to `VERIFIED` with W3C VC JSON |
| **Phase 4: ML Predictor, Mock Drive & HITL Agents** | Hrs 16–22 | Two-Phase Readiness Predictor (`LightGBM + SHAP`), 3-Round Mock Drive API, LangGraph agents writing to `hitl_proposals`, NAAC/NIRF PDF+XLSX exporter | All 8 pytest tests PASS; `/exports/naac-nirf` downloads valid PDF and Excel workbook |
| **Phase 5: Next.js 3-Portal Frontend** | Hrs 22–32 | T&P Officer Command Center (live Rule Simulator + Recharts + HITL + Audit), Student Portal (Skill Graph + AST IDE + Counterfactuals + Mock Drive + Privacy), Recruiter Blind Discovery | All 3 portals connected to live FastAPI backend; zero console errors; visual parity with pitch deck mockup |
| **Phase 6: Live Demo Hardening** | Hrs 32–36 | End-to-end smoke script, offline `MOCK_LLM=true` verification, 4-minute judge demo rehearsal, GitHub README | Full 4-minute demo runs start-to-finish with zero errors |

### 10.2 Team Kachuaa 4-Person Parallel Split (Round 2)

| Member | Primary Ownership |
| :--- | :--- |
| **Aditya Vartak** | PostgreSQL 16 RLS, `init_rls.sql`, SHA-256 audit log, JSON-Logic Eligibility Engine, Pre-Publish Rule Simulator, Dream/Super-Dream Policy, Counterfactual Recourse, DPDP Consent Vault, `pytest` invariant suite |
| **Aarya Gorivale** | Tree-sitter AST Fork-and-Mutate sandbox, W3C VC minter, 3-Round Mock Drive backend, Two-Phase LightGBM + SHAP Readiness Predictor, LangGraph HITL agents & Company Playbooks |
| **Nishit Rathod** | Next.js Student Workspace (5-State Skill Graph, AST Sandbox IDE, "How to Become Eligible" cards, Mock Drive UI, DPDP Privacy Center) + Recruiter Blind Discovery Workspace |
| **Tanish Gothi** | Next.js T&P Command Center (Recharts Cohort Heatmap, interactive Rule Simulator UI, HITL Approval Queue, Audit Chain verifier, Clash-Free Calendar, 1-Click NAAC/NIRF Export UI) + Demo orchestration |

### 10.3 4-Minute Live Judge Demo Script (End-to-End Proof)

1. **0:00–1:00 — T&P Command Center (`/tpo`):** Show the 68.0% 6-month forecast, SQL `60% -> 25%` improvement, and Docker `40% vs 10%` gap. Drag the **Pre-Publish Rule Simulator** CGPA slider to `8.0` -> watch Four-Fifths drop below `0.80` (red warning) -> adjust to `7.0` (`PASS 0.86`) -> click **Publish** and verify the new SHA-256 hash in the Audit Trail. Approve the pending Docker Bootcamp in the **HITL Queue**.
2. **1:00–2:15 — Student Closed Loop (`/student`):** Switch to **Rahul Sharma**. Show he is `Ineligible` for `FinStack Systems` (`12 LPA Dream`), click his **"How to Become Eligible"** card (`Verify SQL to unlock N drives`), launch the **AST Fork-and-Mutate Sandbox**, pass the unit tests + 60s defense -> watch `SQL` flip to `VERIFIED` with a minted **W3C Verifiable Credential** and his eligibility flip to `Eligible`.
3. **2:15–3:00 — Recruiter Blind Mode (`/recruiter`):** Toggle **Skills-First Blind Discovery Mode** -> search `Verified Python + Verified SQL` -> show Rahul appearing as an anonymized candidate with explainable evidence reason codes.
4. **3:00–4:00 — Governance Proof:** Click **1-Click NAAC/NIRF Export** (show generated Excel/PDF), show Aarav Kulkarni's DPDP under-18 parental-consent lock, and run `pytest apps/api/tests/test_rls_isolation.py` live in the terminal to prove zero cross-tenant leaks.

---

## 11. v4.1 Improvements (these override Sections 1–10 where they differ)

`P0` = fix before the demo, `P1` = should do, `P2` = if time remains.

### 11.1 Security and correctness

| ID | Pri | Problem in v4.0 | Required change | Done when |
| :--- | :--- | :--- | :--- | :--- |
| S1 | P0 | `/auth/demo-login` is public and can issue a T&P token | Enable only when `DEMO_MODE=true`; return 404 otherwise; short token expiry | Test: 404 with flag off |
| S2 | P0 | RLS separates colleges, not students inside one college | Add object-level checks: a student reads only their own rows; recruiters get only serialized, consented fields | Test: Student A cannot read Student B |
| S3 | P0 | A local subprocess is not real isolation, even with a timeout | Run untrusted code in Docker (`--network none`, read-only, non-root, memory/CPU/PID limits). `local_isolated` runs only seeded demo code and gets no secrets in its environment | Test: network, file and env access fail |
| S4 | P0 | RLS on `users` blocks login, because the tenant is not yet known | Look up login email through one narrow `SECURITY DEFINER` function | Login works as `veriplace_app` |
| S5 | P1 | Foreign keys can point across tenants; `tenants` has no policy | Use composite keys `(tenant_id, id)`; add a policy for `tenants` | Cross-tenant insert fails |
| S6 | P0 | `VERIFIED` only checks that some evidence ID exists | Evidence FK must match the same tenant, student and skill | Another student's evidence is rejected |
| S7 | P1 | Expired skills can still read as `VERIFIED` | Treat `expires_at < now()` as `EXPIRED` in every query and engine | Expired skill fails eligibility |
| S8 | P0 | Concurrent writes can fork the audit chain | One chain per tenant; take an advisory lock before appending | 50 parallel writes give a valid chain |
| S9 | P1 | A row trigger does not stop `TRUNCATE` or an admin | `REVOKE UPDATE, DELETE, TRUNCATE` from the app role; save the latest hash outside the table | As admin, alter a row on a test copy; verify returns false |
| S10 | P1 | W3C VC has no stated key or revocation | Sign with Ed25519; add a verify endpoint and revoked flag | Edited credential fails verification |

### 11.2 Logic, fairness and privacy

| ID | Pri | Problem | Required change |
| :--- | :--- | :--- | :--- |
| L1 | P0 | Keystroke/paste tracking conflicts with the minor tracking block | Never load the tracker for minors; for adults require consent |
| L2 | P0 | Blind mode leaks identity through GitHub and credential links | Show redacted proof summaries until the candidate is shortlisted and has consented |
| L3 | P0 | Groups under 5 are skipped, and zero selections are undefined | Show `INSUFFICIENT DATA` or `NO ONE QUALIFIES`, never `PASS` |
| L4 | P0 | Demo cites ratios 0.86 and 0.89 that the seed may not produce | Use a fixed random seed; display only computed values; assert them in a test |
| L5 | P0 | "Unlock 4 Backend drives", but only 3 drives are seeded and SQL alone unlocks only FinStack | Compute the count live |
| L6 | P1 | A LightGBM badge can appear without a trained model | Badge shows the engine actually used; label synthetic training data; exclude gender and category as features |
| L7 | P1 | `is_minor` is stored once and goes stale | Recompute from `date_of_birth` at login and daily |
| L8 | P1 | DPDP compliance is claimed flatly | Say "designed for DPDP Act 2023 / Rules 2025". Core obligations, including children's data, are scheduled from May 2027, and educational institutions have some conditional exemptions. Get legal review before real use |

### 11.3 Missing features and build plan

- **P0, appeals:** add `GET /tpo/appeals` and `POST /tpo/appeals/{id}/decide`.
- **P0, drives:** add `GET /drives`, `POST /drives`, `GET /drives/{id}` (the calendar and publish flow need them).
- **P1, faculty:** add `FACULTY` to demo login, plus `GET /faculty/cosign-queue`.
- **P1, notifications:** drive published, appeal decided, skill expiring.
- **P0, phase gate:** Phase 3 requires `test_invariants.py`, which includes the HITL agent test built in Phase 4. Run only the evidence, DPDP and AI-penalty tests in Phase 3.
- **P0, scope:** 36 hours is tight. Build in this order:
  - **Must:** RLS, audit log, eligibility, simulator, counterfactual, one AST challenge, T&P and Student screens.
  - **Should:** HITL agents, recruiter blind search, exports.
  - **Stretch:** LightGBM, AI interview, W3C signing, Redis, Judge0.
- Cut features are hidden from the UI, never shown as dead buttons.

---

## 12. Front-End Layout Specification (replaces Section 7.2)

### 12.1 Design rules
- Keep the dark theme. Amber `#F59E0B` is for primary actions and the active page only. Warnings use orange `#FB923C`, failures `#EF4444`, passes `#10B981`, info `#38BDF8`.
- Text `#F9FAFB`, secondary text `#9CA3AF`. Status always has an icon and a word, not colour alone.
- Spacing steps: 4, 8, 12, 16, 24, 32. Cards `rounded-xl`, padding 24. Body 14px, page title 24px.
- One primary button per page or panel.

### 12.2 Sitemap

```text
/                      Landing
/login                 Demo role cards
/tpo                   Overview
/tpo/drives            Drive list + calendar
/tpo/drives/[id]       Rule simulator + publish
/tpo/students          Student table
/tpo/approvals         HITL proposals | Appeals (tabs)
/tpo/audit             Audit trail
/tpo/reports           NAAC / NIRF export
/student               Home
/student/skills        Skill graph + credentials
/student/drives        Eligible | Not yet eligible (tabs)
/student/verify        Sandbox
/student/mock-drive    Mock drive
/student/privacy       Consent centre
/recruiter             Blind search
/recruiter/shortlist   Shortlist + feedback
/faculty               Co-sign queue
```

### 12.3 App shell (every signed-in page)

```text
+------------+---------------------------------------------+
| VeriPlace  | Breadcrumb          College | Bell | Profile|
|            +---------------------------------------------+
| Overview   | Page title                 [Primary action] |
| Drives     | One-line description                        |
| Students   |---------------------------------------------|
| Approvals  | Content: 12-column grid, max width 1280px   |
| Audit      |                                             |
| Reports    |                                             |
+------------+---------------------------------------------+
```
Sidebar 240px. It collapses to icons below 1024px and becomes a drawer below 768px. The demo role switcher sits in the Profile menu and shows only in demo mode.

### 12.4 Page layouts

**Landing `/`**
```text
Logo                                          [Try the demo]
Headline: Placements backed by proof
Subline + [Try the demo] [How it works]
[ Verified skills ] [ Fair rules ] [ Human approval ]
Steps: Claim -> Prove -> Verify -> Match
Footer: team, hackathon, privacy note
```

**T&P Overview `/tpo`**
```text
[Forecast] [Verified coverage] [At-risk] [Fairness ratio]
[ Skill gap vs demand chart (8 cols) ][ Needs action (4) ]
[ Upcoming drives table (8) ][ Recent audit entries (4)  ]
```

**Rule Simulator `/tpo/drives/[id]`**
```text
Drive name | Tier | CTC | Status
[ Rules (4 cols)     ][ Live result (8 cols)             ]
[ CGPA slider        ][ Qualified | Excluded | 4/5 ratio ]
[ Backlogs           ][ Breakdown by gender/category/branch]
[ Required skills    ][ Who is excluded and why          ]
[ Offer policy       ][                                  ]
Sticky footer:             [Save draft] [Publish rule]
```
Publish opens a confirmation showing the counts and ratio. A failing ratio requires a written reason.

**Students / Audit / Approvals:** search and filters on top, table below, row click opens a right-side drawer. Approve and Override ask for a note. Audit has `Verify chain`.

**Student Home `/student`**
```text
Name | Branch | CGPA | Offer status         [Resume PDF]
[ Next best action: Verify SQL -> unlocks N drives ]
[ Readiness + factors (6) ][ Upcoming drives (6)   ]
[ Skill summary (6)       ][ Latest mock result (6)]
```

**Skills `/student/skills`:** filter pills by state, 3-column cards (name, state, evidence, days to expiry, one action). Click opens evidence and credential.

**Sandbox `/student/verify`** (full width, sidebar hidden)
```text
Skill: SQL        Step 1 Task -> 2 Code -> 3 Defend     09:42
[ Task + rules (35%) ][ Editor (65%)                  ]
[                    ][ Test results                  ]
                                     [Run] [Submit]
```
The server owns the timer, code autosaves, and leaving asks for confirmation. For SQL, ship a SQL query challenge run on a throwaway database (the v4.0 sandbox covers only Python and JS, but the demo verifies SQL).

**Recruiter `/recruiter`**
```text
[Search skills........]              Blind mode: ON
[ Filters (3) ][ Candidate cards (9): ID, verified      ]
[             ][ skills, match reasons, [Shortlist]     ]
```

### 12.5 Page-to-page flows
1. **T&P:** Overview -> Drives -> Drive simulator -> Confirm -> Audit entry.
2. **Student:** Home -> Not-yet-eligible drive -> Verify -> Result -> Updated skill -> Eligible drive.
3. **Recruiter:** Search -> Candidate drawer -> Shortlist -> Feedback.

Breadcrumbs on every nested page. Browser Back works. Filters and tabs live in the URL.

### 12.6 Error-proofing (required on every page)

| State | What the user sees |
| :--- | :--- |
| Loading | Skeleton in the shape of the content |
| Empty | Plain explanation and one next action |
| API failure | Message and `Retry`; typed input is kept |
| 401 / 403 | Redirect to login / "No access" page |
| 404 | Not-found page with a link home |
| Submitting | Button disabled with spinner; no double submit |
| Invalid input | Message under the field |

- Add `loading.tsx`, `error.tsx` and `not-found.tsx` for each portal.
- Shared components: `AppShell`, `PageHeader`, `KpiCard`, `DataTable`, `StatusPill`, `Drawer`, `ConfirmDialog`, `EmptyState`, `ErrorState`.
- Generate API types from FastAPI's OpenAPI schema.
- Debounce simulator input by 300ms and ignore stale responses.
- Keyboard access, visible focus, chart text summaries.

### 12.7 Front-end release check
- [ ] `tsc --noEmit`, `eslint` and `next build` pass
- [ ] Playwright runs all three flows in 12.5 with no console errors
- [ ] Checked at 375px, 768px and 1440px
- [ ] Each page tested with the API stopped
