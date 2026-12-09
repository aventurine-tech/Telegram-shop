# Manual de configurare

🌐 [English](CONFIGURATION.md) · **Română** · [Русский](CONFIGURATION.ru.md)

Tot ce poate seta un operator pe acest magazin, într-un singur loc: **variabilele de mediu** (fișierul `.env`), apoi
**setările pe care le schimbi cât timp botul rulează** (în meniul de administrare al botului și în panoul web), apoi
**limitele fixe** din cod.

Fiecare afirmație de aici a fost verificată în cod (`bot/misc/env.py` și locurile unde se citește fiecare valoare).
Fișierul `.env.example` listează aceleași variabile cu comentarii scurte; acest manual explică ce face fiecare în realitate.
Versiunea de referință este cea în engleză ([`CONFIGURATION.md`](CONFIGURATION.md)); la o neconcordanță, ea are prioritate.

- [Cum se citește fișierul `.env`](#cum-se-citește-fișierul-env)
- [Variabile de mediu](#variabile-de-mediu) — obligatorii · comenzi și plăți · livrare și ridicare · alerte · texte pentru clienți · limbă și chat · jurnale · panou web · Redis · PostgreSQL · webhook · curățare · Docker
- [Setări în timpul rulării (fără repornire)](#setări-în-timpul-rulării-fără-repornire)
- [Limite fixe](#limite-fixe-din-cod)
- [Rețete](#rețete)
- [Depanare](#depanare)

---

## Cum se citește fișierul `.env`

- **Pornire manuală** (`python run.py`): `run.py` încarcă `.env` din directorul curent (`python-dotenv`) înainte de pornirea botului.
- **Docker** (`docker compose up`): serviciile `db` și `bot` citesc `.env` prin `env_file`. După editarea `.env`,
  rulează `docker compose restart bot` (repornirea e suficientă, fără rebuild). Modificările `POSTGRES_*` cer recrearea
  containerului bazei de date, iar utilizatorul/parola bazei se aplică doar la prima creare a volumului.
- Valorile se citesc **o singură dată, la pornire**. Nu există reîncărcare: schimbi `.env`, repornești botul.
- Toate valorile sunt text. Un număr trebuie să fie întreg simplu (`30`, nu `30.5` sau `30 min`): un număr greșit oprește
  botul la pornire cu `ValueError`.
- **Comutatoarele** folosesc `1` pentru activat și `0` pentru dezactivat. Folosește doar aceste două valori: majoritatea
  compară textul exact cu `"1"`, deci `true` sau `yes` ar însemna *dezactivat*. Singurele care acceptă și alte forme sunt
  `ADULTS_ONLY`, `CLEAN_CHAT` și `ADMIN_COOKIE_SECURE`; rândurile lor spun care.
- Nu face niciodată commit cu `.env`. Nu suprascrie un `.env` activ cu `.env.example`: adaugă variabilele noi manual.
- Valorile care conțin `#`, spații sau `\n` se pun între ghilimele în `.env`, de exemplu `RULES="1. Fiți politicoși\n2. Fără spam"`.

---

## Variabile de mediu

Legendă: **obligatoriu** = botul nu pornește fără ea. Valorile implicite sunt cele din cod (`bot/misc/env.py`); unde
`.env.example` livrează altă valoare, se precizează.

### 1. Obligatorii

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `TOKEN` | Tokenul botului de la [@BotFather](https://t.me/BotFather). | **obligatoriu** | `123456:ABC-DEF...` |
| `OWNER_ID` | ID-ul numeric Telegram al proprietarului (întreg). Acea persoană primește rolul OWNER la `/start`, primește alertele de eroare și este contactul de suport de rezervă când `HELPER_ID` e gol. Îl afli de la [@userinfobot](https://t.me/userinfobot). | **obligatoriu** | `123456789` |
| `POSTGRES_DB` | Numele bazei de date. | **obligatoriu** | `telegram_shop` |
| `POSTGRES_USER` | Utilizatorul bazei de date. | **obligatoriu** | `shop_user` |
| `POSTGRES_PASSWORD` | Parola bazei de date (escapată automat în URL). Folosește una puternică: `openssl rand -base64 32`. | **obligatoriu** | — |

### 2. Comenzi și plăți

Magazinul vinde bunuri fizice și acceptă exact două metode de plată: **MIA** (transfer instant, verificat de personal) și
**COD** (plata la livrare / la ridicare).

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `PAY_CURRENCY` | Codul monedei afișat după fiecare preț. Doar afișare: nu convertește nimic. | `MDL` | `MDL`, `EUR`, `RON` |
| `MIA_RECIPIENT` | Numele titularului contului MIA, arătat clientului când alege MIA. | gol | `SRL Exemplu` |
| `MIA_PHONE` | Numărul de telefon legat de contul MIA (clienții pot plăti pe număr). | gol | `+37360000000` |
| `MIA_IBAN` | IBAN afișat ca variantă alternativă de plată. | gol | `MD00XX000000000000000000` |
| `MIA_PAY_TIMEOUT_MIN` | Minutele în care clientul trebuie să plătească o comandă MIA. O comandă neplătită se anulează automat, stocul se eliberează, iar clientul e anunțat. Verificarea rulează în fiecare minut. Apare și în `/terms`. | `120` | `120` |
| `MIA_REMIND_BEFORE_MIN` | Amintește clientului **o singură dată**, cu atâtea minute înainte să expire o comandă MIA neplătită. `0` = niciodată. Comenzile a căror fereastră întreagă e mai scurtă nu primesc memento. | `30` | `30` |
| `STALE_PAYMENT_ALERT_MIN` | Alertează personalul **o singură dată** când un client a apăsat „Am plătit”, iar după atâtea minute nimeni nu a verificat. `0` = niciodată. | `30` | `30` |
| `STALE_ORDER_ALERT_MIN` | Alertează personalul **o singură dată** când o comandă nouă cu plata în numerar (COD) rămâne neatinsă după atâtea minute. `0` = niciodată. | `60` | `60` |
| `COD_ENABLED` | `1` = oferă plata la livrare / la ridicare. | `1` | `1` |
| `REFERRAL_PERCENT` | Comisionul de recomandare, în procente din comandă, plătit recomandatorului când comanda clientului recomandat este **finalizată**. Întreg 0–99; `0` oprește programul de recomandare. O valoare în afara 0–99 scrie un avertisment și este limitată la interval. | `0` | `5` |
| `MIN_AMOUNT` / `MAX_AMOUNT` | Intervalul permis (întregi) pentru alimentarea sau scăderea manuală a soldului de către un administrator în bot. Dacă `MIN_AMOUNT >= MAX_AMOUNT`, se scrie un avertisment și orice modificare este respinsă. | `1` / `100000` | `1` / `100000` |

**MIA se oferă doar când cel puțin una dintre `MIA_RECIPIENT`, `MIA_PHONE`, `MIA_IBAN` este setată.** Dacă MIA nu e
configurată și `COD_ENABLED` nu este `1`, botul scrie un avertisment, iar clienții nu pot finaliza comanda.

### 3. Livrare și ridicare

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `DELIVERY_ENABLED` | `1` = clienții pot alege livrarea. | `1` | `1` |
| `PICKUP_ENABLED` | `1` = clienții pot alege ridicarea. | `1` | `1` |
| `PICKUP_ADDRESS` | Arătată clienților care aleg ridicarea (la finalizare și pe comandă). | gol | `Chișinău, str. Exemplu 1, 9-18` |
| `DELIVERY_INFO` | Notă liberă arătată clienților care aleg livrarea (zone, cost, termene). | gol | `Chișinău: a doua zi. Alte localități: 2-3 zile.` |

Dacă `DELIVERY_ENABLED` și `PICKUP_ENABLED` sunt ambele oprite, se scrie un avertisment și nimeni nu poate finaliza comanda.
*Prețurile* livrării nu sunt o setare de mediu: sunt **metodele de livrare** create în panou (vezi setările din timpul rulării).

### 4. Alerte pentru personal

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `ORDERS_CHAT_ID` | Chat/grup suplimentar opțional care primește și alertele de comenzi noi și de comenzi rămase fără răspuns. Adaugă întâi botul în grup. ID numeric (`-100…`) sau `@username`. Personalul cu permisiunea `ORDERS` primește oricum alertele în chat privat. | gol | `-1001234567890` |
| `ERROR_ALERTS` | `1` = botul scrie proprietarului (o linie scurtă, fără traceback) când înregistrează o eroare: aceeași problemă cel mult o dată la 10 minute, cel mult 5 alerte la 10 minute, restul într-un mesaj-sumar. `0` = oprit. | `1` | `1` |
| `ERROR_ALERT_CHAT_ID` | Chat/grup suplimentar opțional care primește și alertele de eroare. | gol | `-1001234567890` |
| `ERROR_ALERT_POLLING_FAILURES` | Erorile scurte de polling Telegram (timeout, conexiune întreruptă, Bad Gateway) sunt reîncercate de bot și nu alertează. Doar atâtea eșecuri la rând (la ~5 s distanță) trimit o alertă, apoi o notă „conexiunea a revenit”. | `12` | `20` |
| `MAILING_RESUME` | `1` = o expediere în masă care încă trimitea la repornirea botului continuă cu persoanele neatinse (doar dacă a început acum mai puțin de 24 de ore; nimeni nu primește de două ori). `0` = o astfel de expediere este marcată *Întreruptă*. | `1` | `1` |

### 5. Linkuri și texte juridice pentru clienți

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `CHANNEL_URL` | Canalul de noutăți Telegram. Din el se ia numele canalului; împreună cu `CHANNEL_ID` activează butonul canalului / verificarea abonării și postările despre produse noi. | gol | `https://t.me/myshop` |
| `CHANNEL_ID` | ID-ul numeric al canalului. Are prioritate față de numele din `CHANNEL_URL` (necesar pentru canale private). O valoare nenumerică este ignorată cu un avertisment. | gol | `-1001234567890` |
| `HELPER_ID` | ID-ul Telegram al persoanei de suport. Folosit pentru butonul Suport și `/support`; când e gol, se folosește proprietarul (`OWNER_ID`). | gol | `987654321` |
| `RULES` | Textul ecranului „Reguli”. Când e gol, butonul Reguli răspunde „regulile nu sunt setate”. | gol | `"1. Fiți politicoși\n2. Fără spam"` |
| `SELLER_INFO` | Cine este magazinul, numit în `/terms` și `/privacy`: denumire juridică, număr de înregistrare (IDNO), adresă înregistrată, pe o singură linie, fără ghilimele. Gol = „magazinul care administrează acest bot”. Telegram și clienții așteaptă aici un vânzător real. | gol | `SRL Exemplu, IDNO 1000000000000, Chișinău` |
| `ADULTS_ONLY` | `1` (și `true`/`yes`/`on`) = doar adulți: `/terms` primește o clauză 18+, rezumatul de la finalizare cere clientului să confirme că are 18 ani împliniți, iar botul întreabă **„Ai 18 ani împliniți?”** o singură dată, după alegerea limbii și înainte de meniu sau catalog (răspunsul se păstrează în `users.age_confirmed_at`; *Nu* ține botul închis). `0` = oprit, doar pentru un catalog care poate fi vândut oricui. | `1` | `0` |
| `BUSINESS_ONLY` | `1` (și `true`/`yes`/`on`) = magazinul acceptă precomenzi doar de la firme din comerț (Legea 278/2007 art. 21(2)), cum spune site-ul vânzătorului; `/terms` și rezumatul de la finalizare o spun. Include regula 18+ și întrebarea despre vârstă. Setează-o doar dacă aceștia sunt într-adevăr clienții. | `0` | `1` |
| `REVIEWS_ENABLED` | `1` = recenziile produselor sunt active (clienții pot lăsa recenzii; panoul arată pagina Recenzii). `0` = oprit. | `1` | `1` |

### 6. Limbă și comportamentul chatului

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `BOT_LOCALE` | Limba implicită pentru cei care nu și-au ales încă una și pentru textele de sistem: `en`, `ru` sau `ro`. Fiecărui utilizator i se cere limba la `/start`, iar aceasta este reținută. O valoare necunoscută revine la `ru`. | `ru` | `ro` |
| `CLEAN_CHAT` | `1` (implicit) = chatul se reduce la meniul curent: mesajele botului se înlocuiesc între ele, iar mesajele utilizatorului sunt șterse după procesare. `0`, `false`, `no` sau `off` = se păstrează tot istoricul. Citită direct din mediu (nu e în `bot/misc/env.py`). | `1` | `1` |
| `SHOP_TIMEZONE` | Ceasul magazinului (nume IANA). Orele expedierilor în masă introduse în panoul web sunt în acest fus orar. | `Europe/Chisinau` | `Europe/Chisinau` |

### 7. Jurnale

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `BOT_LOGFILE` | Calea fișierului principal de jurnal. Folosit doar cu `LOG_TO_FILE=1`. | `logs/bot.log` | `logs/bot.log` |
| `BOT_AUDITFILE` | Calea fișierului jurnalului de audit. | `logs/audit.log` | `logs/audit.log` |
| `LOG_TO_STDOUT` | `1` = jurnal în consolă (`docker compose logs -f bot`). | `1` | `1` |
| `LOG_TO_FILE` | `1` = scrie fișierele de jurnal. | `1` | `1` |
| `DEBUG` | `1` = jurnal detaliat. | `0` | `0` |

### 8. Panoul web de administrare

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `ADMIN_HOST` | Adresa la care se leagă panoul. `localhost` / `127.0.0.1` îl ține doar pe această mașină. (Aliasul vechi `MONITORING_HOST` se citește dacă `ADMIN_HOST` nu e setat.) | `localhost` | `127.0.0.1` |
| `ADMIN_PORT` | Portul panoului (întreg). Alias vechi: `MONITORING_PORT`. | `9090` | `9090` |
| `ADMIN_USERNAME` | Numele de utilizator al **primului** cont web de administrator. Se folosește doar când nu există niciun cont web; după aceea conturile se gestionează în panou. | `admin` | `owner` |
| `ADMIN_PASSWORD` | Parola primului cont, aceeași regulă. Schimb-o apoi la *Contul meu*. | `admin` | o parolă puternică |
| `SECRET_KEY` | Semnează cookie-ul de sesiune și criptează secretele autentificării în doi pași. Generează cu `python -c "import secrets; print(secrets.token_hex(32))"`. Schimbarea ei deconectează pe toți **și** face secretele din doi pași ilizibile (un Admin trebuie să reseteze acele conturi). | `change-me-in-production` | 64 de caractere hex |
| `ADMIN_COOKIE_SECURE` | Marchează cookie-ul de sesiune `Secure` (doar HTTPS). `auto` = activ, cu excepția panoului accesibil doar local. Forțează cu `1` / `0` (și `true/yes`, `false/no`) când un reverse proxy încheie TLS. | `auto` | `auto` |
| `WEB_SHOP_ENABLED` | `1` pornește vitrina web pentru clienți la `/` (catalog, coș, finalizare, istoricul precomenzilor; clienții se autentifică cu Telegram). Panoul pentru personal rămâne la `/admin`. `0`: `/` deschide panoul ca înainte. Necesită un domeniu HTTPS public, `/setdomain` pentru botul de autentificare în BotFather și un reverse proxy care trimite tot **în afară de** `/admin`, `/metrics` și `/health`. | `0` | `1` |
| `WEB_LOGIN_BOT_TOKEN` | Tokenul botului al cărui buton *Log in with Telegram* autentifică clienții. Gol: botul principal (`TOKEN`). Un bot separat, mic, merge: id-urile Telegram sunt globale, deci clienții își păstrează coșul, comenzile și răspunsul 18+. | gol | `123456:ABC…` |
| `WEB_LOGIN_BOT_USERNAME` | Username-ul (fără `@`) acelui bot. Gol: se citește de la botul principal la pornire. Setați-l când `WEB_LOGIN_BOT_TOKEN` este setat. | gol | `umbra_login_bot` |

**Blocaj de siguranță:** botul **refuză să pornească** dacă `SECRET_KEY` sau `ADMIN_PASSWORD` are încă valoarea implicită *și*
panoul este accesibil, adică `ADMIN_HOST` nu este local sau `WEBHOOK_ENABLED=1`. La o legare doar locală scrie doar un avertisment.

### 9. Redis (starea conversațiilor și cache)

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `REDIS_ENABLED` | `1` = Redis pentru starea conversațiilor și cache. `0` = doar în memorie: starea conversațiilor se pierde la repornire și nu există cache. Dacă Redis e activat dar inaccesibil la pornire, botul trece pe memorie cu un avertisment. | `1` | `1` |
| `REDIS_HOST` | Gazda Redis. | `localhost` | `redis` |
| `REDIS_PORT` | Portul Redis (întreg). | `6379` | `6379` |
| `REDIS_DB` | Numărul bazei Redis (întreg). | `0` | `0` |
| `REDIS_PASSWORD` | Parola Redis. În cod implicit e goală, dar **cu Redis-ul Docker inclus trebuie să fie nenulă** (o valoare goală blochează containerul; compose folosește `changeme_redis_pass`). Schimb-o în producție. | gol (`.env.example`: `changeme_redis_pass`) | o parolă puternică |

Modul de mentenanță este ținut tot în Redis (deci supraviețuiește repornirii). Cu `REDIS_ENABLED=0` revine pe *oprit* la repornire.

### 10. PostgreSQL

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `POSTGRES_HOST` | Gazda bazei de date. | `localhost` | `db` |
| `DB_PORT` | Portul bazei de date (întreg). | `5432` | `5432` |
| `DB_POOL_SIZE` | Conexiuni păstrate în pool (întreg). Mărește dacă un magazin aglomerat așteaptă conexiuni. | `10` | `10` |
| `DB_MAX_OVERFLOW` | Conexiuni suplimentare permise la vârfuri (întreg). | `20` | `20` |

(`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` sunt în tabelul variabilelor obligatorii.)

### 11. Modul webhook (opțional; implicit este long polling)

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `WEBHOOK_ENABLED` | `1` = primește actualizările prin webhook în loc de polling. Are efect doar dacă este setat și `WEBHOOK_URL`. Se numără drept „panou expus” pentru blocajul de siguranță de mai sus. | `0` | `0` |
| `WEBHOOK_URL` | URL-ul public de bază; botul înregistrează la Telegram `WEBHOOK_URL + WEBHOOK_PATH`. | gol | `https://shop.example.com` |
| `WEBHOOK_PATH` | Calea endpoint-ului. | `/webhook` | `/webhook` |
| `WEBHOOK_SECRET` | Tokenul secret pe care Telegram îl trimite în `X-Telegram-Bot-Api-Secret-Token`; cererile fără el primesc 403. Setează unul. | gol | un șir aleatoriu |
| `WEBHOOK_HOST` | Adresa de legare a ascultătorului webhook (aplicația lui proprie, **nu** panoul de administrare). | `0.0.0.0` | `0.0.0.0` |
| `WEBHOOK_PORT` | Portul ascultătorului webhook (întreg). Îndreaptă reverse proxy-ul doar aici. | `8080` | `8080` |

### 12. Curățare automată

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `AUDIT_RETENTION_DAYS` | Rândurile din jurnalul de audit mai vechi de atâtea zile sunt șterse de o sarcină zilnică (în jurul orei 04:00 UTC). `0` sau negativ oprește curățarea. | `90` | `90` |

### 13. Doar pentru Docker

| Variabilă | Scop | Implicit | Exemplu |
|---|---|---|---|
| `PUID` / `PGID` | ID-ul de utilizator/grup sub care rulează containerul, ca `./logs` și `./data` să fie scriabile de utilizatorul tău. Rulează `id` pe gazdă. Setează doar dacă ai erori de permisiuni pe Linux. | `1000` / `1000` | `1000` |

În `docker-compose.yml`, serviciul `bot` **suprascrie** `POSTGRES_HOST=db`, `REDIS_HOST=redis`, `REDIS_PORT=6379`,
`REDIS_DB=0`, `ADMIN_HOST=0.0.0.0` și `ADMIN_PORT=9090`. Valorile lor din `.env` sunt ignorate de container. Panoul este
publicat doar pe `127.0.0.1:9090` al gazdei.

---

## Setări în timpul rulării (fără repornire)

Se schimbă cât timp botul rulează. Sunt păstrate în baza de date (sau Redis), nu în `.env`.

### În bot (🎛 Panou de administrare)

Meniul de administrare arată doar butoanele permise de rolul persoanei.

| Setare | Unde | Permisiune | Ce face |
|---|---|---|---|
| **Mod de mentenanță** | Panou de administrare → comutatorul *Mod de mentenanță* | `SETTINGS` | Cât e activ, utilizatorii obișnuiți primesc mesajul de mentenanță; oricine are o permisiune de administrare continuă să lucreze. Păstrat în Redis 30 de zile. |
| **Roluri și permisiuni** | Panou de administrare → Roluri | `ADMINS` | Creează roluri proprii activând permisiuni și le atribuie. Nu poți acorda o permisiune pe care nu o ai; rolurile încorporate `USER`, `ADMIN`, `OWNER` nu pot fi șterse. |
| **Catalog și stoc** | Panou de administrare → Magazin / Produse / Categorii | `CATALOG` | Categorii (opțional sub o categorie-părinte), produse, imagini, stoc (valoare exactă sau +N / −N), nume și descrieri pe limbi, opțiuni de greutate, reducere limitată în timp (% cu dată de expirare). Personalul adaugă produsele manual; nu există import. |
| **Coduri promoționale** | Panou de administrare → Promo | `PROMO` | Creează/editează/șterge coduri: tipul reducerii (procent, sumă fixă sau credit în sold), domeniul (tot magazinul, o categorie sau un produs), numărul maxim de utilizări (0 = nelimitat), expirarea, starea activ. Codul se cumulează peste prețul redus. |
| **Comenzi** | Panou de administrare → Comenzi | `ORDERS` | Confirmă / respinge plăți MIA, confirmă, expediază, finalizează sau anulează comenzi, adaugă o notă de urmărire. Titularii primesc alertele de comenzi. |
| **Utilizatori, blocare, sold** | Panou de administrare → Utilizatori | `USERS`, `BALANCE` | Vezi/blochează/deblochează clienți; alimentează sau scade soldul în limitele `MIN_AMOUNT`…`MAX_AMOUNT`. |
| **Mesaj în masă** | Panou de administrare → Mesaj în masă | `BROADCAST` | Scrie tuturor clienților accesibili (sare peste cei dezabonați, blocați de personal sau care au blocat botul). |
| **Statistici și jurnale** | Panou de administrare → Magazin | `STATS` | Statistici; descărcarea jurnalelor botului și de audit (până la 50 MB). |

Valorile permisiunilor: `USE` 1 · `BROADCAST` 2 · `SETTINGS` 4 · `USERS` 8 · `CATALOG` 16 · `ADMINS` 32 · `OWNER` 64 · `STATS` 128 ·
`BALANCE` 256 · `PROMO` 512 · `ORDERS` 1024. Valoarea unui rol este suma (USE + ORDERS = `1025`).

**Pentru clienți** (păstrate pentru fiecare persoană): răspunsul 18+ (cerut o dată cât `ADULTS_ONLY` sau `BUSINESS_ONLY` este activ), limba (`/language`), mesajele de noutăți pornite/oprite și confidențialitatea
(`/settings`), numele / telefonul / orașul / adresa salvate (*Profil → Datele mele*), favorite. Textele pentru clienți spun *precomandă*, iar partea de personal spune *comenzi*. `/help`, `/support`, `/terms`,
`/privacy` și celelalte comenzi din meniul ☰ sunt încorporate.

### În panoul web (`/admin`)

Grupurile din bara laterală: **Comenzi · Clienți · Plăți · Catalog · Marketing · Setări · Ieșire**.

| Setare | Unde | Cine | Ce face |
|---|---|---|---|
| **Metode de livrare** | Catalog → Livrare | Personal/Admin | Metode de livrare cu nume pe limbi, **preț**, sumă opțională **gratuit de la**, stare activ și poziție. Cu cel puțin o metodă activă, clientul alege una după ce introduce adresa, iar prețul ei se adaugă la comandă; fără niciuna, livrarea este gratuită și fără preț. |
| **Produse, categorii** | Catalog | Personal/Admin | Un nume per produs, descrieri pe limbi, opțiuni de greutate, imagini, stoc, reducere. |
| **Expedieri în masă** | Marketing → Mailings | Admin | Titlu, public (toți, pe limbă, cu/fără comenzi), text cu formatare și substituenți, o imagine și **când**: ciornă / trimite acum / programat (în `SHOP_TIMEZONE`). Opțiuni: fără previzualizare link, fără sunet, interzice redirecționarea. Fiecare mesaj are butonul *Oprește aceste mesaje*. |
| **Coduri promoționale, recenzii** | Marketing | Personal/Admin | Aceleași coduri ca în bot; moderarea recenziilor. |
| **Clienți** | Clienți → Customers | Personal/Admin | Câmpurile profilului, limba, soldul, indicatorul de blocare, notele personalului, istoricul comenzilor. *Șterge datele personale* este disponibil per client. |
| **Roluri** | Setări → Roluri | Admin | Permisiuni ca etichete bifate; numărul se calculează automat. |
| **Conturi web** | Setări → Conturi web | Admin | Creează, dezactivează, șterge conturi; nivel **Admin** (totul) sau **Personal** (totul în afară de conturile web). Nu te poți șterge, dezactiva sau retrograda; ultimul Admin activ este protejat. |
| **Contul meu** | Setări → Contul meu | Toți | Propria parolă (8–128 de caractere), limba panoului, ID-ul tău Telegram (necesar pentru *Trimite test mie*), **autentificare în doi pași** opțională (aplicație de autentificare + 8 coduri de rezervă de unică folosință). Un Admin poate reseta al doilea pas pierdut. |
| **Jurnal de audit** | Setări → Jurnal de audit | Utilizatorii panoului | Evidență doar pentru citire a cine ce a făcut (păstrată `AUDIT_RETENTION_DAYS` zile). |
| **Temă / limbă** | Bara laterală / pagina de autentificare | Toți | Comutator luminos/întunecat (urmează sistemul, apoi este reținut în browser); limba panoului en/ru/ro (cookie, un an). |

Comenzile nu pot fi editate liber în panou: fiecare pagină de comandă oferă doar mutările valide pentru starea ei, iar acestea
trec prin același cod ca botul.

Endpoint-uri de monitorizare: `/health` (public: doar `healthy` / 503; detalii complete după autentificare), `/metrics`,
`/metrics/prometheus` (cer autentificare), `/export/{users,orders,operations}` (CSV).

---

## Limite fixe din cod

Acestea **nu** se pot configura fără modificarea codului:

| Ce | Valoare |
|---|---|
| Rata cererilor per utilizator (bot) | 30 cereri / 60 s; navigare 60 / 60 s; achiziții 5 / 60 s; căutări 10 / 60 s; comenzi slash 20 / 60 s. Depășirea limitei globale blochează utilizatorul 5 min. Administratorii sunt scutiți. |
| Autentificare web | 5 încercări eșuate per IP, apoi blocare 15 minute (în memorie, per proces). |
| Starea conversațiilor (Redis) | 1 oră. |
| Durata cache | 5 min implicit; statistici 1 min / 5 min. |
| Cache de roluri | 5 min (30 s pentru „fără rol”). |
| Imagini | JPEG / PNG / WEBP, cel mult 10 MB și 50 de megapixeli. |
| Nume / descrieri | nume ≤ 100 de caractere, descriere ≤ 4000. Preț produs ≤ 99.999.999; stoc ≤ 1.000.000. |
| Datele clientului | nume ≤ 100, telefon ≤ 32, adresă ≤ 500, comentariu ≤ 500, notă de urmărire ≤ 300. |
| Text expediere în masă | 4096 de caractere (1024 cu imagine); circa 20 de mesaje/s, partajate de toate trimiterile în masă. |
| Alerte de eroare | aceeași problemă o dată la 10 min; cel mult 5 la 10 min. |
| Liste de comenzi în bot | 10 pe pagină. |
| Limbi | `en`, `ru`, `ro`. |

---

## Rețete

**Pornire locală minimă**

```env
TOKEN=<de la BotFather>
OWNER_ID=<ID-ul tău>
POSTGRES_DB=telegram_shop
POSTGRES_USER=shop_user
POSTGRES_PASSWORD=<parolă puternică>
```

Restul au valori implicite; cu valorile implicite `ADMIN_*` panoul funcționează doar pe `localhost`.

**Producție pe server (Docker, panou în spatele HTTPS)**

1. Setează `SECRET_KEY`, `ADMIN_PASSWORD`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD` puternice.
2. Setează `MIA_RECIPIENT` / `MIA_PHONE` / `MIA_IBAN`, `PICKUP_ADDRESS`, `DELIVERY_INFO`, `SELLER_INFO`, `PAY_CURRENCY`.
3. Setează `ORDERS_CHAT_ID` la un grup al personalului; dă ambalatorilor un rol cu `ORDERS` (+ `USE`).
4. Pune un reverse proxy cu TLS în fața `127.0.0.1:9090`; păstrează `ADMIN_COOKIE_SECURE=auto` (sau `1`).
5. `docker compose up -d --build`, trimite `/start` o dată, apoi urmează lista de verificare de la prima pornire din README.

**Doar numerar (fără MIA):** lasă toate cele trei `MIA_*` goale și păstrează `COD_ENABLED=1`.

**Doar MIA:** setează o valoare `MIA_*` și `COD_ENABLED=0`.

**Doar ridicare:** `DELIVERY_ENABLED=0`, setează `PICKUP_ADDRESS`.

**Oprește alertele nedorite:** `MIA_REMIND_BEFORE_MIN=0`, `STALE_PAYMENT_ALERT_MIN=0`, `STALE_ORDER_ALERT_MIN=0`, `ERROR_ALERTS=0`.

**Folosește webhook:** `WEBHOOK_ENABLED=1`, `WEBHOOK_URL=https://…`, `WEBHOOK_SECRET=<aleatoriu>`; îndreaptă proxy-ul doar spre
`WEBHOOK_HOST:WEBHOOK_PORT`. În acest mod `SECRET_KEY` și `ADMIN_PASSWORD` reale sunt obligatorii.

---

## Depanare

| Simptom | Cauză |
|---|---|
| `Missing required environment variable: …` la pornire | Una dintre `TOKEN`, `OWNER_ID`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` este goală sau lipsește. |
| `ValueError: invalid literal for int()` | O variabilă numerică conține text sau zecimale. |
| `Refusing to start: the admin panel is reachable …` | `SECRET_KEY` / `ADMIN_PASSWORD` implicite cu `ADMIN_HOST` nelocal sau mod webhook. Setează valori reale. |
| Clienții nu pot finaliza comanda | Nicio metodă de plată (fără `MIA_*`, `COD_ENABLED=0`) sau ambele opțiuni de livrare/ridicare sunt oprite. La pornire se scrie un avertisment. |
| Opțiunea MIA nu apare | Niciuna dintre `MIA_RECIPIENT`, `MIA_PHONE`, `MIA_IBAN` nu este setată. |
| Containerul Redis repornește în buclă | `REDIS_PASSWORD` este goală. |
| Avertisment `Using MemoryStorage` | `REDIS_ENABLED=0` sau Redis inaccesibil: stările și modul de mentenanță se pierd la repornire. |
| Permission denied pe `logs/` sau `data/` (Docker pe Linux) | Setează `PUID` / `PGID` la utilizatorul gazdei. |
| O setare schimbată în `.env` nu are efect | Botul nu a fost repornit; sau variabila este una pe care compose o suprascrie (vezi §13). |
| Conturile cu doi pași nu mai pot intra după schimbarea `SECRET_KEY` | Secretele stocate sunt ilizibile; un Admin trebuie să reseteze acele conturi. |
