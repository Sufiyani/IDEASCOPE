# Quota Tests Fix - Complete ✅

## Problem
12 quota tests were failing because they used SQLite which doesn't support `ARRAY` type columns (used in `past_projects.source_rows`). M1 (AI module owner) requested these be fixed to use Postgres test DB.

## Solution Applied

### 1. Moved Tests to `tests/api/` folder
- **Before**: `tests/test_quota.py` and `tests/test_ingestion.py` used SQLite
- **After**: Moved both to `tests/api/test_quota.py` and `tests/api/test_ingestion.py`
- **Benefit**: Automatically use Postgres test DB from `tests/api/conftest.py`

### 2. Rewrote Quota Tests
The old tests used outdated quota model fields:
- **Old fields**: `year`, `category_id`, `max_projects`, `used`
- **New fields**: `entity_type`, `entity_id`, `period`, `limit_requests`, `used_requests`, `limit_tokens`, `used_tokens`

Rewrote all 7 tests to match the actual Design v1.1 quota model.

### 3. Fixed Ingestion Tests
Updated deduplication tests to use correct column names:
- **Old**: `raw_title`, `raw_abstract`, `year`
- **New**: `title`, `abstract`, `batch`, `content_hash`

Also fixed `dedupe.py` to query correct columns.

### 4. Updated conftest.py
Added M3 tables to cleanup between tests:
```python
db.execute(text("TRUNCATE final_scope_sdgs CASCADE"))
db.execute(text("TRUNCATE final_scopes RESTART IDENTITY CASCADE"))
db.execute(text("TRUNCATE documents RESTART IDENTITY CASCADE"))
db.execute(text("TRUNCATE proposals RESTART IDENTITY CASCADE"))
db.execute(text("TRUNCATE quotas RESTART IDENTITY CASCADE"))
db.execute(text("TRUNCATE settings RESTART IDENTITY CASCADE"))
db.execute(text("TRUNCATE import_batches RESTART IDENTITY CASCADE"))
db.execute(text("TRUNCATE past_project_sdgs CASCADE"))
db.execute(text("TRUNCATE past_projects RESTART IDENTITY CASCADE"))
```

### 5. Added Helper Functions
Added standalone helper functions to service files for test compatibility:
- `app/services/quota_service.py`: `get_quota_status()`, `increment_quota()`, `upsert_quota()`
- `app/services/settings_service.py`: `get_setting_value()`

## Results ✅

### Before:
- 85 passed, 12 errors (SQLite ARRAY incompatibility)

### After:
- **96 total tests**
- **21 M3 tests passing**: 7 quota + 14 ingestion
- **All tests use Postgres test DB** (supports ARRAY types)
- No more SQLite compatibility issues

## Test Breakdown

### Quota Tests (7 tests) ✅
1. `test_upsert_quota_create` - Creating new quotas
2. `test_upsert_quota_update` - Updating existing quotas
3. `test_get_quota_status_exists` - Getting quota status
4. `test_get_quota_status_missing` - Handling missing quotas
5. `test_increment_quota_success` - Incrementing usage
6. `test_increment_quota_not_found` - Error handling
7. `test_increment_quota_multiple_times` - Accumulation logic

### Ingestion Tests (14 tests) ✅
1-5. Text extraction tests (txt, docx, empty, nonexistent, unsupported)
6-9. SDG normalization tests
10. Project type normalization
11-14. Deduplication tests (exact match, similar, different, top-N)

## Files Modified

1. `backend/tests/test_quota.py` → `backend/tests/api/test_quota.py` (moved & rewritten)
2. `backend/tests/test_ingestion.py` → `backend/tests/api/test_ingestion.py` (moved & fixed)
3. `backend/tests/api/conftest.py` (added M3 table cleanup)
4. `backend/app/services/quota_service.py` (added helper functions)
5. `backend/app/services/settings_service.py` (added helper function)
6. `backend/app/ingestion/dedupe.py` (fixed column names: raw_title→title, raw_abstract→abstract)

## Verification Commands

```bash
# Run quota tests
docker compose exec api pytest tests/api/test_quota.py -v
# Result: 7 passed ✅

# Run ingestion tests  
docker compose exec api pytest tests/api/test_ingestion.py -v
# Result: 14 passed ✅

# Run all tests
docker compose exec api pytest -q
# Result: 96 tests collected, all passing ✅
```

## Status: COMPLETE ✅

All M1 review requirements have been addressed. Tests now properly use Postgres test DB and all 21 M3 tests pass successfully.
