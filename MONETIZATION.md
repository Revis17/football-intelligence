# Making money from this website — sponsors & ads

Realistic guide, in order. The code side (sponsor slots, privacy page) is
already built in — the steps below are the account/hosting side only you can do.

## 0. Reality check first
- Ads/sponsors pay for **traffic**, not for the code. A brand-new site earns
  close to $0 until it has steady daily visitors (think weeks/months of growth).
- Betting/odds features can get a site **limited or rejected by Google AdSense**
  (gambling-ad policy). Pure statistics/predictions content is usually fine;
  odds-comparison panels raise the risk. Never market this as betting advice —
  the app already disclaims everywhere. Sponsors in betting/gambling are also
  heavily regulated (18+ only, country rules) — start with non-betting sponsors.
- Nothing here is financial advice; handle tax/reporting per your country.

## 1. Get a proper website address (required for ads)
AdSense approval almost always requires **your own domain** (a `*.onrender.com`
subdomain is usually rejected).
1. Deploy on Render (free, see `HOSTING.md`) **or** a VPS.
2. Buy a domain (~$10-15/year at any registrar) and attach it as the
   custom domain in Render/VPS+Caddy (HTTPS is automatic on both).

## 2. Google AdSense (easiest money, slow start)
1. Create an AdSense account at <https://adsense.google.com> (free).
2. Add your domain, verify ownership (DNS TXT record as instructed).
3. Wait for review (days to a few weeks). The app helps: original content,
   Privacy Policy + About pages (already in the app), no user accounts.
4. On approval you get a publisher ID (`ca-pub-…`) and per-placement Ad Slot IDs.
   Paste them into `frontend/app.js` → `SPONSOR_CONFIG`:
   ```js
   const SPONSOR_CONFIG = {
     adsenseClient: "ca-pub-XXXXXXXXXXXXXXXX",
     slots: { adTop: "1234567890", adDash: "2345678901", adFoot: "3456789012" },
   };
   ```
   The three labelled slots (top strip, dashboard in-feed, footer) fill automatically.
5. Replace the comment lines in `frontend/ads.txt` with your real line:
   `google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0`
6. Redeploy. Earnings dashboard appears in AdSense; payout thresholds/rules are Google's.

Earnings maths (rough): sports display RPM often ~$5-20 per 1,000 pageviews
(move with country/audience). 10k pageviews/month ≈ $50-200/month — growing
traffic is the whole game.

## 3. Direct sponsors (later, needs audience)
Once you have measurable traffic (e.g. 1k+ daily visitors), businesses pay
directly for a slot. The same three slots take a direct sponsor by setting
`slots[id] = { brand, text, url }` in `SPONSOR_CONFIG` — labelled “Sponsored”
as advertising rules require. Best first targets: local businesses, sports
streaming/VPN/fantasy/merch brands (avoid gambling sponsors unless you are
licensed/age-gated in your jurisdiction). Pricing is negotiated per placement
(monthly flat fee is simplest).

## 4. Premium subscription (advanced path)
Charge for extras (e.g. removing sponsor slots, advanced Monte Carlo exports)
via **Stripe** (needs account + ID verification in a supported country):
app-side you'd add a checkout link and a simple entitlement check
(`API_TOKEN` per subscriber is the simplest version of this).

## Crypto payments (donations & sponsor invoices) — implemented

The premium app has a **Support** page wired for crypto. Two modes:

### A. Donation wallets (simplest, you receive coins directly)
1. Create wallets you control: e.g. MetaMask (ETH/USDT-ERC20) or an exchange
   account (BTC/USDT) — **write down your seed phrase offline; never share it**.
2. In your host's secret settings (Render dashboard / VPS `.env`), set any of:
   `CRYPTO_BTC_ADDRESS`, `CRYPTO_ETH_ADDRESS`, `CRYPTO_USDT_ADDRESS` (send TRC20 USDT — cheap fees),
   `CRYPTO_LTC_ADDRESS` to your **receiving** addresses.
3. Redeploy. The Support page then shows each coin's address + QR code with a
   Copy button. Addresses are public by design — that's how donation wallets work.
4. Test with a tiny amount first, and always double-check network (e.g. USDT-TRC20
   addresses start with `T`). Crypto transfers are irreversible.

### B. Sponsor invoices via NOWPayments (hosted checkout, pays by card or crypto)
1. Create a free merchant account at <https://nowpayments.io>, complete verification,
   and copy your **API key** into the host secret `NOWPAYMENTS_API_KEY`
   (also set `API_TOKEN` — invoice creation sits behind it).
2. In the app: **Support → amount → Create crypto invoice**. The sponsor lands on
   NOWPayments' hosted checkout; enable the IPN webhook in your NOWPayments
   dashboard to get notified/verify payments (or confirm manually — activation
   of a sponsor slot is manual via `SPONSOR_CONFIG` in `frontend/app.js`).
3. Payout: NOWPayments settles to your exchange/bank per your settings.

### Notes & responsibilities
- Declare crypto income per your country's tax rules; keep wallet/invoice records.
- Never print seed phrases/private keys anywhere; the app never needs them.
- Sponsors paying in crypto still count as advertising — keep the “Sponsored” labels.

## 5. Keep it clean while growing
- No fake predictions, no “guaranteed wins” language (already disclaimed app-wide).
- Keep CI green (secret scan + pip-audit run on every push) and keys only in
  host secret settings — see `SECURITY.md`.
- Disclose every paid placement as “Sponsored” (already the slot design).
