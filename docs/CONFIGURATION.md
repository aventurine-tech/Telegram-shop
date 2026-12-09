# Configuration manual

🌐 **English** · [Română](CONFIGURATION.ro.md) · [Русский](CONFIGURATION.ru.md)

Everything an operator can set on this shop, in one place: **environment variables** (the `.env` file), then the
**settings you change while the bot runs** (in the bot's admin menu and in the web panel), then the **fixed limits** that
are built into the code.

Every statement here was checked against the code (`bot/misc/env.py` and the places that read each value). The file
`.env.example` lists the same variables with short comments; this manual adds what each one really does.

- [How the `.env` file is read](#how-the-env-file-is-read)
- [Environment variables](#environment-variables) — required · orders & payments · fulfilment · alerts · customer-facing
  text · language & chat · logging · web panel · Redis · PostgreSQL · webhook · cleanup · Docker
- [Runtime settings (no restart)](#runtime-settings-no-restart)
- [Fixed limits](#fixed-limits-built-into-the-code)
- [Recipes](#recipes)
- [Troubleshooting](#troubleshooting)

---

## How the `.env` file is read

- **Manual run** (`python run.py`): `run.py` loads `.env` from the working directory (`python-dotenv`) before the bot starts.
- **Docker** (`docker compose up`): the `db` and `bot` services read `.env` through `env_file`. After editing `.env`,
  run `docker compose restart bot` (a restart is enough; no rebuild). Changes to `POSTGRES_*` need the database
  container recreated too, and the database user/password only take effect the first time its volume is created.
- Values are read **once, at start**. There is no reload: change `.env`, restart the bot.
- All values are text. A number must be a plain integer (`30`, not `30.5` or `30 min`): a bad number stops the bot at start
  with a `ValueError`.
- **On/off switches** use `1` for on and `0` for off. Stick to those two: most switches compare the text with exactly `"1"`,
  so `true` or `yes` would count as *off*. The only switches that accept other spellings are `ADULTS_ONLY`, `CLEAN_CHAT`
  and `ADMIN_COOKIE_SECURE`; their rows say which.
- Never commit `.env`. Never overwrite a live `.env` with `.env.example`: add new variables by hand.
- Values containing `#`, spaces or `\n` should be quoted in `.env`, for example `RULES="1. Be kind\n2. No spam"`.

---

## Environment variables

Legend: **Required** = the bot does not start without it. Defaults are the ones in the code (`bot/misc/env.py`); where
`.env.example` ships a different value that is stated.

### 1. Required

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `TOKEN` | Bot token from [@BotFather](https://t.me/BotFather). | **required** | `123456:ABC-DEF...` |
| `OWNER_ID` | Numeric Telegram ID of the owner (integer). That person gets the OWNER role on `/start`, receives error alerts, and is the fallback support contact when `HELPER_ID` is empty. Find it with [@userinfobot](https://t.me/userinfobot). | **required** | `123456789` |
| `POSTGRES_DB` | Database name. | **required** | `telegram_shop` |
| `POSTGRES_USER` | Database user. | **required** | `shop_user` |
| `POSTGRES_PASSWORD` | Database password (URL-escaped automatically). Use a strong one: `openssl rand -base64 32`. | **required** | — |

### 2. Orders & payments

The shop sells physical goods and accepts exactly two payment methods: **MIA** (instant transfer, verified by staff) and
**COD** (cash on delivery / pickup).

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `PAY_CURRENCY` | Currency code printed after every price. Display only: it does not convert anything. | `MDL` | `MDL`, `EUR`, `RON` |
| `MIA_RECIPIENT` | Name of the MIA account holder, shown to the customer when they choose MIA. | empty | `SRL Exemplu` |
| `MIA_PHONE` | Phone number linked to the MIA account (customers can pay to a number). | empty | `+37360000000` |
| `MIA_IBAN` | IBAN shown as an alternative way to pay. | empty | `MD00XX000000000000000000` |
| `MIA_PAY_TIMEOUT_MIN` | Minutes a customer has to pay an MIA order. An unpaid order is then cancelled automatically, its stock released and the customer told. The check runs every minute. Also quoted in `/terms`. | `120` | `120` |
| `MIA_REMIND_BEFORE_MIN` | Remind the customer **once**, this many minutes before an unpaid MIA order expires. `0` = never. Orders whose whole window is shorter than this are never reminded. | `30` | `30` |
| `STALE_PAYMENT_ALERT_MIN` | Alert staff **once** when a customer pressed "I've paid" and nobody has verified it after this many minutes. `0` = never. | `30` | `30` |
| `STALE_ORDER_ALERT_MIN` | Alert staff **once** when a new cash (COD) order is still untouched after this many minutes. `0` = never. | `60` | `60` |
| `COD_ENABLED` | `1` = offer cash on delivery / on pickup. | `1` | `1` |
| `REFERRAL_PERCENT` | Referral commission, in percent of the order, paid to the referrer when a referred customer's order is **completed**. Integer 0–99; `0` turns the referral programme off. A value outside 0–99 logs a warning and is clamped. | `0` | `5` |
| `MIN_AMOUNT` / `MAX_AMOUNT` | Allowed range (integers) for an admin's manual balance top-up or deduction in the bot. If `MIN_AMOUNT >= MAX_AMOUNT` a warning is logged and every change is rejected. | `1` / `100000` | `1` / `100000` |

**MIA is offered only when at least one of `MIA_RECIPIENT`, `MIA_PHONE`, `MIA_IBAN` is set.** If MIA is not configured
and `COD_ENABLED` is not `1`, the bot logs a warning and customers cannot check out.

### 3. Delivery & pickup

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `DELIVERY_ENABLED` | `1` = customers may choose delivery. | `1` | `1` |
| `PICKUP_ENABLED` | `1` = customers may choose pickup. | `1` | `1` |
| `PICKUP_ADDRESS` | Shown to customers who choose pickup (at checkout and on the order). | empty | `Chisinau, str. Exemplu 1, 9-18` |
| `DELIVERY_INFO` | Free-text note shown to customers who choose delivery (areas, cost, timing). | empty | `Chisinau: next day. Other towns: 2-3 days.` |

If both `DELIVERY_ENABLED` and `PICKUP_ENABLED` are off, a warning is logged and nobody can check out. Delivery *prices*
are not an env setting: they are the **shipping methods** you create in the panel (see runtime settings).

### 4. Alerts to staff

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `ORDERS_CHAT_ID` | Optional extra chat/group that also receives new-order and stale-order alerts. Add the bot to the group first. A numeric ID (`-100…`) or an `@username`. Staff holding the `ORDERS` permission always get alerts in private chat regardless. | empty | `-1001234567890` |
| `ERROR_ALERTS` | `1` = message the owner (one short line, no traceback) when the bot logs an error: the same problem at most once per 10 minutes, at most 5 alerts per 10 minutes, the rest as one summary line. `0` = off. | `1` | `1` |
| `ERROR_ALERT_CHAT_ID` | Optional extra chat/group that also receives error alerts. | empty | `-1001234567890` |
| `ERROR_ALERT_POLLING_FAILURES` | Short Telegram polling errors (timeouts, dropped connection, Bad Gateway) are retried by the bot itself and do not alert. Only this many failures in a row (about 5 s apart) send one alert, then one "connection is back" note. | `12` | `20` |
| `MAILING_RESUME` | `1` = a mailing that was still sending when the bot restarted carries on with the people it had not reached (only if it started less than 24 hours ago; nobody gets it twice). `0` = such a mailing is marked *Interrupted* instead. | `1` | `1` |

### 5. Customer-facing links & legal text

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `CHANNEL_URL` | Telegram news channel. The channel username is taken from it; with `CHANNEL_ID` it enables the channel button / subscription check and the new-product posts. | empty | `https://t.me/myshop` |
| `CHANNEL_ID` | Numeric channel ID. Wins over the username from `CHANNEL_URL` (needed for private channels). A non-numeric value is ignored with a warning. | empty | `-1001234567890` |
| `HELPER_ID` | Telegram ID of the support person. Used for the Support button and `/support`; when empty, the owner (`OWNER_ID`) is used. | empty | `987654321` |
| `RULES` | Text of the "Rules" screen. When empty, the Rules button answers "rules not set". | empty | `"1. Be respectful\n2. No spam"` |
| `SELLER_INFO` | Who the shop is, named in `/terms` and `/privacy`: legal name, registration number (IDNO), registered address, on one line without quotes. Empty = "the shop that runs this bot". Telegram and customers expect a real seller here. | empty | `SRL Exemplu, IDNO 1000000000000, Chisinau` |
| `ADULTS_ONLY` | `1` (also `true`/`yes`/`on`) = adults only: `/terms` gets an 18+ clause, the checkout summary asks the customer to confirm they are 18 or over, and the bot asks **"Are you 18 or over?"** once, after language selection and before the menu or catalog (the answer is kept in `users.age_confirmed_at`; *No* keeps the bot closed). `0` = off, only for a catalog that may be sold to anyone. | `1` | `0` |
| `BUSINESS_ONLY` | `1` (also `true`/`yes`/`on`) = the shop accepts pre-orders only from trade businesses (Law 278/2007 art. 21(2)), as the seller's website says; `/terms` and the checkout line say so. It includes the 18+ rule and the age question. Set it only if that is really who orders here. | `0` | `1` |
| `REVIEWS_ENABLED` | `1` = product reviews on (customers can review; the panel shows the Reviews page). `0` = off. | `1` | `1` |

### 6. Language & chat behaviour

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `BOT_LOCALE` | Default language for people who have not chosen one yet and for system text: `en`, `ru` or `ro`. Every user is asked for their language at `/start` and it is remembered. An unknown value falls back to `ru`. | `ru` | `ro` |
| `CLEAN_CHAT` | `1` (default) = keep the chat down to the current menu: bot messages replace each other and the user's own messages are removed once handled. `0`, `false`, `no` or `off` = keep the full history. Read directly from the environment (not in `bot/misc/env.py`). | `1` | `1` |
| `SHOP_TIMEZONE` | The shop's clock (IANA name). Mailing times typed in the web panel are in this timezone. | `Europe/Chisinau` | `Europe/Chisinau` |

### 7. Logging

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `BOT_LOGFILE` | Path of the main log file. Used only when `LOG_TO_FILE=1`. | `logs/bot.log` | `logs/bot.log` |
| `BOT_AUDITFILE` | Path of the audit-trail file. | `logs/audit.log` | `logs/audit.log` |
| `LOG_TO_STDOUT` | `1` = log to the console (`docker compose logs -f bot`). | `1` | `1` |
| `LOG_TO_FILE` | `1` = write the log files. | `1` | `1` |
| `DEBUG` | `1` = verbose logging. | `0` | `0` |

### 8. Web admin panel

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `ADMIN_HOST` | Address the panel binds to. `localhost` / `127.0.0.1` keeps it on this machine only. (Legacy alias `MONITORING_HOST` is still read if `ADMIN_HOST` is unset.) | `localhost` | `127.0.0.1` |
| `ADMIN_PORT` | Panel port (integer). Legacy alias `MONITORING_PORT`. | `9090` | `9090` |
| `ADMIN_USERNAME` | Login of the **first** web admin account. Used only when no web account exists yet; afterwards accounts are managed in the panel. | `admin` | `owner` |
| `ADMIN_PASSWORD` | Password of that first account, same rule. Change it under *My account* afterwards. | `admin` | a strong password |
| `SECRET_KEY` | Signs the admin session cookie and encrypts stored two-step sign-in secrets. Generate with `python -c "import secrets; print(secrets.token_hex(32))"`. Changing it logs everyone out **and** makes two-step secrets unreadable (an Admin must reset those accounts). | `change-me-in-production` | 64 hex characters |
| `ADMIN_COOKIE_SECURE` | Mark the session cookie `Secure` (HTTPS only). `auto` = on unless the panel is loopback-only. Force with `1` / `0` (also `true/yes`, `false/no`) when a reverse proxy terminates TLS. | `auto` | `auto` |
| `WEB_SHOP_ENABLED` | `1` serves the customer web storefront at `/` (catalog, cart, checkout, order history; customers sign in with Telegram). The staff panel stays at `/admin`. `0`: `/` opens the panel as before. Needs a public HTTPS domain, `/setdomain` for the login bot in BotFather, and a reverse proxy that forwards everything **except** `/admin`, `/metrics` and `/health`. | `0` | `1` |
| `WEB_LOGIN_BOT_TOKEN` | Token of the bot whose *Log in with Telegram* button signs customers in. Empty: the main bot (`TOKEN`). A separate small bot works: Telegram ids are global, so customers keep their cart, orders and 18+ answer. | empty | `123456:ABC…` |
| `WEB_LOGIN_BOT_USERNAME` | Username (without `@`) of that bot. Empty: read from the main bot at start. Set it when `WEB_LOGIN_BOT_TOKEN` is set. | empty | `umbra_login_bot` |

**Safety interlock:** the bot **refuses to start** if `SECRET_KEY` or `ADMIN_PASSWORD` is still the default *and* the panel is
reachable, meaning `ADMIN_HOST` is not loopback or `WEBHOOK_ENABLED=1`. On a loopback-only bind it only logs a warning.

### 9. Redis (FSM storage and cache)

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `REDIS_ENABLED` | `1` = Redis for conversation state and caching. `0` = in-memory only: conversation state is lost on restart, and there is no cache. If Redis is enabled but unreachable at start, the bot falls back to memory with a warning. | `1` | `1` |
| `REDIS_HOST` | Redis host. | `localhost` | `redis` |
| `REDIS_PORT` | Redis port (integer). | `6379` | `6379` |
| `REDIS_DB` | Redis database number (integer). | `0` | `0` |
| `REDIS_PASSWORD` | Redis password. The code default is empty, but **with the bundled Docker Redis it must be non-empty** (an empty value crashes the container; compose falls back to `changeme_redis_pass`). Change it in production. | empty (`.env.example`: `changeme_redis_pass`) | a strong password |

Maintenance mode is also kept in Redis (so it survives a restart). With `REDIS_ENABLED=0` it resets to *off* on restart.

### 10. PostgreSQL

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `POSTGRES_HOST` | Database host. | `localhost` | `db` |
| `DB_PORT` | Database port (integer). | `5432` | `5432` |
| `DB_POOL_SIZE` | Connections kept in the pool (integer). Raise if a busy shop waits on connections. | `10` | `10` |
| `DB_MAX_OVERFLOW` | Extra connections allowed during bursts (integer). | `20` | `20` |

(`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` are in the Required table.)

### 11. Webhook mode (optional; default is long polling)

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `WEBHOOK_ENABLED` | `1` = receive updates by webhook instead of polling. It only takes effect when `WEBHOOK_URL` is also set. Counts as "panel is exposed" for the safety interlock above. | `0` | `0` |
| `WEBHOOK_URL` | Public base URL; the bot registers `WEBHOOK_URL + WEBHOOK_PATH` with Telegram. | empty | `https://shop.example.com` |
| `WEBHOOK_PATH` | Path of the endpoint. | `/webhook` | `/webhook` |
| `WEBHOOK_SECRET` | Secret token Telegram sends in `X-Telegram-Bot-Api-Secret-Token`; requests without it get 403. Set one. | empty | a random string |
| `WEBHOOK_HOST` | Bind address of the webhook listener (its own small app, **not** the admin panel). | `0.0.0.0` | `0.0.0.0` |
| `WEBHOOK_PORT` | Port of the webhook listener (integer). Point the reverse proxy here only. | `8080` | `8080` |

### 12. Automatic cleanup

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `AUDIT_RETENTION_DAYS` | Audit-log rows older than this many days are deleted by a daily job (about 04:00 UTC). `0` or negative disables the sweep. | `90` | `90` |

### 13. Docker only

| Variable | Purpose | Default | Example |
|---|---|---|---|
| `PUID` / `PGID` | User/group ID the container runs as, so `./logs` and `./data` are writable by your host user. Run `id` on the host. Set only if you hit permission errors on Linux. | `1000` / `1000` | `1000` |

In `docker-compose.yml` the `bot` service **overrides** `POSTGRES_HOST=db`, `REDIS_HOST=redis`, `REDIS_PORT=6379`,
`REDIS_DB=0`, `ADMIN_HOST=0.0.0.0` and `ADMIN_PORT=9090`. Values for those in `.env` are ignored by the container. The
panel is published on `127.0.0.1:9090` of the host only.

---

## Runtime settings (no restart)

These are changed while the bot is running. They are stored in the database (or Redis), not in `.env`.

### In the bot (🎛 Admin panel)

The admin menu shows only the buttons the person's role allows.

| Setting | Where | Permission | What it does |
|---|---|---|---|
| **Maintenance mode** | Admin panel → *Maintenance mode* toggle | `SETTINGS` | While on, regular users get a "maintenance" message; anyone with an admin permission keeps working. Stored in Redis for 30 days. |
| **Roles & permissions** | Admin panel → Roles | `ADMINS` | Create custom roles by toggling permissions and assign them. You cannot grant a permission you do not hold; built-in `USER`, `ADMIN`, `OWNER` cannot be deleted. |
| **Catalog & stock** | Admin panel → Shop / Goods / Categories | `CATALOG` | Categories (optionally under a parent), products, pictures, stock (set exact, or +N / −N), per-language names and descriptions, weight options, time-limited sale (% off with an expiry). Staff add products by hand; there is no importer. |
| **Promo codes** | Admin panel → Promo | `PROMO` | Create/edit/delete promo codes: discount type (percent, fixed amount or balance credit), scope (whole shop, a category or one product), maximum uses (0 = unlimited), expiry, active flag. A promo stacks on top of a sale price. |
| **Orders** | Admin panel → Orders | `ORDERS` | Confirm / reject MIA payments, confirm, ship, complete or cancel orders, add a tracking note. Holders receive order alerts. |
| **Users, blocking, balance** | Admin panel → Users | `USERS`, `BALANCE` | View/block/unblock customers; top-up or deduct balance within `MIN_AMOUNT`…`MAX_AMOUNT`. |
| **Broadcast** | Admin panel → Broadcast | `BROADCAST` | Message all reachable customers (skips people who unsubscribed, were blocked by staff, or blocked the bot). |
| **Statistics & logs** | Admin panel → Shop | `STATS` | Statistics; download the bot and audit logs (up to 50 MB). |

Permission values: `USE` 1 · `BROADCAST` 2 · `SETTINGS` 4 · `USERS` 8 · `CATALOG` 16 · `ADMINS` 32 · `OWNER` 64 · `STATS` 128 ·
`BALANCE` 256 · `PROMO` 512 · `ORDERS` 1024. A role's value is the sum (USE + ORDERS = `1025`).

**For customers** (stored per person): the 18+ answer (asked once while `ADULTS_ONLY` or `BUSINESS_ONLY` is on), language (`/language`), news mailings on/off and privacy (`/settings`), saved
name / phone / city / address (*Profile → My details*), favorites. Customer texts say *pre-order*; the staff side says *orders*. `/help`, `/support`, `/terms`, `/privacy` and the
other ☰ menu commands are built in.

### In the web panel (`/admin`)

Sidebar groups: **Orders · Clients · Payments · Catalog · Marketing · Settings · Log out**.

| Setting | Where | Who | What it does |
|---|---|---|---|
| **Shipping methods** | Catalog → Shipping | Staff/Admin | Delivery methods with a name per language, **price**, optional **free from** amount, active flag and position. With at least one active method the customer picks one after typing the address and its price is added to the order; with none, delivery is free and unpriced. |
| **Products, categories** | Catalog | Staff/Admin | One name per product, descriptions per language, weight options, pictures, stock, sale. |
| **Mailings** | Marketing → Mailings | Admin | Title, audience (all, by language, with/without orders), text with formatting and placeholders, one picture, and **when**: draft / send now / scheduled (in `SHOP_TIMEZONE`). Options: no link previews, silent, forbid forwarding. Mailings carry a *Stop these messages* button. |
| **Promo codes, reviews** | Marketing | Staff/Admin | Same promo codes as in the bot; review moderation. |
| **Clients** | Clients → Customers | Staff/Admin | Profile fields, language, balance, blocked flag, staff notes, order history. *Erase personal data* is available per client. |
| **Roles** | Settings → Roles | Admin | Permissions as ticked tags; the number is calculated. |
| **Web accounts** | Settings → Web accounts | Admin | Create, disable, delete accounts; level **Admin** (everything) or **Staff** (everything except web accounts). You cannot delete, disable or demote yourself; the last active Admin is protected. |
| **My account** | Settings → My account | Everyone | Own password (8–128 characters), panel language, your Telegram ID (needed for *Send test to me*), optional **two-step sign-in** (authenticator app + 8 one-time backup codes). An Admin can reset a lost second step. |
| **Audit log** | Settings → Audit log | Panel users | Read-only trail of who did what (kept `AUDIT_RETENTION_DAYS` days). |
| **Theme / language** | Sidebar / login page | Everyone | Light/dark switch (follows the system, then remembered in the browser); panel language en/ru/ro (cookie, one year). |

Orders cannot be freely edited in the panel: each order page offers only the moves valid for its state, and they run
through the same code as the bot.

Monitoring endpoints: `/health` (public: only `healthy` / 503; full detail when signed in), `/metrics`,
`/metrics/prometheus` (sign-in required), `/export/{users,orders,operations}` (CSV).

---

## Fixed limits built into the code

These are **not** configurable without changing the code:

| What | Value |
|---|---|
| Per-user request rate (bot) | 30 requests / 60 s; browsing 60 / 60 s; purchases 5 / 60 s; searches 10 / 60 s; slash commands 20 / 60 s. Exceeding the global limit bans the user for 5 min. Admins bypass. |
| Web login | 5 failed attempts per IP, then a 15-minute lockout (in memory, per process). |
| Conversation state (Redis) | 1 hour. |
| Cache lifetimes | 5 min default; statistics 1 min / 5 min. |
| Role cache | 5 min (30 s for "no role"). |
| Pictures | JPEG / PNG / WEBP, at most 10 MB and 50 megapixels. |
| Names / descriptions | name ≤ 100 chars, description ≤ 4000. Product price ≤ 99,999,999; stock ≤ 1,000,000. |
| Customer details | name ≤ 100, phone ≤ 32, address ≤ 500, comment ≤ 500, tracking note ≤ 300. |
| Mailing text | 4096 characters (1024 with a picture); about 20 messages/s shared by all mass sends. |
| Error alerts | same problem once per 10 min; max 5 per 10 min. |
| Order lists in the bot | 10 per page. |
| Languages | `en`, `ru`, `ro`. |

---

## Recipes

**Minimal local start**

```env
TOKEN=<from BotFather>
OWNER_ID=<your id>
POSTGRES_DB=telegram_shop
POSTGRES_USER=shop_user
POSTGRES_PASSWORD=<strong>
```

Everything else has defaults; with the default `ADMIN_*` values the panel works only on `localhost`.

**Production on a server (Docker, panel behind HTTPS)**

1. Set strong `SECRET_KEY`, `ADMIN_PASSWORD`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`.
2. Set `MIA_RECIPIENT` / `MIA_PHONE` / `MIA_IBAN`, `PICKUP_ADDRESS`, `DELIVERY_INFO`, `SELLER_INFO`, `PAY_CURRENCY`.
3. Set `ORDERS_CHAT_ID` to a staff group; give packers a role with `ORDERS` (+ `USE`).
4. Put a reverse proxy with TLS in front of `127.0.0.1:9090`; keep `ADMIN_COOKIE_SECURE=auto` (or `1`).
5. `docker compose up -d --build`, send `/start` once, then follow the first-run checklist in the README.

**Cash only (no MIA):** leave all three `MIA_*` empty and keep `COD_ENABLED=1`.

**MIA only:** set a `MIA_*` value and `COD_ENABLED=0`.

**Pickup only:** `DELIVERY_ENABLED=0`, set `PICKUP_ADDRESS`.

**Turn off alerts you do not want:** `MIA_REMIND_BEFORE_MIN=0`, `STALE_PAYMENT_ALERT_MIN=0`, `STALE_ORDER_ALERT_MIN=0`,
`ERROR_ALERTS=0`.

**Use a webhook:** `WEBHOOK_ENABLED=1`, `WEBHOOK_URL=https://…`, `WEBHOOK_SECRET=<random>`; proxy
`WEBHOOK_HOST:WEBHOOK_PORT` only. Real `SECRET_KEY` and `ADMIN_PASSWORD` are mandatory in this mode.

---

## Troubleshooting

| Symptom | Cause |
|---|---|
| `Missing required environment variable: …` at start | One of `TOKEN`, `OWNER_ID`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` is empty or missing. |
| `ValueError: invalid literal for int()` | A numeric variable contains text or decimals. |
| `Refusing to start: the admin panel is reachable …` | Default `SECRET_KEY` / `ADMIN_PASSWORD` with a non-loopback `ADMIN_HOST` or webhook mode. Set real values. |
| Customers cannot check out | No payment method (no `MIA_*`, `COD_ENABLED=0`) or both fulfilment options off. A warning is logged at start. |
| MIA option does not appear | None of `MIA_RECIPIENT`, `MIA_PHONE`, `MIA_IBAN` is set. |
| Redis container restarts in a loop | `REDIS_PASSWORD` is empty. |
| `Using MemoryStorage` warning | `REDIS_ENABLED=0` or Redis unreachable: states and maintenance mode are lost on restart. |
| Permission denied on `logs/` or `data/` (Linux Docker) | Set `PUID` / `PGID` to your host user. |
| Setting changed in `.env` has no effect | The bot was not restarted; or the variable is one that compose overrides (see §13). |
| Two-step accounts cannot sign in after changing `SECRET_KEY` | Stored secrets are unreadable; an Admin must reset those accounts. |
