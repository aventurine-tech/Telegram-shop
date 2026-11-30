# Decision log

Architecture and product decisions with the reasoning, newest information last in each entry. Format: **Context → Decision →
Consequences**. Add an entry when a choice would otherwise be re-litigated later; never rewrite history — mark an entry
*Superseded by D-xx* instead. (Owner requirements themselves live in `PROJECT_PRINCIPLES.md` §4.)

---

### D-01 One process, one event loop
**Context** small shop, small team, simple deploy (`docker compose up`). **Decision** the bot, the web panel (Starlette/SQLAdmin)
and the background services (`recovery`, `cleanup`, mailing scheduler) run in one asyncio process; no broker, no worker pool.
**Consequences** simple ops; long jobs must be chunked and cancel-aware (mailings send in batches); a restart interrupts running
jobs, so jobs must be restart-safe (D-12).

### D-02 Tests on SQLite, migrations on PostgreSQL
**Context** fast, hermetic unit tests vs. production PostgreSQL behaviour. **Decision** the suite runs against in-memory async
SQLite; CI adds a separate job that runs `alembic upgrade → downgrade -1 → upgrade` on PostgreSQL 16. **Consequences** SQL that
only PostgreSQL understands is verified by the migration job and by hand locally; text comparison of non-ASCII must be done in
Python (SQLite `lower()` is ASCII-only).

### D-03 Canonical name vs translations
**Context** names must be unique lookup keys and shown in three languages. **Decision** `name`/`description` hold the main
language (`BOT_LOCALE`) and are the keys; `name_en/ru/ro` are display-only with fallback to canonical (`pick`). Admin input
in any language is resolved to the canonical row. **Consequences** renames must keep the canonical key stable; the web product
form has **one** name (owner request R-21) and sets all three equal.

### D-04 Weight options are separate product rows
**Context** UMBRA sells 50 g / 200 g with different prices and stock. **Decision** each option is its own `Goods` row
(`variant_of` → head, `variant_label`, name `"<head> · <label>"`); lists/search show heads only; a head with options is a
gateway (not addable to the cart); reviews and picture/description belong to the head. **Consequences** stock, price, sale, cart
and order lines work unchanged per option; renaming a head in the bot does not rename options (web rows do).

### D-05 Two category levels
A category holds subcategories **or** products, never both; parents are always top-level. Keeps navigation simple and the main
menu (top categories) predictable. Promo codes bound to a parent also cover its subcategories.

### D-06 Clean chat
**Context** owner: "I only want the current menu, no history". **Decision** a middleware tracks one *screen* message per private
chat; a bot send during an update deletes the previous screen; the user's own message is deleted after handling; background sends
and sends to other chats are untouched; `CLEAN_CHAT=0` disables. **Consequences** Telegram only lets bots delete messages younger
than 48 h; `/start` sweeps the 100 ids before it; handlers use `outside_screen()` for messages that must stay.

### D-07 The welcome line carries the bottom keyboard
**Context** a reply keyboard needs a message to live on; deleting that message drops the keyboard; Telegram rejects blank,
zero-width and Braille-blank text ("text must be non-empty"); the owner does not want helper text or odd symbols. **Decision**
the carrier is a localized welcome line (*Bun venit la UMBRA / Welcome to UMBRA / Добро пожаловать в UMBRA*); it is excluded from
clean-chat tracking, a new one is sent *before* the screen and replaces the old after it is delivered; on language change the
picker is removed, the welcome line is sent first, then the profile. **Consequences** exactly one short line stays at the top of
the chat (cannot be invisible); history: #9 → #14 (hotfix) → #16 → #17.

### D-08 Stock reservation and MIA timeout
Stock is reserved when the order is created (not at payment) so two buyers cannot take the last unit; an unpaid MIA order is
cancelled and its stock/balance returned after `MIA_PAY_TIMEOUT_MIN`. All of it runs in `orders.py` transactions under row
locks; the web actions reuse them.

### D-09 Orders in the web panel are action-only
Orders are not freely editable (no create/edit/delete); the details page offers only the status moves valid for the order's
state, which call `apply_order_action`. This keeps stock, balance and referral rules impossible to bypass from the panel.

### D-10 Keep SQLAdmin, own its templates
**Context** SQLAdmin 0.16.1 gives CRUD quickly but is English-only and has quirks. **Decision** keep it pinned, override templates
in `bot/web/templates/` (layout, macros, list/create/edit/details/modals, details pages), route every string through `localize()`
(`web.*`), wrap forms with `LocalizedForm`. **Consequences** a SQLAdmin upgrade needs a template diff review; quirks are recorded
in `CLAUDE.md`.

### D-11 Roles are a permission bitmask, shown as tags
11 permission bits; a role may only grant what the grantor has; the web form shows checkbox tags and stores their sum
(owner R-40).

### D-12 Mailings are never resumed after a restart — superseded by D-22
**Context** a restart in the middle of a send could otherwise re-send to people who already got the message. **Decision** on
startup mailings in *sending* become *Interrupted* and are not resumed; the owner can duplicate and send to the remainder.
**Consequences** no duplicate sends; the per-recipient log (4.6) lets staff *Resend to failed* as a new draft; resuming (6.2) is still on the roadmap.

### D-13 Mailing design
Text is sanitised to Telegram's tag set (b, i, u, s, code, pre, spoiler, safe links); placeholders `{first_name|default}` are
resolved per recipient from `bot.get_chat` (from the client records since D-24); batches of 25 with a 1 s pause (well inside ~30 msg/s); caption ≤ 1024 else picture
then text; picture uploaded once and reused by `file_id`; blocked users are skipped and counted; scheduling is stored in UTC and
polled every 15 s by `RecoveryManager`; audiences are computed (language / has orders), NULL language counts as the main language.
Admin-role only (D-19).

### D-14 No client import tool
The owner showed a Botobot export (1,380 clients) but asked for the **functionality** — profiles with username, phone, address and
order history — and explicitly **not** an import. Profiles fill from Telegram (middleware) and from orders (transaction);
the migration back-fills phone/address from existing orders. Clients imported into the Botobot-era bot would also only be
mailable if they had started the *active* bot token.

### D-15 Shipping fee is part of the order total
**Decision** the fee is added to `orders.total` (and stored in `delivery_fee` with the method name) so payment, balance and
referral code needn't change; computed server-side and included in `expected_total`. With **no active shipping method delivery is
free and unpriced** (previous behaviour), so enabling is just adding a method. **Consequences** referral commission is currently
computed on the paid total including the fee (roadmap 6.1); the order stores the method's canonical name only (roadmap 4.10).

### D-16 Profile freshness without write amplification
`ProfileMiddleware` runs after the handler (a new user is created by `/start` itself) and writes only when username/name changed
or the last write is older than 5 minutes (in-memory throttle); failures are swallowed. Phone/address are written by the order
transaction (latest order wins; pickup does not erase the address).

### D-17 Order ownership skipped
"Who is preparing this order" was offered and declined by the owner.

### D-18 Merge strategy
Squash merge into `development` (one PR = one commit = one revert). Dependent PRs merge `development` into themselves
(merge commits, no rebase/force-push). Merge with the **full** head SHA as `expectedHeadSha`. Translation files conflict at the same
anchor when two PRs add keys: keep both sides and drop exact duplicate keys, then run the i18n tests.

### D-19 Mailings are Admin-only
Mass messaging is the riskiest action in the panel; the *Mailings* view and the image route require the Admin web role. Staff
see Orders/Clients/Catalog etc. as before.

### D-20 UMBRA catalog import — superseded by D-21
A crawler/importer for umbramd.com was built (#10); it was never run on the live shop and has been removed (D-21).

### D-21 Catalog is entered by staff
**Context** the owner cancelled the open items *prices per weight* and *Puff/accessories import*. **Decision** products, options, prices and stock are created in the bot or the web panel by staff; the crawler, importer, scraped data and price template were deleted. **Consequences** no import code path to maintain; bulk import may return as a web-panel feature (roadmap 4.1) if the owner asks.

### D-22 Mailings resume after a restart (owner, 2026-10-08; supersedes D-12)
**Context** the owner asked for mailings that carry on after a restart. **Decision** on startup a mailing still *sending* that started less than 24 hours ago goes back to *scheduled* (due now) and is claimed again; the sender skips everyone the per-recipient log (4.6) already lists (sent, blocked or failed) and the counters carry on. An older one is marked *Interrupted* as before. `MAILING_RESUME=0` restores the old behaviour. **Consequences** the log was written once per batch of 25, so a crash between sending a batch and logging it could send that batch's messages twice (fixed by D-24: one log line per person, straight after their message); failed people are not retried automatically (use *Resend to failed*).

### D-23 Two-step sign-in is optional (owner, 2026-10-08)
**Context** the owner asked for 2FA on panel accounts, "optional, not forced for users". **Decision** time-based codes (RFC 6238, any authenticator app) plus 8 one-time backup codes, switched on by each person under *My account*; never required by the shop. The second step is a field on the normal login form (no half-signed-in state). The secret is stored encrypted with a key derived from `SECRET_KEY`; used codes cannot be replayed; an Admin can reset an account. **Consequences** no QR code at first (people typed the setup key) — added the same day as a server-drawn SVG QR (`segno`, pure Python), the typed key stays as fallback; rotating `SECRET_KEY` locks 2FA accounts out until reset; the login limiter stays per-process.

### D-24 Mass messages after the second Telegram block (owner, 2026-11-24)
**Context** Telegram blocked the bot again and the owner asked for the sending-side risks to be fixed. The audit ranked the causes: (1) the catalog itself — the [Bot Developer Terms](https://telegram.org/tos/bot-developers) forbid bots that "sell or facilitate the sale of illegal, pirated, regulated or questionable goods", and tobacco is regulated; no code change addresses this, it is the owner's decision; (2) spam reports — the in-bot broadcast wrote to everyone, ignored the opt-out and had no unsubscribe button, and people who had blocked the bot were tried again by every mailing; (3) request bursts — 25 parallel sends a second per mailing plus one `get_chat` per person, with several mailings able to overlap; (4) a restart could repeat a batch. **Decision** (2)–(4) are fixed in code: one audience rule for every mass message (`mailings._audience`), `users.unreachable_since` set on Telegram's *Forbidden* and cleared by the profile refresh when the person uses the bot again, a process-wide `SendPacer` (~20 messages a second for all bulk senders together, a "retry after" pauses all of them), placeholders from our own records, one delivery-log line per person straight after their message. **Consequences** a person who unblocks the bot is mailable again after their next tap that refreshes the profile (the profile middleware writes at most every 5 minutes per person); a hard kill can still repeat the few messages that were in flight; back-in-stock notices are paced and remember refusals but carry no unsubscribe button, because the person asked for that one message; a mailing stopped by a normal shutdown is still marked *Interrupted* rather than resumed (unchanged).

### D-25 Telegram's bot rules: commands, terms, privacy, own data (owner, 2026-11-24)
**Context** the owner asked for the bot to be checked against <https://core.telegram.org/bots> and the Bot Developer Terms, then for every gap that code can close. Found: no `/help` and `/settings` (asked of every bot); no terms, no agreement before a purchase and no `/support` (payments page, live checklist); no privacy policy although phone numbers and addresses are stored (Terms 4); customers could not ask for their data or its deletion themselves (Terms 4.2, Standard Bot Privacy Policy 7.3); the database is not encrypted at rest (Terms 4.4). **Decision** the five commands are added to the ☰ menu; the terms and the policy are drafts kept in `bot/i18n/strings_legal.py` in all three languages, with the seller named from `SELLER_INFO` and an optional 18+ clause (`ADULTS_ONLY`); pressing *Confirm* under a summary that names both texts is the customer's agreement; *Delete my data* runs `erase_client` at once after one confirmation, because a request that waits for staff is a request that gets forgotten. `/terms` and `/privacy` are sent outside the clean-chat screen and do not clear the FSM state, so the checkout that points at them survives being read. **Consequences** the texts are drafts, not legal advice: the owner confirms the seller details, the 18+ switch and the wording of clause 5. Encryption at rest cannot be solved in the application; it is an operator item (encrypted server disk, `docs/SECURITY.md` §5). Nothing here changes the first cause recorded in D-24: the terms forbid selling regulated goods, whatever the bot's texts say. After *Delete my data*, a person who keeps using the bot is given their Telegram name and @username again by the profile refresh.

### D-26 Terms and privacy completed from the seller's website (owner, 2026-11-24)
**Context** the owner asked for the D-25 drafts to be filled in from <https://umbramd.com> and adjusted "the way you think is correct". The website gives the legal entity (name, IDNO, registered address), an 18+ gate, a user agreement under Moldovan law with a 15-calendar-day answer to any claim, the consumer protection agency and a short privacy section. It gives **no** delivery, payment or return rules. It also declares itself intended **only for economic agents** that make, import or sell tobacco products (Law 278/2007 art. 21(2)), and art. 25(1)(c) of the same law forbids selling tobacco and related products over the internet (heated tobacco excepted). **Decision** texts: Moldovan law, 15-day answers, the two authorities a person can complain to, a 14-day return of unopened goods, and a plainer account of who touches the data. Settings: `ADULTS_ONLY` defaults to on, because the first catalog is tobacco and a missing `.env` line must not remove the age clause; `BUSINESS_ONLY` adds the website's trade-only wording but stays off until the owner says that this is who orders in the bot, because it is a statement of fact about the shop. The seller's name is still set only in the server `.env` (`SELLER_INFO`), never in the repository. **Not decided here** whether the bot may sell this catalog to consumers at all: that is a legal question for the owner (and the reason Telegram's own rules are a risk, D-24). **Consequences** the owner adds `SELLER_INFO` to `.env`, chooses `BUSINESS_ONLY`, and has a lawyer read both texts; a text change here does not make a sale lawful.

### D-27 The bot takes pre-orders, it does not sell (owner, 2026-11-24)
**Context** after D-26 the owner was told that Law 278/2007 art. 25(1)(c) forbids selling tobacco and related products over the internet. The owner's decision: "we will not make online sales, this will be a pre-order, we will call it like this". **Decision** customer-facing texts in all three languages say *pre-order*; the terms state that a pre-order reserves the products and that the sale takes place at handover, after an age check; the payment clause is built from the payment methods that are switched on, so a shop with no `MIA_*` details truthfully says that nothing is paid in the bot. Staff-facing texts, code names, tables and callback data keep the word *order*: they are internal. **Told to the owner** a name does not change what a transaction is: the model is credible with payment on receipt only (no MIA advance) and a handover where age can be checked (pickup or the shop's own courier); a lawyer should confirm it; and Telegram's Bot Developer Terms also cover bots that "facilitate the sale" of regulated goods, so the risk of another block (D-24) stays. **Also decided (owner, same day)** the bot asks "Are you 18 or over?" once, right after the language and before the menu or the catalog, as the seller's website does: `users.age_confirmed_at`, router `user/age_gate.py` placed second in the router order. The texts the question points at, help, support, the language choice and *Delete my data* stay reachable before the answer; *No* is not stored. Staff are asked too: one tap, and no special case to maintain. It is a self-declaration, not proof: the real check is at handover. **Consequences** new customer-facing strings must say *pre-order* (a test checks every language); a handler that must work before the age answer has to be listed in `age_gate.OPEN_COMMANDS` / `OPEN_CALLBACKS`.

### D-28 A web storefront next to the bot, sign-in with Telegram (owner, 2026-11-30)
**Context** the owner asked whether the shop can move to a self-hosted web interface and then for an online shop where customers sign in with Telegram to make orders; Telegram Mini Apps were raised as an option. **Decision** the storefront lives in the existing Starlette app (`bot/web/shop.py`, templates in `bot/web/shop_templates/`) so it shares the database, the order code and the staff alerts; it is off by default (`WEB_SHOP_ENABLED`). Sign-in is the Telegram Login Widget verified with the bot token (`bot/web/shop_auth.py`); everything but the login page and the legal texts needs a signed-in, adult, unblocked customer, which also keeps the catalog off the open internet. Pre-order wording, `ADULTS_ONLY`/`BUSINESS_ONLY`, `SELLER_INFO` and payment on receipt are unchanged (D-26, D-27). **Told to the owner** (1) login still depends on a Telegram bot: if it is blocked, web sign-in stops, so a separate login bot is supported; (2) a Mini App is launched by a bot and falls with it, and the Bot Developer Terms on regulated goods apply to it too; it can be added later (`initData` check, same pages); (3) a public web shop is more visible than the bot, so the art. 25 question from D-26/D-27 matters more. **Consequences** the reverse proxy must not publish `/admin`, `/metrics` or `/health`; the widget needs `/setdomain` in BotFather; new customer-facing strings say *pre-order*.
