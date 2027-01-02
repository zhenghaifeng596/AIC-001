from enum import Enum


class TaskStatus(str, Enum):
    pending = "pending"
    analyzing = "analyzing"
    assigned = "assigned"
    running = "running"
    reviewing = "reviewing"
    awaiting_approval = "awaiting_approval"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class ApprovalStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"
    expired = "expired"


class MediaVersionStatus(str, Enum):
    draft = "draft"
    quality_check = "quality_check"
    awaiting_approval = "awaiting_approval"
    revision_required = "revision_required"
    approved = "approved"
    publishing = "publishing"
    published = "published"
    rejected = "rejected"
    publish_failed = "publish_failed"
