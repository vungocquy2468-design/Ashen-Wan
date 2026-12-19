from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, ForeignKeyConstraint, Identity, Index, Integer,
    MetaData, Table, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()

entities = Table(
    "entities", metadata,
    Column("table_name", Text, primary_key=True),
    Column("entity_id", Text, primary_key=True),
    Column("name", Text, nullable=False),
    Column("parent_table", Text),
    Column("parent_entity_id", Text),
    Column("canonical_table", Text),
    Column("canonical_entity_id", Text),
    Column("chunk_count", Integer, nullable=False),
    Column("metadata", JSONB, nullable=False),
    CheckConstraint("chunk_count >= 0", name="ck_entities_chunk_count"),
    ForeignKeyConstraint(
        ["parent_table", "parent_entity_id"], ["entities.table_name", "entities.entity_id"],
        name="fk_entities_parent", match="FULL", deferrable=True, initially="DEFERRED",
    ),
    ForeignKeyConstraint(
        ["canonical_table", "canonical_entity_id"], ["entities.table_name", "entities.entity_id"],
        name="fk_entities_canonical", match="FULL", deferrable=True, initially="DEFERRED",
    ),
)
Index("ix_entities_name", func.lower(entities.c.name))

chunks = Table(
    "chunks", metadata,
    Column("chunk_id", Text, primary_key=True),
    Column("table_name", Text, nullable=False),
    Column("entity_id", Text, nullable=False),
    Column("section", Text, nullable=False),
    Column("context_group_id", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("source_url", Text, nullable=False),
    Column("token_count", Integer, nullable=False),
    Column("metadata", JSONB, nullable=False),
    CheckConstraint("token_count > 0 AND length(text) > 0", name="ck_chunks_content"),
    ForeignKeyConstraint(["table_name", "entity_id"], ["entities.table_name", "entities.entity_id"], name="fk_chunks_entity"),
)
Index("ix_chunks_entity_section", chunks.c.table_name, chunks.c.entity_id, chunks.c.section)
Index("ix_chunks_context", chunks.c.context_group_id)

relations = Table(
    "relations", metadata,
    Column("relation_id", Text, primary_key=True),
    Column("from_table", Text, nullable=False),
    Column("from_entity_id", Text, nullable=False),
    Column("relation", Text, nullable=False),
    Column("to_table", Text, nullable=False),
    Column("to_entity_id", Text, nullable=False),
    Column("group_id", Text, nullable=False),
    Column("metadata", JSONB, nullable=False),
    ForeignKeyConstraint(["from_table", "from_entity_id"], ["entities.table_name", "entities.entity_id"], name="fk_relations_from"),
    ForeignKeyConstraint(["to_table", "to_entity_id"], ["entities.table_name", "entities.entity_id"], name="fk_relations_to"),
)
Index("ix_relations_from", relations.c.from_table, relations.c.from_entity_id, relations.c.relation)
Index("ix_relations_to", relations.c.to_table, relations.c.to_entity_id, relations.c.relation)

# Giữ nguyên giá trị CSV; chưa ép số, dấu %, N/A hoặc ô trống thành giá trị khác.
facts = Table(
    "facts", metadata,
    Column("table_name", Text, primary_key=True),
    Column("entity_id", Text, primary_key=True),
    Column("data", JSONB, nullable=False),
    ForeignKeyConstraint(["table_name", "entity_id"], ["entities.table_name", "entities.entity_id"], name="fk_facts_entity"),
)

entity_images = Table(
    "entity_images", metadata,
    Column("image_id", Text, primary_key=True),
    Column("table_name", Text, nullable=False),
    Column("entity_id", Text, nullable=False),
    *[Column(name, Text, nullable=False) for name in (
        "source_page_url", "original_image_url", "local_path", "kind", "caption", "credit",
        "rights_note", "content_hash", "mime_type", "review_status")],
    Column("byte_size", Integer, nullable=False),
    Column("width", Integer, nullable=False),
    Column("height", Integer, nullable=False),
    ForeignKeyConstraint(["table_name", "entity_id"], ["entities.table_name", "entities.entity_id"], name="fk_images_entity"),
    CheckConstraint("image_id ~ '^[0-9a-f]{64}$' AND content_hash ~ '^[0-9a-f]{64}$'", name="ck_images_hashes"),
    CheckConstraint("kind = 'entity'", name="ck_images_kind"),
    CheckConstraint("review_status IN ('pending', 'approved', 'rejected')", name="ck_images_review"),
    CheckConstraint("mime_type IN ('image/jpeg', 'image/png', 'image/webp')", name="ck_images_mime"),
    CheckConstraint("byte_size BETWEEN 1 AND 5242880", name="ck_images_bytes"),
    CheckConstraint("width BETWEEN 1 AND 8192 AND height BETWEEN 1 AND 8192 AND width * height <= 25000000", name="ck_images_dimensions"),
    CheckConstraint("length(btrim(caption)) BETWEEN 1 AND 300", name="ck_images_caption"),
    CheckConstraint("review_status <> 'approved' OR (length(btrim(credit)) > 0 AND length(btrim(rights_note)) > 0)", name="ck_images_credit"),
)
Index("ix_images_entity", entity_images.c.table_name, entity_images.c.entity_id)

# Tài khoản đăng nhập qua Google/Discord. Không lưu email: app chỉ cần biết "ai", không cần liên lạc.
# Không có cột role: quyền admin do auth_service đối chiếu provider/ID với allowlist Discord mỗi request.
users = Table(
    "users", metadata,
    Column("user_id", BigInteger, Identity(), primary_key=True),
    Column("provider", Text, nullable=False),
    # Mã tài khoản phía Google/Discord: không đổi khi người dùng đổi tên, nên dùng để nhận ra lần đăng nhập sau.
    Column("provider_user_id", Text, nullable=False),
    Column("display_name", Text, nullable=False),
    Column("avatar_url", Text),
    Column("chat_blocked", Boolean, nullable=False, server_default="false"),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("last_login_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("provider", "provider_user_id", name="uq_users_provider_account"),
    CheckConstraint("provider IN ('google', 'discord')", name="ck_users_provider"),
    CheckConstraint("length(btrim(display_name)) BETWEEN 1 AND 100", name="ck_users_display_name"),
)

# Phiên đăng nhập: cookie giữ chuỗi ngẫu nhiên, bảng chỉ giữ mã băm SHA-256 của chuỗi đó,
# nên ai đọc được database cũng không giả được cookie. Xóa tài khoản thì phiên tự xóa theo.
sessions = Table(
    "sessions", metadata,
    Column("token_hash", Text, primary_key=True),
    Column("user_id", BigInteger, ForeignKey("users.user_id", ondelete="CASCADE", name="fk_sessions_user"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="ck_sessions_token_hash"),
    CheckConstraint("expires_at > created_at", name="ck_sessions_expiry"),
)
Index("ix_sessions_user", sessions.c.user_id)

# Lịch sử khóa/mở chat. Tài khoản bị xóa thì giữ dòng log, chỉ mất liên kết (SET NULL).
admin_actions = Table(
    "admin_actions", metadata,
    Column("action_id", BigInteger, Identity(), primary_key=True),
    Column("admin_user_id", BigInteger, ForeignKey("users.user_id", ondelete="SET NULL", name="fk_admin_actions_admin")),
    Column("target_user_id", BigInteger, ForeignKey("users.user_id", ondelete="SET NULL", name="fk_admin_actions_target")),
    Column("action", Text, nullable=False),
    Column("reason", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("action IN ('block_chat', 'unblock_chat')", name="ck_admin_actions_action"),
    CheckConstraint("reason IS NULL OR length(btrim(reason)) BETWEEN 1 AND 200", name="ck_admin_actions_reason"),
)
Index("ix_admin_actions_created", admin_actions.c.created_at, admin_actions.c.action_id)

# Số câu hỏi chat mỗi tài khoản mỗi ngày (giờ Việt Nam). Chỉ đếm, không lưu nội dung câu hỏi.
chat_usage = Table(
    "chat_usage", metadata,
    Column("user_id", BigInteger, ForeignKey("users.user_id", ondelete="CASCADE", name="fk_chat_usage_user"), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("questions", Integer, nullable=False),
    CheckConstraint("questions > 0", name="ck_chat_usage_questions"),
)

discord_bot_settings = Table(
    "discord_bot_settings", metadata,
    Column("guild_id", Text, primary_key=True),
    Column("ask_enabled", Boolean, nullable=False),
    Column("chat_channel_id", Text),
    CheckConstraint("guild_id ~ '^[1-9][0-9]{0,19}$'", name="ck_discord_bot_guild_id"),
)
