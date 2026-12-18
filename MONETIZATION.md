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

## 5. Keep it clean while growing
- No fake predictions, no “guaranteed wins” language (already disclaimed app-wide).
- Keep CI green (secret scan + pip-audit run on every push) and keys only in
  host secret settings — see `SECURITY.md`.
- Disclose every paid placement as “Sponsored” (already the slot design).
