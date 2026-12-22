import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import DEV_JWT_SECRET, Settings, get_settings
from app.core.security import create_token
from app.main import app
from app.scripts.seed_demo import uid

LOGIN, ME = "/api/v1/auth/demo-login", "/api/v1/auth/me"


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as c:
        yield c


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    ("persona", "role", "tenant"),
    [
        ("TPO_OFFICER", "TPO_OFFICER", "A"),
        ("STUDENT", "STUDENT", "A"),
        ("RECRUITER", "RECRUITER", "A"),
        ("FACULTY", "FACULTY", "A"),
        ("TENANT_B_ADMIN", "COLLEGE_ADMIN", "B"),
    ],
)
async def test_demo_login_then_me(client, persona, role, tenant):
    response = await client.post(LOGIN, json={"persona": persona})
    assert response.status_code == 200, response.text
    me = await client.get(ME, headers=bearer(response.json()["access_token"]))
    assert me.status_code == 200
    assert (me.json()["role"], me.json()["tenant_id"]) == (role, str(uid(tenant)))


async def test_demo_login_is_404_when_demo_mode_is_off(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    assert (await client.post(LOGIN, json={"persona": "TPO_OFFICER"})).status_code == 404


async def test_bad_tokens_are_rejected(client):
    user, other_tenant = uid("tpo@vppcoe.example"), uid("B")
    for headers in (
        {},
        bearer("garbage"),
        bearer(create_token(user, uid("A"), minutes=-1)),
        bearer(create_token(user, other_tenant, minutes=5)),  # RLS hides the user
    ):
        assert (await client.get(ME, headers=headers)).status_code == 401


def test_default_secret_is_refused_outside_demo_mode():
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(demo_mode=False, jwt_secret=DEV_JWT_SECRET)
