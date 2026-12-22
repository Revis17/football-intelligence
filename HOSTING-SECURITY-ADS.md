# Hostimi, Siguria dhe Ads — udhëzues i plotë

Ky skedar përmbledh gjithçka që të duhet për ta publikuar faqen në internet në mënyrë të sigurt dhe me sponsorë/ads.

---

## 1) HOSTING — ku ta vendosësh faqen

Zgjidh **njërën** rrugë:

### A) Render — FALAS, ~5 minuta (rekomandimi)
1. Shko te **render.com** → **Sign up with GitHub** (free)
2. **New + → Blueprint** → zgjidh repo-n **Revis17/football-intelligence** → **Apply**
3. Render lexon render.yaml: instalon gjithçka, importon të dhënat (update_all.py) dhe e publikon në **https://football-intelligence.onrender.com**
4. Çdo git push në GitHub ripublikon automatikisht

*Kufizimet e planit falas:* fle kur s'ka vizitorë (vizita e parë zgjat ~30-60s); databaza rimportohet në çdo deploy.

### B) VPS — rreth €5.49/muaj, gjithmonë ndezur (Hetzner)
1. Krijo server **Ubuntu 24.04** te Hetzner (~€5.49/muaj, anulo kur të duash)
2. Lidhu me SSH dhe ekzekuto skriptin e inst­alimit (deploy/setup_vps.sh nga repo):
   curl -sL https://raw.githubusercontent.com/Revis17/football-intelligence/main/deploy/setup_vps.sh | bash
3. Skripti instalon gjithçka: shërbimin, HTTPS automatik (Caddy), firewall, dhe sync automatik çdo të hënë.
4. Vendos domenin tënd (A-record) → faqja në https://domeni-yt.

### C) Streamlit Cloud — FALAS (vetëm ndërfaqja klasike)
visit **share.streamlit.io** → New app → repo Revis17/football-intelligence → Main file app.py → Deploy.

---

## 2) SIGURIA — çfarë të vendosësh vetë (5 gjëra)

1. **2FA** në GitHub + Render/VPS — gjëja më e rëndësishme
2. **HTTPS gjithmonë** — Render/Caddy e japin falas; kurrë HTTP publik me çelësa
3. **Sekretet vetëm në host** (kurrë në git/chat/kod):
   - FOOTBALL_DATA_API_KEY — çelësi falas nga football-data.org (opsionale)
   - API_TOKEN — gjenero me: python -c "import secrets; print(secrets.token_hex(24))" (mbron endpoint-et e shtrenjta: Monte Carlo / Sync / Backtest)
   - CRYPTO_BTC_ADDRESS / CRYPTO_ETH_ADDRESS / CRYPTO_USDT_ADDRESS / CRYPTO_LTC_ADDRESS — adresat e wallet-it tënd (opsionale, për donacione)
4. **Backup** — python scripts/backup_db.py herë pas here
5. **CI i kuq?** — nëse pip-audit paralajmëron diçka, përditëso paketën dhe ripubliko

**Tashmë të integruara në kod:** security headers (CSP/HSTS/nosniff/frame-deny), rate-limiting për IP, bind vetëm localhost lokal, upload cap 10MB, telemetry OFF, secret-scan + pip-audit në CI për çdo push. Aplikacioni nuk mbledh llogari ose të dhëna personale.

---

## 3) ADS / SPONSORËT — si fitohen para

Slotet janë gati në faqe (3 vende të etiketuara Sponsored: sipërfaqja, dashboard, footer).

1. **Domain yt** (~€12/vit) — AdSense zakonisht refuzon subdomenet .onrender.com
2. **Google AdSense** (falas): adsense.google.com → shto domenin → verifikim DNS → prit shqyrtimin
3. Pas miratimit, vendosi ID-të në një vend të vetëm — frontend/app.js → SPONSOR_CONFIG:
   adsenseClient: "ca-pub-XXXXXXXXXXXXXXXX", slots: { adTop: "1234567890", adDash: "2345678901", adFoot: "3456789012" }
   dhe rreshtin real në frontend/ads.txt:
   google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0
4. **Sponsorë direkt** (më vonë, kur të kesh trafik): në të njëjtin config slots[id] = { brand, text, url } — tashmë shfaqen automatikisht me etiketën Sponsored

**Realiteti:** ads paguajnë për trafik, jo për kodin — fillimi është i ngadaltë. Sportet: rreth $5-20 për 1,000 pamje faqeje. Kurrë mos i paraqit parashikimet si fitore të garantuara dhe mos i drejto audiencës si këshilla bastesh (rrezik për llogarinë AdSense + rregulla shtesë). Taksat i deklaron sipas vendit tënd.

---

## 4) CRYPTO (opsionale)
Support faqja shfaq wallet-e me QR kur vendos adresat në secrets (shiko §2.3).
Fatura kripto për sponsorë: merr çelës falas te nowpayments.io → NOWPAYMENTS_API_KEY.
Kripto është i pakthyeshëm — verifiko rrjetin (USDT-TRC20 fillon me T) dhe testo me shumë të vogël. Kurrë mos ndaj seed phrase/private keys askund.

---

## 5) Çfarë kontrollohet automatikisht
- python -m pytest tests -q — testet
- python scripts/final_control.py — integriteti i databazës (dyshime, data, HT)
- python scripts/check_secrets.py — skanim sekretash
- CI në GitHub: teste + secret scan + pip-audit + UI smoke në çdo push
- Sync javor: workflow sync.yml (mund ta nisësh manualisht nga Actions)
