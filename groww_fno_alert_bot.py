"""
Groww F&O Cloud Alert Bot (Free GitHub Actions + Telegram)
---------------------------------------------------------
Runs on a free GitHub Actions cloud schedule during NSE market hours
(Mon-Fri, 09:15 - 15:30 IST), even when your PC/phone is turned off.

Environment variables (store in GitHub Repository Secrets):
  TELEGRAM_BOT_TOKEN   - Token from @BotFather (free)
  TELEGRAM_CHAT_ID     - Your numeric Telegram chat ID (free)
  MIN_CAPITAL          - Default: 5000
  MAX_CAPITAL          - Default: 10000
  TARGET_NET_PROFIT    - Default: 500
  RR_RATIO             - Default: 1.5
  DRY_RUN              - Set "1" to print alerts instead of sending
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
WATCHLIST_PATH = Path(__file__).parent / "watchlist.json"


def is_nse_market_hours(now_ist: datetime) -> bool:
    """Return True if current IST time is Mon-Fri between 09:15 and 15:30."""
    if now_ist.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    minutes = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= minutes <= (15 * 60 + 30)


def calculate_groww_metrics(
    contract: dict,
    min_cap: float,
    max_cap: float,
    target_net: float,
    rr_ratio: float,
) -> dict:
    """Compute exact Groww 2026 F&O charges, capital required, Target & SL."""
    lot_size = int(contract["lotSize"])
    premium = float(contract["premium"])
    exchange = contract.get("exchange", "NSE").upper()
    liquidity = float(contract.get("liquidity", 8))

    capital = lot_size * premium
    brokerage = 40.0  # Rs 20 buy + Rs 20 sell on Groww
    buy_val = capital
    approx_sell_val = buy_val + target_net + brokerage
    total_turnover = buy_val + approx_sell_val

    stt = approx_sell_val * 0.0015  # 0.15% sell-side STT effective Apr 1, 2026
    exch_rate = 0.000325 if exchange == "BSE" else 0.0003503
    exch = total_turnover * exch_rate
    sebi_ipft = total_turnover * (0.000001 if exchange == "BSE" else 0.000002)
    stamp = buy_val * 0.00003
    gst = (brokerage + exch + sebi_ipft) * 0.18
    charges = round(brokerage + stt + exch + sebi_ipft + stamp + gst)

    gross_needed = target_net + charges
    pts_needed = gross_needed / lot_size
    pct_move = (pts_needed / premium) * 100.0 if premium > 0 else 999.0
    target_exit = round(premium + pts_needed, 2)
    sl_pts = pts_needed / rr_ratio
    sl_exit = round(max(0.05, premium - sl_pts), 2)
    max_risk = round(sl_pts * lot_size + charges)

    if capital < min_cap:
        fit_status = "UNDER_BUDGET"
    elif capital > max_cap:
        fit_status = "OVER_BUDGET"
    else:
        fit_status = "FITS_BUDGET"

    score = (50.0 if fit_status == "FITS_BUDGET" else 0.0) + (liquidity * 3.0) - (pct_move * 1.4)

    return {
        **contract,
        "capital": round(capital),
        "charges": charges,
        "gross_needed": round(gross_needed),
        "pts_needed": round(pts_needed, 2),
        "pct_move": round(pct_move, 2),
        "target_exit": target_exit,
        "sl_exit": sl_exit,
        "max_risk": max_risk,
        "expected_net": round(target_net),
        "fit_status": fit_status,
        "score": round(score, 2),
    }


def fetch_live_premium(contract: dict) -> float:
    """
    Placeholder hook for a free broker API (e.g. Groww Trade API, Upstox,
    Angel One SmartAPI). Defaults to the premium stored in watchlist.json.
    """
    return float(contract["premium"])


def build_alert_message(
    top_picks: list[dict],
    now_ist: datetime,
    min_cap: float,
    max_cap: float,
    target_net: float,
    rr_ratio: float,
) -> str:
    """Build a concise Telegram BUY/SELL signal alert message."""
    stamp = now_ist.strftime("%d %b %Y, %I:%M %p IST")
    if not top_picks:
        return (
            f"GROWW F&O ALERT [{stamp}]\n"
            f"No contracts fit Rs.{int(min_cap):,} - Rs.{int(max_cap):,} right now.\n"
            f"Update watchlist.json premiums or widen your capital range."
        )

    top = top_picks[0]
    lines = [
        f"GROWW F&O BUY SIGNAL [{stamp}]",
        f"Budget: Rs.{int(min_cap):,} - Rs.{int(max_cap):,} | Target: +Rs.{int(target_net)} net | R:R 1:{rr_ratio}",
        "",
        f"#1 BUY: {top['symbol']} {top['type']} ({top['exchange']})",
        f"  Lot Size: {top['lotSize']} qty | Entry Limit: Rs.{top['premium']:.1f}",
        f"  Wallet Needed: Rs.{top['capital']:,}",
        f"  Target SELL: Rs.{top['target_exit']:.1f} (+{top['pts_needed']:.1f} pts / {top['pct_move']:.1f}%)",
        f"  Stop-Loss SELL: Rs.{top['sl_exit']:.1f} (Max Risk: Rs.{top['max_risk']:,})",
        f"  Est. Groww Charges: Rs.{top['charges']}",
        "",
        "Other Budget-Fit Setups:",
    ]

    for idx, item in enumerate(top_picks[1:4], start=2):
        lines.append(
            f"  {idx}. {item['symbol']} {item['type']} | Entry Rs.{item['premium']:.1f} | "
            f"T Rs.{item['target_exit']:.1f} | SL Rs.{item['sl_exit']:.1f}"
        )

    lines.append("")
    lines.append("Note: Exit manually before cut-off to avoid Rs.50+GST auto square-off.")
    return "\n".join(lines)


def send_telegram_alert(bot_token: str, chat_id: str, message: str) -> bool:
    """Send a plain-text message via the free Telegram Bot API."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = urllib.parse.urlencode(
        {"chat_id": chat_id, "text": message, "disable_web_page_preview": "true"}
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return bool(data.get("ok"))


def main() -> int:
    force_run = "--test" in sys.argv
    now_ist = datetime.now(IST)

    if not force_run and not is_nse_market_hours(now_ist):
        print(f"[{now_ist.isoformat()}] Outside NSE market hours (09:15-15:30 IST). Skipping.")
        return 0

    min_cap = float(os.getenv("MIN_CAPITAL", "5000"))
    max_cap = float(os.getenv("MAX_CAPITAL", "10000"))
    target_net = float(os.getenv("TARGET_NET_PROFIT", "500"))
    rr_ratio = float(os.getenv("RR_RATIO", "1.5"))
    dry_run = os.getenv("DRY_RUN", "0") == "1" or force_run

    with WATCHLIST_PATH.open("r", encoding="utf-8") as f:
        raw_contracts = json.load(f)

    evaluated = []
    for c in raw_contracts:
        updated = dict(c)
        updated["premium"] = fetch_live_premium(c)
        evaluated.append(calculate_groww_metrics(updated, min_cap, max_cap, target_net, rr_ratio))

    evaluated.sort(key=lambda x: x["score"], reverse=True)
    qualifying = [c for c in evaluated if c["fit_status"] == "FITS_BUDGET"]

    message = build_alert_message(qualifying, now_ist, min_cap, max_cap, target_net, rr_ratio)
    print(message)

    if dry_run:
        print("\n[DRY RUN] Telegram send skipped.")
        return 0

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not bot_token or not chat_id:
        print("\nERROR: Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID.", file=sys.stderr)
        return 1

    ok = send_telegram_alert(bot_token, chat_id, message)
    print("\nTelegram alert sent:" , ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
