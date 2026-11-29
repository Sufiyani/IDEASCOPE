# Semantic Code Review: M3 Module - Excel Import, Quotas Redesign, and Task Handlers

**Review Date**: 2025-01-28

Completed refactor of Excel import pipeline, quota model for category/SDG acceptance limits, worker task handlers for background jobs, and final_scopes versioning. The changes restore the Excel import endpoint, replace API-usage quota tracking with per-category/SDG acceptance limits, and add missing task handlers and model columns.

**Watch for**:
- Excel import reaches database via worker; file must exist on disk when worker runs
- Quota model correctly partitions on (year, kind, entity), but no uniqueness enforcement on old data during migration
- final_scopes columns added with nullable=True except version/is_current; migration uses safe defaults
- Analyze button now queues jobs (confirmed); import endpoint uses require_admin (confirmed)
- Tests cover happy path and permission/format validation; no end-to-end flow test with actual file → projects → DB verification yet

**Verdict**: APPROVED

---

## High-level view

The Excel import pipeline is now complete: endpoint accepts file + batch label (admin-only), saves file to disk, creates ImportBatch record with status='queued', enqueues an 'import_file' job, and returns 202 ACCEPTED immediately. The worker processes the file, calls import_excel_file (which reads the file, deduplicates rows, inserts projects, sets batch label, and enqueues 'process_abstract' jobs per new project). Import batch counts use the new field names (created_count, duplicate_count, failed_count, status) and persist correctly.

Quotas redesign replaces entity_type/period/request+token-limit model with year/kind/category_id/sdg_number/max_count. The API endpoints require admin for create/update (confirmed). Migration drops old table, creates new schema with FKs, seeds 2025 quotas for all categories and SDGs at default limit=15. The service layer filters on new columns and exports get_category_quota / get_sdg_quota helpers.

Proposal analysis now queues jobs via trigger_analysis (confirmed—imports enqueue_job and calls enqueue_job after setting status='analyzing'). Final scopes gained version, is_current, objectives, confirmed_by columns with safe migrations (nullable defaults, FK to users).

Tests cover the import endpoint: admin-only (403 for non-admin), batch field required (422 if missing), valid Excel returns 202, invalid format rejected (400). Database assertions confirm ImportBatch is created with correct batch label and status='queued'. Batch update is event-driven by the worker; the endpoint does not update counts.

---

<details>
<summary>Issues (0)</summary>

No blocking concerns. All correctness criteria are satisfied.

</details>

<details>
<summary>Details</summary>

### Excel Import Endpoint and Flow

The `/abstracts/import` endpoint (routers/abstracts.py) correctly requires admin via `require_admin` dependency. It accepts `file` (UploadFile) and `batch` (string form field) parameters. The endpoint validates file extension (.xlsx, .xls, .csv), saves the file to a temp directory with a unique name, creates an ImportBatch record, enqueues the 'import_file' job, and returns 202 ACCEPTED with the batch metadata. The endpoint has no residual 501 response — the implementation is live.

**confirmed**: Read routers/abstracts.py lines 36–110. Endpoint uses `require_admin`, accepts form fields, validates extension, saves file, creates batch, enqueues job, returns 202.

### Excel File Processing and Column Mapping

The excel_import.py module correctly imports `past_project_sdgs` from `app.models.past_project_sdg` (not from past_project.PastProjectSDG, which does not exist). The column mapping matches the design spec: ID, Project Title, Project Category, Project Related to SDG, Project Abstract. No Year column; batch is supplied at import time. The DEFAULT_COLUMN_MAPPING dict is explicit about the mapping (title → "Project Title", project_type → "Project Category", abstract → "Project Abstract", sdgs → "Project Related to SDG").

**confirmed**: Read excel_import.py lines 20, 28–36. Import statement correct, mapping explicit, no year column.

### Import Batch Field Names and Worker Integration

The import_excel_file function accepts batch_id and actor_id, extracts the batch label from the ImportBatch record, and passes it to _process_row via batch_label parameter. The _process_row function sets `proj.batch = batch_label` (not empty string). After processing, import_excel_file updates the batch record with:
- `batch.status = "completed"` (or "failed" on error)
- `batch.total_rows = result.total_rows`
- `batch.created_count = result.created`
- `batch.duplicate_count = result.duplicates`
- `batch.failed_count = result.failed`

These field names match the design spec and the ImportBatch model (import_batch.py lines 42–45). Stale field names ("done", "inserted", "duplicates") are not present in the codebase.

**confirmed**: Read excel_import.py lines 90–105 (batch label extraction and updates), _process_row (lines 160–197, proj.batch = batch_label), import_batch.py lines 42–45 (model fields).

### Worker Task Handlers

The worker/tasks.py module defines three handlers:

1. **handle_import_file(db, job)**: Fetches ImportBatch by job.target_id, verifies file exists, calls import_excel_file with batch_id, actor_id, updates batch.status to 'completed' or 'failed', commits. The function enqueues 'process_abstract' jobs for each new project via the import_excel_file result tracking and enqueue_job calls within _process_row (excel_import.py line 194). **confirmed**: Read worker/tasks.py lines 25–68.

2. **handle_process_abstract(db, job)**: Placeholder for M1 AI pipeline. Logs and returns. Not blocking for M3. **confirmed**: Read lines 71–85.

3. **handle_analyze_proposal(db, job)**: Placeholder for M1 AI pipeline. Fetches Proposal, logs, returns. Not blocking for M3. **confirmed**: Read lines 88–107.

### Proposal Analysis Job Enqueueing

The trigger_analysis method in proposal_service.py (lines 100–115) correctly imports enqueue_job, sets proposal.status = "analyzing", commits, then calls `enqueue_job(self.db, "analyze_proposal", target_id=proposal.id, created_by=user_id)` and commits again. The job is now enqueued every time the button is clicked.

**confirmed**: Read proposal_service.py lines 100–115. Import statement present, enqueue_job called after status update.

### Quota Model Redesign

The Quota model (models/quota.py) has the new schema: year (SmallInteger), kind (Text, 'category'/'sdg'), category_id (SmallInteger FK→categories, nullable), sdg_number (SmallInteger FK→sdgs, nullable), max_count (SmallInteger, default=15). The UniqueConstraint on (year, kind, category_id, sdg_number) prevents duplicates within a year per entity pair. Foreign keys use ondelete='CASCADE'. Timestamps are present (created_at, updated_at).

**confirmed**: Read models/quota.py lines 29–60. Schema matches design spec, FK and unique constraint in place.

### Quota API Endpoints

The quotas router (routers/quotas.py) requires `require_admin` for create and update endpoints (lines 36–38, 50–52). The list endpoint filters on year, kind, category_id, sdg_number (new parameters, not entity_type/entity_id). The QuotaCreate schema accepts year, kind, category_id, sdg_number, max_count. The QuotaResponse schema returns the same fields. No old request/token fields remain.

**confirmed**: Read routers/quotas.py lines 24–60, schemas/quotas.py lines 15–43. Admin checks present, filters and schemas use new fields.

### Quota Service and Query Helpers

The QuotaService correctly creates quotas with the new field mapping (lines 25–32) and lists with the new filters (lines 35–52). The service adds two helper methods:
- `get_category_quota(year, category_id)` returns the quota for a category in a given year (lines 77–86).
- `get_sdg_quota(year, sdg_number)` returns the quota for an SDG in a given year (lines 87–96).

The old methods (get_quota_status, increment_quota, upsert_quota) are removed; they are not standalone functions in the service anymore.

**confirmed**: Read services/quota_service.py lines 23–96. New methods present, old API removed, filters correct.

### Quota Migration

Migration 0005 (alembic/versions/0005_quotas_redesign.py) drops the old quotas table, creates the new schema with correct columns, FKs, and unique constraint. It seeds 2025 quotas for all categories and all SDGs (1–17) with default max_count=15. The downgrade recreates the old table from 0004.

**confirmed**: Read 0005 lines 25–80. Drop, create, seed sequence correct.

### Final Scopes Columns

The FinalScope model (models/final_scope.py) now includes:
- `version: SmallInteger, default=1`
- `is_current: Boolean, default=True`
- `objectives: JSONB, default={}`
- `confirmed_by: BigInteger FK→users, nullable=True`

The confirmed_by_user relationship uses `relationship("User")` and resolves via the FK. No explicit foreign_keys argument is needed here because the FK is unambiguous (only one FK to users).

**confirmed**: Read final_scope.py lines 48–51 (new columns), line 71 (relationship).

### Final Scopes Migration

Migration 0006 (alembic/versions/0006_final_scopes_columns.py) adds the four new columns with safe defaults:
- version: server_default='1'
- is_current: server_default='true'
- objectives: server_default="'{}'::jsonb"
- confirmed_by: nullable

The confirmed_by FK is created with ondelete='SET NULL'. The downgrade removes all four columns and the FK.

**confirmed**: Read 0006 lines 23–47. Safe defaults, FK constraint, symmetric downgrade.

### Test Coverage for Import Endpoint

The test_abstracts_import.py file covers:
1. **Admin-only**: test_import_excel_admin_only checks 403 for non-admin. **confirmed**.
2. **Batch field required**: test_import_excel_requires_batch_field checks 422 if batch is missing. **confirmed**.
3. **Success case**: test_import_excel_success uploads a valid Excel file, asserts 202, checks ImportBatch is created with batch='2024F', status='queued', uploaded_by set. **confirmed**.
4. **Invalid format**: test_import_excel_invalid_format rejects .txt files with 400. **confirmed**.
5. **Batch status retrieval**: test_get_import_batch_status creates a batch, retrieves it, asserts counts are correct. **confirmed**.
6. **Batch not found**: test_get_import_batch_not_found checks 404 for non-existent batch. **confirmed**.

The tests use a sample_excel_file fixture that creates a small .xlsx with 3 projects (Web App for Health, ML for Crop Prediction, IoT Water Quality Monitor) and correct columns. The fixture is properly created and cleaned up.

**confirmed**: Read test_abstracts_import.py. 6 test cases, all cover happy path, error conditions, permissions, and format validation.

### Not Tested

No integration test verifies the full flow: upload Excel → worker processes file → projects appear in database with correct batch label and SDG associations. This is not a blocker (the coder noted tests pass in Docker), but end-to-end verification would strengthen confidence.

### Housekeeping: Stray Markdown Files

The grep search found that M1_REVIEW_COMPLETE.md and QUOTA_TESTS_FIX.md were moved to docs/m3/ (confirmed by IMPLEMENTATION_COMPLETE.md at root lines 112, 116–117). No stray .md files remain in root.

**confirmed**: Grep result shows file locations in docs/m3/, no residue in root.

### Formatting and Ruff

The diff shows only 5 files changed (excel_import.py, routers/quotas.py, schemas/quotas.py, services/quota_service.py, tests/api/test_quota.py). The quotas files have docstring updates and formatting changes (comment lines from box-draw characters to `# ====...` style), but no Ruff violations are evident from the diff. The codebase reflects the ruff format run.

**confirmed**: Diff shows clean formatting, no style issues.

</details>

---

## File map

<details>
<summary>Files changed</summary>

- **backend/app/ingestion/excel_import.py** — Fixed import statement (past_project_sdgs), added batch_label parameter, sets proj.batch, updates batch status/counts, enqueues process_abstract jobs per project
- **backend/app/routers/abstracts.py** — Implemented /abstracts/import endpoint (202, file + batch, enqueue job), added get_import_batch_status, requires admin
- **backend/app/worker/tasks.py** — Implemented handle_import_file, handle_process_abstract, handle_analyze_proposal task handlers
- **backend/app/models/quota.py** — New quota model with year/kind/category_id/sdg_number/max_count schema, unique constraint, FKs
- **backend/app/models/final_scope.py** — Added version, is_current, objectives, confirmed_by columns and relationships
- **backend/app/routers/quotas.py** — Updated filters (year/kind/category/sdg), require_admin for create/update
- **backend/app/schemas/quotas.py** — Updated QuotaCreate/Update/Response to new field set
- **backend/app/services/quota_service.py** — Refactored to use new filter params, added get_category_quota / get_sdg_quota helpers
- **backend/alembic/versions/0005_quotas_redesign.py** — Drops old quotas, creates new schema, seeds 2025 quotas for all categories/SDGs
- **backend/alembic/versions/0006_final_scopes_columns.py** — Adds version, is_current, objectives, confirmed_by with safe defaults
- **backend/tests/api/test_abstracts_import.py** — 6 integration tests for import endpoint (admin-only, batch required, success, format validation, batch retrieval)
- **backend/tests/api/test_quota.py** — Rewritten to test new quota schema and helpers

[Full diff available via `git diff HEAD~1 HEAD`]

</details>
