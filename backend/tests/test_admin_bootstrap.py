import pytest

from scripts.create_initial_admin import provision_admin


async def test_bootstrap_rejects_the_short_configured_password() -> None:
    with pytest.raises(ValueError, match="at least 12 characters"):
        await provision_admin("admin@heaven.ai", "admin@heaven.ai", "short")
