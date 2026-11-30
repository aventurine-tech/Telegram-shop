# Changelog

All notable changes to this project. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project is
not versioned with releases yet, so entries are grouped by merged pull request (newest first) under **Unreleased** — the state
of the `development` branch. `main` still holds the original upstream code and is promoted manually by the owner.

**How to maintain this file** (see `docs/GIT_WORKFLOW.md`): every PR adds its entry here in the same PR — *Added / Changed /
Fixed / Removed / Database / Security*, one line per user-visible change, with the PR number. A hotfix gets its own entry.
When `development` is promoted to `main`, the Unreleased block becomes a dated release heading.

## [Unreleased] — `development`

### Web storefront with Telegram sign-in (2026-11-30)
Customers can browse and place pre-orders in a browser, next to the bot. Off by default (`WEB_SHOP_ENABLED=0`).
- **Added** a customer storefront served by the existing web app at `/` (the staff panel stays at `/admin`): catalog with categories and search, product pages with weight options and pictures, cart, checkout (pickup or delivery, delivery methods, payment on receipt or MIA when set), *My pre-orders*, `/terms` and `/privacy`. en/ru/ro, light and dark.
- **Added** sign-in with the **Telegram Login Widget**: the signature is checked on the server with the bot token, a login older than a day is refused, the account is the same Telegram account as in the bot (cart, orders, language and the 18+ answer are shared). `WEB_LOGIN_BOT_TOKEN` / `WEB_LOGIN_BOT_USERNAME` allow a separate small bot for sign-in.
- **Added** the 18+ question before the catalog (same `ADULTS_ONLY` / `BUSINESS_ONLY` rules and the same `users.age_confirmed_at`); nothing but the login page, `/terms` and `/privacy` is visible without signing in.
- **Changed** orders placed on the web use `create_order_transaction` and the same staff alert in Telegram, so stock, prices, promo lines already in a cart, delivery fees and audit entries behave as in the bot (audit entries say `via=web`).
- **Security** signed, HttpOnly, `SameSite=Lax` session cookie (14 days) separate from the panel session; a per-session token on every form; blocked users cannot sign in; other customers' orders return 404.
- **Not included** entering a promo code on the web (a code already on a cart line from the bot is applied), paying with store balance, reviews, favorites.

### Configuration manual (2026-11-30)
- **Added** `docs/CONFIGURATION.md`: every environment variable (purpose, default, example, which are required), the settings changed while the bot runs (bot admin menu and web panel), the limits built into the code, recipes and troubleshooting. Checked against `bot/misc/env.py` and the code that reads each value. Also in Romanian (`CONFIGURATION.ro.md`) and Russian (`CONFIGURATION.ru.md`). The three versions document `ADULTS_ONLY` (on by default) and `BUSINESS_ONLY` and the 18+ question.
- **Changed** `.env.example` ships `BOT_LOCALE=ru`, the same as the code default (it said `ro`).
- **Changed** README *Configuration* links to it and lists `SELLER_INFO` and `ADULTS_ONLY`, which were missing from its tables; the documentation table lists the new file.

### The bot takes pre-orders (2026-11-24)
The owner decided that nothing is sold through the bot: a customer places a **pre-order**, and the sale takes place when the products are handed over (see D-27).
- **Changed** everything a customer reads says *pre-order* instead of *order* (en/ru/ro): buttons, checkout, *My pre-orders*, notifications, the MIA screen, help and
  support. The staff side (web panel, admin menu, staff alerts) still says *orders*.
- **Changed** `/terms` is now *Pre-order terms*: a pre-order reserves the products and is not yet a sale; the age is checked at handover.
- **Changed** the payment clause of the terms follows the shop's settings: payment on receipt only (no `MIA_*` details: "Nothing is paid in the bot"), a MIA advance
  only, or both. An advance is returned in full if the pre-order is cancelled.
- **Added** the **18+ question**: after choosing a language and before the menu or the catalog, a person is asked "Are you 18 or over?" (en/ru/ro). Until they answer
  *Yes*, every message and button leads back to the question; `/terms`, `/privacy`, `/help`, `/support`, `/language` and *Delete my data* stay open. *No* saves nothing
  and keeps the bot closed. Existing customers are asked once. It follows `ADULTS_ONLY` (on by default) and `BUSINESS_ONLY`.
- **Added** *My data* shows the date the person confirmed their age; the privacy policy lists it among what is stored.
- **Database** migration `a9c1e3f5b7d0`: `users.age_confirmed_at` (runs on start).

### Terms and privacy brought in line with the seller's website (2026-11-24)
The owner asked for the two texts to be completed from <https://umbramd.com> and adjusted where needed (see D-26).
- **Changed** `/terms` (en/ru/ro): the customer is asked to check the order on receipt; a product of proper quality can be returned within 14 days if unopened; a new
  clause *Law and disputes* (law of the Republic of Moldova, complaints answered within 15 calendar days as the seller's website promises, the competent Moldovan court,
  the Agency for Consumer Protection and Market Surveillance). *Changes* is now clause 11 and the closing clause is 12.
- **Changed** `/privacy` (en/ru/ro): names Moldovan data protection law, says why each kind of data is needed, who else touches it (authorised staff, the delivery
  service, the hosting provider, Telegram, state bodies when the law requires), how to correct details, that requests are answered within 15 calendar days (was 30) and
  that a complaint can go to the National Center for Personal Data Protection.
- **Changed** `ADULTS_ONLY` is now **on by default**: the 18+ clause and the age confirmation in the checkout line appear unless `.env` says `ADULTS_ONLY=0`.
- **Added** optional `BUSINESS_ONLY=1` (`.env.example`): the closing clause and the checkout line say the shop is only for trade businesses under Law 278/2007
  art. 21(2), acting through adult representatives, which is the wording of the seller's website. Off by default: it is the owner's statement of who orders here.

### What Telegram's bot rules ask a shop for (2026-11-24)
The bot was checked against Telegram's bot pages and the Bot Developer Terms (see D-25).
- **Added** `/help` (what the bot does and every command), `/settings` (language, shop news on/off, privacy) and `/support` (a button to the support account, or the
  owner when `HELPER_ID` is empty, with the note that Telegram cannot help with purchases); all five new commands are in the ☰ menu (en/ru/ro).
- **Added** `/terms` (terms of sale) and `/privacy` (privacy policy), drafted in en/ru/ro from what the bot really stores and does. They open as a separate message with
  *Close*, so reading them in the middle of a checkout does not cancel it.
- **Added** under the privacy policy: **My data** (what the profile holds about the person) and **Delete my data** (asks first, then erases at once with the same rules
  as the panel's *Erase personal data*; refused while an order is in progress).
- **Changed** the checkout summary ends with "By confirming you accept the Terms of sale (/terms) and the Privacy policy (/privacy)".
- **Added** two optional settings (`.env.example`): `SELLER_INFO` (who the shop is, named in both texts) and `ADULTS_ONLY=1` (an 18+ clause in the terms and an age
  confirmation in the checkout line).

### Mass messages: fewer reasons for spam reports and flood limits (2026-11-24)
After Telegram blocked the bot again, the way the bot sends mass messages was audited (see D-24).
- **Fixed** the broadcast in the bot's admin menu wrote to **every** user: it now follows the same rules as a panel mailing (nobody who unsubscribed, was blocked by staff,
  or blocked the bot) and every message carries the **Unsubscribe** button in the reader's language (it replaces the *Close* button).
- **Added** people Telegram refuses (they blocked the bot or deleted their account) are remembered and skipped by mailings, the broadcast and audience counts until they
  use the bot again; the client page shows *Blocked the bot since* (en/ru/ro).
- **Changed** one shared pace for all mass sends (mailings, broadcast, back-in-stock notices): about 20 messages a second in total even when several run together, and
  when Telegram answers "retry after N seconds" **every** sender waits, not only the one message.
- **Changed** mailing placeholders (`{first_name}` …) are filled from the client records instead of one Telegram request per person, which halves the requests of a
  personalised mailing. A test message to a chat with no record still asks Telegram.
- **Fixed** a restart in the middle of a mailing could send the last batch (up to 25 people) twice: each person is now logged as soon as their message is out, and a
  resumed mailing takes its counters from the log. A retry after a flood wait no longer sends the picture twice.
- **Database** migration `f8c0e2a4b6d8`: `users.unreachable_since` (runs on start).

### Reviews: one product, all sizes (2026-10-08)
- **Fixed** the panel's review form listed weight options ("SOLO 11 · 50 g") as separate products, so a review saved on one never showed on the others. It now lists only the main product and moves any option to its main product on save; the bot already shows a product's reviews on every size.
### QR code for two-step setup (2026-10-08)
- **Added** the two-step setup box under **My account** now shows a **QR code** to scan with the authenticator app; the typed setup key and the
  "open on this device" link stay as the fallback (en/ru/ro wording updated). The code is drawn on the server as inline SVG, so nothing is sent to an outside service.
- **Changed** new dependency `segno==1.6.1` (pure Python, no further packages) — rebuild the image on deploy (`docker compose up -d --build`). If the package is
  missing the page still works without the QR code.

### Reviews: choose product and customer in the panel (2026-10-08)
- **Fixed** the panel's **Create review** form only had Rating and Text, so a review could not be attached to anything. It now has a **Product** dropdown and a **Customer (Telegram ID)** field (PR #46).
- **Added** checks on save: rating 1-5, the customer must exist, and one review per customer and product (en/ru/ro messages).

### Optional two-step sign-in for panel accounts (2026-10-08)
- **Added** 🔐 each person can turn on two-step sign-in under **My account**: set up with an authenticator app (Google/Microsoft Authenticator, Aegis, 2FAS …)
  by typing the setup key, confirm with the first code, and save 8 one-time **backup codes** (shown once). After that the login page also asks for the
  6-digit code (the field is on the page for everyone, and only needed by accounts that turned it on). It is **never forced**: accounts without it sign in
  with the password only.
- **Added** a code works only once (its 30-second step is remembered), a backup code works once, wrong codes count towards the same 5-failure / 15-minute
  lockout as wrong passwords; turning it off or making new backup codes asks for the password; an Admin can **Reset two-step sign-in** on an account
  (lost phone) and sees who uses it in the account list. Every change is in the audit log.
- **Security** the secret is stored encrypted with a key derived from `SECRET_KEY` (changing `SECRET_KEY` makes stored secrets unreadable: those accounts are
  locked out until an Admin resets them); backup codes are stored only as keyed hashes. No new dependency (RFC 6238 in the standard library).
- **Database** migration `e7a9c1b3d5f7`: `web_users.totp_secret`, `totp_enabled`, `totp_last_step`, `totp_backup` (depends on `d6f8b0c2e4a6`).

### Notify me: sold-out marks and an Open button (2026-10-08)
- **Checked** 🔔 *Notify me when in stock* already works per weight option (an option is its own product: subscribing, restock from the bot, the web panel
  or a cancelled order, one message per language). Nothing to rebuild; two gaps closed.
- **Added** sold-out options are marked in the option selector (`50 g ✕`), so customers see which ones they can only wait for.
- **Added** the "back in stock" message has a 🛒 **Open product** button (the exact option that came back) next to *Close* (roadmap 5.4). No database change.

### Mailings resume after a restart (2026-10-08)
- **Changed** a mailing that was still sending when the bot restarted now carries on instead of being marked *Interrupted*: it goes back to *scheduled* (due
  now) and the sender skips everyone already in its delivery log; counters and total continue. Only mailings that started within the last 24 hours resume,
  older ones are marked *Interrupted*. `MAILING_RESUME=0` turns it off (roadmap 6.2, decision D-22, supersedes D-12).
- **Known limit** the log is written after each batch of 25, so a crash between sending a batch and logging it can send those 25 messages twice.

### Search by words that describe a product (2026-10-08)
- **Changed** the 🔍 search now takes several words and shows the products that match **all** of them, in any order and any language: in the name,
  the description (flavour, strength, size …), an option's label (`50mg` finds `50 mg`) or the category. Products with the words in their name come first,
  an option's hit shows its product once, and Romanian `ş`/`ţ` typed with a cedilla find the comma spelling. The prompt says what to type (roadmap 5.5).
  No database change.

### Dashboard on the panel home page (2026-10-08)
- **Added** the panel's home page now opens on the shop's numbers for the last 7 / 30 / 90 days (`?days=`): orders, revenue (completed orders, delivery
  included), average order, share cancelled and new clients; a "needs attention" box (new orders waiting, MIA payments to check, products running low or
  sold out, each linking to the right list); top products by quantity sold (cancelled orders left out); orders by status; and a day-by-day table with bars.
  Days follow `SHOP_TIMEZONE`. The help cards stay below. Visible to every signed-in panel account; read-only, no migration (roadmap 4.8).

### Fix: placing an order as the owner (2026-10-08)
- **Fixed** when the person placing an order is also staff (the owner testing the shop), the "new order" alert sent into their own chat counted as their new
  screen, clean chat deleted the confirm screen, and the next edit failed with *message to edit not found* (the order itself was saved). Staff alerts and
  customer notices no longer replace the screen of the chat being served. Found through the new error alerts.

### Order again (2026-10-08)
- **Added** 🔁 **Order again** on a completed or cancelled order in *My orders*: its lines go back into the cart at today's prices; quantities are cut
  to the stock on hand and sold-out or deleted products are skipped, with a note saying how many (roadmap 5.2).

### Error alerts and secret scan (2026-10-08)
- **Added** error alerts: when the bot logs an error, the owner (and `ERROR_ALERT_CHAT_ID`, if set) gets one short message with the logger and the
  first line of the error. The same problem is announced once per 10 minutes (repeats are counted), at most 5 alerts go out per 10 minutes (the rest become one
  "N more" notice), and no traceback is ever sent. `ERROR_ALERTS=0` turns it off (roadmap 6.3, alerts part).
- **Added** `scripts/scan_secrets.py` and a **Secret scan** job in CI: fails on a Telegram bot token, private key, AWS / GitHub / Slack / Stripe-style key or a
  password inside a connection URL in any tracked file; it prints the file and line, never the secret.

### Mailings: opt-out, shop timezone, delivery log (2026-10-08)
- **Added** opting out: every mailing carries a *Stop these messages* button (in the reader's language, with a way back), *Profile* has a Mailings on/off toggle,
  the client's page shows and edits it, and opted-out people are left out of every audience and its count (roadmap 4.4).
- **Added** `SHOP_TIMEZONE` (default `Europe/Chisinau`): the time typed in the mailing form is the shop's wall clock and is shown back that way; stored in UTC
  (roadmap 4.5). Adds the pinned `tzdata` package so the zone exists on slim images.
- **Added** a delivery log per mailing (who: sent / blocked / failed) with a *Recipients* section on the details page, a CSV download and **Resend to failed**,
  which makes a draft addressed to the people the first mailing did not reach (roadmap 4.6).
- **Database** migration `d6f8b0c2e4a6`: `users.mailing_optout`, `mailing_recipients`, `mailings.retry_of`. Depends on the previous PRs (`c5e7a9b1d3f5`).

### Backups and erasing a client (2026-10-08)
- **Added** `scripts/backup_db.sh` (compressed, verified, rotated dumps) and `scripts/restore_db.sh` (asks for the database name, stops and restarts the
  bot) plus `docs/BACKUP_AND_RESTORE.md` with a cron line; `backups/` is git-ignored (roadmap 6.4).
- **Added** **Erase personal data** on a client's page (Admin accounts only, POST with a confirmation): name, @username, phone, address, city and notes are
  removed from the profile and all their orders, and their cart, favorites, restock subscriptions and review texts are deleted. Orders, amounts, balance
  and ratings stay; the owner and clients with orders in progress are refused; the action is audited.

### Payment reminders and stale-order alerts (2026-10-08)
- **Added** a one-time reminder to the customer `MIA_REMIND_BEFORE_MIN` minutes (default 30) before an unpaid MIA order expires, with an *I've paid* button.
- **Added** a one-time alert to staff when a customer's "I've paid" claim is still unchecked after `STALE_PAYMENT_ALERT_MIN` minutes (default 30), and when a
  new cash order is still untouched after `STALE_ORDER_ALERT_MIN` minutes (default 60). Each setting at 0 turns that alert off.
- **Database** migration `c5e7a9b1d3f5`: `orders.reminder_sent_at`, `orders.staff_alerted_at`. Depends on the orders-filters PR (`b4d6f8a0c2e4`).

### Orders: filters, packing slip, note for the customer (2026-10-08)
- **Added** web *Orders* list filters: status, payment method, payment status and a date range (from/to, whole days in UTC); search keeps working with them (roadmap 4.7).
- **Changed** the orders list and details show localized status, payment status, payment method, delivery and shipping names instead of raw values (roadmap 4.7).
- **Fixed** the *Payments* page counted every order in its pagination instead of only the transfers waiting to be checked.
- **Added** 🖨 **Print packing slip** on an order's page: a printable sheet in the panel language with the customer, address, lines, totals, comment and
  signature boxes (roadmap 4.2). Any signed-in panel account may open it, like the CSV exports.
- **Added** a **note for the customer** on an order's page (courier, parcel number, pickup time): it goes into the "shipped" message, shows on the order card
  in the bot, and changing it on an already shipped order messages the customer (roadmap 5.3). Bot-side entry is not built.
- **Database** migration `b4d6f8a0c2e4`: `orders.tracking_note`. Depends on the previous PR (`a9c4e2b7d1f3`).

### Referral commission without the delivery fee, shipping names per language (2026-10-08)
- **Changed** the referral commission is now paid on the cash paid for the goods only; the delivery fee earns nothing (roadmap 6.1).
- **Changed** an order keeps the shipping method's en/ru/ro names as they were at checkout and shows the one in the viewer's language (roadmap 4.10).
- **Database** migration `a9c4e2b7d1f3`: `orders.shipping_name_en/ru/ro` (back-filled from the method of the same name).

### Docs drift check (2026-10-07)
- **Changed** ROADMAP, PROJECT_STATE, MODULE_STATUS, PROJECT_PRINCIPLES and NEW_SESSION_PROMPT to match `development` after #31: PR references, alembic head
  `f2b8d0e6a3c9`, delivered items (roadmap 5.1, theme, favorites, profile details, command menu), no importer.
- **Removed** the dead "Importing the UMBRA catalog" link from the README contents.

### Catalog is entered by staff (2026-10-07)
- **Removed** the UMBRA crawler and importer (`scripts/`, scraped catalog data and pictures, price template, `tests/test_import_catalog.py`) and
  the guide section that described them; staff add products, options, prices and stock themselves (D-21).
- **Removed** the two open items *UMBRA prices per weight* and *Puff/accessories import* from the state, roadmap, requirements (R-50 – R-52
  → R-53), module status and new-session prompt. Entry #10 below stays as history.

### Bot command menu (2026-10-06)
- **Added** the ☰ menu next to the input field: `/start` Main menu · `/catalog` · `/cart` · `/orders` · `/favorites` · `/profile` · `/language`, published
  per language (en/ru/ro, default = the shop's main language) at startup; changing the language in the bot also sets that chat's menu.
- **Added** command handlers (private chats) that open the same screens as the buttons, drop any flow in progress and remove the typed command.

### Profile details (2026-10-06)
- **Added** Profile → **My details**: Name and surname, Phone, City, Address, each edited by typing (validated, clearable); the profile shows them.
- **Added** checkout "use saved" for the name (button), phone (keyboard button) and "city, address" (button); an order saves the name and keeps
  city and address apart.
- **Added** web Clients: *Name for delivery* and *City* columns, fields, search and CSV.
- **Removed** the customer's *Operation History* button and screens (data and the admin side stay).
- **Database** migration `f2b8d0e6a3c9`: `users.contact_name`, `users.city` (name back-filled from the latest order).

### Favorites and promo code in the cart (2026-10-06)
- **Added** ⭐ **Favorites** under every product (add / remove on the card) and a paged **Favorites** list in the profile; a weight option stars
  its main product.
- **Added** **Apply promo code** in the cart, between *Checkout* and *Clear cart*: the code is checked against the cart lines, put on every line it
  fits and spent on the best one (total shown = total charged).
- **Removed** *Order now* and the promo buttons from the product card (add to cart; apply the promo in the cart).
- **Database** migration `e1a7c9d5f2b8`: table `favorites`.

### Light / dark theme (2026-10-06)
- **Added** a light/dark switch in the web panel (sidebar and login page): follows the system preference on first visit, remembers the choice
  in the browser, applied before the first paint (no white flash). Dark palette for cards, tables, forms, dialogs, pagination, Select2 and
  the date picker; the mailing preview bubble and permission tags are themed too. Labels in en/ru/ro.
- **Changed** own `base.html`; inline light-only colours replaced by themed classes (`shop-pill`, `tg-bubble`).

### New-session prompt (2026-10-06)
- **Added** `docs/NEW_SESSION_PROMPT.md`: the prompt to paste at the start of a new chat so work continues exactly where it stopped.

### #25 — CI runs once per change (2026-10-06)
- **Changed** the workflow no longer triggers on both `push` and `pull_request` (which ran every check twice per PR update): PRs are tested by
  the `pull_request` event, pushes only on `development`/`main`.

### Documentation set (2026-10-06)
- **Added** `AGENTS.md` (canonical rulebook), rewritten `CLAUDE.md`, this `CHANGELOG.md`, `ROADMAP.md`, and `docs/`: `PROJECT_PRINCIPLES`
  (with the owner's requirements register), `DECISIONS`, `GIT_WORKFLOW`, `NAMING_STANDARDS`, `TESTING`, `SECURITY`,
  `ENTERPRISE_STANDARDS`, `MODULE_GUIDE`, `MODULE_STATUS`.
- **Changed** `docs/PROJECT_STATUS.md` → `docs/PROJECT_STATE.md` (current state, open items, risks, resume checklist); README documentation
  index, architecture notes (profile middleware, mailing scheduler, new tables); run-and-test guide covers the back office.

### #23 — Shipping methods (2026-10-06)
- **Added** Catalog → **Shipping** in the web panel: delivery methods with a name in en/ru/ro, price, optional *free from*
  amount, active flag and position.
- **Added** checkout step *choose a delivery method* (after the address; a single method is taken automatically); the price is
  added to the order total and shown in the confirmation, the order card (customer and staff) and the web order page.
- **Changed** `create_order_transaction` validates the method (`shipping_required`, `invalid_shipping`), computes the fee on the
  server and checks `expected_total` including it. With no active method delivery stays free and unpriced (unchanged behaviour).
- **Database** migration `d1f6b8c4e5a7`: table `shipping_methods`; `orders.shipping_name`, `orders.delivery_fee`.

### #22 — Client profiles (2026-10-06)
- **Added** customer profile: first/last name and @username (from Telegram, refreshed by `ProfileMiddleware` at most every
  5 minutes), phone and delivery address (from the latest order), staff notes, last activity.
- **Added** web **Clients → Customers**: list with names, @username link, phone, address, language, balance, first contact,
  last activity; search by id/name/username/phone/address; edit form with notes; details page with full order history and total;
  CSV export with the new columns.
- **Changed** `create_order_transaction` saves phone (and, for delivery, the address) into the profile.
- **Database** migration `c9e5a7b3d4f6`: nine profile columns on `users`; phone/address back-filled from existing orders.
- **Decision** no client import tool (the owner asked for the functionality, not for importing the Botobot export).

### #21 — Whole web panel translated (2026-10-06)
- **Changed** SQLAdmin's English-only chrome (list, create, edit, details, delete/confirm dialogs, pagination, search, buttons,
  Yes/No selects) now follows the panel language via our own template copies and `web.sa.*` keys.
- **Changed** WTForms validation messages follow the panel language.
- **Changed** Romanian wording of Mailings → **Campanii / Campanie**; "variabile", "Trimite un test pentru mine"; Russian
  audience names (Румыноязычные / Русскоязычные / Англоязычные клиенты).

### #20 — Mailings (2026-10-06)
- **Added** web **Marketing → Mailings** (Admin role): title, audience (all / ro / ru / en / with orders / without orders, with
  head-counts), rich text editor (bold / italic / underline / strike / link, placeholders `{first_name|friend}`, `{last_name}`,
  `{full_name}`, `{username}`, `{telegram_id}`), live Telegram-style preview, character counter (1024 with picture / 4096),
  one picture, options (no link previews, silent, forbid forwarding/saving), draft / send now / schedule (UTC).
- **Added** list with status and **Delivered N out of M**; details page with progress bar, *Send test to me*, *Cancel mailing*,
  *Duplicate*.
- **Added** `MailingSender` (batches of 25, 1 s pause, blocked users counted, cancel honoured, picture cached by `file_id`) and a
  15-second scheduler in `RecoveryManager`; a mailing interrupted by a restart is marked *Interrupted* and never resumed.
- **Added** Settings → My account → **Telegram ID** (target of test messages).
- **Database** migration `b8d4f6a2c3e5`: table `mailings`; `web_users.telegram_id`.

### #19 — Grouped web sidebar (2026-10-06)
- **Changed** sidebar into collapsible groups: Orders · Clients · Payments · Catalog · Marketing · Settings · Log out (Botobot-
  inspired); open group follows the current page; Order lines are reached from an order.
- **Added** *Payments to verify* (MIA orders waiting for a staff check) next to *Balance operations*.

### #18 — Documentation handoff (2026-10-06)
- **Added** `CLAUDE.md`, `docs/PROJECT_STATUS.md` (now `PROJECT_STATE.md`), refreshed README, run-and-test guide source + PDF builder.

### #17 — Welcome line above the menu after language change (2026-10-05)
- **Fixed** after changing the language the new welcome line appeared below the profile; it is now sent first.

### #16 — Localized welcome line (2026-10-05)
- **Changed** the message that carries the bottom keyboard is the welcome line *Bun venit la UMBRA / Welcome to UMBRA /
  Добро пожаловать в UMBRA* (owner's wording) instead of a symbol.

### #15 — Role tags and order buttons (2026-10-05)
- **Changed** role permissions in the web form are **checkbox tags**, not a binary number.
- **Changed** order details show clear, status-aware action buttons (only the moves that fit the order's state).

### #14 — Hotfix: `/start` crashed (2026-10-05)
- **Fixed** Telegram rejected the blank keyboard-carrier message ("text must be non-empty"); the carrier is now a visible
  character and a keyboard failure never blocks the menu.

### #13 — Options as rows, categories (2026-10-05)
- **Changed** product *Options* are add/remove rows with a **＋** button (option name, price, stock); category form shows the
  own-language name first.

### #12 — Options inside the product form (2026-10-05)
- **Changed** web product form manages weight options inline; category paths; description order; keyboard carrier kept.

### #11 — Web product form clean-up (2026-10-05)
- **Changed** the product has **one name** (descriptions stay per language); category dropdown shows localized names.

### #10 — UMBRA catalog crawler and importer (2026-10-05)
- **Added** `scripts/crawl_umbramd.py` (54 products / 73 options, 3 languages, pictures → `scripts/umbramd/`),
  `scripts/import_catalog.py` (idempotent, `--dry-run`, prices CSV, pictures). Not yet run on the live shop (prices pending).

### #9 — No visible "quick menu" text (2026-10-05)
- **Changed** first attempt at hiding the keyboard-carrier message (superseded by #14/#16).

### #8 — Clean chat (2026-10-05)
- **Added** one screen per private chat (`CLEAN_CHAT=1`): bot screens replace each other, the user's messages are removed,
  `/start` sweeps ~100 earlier messages.

### #7 — Weight options (2026-10-05)
- **Added** product options (e.g. 50 g / 200 g), each with its own price, stock and sale, sharing picture and description;
  selector on the card; lists show heads only; *Add option* in the bot.
- **Database** migration `a7c3e5f1b2d4` (`goods.variant_of`, `goods.variant_label`).

### #6 — Subcategories (2026-10-05)
- **Added** two category levels; top-level categories appear on the main menu.
- **Database** `categories.parent_id`.

### #5 — Permanent bottom keyboard (2026-10-05)
- **Added** Catalog · Cart · Profile keyboard on every screen.

### #4 — Own-language field first (2026-10-05)
- **Changed** admin forms: the field for the admin's own language is plain "Name"/"Description"; wizards ask in that language first.

### #3 — Translated catalog (2026-10-05)
- **Added** category names and product names/descriptions in en/ru/ro with fallback to the canonical (main-language) text.
- **Database** `name_en/ru/ro`, `description_en/ru/ro` columns.

### #2 — Development workflow (2026-10-05)
- **Added** documented branch/PR/CI workflow.

### #1 — Physical-goods shop (2026-10-05)
- **Added** orders with stock reservation, MIA (staff-verified) and cash on delivery/pickup, delivery or pickup,
  product pictures, web accounts (Admin / Staff), EN/RU/RO bot and web, run-and-test guide, CI (tests + PostgreSQL migrations).
- **Removed** digital delivery, Telegram Stars, CryptoPay, Telegram Payments and balance top-ups from the upstream project.

## Before the fork (upstream `interlumpen/Telegram-shop`, 2026-03 … 2026-07)

Digital-goods shop this project was derived from (kept for context): async migration to asyncpg, role/permission system
(11-bit mask), promo codes, cart, reviews, operation history, CSV export, audit log, optional Redis, webhook mode, rate
limiting, sales, catalog search, restock notifications, multiple security and performance audits, SQLAlchemy 2.0 typed models.
