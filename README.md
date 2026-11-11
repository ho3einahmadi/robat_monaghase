# robat_monaghase — Auction scraper bot

**English** · [فارسی](#فارسی)

A Playwright-based desktop tool that logs in to the Setad Iran portal, searches auctions/tenders for a list of product keywords, saves the result tables (HTML) or screenshots/PDFs, and can report results through a Bale messenger bot.

- `html_format/` — scrapes tables to HTML and sends reports via Bale
- `img_format/` — captures screenshots/PDFs of the results

### Setup
```bash
pip install playwright requests
playwright install chromium
cp .env.example .env   # SETAD_USERNAME, SETAD_PASSWORD, BALE_BOT_TOKEN, BALE_CHAT_ID
```
Export the variables (or load the `.env`) and run `python html_format/main.py`.

### Security notes
Credentials and tokens are read from the environment only. Screenshots and logs are git-ignored because they can contain account data. Use the portal only in line with its terms of service.

---

<a id="فارسی"></a>

<div dir="rtl">

## robat_monaghase — Auction scraper bot

یک ابزار دسکتاپ مبتنی بر Playwright که وارد پورتال ستاد ایران می‌شود، مزایده‌ها/مناقصه‌ها را برای فهرستی از کلیدواژهٔ محصولات جست‌وجو می‌کند، جدول نتایج را به‌صورت HTML یا اسکرین‌شات/PDF ذخیره می‌کند و می‌تواند گزارش را از طریق بات پیام‌رسان بله بفرستد.

- `html_format/` — استخراج جدول‌ها به HTML و ارسال گزارش با بله
- `img_format/` — گرفتن اسکرین‌شات/PDF از نتایج

### راه‌اندازی
```bash
pip install playwright requests
playwright install chromium
cp .env.example .env   # SETAD_USERNAME و SETAD_PASSWORD و BALE_BOT_TOKEN و BALE_CHAT_ID
```
متغیرها را تنظیم کنید و `python html_format/main.py` را اجرا کنید.

### نکتهٔ امنیتی
نام کاربری، رمز و توکن فقط از متغیر محیطی خوانده می‌شوند. اسکرین‌شات‌ها و لاگ‌ها در `.gitignore` هستند چون ممکن است اطلاعات حساب داشته باشند. از پورتال فقط مطابق قوانین آن استفاده کنید.

</div>
