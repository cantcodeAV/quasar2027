"""account requests"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

CURRENT_TENANT = "NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
ROLES = ("STUDENT", "FACULTY", "TPO_OFFICER", "COLLEGE_ADMIN", "RECRUITER")


def create_security() -> None:
    table = "account_requests"
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation_{table} ON {table} "
        f"USING (tenant_id = {CURRENT_TENANT}) WITH CHECK (tenant_id = {CURRENT_TENANT})"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO veriplace_app")
    # Before sign-in the tenant is unknown. These reveal only what is needed to find it.
    op.execute(
        """
        CREATE FUNCTION auth_list_colleges() RETURNS TABLE (id uuid, name text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
          SELECT t.id, t.name::text FROM tenants t
          WHERE t.tenant_type = 'COLLEGE' ORDER BY t.name
        $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION auth_lookup_request(login_email text)
        RETURNS TABLE (id uuid, tenant_id uuid, status text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
          SELECT r.id, r.tenant_id, r.status::text FROM account_requests r
          WHERE lower(r.email) = lower(login_email)
          ORDER BY r.status = 'PENDING' DESC, r.created_at DESC LIMIT 1
        $$
        """
    )
    for function in ("auth_list_colleges()", "auth_lookup_request(text)"):
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO veriplace_app")


def upgrade() -> None:
    op.create_table(
        "account_requests",
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=True),
        sa.Column(
            "proof_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.String(), server_default="PENDING", nullable=False),
        sa.Column("reviewer_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewer_note", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            f"role IN ({', '.join(repr(r) for r in ROLES)})",
            name=op.f("chk_account_requests_role"),
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name=op.f("chk_account_requests_status"),
        ),
        sa.CheckConstraint(
            "status = 'PENDING' OR (reviewer_user_id IS NOT NULL AND decided_at IS NOT NULL)",
            name=op.f("chk_account_requests_decision_has_human"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "reviewer_user_id"],
            ["users.tenant_id", "users.id"],
            name=op.f("fk_account_requests_tenant_id_reviewer_user_id"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_account_requests_tenant_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account_requests")),
        sa.UniqueConstraint("tenant_id", "id", name=op.f("uq_account_requests_tenant_id_id")),
    )
    op.create_index(
        op.f("ix_account_requests_tenant_id_status"),
        "account_requests",
        ["tenant_id", "status"],
        unique=False,
    )
    op.create_index(
        "uq_account_requests_pending_email",
        "account_requests",
        [sa.literal_column("lower(email)")],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    create_security()


def downgrade() -> None:
    op.execute("DROP FUNCTION auth_lookup_request(text)")
    op.execute("DROP FUNCTION auth_list_colleges()")
    op.drop_table("account_requests")
