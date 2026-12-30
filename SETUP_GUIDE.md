# Free 24/7 Cloud Setup Guide — Groww F&O BUY/SELL Alerts

This runs automatically on **GitHub Actions (free tier)** and sends instant **Telegram push notifications** to your mobile phone during NSE market hours (**Mon–Fri, 9:15 AM – 3:30 PM IST**), **even when your computer is completely turned off**.

Total cost: **₹0** (no paid VPS, no paid SMS gateway, no DLT registration).

## Step 1: Create your free Telegram Bot (2 minutes)
1. Open Telegram on your phone and search for **@BotFather**.
2. Send `/newbot`, give it a name (e.g., `MyGrowwFnOBot`), and copy the **Bot Token** it gives you.
3. Open your new bot and tap **Start** (send any message like `hi`).
4. To find your **Chat ID**, search Telegram for **@userinfobot** (or visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser) and copy your numeric `id`.

## Step 2: Create a free private GitHub repository
1. Log in to **GitHub** and create a new **Private** repository (e.g., `groww-fno-alerts`).
2. Upload these files from this zip (keep the folder structure):
   - `groww_fno_alert_bot.py`
   - `watchlist.json`
   - `.github/workflows/fno_alerts.yml`

## Step 3: Add your secret tokens securely
1. Open your GitHub repo -> **Settings** -> **Secrets and variables** -> **Actions**.
2. Click **New repository secret** and add:
   - Name: `TELEGRAM_BOT_TOKEN` | Value: *(your BotFather token)*
   - Name: `TELEGRAM_CHAT_ID` | Value: *(your numeric Chat ID)*

## Step 4: Test it immediately
1. Go to the **Actions** tab in your GitHub repo.
2. Click **Groww F&O Free Cloud Alerts** -> **Run workflow** -> leave `test_mode` as `true` -> click **Run workflow**.
3. Check the job log to confirm the alert format. Once confirmed, disable `test_mode` when running manually or let the automatic NSE schedule send live alerts to your phone every 30 minutes (Mon–Fri, 9:15 AM – 3:30 PM IST).

## Step 5: Connect live option premiums (optional)
By default, the bot reads premiums from `watchlist.json`. To pull live market prices automatically, replace the body of `fetch_live_premium(contract)` in `groww_fno_alert_bot.py` with your broker API call (such as Groww Trade API, Upstox, or Angel One SmartAPI).
