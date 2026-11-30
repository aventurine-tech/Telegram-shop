"""The customer storefront: browse, cart, checkout and order history in a browser.

Everything goes through the same database methods as the Telegram bot (cart, ``create_order_transaction``, staff
alerts), so stock, prices, promo codes, delivery fees and the pre-order rules are identical in both places.
Customers sign in with the Telegram Login Widget (see ``shop_auth``); nothing but the login page is public.
"""
import functools
import html
import logging
import os
import re
from decimal import Decimal
from typing import Any
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

from bot.database.main import Database
from bot.database.methods import effective_price
from bot.database.methods.audit import log_audit_bg
from bot.database.methods.create import add_to_cart
from bot.database.methods.delete import clear_cart, remove_from_cart
from bot.database.methods.lazy_queries import (
    query_goods_search, query_items_in_category, query_subcategories, query_top_categories_with_ids, query_user_orders,
)
from bot.database.methods.orders import (
    available_fulfillments, available_payment_methods, create_order_transaction, get_order,
)
from bot.database.methods.product_images import get_item_image_bytes
from bot.database.methods.profiles import refresh_profile, saved_address
from bot.database.methods.read import check_user, get_item_family, get_item_name_by_id
from bot.database.methods.shipping import active_methods, delivery_fee
from bot.database.methods.update import set_age_confirmed, set_cart_item_quantity, set_user_language
from bot.database.models.main import Categories, Fulfillment, Goods, PaymentMethod, ProductImages
from bot.handlers.user.age_gate import gate_enabled
from bot.handlers.user.cart import _cart_view_data
from bot.handlers.user.legal import agreement_line, privacy_text, terms_text
from bot.handlers.user.main import register_if_new
from bot.i18n import localize, use_language
from bot.i18n.main import LANGUAGE_CODES, LANGUAGES, get_locale
from bot.misc import EnvKeys, ADDRESS_MAX_LEN, COMMENT_MAX_LEN, clean_text, validate_customer_name, validate_phone
from bot.misc.localized import pick
from bot.misc.services.order_view import notify_new_order
from bot.web import shop_auth

logger = logging.getLogger(__name__)

PAGE_SIZE = 12
_notifier_bot: Any = None
_bot_username: str | None = None

_env = Environment(
    loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), "shop_templates")),
    autoescape=select_autoescape(["html"]),
)

_TAGS = re.compile(r"&lt;(/?)(b|i|u|s|em|strong|code)&gt;")
_LINK = re.compile(r"&lt;a href=['\"](https?://[^'\"&<>\s]+)['\"]&gt;(.*?)&lt;/a&gt;")


def tg_html(text: str) -> str:
    """Show the bot's Telegram-HTML texts (terms, privacy) on a page: only a few harmless tags survive."""
    out = html.escape(text or "", quote=False)
    out = _TAGS.sub(r"<\1\2>", out)
    out = _LINK.sub(r'<a href="\1" rel="noopener noreferrer">\2</a>', out)
    return out.replace("\n", "<br>")


def money(value: Any) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.01')):,.2f}".replace(",", " ")


_env.globals.update(_=localize, currency=lambda: EnvKeys.PAY_CURRENCY, pick=pick, languages=LANGUAGES)
_env.filters.update(tg=tg_html, money=money)


def set_notifier_bot(bot: Any) -> None:
    global _notifier_bot
    _notifier_bot = bot


# --- request plumbing ------------------------------------------------------------------------------------------------

class Ctx:
    """Who is asking: the account (None when signed out), their session and the language of this request."""

    def __init__(self, request: Request, user: dict | None, session: dict | None, lang: str):
        self.request, self.user, self.session, self.lang = request, user, session, lang

    @property
    def uid(self) -> int:
        return self.user["telegram_id"]

    @property
    def csrf(self) -> str:
        return self.session["csrf"] if self.session else ""


def _lang_for(request: Request, user: dict | None) -> str:
    asked = request.query_params.get("lang")
    if asked in LANGUAGE_CODES:
        return asked
    if user and user.get("language") in LANGUAGE_CODES:
        return user["language"]
    cookie = request.cookies.get(shop_auth.LANG_COOKIE)
    return cookie if cookie in LANGUAGE_CODES else get_locale()


def render(ctx: Ctx, template: str, status: int = 200, **values: Any) -> HTMLResponse:
    page = _env.get_template(template).render(
        ctx=ctx, user=ctx.user, lang=ctx.lang, csrf=ctx.csrf, path=ctx.request.url.path,
        seller=EnvKeys.SELLER_INFO.strip(), **values,
    )
    response = HTMLResponse(page, status_code=status)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def _cookie(response: Response, name: str, value: str, days: int) -> None:
    response.set_cookie(name, value, max_age=days * 86400, httponly=True, samesite="lax",
                        secure=EnvKeys.session_cookie_secure(), path="/")


def page(*, login: bool = True, age: bool = True, post: bool = False):
    """Wrap a handler: resolve the account and language, enforce sign-in, the 18+ question and the CSRF token."""
    def wrap(fn):
        @functools.wraps(fn)
        async def handler(request: Request) -> Response:
            session = shop_auth.read_session(request.cookies.get(shop_auth.SESSION_COOKIE))
            user = await check_user(session["uid"]) if session else None
            if user and user.get("is_blocked"):
                user = None
            if not user:
                session = None
            lang = _lang_for(request, user)
            ctx = Ctx(request, user, session, lang)
            with use_language(lang):
                if login and not user:
                    target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
                    return RedirectResponse("/login?next=" + quote(shop_auth.safe_next(target)), 303)
                if user and request.query_params.get("lang") in LANGUAGE_CODES and user.get("language") != lang:
                    await set_user_language(ctx.uid, lang)
                if age and user and gate_enabled() and not user.get("age_confirmed_at"):
                    return RedirectResponse("/age?next=" + quote(shop_auth.safe_next(request.url.path)), 303)
                form: dict = {}
                if post:
                    form = dict(await request.form())
                    if not shop_auth.csrf_ok(session, form.get("csrf")):
                        return render(ctx, "error.html", 400, message=localize("shop.error.csrf"))
                response = await fn(ctx, form) if post else await fn(ctx)
            if request.query_params.get("lang") in LANGUAGE_CODES:
                _cookie(response, shop_auth.LANG_COOKIE, lang, 365)
            return response
        return handler
    return wrap


def _flash(code: str | None) -> str | None:
    """A message from a fixed list only; the code comes from the URL, so it is never printed as given."""
    known = {"added": "shop.flash.added", "removed": "shop.flash.removed", "out_of_stock": "shop.flash.out_of_stock",
             "cart_full": "shop.flash.cart_full", "cart_qty_max": "shop.flash.cart_qty_max",
             "failed": "errors.something_wrong"}
    return localize(known[code]) if code in known else None


# --- catalog data ----------------------------------------------------------------------------------------------------

async def _cards(names: list[str]) -> list[dict]:
    """Product cards for a page of head products: name, price (the lowest option's for a product with options), stock."""
    if not names:
        return []
    async with Database().session() as s:
        heads = (await s.execute(select(Goods).where(Goods.name.in_(names)))).scalars().all()
        by_name = {g.name: g for g in heads}
        ids = [g.id for g in heads]
        options = (await s.execute(select(Goods).where(Goods.variant_of.in_(ids)))).scalars().all() if ids else []
        with_picture = set((await s.execute(
            select(ProductImages.item_id).where(ProductImages.item_id.in_(ids)))).scalars().all()) if ids else set()
    opts: dict[int, list[Goods]] = {}
    for o in options:
        opts.setdefault(o.variant_of, []).append(o)
    cards = []
    for name in names:
        g = by_name.get(name)
        if g is None:
            continue
        family = opts.get(g.id) or [g]
        prices = [effective_price(f) for f in family]
        low = min(prices, key=lambda p: p[0])
        cards.append({
            "id": g.id, "row": g, "price": low[0], "original": low[2], "on_sale": low[1],
            "from": len(family) > 1 and len({p[0] for p in prices}) > 1,
            "in_stock": any((f.stock or 0) > 0 for f in family),
            "picture": g.id in with_picture,
        })
    return cards


async def _category(category_id: int) -> dict | None:
    async with Database().session() as s:
        row = (await s.execute(select(Categories).where(Categories.id == category_id))).scalars().first()
        if row is None:
            return None
        parent = (await s.execute(select(Categories).where(Categories.id == row.parent_id))).scalars().first() \
            if row.parent_id else None
        return {"row": row, "parent": parent}


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _page_no(request: Request) -> int:
    return max(1, min(_int(request.query_params.get("p"), 1), 10_000))


async def _category_links(names: list[str]) -> list[Categories]:
    if not names:
        return []
    async with Database().session() as s:
        rows = {c.name: c for c in (await s.execute(select(Categories).where(Categories.name.in_(names)))).scalars()}
    return [rows[n] for n in names if n in rows]


# --- pages: sign-in --------------------------------------------------------------------------------------------------

async def _login_bot_username(bot: Any) -> str:
    global _bot_username
    if EnvKeys.WEB_LOGIN_BOT_USERNAME:
        return EnvKeys.WEB_LOGIN_BOT_USERNAME
    if _bot_username is None and bot is not None:
        try:
            _bot_username = (await bot.get_me()).username or ""
        except Exception as e:
            logger.warning("web shop: could not read the bot's username: %s", e)
            return ""
    return _bot_username or ""


@page(login=False, age=False)
async def login_page(ctx: Ctx) -> Response:
    if ctx.user:
        return RedirectResponse(shop_auth.safe_next(ctx.request.query_params.get("next")), 303)
    nxt = shop_auth.safe_next(ctx.request.query_params.get("next"))
    return render(ctx, "login.html", bot_username=await _login_bot_username(_notifier_bot), next=nxt,
                  failed=ctx.request.query_params.get("e") == "1")


@page(login=False, age=False)
async def login_telegram(ctx: Ctx) -> Response:
    """The widget's return address: check the signature, create the account on first sign-in, set the cookie."""
    params = dict(ctx.request.query_params)
    person = shop_auth.verify_telegram_login(params)
    if person is None:
        return RedirectResponse("/login?e=1", 303)
    uid = person["id"]
    existing = await check_user(uid)
    if existing and existing.get("is_blocked"):
        return render(ctx, "error.html", 403, message=localize("shop.error.blocked"))
    await register_if_new(uid)
    await refresh_profile(uid, person["username"], person["first_name"], person["last_name"])
    if not existing or not existing.get("language"):
        await set_user_language(uid, ctx.lang)
    log_audit_bg("web_login", user_id=uid, resource_type="User", resource_id=str(uid), details="storefront")
    response = RedirectResponse(shop_auth.safe_next(params.get("next")), 303)
    _cookie(response, shop_auth.SESSION_COOKIE, shop_auth.make_session(uid), shop_auth.SESSION_DAYS)
    return response


@page(login=True, age=False, post=True)
async def logout(ctx: Ctx, form: dict) -> Response:
    response = RedirectResponse("/login", 303)
    response.delete_cookie(shop_auth.SESSION_COOKIE, path="/")
    return response


@page(login=True, age=False)
async def age_page(ctx: Ctx) -> Response:
    if not gate_enabled() or ctx.user.get("age_confirmed_at"):
        return RedirectResponse(shop_auth.safe_next(ctx.request.query_params.get("next")), 303)
    return render(ctx, "age.html", next=shop_auth.safe_next(ctx.request.query_params.get("next")))


@page(login=True, age=False, post=True)
async def age_answer(ctx: Ctx, form: dict) -> Response:
    if form.get("answer") != "yes":
        return render(ctx, "age_denied.html")
    await set_age_confirmed(ctx.uid)
    return RedirectResponse(shop_auth.safe_next(form.get("next")), 303)


# --- pages: catalog --------------------------------------------------------------------------------------------------

@page()
async def home(ctx: Ctx) -> Response:
    tops = await query_top_categories_with_ids(limit=50, lang=ctx.lang)
    categories = await _category_links([name for _id, name in tops])
    return render(ctx, "home.html", categories=categories, flash=_flash(ctx.request.query_params.get("m")))


@page()
async def category_page(ctx: Ctx) -> Response:
    info = await _category(_int(ctx.request.path_params["id"]))
    if info is None:
        return render(ctx, "error.html", 404, message=localize("web.error.404"))
    name, number = info["row"].name, _page_no(ctx.request)
    total = await query_items_in_category(name, count_only=True)
    names = await query_items_in_category(name, (number - 1) * PAGE_SIZE, PAGE_SIZE, lang=ctx.lang)
    children = await _category_links(await query_subcategories(name, 0, 100, lang=ctx.lang))
    return render(ctx, "category.html", category=info["row"], parent=info["parent"], children=children,
                  cards=await _cards(names), number=number, pages=max(1, -(-total // PAGE_SIZE)))


@page()
async def search_page(ctx: Ctx) -> Response:
    q = (ctx.request.query_params.get("q") or "").strip()[:100]
    number = _page_no(ctx.request)
    names, total = [], 0
    if q:
        total = await query_goods_search(q, count_only=True)
        names = await query_goods_search(q, (number - 1) * PAGE_SIZE, PAGE_SIZE, lang=ctx.lang)
    return render(ctx, "search.html", q=q, cards=await _cards(names), number=number,
                  pages=max(1, -(-total // PAGE_SIZE)))


@page()
async def product_page(ctx: Ctx) -> Response:
    name = await get_item_name_by_id(_int(ctx.request.path_params["id"]))
    family = await get_item_family(name) if name else None
    if not family:
        return render(ctx, "error.html", 404, message=localize("web.error.404"))
    head, options, current = family["head"], family["options"], family["current"]
    if options and current["variant_of"] is None:        # a product with options opens on its first one in stock
        current = next((o for o in options if (o["stock"] or 0) > 0), options[0])
    price, on_sale, original = effective_price(current)
    category = await _category(head["category_id"])
    shown = current if current["variant_of"] is not None else head
    return render(ctx, "product.html", head=head, current=current, options=options, price=price, on_sale=on_sale,
                  original=original, category=category["row"] if category else None,
                  picture=await _has_picture(head["id"], current["id"]),
                  flash=_flash(ctx.request.query_params.get("m")), shown=shown)


async def _has_picture(*ids: int) -> bool:
    async with Database().session() as s:
        return bool((await s.execute(
            select(ProductImages.item_id).where(ProductImages.item_id.in_(ids)).limit(1))).first())


@page()
async def picture(ctx: Ctx) -> Response:
    """A product's picture. A weight option without its own picture shows its product's."""
    item_id = _int(ctx.request.path_params["id"])
    family = await get_item_family(await get_item_name_by_id(item_id) or "")
    if not family:
        return Response(status_code=404)
    for row in (family["current"], family["head"]):
        data = await get_item_image_bytes(row["name"])
        if data:
            kind = "image/png" if data[:4] == b"\x89PNG" else "image/webp" if data[8:12] == b"WEBP" else "image/jpeg"
            return Response(data, media_type=kind, headers={"Cache-Control": "private, max-age=3600",
                                                           "X-Content-Type-Options": "nosniff"})
    return Response(status_code=404)


# --- pages: cart -----------------------------------------------------------------------------------------------------

@page()
async def cart_page(ctx: Ctx) -> Response:
    items, _info, lines, total = await _cart_view_data(ctx.uid)
    rows = [{"line": it, "data": lines[it["id"]]} for it in items if it["id"] in lines]
    return render(ctx, "cart.html", rows=rows, total=total, flash=_flash(ctx.request.query_params.get("m")),
                  broken=len(rows) != len(items))


@page(post=True)
async def cart_add(ctx: Ctx, form: dict) -> Response:
    item_id = _int(form.get("item_id"))
    name = await get_item_name_by_id(item_id)
    family = await get_item_family(name) if name else None
    if not family:
        return RedirectResponse("/", 303)
    back = f"/p/{item_id}"
    if family["options"] and family["current"]["variant_of"] is None:     # a product with options: pick one first
        return RedirectResponse(back, 303)
    if (family["current"]["stock"] or 0) <= 0:
        return RedirectResponse(back + "?m=out_of_stock", 303)
    ok, code = await add_to_cart(ctx.uid, name, quantity=max(1, min(_int(form.get("qty"), 1), 99)))
    return RedirectResponse(back + "?m=" + ("added" if ok else code if code in ("cart_full", "cart_qty_max") else "failed"), 303)


@page(post=True)
async def cart_change(ctx: Ctx, form: dict) -> Response:
    line = _int(form.get("line"))
    action = form.get("action")
    if action == "remove":
        await remove_from_cart(line, ctx.uid)
        return RedirectResponse("/cart?m=removed", 303)
    delta = 1 if action == "plus" else -1 if action == "minus" else 0
    code = "ok"
    if delta:
        _ok, code, _qty = await set_cart_item_quantity(line, ctx.uid, delta)
    return RedirectResponse("/cart" + ("?m=cart_qty_max" if code == "cart_qty_max" else ""), 303)


@page(post=True)
async def cart_clear(ctx: Ctx, form: dict) -> Response:
    await clear_cart(ctx.uid)
    return RedirectResponse("/cart", 303)


# --- pages: checkout and orders --------------------------------------------------------------------------------------

async def _checkout_view(ctx: Ctx, values: dict | None = None, error: str | None = None, status: int = 200) -> Response:
    items, _info, lines, total = await _cart_view_data(ctx.uid)
    if not items or not lines:
        return RedirectResponse("/cart", 303)
    fulfillments, methods_pay = available_fulfillments(), available_payment_methods()
    if not fulfillments or not methods_pay:
        return render(ctx, "error.html", 503, message=localize("checkout.unavailable"))
    shipping = await active_methods()
    profile = ctx.user
    saved = {"name": (profile.get("contact_name") or "").strip(), "phone": (profile.get("phone") or "").strip(),
             "address": saved_address(profile)}
    values = values or {"name": saved["name"] or " ".join(
        p for p in (profile.get("first_name"), profile.get("last_name")) if p), "phone": saved["phone"],
        "address": saved["address"], "comment": "", "fulfillment": fulfillments[0], "payment": methods_pay[0],
        "shipping": str(shipping[0]["id"]) if shipping else ""}
    for method in shipping:
        method["fee"] = delivery_fee(method, total)
    return render(ctx, "checkout.html", status, total=total, rows=[{"line": it, "data": lines[it["id"]]} for it in items
                                                                   if it["id"] in lines],
                  fulfillments=fulfillments, payments=methods_pay, shipping=shipping, v=values, error=error,
                  agree=agreement_line(), pickup_address=EnvKeys.PICKUP_ADDRESS, mia=EnvKeys.mia_enabled())


@page()
async def checkout_page(ctx: Ctx) -> Response:
    return await _checkout_view(ctx)


async def _fail_text(code: str, data: dict | None) -> str:
    if code == "out_of_stock":
        data = data or {}
        return localize("checkout.fail.out_of_stock", name=html.escape(str(data.get("item_name", ""))),
                        available=data.get("available", 0))
    known = {"cart_empty": "cart.empty", "cart_items_unavailable": "cart.items_unavailable",
             "price_changed": "cart.price_changed", "invalid_payment_method": "checkout.fail.invalid_payment_method",
             "invalid_fulfillment": "checkout.fail.invalid_fulfillment", "address_required": "checkout.fail.address_required",
             "shipping_required": "checkout.fail.shipping_required", "invalid_shipping": "checkout.fail.invalid_shipping",
             "user_not_found": "checkout.fail.user_not_found"}
    return localize(known.get(code, "errors.something_wrong"))


@page(post=True)
async def checkout_submit(ctx: Ctx, form: dict) -> Response:
    values = {k: str(form.get(k) or "") for k in ("name", "phone", "address", "comment", "fulfillment", "payment", "shipping")}
    items, _info, lines, goods_total = await _cart_view_data(ctx.uid)
    if not items or not lines:
        return RedirectResponse("/cart", 303)

    def again(text: str) -> Any:
        return _checkout_view(ctx, values, text, 400)

    kind = values["fulfillment"]
    if kind not in available_fulfillments():
        return await again(localize("checkout.fail.invalid_fulfillment"))
    if values["payment"] not in available_payment_methods():
        return await again(localize("checkout.fail.invalid_payment_method"))
    try:
        name = validate_customer_name(values["name"])
        phone = validate_phone(values["phone"])
    except ValueError:
        return await again(localize("shop.checkout.bad_contact"))
    address = comment = None
    if values["comment"].strip():
        try:
            comment = clean_text(values["comment"], COMMENT_MAX_LEN)
        except ValueError:
            return await again(localize("shop.checkout.bad_comment"))
    method, fee = None, Decimal(0)
    if kind == Fulfillment.DELIVERY:
        try:
            address = clean_text(values["address"], ADDRESS_MAX_LEN)
        except ValueError:
            return await again(localize("checkout.fail.address_required"))
        methods = await active_methods()
        if methods:
            method = next((m for m in methods if str(m["id"]) == values["shipping"]), None)
            if method is None:
                return await again(localize("checkout.fail.shipping_required"))
            fee = delivery_fee(method, goods_total)

    ok, code, order = await create_order_transaction(
        ctx.uid, fulfillment=kind, customer_name=name, phone=phone, address=address, comment=comment,
        payment_method=values["payment"], use_balance=False, expected_total=goods_total + fee,
        shipping_method_id=method["id"] if method else None,
    )
    if not ok:
        return await again(await _fail_text(code, order))
    log_audit_bg("order_created", user_id=ctx.uid, resource_type="Order", resource_id=str(order["id"]),
                 details=f"total={order['total']}, method={order['payment_method']}, via=web")
    if _notifier_bot is not None:
        try:
            await notify_new_order(_notifier_bot, order)
        except Exception as e:          # the order is placed; a failed staff alert must not undo it
            logger.error("New-order alert for order %s failed: %s", order["id"], e)
    return RedirectResponse(f"/orders/{order['id']}?placed=1", 303)


@page()
async def orders_page(ctx: Ctx) -> Response:
    number = _page_no(ctx.request)
    total = await query_user_orders(ctx.uid, count_only=True)
    rows = await query_user_orders(ctx.uid, (number - 1) * PAGE_SIZE, PAGE_SIZE)
    return render(ctx, "orders.html", orders=rows, number=number, pages=max(1, -(-total // PAGE_SIZE)))


@page()
async def order_page(ctx: Ctx) -> Response:
    order = await get_order(_int(ctx.request.path_params["id"]), ctx.uid)
    if not order:
        return render(ctx, "error.html", 404, message=localize("web.error.404"))
    return render(ctx, "order.html", order=order, placed=ctx.request.query_params.get("placed") == "1",
                  pickup_address=EnvKeys.PICKUP_ADDRESS, pay_pending=order["payment_method"] == PaymentMethod.MIA
                  and order["payment_status"] == "awaiting_payment",
                  mia={"recipient": EnvKeys.MIA_RECIPIENT, "phone": EnvKeys.MIA_PHONE, "iban": EnvKeys.MIA_IBAN})


@page(login=False, age=False)
async def terms_page(ctx: Ctx) -> Response:
    return render(ctx, "legal.html", title=localize("shop.nav.terms"), body=terms_text())


@page(login=False, age=False)
async def privacy_page(ctx: Ctx) -> Response:
    return render(ctx, "legal.html", title=localize("shop.nav.privacy"), body=privacy_text())


def shop_routes() -> list[Route]:
    return [
        Route("/", home), Route("/login", login_page), Route("/login/telegram", login_telegram),
        Route("/logout", logout, methods=["POST"]),
        Route("/age", age_page), Route("/age", age_answer, methods=["POST"]),
        Route("/c/{id:int}", category_page), Route("/search", search_page), Route("/p/{id:int}", product_page),
        Route("/img/{id:int}", picture),
        Route("/cart", cart_page), Route("/cart/add", cart_add, methods=["POST"]),
        Route("/cart/change", cart_change, methods=["POST"]), Route("/cart/clear", cart_clear, methods=["POST"]),
        Route("/checkout", checkout_page), Route("/checkout", checkout_submit, methods=["POST"]),
        Route("/orders", orders_page), Route("/orders/{id:int}", order_page),
        Route("/terms", terms_page), Route("/privacy", privacy_page),
    ]
