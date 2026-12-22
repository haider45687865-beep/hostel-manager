"""Hash database-backed authentication tokens at rest.

Revision ID: 20261222_0004
Revises: 20261222_0003
Create Date: 2026-12-22
"""
import base64
import hashlib
from typing import Optional, Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261222_0004"
down_revision: Union[str, None] = "20261222_0003"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


def _token_digest(token: str) -> str:
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def upgrade() -> None:
    connection = op.get_bind()
    last_id = 0
    batch_size = 1000

    while True:
        tokens = connection.execute(
            sa.text(
                "SELECT id, token FROM auth_token "
                "WHERE id > :last_id ORDER BY id LIMIT :batch_size"
            ),
            {"last_id": last_id, "batch_size": batch_size},
        ).all()
        if not tokens:
            break

        connection.execute(
            sa.text("UPDATE auth_token SET token = :digest WHERE id = :token_id"),
            [
                {"digest": _token_digest(token), "token_id": token_id}
                for token_id, token in tokens
            ],
        )
        last_id = tokens[-1][0]


def downgrade() -> None:
    # Token digests cannot be reversed; remove them so downgraded code cannot
    # mistake a digest for a usable bearer token.
    op.execute(sa.text("DELETE FROM auth_token"))
