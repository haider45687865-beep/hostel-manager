from fastapi_user_auth.auth.models import User


def test_user_role_id_references_role_catalog() -> None:
    role_id = User.__table__.c.role_id

    assert role_id.nullable
    assert {foreign_key.target_fullname for foreign_key in role_id.foreign_keys} == {"auth_role.id"}
