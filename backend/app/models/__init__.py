"""
IdeaScope – SQLAlchemy model registry.
Import all models here so Alembic autogenerate can discover them.
"""

# ── Member 2 models ──────────────────────────────────────────────────────────
# ── Member 1 models (AI) ─────────────────────────────────────────────────────
from app.models.ai import (  # noqa: F401
    Analysis,
    LLMUsageRow,
    PastProjectFeature,
    SimilarMatch,
    Suggestion,
)
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.category import Category  # noqa: F401

# ── Member 3 models ──────────────────────────────────────────────────────────
from app.models.decision import Decision  # noqa: F401
from app.models.document import Document  # noqa: F401
from app.models.final_scope import FinalScope  # noqa: F401
from app.models.final_scope_sdg import final_scope_sdgs  # noqa: F401
from app.models.group import Group, GroupMember  # noqa: F401
from app.models.import_batch import ImportBatch  # noqa: F401
from app.models.job import Job  # noqa: F401
from app.models.past_project import PastProject  # noqa: F401
from app.models.past_project_sdg import past_project_sdgs  # noqa: F401
from app.models.project_record import Notification, ProjectRecord  # noqa: F401
from app.models.proposal import Proposal  # noqa: F401
from app.models.quota import Quota  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.sdg import SDG  # noqa: F401
from app.models.setting import Setting  # noqa: F401
from app.models.user import User  # noqa: F401
