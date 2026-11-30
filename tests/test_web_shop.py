"""The web storefront: Telegram Login Widget sign-in, the 18+ question, browsing, cart, checkout and orders."""
import hashlib
import itertools
import hmac
import time
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy import select

from bot.database.main import Database
from bot.database.methods.create import create_category, create_item
from bot.database.methods.read import check_user, invalidate_user_cache
from bot.database.models.main import Orders
from bot.web import shop_auth
from bot.web.admin import create_admin_app

pytestmark = pytest.mark.usefixtures("english")


_ids = itertools.count(4000)     # per-process role/user caches outlive a test, so every test gets its own people


def new_id() -> int:
    return next(_ids)


def signed(user_id=4242, *, issued=None, token=None, **extra) -> dict:
    """What the Telegram Login Widget sends back, signed the way Telegram signs it."""
    fields = {"id": str(user_id), "first_name": "Ana", "username": "ana", "auth_date": str(int(issued or time.time())),
              **extra}
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hashlib.sha256((token or shop_auth.login_token()).encode()).digest()
    return {**fields, "hash": hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()}


@pytest.fixture
def shop(monkeypatch):
    from bot.handlers.user import legal
    monkeypatch.setattr("bot.web.admin.EnvKeys.WEB_SHOP_ENABLED", "1", raising=False)
    monkeypatch.setattr(legal.EnvKeys, "ADULTS_ONLY", "1", raising=False)
    monkeypatch.setattr(legal.EnvKeys, "BUSINESS_ONLY", "0", raising=False)
    return create_admin_app()


@pytest.fixture
def me():
    return new_id()


@pytest.fixture
async def client(shop):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=shop, client=("203.0.113.9", 5000)),
                                 base_url="http://testserver", follow_redirects=False) as c:
        yield c


async def sign_in(client, user_id, adult=True):
    r = await client.get("/login/telegram", params=signed(user_id))
    assert r.status_code == 303 and shop_auth.SESSION_COOKIE in r.cookies
    if adult:
        page = await client.get("/age")
        assert page.status_code == 200, (page.status_code, page.headers.get("location"), page.text[:300])
        csrf = page.text.split('name="csrf" value="')[1].split('"')[0]
        r = await client.post("/age", data={"csrf": csrf, "answer": "yes", "next": "/"})
        assert r.status_code == 303


def csrf_of(html: str) -> str:
    return html.split('name="csrf" value="')[1].split('"')[0]


async def stock_shelf():
    await create_category("Hookah")
    await create_item("Mango", "Sweet mango", 120, "Hookah")
    async with Database().session() as s:
        from bot.database.models.main import Goods
        row = (await s.execute(select(Goods).where(Goods.name == "Mango"))).scalars().one()
        row.stock = 5
        return row.id


class TestSignature:
    def test_genuine_login_is_accepted(self):
        assert shop_auth.verify_telegram_login(signed(4242))["id"] == 4242

    def test_tampered_or_foreign_logins_are_refused(self):
        params = signed(4242)
        assert shop_auth.verify_telegram_login({**params, "id": "1"}) is None
        assert shop_auth.verify_telegram_login(signed(token="9:other")) is None
        assert shop_auth.verify_telegram_login({k: v for k, v in params.items() if k != "hash"}) is None

    def test_stale_login_is_refused(self):
        assert shop_auth.verify_telegram_login(signed(issued=time.time() - 3 * 86400)) is None

    @pytest.mark.parametrize("value,expected", [("/cart", "/cart"), ("//evil.example", "/"), ("https://evil.example", "/"),
                                                ("/\\evil", "/"), (None, "/")])
    def test_next_stays_on_this_site(self, value, expected):
        assert shop_auth.safe_next(value) == expected


class TestSignIn:
    async def test_signed_out_visitors_are_sent_to_the_login_page(self, client, me):
        r = await client.get("/cart")
        assert r.status_code == 303 and r.headers["location"].startswith("/login")

    async def test_login_creates_the_account_and_the_cookie_is_hardened(self, client, me):
        r = await client.get("/login/telegram", params=signed(me))
        assert r.status_code == 303
        assert (await check_user(me))["username"] == "ana"
        cookie = r.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie

    async def test_bad_signature_does_not_sign_in(self, client, me):
        r = await client.get("/login/telegram", params={**signed(me), "hash": "0" * 64})
        assert r.headers["location"] == "/login?e=1" and shop_auth.SESSION_COOKIE not in r.cookies
        assert await check_user(me) is None

    async def test_blocked_people_cannot_sign_in(self, client, me, user_factory):
        from bot.database.methods.update import set_user_blocked
        await user_factory(telegram_id=me)
        await set_user_blocked(me, True)
        await invalidate_user_cache(me)
        r = await client.get("/login/telegram", params=signed(me))
        assert r.status_code == 403

    async def test_the_age_question_comes_before_the_catalog(self, client, me):
        await client.get("/login/telegram", params=signed(me))
        r = await client.get("/")
        assert r.status_code == 303 and r.headers["location"].startswith("/age")
        page = await client.get("/age")
        r = await client.post("/age", data={"csrf": csrf_of(page.text), "answer": "no", "next": "/"})
        assert r.status_code == 200 and (await check_user(me))["age_confirmed_at"] is None
        r = await client.post("/age", data={"csrf": csrf_of(page.text), "answer": "yes", "next": "/"})
        assert r.status_code == 303 and (await check_user(me))["age_confirmed_at"] is not None
        assert (await client.get("/")).status_code == 200

    async def test_posts_without_the_form_token_are_refused(self, client, me):
        await sign_in(client, me)
        assert (await client.post("/cart/clear", data={})).status_code == 400


class TestShopping:
    async def test_browse_add_and_order(self, client, me):
        item_id = await stock_shelf()
        await sign_in(client, me)
        home = await client.get("/")
        assert "Hookah" in home.text
        cat = await client.get("/c/" + home.text.split('href="/c/')[1].split('"')[0])
        assert "Mango" in cat.text
        product = await client.get(f"/p/{item_id}")
        csrf = csrf_of(product.text)
        r = await client.post("/cart/add", data={"csrf": csrf, "item_id": item_id, "qty": "2"})
        assert r.headers["location"].endswith("?m=added")
        cart = await client.get("/cart")
        assert "240.00" in cart.text
        form = await client.get("/checkout")
        assert form.status_code == 200
        with patch("bot.web.shop.notify_new_order", new=AsyncMock(return_value=1)) as alert, \
                patch("bot.web.shop._notifier_bot", object()):
            r = await client.post("/checkout", data={
                "csrf": csrf, "fulfillment": "pickup", "payment": "cod", "name": "Ana", "phone": "+37360000000",
                "address": "", "comment": "", "shipping": ""})
        assert r.status_code == 303, r.text
        alert.assert_awaited_once()
        async with Database().session() as s:
            order = (await s.execute(select(Orders))).scalars().one()
        assert order.user_id == me and order.payment_method == "cod" and str(order.total) == "240.00"
        assert "Mango" in (await client.get(r.headers["location"])).text
        assert "№ " in (await client.get("/orders")).text or "№" in (await client.get("/orders")).text

    async def test_a_bad_phone_keeps_the_form_and_places_nothing(self, client, me):
        item_id = await stock_shelf()
        await sign_in(client, me)
        csrf = csrf_of((await client.get(f"/p/{item_id}")).text)
        await client.post("/cart/add", data={"csrf": csrf, "item_id": item_id, "qty": "1"})
        r = await client.post("/checkout", data={"csrf": csrf, "fulfillment": "pickup", "payment": "cod",
                                                 "name": "Ana", "phone": "abc"})
        assert r.status_code == 400
        async with Database().session() as s:
            assert (await s.execute(select(Orders))).first() is None

    async def test_nobody_reads_someone_elses_order(self, client, me):
        item_id = await stock_shelf()
        await sign_in(client, me)
        csrf = csrf_of((await client.get(f"/p/{item_id}")).text)
        await client.post("/cart/add", data={"csrf": csrf, "item_id": item_id, "qty": "1"})
        with patch("bot.web.shop.notify_new_order", new=AsyncMock()):
            r = await client.post("/checkout", data={"csrf": csrf, "fulfillment": "pickup", "payment": "cod",
                                                     "name": "Ana", "phone": "+37360000000"})
        order_url = r.headers["location"].split("?")[0]
        client.cookies.clear()
        await sign_in(client, new_id())
        assert (await client.get(order_url)).status_code == 404

    async def test_search_finds_the_product(self, client, me):
        await stock_shelf()
        await sign_in(client, me)
        assert "Mango" in (await client.get("/search", params={"q": "mango"})).text

    async def test_terms_and_privacy_are_public(self, client, me):
        assert (await client.get("/terms")).status_code == 200
        assert (await client.get("/privacy")).status_code == 200


def test_storefront_strings_exist_in_every_language():
    from bot.i18n.strings import TRANSLATIONS
    keys = {k for k in TRANSLATIONS["en"] if k.startswith("shop.") and k not in ("shop.item.in_stock", "shop.item.out_of_stock")}
    assert len(keys) > 40
    for lang in ("ru", "ro"):
        assert keys <= set(TRANSLATIONS[lang]), (lang, keys - set(TRANSLATIONS[lang]))
