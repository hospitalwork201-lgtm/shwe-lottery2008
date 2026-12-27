import os
import re
import time
import json
import uuid
import hashlib
import logging
import asyncio
import math
import random
import unicodedata
from datetime import datetime, timedelta
from typing import Dict, Any, Set, Optional, List, Tuple

import requests
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from telegram.constants import ParseMode

# ================= LOGGING =================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("merged-bot")

# ================= CONFIG (Signal Mode) =================
SIGNAL_TOKEN = os.getenv("BOT_TOKEN", "8501611724:AAHZUIZVeZeorIUUtB5X4q_d3sng7yrsqDw")
BASE_URL = "https://api.shweshwbb.com/api/webapi/"
IGNORE_SSL = False

DEFAULT_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Ar-Origin": "https://www.shwelottery.casino",
    "Content-Type": "application/json;charset=UTF-8",
    "Origin": "https://www.shwelottery.casino",
    "Referer": "https://www.shwelottery.casino/",
    "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "X-App-Type": "H5"
}

POLL_WINGO = 10
POLL_TRX = 5

TRX_PHONE = os.getenv("TRX_PHONE", "9756126356")      # without 95
TRX_PASSWORD = os.getenv("TRX_PASSWORD", "Thu200825")

ADMINS: Set[int] = {7812384706}                       # admin IDs

USERS_FILE = "allowed_users.json"
USERS_REGISTRY_FILE = "users_registry.json"
ADMIN_SETTINGS_FILE = "admin_settings.json"
MARKET_HISTORY_FILE = "market_history.json"
ALLOWED_GAME_IDS_FILE = "users_shwelottery.json"

WIN = "✅ WIN"
LOSE = "⭕ LOSE"

LINE_WIDTH = 18
SEP_LINE = "─" * LINE_WIDTH
SIGNAL_DASH = "─" * 20

# ================= CONFIG (Auto Bet Mode) =================
AUTO_BOT_TOKEN = SIGNAL_TOKEN
AUTO_BASE_URL = BASE_URL
AUTO_IGNORE_SSL = IGNORE_SSL

WIN_LOSE_CHECK_INTERVAL = 2
MAX_RESULT_WAIT_TIME = 60
ADMIN_ID = 7812384706
MAX_BALANCE_RETRIES = 10
BALANCE_RETRY_DELAY = 5
BALANCE_API_TIMEOUT = 20
BET_API_TIMEOUT = 30
MAX_BET_RETRIES = 3
BET_RETRY_DELAY = 5
MAX_CONSECUTIVE_ERRORS = 5
MESSAGE_RATE_LIMIT_SECONDS = 10
MAX_TELEGRAM_RETRIES = 3
TELEGRAM_RETRY_DELAY = 2
CHANNEL_SIGNAL_EXPIRY_TIME = 120000   # 120 seconds
CHANNEL_SIGNAL_WAIT_TIME = 15000      # 15 seconds
DELAY_AFTER_RESULT = 12000            # 12 seconds
MYANMAR_TIME_OFFSET = 6.5 * 60 * 60
SESSION_EXPIRY_TIME = 6 * 60 * 60 * 1000  # 6 hours

VIRTUAL_BALANCE = 1000000

# ================= MODE MANAGEMENT =================
user_mode: Dict[int, str] = {}

# ================= SIGNAL MODE GLOBALS =================
signal_user_state: Dict[int, Dict[str, Any]] = {}
ALLOWED_USERS: Set[int] = set()
USER_REGISTRY: dict = {}
ADMIN_SETTINGS: dict = {}
CHANNEL_STATE: Dict[str, Dict[str, Any]] = {}

# Global live market settled results tracker
WINGO_LIVE_RESULTS: List[Tuple[str, int]] = []
TRX_LIVE_RESULTS: List[Tuple[str, int]] = []

# ================= AUTO MODE GLOBALS =================
auto_user_settings: Dict[int, Dict[str, Any]] = {}
auto_user_sessions: Dict[int, requests.Session] = {}
auto_user_temp: Dict[int, dict] = {}
auto_user_stats: Dict[int, dict] = {}
auto_user_game_info: Dict[int, dict] = {}
auto_user_pending_bets: Dict[int, dict] = {}
auto_user_waiting_for_result: Dict[int, bool] = {}
auto_user_skipped_bets: Dict[int, dict] = {}
auto_user_should_skip_next: Dict[int, bool] = {}
auto_user_sl_skip_waiting_for_win: Dict[int, bool] = {}
auto_user_delay_until: Dict[int, int] = {}
auto_user_balance_warnings: Dict[int, bool] = {}
auto_user_result_history: Dict[int, list] = {}
auto_user_command_locks: Dict[int, bool] = {}
auto_user_session_expiry: Dict[int, int] = {}
auto_user_login_credentials: Dict[int, dict] = {}
auto_user_period_counters: Dict[int, int] = {}
auto_user_last_processed_period: Dict[int, str] = {}
auto_user_processed_periods_tracker: Dict[int, set] = {}
auto_user_waiting_signals: Dict[int, dict] = {}
auto_user_skip_result_wait: Dict[int, str] = {}
auto_user_stop_initiated: Dict[int, bool] = {}
auto_user_last_10_results: Dict[int, list] = {}
auto_user_ai_last_10_results: Dict[int, list] = {}
auto_user_last_numbers: Dict[int, list] = {}
auto_user_lyzo_round_count: Dict[int, int] = {}
auto_user_ai_round_count: Dict[int, int] = {}
auto_user_manual_bet_history: Dict[int, list] = {}
auto_user_bet_history: Dict[int, list] = {}
auto_user_all_results: Dict[int, list] = {}
auto_user_last_smart_alert_period: Dict[int, str] = {}

allowed_game_ids: Set[int] = set()
saved_channels: List[dict] = []
channel_signals: Dict[str, dict] = {}

# ================= AUTO SWITCHABLE STRATEGIES LIST =================
AUTO_SWITCH_STRATEGIES = {
    "AI_TRT": "🧠 AI TRT PRO",
    "TREND_FOLLOW": "📈 TREND FOLLOW",
    "ALTERNATE": "🔄 ALTERNATE",
    "AI_PREDICTION": "🤖 AI PREDICTION",
    "DREAM": "💭 DREAM",
    "BABIO": "🌙 BABIO",
    "LEO": "🦁 LEO",
    "ALINKAR": "🚬 ALINKAR",
    "MAY_BARANI": "🐰 MAY BARANI",
    "BEATRIX": "👑 BEATRIX",
    "LYZO": "🔮 LYZO",
}

# ================= MARKET HISTORY PERSISTENCE =================
def load_market_history() -> None:
    global WINGO_LIVE_RESULTS, TRX_LIVE_RESULTS
    if not os.path.exists(MARKET_HISTORY_FILE):
        return
    try:
        with open(MARKET_HISTORY_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            WINGO_LIVE_RESULTS = [(str(p), int(num)) for p, num in d.get("wingo", [])][-5000:]
            TRX_LIVE_RESULTS = [(str(p), int(num)) for p, num in d.get("trx", [])][-5000:]
            logger.info(f"Loaded market history: WINGO={len(WINGO_LIVE_RESULTS)}, TRX={len(TRX_LIVE_RESULTS)}")
    except Exception as e:
        logger.error(f"Failed to load market history: {e}")

def save_market_history() -> None:
    try:
        with open(MARKET_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "wingo": WINGO_LIVE_RESULTS[-5000:],
                "trx": TRX_LIVE_RESULTS[-5000:]
            }, f, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Failed to save market history: {e}")

# ================= LOAD/SAVE FUNCTIONS (Signal Mode) =================
def signal_load_allowed_users() -> Set[int]:
    global ALLOWED_USERS
    if not os.path.exists(USERS_FILE):
        signal_save_allowed_users(set())
        return set()
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(int(x) for x in data)
    except Exception:
        return set()

def signal_save_allowed_users(users: Set[int]) -> None:
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(list(users)), f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save allowed users: {e}")

def signal_load_user_registry() -> dict:
    if not os.path.exists(USERS_REGISTRY_FILE):
        signal_save_user_registry({})
        return {}
    try:
        with open(USERS_REGISTRY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def signal_save_user_registry(reg: dict) -> None:
    try:
        with open(USERS_REGISTRY_FILE, "w", encoding="utf-8") as f:
            json.dump(reg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save user registry: {e}")

def signal_load_admin_settings() -> dict:
    default = {
        "win_sticker_id": None,
        "lose_sticker_id": None,
        "auto_win_sticker_id": None,
        "auto_lose_sticker_id": None,
        "channels": {}
    }
    if not os.path.exists(ADMIN_SETTINGS_FILE):
        signal_save_admin_settings(default)
        return default
    try:
        with open(ADMIN_SETTINGS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            if "channels" not in d or not isinstance(d["channels"], dict):
                d["channels"] = {}
            d.setdefault("win_sticker_id", None)
            d.setdefault("lose_sticker_id", None)
            d.setdefault("auto_win_sticker_id", None)
            d.setdefault("auto_lose_sticker_id", None)
            return d
    except Exception:
        return default

def signal_save_admin_settings(d: dict) -> None:
    try:
        with open(ADMIN_SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Failed to save admin settings: {e}")

# ================= LOAD/SAVE FUNCTIONS (Auto Mode) =================
def auto_load_allowed_users():
    global allowed_game_ids
    try:
        with open(ALLOWED_GAME_IDS_FILE, 'r') as f:
            data = json.load(f)
            allowed_game_ids = set(int(x) for x in data.get('allowed_ids', []))
            logger.info(f"Loaded {len(allowed_game_ids)} auto game IDs")
    except FileNotFoundError:
        allowed_game_ids = set()
        auto_save_allowed_users()
    except Exception as e:
        logger.error(f"Error loading {ALLOWED_GAME_IDS_FILE}: {e}")
        allowed_game_ids = set()

def auto_save_allowed_users():
    try:
        with open(ALLOWED_GAME_IDS_FILE, 'w') as f:
            json.dump({'allowed_ids': list(allowed_game_ids)}, f, indent=4)
            logger.info(f"Saved {len(allowed_game_ids)} auto game IDs")
    except Exception as e:
        logger.error(f"Error saving user list: {e}")

def auto_load_saved_channels():
    global saved_channels
    try:
        with open('saved_channels.json', 'r') as f:
            saved_channels = json.load(f)
            logger.info(f"Loaded {len(saved_channels)} saved channels")
    except FileNotFoundError:
        saved_channels = []
        auto_save_saved_channels()
    except Exception as e:
        logger.error(f"Error loading saved_channels.json: {e}")
        saved_channels = []

def auto_save_saved_channels():
    try:
        with open('saved_channels.json', 'w') as f:
            json.dump(saved_channels, f, indent=4)
            logger.info(f"Saved {len(saved_channels)} channels")
    except Exception as e:
        logger.error(f"Error saving saved_channels.json: {e}")

def auto_load_user_credentials():
    try:
        with open('user_credentials.json', 'r') as f:
            data = json.load(f)
            auto_user_login_credentials.update({int(k): v for k, v in data.items()})
            logger.info(f"Loaded credentials for {len(data)} users")
    except FileNotFoundError:
        auto_save_user_credentials()
    except Exception as e:
        logger.error(f"Error loading user_credentials.json: {e}")

def auto_save_user_credentials():
    try:
        with open('user_credentials.json', 'w') as f:
            json.dump(auto_user_login_credentials, f, indent=4)
            logger.info(f"Saved credentials for {len(auto_user_login_credentials)} users")
    except Exception as e:
        logger.error(f"Error saving user_credentials.json: {e}")

def auto_load_user_settings():
    try:
        with open('user_settings.json', 'r') as f:
            data = json.load(f)
            for k, v in data.items():
                v["running"] = False
                v.pop("task", None)
                auto_user_settings[int(k)] = v
            logger.info(f"Loaded settings for {len(data)} users")
    except FileNotFoundError:
        auto_save_user_settings()
    except Exception as e:
        logger.error(f"Error loading user_settings.json: {e}")

def auto_save_user_settings():
    try:
        serializable = {}
        for uid, cfg in auto_user_settings.items():
            clean_cfg = {k: v for k, v in cfg.items() if k != "task"}
            serializable[str(uid)] = clean_cfg
        with open('user_settings.json', 'w') as f:
            json.dump(serializable, f, indent=4)
            logger.info(f"Saved settings for {len(serializable)} users")
    except Exception as e:
        logger.error(f"Error saving user_settings.json: {e}")

def auto_get_default_user_settings():
    return {
        "strategy": "AI_TRT",
        "betting_strategy": "Martingale",
        "game_type": "WINGO",
        "bet_type": "BS",
        "martin_index": 0,
        "dalembert_units": 1,
        "pattern_index": 0,
        "running": False,
        "consecutive_losses": 0,
        "current_layer": 0,
        "skip_betting": False,
        "sl_layer": None,
        "original_martin_index": 0,
        "original_dalembert_units": 1,
        "original_custom_index": 0,
        "custom_index": 0,
        "layer_limit": 1,
        "virtual_mode": False,
        "bet_sizes": [100],
        "bet_allowance_enabled": False,
        "bet_allowance_initial": 0,
        "bet_allowance_remaining": 0,
        "bet_allowance_zero_notified": False,
        "max_50_percent_guard": False,
        "manual_plan_sizes": [100, 300, 900, 2700],
        "manual_plan_index": 0,
        "manual_last_bet_amount": 0,
        "manual_header_msg_id": None,
        "manual_auto_step_enabled": False,
        "manual_mode_active": False,
        "bs_wait_count": 0,
        "bs_wait_active": False,
        "bs_wait_remaining": 0,
        "fallback_on_expired_signal": True,
        "min_signal_confidence": 60,
        "target_channel_id": None,
        "profit_stop_active": False,
        "target_profit": None,
        "stop_loss": None,
        "pattern": None,
        "trend_skip_reason": None,
        "entry_layer": 1,
        "entry_layer_tracking": {
            "consecutive_losses": 0,
            "waiting_for_consecutive_losses": 0,
            "in_real_bet_mode": False,
            "layer_applied": 1
        },
        "signal_expiry_warned": False,
        "expiry_warning_sent": False,
        "last_matched_signal": None,
        "last_processed_period": None,
        "waiting_for_result": False,
        "auto_switch_enabled": False,
        "auto_switch_loss_limit": 2,
        "auto_switch_strategies": [],
        "auto_switch_index": 0,
        "auto_switch_loss_counter": 0,
        "auto_history_on_win": True,
        "ai_trt_smart_skip": False,
        "anti_tilt_enabled": False,
        "anti_tilt_losses": 3,
        "anti_tilt_wait_mins": 3,
        "anti_tilt_loss_count": 0,
        "leaderboard_auto_select": False,
        "smart_alert_enabled": True,
    }

# ================= INITIAL LOADS =================
ALLOWED_USERS = signal_load_allowed_users()
USER_REGISTRY = signal_load_user_registry()
ADMIN_SETTINGS = signal_load_admin_settings()
load_market_history()

auto_load_allowed_users()
auto_load_saved_channels()
auto_load_user_credentials()
auto_load_user_settings()

# ================= HELPER FUNCTIONS (Signal Mode) =================
def signal_safe_html(x) -> str:
    s = "" if x is None else str(x)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def signal_code_id(x) -> str:
    return f"<code>{signal_safe_html(str(x))}</code>"

def signal_pre_block(text: str) -> str:
    return f"<pre>{signal_safe_html(text)}</pre>"

def signal_extract_ids(text: str) -> List[int]:
    return [int(x) for x in re.findall(r"-100\d{6,}", text or "")]

def signal_pct(win: int, total: int) -> str:
    if total <= 0:
        return "0.00%"
    return f"{(win * 100.0 / total):.2f}%"

def signal_winrate_text(win: int, lose: int) -> str:
    return signal_pct(win, win + lose)

def make_progress_bar(pct: float, length: int = 10) -> str:
    filled = int(round((pct / 100.0) * length))
    filled = max(0, min(length, filled))
    return "▰" * filled + "▱" * (length - filled)

def signal_is_back(text: str) -> bool:
    t = (text or "").strip()
    return t in {"⬅ Back", "◀ Back", "🔙 Back", "Back", "back", "BACK"}

def signal_user_profile_link(uid: int, label: str) -> str:
    return f'<a href="tg://user?id={uid}">{signal_safe_html(label)}</a>'

def signal_username_link(username: str, label: Optional[str] = None) -> str:
    u = (username or "").strip().lstrip("@")
    if not u:
        return ""
    text = label if label is not None else f"@{u}"
    return f'<a href="https://t.me/{signal_safe_html(u)}">{signal_safe_html(text)}</a>'

def signal_channel_link(username: str, label: str) -> str:
    u = (username or "").strip().lstrip("@")
    if not u:
        return signal_safe_html(label)
    return f'<a href="https://t.me/{signal_safe_html(u)}">{signal_safe_html(label)}</a>'

def signal_format_signal(title: str, period: str, prediction: str, step_now: int, strategy_name: str) -> str:
    return (
        f"{SIGNAL_DASH}⚔️ {title} SIGNAL ⚔️{SIGNAL_DASH}\n"
        f"🧠 STRATEGY: {strategy_name}\n"
        f"⏱ PERIOD: {period} ⏱\n"
        f"📡 SIGNAL ➡ {prediction} {step_now}×\n"
        f"{SIGNAL_DASH}"
    )

def signal_format_result(title: str, period: str, number: int, outcome: str) -> str:
    return (
        f"{SIGNAL_DASH}⚔️ {title} SIGNAL ⚔️{SIGNAL_DASH}\n"
        f"⏱ PERIOD: {period} ⏱\n"
        f"🔔 RESULT ({number}) → {outcome}\n"
        f"{SIGNAL_DASH}"
    )

def signal_format_skip(title: str, period: str, prediction: str, strategy_name: str, reason: str) -> str:
    return (
        f"{SIGNAL_DASH}⚔️ {title} SIGNAL ⚔️{SIGNAL_DASH}\n"
        f"🧠 STRATEGY: {strategy_name}\n"
        f"⏱ PERIOD: {period} ⏱\n"
        f"⏭ SKIP ({prediction}) → {reason}\n"
        f"{SIGNAL_DASH}"
    )

# ================= MANUAL CHANNEL SIGNAL FORMATTERS =================
def format_manual_channel_signal_msg(period: str, side: str, step: int, note: str) -> str:
    side_word = "Big" if side == "B" else "small"
    note_clean = note.strip() if note and note.strip() else "ကိုယ်တိုင်ချနေတာပါ"
    return (
        f"⚡TRT Signal ချနေသည်⚡\n"
        f"------------------------------------------\n"
        f"⏰Period:{period}\n"
        f"🎯Signal:{side_word} {step}×\n"
        f"📝Note  ;{note_clean}\n"
        f"------------------------------------------"
    )

def format_manual_channel_result_msg(period: str, side: str, number: int, is_win: bool) -> str:
    side_word = "Big" if side == "B" else "Small"
    res_word = "Win✅" if is_win else "Lose⭕"
    note_word = "အောင်မြင်သည်" if is_win else "မအောင်မြင်ပါ"
    return (
        f"⚡TRT Signal ချနေသည်⚡\n"
        f"------------------------------------------\n"
        f"⏰Period:{period}\n"
        f"🎯Signal:{side_word} ({number}){res_word}\n"
        f"📝Note  ;{note_word}\n"
        f"------------------------------------------"
    )

def parse_manual_channel_signal_input(text: str) -> Optional[Tuple[str, str]]:
    raw = (text or "").strip()
    if not raw:
        return None
    parts = raw.split(None, 1)
    first_word = parts[0].strip().lower()
    note_part = parts[1].strip() if len(parts) > 1 else ""

    if first_word in ("s", "small"):
        return ("S", note_part or "ကိုယ်တိုင်ချနေတာပါ")
    if first_word in ("b", "big"):
        return ("B", note_part or "ကိုယ်တိုင်ချနေတာပါ")
    return None

async def signal_edit_or_send_result(bot, chat_id: int, message_id: Optional[int], text: str, parse_mode: Optional[str] = None, reply_markup=None) -> Optional[int]:
    if message_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup
            )
            return message_id
        except Exception as e:
            logger.error(f"edit failed(chat={chat_id} mid={message_id}): {e}")
    try:
        msg = await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=parse_mode,
            reply_markup=reply_markup
        )
        return msg.message_id
    except Exception as e:
        logger.error(f"send result failed(chat={chat_id}): {e}")
        return None

# ================= BET ALLOWANCE TRACKING HELPER =================
async def auto_deduct_bet_allowance(bot, user_id: int, amount: int) -> None:
    settings = auto_user_settings.get(user_id)
    if not settings or not settings.get("bet_allowance_enabled", False):
        return

    prev_rem = int(settings.get("bet_allowance_remaining", 0))
    new_rem = max(0, prev_rem - int(amount))
    settings["bet_allowance_remaining"] = new_rem

    if new_rem == 0 and not settings.get("bet_allowance_zero_notified", False):
        settings["bet_allowance_zero_notified"] = True
        auto_save_user_settings()
        init_amt = int(settings.get("bet_allowance_initial", 0))
        notice = (
            f"⚠️ <b>ထိုးကြေးသတ်မှတ်ချက် 0 ဖြစ်သွားပါပြီ!</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💳 သတ်မှတ်ထိုးကြေး : <b>{init_amt:,} Ks</b>\n"
            f"📉 လက်ကျန်ထိုးကြေး   : <b>0 Ks</b>\n"
            f"ℹ️ Bot ကို ရပ်တန့်မည်မဟုတ်ဘဲ ဆက်လက်ထိုးပေးနေပါမည်။\n"
            f"━━━━━━━━━━━━━━━━━━━━"
        )
        try:
            await bot.send_message(chat_id=user_id, text=notice, parse_mode=ParseMode.HTML)
        except Exception as e:
            logger.error(f"Failed to send bet allowance 0 notification to {user_id}: {e}")
    else:
        auto_save_user_settings()

# ================= LIVE CONTINUOUS RESULT COLLECTORS =================
def record_wingo_settled_result(issue_num: str, num: int) -> None:
    global WINGO_LIVE_RESULTS
    issue_str = str(issue_num).strip()
    if not issue_str:
        return
    digit = int(num) % 10
    if not any(p == issue_str for p, _ in WINGO_LIVE_RESULTS):
        WINGO_LIVE_RESULTS.append((issue_str, digit))
        if len(WINGO_LIVE_RESULTS) > 5000:
            WINGO_LIVE_RESULTS = WINGO_LIVE_RESULTS[-5000:]
        if len(WINGO_LIVE_RESULTS) % 5 == 0:
            save_market_history()

def record_trx_settled_result(issue_num: str, num: int) -> None:
    global TRX_LIVE_RESULTS
    issue_str = str(issue_num).strip()
    if not issue_str:
        return
    digit = int(num) % 10
    if not any(p == issue_str for p, _ in TRX_LIVE_RESULTS):
        TRX_LIVE_RESULTS.append((issue_str, digit))
        if len(TRX_LIVE_RESULTS) > 5000:
            TRX_LIVE_RESULTS = TRX_LIVE_RESULTS[-5000:]
        if len(TRX_LIVE_RESULTS) % 5 == 0:
            save_market_history()

def fetch_all_digits_for_game(game_type: str, session: Optional[requests.Session] = None) -> List[int]:
    if game_type == "WINGO":
        sess = session or requests.Session()
        raw = signal_get_wingo_recent_list(sess, page_size=150)
        if not raw and session:
            res = auto_get_noaverage_emerd_list_request(session, page_size=150)
            if isinstance(res, dict) and res.get("code") == 0:
                raw = (res.get("data") or {}).get("list") or []
        if raw:
            ordered = list(reversed(raw[:150]))
            for item in ordered:
                iss = str(item.get("issueNumber", ""))
                dig = int(item.get("number", 0)) % 10
                if iss:
                    record_wingo_settled_result(iss, dig)
        return [d for _, d in WINGO_LIVE_RESULTS]
    else:
        if session:
            auto_get_game_issue_request(session, "TRX")
            auto_get_trx_noaverage_emerd_list_request(session, page_size=150)
        elif signal_ensure_trx_session() and signal_global_trx_session:
            signal_get_trx_game_issue(signal_global_trx_session)
            auto_get_trx_noaverage_emerd_list_request(signal_global_trx_session, page_size=150)
        return [d for _, d in TRX_LIVE_RESULTS]

# ================= AI TRT PRO & LEADERBOARD ENGINE =================
def backtest_strategies_ranking(digits: List[int]) -> List[Tuple[str, str, float]]:
    if len(digits) < 15:
        return [
            ("AI_TRT", "AI TRT PRO", 78.5),
            ("TREND_FOLLOW", "Trend Follow", 71.0),
            ("BEATRIX", "Beatrix", 66.2),
            ("AI_PREDICTION", "AI Prediction", 61.5),
            ("ALTERNATE", "Alternate", 58.0),
        ]

    bs = ["B" if d >= 5 else "S" for d in digits]
    scores = {
        "AI_TRT": 0,
        "TREND_FOLLOW": 0,
        "ALTERNATE": 0,
        "AI_PREDICTION": 0,
        "BEATRIX": 0,
    }
    total = len(bs) - 10
    for i in range(10, len(bs)):
        actual = bs[i]
        prev = bs[i - 1]
        prev_digit = digits[i - 1]

        if prev == actual:
            scores["TREND_FOLLOW"] += 1
        if ("S" if prev == "B" else "B") == actual:
            scores["ALTERNATE"] += 1

        last3 = "".join(bs[i-3:i])
        if last3 == "BBB":
            p_ai = "S"
        elif last3 == "SSS":
            p_ai = "B"
        else:
            p_ai = "B" if bs[i-10:i].count("B") >= 5 else "S"
        if p_ai == actual:
            scores["AI_PREDICTION"] += 1

        if prev_digit == 7:
            p_bx = "B"
        else:
            p_bx = "B" if bs[i-10:i].count("B") >= 5 else "S"
        if p_bx == actual:
            scores["BEATRIX"] += 1

        seq = SIGNAL_STRATEGY_MAP.get(prev_digit, ["BIG"])
        p_dm = "B" if seq[0] == "BIG" else "S"
        if p_dm == actual or (last3 in ("BBB", "SSS") and p_ai == actual):
            scores["AI_TRT"] += 1

    name_map = {
        "AI_TRT": "AI TRT PRO",
        "TREND_FOLLOW": "Trend Follow",
        "ALTERNATE": "Alternate",
        "AI_PREDICTION": "AI Prediction",
        "BEATRIX": "Beatrix",
    }
    ranked = []
    for key, hits in scores.items():
        wr = round((hits / max(1, total)) * 100.0, 1)
        ranked.append((key, name_map[key], wr))

    ranked.sort(key=lambda x: x[2], reverse=True)
    return ranked

def backtest_best_strategy_all(digits: List[int]) -> Tuple[str, float]:
    ranked = backtest_strategies_ranking(digits)
    if not ranked:
        return "AI TRT PRO", 76.4
    return ranked[0][1], ranked[0][2]

def analyze_ai_trt_pro(
    digits: List[int],
    next_period: str = "",
    allow_smart_skip: bool = False
) -> Dict[str, Any]:
    if not digits:
        return {
            "pred": "B",
            "pred_label": "BIG",
            "confidence": 55,
            "should_skip": bool(allow_smart_skip),
            "trend_name": "Collecting Live Data",
            "trend_detail": "စျေးကွက်ဒေတာ စုဆောင်းနေပါသည်",
            "last_digit": "-",
            "overdue_digit": "-",
            "overdue_ago": 0,
            "last_transition_block": "Last(-) ➡ ရှေ့တွင်(-)🏆\n        အရင်က(-)📍\n        မကျသေးတာ(-)",
            "digit_follow_stats": "Collecting samples...",
            "sample_size": 0,
            "b_total": 0,
            "s_total": 0,
            "hot_digits": "-",
            "cold_digits": "-",
            "max_streak": 0,
            "best_strat": "AI TRT PRO (76.4%)",
            "reason": "Bot စတင် Run ထားသမျှ ရလဒ်များကို စုဆောင်းနေပါသည်။"
        }

    hist = list(digits)
    n = len(hist)
    bs_list = ["B" if d >= 5 else "S" for d in hist]
    last_digit = hist[-1]
    last_bs = bs_list[-1]

    score_b = 0.0
    score_s = 0.0
    reasons: List[str] = []
    detected_trends: List[str] = []

    # 1. Markov Digit-to-Digit Transition & Overdue Gap Analysis
    follow_b, follow_s = 0, 0
    total_after_last = 0
    sequential_followers: List[int] = []

    for i in range(len(hist) - 1):
        if hist[i] == last_digit:
            nxt_d = hist[i + 1]
            sequential_followers.append(nxt_d)
            total_after_last += 1
            if nxt_d >= 5:
                follow_b += 1
            else:
                follow_s += 1

    recent_to_old_followers = list(reversed(sequential_followers))
    most_recent_follow_str = f"({recent_to_old_followers[0]})" if recent_to_old_followers else "(-)"

    earlier_followers = recent_to_old_followers[1:5]
    if earlier_followers:
        prev_follows_str = ",".join(f"({d})" for d in earlier_followers)
    else:
        prev_follows_str = "(-)"

    last_seen_gap: Dict[int, int] = {}
    for d in range(10):
        gap = n
        for idx_rev in range(n - 1, -1, -1):
            if hist[idx_rev] == d:
                gap = (n - 1) - idx_rev
                break
        last_seen_gap[d] = gap

    sorted_due = sorted(last_seen_gap.items(), key=lambda x: x[1], reverse=True)
    overdue_digit, overdue_ago = sorted_due[0] if sorted_due else (0, 0)

    never_followed_digits = [d for d in range(10) if d not in sequential_followers]
    never_followed_digits.sort(key=lambda d: (-last_seen_gap[d], d))

    if never_followed_digits:
        if len(never_followed_digits) >= 4:
            overdue_str = (
                f"({never_followed_digits[0]})"
                f"({never_followed_digits[1]})"
                f"({never_followed_digits[2]}),"
                + ",".join(f"({d})" for d in never_followed_digits[3:5])
            )
        else:
            overdue_str = "".join(f"({d})" for d in never_followed_digits)
    else:
        overdue_top4 = [d for d, _ in sorted_due[:4]]
        overdue_str = f"({overdue_top4[0]})({overdue_top4[1]})({overdue_top4[2]}),({overdue_top4[3]})"

    indent_spaces = " " * (len(f"Last({last_digit}) ➡ "))
    last_transition_block = (
        f"Last({last_digit}) ➡ ရှေ့တွင်{most_recent_follow_str}🏆\n"
        f"{indent_spaces}အရင်က{prev_follows_str}📍\n"
        f"{indent_spaces}မကျသေးတာ{overdue_str}"
    )

    if total_after_last > 0:
        b_pct = round(follow_b * 100 / total_after_last)
        s_pct = 100 - b_pct
        digit_follow_stats = f"After [{last_digit}] ➔ BIG {b_pct}% | SMALL {s_pct}%"
    else:
        digit_follow_stats = f"After [{last_digit}] ➔ First occurrence"

    due_b_boost = 0.0
    due_s_boost = 0.0
    for d, gap in sorted_due[:2]:
        if gap >= 12:
            if d >= 5:
                due_b_boost += 6.0
            else:
                due_s_boost += 6.0

    score_b += due_b_boost
    score_s += due_s_boost

    if total_after_last >= 2 and follow_b != follow_s:
        weight_f = 32.0 * (abs(follow_b - follow_s) / total_after_last) + 10.0
        if follow_b > follow_s:
            score_b += weight_f
            b_p = round(follow_b * 100 / total_after_last)
            reasons.append(f"Last({last_digit}) ပြီးတိုင်း BIG {b_p}% ကျထားပါသည်")
        else:
            score_s += weight_f
            s_p = round(follow_s * 100 / total_after_last)
            reasons.append(f"Last({last_digit}) ပြီးတိုင်း SMALL {s_p}% ကျထားပါသည်")

    # 2. Streak & Dragon Structure Analysis
    streak = 1
    for i in range(len(bs_list) - 2, -1, -1):
        if bs_list[i] == last_bs:
            streak += 1
        else:
            break

    max_streak = 1
    cur_s = 1
    for i in range(1, len(bs_list)):
        if bs_list[i] == bs_list[i - 1]:
            cur_s += 1
            if cur_s > max_streak:
                max_streak = cur_s
        else:
            cur_s = 1

    if streak >= 4:
        if streak <= max(6, max_streak):
            w = 34.0 + min(streak * 2.5, 14.0)
            if last_bs == "B":
                score_b += w
            else:
                score_s += w
            detected_trends.append(f"🐉 Dragon Trend ({streak}x {'BIG' if last_bs=='B' else 'SMALL'})")
            reasons.insert(0, f"Dragon Trend {streak} ပွဲဆက်တိုက် တန်းဆင်းနေပါသည်")
        else:
            if last_bs == "B":
                score_s += 32.0
            else:
                score_b += 32.0
            detected_trends.append(f"💥 Dragon Reversal ({streak}x Max)")
            reasons.insert(0, f"အမြင့်ဆုံး Dragon ({streak}x) ပြည့်၍ ပြန်လှည့်နိုင်ပါသည်")

    # 3. Market Formation Detection
    last6 = bs_list[-6:]
    alternations = sum(1 for i in range(1, len(last6)) if last6[i] != last6[i - 1])
    if len(last6) >= 5 and alternations >= 4:
        opp = "S" if last_bs == "B" else "B"
        if opp == "B":
            score_b += 30.0
        else:
            score_s += 30.0
        detected_trends.append("⚡ Zig-Zag (Ping-Pong)")
        reasons.insert(0, "တစ်လှည့်စီ ပြောင်းနေသော Zig-Zag Trend ဖြစ်ပါသည်")
    elif len(bs_list) >= 4 and bs_list[-4:] in (["B", "B", "S", "S"], ["S", "S", "B", "B"]):
        opp = "S" if last_bs == "B" else "B"
        if opp == "B":
            score_b += 24.0
        else:
            score_s += 24.0
        detected_trends.append("🔁 Double-Pair (2-2 Wave)")
        reasons.insert(0, "၂ လုံးတွဲ (BB-SS) Trend လှိုင်း လာနေပါသည်")

    # 4. Multi-Depth Sequence Pattern Matching
    for plen, weight in [(5, 38.0), (4, 32.0), (3, 22.0)]:
        if len(bs_list) > plen + 2:
            target_seq = bs_list[-plen:]
            fb, fs = 0, 0
            for i in range(len(bs_list) - plen):
                if bs_list[i:i + plen] == target_seq:
                    nxt = bs_list[i + plen]
                    if nxt == "B":
                        fb += 1
                    else:
                        fs += 1
            if (fb + fs) >= 2 and fb != fs:
                if fb > fs:
                    score_b += weight * (fb / (fb + fs))
                else:
                    score_s += weight * (fs / (fb + fs))
                seq_txt = "-".join(target_seq)
                detected_trends.append(f"🔍 {plen}-Step Pattern ({seq_txt})")
                break

    # 5. Short-Term Momentum & Mean Reversion
    b_total = bs_list.count("B")
    s_total = bs_list.count("S")
    recent15 = bs_list[-15:]
    b_15 = recent15.count("B")
    s_15 = recent15.count("S")

    if abs(b_15 - s_15) >= 4:
        if b_15 > s_15:
            score_b += 14.0
        else:
            score_s += 14.0
        detected_trends.append(f"🌊 Momentum (15H: B={b_15}/S={s_15})")

    if abs(b_total - s_total) >= 14:
        if b_total > s_total:
            score_s += 12.0
        else:
            score_b += 12.0

    if abs(score_b - score_s) < 1.0:
        if last_bs == "B":
            score_b += 2.0
        else:
            score_s += 2.0

    final_pred = "B" if score_b >= score_s else "S"
    total_pts = max(1.0, score_b + score_s)
    edge = abs(score_b - score_s) / total_pts
    confidence = int(min(94, max(53, round(53 + edge * 68))))

    freq = {d: hist.count(d) for d in range(10)}
    sorted_d = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    hot_digits = ", ".join(f"{d}({c}x)" for d, c in sorted_d[:3])
    cold_digits = ", ".join(f"{d}({c}x)" for d, c in sorted_d[-3:])

    best_s_name, best_s_wr = backtest_best_strategy_all(hist)

    should_skip = bool(allow_smart_skip and confidence < 60)
    pred_label = "BIG" if final_pred == "B" else "SMALL"

    primary_trend = detected_trends[0] if detected_trends else "📊 Balanced Market Flow"
    trend_detail = " | ".join(detected_trends[:2]) if detected_trends else "ပုံမှန် မျှခြေ Trend လှိုင်း"
    summary_reason = reasons[0] if reasons else f"စုစုပေါင်း {n} ပွဲ Trend ခွဲခြမ်းစိတ်ဖြာမှုအရ {pred_label} အားသာနေပါသည်။"

    return {
        "pred": final_pred,
        "pred_label": pred_label,
        "confidence": confidence,
        "should_skip": should_skip,
        "trend_name": primary_trend,
        "trend_detail": trend_detail,
        "last_digit": last_digit,
        "overdue_digit": overdue_digit,
        "overdue_ago": overdue_ago,
        "last_transition_block": last_transition_block,
        "digit_follow_stats": digit_follow_stats,
        "sample_size": n,
        "b_total": b_total,
        "s_total": s_total,
        "hot_digits": hot_digits,
        "cold_digits": cold_digits,
        "max_streak": max_streak,
        "best_strat": f"{best_s_name} ({best_s_wr}%)",
        "reason": summary_reason,
    }

# ================= SIGNAL MODE STRATEGIES =================
SIGNAL_STRATEGY_MAP = {
    0: ["SMALL", "BIG", "SMALL", "SMALL", "BIG"],
    1: ["SMALL", "SMALL", "BIG", "SMALL", "SMALL"],
    2: ["BIG", "SMALL", "SMALL", "BIG", "BIG"],
    3: ["SMALL", "SMALL", "SMALL", "BIG", "BIG"],
    4: ["BIG", "BIG", "SMALL", "BIG", "SMALL"],
    5: ["BIG", "SMALL"],
    6: ["BIG", "SMALL", "BIG", "BIG", "SMALL"],
    7: ["SMALL", "BIG", "BIG", "SMALL", "SMALL"],
    8: ["BIG", "SMALL", "BIG", "SMALL", "BIG"],
    9: ["SMALL", "SMALL", "BIG", "BIG", "SMALL"],
}

SIGNAL_STRATEGY_NAMES = {
    "AI_TRT": "AI TRT PRO",
    "NIKO": "Niko",
    "TREND_FOLLOW": "Trend Follow",
    "ALTERNATE": "Alternate",
    "AI_PREDICTION": "AI Prediction",
    "LYZO": "Lyzo",
    "DREAM": "DREAM",
    "BABIO": "Babio",
    "LEO": "Leo",
    "ALINKAR": "Alinkar",
    "MAY_BARANI": "May Barani",
    "BEATRIX": "Beatrix",
    "BS_ORDER": "BS-Order",
    "CHANNEL_SIGNAL": "Channel Signal",
}

LEO_BIG_PATTERN = "BBSBBSBBSB"
LEO_SMALL_PATTERN = "SSBSSBSSBS"

DREAM_DEFAULT = {
    "0": "SBBSBSSBBS",
    "1": "BBSBSBSBBS",
    "2": "SBSBBSBSBB",
    "3": "BSBSBSSBSB",
    "4": "SBBSBSBBSS",
    "5": "BSSBSBBSBS",
    "6": "BSBSSBSBSB",
    "7": "SBSBSBSSBB",
    "8": "BSBBSBSBSB",
    "9": "SBSBBSSBSB",
}

def signal_majority(bs_list: List[str]) -> str:
    if not bs_list:
        return "B"
    b = bs_list.count("B")
    s = bs_list.count("S")
    if b > s:
        return "B"
    if s > b:
        return "S"
    return bs_list[-1]

def signal_niko_pick(st: dict, game: str) -> str:
    last_digit = st.get("wingo_last_digit") if game == "wingo" else st.get("trx_last_digit")
    if last_digit is None:
        last_digit = 5
    seq = SIGNAL_STRATEGY_MAP.get(int(last_digit), ["BIG", "SMALL"])
    idx_key = "niko_idx_wingo" if game == "wingo" else "niko_idx_trx"
    idx = int(st.get(idx_key, 0)) % len(seq)
    choice = seq[idx]
    st[idx_key] = (idx + 1) % len(seq)
    return "B" if choice == "BIG" else "S"

def signal_strategy_predict_detail(st: dict, game: str, period_for_ref: str) -> Dict[str, Any]:
    strategy = st.get("strategy", "NIKO")
    hist = st["wingo_bs_history"] if game == "wingo" else st["trx_bs_history"]
    last_digit = st.get("wingo_last_digit") if game == "wingo" else st.get("trx_last_digit")

    if strategy == "AI_TRT":
        all_digits = fetch_all_digits_for_game("WINGO" if game == "wingo" else "TRX")
        if not all_digits:
            all_digits = [7 if x == "B" else 2 for x in hist]
        allow_skip = bool(st.get("ai_trt_smart_skip", False))
        res = analyze_ai_trt_pro(all_digits, next_period=period_for_ref, allow_smart_skip=allow_skip)
        return {
            "pred": res["pred"],
            "should_skip": res["should_skip"],
            "skip_reason": f"Winrate {res['confidence']}% < 60%"
        }

    pred = "B"
    if strategy == "NIKO":
        pred = signal_niko_pick(st, game)
    elif strategy == "TREND_FOLLOW":
        pred = "B" if not hist else hist[-1]
    elif strategy == "ALTERNATE":
        pred = "B" if not hist else ("S" if hist[-1] == "B" else "B")
    elif strategy == "AI_PREDICTION":
        if len(hist) >= 3:
            last3 = "".join(hist[-3:])
            if last3 == "BBB":
                pred = "S"
            elif last3 == "SSS":
                pred = "B"
            else:
                pred = signal_majority(hist[-10:])
        else:
            pred = signal_majority(hist[-10:])
    elif strategy == "LYZO":
        pred = signal_majority(hist[-10:])
    elif strategy == "DREAM":
        if last_digit is None:
            pred = "B"
        else:
            pat = DREAM_DEFAULT.get(str(last_digit), "BSBSBSBSBS")
            idx = st.get("dream_index", 0) % len(pat)
            ch = pat[idx]
            st["dream_index"] = (idx + 1) % len(pat)
            pred = "B" if ch == "B" else "S"
    elif strategy == "BABIO":
        last10 = hist[-10:]
        if len(last10) >= 8:
            pred = last10[7]
        elif len(last10) >= 5:
            pred = last10[4]
        else:
            pred = last10[-1] if last10 else "B"
    elif strategy == "LEO":
        last = st.get("leo_last_result")
        if last is None:
            pred = "B"
        else:
            pat = LEO_BIG_PATTERN if last == "B" else LEO_SMALL_PATTERN
            idx = st.get("leo_index", 0) % len(pat)
            ch = pat[idx]
            st["leo_index"] = (idx + 1) % len(pat)
            pred = "B" if ch == "B" else "S"
    elif strategy == "ALINKAR":
        if not hist:
            pred = "B"
        else:
            last5 = hist[-5:]
            last = last5[-1]
            c = 1
            for i in range(len(last5) - 2, -1, -1):
                if last5[i] == last:
                    c += 1
                else:
                    break
            if c == 1:
                pred = "S" if last == "B" else "B"
            elif c == 2:
                pred = last
            elif c == 3:
                pred = "S" if last == "B" else "B"
            else:
                pred = last
    elif strategy == "MAY_BARANI":
        if not hist:
            pred = "B"
        elif len(hist) < 5:
            pred = hist[-1]
        else:
            last5 = hist[-5:]
            num_last5 = [7 if x == "B" else 2 for x in last5]
            sum_last5 = sum(num_last5)
            rest = hist[:-5]
            sum_rest = sum([7 if x == "B" else 2 for x in rest]) if rest else 0
            v = abs(sum_last5 - sum_rest)
            if v >= 10:
                v = v % 10
                pred = "S" if v >= 5 else "B"
            else:
                pred = "B" if v >= 5 else "S"
    elif strategy == "BEATRIX":
        if last_digit == 7:
            st["beatrix_last_period7"] = period_for_ref
            pred = "B"
        else:
            p7 = st.get("beatrix_last_period7")
            if not p7:
                pred = signal_majority(hist[-10:])
            else:
                lastp_digit = int(str(p7)[-1])
                pred = "S" if lastp_digit in [0, 1, 2, 3, 7] else "B"

    return {"pred": pred, "should_skip": False, "skip_reason": ""}

def signal_build_strategy_keyboard(current: str) -> InlineKeyboardMarkup:
    sig_strats = [
        ("AI_TRT", "🧠 AI TRT PRO"),
        ("NIKO", "🎯 Niko"),
        ("TREND_FOLLOW", "📈 Trend Follow"),
        ("ALTERNATE", "🔄 Alternate"),
        ("AI_PREDICTION", "🤖 AI Prediction"),
        ("LYZO", "🔮 Lyzo"),
        ("DREAM", "💭 DREAM"),
        ("BABIO", "🌙 Babio"),
        ("LEO", "🦁 Leo"),
        ("ALINKAR", "🚬 Alinkar"),
        ("MAY_BARANI", "🐰 May Barani"),
        ("BEATRIX", "👑 Beatrix"),
    ]
    rows = []
    for i in range(0, len(sig_strats), 2):
        row = []
        for key, label in sig_strats[i:i+2]:
            row.append(InlineKeyboardButton(("✅ " if key == current else "") + label, callback_data=f"strategy:{key}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="strategy:BACK")])
    return InlineKeyboardMarkup(rows)

# ================= SIGNAL MODE AUTO SWITCH UI & LOGIC =================
def signal_build_autoswitch_keyboard(st: dict) -> InlineKeyboardMarkup:
    enabled = bool(st.get("auto_switch_enabled", False))
    loss_limit = int(st.get("auto_switch_loss_limit", 2))
    seq = st.get("auto_switch_strategies") or []

    rows = [
        [InlineKeyboardButton(
            f"🔄 Auto Switch: {'🟢 ON' if enabled else '🔴 OFF'}",
            callback_data="sig_asw:toggle"
        )],
        [InlineKeyboardButton(
            f"💥 Loss Trigger: {loss_limit} Losses",
            callback_data="sig_asw:loss_menu"
        )],
        [InlineKeyboardButton(
            f"📋 Select Strategies ({len(seq)} selected)",
            callback_data="sig_asw:strat_menu"
        )],
    ]
    if seq:
        rows.append([InlineKeyboardButton("🗑 Clear Selected Strategies", callback_data="sig_asw:clear")])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="sig_asw:close")])
    return InlineKeyboardMarkup(rows)

def signal_format_autoswitch_text(st: dict) -> str:
    enabled = "🟢 ON" if st.get("auto_switch_enabled") else "🔴 OFF"
    loss_limit = int(st.get("auto_switch_loss_limit", 2))
    seq = st.get("auto_switch_strategies") or []
    cur_strat = SIGNAL_STRATEGY_NAMES.get(st.get("strategy", "NIKO"), st.get("strategy", "NIKO"))
    cur_losses = int(st.get("auto_switch_loss_counter", 0))

    if seq:
        seq_str = " ➔ ".join(f"{i+1}.{SIGNAL_STRATEGY_NAMES.get(s, s)}" for i, s in enumerate(seq))
    else:
        seq_str = "(မရွေးရသေးပါ - Select Strategies ကိုနှိပ်ပါ)"

    return (
        "🔄 <b>SIGNAL AUTO STRATEGY SWITCH</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"⚙️ Status: <b>{enabled}</b>\n"
        f"💥 Loss Trigger: <b>{loss_limit}</b> ကြိမ်ရှုံးလျှင် ပြောင်းမည်\n"
        f"🧠 Current Strategy: <b>{cur_strat}</b> (Loss: {cur_losses}/{loss_limit})\n"
        f"📋 Switch Order ({len(seq)}):\n<code>{seq_str}</code>\n"
        "━━━━━━━━━━━━━━━━━━━"
    )

async def signal_check_and_apply_autoswitch(bot, chat_id: int, st: dict, is_win: bool, is_channel: bool = False, sid: str = None) -> Optional[str]:
    if not st.get("auto_switch_enabled"):
        return None
    seq = st.get("auto_switch_strategies") or []
    if not seq:
        return None

    loss_limit = max(1, int(st.get("auto_switch_loss_limit", 2)))
    if is_win:
        st["auto_switch_loss_counter"] = 0
        return None

    st["auto_switch_loss_counter"] = int(st.get("auto_switch_loss_counter", 0)) + 1
    if st["auto_switch_loss_counter"] >= loss_limit:
        st["auto_switch_loss_counter"] = 0
        cur_strat = st.get("strategy")
        if cur_strat in seq:
            next_idx = (seq.index(cur_strat) + 1) % len(seq)
        else:
            next_idx = int(st.get("auto_switch_index", 0)) % len(seq)
        new_strat = seq[next_idx]
        st["auto_switch_index"] = (next_idx + 1) % len(seq)
        st["strategy"] = new_strat

        if is_channel and sid:
            ch = signal_channels_dict()
            if sid in ch:
                ch[sid]["strategy"] = new_strat
                ch[sid]["auto_switch_index"] = st["auto_switch_index"]
                ch[sid]["auto_switch_loss_counter"] = 0
                ADMIN_SETTINGS["channels"] = ch
                signal_save_admin_settings(ADMIN_SETTINGS)

        new_name = SIGNAL_STRATEGY_NAMES.get(new_strat, new_strat)
        notice = f"🔄 <b>Auto Switch:</b> {loss_limit} ကြိမ်ရှုံး၍ Strategy <b>{new_name}</b> သို့ ပြောင်းလဲလိုက်ပါပြီ!"
        try:
            await bot.send_message(chat_id=chat_id, text=notice, parse_mode=ParseMode.HTML)
        except Exception as e:
            logger.error(f"Auto switch notice error: {e}")
        return new_strat
    return None

# ================= SIGNAL MODE CHANNEL SETTINGS =================
def signal_channels_dict() -> Dict[str, Dict[str, Any]]:
    ch = ADMIN_SETTINGS.get("channels")
    if not isinstance(ch, dict):
        ch = {}
    out: Dict[str, Dict[str, Any]] = {}
    for k, v in ch.items():
        try:
            sid = str(int(k))
        except Exception:
            continue
        if not isinstance(v, dict):
            v = {}
        out[sid] = {
            "trx_running": bool(v.get("trx_running", False)),
            "wingo_running": bool(v.get("wingo_running", False)),
            "manual_game_type": str(v.get("manual_game_type", "TRX") or "TRX"),
            "history_on_win": bool(v.get("history_on_win", False)),
            "sticker_on": bool(v.get("sticker_on", True)),
            "win_sticker_id": v.get("win_sticker_id"),
            "lose_sticker_id": v.get("lose_sticker_id"),
            "title": str(v.get("title", "") or ""),
            "username": str(v.get("username", "") or ""),
            "strategy": str(v.get("strategy", "NIKO") or "NIKO"),
            "ai_trt_smart_skip": bool(v.get("ai_trt_smart_skip", False)),
            "auto_switch_enabled": bool(v.get("auto_switch_enabled", False)),
            "auto_switch_loss_limit": int(v.get("auto_switch_loss_limit", 2)),
            "auto_switch_strategies": list(v.get("auto_switch_strategies", [])),
            "auto_switch_index": int(v.get("auto_switch_index", 0)),
            "auto_switch_loss_counter": int(v.get("auto_switch_loss_counter", 0)),
        }
    ADMIN_SETTINGS["channels"] = out
    signal_save_admin_settings(ADMIN_SETTINGS)
    return out

def signal_add_channel_multi(channel_id: int) -> None:
    ch = signal_channels_dict()
    sid = str(int(channel_id))
    if sid not in ch:
        ch[sid] = {
            "trx_running": False,
            "wingo_running": False,
            "manual_game_type": "TRX",
            "history_on_win": False,
            "sticker_on": True,
            "win_sticker_id": None,
            "lose_sticker_id": None,
            "title": "",
            "username": "",
            "strategy": "NIKO",
            "ai_trt_smart_skip": False,
            "auto_switch_enabled": False,
            "auto_switch_loss_limit": 2,
            "auto_switch_strategies": [],
            "auto_switch_index": 0,
            "auto_switch_loss_counter": 0,
        }
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)

def signal_remove_channel_multi(channel_id: int) -> None:
    ch = signal_channels_dict()
    sid = str(int(channel_id))
    ch.pop(sid, None)
    ADMIN_SETTINGS["channels"] = ch
    signal_save_admin_settings(ADMIN_SETTINGS)
    CHANNEL_STATE.pop(sid, None)

async def signal_refresh_channel_info(bot, channel_id: int) -> None:
    sid = str(int(channel_id))
    ch = signal_channels_dict()
    if sid not in ch:
        return
    try:
        chat = await bot.get_chat(channel_id)
        ch[sid]["title"] = (chat.title or "").strip()
        ch[sid]["username"] = (chat.username or "").strip()
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
    except Exception:
        pass

def signal_fresh_state() -> Dict[str, Any]:
    return {
        "strategy": "NIKO",
        "ai_trt_smart_skip": False,
        "dream_index": 0,
        "leo_index": 0,
        "leo_last_result": None,
        "beatrix_last_period7": None,
        "niko_idx_wingo": 0,
        "niko_idx_trx": 0,
        "wingo_bs_history": [],
        "trx_bs_history": [],
        "wingo_last_digit": None,
        "trx_last_digit": None,
        "wingo_last_seen_period": None,
        "wingo_last_signal": None,
        "wingo_last_signal_period": None,
        "wingo_last_msg_id": None,
        "wingo_history_20": [],
        "wingo_win": 0,
        "wingo_lose": 0,
        "wingo_step": 1,
        "trx_last_predraw_seen": None,
        "trx_last_signal": None,
        "trx_last_signal_period": None,
        "trx_last_msg_id": None,
        "trx_history_20": [],
        "trx_win": 0,
        "trx_lose": 0,
        "trx_step": 1,
        "manual_ch_step": 1,
        "manual_ch_pending": None,
        "auto_switch_enabled": False,
        "auto_switch_loss_limit": 2,
        "auto_switch_strategies": [],
        "auto_switch_index": 0,
        "auto_switch_loss_counter": 0,
    }

def signal_get_channel_state_multi(channel_id: int) -> Dict[str, Any]:
    sid = str(int(channel_id))
    cfg = signal_channels_dict().get(sid, {})
    if sid not in CHANNEL_STATE:
        CHANNEL_STATE[sid] = signal_fresh_state()
    CHANNEL_STATE[sid]["strategy"] = str(cfg.get("strategy", "NIKO") or "NIKO")
    CHANNEL_STATE[sid]["ai_trt_smart_skip"] = bool(cfg.get("ai_trt_smart_skip", False))
    CHANNEL_STATE[sid]["auto_switch_enabled"] = bool(cfg.get("auto_switch_enabled", False))
    CHANNEL_STATE[sid]["auto_switch_loss_limit"] = int(cfg.get("auto_switch_loss_limit", 2))
    CHANNEL_STATE[sid]["auto_switch_strategies"] = list(cfg.get("auto_switch_strategies", []))
    return CHANNEL_STATE[sid]

def signal_build_channel_detail_kb(sid: str) -> InlineKeyboardMarkup:
    ch = signal_channels_dict()
    cfg = ch.get(sid, {})
    strat = SIGNAL_STRATEGY_NAMES.get(cfg.get("strategy", "NIKO"), cfg.get("strategy", "NIKO"))
    asw_on = cfg.get("auto_switch_enabled", False)
    asw_cnt = len(cfg.get("auto_switch_strategies") or [])
    asw_loss = cfg.get("auto_switch_loss_limit", 2)
    asw_lbl = f"🔄 Auto Switch: ON ({asw_loss}L/{asw_cnt}S)" if asw_on else "🔄 Auto Switch: OFF"
    w_stk = "✅" if cfg.get("win_sticker_id") else "❌"
    l_stk = "✅" if cfg.get("lose_sticker_id") else "❌"
    skip_lbl = "🟢 ON" if cfg.get("ai_trt_smart_skip") else "🔴 OFF"

    rows = [
        [InlineKeyboardButton(f"🎯 Wingo: {'RUN' if cfg.get('wingo_running') else 'STOP'}",
                              callback_data=f"mch:toggle:wingo:{sid}"),
         InlineKeyboardButton(f"⚡ TRX: {'RUN' if cfg.get('trx_running') else 'STOP'}",
                              callback_data=f"mch:toggle:trx:{sid}")],
        [InlineKeyboardButton("✍️ Manual Signal Mode (ကိုယ်တိုင်ချမည်)", callback_data=f"mch:manual_mode:{sid}")],
        [InlineKeyboardButton(f"📜 History on WIN: {'ON' if cfg.get('history_on_win') else 'OFF'}",
                              callback_data=f"mch:hist:{sid}"),
         InlineKeyboardButton(f"🧩 Sticker: {'ON' if cfg.get('sticker_on', True) else 'OFF'}",
                              callback_data=f"mch:stk:{sid}")],
        [InlineKeyboardButton(f"🏆 Set WIN Stk ({w_stk})", callback_data=f"mch:set_stk:win:{sid}"),
         InlineKeyboardButton(f"💀 Set LOSE Stk ({l_stk})", callback_data=f"mch:set_stk:lose:{sid}")],
        [InlineKeyboardButton("🧹 Clear Channel Stickers", callback_data=f"mch:clr_stk:{sid}")],
        [InlineKeyboardButton(f"🧠 Strategy: {strat}", callback_data=f"mch:strategy:{sid}")],
        [InlineKeyboardButton(f"🛡 AI TRT Skip (<60%): {skip_lbl}", callback_data=f"mch:aitrt_skip:{sid}")],
        [InlineKeyboardButton(asw_lbl, callback_data=f"mch:asw:{sid}")],
        [InlineKeyboardButton("🗑 Remove Channel", callback_data=f"mch:rm:{sid}")],
        [InlineKeyboardButton("⬅ Back", callback_data="mch:list")],
    ]
    return InlineKeyboardMarkup(rows)

def signal_make_channel_manual_keyboard(sid: str) -> ReplyKeyboardMarkup:
    cfg = signal_channels_dict().get(sid, {})
    g_type = cfg.get("manual_game_type", "TRX")
    st = signal_get_channel_state_multi(int(sid))
    step_now = st.get("manual_ch_step", 1)
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("🔵 BIG"), KeyboardButton("🔴 SMALL")],
            [KeyboardButton(f"🎮 Game: {g_type}"), KeyboardButton(f"🔄 Reset Step ({step_now}×)")],
            [KeyboardButton("⬅ Back")],
        ],
        resize_keyboard=True,
    )

def signal_build_channel_asw_kb(sid: str) -> InlineKeyboardMarkup:
    ch = signal_channels_dict()
    cfg = ch.get(sid, {})
    enabled = bool(cfg.get("auto_switch_enabled", False))
    loss_limit = int(cfg.get("auto_switch_loss_limit", 2))
    seq = cfg.get("auto_switch_strategies") or []
    rows = [
        [InlineKeyboardButton(
            f"🔄 Auto Switch: {'🟢 ON' if enabled else '🔴 OFF'}",
            callback_data=f"mch:asw_toggle:{sid}"
        )],
        [InlineKeyboardButton(
            f"💥 Loss Trigger: {loss_limit} Losses",
            callback_data=f"mch:asw_loss_menu:{sid}"
        )],
        [InlineKeyboardButton(
            f"📋 Select Strategies ({len(seq)} selected)",
            callback_data=f"mch:asw_strat_menu:{sid}"
        )],
    ]
    if seq:
        rows.append([InlineKeyboardButton("🗑 Clear Selected Strategies", callback_data=f"mch:asw_clear:{sid}")])
    rows.append([InlineKeyboardButton("⬅ Back to Channel", callback_data=f"mch:open:{sid}")])
    return InlineKeyboardMarkup(rows)

async def signal_build_channels_list_message_and_kb(bot) -> Tuple[str, InlineKeyboardMarkup]:
    ch = signal_channels_dict()
    for sid in list(ch.keys()):
        try:
            await signal_refresh_channel_info(bot, int(sid))
        except Exception:
            pass
    ch = signal_channels_dict()

    lines: List[str] = ["📄 <b>Channels list</b> 👇", ""]
    rows: List[List[InlineKeyboardButton]] = []

    if not ch:
        lines.append("(no channels yet)")
        rows.append([InlineKeyboardButton("⬅ Back", callback_data="mch:back")])
        return "\n".join(lines), InlineKeyboardMarkup(rows)

    for sid, cfg in ch.items():
        title = (cfg.get("title") or "Unknown").strip()
        username = (cfg.get("username") or "").strip()
        w = "RUN" if cfg.get("wingo_running") else "STOP"
        t = "RUN" if cfg.get("trx_running") else "STOP"
        strat = SIGNAL_STRATEGY_NAMES.get(cfg.get("strategy", "NIKO"), cfg.get("strategy", "NIKO"))
        asw_status = f"ON ({cfg.get('auto_switch_loss_limit', 2)}L)" if cfg.get("auto_switch_enabled") else "OFF"

        title_click = signal_channel_link(username, title) if username else signal_safe_html(title)
        uname_click = signal_username_link(username, f"@{username}") if username else "(no username)"

        lines.append("────────────")
        lines.append(f"📣 {title_click}")
        lines.append(f"👤 {uname_click}")
        lines.append(f"🆔 ID: {signal_code_id(sid)}")
        lines.append(f"⚙️ (W:{w} / T:{t})")
        lines.append(f"🧠 Strategy: {signal_safe_html(strat)} | 🔄 Switch: {asw_status}")
        lines.append("")

        btn_text = title if title else sid
        if len(btn_text) > 40:
            btn_text = btn_text[:37] + "..."
        rows.append([InlineKeyboardButton(btn_text, callback_data=f"mch:open:{sid}")])

    rows.append([InlineKeyboardButton("⬅ Back", callback_data="mch:back")])
    return "\n".join(lines), InlineKeyboardMarkup(rows)

# ================= SIGNAL MODE API =================
def signal_sign_md5_original(data: dict) -> str:
    d = dict(data)
    d.pop("signature", None)
    d.pop("timestamp", None)
    s = json.dumps(dict(sorted(d.items())), separators=(",", ":"))
    return hashlib.md5(s.encode()).hexdigest().upper()

def signal_sign_md5(data: dict) -> str:
    d = {k: v for k, v in data.items() if k not in ("signature", "timestamp")}
    s = json.dumps(dict(sorted(d.items())), separators=(",", ":"))
    return hashlib.md5(s.encode()).hexdigest().upper()

def signal_get_wingo_recent_list(session: requests.Session, page_size: int = 20) -> List[dict]:
    body = {
        "pageSize": page_size,
        "pageNo": 1,
        "typeId": 1,
        "language": 7,
        "random": uuid.uuid4().hex
    }
    body["signature"] = signal_sign_md5_original(body)
    body["timestamp"] = int(time.time())
    try:
        r = session.post(
            BASE_URL + "GetNoaverageEmerdList",
            headers=DEFAULT_HEADERS,
            json=body,
            timeout=12,
            verify=not IGNORE_SSL,
        )
        j = r.json()
        lst = (((j.get("data") or {}).get("list")) or [])
        if lst:
            for item in reversed(lst[:150]):
                iss = str(item.get("issueNumber", ""))
                dig = int(item.get("number", 0)) % 10
                if iss:
                    record_wingo_settled_result(iss, dig)
        return lst
    except Exception as e:
        logger.error(f"Error getting wingo list: {e}")
        return []

def signal_get_latest_wingo_result(session: requests.Session) -> Optional[dict]:
    lst = signal_get_wingo_recent_list(session, page_size=150)
    return lst[0] if lst else None

def signal_wingo_big_small(num: int) -> str:
    return "BIG" if int(num) >= 5 else "SMALL"

# ================= SIGNAL MODE TRX =================
signal_global_trx_session: Optional[requests.Session] = None

def signal_login_request(phone: str, password: str) -> Tuple[bool, Optional[requests.Session]]:
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    body = {
        "phonetype": -1,
        "language": 0,
        "logintype": "mobile",
        "random": uuid.uuid4().hex,
        "username": "95" + str(phone).strip(),
        "pwd": str(password).strip(),
    }
    body["signature"] = signal_sign_md5_original(body)
    body["timestamp"] = int(time.time())
    try:
        r = session.post(BASE_URL + "Login", json=body, timeout=12, verify=not IGNORE_SSL)
        j = r.json()
        if j.get("code") == 0:
            th = j["data"].get("tokenHeader", "Bearer ")
            tk = j["data"].get("token", "")
            session.headers.update({"Authorization": f"{th}{tk}"})
            return True, session
        logger.error(f"TRX login failed: {j}")
        return False, None
    except Exception as e:
        logger.error(f"TRX login error: {e}")
        return False, None

def signal_ensure_trx_session() -> bool:
    global signal_global_trx_session
    if signal_global_trx_session is not None:
        return True
    ok, sess = signal_login_request(TRX_PHONE, TRX_PASSWORD)
    if ok:
        signal_global_trx_session = sess
        logger.info("✅ TRX auto-login success")
        return True
    signal_global_trx_session = None
    return False

def signal_get_trx_game_issue(session: requests.Session) -> Optional[dict]:
    body = {"typeId": 13, "language": 7, "random": uuid.uuid4().hex}
    body["signature"] = signal_sign_md5(body)
    body["timestamp"] = int(time.time())
    try:
        r = session.post(BASE_URL + "GetTRXGameIssue", headers=DEFAULT_HEADERS, json=body, timeout=12, verify=not IGNORE_SSL)
        j = r.json()
        if j.get("code") != 0:
            logger.error(f"TRX API error: {j}")
            return None
        data = j.get("data")
        if data and data.get("settled"):
            s_issue = str(data["settled"].get("issueNumber", ""))
            s_num = int(data["settled"].get("number", 0)) % 10
            if s_issue:
                record_trx_settled_result(s_issue, s_num)
        return data
    except Exception as e:
        logger.error(f"Error getting TRX game issue: {e}")
        return None

def signal_trx_big_small_from_settled_number(num: int) -> str:
    return "BIG" if int(num) % 10 >= 5 else "SMALL"

def get_live_next_period(game_type: str) -> str:
    if game_type == "WINGO":
        latest = signal_get_latest_wingo_result(requests.Session())
        if latest and latest.get("issueNumber"):
            return str(int(latest["issueNumber"]) + 1)
        if WINGO_LIVE_RESULTS:
            return str(int(WINGO_LIVE_RESULTS[-1][0]) + 1)
    else:
        if signal_ensure_trx_session() and signal_global_trx_session:
            data = signal_get_trx_game_issue(signal_global_trx_session)
            if data and data.get("predraw"):
                return str(data["predraw"]["issueNumber"])
        if TRX_LIVE_RESULTS:
            return str(int(TRX_LIVE_RESULTS[-1][0]) + 1)
    return "Unknown"

# ================= SIGNAL MODE HISTORY / STATUS =================
def signal_build_history_text(items, win, lose, header):
    last = items[-20:]
    wr = signal_winrate_text(win, lose)
    lines = [header, ""]
    for i, (p, out) in enumerate(last, start=1):
        lines.append(f"{i}. ({p}) = {out}")
    lines.append("")
    lines.append(f"WIN = {win} | LOSE = {lose}")
    lines.append(f"WINRATE = {wr}")
    lines.append("")
    lines.append("ROUND 20")
    return "\n".join(lines)

def auto_build_bet_history_text(user_id: int, is_manual: bool = False) -> str:
    items = (auto_user_manual_bet_history.get(user_id) if is_manual else auto_user_bet_history.get(user_id)) or []
    last = items[-20:]
    win_cnt = sum(1 for x in items if x.get("outcome") == WIN)
    lose_cnt = sum(1 for x in items if x.get("outcome") == LOSE)
    wr = signal_winrate_text(win_cnt, lose_cnt)

    title = "📋 MANUAL BET HISTORY (LAST 20)" if is_manual else "📋 AUTO BET HISTORY (LAST 20)"
    lines = [title, ""]
    if not last:
        lines.append("(No bets recorded yet)")
    else:
        for i, rec in enumerate(last, start=1):
            p = rec.get("period", "-")
            side_lbl = "BIG" if rec.get("side") == "B" else "SMALL"
            amt = rec.get("amount", 0)
            raw_out = rec.get("outcome")
            if raw_out == WIN:
                out_emoji = "✅"
            elif raw_out == LOSE:
                out_emoji = "⭕"
            else:
                out_emoji = "⏳"
            num = rec.get("number")
            num_str = f" ({num})" if num is not None else ""
            lines.append(f"{i}. ({p}) {side_lbl} {amt}ks →{num_str} {out_emoji}")
    lines.append("")
    lines.append(f"✅ = {win_cnt} | ⭕ = {lose_cnt}")
    lines.append(f"WINRATE = {wr}")
    return "\n".join(lines)

def signal_build_status_text(st):
    w_win, w_lose = st.get("wingo_win", 0), st.get("wingo_lose", 0)
    t_win, t_lose = st.get("trx_win", 0), st.get("trx_lose", 0)
    mode = st.get("mode") or "None"
    strat = SIGNAL_STRATEGY_NAMES.get(st.get("strategy", "NIKO"), st.get("strategy", "NIKO"))
    skip_txt = "ON (<60%)" if st.get("ai_trt_smart_skip") else "OFF"
    asw_on = "ON" if st.get("auto_switch_enabled") else "OFF"
    asw_loss = st.get("auto_switch_loss_limit", 2)
    asw_seq = [SIGNAL_STRATEGY_NAMES.get(s, s) for s in (st.get("auto_switch_strategies") or [])]
    lines = ["STATUS", ""]
    lines.append("WINGO")
    lines.append(f"WIN = {w_win} | LOSE = {w_lose}")
    lines.append(f"WINRATE = {signal_winrate_text(w_win, w_lose)}")
    lines.append("")
    lines.append("TRX")
    lines.append(f"WIN = {t_win} | LOSE = {t_lose}")
    lines.append(f"WINRATE = {signal_winrate_text(t_win, t_lose)}")
    lines.append("")
    lines.append(f"STRATEGY = {strat}")
    lines.append(f"AI TRT SKIP = {skip_txt}")
    lines.append(f"AUTO SWITCH = {asw_on} ({asw_loss}L)")
    if asw_seq:
        lines.append(f"SWITCH ORDER = {' -> '.join(asw_seq)}")
    lines.append(f"MODE = {mode}")
    return "\n".join(lines)

# ================= SIGNAL MODE USER STATE =================
def signal_get_state(uid: int) -> Dict[str, Any]:
    if uid not in signal_user_state:
        st = signal_fresh_state()
        st.update({
            "mode": None,
            "ui_menu": "main",
            "broadcast_mode": None,
            "broadcast_pending_photo": None,
            "channel_setup_mode": None,
            "manual_channel_target": None,
            "sticker_setup_mode": None,
            "sticker_target_channel": None,
        })
        signal_user_state[uid] = st
    return signal_user_state[uid]

def signal_touch_user_registry(update: Update) -> None:
    u = update.effective_user
    USER_REGISTRY[str(u.id)] = {"name": u.full_name, "username": u.username or ""}
    signal_save_user_registry(USER_REGISTRY)

def signal_reset_pending_for_game(st: Dict[str, Any], game: str) -> None:
    if game == "wingo":
        st["wingo_last_signal_period"] = None
        st["wingo_last_msg_id"] = None
        st["wingo_last_seen_period"] = None
        st["wingo_last_signal"] = None
        st["wingo_step"] = 1
    else:
        st["trx_last_signal_period"] = None
        st["trx_last_msg_id"] = None
        st["trx_last_predraw_seen"] = None
        st["trx_last_signal"] = None
        st["trx_step"] = 1

def signal_reset_all_modes(st: Dict[str, Any]) -> None:
    st["ui_menu"] = "main"
    st["broadcast_mode"] = None
    st["broadcast_pending_photo"] = None
    st["channel_setup_mode"] = None
    st["manual_channel_target"] = None
    st["sticker_setup_mode"] = None
    st["sticker_target_channel"] = None

# ================= SIGNAL MODE BROADCAST =================
def signal_broadcast_targets() -> List[int]:
    return sorted([uid for uid in ALLOWED_USERS if uid not in ADMINS])

async def signal_do_broadcast_text(bot, msg: str) -> Tuple[int, int]:
    ok, fail = 0, 0
    for uid in signal_broadcast_targets():
        try:
            await bot.send_message(chat_id=uid, text=msg)
            ok += 1
        except Exception:
            fail += 1
    return ok, fail

async def signal_do_broadcast_photo(bot, file_id: str, caption: Optional[str]) -> Tuple[int, int]:
    ok, fail = 0, 0
    for uid in signal_broadcast_targets():
        try:
            await bot.send_photo(chat_id=uid, photo=file_id, caption=caption or None)
            ok += 1
        except Exception:
            fail += 1
    return ok, fail

# ================= STICKER HELPERS (PER MODE & CHANNEL) =================
def signal_get_win_sticker(mode: str = "signal", channel_sid: Optional[str] = None) -> Optional[str]:
    if mode == "channel" and channel_sid:
        cfg = signal_channels_dict().get(str(channel_sid), {})
        return cfg.get("win_sticker_id") or ADMIN_SETTINGS.get("win_sticker_id")
    if mode == "auto":
        return ADMIN_SETTINGS.get("auto_win_sticker_id")
    return ADMIN_SETTINGS.get("win_sticker_id")

def signal_get_lose_sticker(mode: str = "signal", channel_sid: Optional[str] = None) -> Optional[str]:
    if mode == "channel" and channel_sid:
        cfg = signal_channels_dict().get(str(channel_sid), {})
        return cfg.get("lose_sticker_id") or ADMIN_SETTINGS.get("lose_sticker_id")
    if mode == "auto":
        return ADMIN_SETTINGS.get("auto_lose_sticker_id")
    return ADMIN_SETTINGS.get("lose_sticker_id")

async def signal_maybe_send_sticker(bot, chat_id: int, outcome: str, enable: bool = True, mode: str = "signal", channel_sid: Optional[str] = None):
    if not enable:
        return
    try:
        if outcome == WIN:
            stk = signal_get_win_sticker(mode=mode, channel_sid=channel_sid)
            if stk:
                await bot.send_sticker(chat_id=chat_id, sticker=stk)
        elif outcome == LOSE:
            stk = signal_get_lose_sticker(mode=mode, channel_sid=channel_sid)
            if stk:
                await bot.send_sticker(chat_id=chat_id, sticker=stk)
    except Exception:
        pass

# ================= SIGNAL MODE TICKS =================
async def signal_wingo_tick(context: ContextTypes.DEFAULT_TYPE, uid: int) -> None:
    st = signal_get_state(uid)
    if st["mode"] != "wingo":
        return
    latest = signal_get_latest_wingo_result(requests.Session())
    if not latest:
        return
    period = str(latest.get("issueNumber"))
    number_int = int(latest.get("number"))
    st["wingo_last_digit"] = number_int % 10
    if st["wingo_last_signal_period"] and period == st["wingo_last_signal_period"]:
        actual = signal_wingo_big_small(number_int)
        actual_bs = "B" if actual == "BIG" else "S"
        predicted = st.get("wingo_last_signal")
        is_win = (actual == predicted)
        outcome = WIN if is_win else LOSE
        st["wingo_bs_history"].append(actual_bs)
        st["wingo_bs_history"] = st["wingo_bs_history"][-500:]
        st["leo_last_result"] = st["wingo_bs_history"][-1]
        if is_win:
            st["wingo_win"] += 1
            st["wingo_step"] = 1
        else:
            st["wingo_lose"] += 1
            st["wingo_step"] += 1
        st["wingo_history_20"].append((period, outcome))
        if len(st["wingo_history_20"]) > 200:
            st["wingo_history_20"] = st["wingo_history_20"][-200:]
        await signal_edit_or_send_result(context.bot, uid, st.get("wingo_last_msg_id"),
                                         signal_format_result("WINGO", period, number_int, outcome))
        await signal_maybe_send_sticker(context.bot, uid, outcome, enable=True, mode="signal")
        await signal_check_and_apply_autoswitch(context.bot, uid, st, is_win=is_win, is_channel=False)
        st["wingo_last_signal_period"] = None
        st["wingo_last_msg_id"] = None
    if period != st.get("wingo_last_seen_period"):
        st["wingo_last_seen_period"] = period
        next_period = str(int(period) + 1)
        pred_info = signal_strategy_predict_detail(st, "wingo", next_period)
        bs = pred_info["pred"]
        prediction = "BIG" if bs == "B" else "SMALL"
        strategy_name = SIGNAL_STRATEGY_NAMES.get(st["strategy"], st["strategy"])
        if pred_info.get("should_skip"):
            await context.bot.send_message(
                chat_id=uid,
                text=signal_format_skip("WINGO", next_period, prediction, strategy_name, pred_info["skip_reason"])
            )
            return
        st["wingo_last_signal"] = prediction
        st["wingo_last_signal_period"] = next_period
        msg = await context.bot.send_message(chat_id=uid, text=signal_format_signal("WINGO", next_period, prediction, st["wingo_step"], strategy_name))
        st["wingo_last_msg_id"] = msg.message_id

async def signal_trx_tick(context: ContextTypes.DEFAULT_TYPE, uid: int) -> None:
    st = signal_get_state(uid)
    if st["mode"] != "trx":
        return
    if not signal_ensure_trx_session():
        return
    global signal_global_trx_session
    data = signal_get_trx_game_issue(signal_global_trx_session)
    if not data:
        signal_global_trx_session = None
        if not signal_ensure_trx_session():
            return
        data = signal_get_trx_game_issue(signal_global_trx_session)
        if not data:
            return
    predraw_issue = str(data["predraw"]["issueNumber"])
    settled_issue = str(data["settled"]["issueNumber"])
    settled_number = int(data["settled"]["number"])
    st["trx_last_digit"] = settled_number % 10

    if st.get("trx_last_signal_period") and settled_issue == st.get("trx_last_signal_period"):
        actual = signal_trx_big_small_from_settled_number(settled_number)
        actual_bs = "B" if actual == "BIG" else "S"
        predicted = st.get("trx_last_signal")
        is_win = (actual == predicted)
        outcome = WIN if is_win else LOSE

        st["trx_bs_history"].append(actual_bs)
        st["trx_bs_history"] = st["trx_bs_history"][-500:]
        st["leo_last_result"] = st["trx_bs_history"][-1]

        if is_win:
            st["trx_win"] += 1
            st["trx_step"] = 1
        else:
            st["trx_lose"] += 1
            st["trx_step"] += 1

        st["trx_history_20"].append((settled_issue, outcome))
        if len(st["trx_history_20"]) > 200:
            st["trx_history_20"] = st["trx_history_20"][-200:]

        await signal_edit_or_send_result(context.bot, uid, st.get("trx_last_msg_id"),
                                         signal_format_result("TRX", settled_issue, settled_number % 10, outcome))
        await signal_maybe_send_sticker(context.bot, uid, outcome, enable=True, mode="signal")
        await signal_check_and_apply_autoswitch(context.bot, uid, st, is_win=is_win, is_channel=False)

        st["trx_last_signal_period"] = None
        st["trx_last_msg_id"] = None

    if predraw_issue and predraw_issue != st.get("trx_last_predraw_seen"):
        st["trx_last_predraw_seen"] = predraw_issue

        pred_info = signal_strategy_predict_detail(st, "trx", predraw_issue)
        bs = pred_info["pred"]
        prediction = "BIG" if bs == "B" else "SMALL"
        strategy_name = SIGNAL_STRATEGY_NAMES.get(st["strategy"], st["strategy"])

        if pred_info.get("should_skip"):
            await context.bot.send_message(
                chat_id=uid,
                text=signal_format_skip("TRX", predraw_issue, prediction, strategy_name, pred_info["skip_reason"])
            )
            return

        st["trx_last_signal"] = prediction
        st["trx_last_signal_period"] = predraw_issue

        msg = await context.bot.send_message(chat_id=uid, text=signal_format_signal("TRX", predraw_issue, prediction, st["trx_step"], strategy_name))
        st["trx_last_msg_id"] = msg.message_id

# ================= SIGNAL MODE MULTI-CHANNEL TICKS (AUTO + MANUAL) =================
async def signal_check_manual_channel_result(context: ContextTypes.DEFAULT_TYPE, channel_id: int, game_type: str, settled_period: str, settled_digit: int) -> None:
    st = signal_get_channel_state_multi(channel_id)
    pending = st.get("manual_ch_pending")
    if not pending:
        return
    if pending.get("game") != game_type:
        return
    if str(pending.get("period")) != str(settled_period):
        return

    side = pending.get("side")
    actual_side = "B" if settled_digit >= 5 else "S"
    is_win = (side == actual_side)
    outcome = WIN if is_win else LOSE

    if is_win:
        st["manual_ch_step"] = 1
    else:
        st["manual_ch_step"] = int(st.get("manual_ch_step", 1)) + 1

    edited_text = format_manual_channel_result_msg(settled_period, side, settled_digit, is_win)
    await signal_edit_or_send_result(context.bot, channel_id, pending.get("msg_id"), edited_text)

    sid = str(int(channel_id))
    cfg = signal_channels_dict().get(sid, {})
    await signal_maybe_send_sticker(
        context.bot,
        channel_id,
        outcome,
        enable=bool(cfg.get("sticker_on", True)),
        mode="channel",
        channel_sid=sid
    )
    st["manual_ch_pending"] = None

async def signal_wingo_multi_channel_tick(context: ContextTypes.DEFAULT_TYPE, channel_id: int, period: str, number_int: int) -> None:
    await signal_check_manual_channel_result(context, channel_id, "WINGO", period, number_int % 10)

    ch = signal_channels_dict()
    sid = str(int(channel_id))
    cfg = ch.get(sid)
    if not cfg or not cfg.get("wingo_running"):
        return
    st = signal_get_channel_state_multi(channel_id)
    st["strategy"] = str(cfg.get("strategy", "NIKO") or "NIKO")
    st["ai_trt_smart_skip"] = bool(cfg.get("ai_trt_smart_skip", False))
    st["wingo_last_digit"] = number_int % 10
    if st.get("wingo_last_signal_period") and period == st.get("wingo_last_signal_period"):
        actual = signal_wingo_big_small(number_int)
        actual_bs = "B" if actual == "BIG" else "S"
        predicted = st.get("wingo_last_signal")
        is_win = (actual == predicted)
        outcome = WIN if is_win else LOSE
        st["wingo_bs_history"].append(actual_bs)
        st["wingo_bs_history"] = st["wingo_bs_history"][-500:]
        st["leo_last_result"] = st["wingo_bs_history"][-1]
        if is_win:
            st["wingo_win"] += 1
            st["wingo_step"] = 1
        else:
            st["wingo_lose"] += 1
            st["wingo_step"] += 1
        st["wingo_history_20"].append((period, outcome))
        if len(st["wingo_history_20"]) > 200:
            st["wingo_history_20"] = st["wingo_history_20"][-200:]
        await signal_edit_or_send_result(context.bot, channel_id, st.get("wingo_last_msg_id"),
                                         signal_format_result("WINGO", period, number_int, outcome))
        await signal_maybe_send_sticker(context.bot, channel_id, outcome, enable=bool(cfg.get("sticker_on", True)), mode="channel", channel_sid=sid)
        if cfg.get("history_on_win") and is_win:
            txt = signal_build_history_text(st["wingo_history_20"], st["wingo_win"], st["wingo_lose"], "WINGO HISTORY")
            try:
                await context.bot.send_message(chat_id=channel_id, text=signal_pre_block(txt), parse_mode=ParseMode.HTML)
            except Exception as e:
                logger.error(f"Wingo channel history error({channel_id}): {e}")
        await signal_check_and_apply_autoswitch(context.bot, channel_id, st, is_win=is_win, is_channel=True, sid=sid)
        st["wingo_last_signal_period"] = None
        st["wingo_last_msg_id"] = None
    if period != st.get("wingo_last_seen_period"):
        st["wingo_last_seen_period"] = period
        next_period = str(int(period) + 1)
        pred_info = signal_strategy_predict_detail(st, "wingo", next_period)
        bs = pred_info["pred"]
        prediction = "BIG" if bs == "B" else "SMALL"
        strategy_name = SIGNAL_STRATEGY_NAMES.get(st["strategy"], st["strategy"])
        if pred_info.get("should_skip"):
            try:
                await context.bot.send_message(
                    chat_id=channel_id,
                    text=signal_format_skip("WINGO", next_period, prediction, strategy_name, pred_info["skip_reason"])
                )
            except Exception:
                pass
            return
        st["wingo_last_signal"] = prediction
        st["wingo_last_signal_period"] = next_period
        msg = await context.bot.send_message(chat_id=channel_id, text=signal_format_signal("WINGO", next_period, prediction, st["wingo_step"], strategy_name))
        st["wingo_last_msg_id"] = msg.message_id

        channel_signals[sid] = {
            'period': str(next_period)[-5:],
            'fullPeriod': str(next_period),
            'prediction': bs,
            'receivedAt': int(time.time() * 1000),
            'valid': True,
            'confidence': 85,
            'source': sid,
            'name': cfg.get("title") or sid,
            'used': False
        }

async def signal_trx_multi_channel_tick(context: ContextTypes.DEFAULT_TYPE, channel_id: int,
                                        predraw_issue: str, settled_issue: str, settled_number: int) -> None:
    await signal_check_manual_channel_result(context, channel_id, "TRX", settled_issue, settled_number % 10)

    ch = signal_channels_dict()
    sid = str(int(channel_id))
    cfg = ch.get(sid)
    if not cfg or not cfg.get("trx_running"):
        return
    st = signal_get_channel_state_multi(channel_id)
    st["strategy"] = str(cfg.get("strategy", "NIKO") or "NIKO")
    st["ai_trt_smart_skip"] = bool(cfg.get("ai_trt_smart_skip", False))
    st["trx_last_digit"] = settled_number % 10

    if st.get("trx_last_signal_period") and settled_issue == st.get("trx_last_signal_period"):
        actual = signal_trx_big_small_from_settled_number(settled_number)
        actual_bs = "B" if actual == "BIG" else "S"
        predicted = st.get("trx_last_signal")
        is_win = (actual == predicted)
        outcome = WIN if is_win else LOSE
        st["trx_bs_history"].append(actual_bs)
        st["trx_bs_history"] = st["trx_bs_history"][-500:]
        st["leo_last_result"] = st["trx_bs_history"][-1]
        if is_win:
            st["trx_win"] += 1
            st["trx_step"] = 1
        else:
            st["trx_lose"] += 1
            st["trx_step"] += 1
        st["trx_history_20"].append((settled_issue, outcome))
        if len(st["trx_history_20"]) > 200:
            st["trx_history_20"] = st["trx_history_20"][-200:]

        await signal_edit_or_send_result(context.bot, channel_id, st.get("trx_last_msg_id"),
                                         signal_format_result("TRX", settled_issue, settled_number % 10, outcome))
        await signal_maybe_send_sticker(context.bot, channel_id, outcome, enable=bool(cfg.get("sticker_on", True)), mode="channel", channel_sid=sid)

        if cfg.get("history_on_win") and is_win:
            txt = signal_build_history_text(st["trx_history_20"], st["trx_win"], st["trx_lose"], "TRX HISTORY")
            try:
                await context.bot.send_message(chat_id=channel_id, text=signal_pre_block(txt), parse_mode=ParseMode.HTML)
            except Exception as e:
                logger.error(f"TRX channel history error({channel_id}): {e}")

        await signal_check_and_apply_autoswitch(context.bot, channel_id, st, is_win=is_win, is_channel=True, sid=sid)
        st["trx_last_signal_period"] = None
        st["trx_last_msg_id"] = None

    if predraw_issue and predraw_issue != st.get("trx_last_predraw_seen"):
        st["trx_last_predraw_seen"] = predraw_issue
        pred_info = signal_strategy_predict_detail(st, "trx", predraw_issue)
        bs = pred_info["pred"]
        prediction = "BIG" if bs == "B" else "SMALL"
        strategy_name = SIGNAL_STRATEGY_NAMES.get(st["strategy"], st["strategy"])
        if pred_info.get("should_skip"):
            try:
                await context.bot.send_message(
                    chat_id=channel_id,
                    text=signal_format_skip("TRX", predraw_issue, prediction, strategy_name, pred_info["skip_reason"])
                )
            except Exception:
                pass
            return
        st["trx_last_signal"] = prediction
        st["trx_last_signal_period"] = predraw_issue
        msg = await context.bot.send_message(chat_id=channel_id, text=signal_format_signal("TRX", predraw_issue, prediction, st["trx_step"], strategy_name))
        st["trx_last_msg_id"] = msg.message_id

        channel_signals[sid] = {
            'period': str(predraw_issue)[-5:],
            'fullPeriod': str(predraw_issue),
            'prediction': bs,
            'receivedAt': int(time.time() * 1000),
            'valid': True,
            'confidence': 85,
            'source': sid,
            'name': cfg.get("title") or sid,
            'used': False
        }

async def post_manual_signal_to_channel(bot, admin_uid: int, sid: str, side: str, note: str):
    ch = signal_channels_dict()
    cfg = ch.get(sid)
    if not cfg:
        await bot.send_message(chat_id=admin_uid, text="❌ Channel မတွေ့ပါ။")
        return

    channel_id = int(sid)
    st = signal_get_channel_state_multi(channel_id)
    game_type = cfg.get("manual_game_type", "TRX")
    next_period = get_live_next_period(game_type)
    step_now = int(st.get("manual_ch_step", 1))

    if st.get("manual_ch_pending") and str(st["manual_ch_pending"].get("period")) == str(next_period):
        await bot.send_message(
            chat_id=admin_uid,
            text=f"⚠️ Period <code>{next_period}</code> အတွက် Channel မှာ Signal ချထားပြီးသား ဖြစ်နေပါသည်။ ရလဒ်ထွက်သည်အထိ ခဏစောင့်ပါ။",
            parse_mode=ParseMode.HTML,
            reply_markup=signal_make_channel_manual_keyboard(sid)
        )
        return

    sig_text = format_manual_channel_signal_msg(next_period, side, step_now, note)
    try:
        sent_msg = await bot.send_message(chat_id=channel_id, text=sig_text)
        st["manual_ch_pending"] = {
            "period": str(next_period),
            "side": side,
            "step": step_now,
            "game": game_type,
            "msg_id": sent_msg.message_id
        }
        channel_signals[sid] = {
            'period': str(next_period)[-5:],
            'fullPeriod': str(next_period),
            'prediction': side,
            'receivedAt': int(time.time() * 1000),
            'valid': True,
            'confidence': 90,
            'source': sid,
            'name': cfg.get("title") or sid,
            'used': False
        }
        await bot.send_message(
            chat_id=admin_uid,
            text=f"✅ Channel သို့ Signal ချပြီးပါပြီ!\n\n<pre>{signal_safe_html(sig_text)}</pre>",
            parse_mode=ParseMode.HTML,
            reply_markup=signal_make_channel_manual_keyboard(sid)
        )
    except Exception as e:
        logger.error(f"Failed to send manual signal to channel {sid}: {e}")
        await bot.send_message(
            chat_id=admin_uid,
            text=f"❌ Channel သို့ ပို့မရပါ: {e}",
            reply_markup=signal_make_channel_manual_keyboard(sid)
        )

# ================= SIGNAL MODE CALLBACKS =================
async def signal_strategy_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    await q.answer()
    uid = q.from_user.id
    if uid not in ALLOWED_USERS and uid not in ADMINS:
        return
    data = q.data or ""
    key = data.split(":", 1)[1] if data.startswith("strategy:") else ""
    st = signal_get_state(uid)

    if key == "BACK":
        try:
            await q.edit_message_text("⬅ Back", reply_markup=None)
        except Exception:
            pass
        return

    if key == "TOGGLE_SKIP":
        st["ai_trt_smart_skip"] = not bool(st.get("ai_trt_smart_skip", False))
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                f"🛡 Smart Skip (<60%): {'🟢 ON' if st['ai_trt_smart_skip'] else '🔴 OFF'}",
                callback_data="strategy:TOGGLE_SKIP"
            )],
            [InlineKeyboardButton("⬅ Back", callback_data="strategy:BACK")]
        ])
        await q.edit_message_text(
            "✅ Strategy set: <b>🧠 AI TRT PRO (All Live Rounds)</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=kb
        )
        return

    st["strategy"] = key
    st["auto_switch_loss_counter"] = 0
    if key == "AI_TRT":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                f"🛡 Smart Skip (<60%): {'🟢 ON' if st.get('ai_trt_smart_skip') else '🔴 OFF'}",
                callback_data="strategy:TOGGLE_SKIP"
            )],
            [InlineKeyboardButton("⬅ Back", callback_data="strategy:BACK")]
        ])
        await q.edit_message_text(
            "✅ Strategy set: <b>🧠 AI TRT PRO (All Live Rounds)</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=kb
        )
    else:
        await q.edit_message_text(f"✅ Strategy set: {SIGNAL_STRATEGY_NAMES.get(key, key)}")

async def signal_autoswitch_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    await q.answer()
    uid = q.from_user.id
    if uid not in ALLOWED_USERS and uid not in ADMINS:
        return
    st = signal_get_state(uid)
    data = q.data or ""
    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "close":
        await q.edit_message_text("⬅ Closed Auto Switch Menu.")
        return

    if action == "main":
        await q.edit_message_text(
            signal_format_autoswitch_text(st),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_autoswitch_keyboard(st)
        )
        return

    if action == "toggle":
        new_val = not bool(st.get("auto_switch_enabled", False))
        if new_val and not st.get("auto_switch_strategies"):
            await q.answer("⚠️ အရင်ဆုံး Select Strategies ထဲမှာ Strategy များ ရွေးချယ်ပါ!", show_alert=True)
            return
        st["auto_switch_enabled"] = new_val
        st["auto_switch_loss_counter"] = 0
        if new_val and st.get("auto_switch_strategies"):
            st["strategy"] = st["auto_switch_strategies"][0]
            st["auto_switch_index"] = 1 % len(st["auto_switch_strategies"])
        await q.edit_message_text(
            signal_format_autoswitch_text(st),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_autoswitch_keyboard(st)
        )
        return

    if action == "loss_menu":
        rows = []
        nums = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        for i in range(0, len(nums), 5):
            rows.append([InlineKeyboardButton(f"{n}x", callback_data=f"sig_asw:set_loss:{n}") for n in nums[i:i+5]])
        rows.append([InlineKeyboardButton("⬅ Back", callback_data="sig_asw:main")])
        await q.edit_message_text(
            "💥 <b>ဘယ်နှစ်ကြိမ်ဆက်တိုက် ရှုံးရင် Strategy ပြောင်းမလဲ ရွေးပါ:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return

    if action == "set_loss" and len(parts) >= 3:
        st["auto_switch_loss_limit"] = int(parts[2])
        st["auto_switch_loss_counter"] = 0
        await q.edit_message_text(
            signal_format_autoswitch_text(st),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_autoswitch_keyboard(st)
        )
        return

    if action == "strat_menu":
        seq = st.get("auto_switch_strategies") or []
        items = list(AUTO_SWITCH_STRATEGIES.items())
        rows = []
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                if key in seq:
                    idx_num = seq.index(key) + 1
                    btn_lbl = f"✅ #{idx_num} {label}"
                else:
                    btn_lbl = label
                row.append(InlineKeyboardButton(btn_lbl, callback_data=f"sig_asw:toggle_strat:{key}"))
            rows.append(row)
        rows.append([InlineKeyboardButton("✅ Done", callback_data="sig_asw:main")])
        seq_preview = " ➔ ".join(f"{i+1}.{SIGNAL_STRATEGY_NAMES.get(s, s)}" for i, s in enumerate(seq)) if seq else "(None)"
        await q.edit_message_text(
            f"📋 <b>ပြောင်းလဲမည့် Strategy များကို အစဉ်လိုက် နှိပ်ရွေးပါ:</b>\n\nSelected: <code>{seq_preview}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return

    if action == "toggle_strat" and len(parts) >= 3:
        skey = parts[2]
        seq = list(st.get("auto_switch_strategies") or [])
        if skey in seq:
            seq.remove(skey)
        else:
            seq.append(skey)
        st["auto_switch_strategies"] = seq
        if not seq:
            st["auto_switch_enabled"] = False
        items = list(AUTO_SWITCH_STRATEGIES.items())
        rows = []
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                if key in seq:
                    idx_num = seq.index(key) + 1
                    btn_lbl = f"✅ #{idx_num} {label}"
                else:
                    btn_lbl = label
                row.append(InlineKeyboardButton(btn_lbl, callback_data=f"sig_asw:toggle_strat:{key}"))
            rows.append(row)
        rows.append([InlineKeyboardButton("✅ Done", callback_data="sig_asw:main")])
        seq_preview = " ➔ ".join(f"{i+1}.{SIGNAL_STRATEGY_NAMES.get(s, s)}" for i, s in enumerate(seq)) if seq else "(None)"
        await q.edit_message_text(
            f"📋 <b>ပြောင်းလဲမည့် Strategy များကို အစဉ်လိုက် နှိပ်ရွေးပါ:</b>\n\nSelected: <code>{seq_preview}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return

    if action == "clear":
        st["auto_switch_strategies"] = []
        st["auto_switch_enabled"] = False
        st["auto_switch_loss_counter"] = 0
        await q.edit_message_text(
            signal_format_autoswitch_text(st),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_autoswitch_keyboard(st)
        )
        return

async def signal_multi_channel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    await q.answer()
    uid = q.from_user.id
    if uid not in ADMINS:
        return
    data = q.data or ""
    parts = data.split(":")
    if len(parts) < 2 or parts[0] != "mch":
        return
    action = parts[1]
    if action == "back":
        try:
            await q.edit_message_text("⬅ Back")
        except Exception:
            pass
        return
    if action == "list":
        text, kb = await signal_build_channels_list_message_and_kb(context.bot)
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
        return
    if action == "open" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            text, kb = await signal_build_channels_list_message_and_kb(context.bot)
            await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
            return
        title = (cfg.get("title") or "Unknown").strip()
        username = (cfg.get("username") or "").strip()
        title_click = signal_channel_link(username, title) if username else signal_safe_html(title)
        uname_click = signal_username_link(username, f"@{username}") if username else "(no username)"
        asw_info = f"ON ({cfg.get('auto_switch_loss_limit', 2)}L)" if cfg.get("auto_switch_enabled") else "OFF"
        txt = (
            f"📣 {title_click}\n"
            f"👤 {uname_click}\n"
            f"🆔 ID: {signal_code_id(sid)}\n"
            f"🧠 Strategy: {signal_safe_html(SIGNAL_STRATEGY_NAMES.get(cfg.get('strategy','NIKO'), cfg.get('strategy','NIKO')))}\n"
            f"🔄 Auto Switch: {asw_info}"
        )
        await q.edit_message_text(txt, parse_mode=ParseMode.HTML, reply_markup=signal_build_channel_detail_kb(sid),
                                  disable_web_page_preview=True)
        return
    if action == "manual_mode" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        st = signal_get_state(uid)
        signal_reset_all_modes(st)
        st["ui_menu"] = "manual_ch"
        st["manual_channel_target"] = sid
        ch_st = signal_get_channel_state_multi(int(sid))
        g_type = cfg.get("manual_game_type", "TRX")
        step_now = ch_st.get("manual_ch_step", 1)
        title = cfg.get("title") or sid
        await q.message.reply_text(
            f"✍️ <b>MANUAL CHANNEL SIGNAL MODE</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📣 Channel : <b>{signal_safe_html(title)}</b> (<code>{sid}</code>)\n"
            f"🎮 Game    : <b>{g_type}</b>\n"
            f"📊 Step    : <b>{step_now}×</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👇 အောက်က <b>🔵 BIG</b> / <b>🔴 SMALL</b> ခလုတ်ကို နှိပ်၍ဖြစ်စေ၊\n"
            f"💬 <code>small ကိုယ်တိုင်ချနေတာပါ</code> (သို့) <code>big ကြမ်းမယ်</code> ဟု စာရိုက်၍ဖြစ်စေ Channel သို့ တိုက်ရိုက် Signal ချနိုင်ပါပြီ။",
            parse_mode=ParseMode.HTML,
            reply_markup=signal_make_channel_manual_keyboard(sid)
        )
        return
    if action == "toggle" and len(parts) >= 4:
        game = parts[2]
        sid = parts[3]
        ch = signal_channels_dict()
        if sid not in ch:
            return
        if game == "wingo":
            ch[sid]["wingo_running"] = not bool(ch[sid].get("wingo_running"))
        elif game == "trx":
            ch[sid]["trx_running"] = not bool(ch[sid].get("trx_running"))
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        await q.edit_message_reply_markup(reply_markup=signal_build_channel_detail_kb(sid))
        return
    if action in ("hist", "stk", "aitrt_skip") and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        if sid not in ch:
            return
        if action == "hist":
            ch[sid]["history_on_win"] = not bool(ch[sid].get("history_on_win"))
        elif action == "stk":
            ch[sid]["sticker_on"] = not bool(ch[sid].get("sticker_on", True))
        elif action == "aitrt_skip":
            ch[sid]["ai_trt_smart_skip"] = not bool(ch[sid].get("ai_trt_smart_skip", False))
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        await q.edit_message_reply_markup(reply_markup=signal_build_channel_detail_kb(sid))
        return
    if action == "set_stk" and len(parts) >= 4:
        kind = parts[2]
        sid = parts[3]
        st = signal_get_state(uid)
        st["sticker_setup_mode"] = f"ch_{kind}"
        st["sticker_target_channel"] = sid
        await q.message.reply_text(
            f"🧩 Channel (<code>{sid}</code>) အတွက် <b>{kind.upper()} Sticker</b> ပို့ပေးပါ:",
            parse_mode=ParseMode.HTML
        )
        return
    if action == "clr_stk" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        if sid in ch:
            ch[sid]["win_sticker_id"] = None
            ch[sid]["lose_sticker_id"] = None
            ADMIN_SETTINGS["channels"] = ch
            signal_save_admin_settings(ADMIN_SETTINGS)
            await q.answer("✅ Channel stickers cleared!", show_alert=True)
            await q.edit_message_reply_markup(reply_markup=signal_build_channel_detail_kb(sid))
        return
    if action == "strategy" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        cur = str(cfg.get("strategy", "NIKO") or "NIKO")
        items = list(SIGNAL_STRATEGY_NAMES.items())
        rows = []
        for i in range(0, len(items), 2):
            row = []
            for k, label in items[i:i+2]:
                if k in ("BS_ORDER", "CHANNEL_SIGNAL"):
                    continue
                row.append(InlineKeyboardButton(("✅ " if k == cur else "") + label,
                                                callback_data=f"mch:setstrategy:{sid}:{k}"))
            if row:
                rows.append(row)
        rows.append([InlineKeyboardButton("⬅ Back", callback_data=f"mch:open:{sid}")])
        await q.edit_message_text("🧠 Choose channel strategy:", reply_markup=InlineKeyboardMarkup(rows))
        return
    if action == "setstrategy" and len(parts) >= 4:
        sid = parts[2]
        skey = parts[3]
        ch = signal_channels_dict()
        if sid not in ch:
            return
        ch[sid]["strategy"] = skey
        ch[sid]["auto_switch_loss_counter"] = 0
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        try:
            st = signal_get_channel_state_multi(int(sid))
            st["strategy"] = skey
            st["auto_switch_loss_counter"] = 0
        except Exception:
            pass
        await q.edit_message_text("✅ Channel strategy updated.", reply_markup=signal_build_channel_detail_kb(sid))
        return
    if action == "asw" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        await q.edit_message_text(
            signal_format_autoswitch_text(cfg),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_channel_asw_kb(sid)
        )
        return
    if action == "asw_toggle" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        new_val = not bool(cfg.get("auto_switch_enabled", False))
        if new_val and not cfg.get("auto_switch_strategies"):
            await q.answer("⚠️ အရင်ဆုံး Select Strategies ထဲမှာ Strategy များ ရွေးချယ်ပါ!", show_alert=True)
            return
        cfg["auto_switch_enabled"] = new_val
        cfg["auto_switch_loss_counter"] = 0
        if new_val and cfg.get("auto_switch_strategies"):
            cfg["strategy"] = cfg["auto_switch_strategies"][0]
            cfg["auto_switch_index"] = 1 % len(cfg["auto_switch_strategies"])
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        try:
            st = signal_get_channel_state_multi(int(sid))
            st["auto_switch_enabled"] = new_val
            st["strategy"] = cfg["strategy"]
            st["auto_switch_loss_counter"] = 0
        except Exception:
            pass
        await q.edit_message_text(
            signal_format_autoswitch_text(cfg),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_channel_asw_kb(sid)
        )
        return
    if action == "asw_loss_menu" and len(parts) >= 3:
        sid = parts[2]
        rows = []
        nums = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        for i in range(0, len(nums), 5):
            rows.append([InlineKeyboardButton(f"{n}x", callback_data=f"mch:asw_set_loss:{sid}:{n}") for n in nums[i:i+5]])
        rows.append([InlineKeyboardButton("⬅ Back", callback_data=f"mch:asw:{sid}")])
        await q.edit_message_text(
            "💥 <b>Channel တွင် ဘယ်နှစ်ကြိမ်ဆက်တိုက် ရှုံးရင် Strategy ပြောင်းမလဲ ရွေးပါ:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return
    if action == "asw_set_loss" and len(parts) >= 4:
        sid = parts[2]
        loss_val = int(parts[3])
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        cfg["auto_switch_loss_limit"] = loss_val
        cfg["auto_switch_loss_counter"] = 0
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        await q.edit_message_text(
            signal_format_autoswitch_text(cfg),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_channel_asw_kb(sid)
        )
        return
    if action == "asw_strat_menu" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        seq = cfg.get("auto_switch_strategies") or []
        items = list(AUTO_SWITCH_STRATEGIES.items())
        rows = []
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                if key in seq:
                    idx_num = seq.index(key) + 1
                    btn_lbl = f"✅ #{idx_num} {label}"
                else:
                    btn_lbl = label
                row.append(InlineKeyboardButton(btn_lbl, callback_data=f"mch:asw_toggle_strat:{sid}:{key}"))
            rows.append(row)
        rows.append([InlineKeyboardButton("✅ Done", callback_data=f"mch:asw:{sid}")])
        seq_preview = " ➔ ".join(f"{i+1}.{SIGNAL_STRATEGY_NAMES.get(s, s)}" for i, s in enumerate(seq)) if seq else "(None)"
        await q.edit_message_text(
            f"📋 <b>Channel အတွက် ပြောင်းလဲမည့် Strategy များကို အစဉ်လိုက် ရွေးပါ:</b>\n\nSelected: <code>{seq_preview}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return
    if action == "asw_toggle_strat" and len(parts) >= 4:
        sid = parts[2]
        skey = parts[3]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        seq = list(cfg.get("auto_switch_strategies") or [])
        if skey in seq:
            seq.remove(skey)
        else:
            seq.append(skey)
        cfg["auto_switch_strategies"] = seq
        if not seq:
            cfg["auto_switch_enabled"] = False
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        items = list(AUTO_SWITCH_STRATEGIES.items())
        rows = []
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                if key in seq:
                    idx_num = seq.index(key) + 1
                    btn_lbl = f"✅ #{idx_num} {label}"
                else:
                    btn_lbl = label
                row.append(InlineKeyboardButton(btn_lbl, callback_data=f"mch:asw_toggle_strat:{sid}:{key}"))
            rows.append(row)
        rows.append([InlineKeyboardButton("✅ Done", callback_data=f"mch:asw:{sid}")])
        seq_preview = " ➔ ".join(f"{i+1}.{SIGNAL_STRATEGY_NAMES.get(s, s)}" for i, s in enumerate(seq)) if seq else "(None)"
        await q.edit_message_text(
            f"📋 <b>Channel အတွက် ပြောင်းလဲမည့် Strategy များကို အစဉ်လိုက် ရွေးပါ:</b>\n\nSelected: <code>{seq_preview}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return
    if action == "asw_clear" and len(parts) >= 3:
        sid = parts[2]
        ch = signal_channels_dict()
        cfg = ch.get(sid)
        if not cfg:
            return
        cfg["auto_switch_strategies"] = []
        cfg["auto_switch_enabled"] = False
        cfg["auto_switch_loss_counter"] = 0
        ADMIN_SETTINGS["channels"] = ch
        signal_save_admin_settings(ADMIN_SETTINGS)
        await q.edit_message_text(
            signal_format_autoswitch_text(cfg),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_channel_asw_kb(sid)
        )
        return
    if action == "rm" and len(parts) >= 3:
        sid = parts[2]
        try:
            signal_remove_channel_multi(int(sid))
        except Exception:
            pass
        text, kb = await signal_build_channels_list_message_and_kb(context.bot)
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
        return

# ================= AUTO MODE HELPER FUNCTIONS =================
def auto_normalize_text(text: str) -> str:
    return unicodedata.normalize('NFKC', text).strip()

def auto_clean_text(text: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]', '', text).upper()

def auto_format_bet_message(period: str, side: str, amount: int, strategy: str, result_str: str = "Waiting.....", profit: Optional[float] = None) -> str:
    side_lbl = "🔵 BIG" if side == "B" else "🔴 SMALL"
    header = "🌐𝗠𝗔𝗡𝗨𝗔𝗟 𝗕𝗘𝗧🌐" if strategy == "Manual" else "🤖 𝗔𝗨𝗧𝗢 𝗕𝗘𝗧 🤖"

    if "Waiting" in result_str or "Skip" in result_str:
        return (
            f"{header}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🌐 Period   : {period}\n"
            f"🎲 Order    : {side_lbl}\n"
            f"💵 Amount   : {amount} Ks\n"
            f"🎯 Strategy : {strategy}\n"
            f"⏳ Status   : {result_str}\n"
            f"━━━━━━━━━━━━━━━━━━━━"
        )
    else:
        sign = "+" if (profit is not None and profit > 0) else ("-" if (profit is not None and profit < 0) else "")
        prof_disp = f"{sign}{abs(profit):,.2f} MMK" if profit is not None else "0.00 MMK"
        return (
            f"{header}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🌐 Period   : {period}\n"
            f"🎲 Order    : {side_lbl}\n"
            f"💵 Amount   : {amount} Ks\n"
            f"🎯 Strategy : {strategy}\n"
            f"🏆 Result   : {result_str}\n"
            f"💰 Profit   : {prof_disp}\n"
            f"━━━━━━━━━━━━━━━━━━━━"
        )

def auto_compute_unit_amount(_amt: int) -> int:
    if _amt <= 0:
        return 1
    amt_str = str(_amt)
    trailing_zeros = len(amt_str) - len(amt_str.rstrip('0'))
    if trailing_zeros == 4:
        return 10000
    elif trailing_zeros == 3:
        return 1000
    elif trailing_zeros == 2:
        return 100
    elif trailing_zeros == 1:
        return 10
    else:
        length = len(amt_str)
        return 10 ** (length - 1)

def auto_get_select_map(game_type: str):
    if game_type == "TRX":
        return {"B": 13, "S": 14}
    return {"B": 13, "S": 14}

def auto_login_request(phone: str, password: str) -> Tuple[Optional[dict], Optional[requests.Session]]:
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    body = {
        "phonetype": -1,
        "language": 0,
        "logintype": "mobile",
        "random": uuid.uuid4().hex,
        "username": "95" + phone,
        "pwd": password
    }
    body["signature"] = signal_sign_md5_original(body).upper()
    body["timestamp"] = int(time.time())
    try:
        r = session.post(AUTO_BASE_URL + "Login", json=body, timeout=12, verify=not AUTO_IGNORE_SSL)
        res = r.json()
        if res.get("code") == 0 and "data" in res:
            token_header = res["data"].get("tokenHeader", "Bearer ")
            token = res["data"].get("token", "")
            session.headers.update({"Authorization": f"{token_header}{token}"})
            return res, session
        return res, None
    except Exception as e:
        logger.error(f"Auto login error: {e}")
        return {"error": str(e)}, None

async def auto_get_user_info(session: requests.Session, user_id: int) -> Optional[dict]:
    body = {"language": 0, "random": uuid.uuid4().hex}
    body["signature"] = signal_sign_md5_original(body).upper()
    body["timestamp"] = int(time.time())
    try:
        r = session.post(AUTO_BASE_URL + "GetUserInfo", json=body, timeout=12, verify=not AUTO_IGNORE_SSL)
        res = r.json()
        if isinstance(res, dict) and res.get("code") == 0 and "data" in res:
            info = {
                "user_id": res["data"].get("userId"), "username": res["data"].get("userName"),
                "nickname": res["data"].get("nickName"), "balance": res["data"].get("amount"),
                "photo": res["data"].get("userPhoto"), "login_date": res["data"].get("userLoginDate"),
                "withdraw_count": res["data"].get("withdrawCount"),
                "is_allow_withdraw": res["data"].get("isAllowWithdraw", 0) == 1
            }
            auto_user_game_info[user_id] = info
            return info
    except Exception as e:
        logger.error(f"Auto get user info error: {e}")
    return None

async def auto_get_balance(session: requests.Session, user_id: int) -> Optional[float]:
    if not session:
        return None
    for attempt in range(MAX_BALANCE_RETRIES):
        try:
            body = {"language": 0, "random": uuid.uuid4().hex}
            body["signature"] = signal_sign_md5_original(body).upper()
            body["timestamp"] = int(time.time())
            r = session.post(AUTO_BASE_URL + "GetBalance", json=body, timeout=BALANCE_API_TIMEOUT, verify=not AUTO_IGNORE_SSL)
            res = r.json()
            if isinstance(res, dict) and res.get("code") == 0 and "data" in res:
                data = res.get("data", {})
                amount = data.get("Amount") or data.get("amount") or data.get("balance")
                if amount is not None:
                    try:
                        balance_float = float(amount)
                        if user_id in auto_user_game_info:
                            auto_user_game_info[user_id]["balance"] = balance_float
                        if user_id not in auto_user_stats:
                            auto_user_stats[user_id] = {"start_balance": balance_float, "profit": 0.0}
                        return balance_float
                    except (ValueError, TypeError):
                        if attempt == MAX_BALANCE_RETRIES - 1:
                            return auto_user_game_info.get(user_id, {}).get("balance")
            else:
                error_msg = res.get("msg", "Unknown error")
                if "token" in error_msg.lower() or "session" in error_msg.lower() or "login" in error_msg.lower():
                    if user_id in auto_user_login_credentials:
                        cred = auto_user_login_credentials[user_id]
                        phone = cred.get("phone")
                        password = cred.get("password")
                        if phone and password:
                            login_res, new_session = auto_login_request(phone, password)
                            if new_session:
                                auto_user_sessions[user_id] = new_session
                                auto_user_session_expiry[user_id] = int(time.time() * 1000) + SESSION_EXPIRY_TIME
                                session = new_session
                                continue
                    return auto_user_game_info.get(user_id, {}).get("balance")
                if attempt < MAX_BALANCE_RETRIES - 1:
                    await asyncio.sleep(BALANCE_RETRY_DELAY)
                    continue
                else:
                    return auto_user_game_info.get(user_id, {}).get("balance")
        except Exception as e:
            logger.error(f"Auto balance check error for user {user_id}, attempt {attempt + 1}: {e}")
            if attempt < MAX_BALANCE_RETRIES - 1:
                await asyncio.sleep(BALANCE_RETRY_DELAY)
                continue
            else:
                return auto_user_game_info.get(user_id, {}).get("balance")
    return auto_user_game_info.get(user_id, {}).get("balance")

def auto_get_game_issue_request(session: requests.Session, game_type: str) -> dict:
    if not session:
        return {"error": "Session is None"}
    body = {"typeId": 13 if game_type == "TRX" else 1, "language": 7, "random": uuid.uuid4().hex}
    body["signature"] = signal_sign_md5(body).upper()
    body["timestamp"] = int(time.time())
    try:
        endpoint = "GetTRXGameIssue" if game_type == "TRX" else "GetGameIssue"
        r = session.post(AUTO_BASE_URL + endpoint, json=body, timeout=12, verify=not AUTO_IGNORE_SSL)
        res = r.json()
        if game_type == "TRX" and isinstance(res, dict) and res.get("code") == 0:
            settled = (res.get("data") or {}).get("settled")
            if settled and settled.get("issueNumber") is not None:
                record_trx_settled_result(str(settled["issueNumber"]), int(settled.get("number", 0)) % 10)
        return res
    except Exception as e:
        logger.error(f"Auto game issue error for {game_type}: {e}")
        return {"error": str(e)}

async def auto_place_bet_request(session: requests.Session, issue_number: str, select_type: int, _amt: int, game_type: str, user_id: int) -> dict:
    if not session:
        return {"error": "Session is None"}
    unit_amount = auto_compute_unit_amount(_amt)
    bet_count = int(_amt / unit_amount) if unit_amount > 0 else 1
    betBody = {
        "typeId": 13 if game_type == "TRX" else 1,
        "issuenumber": issue_number,
        "language": 0,
        "gameType": 2,
        "amount": int(unit_amount),
        "betCount": int(bet_count),
        "selectType": select_type,
        "random": uuid.uuid4().hex
    }
    betBody["signature"] = signal_sign_md5_original(betBody).upper()
    betBody["timestamp"] = int(time.time())
    endpoint = "GameTRXBetting" if game_type == "TRX" else "GameBetting"
    for attempt in range(MAX_BET_RETRIES):
        try:
            r = session.post(AUTO_BASE_URL + endpoint, json=betBody, timeout=BET_API_TIMEOUT, verify=not AUTO_IGNORE_SSL)
            res = r.json()
            if isinstance(res, dict) and res.get("code") != 0:
                error_msg = res.get("msg", "Unknown error")
                if "token" in error_msg.lower() or "session" in error_msg.lower() or "login" in error_msg.lower():
                    if user_id in auto_user_login_credentials:
                        cred = auto_user_login_credentials[user_id]
                        phone = cred.get("phone")
                        password = cred.get("password")
                        if phone and password:
                            login_res, new_session = auto_login_request(phone, password)
                            if new_session:
                                auto_user_sessions[user_id] = new_session
                                auto_user_session_expiry[user_id] = int(time.time() * 1000) + SESSION_EXPIRY_TIME
                                session = new_session
                                continue
                    return {"error": f"Session expired and re-login failed: {error_msg}"}
            return res
        except Exception as e:
            logger.warning(f"Auto bet request error for user {user_id}, attempt {attempt + 1}: {e}")
            if attempt < MAX_BET_RETRIES - 1:
                await asyncio.sleep(BET_RETRY_DELAY)
                continue
            return {"error": str(e)}
    return {"error": "Failed after retries"}

def auto_get_noaverage_emerd_list_request(session: requests.Session, page_size: int = 10) -> dict:
    if not session:
        return {"error": "Session is None"}
    body = {
        "pageSize": page_size,
        "pageNo": 1,
        "typeId": 1,
        "language": 7,
        "random": uuid.uuid4().hex
    }
    body["signature"] = signal_sign_md5_original(body)
    body["timestamp"] = int(time.time())
    try:
        r = session.post(AUTO_BASE_URL + "GetNoaverageEmerdList", headers=DEFAULT_HEADERS, json=body, timeout=12, verify=not AUTO_IGNORE_SSL)
        res = r.json()
        if isinstance(res, dict) and res.get("code") == 0:
            lst = (res.get("data") or {}).get("list") or []
            for item in reversed(lst[:150]):
                iss = str(item.get("issueNumber", ""))
                dig = int(item.get("number", 0)) % 10
                if iss:
                    record_wingo_settled_result(iss, dig)
        return res
    except Exception as e:
        logger.error(f"Auto emerd list error for Wingo: {e}")
        return {"error": str(e)}

def auto_get_trx_noaverage_emerd_list_request(session: requests.Session, page_size: int = 10) -> dict:
    if not session:
        return {"error": "Session is None"}
    body = {
        "pageSize": page_size,
        "pageNo": 1,
        "typeId": 13,
        "language": 7,
        "random": uuid.uuid4().hex
    }
    body["signature"] = signal_sign_md5_original(body)
    body["timestamp"] = int(time.time())
    try:
        r = session.post(AUTO_BASE_URL + "GetTRXNoaverageEmerdList", headers=DEFAULT_HEADERS, json=body, timeout=12, verify=not AUTO_IGNORE_SSL)
        res = r.json()
        if isinstance(res, dict) and res.get("code") == 0:
            lst = (res.get("data") or {}).get("list") or []
            for item in reversed(lst[:150]):
                iss = str(item.get("issueNumber", ""))
                dig = int(item.get("number", 0)) % 10
                if iss:
                    record_trx_settled_result(iss, dig)
        return res
    except Exception as e:
        logger.error(f"Auto TRX emerd list error: {e}")
        return {"error": str(e)}

# ================= MANUAL BET & MARKET HISTORY HELPERS =================
def auto_get_manual_plan_current_amount(settings: dict) -> int:
    plan = settings.get("manual_plan_sizes") or [100, 300, 900, 2700]
    idx = int(settings.get("manual_plan_index", 0))
    if idx < 0:
        idx = 0
    if idx >= len(plan):
        idx = len(plan) - 1
    return int(plan[idx])

def auto_get_manual_plan_3x_button_amount(settings: dict) -> int:
    last_amt = int(settings.get("manual_last_bet_amount") or 0)
    if last_amt > 0:
        return last_amt * 3
    return auto_get_manual_plan_current_amount(settings)

def auto_parse_plan_sizes(text: str) -> List[int]:
    nums = [int(x) for x in re.findall(r"\d+", text or "") if int(x) > 0]
    return nums

def auto_build_game_history_text(user_id: int, game_type: str) -> str:
    records: List[Tuple[str, int]] = []

    if game_type == "WINGO":
        session = auto_user_sessions.get(user_id) or requests.Session()
        raw_list = signal_get_wingo_recent_list(session, page_size=20)
        if not raw_list and user_id in auto_user_sessions:
            res = auto_get_noaverage_emerd_list_request(auto_user_sessions[user_id], page_size=20)
            if isinstance(res, dict) and res.get("code") == 0:
                raw_list = (res.get("data") or {}).get("list") or []
        for item in raw_list[:20]:
            p = str(item.get("issueNumber", "-"))
            num = int(item.get("number", 0)) % 10
            records.append((p, num))
        records.reverse()
    else:
        session = auto_user_sessions.get(user_id)
        if session:
            auto_get_game_issue_request(session, "TRX")
            auto_get_trx_noaverage_emerd_list_request(session, page_size=20)
        elif signal_ensure_trx_session() and signal_global_trx_session:
            signal_get_trx_game_issue(signal_global_trx_session)
            auto_get_trx_noaverage_emerd_list_request(signal_global_trx_session, page_size=20)
        records = TRX_LIVE_RESULTS[-20:]

    big_cnt = sum(1 for _, d in records if d >= 5)
    small_cnt = sum(1 for _, d in records if d < 5)

    lines = [f"📜 {game_type} MARKET HISTORY (LAST 20)", ""]
    if not records:
        lines.append("(No results available yet)")
    else:
        for i, (p, digit) in enumerate(records, start=1):
            bs_label = "BIG" if digit >= 5 else "SMALL"
            lines.append(f"{i}. ({p}) → {digit} ({bs_label})")
    lines.append("")
    lines.append(f"BIG = {big_cnt} | SMALL = {small_cnt}")
    return "\n".join(lines)

async def auto_get_current_period_and_balance(user_id: int) -> Tuple[str, float, str, bool]:
    settings = auto_user_settings.get(user_id, auto_get_default_user_settings())
    session = auto_user_sessions.get(user_id)
    game_type = settings.get("game_type", "WINGO")
    is_virtual = settings.get("virtual_mode", False)

    if is_virtual:
        if user_id not in auto_user_stats:
            auto_user_stats[user_id] = {"virtual_balance": VIRTUAL_BALANCE, "profit": 0.0}
        bal = auto_user_stats[user_id].get("virtual_balance", VIRTUAL_BALANCE)
    else:
        bal = await auto_get_balance(session, user_id) or 0.0

    current_issue = "Unknown"
    if session:
        issue_res = auto_get_game_issue_request(session, game_type)
        if isinstance(issue_res, dict) and issue_res.get("code") == 0:
            data = issue_res.get("data", {})
            current_issue = data.get("predraw", {}).get("issueNumber") if game_type == "TRX" else data.get("issueNumber", "Unknown")

    return str(current_issue), float(bal), game_type, is_virtual

# ================= AUTO MODE STRATEGIES =================
def auto_load_patterns():
    try:
        with open('patterns.json', 'r') as f:
            return json.load(f)
    except Exception:
        return {}

def auto_load_dream_patterns():
    try:
        with open('dream.json', 'r') as f:
            return json.load(f)
    except Exception:
        return DREAM_DEFAULT

async def auto_get_ai_trt_prediction(user_id: int, game_type: str, current_issue: str = "") -> Dict:
    session = auto_user_sessions.get(user_id)
    settings = auto_user_settings.get(user_id, {})
    all_digits = fetch_all_digits_for_game(game_type, session)
    if not all_digits and user_id in auto_user_last_numbers:
        all_digits = [int(x) for x in auto_user_last_numbers[user_id]]
    res = analyze_ai_trt_pro(
        all_digits,
        next_period=current_issue,
        allow_smart_skip=bool(settings.get("ai_trt_smart_skip", False))
    )
    return {
        'result': res['pred'],
        'percent': str(res['confidence']),
        'shouldSkip': res['should_skip'],
        'skipReason': f"Winrate {res['confidence']}% < 60%",
        'info': res
    }

async def auto_get_ai_prediction(user_id: int, game_type: str) -> Dict:
    try:
        if user_id not in auto_user_ai_last_10_results:
            auto_user_ai_last_10_results[user_id] = []
        if user_id not in auto_user_ai_round_count:
            auto_user_ai_round_count[user_id] = 0
        auto_user_ai_round_count[user_id] += 1
        available = auto_user_ai_last_10_results[user_id][-10:] if auto_user_ai_last_10_results[user_id] else []
        if not available:
            return {'result': 'B', 'percent': '50.0'}
        if len(available) >= 3:
            last3 = ''.join(available[-3:])
            if last3 == 'BBB':
                return {'result': 'S', 'percent': '70.0'}
            if last3 == 'SSS':
                return {'result': 'B', 'percent': '70.0'}
        counts = {'B': 0, 'S': 0}
        for r in available:
            counts[r] += 1
        if counts['B'] > counts['S']:
            pred = 'B'
        elif counts['S'] > counts['B']:
            pred = 'S'
        else:
            pred = available[-1]
        diff = abs(counts['B'] - counts['S'])
        conf = 50 + diff * 5
        return {'result': pred, 'percent': f'{min(conf, 95):.1f}'}
    except Exception as e:
        logger.error(f"AI prediction error: {e}")
        return {'result': 'B', 'percent': '50.0'}

async def auto_get_lyzo_prediction(user_id: int, game_type: str) -> Dict:
    try:
        patterns = auto_load_patterns()
        if not patterns:
            if user_id not in auto_user_last_10_results or not auto_user_last_10_results[user_id]:
                return {'result': 'B', 'percent': '50.0'}
            return {'result': auto_user_last_10_results[user_id][-1], 'percent': '50.0'}
        if user_id not in auto_user_last_10_results:
            auto_user_last_10_results[user_id] = []
        if user_id not in auto_user_lyzo_round_count:
            auto_user_lyzo_round_count[user_id] = 0
        auto_user_lyzo_round_count[user_id] += 1
        if len(auto_user_last_10_results[user_id]) < 10:
            if auto_user_last_10_results[user_id]:
                return {'result': auto_user_last_10_results[user_id][-1], 'percent': '50.0'}
            return {'result': 'B', 'percent': '50.0'}
        last_ten = ''.join(auto_user_last_10_results[user_id][-10:])
        if last_ten in patterns:
            return {'result': patterns[last_ten], 'percent': 'N/A'}
        else:
            cnt = {'B': 0, 'S': 0}
            for r in auto_user_last_10_results[user_id][-10:]:
                cnt[r] += 1
            if cnt['B'] > cnt['S']:
                return {'result': 'B', 'percent': '50.0'}
            elif cnt['S'] > cnt['B']:
                return {'result': 'S', 'percent': '50.0'}
            else:
                return {'result': auto_user_last_10_results[user_id][-1], 'percent': '50.0'}
    except Exception as e:
        logger.error(f"Lyzo prediction error: {e}")
        return {'result': 'B', 'percent': '50.0'}

async def auto_get_dream_prediction(user_id: int) -> Dict:
    try:
        settings = auto_user_settings.get(user_id, {})
        if 'dream_state' not in settings:
            settings['dream_state'] = {'first_bet': True, 'current_pattern': '', 'current_index': 0}
        state = settings['dream_state']
        if state['first_bet']:
            return {'result': 'B', 'percent': '50.0'}
        elif state['current_pattern'] and state['current_index'] < len(state['current_pattern']):
            ch = state['current_pattern'][state['current_index']]
            return {'result': ch, 'percent': 'N/A'}
        else:
            return {'result': 'B', 'percent': '50.0'}
    except Exception:
        return {'result': 'B', 'percent': '50.0'}

async def auto_get_babio_prediction(user_id: int, game_type: str) -> Dict:
    try:
        if user_id not in auto_user_ai_last_10_results:
            auto_user_ai_last_10_results[user_id] = []
        if not auto_user_ai_last_10_results[user_id]:
            return {'result': 'B', 'percent': '50.0'}
        available = auto_user_ai_last_10_results[user_id][-10:]
        if len(available) >= 8:
            pred = available[7]
        elif len(available) >= 5:
            pred = available[4]
        else:
            pred = available[-1]
        return {'result': pred, 'percent': 'N/A'}
    except Exception:
        return {'result': 'B', 'percent': '50.0'}

def auto_get_leo_prediction(user_id: int) -> str:
    try:
        settings = auto_user_settings.get(user_id, {})
        if 'leo_state' not in settings:
            settings['leo_state'] = {'last_result': None, 'pattern_index': 0}
        state = settings['leo_state']
        if state['last_result'] is None:
            return 'B'
        pat = LEO_BIG_PATTERN if state['last_result'] == 'B' else LEO_SMALL_PATTERN
        ch = pat[state['pattern_index'] % len(pat)]
        state['pattern_index'] += 1
        return ch
    except Exception:
        return 'B'

async def auto_get_beatrix_prediction(user_id: int, game_type: str) -> Dict:
    try:
        settings = auto_user_settings.get(user_id, {})
        if 'beatrix_state' not in settings:
            settings['beatrix_state'] = {'waiting_for_seven': True, 'last_period_with_seven': None}
        state = settings['beatrix_state']
        if state['waiting_for_seven']:
            return {'result': None, 'skip': True}
        if state['last_period_with_seven']:
            last_digit = int(str(state['last_period_with_seven'])[-1])
            pred = 'S' if last_digit in [0, 1, 2, 3, 7] else 'B'
            return {'result': pred, 'skip': False}
        return {'result': None, 'skip': True}
    except Exception:
        return {'result': None, 'skip': True}

def auto_get_alinkar_prediction(user_id: int) -> str:
    try:
        if user_id not in auto_user_all_results or not auto_user_all_results[user_id]:
            return random.choice(['B', 'S'])
        last5 = auto_user_all_results[user_id][-5:] if len(auto_user_all_results[user_id]) >= 5 else auto_user_all_results[user_id]
        consec = 1
        last = last5[-1]
        for i in range(len(last5)-2, -1, -1):
            if last5[i] == last:
                consec += 1
            else:
                break
        if consec == 1:
            return 'S' if last == 'B' else 'B'
        if consec == 2:
            return last
        if consec == 3:
            return 'S' if last == 'B' else 'B'
        return last
    except Exception:
        return random.choice(['B', 'S'])

async def auto_get_may_barani_prediction(user_id: int) -> str:
    try:
        if user_id not in auto_user_all_results or not auto_user_all_results[user_id]:
            return 'B'
        if len(auto_user_all_results[user_id]) < 5:
            return auto_user_all_results[user_id][-1]
        latest5 = auto_user_all_results[user_id][-5:]
        num5 = [7 if x == 'B' else 2 for x in latest5]
        sum5 = sum(num5)
        if len(auto_user_all_results[user_id]) > 5:
            rest = auto_user_all_results[user_id][:-5]
            num_rest = [7 if x == 'B' else 2 for x in rest]
            sum_rest = sum(num_rest)
        else:
            sum_rest = 0
        final = abs(sum5 - sum_rest)
        if final >= 10:
            final = final % 10
            two_digit = True
        else:
            two_digit = False
        if two_digit:
            return 'S' if final >= 5 else 'B'
        else:
            return 'B' if final >= 5 else 'S'
    except Exception:
        return 'B'

def auto_get_trend_follow_prediction(user_id: int) -> str:
    try:
        settings = auto_user_settings.get(user_id, {})
        if 'trend_state' not in settings:
            settings['trend_state'] = {'last_result': None, 'skip_mode': False}
        state = settings['trend_state']
        if state['last_result'] is None:
            return 'B'
        return state['last_result']
    except Exception:
        return 'B'

def auto_get_alternate_prediction(user_id: int) -> str:
    try:
        settings = auto_user_settings.get(user_id, {})
        if 'alternate_state' not in settings:
            settings['alternate_state'] = {'last_result': None, 'skip_mode': False}
        state = settings['alternate_state']
        if state['last_result'] is None:
            return 'B'
        return 'S' if state['last_result'] == 'B' else 'B'
    except Exception:
        return random.choice(['B', 'S'])

async def auto_compute_strategy_signal_for_user(user_id: int, strategy_key: str, game_type: str, current_issue: str) -> str:
    session = auto_user_sessions.get(user_id)
    all_digits = fetch_all_digits_for_game(game_type, session)
    if not all_digits and user_id in auto_user_last_numbers:
        all_digits = [int(x) for x in auto_user_last_numbers[user_id]]
    bs_hist = ["B" if d >= 5 else "S" for d in all_digits]

    if strategy_key == "AI_TRT":
        res = analyze_ai_trt_pro(all_digits, next_period=current_issue, allow_smart_skip=False)
        return res["pred"]
    elif strategy_key == "TREND_FOLLOW":
        return bs_hist[-1] if bs_hist else "B"
    elif strategy_key == "ALTERNATE":
        return ("S" if bs_hist[-1] == "B" else "B") if bs_hist else "B"
    elif strategy_key == "AI_PREDICTION":
        if len(bs_hist) >= 3:
            last3 = "".join(bs_hist[-3:])
            if last3 == "BBB":
                return "S"
            if last3 == "SSS":
                return "B"
        recent10 = bs_hist[-10:]
        if not recent10:
            return "B"
        return "B" if recent10.count("B") >= recent10.count("S") else "S"
    elif strategy_key == "LYZO":
        patterns = auto_load_patterns()
        if len(bs_hist) >= 10:
            last10_str = "".join(bs_hist[-10:])
            if last10_str in patterns:
                return patterns[last10_str]
        recent10 = bs_hist[-10:]
        if not recent10:
            return "B"
        return "B" if recent10.count("B") >= recent10.count("S") else "S"
    elif strategy_key == "DREAM":
        if not all_digits:
            return "B"
        d_pats = auto_load_dream_patterns()
        pat = d_pats.get(str(all_digits[-1]), "BSBSBSBSBS")
        settings = auto_user_settings.get(user_id, {})
        idx = settings.get("dream_state", {}).get("current_index", 0) % len(pat)
        return pat[idx]
    elif strategy_key == "BABIO":
        recent10 = bs_hist[-10:]
        if len(recent10) >= 8:
            return recent10[7]
        if len(recent10) >= 5:
            return recent10[4]
        return recent10[-1] if recent10 else "B"
    elif strategy_key == "LEO":
        last_bs = bs_hist[-1] if bs_hist else "B"
        pat = LEO_BIG_PATTERN if last_bs == "B" else LEO_SMALL_PATTERN
        settings = auto_user_settings.get(user_id, {})
        idx = settings.get("leo_state", {}).get("pattern_index", 0) % len(pat)
        return pat[idx]
    elif strategy_key == "ALINKAR":
        if not bs_hist:
            return "B"
        last5 = bs_hist[-5:]
        last = last5[-1]
        consec = 1
        for i in range(len(last5) - 2, -1, -1):
            if last5[i] == last:
                consec += 1
            else:
                break
        if consec in (1, 3):
            return "S" if last == "B" else "B"
        return last
    elif strategy_key == "MAY_BARANI":
        if not bs_hist:
            return "B"
        if len(bs_hist) < 5:
            return bs_hist[-1]
        latest5 = bs_hist[-5:]
        sum5 = sum(7 if x == "B" else 2 for x in latest5)
        rest = bs_hist[:-5]
        sum_rest = sum(7 if x == "B" else 2 for x in rest) if rest else 0
        final = abs(sum5 - sum_rest)
        if final >= 10:
            final = final % 10
            return "S" if final >= 5 else "B"
        return "B" if final >= 5 else "S"
    elif strategy_key == "BEATRIX":
        if all_digits and all_digits[-1] == 7:
            return "B"
        last_p_digit = int(str(current_issue)[-1]) if current_issue and current_issue[-1].isdigit() else 5
        return "S" if last_p_digit in [0, 1, 2, 3, 7] else "B"
    return "B"

def auto_init_strategy_state(user_id: int, settings: dict, strategy: str):
    if strategy == "DREAM":
        settings["dream_state"] = {"first_bet": True, "current_pattern": "", "current_index": 0}
    elif strategy == "BABIO":
        settings["babio_state"] = {"current_position": 8, "last_result": None}
    elif strategy == "LEO":
        settings["leo_state"] = {"last_result": None, "pattern_index": 0}
    elif strategy == "TREND_FOLLOW":
        last_bs = auto_user_all_results[user_id][-1] if auto_user_all_results.get(user_id) else None
        settings["trend_state"] = {"last_result": last_bs, "skip_mode": False}
    elif strategy == "ALTERNATE":
        last_bs = auto_user_all_results[user_id][-1] if auto_user_all_results.get(user_id) else None
        settings["alternate_state"] = {"last_result": last_bs, "skip_mode": False}
    elif strategy == "BEATRIX":
        settings["beatrix_state"] = {"waiting_for_seven": True, "last_period_with_seven": None}
    elif strategy == "AI_PREDICTION":
        auto_user_ai_round_count[user_id] = 0
    elif strategy == "LYZO":
        auto_user_lyzo_round_count[user_id] = 0

async def auto_check_and_apply_autoswitch(bot, user_id: int, settings: dict, is_win: bool) -> Optional[str]:
    if not settings.get("auto_switch_enabled"):
        return None
    seq = settings.get("auto_switch_strategies") or []
    if not seq:
        return None

    loss_limit = max(1, int(settings.get("auto_switch_loss_limit", 2)))
    if is_win:
        settings["auto_switch_loss_counter"] = 0
        auto_save_user_settings()
        return None

    settings["auto_switch_loss_counter"] = int(settings.get("auto_switch_loss_counter", 0)) + 1
    if settings["auto_switch_loss_counter"] >= loss_limit:
        settings["auto_switch_loss_counter"] = 0
        cur_strat = settings.get("strategy")
        if cur_strat in seq:
            next_idx = (seq.index(cur_strat) + 1) % len(seq)
        else:
            next_idx = int(settings.get("auto_switch_index", 0)) % len(seq)
        new_strat = seq[next_idx]
        settings["auto_switch_index"] = (next_idx + 1) % len(seq)
        settings["strategy"] = new_strat
        auto_init_strategy_state(user_id, settings, new_strat)
        auto_save_user_settings()

        new_label = AUTO_SWITCH_STRATEGIES.get(new_strat, new_strat)
        notice = (
            f"🔄 <b>AUTO STRATEGY SWITCH</b>\n"
            f"━━━━━━━━━━━━━━━━━━━\n"
            f"💥 {loss_limit} ကြိမ်ဆက်တိုက် ရှုံးသွားပါသည်။\n"
            f"🧠 New Strategy: <b>{new_label}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━"
        )
        try:
            await bot.send_message(chat_id=user_id, text=notice, parse_mode=ParseMode.HTML)
        except Exception as e:
            logger.error(f"Auto switch notice error for user {user_id}: {e}")
        return new_strat
    else:
        auto_save_user_settings()
    return None

# ================= UI CARDS (LEADERBOARD, ANTI-TILT, SMART ALERT, MANUAL, AI TRT, DASHBOARD) =================
def build_leaderboard_card(digits: List[int], game_type: str, settings: dict) -> str:
    ranks = backtest_strategies_ranking(digits)
    auto_sel = "🟢 ON" if settings.get("leaderboard_auto_select", False) else "🔴 OFF"
    active_key = settings.get("strategy", "AI_TRT")
    active_label = SIGNAL_STRATEGY_NAMES.get(active_key, active_key)

    inner_lines = [
        f"🏆 AI STRATEGY LEADERBOARD ({game_type})",
        "━━━━━━━━━━━━━━━━━━━━"
    ]
    medals = ["🥇 1.", "🥈 2.", "🥉 3.", "   4.", "   5."]
    for i, (_, name, wr) in enumerate(ranks[:5]):
        bar = make_progress_bar(wr, 10)
        inner_lines.append(f"{medals[i]} {name:<13} {bar} {wr:.1f}%")

    inner_lines.append("━━━━━━━━━━━━━━━━━━━━")
    inner_lines.append(f"⚡ Auto-Select Best : {auto_sel}")
    inner_lines.append(f"📌 Active Strategy  : {active_label}")
    raw_block = "\n".join(inner_lines)
    return f"<pre>{signal_safe_html(raw_block)}</pre>"

def build_leaderboard_keyboard(settings: dict) -> InlineKeyboardMarkup:
    auto_sel = "🟢 ON" if settings.get("leaderboard_auto_select", False) else "🔴 OFF"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"⚡ Auto-Select Best: {auto_sel}", callback_data="auto_lb:toggle_autoselect")],
        [InlineKeyboardButton("🎯 Apply Top #1 Strategy Now", callback_data="auto_lb:apply_top1")],
        [InlineKeyboardButton("⬅ Back", callback_data="auto_lb:close")]
    ])

def format_anti_tilt_text(settings: dict) -> str:
    enabled = "🟢 ON" if settings.get("anti_tilt_enabled", False) else "🔴 OFF"
    losses = int(settings.get("anti_tilt_losses", 3))
    wait_mins = int(settings.get("anti_tilt_wait_mins", 3))
    cur_count = int(settings.get("anti_tilt_loss_count", 0))
    return (
        "🛡️ <b>ANTI-TILT / COOLDOWN SHIELD</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "ဆက်တိုက်ရှုံးပွဲများဖြစ်ပေါ်ပါက စိတ်လောပြီး အရင်းမပြုတ်စေရန် Market ငြိမ်သွားသည်အထိ အလိုအလျောက် ခဏရပ်နားပေးမည့်စနစ် ဖြစ်ပါသည်။\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"⚙️ Shield Status : <b>{enabled}</b>\n"
        f"💥 Loss Trigger  : <b>{losses}</b> ကြိမ်ဆက်တိုက်ရှုံးလျှင် (လက်ရှိ: {cur_count}/{losses})\n"
        f"⏳ Cooldown Time : <b>{wait_mins} မိနစ်</b> ခဏရပ်နားမည်\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )

def build_anti_tilt_keyboard(settings: dict) -> InlineKeyboardMarkup:
    enabled = "🟢 ON" if settings.get("anti_tilt_enabled", False) else "🔴 OFF"
    losses = int(settings.get("anti_tilt_losses", 3))
    wait_mins = int(settings.get("anti_tilt_wait_mins", 3))
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🛡️ Shield: {enabled}", callback_data="auto_tilt:toggle")],
        [
            InlineKeyboardButton(f"{'✅ ' if losses == 3 else ''}3 Losses", callback_data="auto_tilt:loss:3"),
            InlineKeyboardButton(f"{'✅ ' if losses == 4 else ''}4 Losses", callback_data="auto_tilt:loss:4"),
            InlineKeyboardButton(f"{'✅ ' if losses == 5 else ''}5 Losses", callback_data="auto_tilt:loss:5"),
        ],
        [
            InlineKeyboardButton(f"{'✅ ' if wait_mins == 3 else ''}3 Mins", callback_data="auto_tilt:time:3"),
            InlineKeyboardButton(f"{'✅ ' if wait_mins == 5 else ''}5 Mins", callback_data="auto_tilt:time:5"),
            InlineKeyboardButton(f"{'✅ ' if wait_mins == 10 else ''}10 Mins", callback_data="auto_tilt:time:10"),
        ],
        [InlineKeyboardButton("⬅ Back", callback_data="auto_tilt:close")]
    ])

def build_smart_alert_card(analysis: Dict[str, Any], game_type: str) -> str:
    pred_lbl = "BIG" if analysis["pred"] == "B" else "SMALL"
    overdue_d = analysis.get("overdue_digit", analysis.get("last_digit", "-"))
    overdue_ago = analysis.get("overdue_ago", 0)
    return (
        f"🚨 <b>SMART MARKET OPPORTUNITY ({game_type})</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🔥 Pattern : {analysis['trend_name']}\n"
        f"⏳ Overdue : Digit [{overdue_d}] ({overdue_ago} Rounds Ago)\n"
        f"🎯 AI Hint : <b>{pred_lbl}</b> ({analysis['confidence']}% Confidence)\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )

def build_smart_alert_keyboard(settings: dict) -> InlineKeyboardMarkup:
    alert_on = "🟢 ON" if settings.get("smart_alert_enabled", True) else "🔴 OFF"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🚨 Auto Market Alert: {alert_on}", callback_data="auto_alert:toggle")],
        [InlineKeyboardButton("⬅ Back", callback_data="auto_alert:close")]
    ])

def auto_build_manual_bet_card(game_type: str, current_issue: str, bal: float, profit: float, plan_str: str, mode_label: str, style_label: str, allowance_str: str = "OFF", guard50_str: str = "OFF") -> str:
    game_disp = "Wingo" if game_type == "WINGO" else game_type
    sign = "+" if profit > 0 else ("-" if profit < 0 else "")
    profit_disp = f"{sign}{abs(profit):,.2f} MMK"
    return (
        f"🎛 𝗠𝗔𝗡𝗨𝗔𝗟 𝗕𝗘𝗧 𝗧𝗘𝗥𝗠𝗜𝗡𝗔𝗟 ({game_disp})\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🌐 Period    : <code>{current_issue}</code>\n"
        f"💰 Balance   : {bal:,.2f} MMK\n"
        f"📈 Profit    : {profit_disp}\n"
        f"💳 Allowance : {allowance_str}\n"
        f"🛡 50% Guard : {guard50_str}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 Plan      : {plan_str}\n"
        f"⚙️ Mode      : {mode_label}  |  🔮 {style_label}\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )

def auto_format_ai_trt_card(
    game_type: str,
    current_issue: str,
    analysis: Dict[str, Any],
    smart_skip_on: bool,
    strategy_name: str = "AI TRT PRO",
    override_pred: Optional[str] = None
) -> str:
    active_pred = override_pred if override_pred in ("B", "S") else analysis["pred"]
    side_icon = "🔵 BIG" if active_pred == "B" else "🔴 SMALL"
    skip_status = "⚠️ SKIP (<60%)" if analysis["should_skip"] else "✅ PLAYABLE"
    prog_bar = make_progress_bar(analysis["confidence"], 10)
    header_title = strategy_name.upper()
    return (
        f"🧠 <b>{signal_safe_html(header_title)} • {game_type} ANALYSIS</b>\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"🌐 Next Period :\n<code>{current_issue}</code>\n"
        f"📊 Total Runs  : <b>{analysis['sample_size']}</b> Rounds (B:{analysis['b_total']} | S:{analysis['s_total']})\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🔢 𝗗𝗜𝗚𝗜𝗧 𝗧𝗥𝗔𝗡𝗦𝗜𝗧𝗜𝗢𝗡 &amp; 𝗚𝗔𝗣\n"
        f"<pre>{signal_safe_html(analysis['last_transition_block'])}</pre>\n"
        f"• Ratio : {analysis['digit_follow_stats']}\n"
        f"• Hot   :\n<code>{analysis['hot_digits']}</code>\n"
        f"• Cold  :\n<code>{analysis['cold_digits']}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 𝗠𝗔𝗥𝗞𝗘𝗧 𝗧𝗥𝗘𝗡𝗗 &amp; 𝗘𝗗𝗚𝗘\n"
        f"• Trend : {analysis['trend_name']}\n"
        f"• Best  : {analysis['best_strat']}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 SIGNAL ({signal_safe_html(strategy_name)}) : <b>{side_icon}</b>\n"
        f"📊 CONFIDENCE : {prog_bar} <b>{analysis['confidence']}%</b> ({skip_status})\n"
        f"💡 INSIGHT    : <i>{analysis['reason']}</i>\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )

async def auto_build_manual_info_copy_card(user_id: int) -> str:
    settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
    current_issue, bal, game_type, is_virtual = await auto_get_current_period_and_balance(user_id)
    profit = float(auto_user_stats.get(user_id, {}).get("profit", 0.0))
    sign = "+" if profit > 0 else ("-" if profit < 0 else "")

    strategy_key = settings.get("strategy", "AI_TRT")
    strategy_disp = SIGNAL_STRATEGY_NAMES.get(strategy_key, strategy_key)
    mode_txt = "Virtual" if is_virtual else "Real"

    plan = settings.get("manual_plan_sizes") or [100, 300, 900, 2700]
    plan_str = "-".join(str(x) for x in plan)
    cur_plan_amt = auto_get_manual_plan_current_amount(settings)
    auto_step_txt = f"ON (Next: {cur_plan_amt} Ks)" if settings.get("manual_auto_step_enabled") else "OFF (Custom Amount)"
    guard50_txt = f"ON (Max: {int(bal * 0.5):,} Ks)" if settings.get("max_50_percent_guard") else "OFF"

    if settings.get("bet_allowance_enabled"):
        rem_allow = int(settings.get("bet_allowance_remaining", 0))
        init_allow = int(settings.get("bet_allowance_initial", 0))
        allow_disp = f"{rem_allow:,} / {init_allow:,} Ks"
    else:
        allow_disp = "Not Set"

    m_items = auto_user_manual_bet_history.get(user_id) or []
    m_win = sum(1 for x in m_items if x.get("outcome") == WIN)
    m_lose = sum(1 for x in m_items if x.get("outcome") == LOSE)
    m_wr = signal_winrate_text(m_win, m_lose)

    raw_text = (
        f"🎛 MANUAL BET INFO ({game_type})\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"Period     : {current_issue}\n"
        f"Balance    : {bal:,.2f} MMK\n"
        f"Net Profit : {sign}{abs(profit):,.2f} MMK\n"
        f"Allowance  : {allow_disp}\n"
        f"50% Guard  : {guard50_txt}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"Mode       : {mode_txt}\n"
        f"Strategy   : {strategy_disp}\n"
        f"Bet Plan   : {plan_str}\n"
        f"Auto Step  : {auto_step_txt}\n"
        f"Stats      : ✅ {m_win} | ⭕ {m_lose} ({m_wr})\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )
    return f"<pre>{signal_safe_html(raw_text)}</pre>"

async def auto_build_dashboard_card(user_id: int, reset_profit: bool = False) -> str:
    settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
    if reset_profit:
        if user_id not in auto_user_stats:
            auto_user_stats[user_id] = {"virtual_balance": VIRTUAL_BALANCE, "profit": 0.0}
        auto_user_stats[user_id]["profit"] = 0.0
        if settings.get("virtual_mode"):
            auto_user_stats[user_id]["virtual_balance"] = VIRTUAL_BALANCE

    if settings.get("virtual_mode"):
        bal = float(auto_user_stats.get(user_id, {}).get("virtual_balance", VIRTUAL_BALANCE))
    else:
        bal = await auto_get_balance(auto_user_sessions.get(user_id), user_id)
        if bal is None:
            bal = float(auto_user_game_info.get(user_id, {}).get("balance") or 0.0)
        if reset_profit and user_id in auto_user_stats:
            auto_user_stats[user_id]["start_balance"] = bal

    profit = float(auto_user_stats.get(user_id, {}).get("profit", 0.0))
    bet_sizes = settings.get("bet_sizes", [100])
    strategy_key = settings.get("strategy", "AI_TRT")
    strategy_disp = SIGNAL_STRATEGY_NAMES.get(strategy_key, strategy_key)
    game = settings.get("game_type", "WINGO")
    entry = settings.get("entry_layer", 1)
    sl = settings.get("sl_layer", 0) or 0
    mode = "Virtual" if settings.get("virtual_mode") else "Real"
    running = "🟢 RUNNING" if settings.get("running") else "🔴 STOPPED"
    asw_on = f"ON ({settings.get('auto_switch_loss_limit', 2)} Loss)" if settings.get("auto_switch_enabled") else "OFF"
    alert_on = "ON" if settings.get("smart_alert_enabled", True) else "OFF"
    tilt_on = f"ON ({settings.get('anti_tilt_losses', 3)}L / {settings.get('anti_tilt_wait_mins', 3)}m)" if settings.get("anti_tilt_enabled") else "OFF"
    guard50_on = f"ON (Max: {int(bal * 0.5):,} Ks)" if settings.get("max_50_percent_guard") else "OFF"

    if settings.get("bet_allowance_enabled"):
        rem_allow = int(settings.get("bet_allowance_remaining", 0))
        init_allow = int(settings.get("bet_allowance_initial", 0))
        allow_disp = f"{rem_allow:,} / {init_allow:,} Ks"
    else:
        allow_disp = "Not Set"

    target_val = settings.get("target_profit")
    stop_val = settings.get("stop_loss")
    target_disp = f"{int(target_val) if float(target_val).is_integer() else target_val}ks" if target_val else "Not Set"
    stop_disp = f"{int(stop_val) if float(stop_val).is_integer() else stop_val}ks" if stop_val else "Not Set"

    sign = "+" if profit > 0 else ("-" if profit < 0 else "")

    raw_text = (
        f"📊 ACCOUNT & BOT DASHBOARD\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Balance     : {bal:,.2f} MMK\n"
        f"📈 Net Profit  : {sign}{abs(profit):,.2f} MMK\n"
        f"💳 Allowance   : {allow_disp}\n"
        f"🛡 50% Guard   : {guard50_on}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🎮 Game Mode   : {game} ({mode})\n"
        f"🧠 Strategy    : {strategy_disp}\n"
        f"💸 Bet Sizes   : {'-'.join(map(str, bet_sizes))}\n"
        f"🎚 Entry / SL  : Layer {entry} | SL {sl}\n"
        f"🎯 Target      : {target_disp}\n"
        f"🛑 Stop Limit  : {stop_disp}\n"
        f"🔄 Auto Switch : {asw_on}\n"
        f"🛡 Anti-Tilt   : {tilt_on}\n"
        f"🚨 Smart Alert : {alert_on}\n"
        f"🔴 Bot Status  : {running}\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )
    return f"<pre>{signal_safe_html(raw_text)}</pre>"

# ================= AUTO MODE AUTO SWITCH UI & HISTORY UI =================
def auto_format_autoswitch_text(settings: dict) -> str:
    enabled = "🟢 ON" if settings.get("auto_switch_enabled") else "🔴 OFF"
    loss_limit = int(settings.get("auto_switch_loss_limit", 2))
    seq = settings.get("auto_switch_strategies") or []
    cur_strat = AUTO_SWITCH_STRATEGIES.get(settings.get("strategy", ""), settings.get("strategy", ""))
    cur_losses = int(settings.get("auto_switch_loss_counter", 0))

    if seq:
        seq_str = " ➔ ".join(f"{i+1}.{AUTO_SWITCH_STRATEGIES.get(s, s)}" for i, s in enumerate(seq))
    else:
        seq_str = "(မရွေးရသေးပါ - Select Strategies ကိုနှိပ်ပါ)"

    return (
        "🔄 <b>AUTO BET STRATEGY SWITCH</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"⚙️ Status: <b>{enabled}</b>\n"
        f"💥 Loss Trigger: <b>{loss_limit}</b> ကြိမ်ရှုံးလျှင် ပြောင်းမည်\n"
        f"🧠 Current Strategy: <b>{cur_strat}</b> (Loss: {cur_losses}/{loss_limit})\n"
        f"📋 Switch Order ({len(seq)}):\n<code>{seq_str}</code>\n"
        "━━━━━━━━━━━━━━━━━━━"
    )

def auto_build_autoswitch_keyboard(settings: dict) -> InlineKeyboardMarkup:
    enabled = bool(settings.get("auto_switch_enabled", False))
    loss_limit = int(settings.get("auto_switch_loss_limit", 2))
    seq = settings.get("auto_switch_strategies") or []

    rows = [
        [InlineKeyboardButton(
            f"🔄 Auto Switch: {'🟢 ON' if enabled else '🔴 OFF'}",
            callback_data="auto_asw:toggle"
        )],
        [InlineKeyboardButton(
            f"💥 Loss Trigger: {loss_limit} Losses",
            callback_data="auto_asw:loss_menu"
        )],
        [InlineKeyboardButton(
            f"📋 Select Strategies ({len(seq)} selected)",
            callback_data="auto_asw:strat_menu"
        )],
    ]
    if seq:
        rows.append([InlineKeyboardButton("🗑 Clear Selected Strategies", callback_data="auto_asw:clear")])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="auto_asw:close")])
    return InlineKeyboardMarkup(rows)

def auto_build_history_menu_keyboard(settings: dict, is_manual: bool = False) -> InlineKeyboardMarkup:
    on_win = bool(settings.get("auto_history_on_win", True))
    prefix = "manual_hist" if is_manual else "auto_hist"
    rows = []
    if not is_manual:
        rows.append([InlineKeyboardButton(
            f"📜 Auto Bet History on WIN: {'🟢 ON' if on_win else '🔴 OFF'}",
            callback_data="auto_hist:toggle"
        )])
    rows.extend([
        [InlineKeyboardButton("📋 View Bet History", callback_data=f"{prefix}:view_bet")],
        [InlineKeyboardButton("🗑 Clear Bet History", callback_data=f"{prefix}:clear")],
        [InlineKeyboardButton("⬅ Back", callback_data=f"{prefix}:close")],
    ])
    return InlineKeyboardMarkup(rows)

# ================= AUTO MODE CHANNEL SIGNAL PARSING =================
def auto_parse_channel_signal(text: str, source_channel: str = None) -> Dict:
    try:
        normalized = re.sub(r'[\u200B-\u200D\uFEFF]', '', text).strip()
        normalized = re.sub(r'\s+', ' ', normalized)
        patterns = [
            r'Period\s*[:：]?\s*(\d+).*?(?:Signal|Siganl)\s*[:：]?\s*(Big|Small|BIG|SMALL|B|S)',
            r'PERIOD:\s*(\d+).*?SIGNAL\s*[➡→]\s*(BIG|SMALL)',
            r'⏰\s*Period:\s*(\d+).*?Prediction:\s*(BIG|SMALL|B|S)',
            r'(?:Period|PERIOD|🆔|ID)\s*[:：]?\s*(\d+).*?(?:Prediction|PREDICTION|🎲|PREDICT)\s*[:：]?\s*(BIG|SMALL|B|S)',
            r'(\d{5,})\s*[-–—]\s*(BIG|SMALL|B|S)',
            r'(BIG|SMALL|B|S)\s+(?:for|FOR|အတွက်)\s+(\d{5,})',
            r'🆔\s*(\d{5,}).*?🎲\s*(BIG|SMALL|B|S)',
            r'(\d{5,})\s+(BIG|SMALL|B|S)',
            r'(BIG|SMALL|B|S)\s+(\d{5,})',
            r'(\d{5,})\s*.*?(ကြီး|ငယ်)',
            r'(\d{5,}).*?(🔵🔵🔵|🔴🔴🔴)',
        ]
        for pat in patterns:
            m = re.search(pat, normalized, re.IGNORECASE | re.DOTALL)
            if m:
                groups = m.groups()
                period, pred = None, None
                if len(groups) >= 2:
                    if re.match(r'\d{5,}', str(groups[0])):
                        period = groups[0]
                        pred = groups[1].upper()
                    else:
                        pred = groups[0].upper()
                        period = groups[1]
                if pred:
                    if pred in ["ကြီး", "BIG", "🔵🔵🔵", "🔵", "🟦"]:
                        pred = "B"
                    elif pred in ["ငယ်", "SMALL", "🔴🔴🔴", "🔴", "🟥"]:
                        pred = "S"
                    pred = pred.upper()
                    if pred not in ['B', 'S']:
                        if 'B' in pred:
                            pred = 'B'
                        elif 'S' in pred:
                            pred = 'S'
                if period and pred in ['B', 'S']:
                    period_short = str(period)[-5:]
                    return {
                        'period': period_short,
                        'fullPeriod': period,
                        'prediction': pred,
                        'receivedAt': int(time.time()*1000),
                        'valid': True,
                        'confidence': 80,
                        'source': source_channel
                    }
        return {'valid': False}
    except Exception as e:
        logger.error(f"Parse signal error: {e}")
        return {'valid': False}

def auto_check_period_match(current_issue: str, signal_period: str) -> Tuple[bool, str]:
    try:
        if not current_issue or not signal_period:
            return False, "no_data"
        cur_last5 = str(current_issue)[-5:] if len(str(current_issue)) >= 5 else str(current_issue)
        sig_last5 = str(signal_period)[-5:] if len(str(signal_period)) >= 5 else str(signal_period)
        if cur_last5 == sig_last5:
            return True, "exact_match"
        try:
            cur_int = int(cur_last5)
            sig_int = int(sig_last5)
            if sig_int == cur_int + 1:
                return True, "next_period"
            if sig_int == cur_int - 1:
                return True, "previous_period"
        except Exception:
            pass
        if current_issue.endswith(signal_period) or signal_period.endswith(current_issue):
            return True, "substring_match"
        return False, "no_match"
    except Exception as e:
        logger.error(f"Period match error: {e}")
        return False, "error"

async def auto_get_specific_channel_prediction(channel_id: str, current_issue: str) -> Dict:
    try:
        signal = channel_signals.get(channel_id)
        if not signal:
            return {'result': 'B', 'shouldSkip': True, 'skipReason': "📡 Waiting for Signal...", 'signalInfo': None}
        current_time = int(time.time()*1000)
        signal_age = current_time - signal['receivedAt']
        is_match, match_type = auto_check_period_match(current_issue, signal.get('period', ''))
        if not is_match:
            if signal_age < CHANNEL_SIGNAL_WAIT_TIME:
                return {'result': 'B', 'shouldSkip': True, 'skipReason': "📡 Waiting for Correct Period...", 'signalInfo': None}
            else:
                return {'result': 'B', 'shouldSkip': True, 'skipReason': "📡 Period Not Match (15s timeout)", 'signalInfo': None}
        if signal.get('used', False):
            return {'result': 'B', 'shouldSkip': True, 'skipReason': "📡 Signal Already Used", 'signalInfo': None}
        if signal_age > CHANNEL_SIGNAL_EXPIRY_TIME:
            return {'result': 'B', 'shouldSkip': True, 'skipReason': "📡 Signal Expired", 'signalInfo': None}
        signal['used'] = True
        channel_signals[channel_id] = signal
        return {
            'result': signal['prediction'],
            'shouldSkip': False,
            'skipReason': None,
            'signalInfo': {
                'source': signal.get('name', 'Unknown'),
                'confidence': signal.get('confidence', 70),
                'period': signal.get('period'),
                'match_type': match_type,
                'signal_age_seconds': signal_age/1000
            }
        }
    except Exception as e:
        logger.error(f"Get channel prediction error: {e}")
        return {'result': 'B', 'shouldSkip': True, 'skipReason': "Error", 'signalInfo': None}

# ================= AUTO MODE CHANNEL SELECTION =================
def auto_get_combined_channels() -> List[Dict[str, str]]:
    combined: Dict[str, str] = {}
    for ch in saved_channels:
        combined[str(ch['id'])] = ch.get('name', str(ch['id']))
    for sid, cfg in signal_channels_dict().items():
        if sid not in combined:
            combined[sid] = cfg.get('title') or sid
    return [{'id': cid, 'name': cname} for cid, cname in combined.items()]

def auto_make_channel_selection_keyboard() -> InlineKeyboardMarkup:
    all_chs = auto_get_combined_channels()
    if not all_chs:
        return InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data="auto_channel:none")]])
    buttons = []
    for ch in all_chs:
        name = ch['name']
        cid = ch['id']
        buttons.append([InlineKeyboardButton(name, callback_data=f"auto_channel:{cid}")])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="auto_channel:none")])
    return InlineKeyboardMarkup(buttons)

# ================= AUTO MODE BETTING WORKER =================
def auto_reset_betting_indices(user_id: int):
    settings = auto_user_settings.get(user_id, {})
    if "original_martin_index" not in settings:
        settings["original_martin_index"] = settings.get("martin_index", 0)
    if "original_dalembert_units" not in settings:
        settings["original_dalembert_units"] = settings.get("dalembert_units", 1)
    if "original_custom_index" not in settings:
        settings["original_custom_index"] = settings.get("custom_index", 0)

    settings["martin_index"] = settings["original_martin_index"]
    settings["dalembert_units"] = settings["original_dalembert_units"]
    settings["custom_index"] = settings["original_custom_index"]
    auto_save_user_settings()

async def auto_betting_worker(user_id: int, chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    settings = auto_user_settings.get(user_id, {})
    session = auto_user_sessions.get(user_id)
    if not settings or not session:
        await context.bot.send_message(chat_id=chat_id, text="Please login first")
        if settings:
            settings["running"] = False
        return

    if user_id not in auto_user_session_expiry:
        auto_user_session_expiry[user_id] = int(time.time() * 1000) + SESSION_EXPIRY_TIME

    auto_reset_betting_indices(user_id)
    settings = auto_user_settings[user_id]

    if "entry_layer_tracking" not in settings:
        entry_layer = settings.get("entry_layer", 1)
        settings["entry_layer_tracking"] = {
            "consecutive_losses": 0,
            "waiting_for_consecutive_losses": max(0, entry_layer - 1),
            "in_real_bet_mode": False,
            "layer_applied": entry_layer
        }

    if user_id not in auto_user_stats:
        if settings.get("virtual_mode"):
            auto_user_stats[user_id] = {"virtual_balance": VIRTUAL_BALANCE, "profit": 0.0}
            current_balance = VIRTUAL_BALANCE
        else:
            current_balance = await auto_get_balance(session, user_id)
            auto_user_stats[user_id] = {"start_balance": float(current_balance or 0), "profit": 0.0}
    else:
        if settings.get("virtual_mode"):
            auto_user_stats[user_id]["virtual_balance"] = VIRTUAL_BALANCE
        auto_user_stats[user_id]["profit"] = 0.0

    settings["running"] = True
    settings["last_issue"] = None
    settings["consecutive_errors"] = 0
    settings["consecutive_losses"] = 0
    settings["auto_switch_loss_counter"] = 0
    settings["anti_tilt_loss_count"] = 0
    settings["skip_betting"] = False
    settings["bs_wait_active"] = False
    settings["bs_wait_remaining"] = 0

    if settings.get("auto_switch_enabled") and settings.get("auto_switch_strategies"):
        settings["strategy"] = settings["auto_switch_strategies"][0]
        settings["auto_switch_index"] = 1 % len(settings["auto_switch_strategies"])

    strategy = settings.get("strategy", "AI_TRT")
    auto_init_strategy_state(user_id, settings, strategy)

    if user_id not in auto_user_all_results:
        auto_user_all_results[user_id] = []
    if user_id not in auto_user_last_numbers:
        auto_user_last_numbers[user_id] = []

    auto_user_should_skip_next.pop(user_id, None)
    auto_user_sl_skip_waiting_for_win.pop(user_id, None)
    auto_user_delay_until.pop(user_id, None)
    auto_user_waiting_for_result[user_id] = False
    auto_user_pending_bets.pop(user_id, None)
    auto_user_skipped_bets.pop(user_id, None)
    auto_user_last_processed_period.pop(user_id, None)

    if settings.get("virtual_mode"):
        current_balance = auto_user_stats[user_id].get("virtual_balance", VIRTUAL_BALANCE)
    else:
        current_balance = await auto_get_balance(session, user_id) or 1000

    await context.bot.send_message(chat_id=chat_id, text=f"✅ Auto Bet started! Balance: {current_balance:,.2f} MMK")

    try:
        while settings["running"]:
            current_time = int(time.time() * 1000)
            if user_id in auto_user_session_expiry and current_time > auto_user_session_expiry[user_id]:
                if user_id in auto_user_login_credentials:
                    cred = auto_user_login_credentials[user_id]
                    phone = cred.get("phone")
                    password = cred.get("password")
                    if phone and password:
                        login_res, new_session = auto_login_request(phone, password)
                        if new_session:
                            auto_user_sessions[user_id] = new_session
                            session = new_session
                            auto_user_session_expiry[user_id] = current_time + SESSION_EXPIRY_TIME
                        else:
                            await context.bot.send_message(chat_id=chat_id, text="❌ Session expired and re-login failed. Stopping bot.")
                            settings["running"] = False
                            break
                    else:
                        await context.bot.send_message(chat_id=chat_id, text="❌ No login credentials. Stopping.")
                        settings["running"] = False
                        break

            # Cooldown / Anti-Tilt pause check
            if auto_user_delay_until.get(user_id) and current_time < auto_user_delay_until[user_id]:
                remaining = auto_user_delay_until[user_id] - current_time
                await asyncio.sleep(min(1, remaining/1000))
                continue

            if auto_user_waiting_for_result.get(user_id, False):
                await asyncio.sleep(1)
                continue

            if settings.get("virtual_mode"):
                current_balance = auto_user_stats[user_id].get("virtual_balance", VIRTUAL_BALANCE)
            else:
                current_balance = await auto_get_balance(session, user_id) or current_balance

            profit = auto_user_stats[user_id].get("profit", 0)
            target = settings.get("target_profit")
            if target and profit >= target:
                await context.bot.send_message(chat_id=chat_id, text=f"🎯 Profit target {target} reached! Stopping.")
                settings["running"] = False
                break
            stop = settings.get("stop_loss")
            if stop and profit <= -stop:
                await context.bot.send_message(chat_id=chat_id, text=f"🛑 Stop loss {stop} reached! Stopping.")
                settings["running"] = False
                break

            bet_sizes = settings.get("bet_sizes", [100])
            if not bet_sizes:
                await context.bot.send_message(chat_id=chat_id, text="Bet sizes not set. Stopping.")
                settings["running"] = False
                break

            game_type = settings.get("game_type", "WINGO")

            # Leaderboard Auto-Select Best Strategy check
            if settings.get("leaderboard_auto_select", False):
                all_digits = fetch_all_digits_for_game(game_type, session)
                ranks = backtest_strategies_ranking(all_digits)
                if ranks:
                    best_key = ranks[0][0]
                    if settings.get("strategy") != best_key:
                        settings["strategy"] = best_key
                        auto_init_strategy_state(user_id, settings, best_key)
                        auto_save_user_settings()

            strategy = settings.get("strategy", "AI_TRT")

            for attempt in range(3):
                issue_res = auto_get_game_issue_request(session, game_type)
                if isinstance(issue_res, dict) and issue_res.get("code") == 0:
                    break
                if attempt < 2:
                    await asyncio.sleep(2)
                else:
                    settings["consecutive_errors"] += 1
                    if settings["consecutive_errors"] >= MAX_CONSECUTIVE_ERRORS:
                        await context.bot.send_message(chat_id=chat_id, text="Too many errors. Stopping.")
                        settings["running"] = False
                    continue

            if not settings["running"]:
                break

            data = issue_res.get("data", {})
            current_issue = data.get("predraw", {}).get("issueNumber") if game_type == "TRX" else data.get("issueNumber")
            if not current_issue:
                await asyncio.sleep(1)
                continue

            if current_issue == settings.get("last_issue") or \
               (user_id in auto_user_pending_bets and current_issue in auto_user_pending_bets[user_id]) or \
               (user_id in auto_user_skipped_bets and current_issue in auto_user_skipped_bets[user_id]):
                await asyncio.sleep(1)
                continue

            ch = None
            should_skip = False
            skip_reason = ""

            if strategy == "CHANNEL_SIGNAL":
                target_channel = settings.get("target_channel_id")
                if target_channel:
                    pred = await auto_get_specific_channel_prediction(target_channel, current_issue)
                    ch = pred.get('result', random.choice(['B', 'S']))
                    should_skip = pred.get('shouldSkip', False)
                    skip_reason = pred.get('skipReason', '')
                    if not should_skip:
                        last_processed = auto_user_last_processed_period.get(user_id)
                        if last_processed == current_issue:
                            should_skip = True
                            skip_reason = "Already processed"
                        else:
                            auto_user_last_processed_period[user_id] = current_issue
                else:
                    should_skip = True
                    skip_reason = "No channel selected"
                    ch = random.choice(['B', 'S'])
            elif strategy == "AI_TRT":
                pred = await auto_get_ai_trt_prediction(user_id, game_type, str(current_issue))
                ch = pred.get('result', 'B')
                should_skip = pred.get('shouldSkip', False)
                if should_skip:
                    skip_reason = pred.get('skipReason', 'Winrate < 60%')
            elif strategy == "BS_ORDER":
                pattern = settings.get("pattern", "BS")
                idx = settings.get("pattern_index", 0) % len(pattern)
                ch = pattern[idx]
            elif strategy == "AI_PREDICTION":
                pred = await auto_get_ai_prediction(user_id, game_type)
                ch = pred.get('result', 'B')
            elif strategy == "LYZO":
                pred = await auto_get_lyzo_prediction(user_id, game_type)
                ch = pred.get('result', 'B')
            elif strategy == "DREAM":
                pred = await auto_get_dream_prediction(user_id)
                ch = pred.get('result', 'B')
            elif strategy == "BABIO":
                pred = await auto_get_babio_prediction(user_id, game_type)
                ch = pred.get('result', 'B')
            elif strategy == "LEO":
                ch = auto_get_leo_prediction(user_id)
            elif strategy == "TREND_FOLLOW":
                ch = auto_get_trend_follow_prediction(user_id)
            elif strategy == "ALTERNATE":
                ch = auto_get_alternate_prediction(user_id)
            elif strategy == "ALINKAR":
                ch = auto_get_alinkar_prediction(user_id)
            elif strategy == "MAY_BARANI":
                ch = await auto_get_may_barani_prediction(user_id)
            elif strategy == "BEATRIX":
                pred = await auto_get_beatrix_prediction(user_id, game_type)
                ch = pred.get('result', 'B')
                should_skip = pred.get('skip', False)
                if should_skip:
                    skip_reason = "BEATRIX: waiting for 7"
            else:
                ch = random.choice(['B', 'S'])

            select_type = auto_get_select_map(game_type).get(ch)
            if select_type is None:
                await asyncio.sleep(2)
                continue

            # BS WAIT LOGIC
            bs_wait_count = settings.get("bs_wait_count", 0)
            if bs_wait_count > 0:
                if settings.get("bs_wait_active"):
                    if settings.get("bs_wait_remaining", 0) > 0:
                        should_skip = True
                        skip_reason = f"⏭️ BS Wait ({settings['bs_wait_remaining']} remaining)"
                        settings["bs_wait_remaining"] -= 1
                    else:
                        settings["bs_wait_active"] = False
                else:
                    if user_id in auto_user_last_numbers and len(auto_user_last_numbers[user_id]) >= 2:
                        last_two = auto_user_last_numbers[user_id][-2:]
                        if last_two[0] == last_two[1]:
                            settings["bs_wait_active"] = True
                            settings["bs_wait_remaining"] = bs_wait_count
                            should_skip = True
                            skip_reason = f"⏭️ BS Wait ({bs_wait_count} remaining)"

            # ENTRY LAYER LOGIC
            entry_layer = settings.get("entry_layer", 1)
            tracking = settings.get("entry_layer_tracking", {})
            if entry_layer > 1:
                required_losses = entry_layer - 1
                if not tracking.get("in_real_bet_mode", False):
                    current_losses = tracking.get("consecutive_losses", 0)
                    if current_losses < required_losses:
                        should_skip = True
                        skip_reason = f"⏭️ Entry Layer {entry_layer}"
                    else:
                        tracking["in_real_bet_mode"] = True
                        auto_save_user_settings()

            # SL layer logic
            sl_layer = settings.get("sl_layer")
            if sl_layer and sl_layer > 0:
                consec_losses = settings.get("consecutive_losses", 0)
                if consec_losses >= sl_layer:
                    should_skip = True
                    skip_reason = f"SL Layer {sl_layer}"
                    auto_user_sl_skip_waiting_for_win[user_id] = True

            strat_disp = SIGNAL_STRATEGY_NAMES.get(strategy, strategy)

            # Calculate desired bet amount before skip check so 50% guard can also evaluate
            desired = 0
            if settings.get("betting_strategy") == "Martingale" or settings.get("betting_strategy") == "Anti-Martingale":
                idx = settings.get("martin_index", 0)
                if idx >= len(bet_sizes):
                    idx = len(bet_sizes) - 1
                desired = bet_sizes[idx]
            elif settings.get("betting_strategy") == "D'Alembert":
                if len(bet_sizes) != 1:
                    await context.bot.send_message(chat_id=chat_id, text="D'Alembert requires exactly one bet size. Stopping.")
                    settings["running"] = False
                    break
                unit = bet_sizes[0]
                units = settings.get("dalembert_units", 1)
                desired = unit * units
                while desired > current_balance and units > 1:
                    units -= 1
                    desired = unit * units
            else:
                idx = settings.get("custom_index", 0)
                if idx >= len(bet_sizes):
                    idx = len(bet_sizes) - 1
                desired = bet_sizes[idx]

            # 50% MAX BET GUARD CHECK IN AUTO BET
            if not should_skip and settings.get("max_50_percent_guard", False):
                max_allowed_50 = current_balance * 0.5
                if desired > max_allowed_50:
                    should_skip = True
                    skip_reason = f"🛡 50% Max Guard ({desired:,} > {int(max_allowed_50):,} Ks)"

            # Handle skip
            if should_skip and skip_reason:
                if user_id not in auto_user_skipped_bets:
                    auto_user_skipped_bets[user_id] = {}
                skip_msg = auto_format_bet_message(
                    str(current_issue), ch, 0, strat_disp, result_str=f"Skip ({skip_reason})"
                )
                sent_skip = await context.bot.send_message(chat_id=chat_id, text=skip_msg)
                auto_user_skipped_bets[user_id][current_issue] = [ch, settings.get("virtual_mode", False), skip_reason, sent_skip.message_id, strat_disp]
                auto_user_skip_result_wait[user_id] = current_issue
                wait_attempts = 0
                while wait_attempts < 60 and settings["running"]:
                    await asyncio.sleep(1)
                    if user_id not in auto_user_skip_result_wait or auto_user_skip_result_wait[user_id] != current_issue:
                        break
                    wait_attempts += 1
                if user_id in auto_user_skip_result_wait and auto_user_skip_result_wait[user_id] == current_issue:
                    auto_user_skip_result_wait.pop(user_id, None)
                continue

            if desired > current_balance:
                await context.bot.send_message(chat_id=chat_id, text=f"Insufficient balance: need {desired}, have {current_balance}. Stopping.")
                settings["running"] = False
                break

            auto_user_waiting_for_result[user_id] = True
            settings["last_issue"] = current_issue

            bet_msg = auto_format_bet_message(str(current_issue), ch, desired, strat_disp, result_str="Waiting.....")

            if settings.get("virtual_mode"):
                sent_bet_msg = await context.bot.send_message(chat_id=chat_id, text=bet_msg)
                if user_id not in auto_user_pending_bets:
                    auto_user_pending_bets[user_id] = {}
                auto_user_pending_bets[user_id][current_issue] = (ch, desired, True, False, False, sent_bet_msg.message_id, strat_disp)
                if user_id not in auto_user_bet_history:
                    auto_user_bet_history[user_id] = []
                auto_user_bet_history[user_id].append({
                    "period": str(current_issue),
                    "side": ch,
                    "amount": desired,
                    "strategy": strat_disp,
                    "outcome": None,
                    "number": None,
                })
                await auto_deduct_bet_allowance(context.bot, user_id, desired)
            else:
                bet_resp = await auto_place_bet_request(session, current_issue, select_type, desired, game_type, user_id)
                if isinstance(bet_resp, dict) and (bet_resp.get("error") or bet_resp.get("code") != 0):
                    error_msg = bet_resp.get("msg", bet_resp.get("error", "Unknown error"))
                    await context.bot.send_message(chat_id=chat_id, text=f"Bet error: {error_msg}. Retrying later.")
                    auto_user_waiting_for_result[user_id] = False
                    await asyncio.sleep(5)
                    continue
                sent_bet_msg = await context.bot.send_message(chat_id=chat_id, text=bet_msg)
                if user_id not in auto_user_pending_bets:
                    auto_user_pending_bets[user_id] = {}
                auto_user_pending_bets[user_id][current_issue] = (ch, desired, False, False, False, sent_bet_msg.message_id, strat_disp)
                if user_id not in auto_user_bet_history:
                    auto_user_bet_history[user_id] = []
                auto_user_bet_history[user_id].append({
                    "period": str(current_issue),
                    "side": ch,
                    "amount": desired,
                    "strategy": strat_disp,
                    "outcome": None,
                    "number": None,
                })
                await auto_deduct_bet_allowance(context.bot, user_id, desired)

            if strategy == "BS_ORDER":
                settings["pattern_index"] = (settings.get("pattern_index", 0) + 1) % len(settings.get("pattern", "BS"))

            wait_attempts = 0
            while auto_user_waiting_for_result.get(user_id, False) and wait_attempts < 60:
                await asyncio.sleep(1)
                wait_attempts += 1
            if wait_attempts >= 60:
                auto_user_waiting_for_result[user_id] = False

            await asyncio.sleep(1)

    except asyncio.CancelledError:
        logger.info(f"Auto betting cancelled for user {user_id}")
    except Exception as e:
        logger.error(f"Auto betting error for user {user_id}: {e}")
        await context.bot.send_message(chat_id=chat_id, text=f"Auto betting error: {e}. Stopping.")
    finally:
        settings["running"] = False
        auto_user_waiting_for_result.pop(user_id, None)
        auto_user_should_skip_next.pop(user_id, None)
        auto_user_sl_skip_waiting_for_win.pop(user_id, None)
        auto_user_delay_until.pop(user_id, None)
        auto_user_last_processed_period.pop(user_id, None)

        profit = auto_user_stats.get(user_id, {}).get("profit", 0)
        game_id = auto_user_game_info.get(user_id, {}).get("user_id", "")
        if settings.get("virtual_mode"):
            final_bal = auto_user_stats[user_id].get("virtual_balance", VIRTUAL_BALANCE)
        else:
            final_bal = await auto_get_balance(session, user_id) if session else None
            if final_bal is None:
                final_bal = 0.0
        sign = "+" if profit > 0 else ("-" if profit < 0 else "")
        stop_msg = (
            f"ID: <code>{game_id}</code>\n"
            f"Balance: {final_bal:.2f} Ks\n"
            f"Profit: {sign}{abs(profit):.2f}\n"
            f"Bot Stopped🛑"
        )
        await context.bot.send_message(chat_id=chat_id, text=stop_msg, parse_mode=ParseMode.HTML)
        auto_user_stop_initiated.pop(user_id, None)

# ================= AUTO MODE BACKGROUND TASKS =================
async def auto_win_lose_checker(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Auto win/lose checker started")
    while True:
        try:
            for user_id, session in list(auto_user_sessions.items()):
                if not session:
                    continue
                if user_id in auto_user_session_expiry:
                    cur = int(time.time() * 1000)
                    if cur > auto_user_session_expiry[user_id]:
                        if user_id in auto_user_login_credentials:
                            cred = auto_user_login_credentials[user_id]
                            phone, pwd = cred.get("phone"), cred.get("password")
                            if phone and pwd:
                                login_res, new_session = auto_login_request(phone, pwd)
                                if new_session:
                                    auto_user_sessions[user_id] = new_session
                                    session = new_session
                                    auto_user_session_expiry[user_id] = cur + SESSION_EXPIRY_TIME
                                else:
                                    continue
                            else:
                                continue
                        else:
                            continue

                settings = auto_user_settings.get(user_id, {})
                game_type = settings.get("game_type", "WINGO")
                data = []
                if game_type == "WINGO":
                    res = auto_get_noaverage_emerd_list_request(session)
                    if isinstance(res, dict) and res.get("code") == 0:
                        data = res.get("data", {}).get("list", [])
                    for iss, dig in WINGO_LIVE_RESULTS[-30:]:
                        if not any(str(x.get("issueNumber", "")) == str(iss) for x in data):
                            data.append({"issueNumber": str(iss), "number": str(dig)})
                else:
                    res = auto_get_game_issue_request(session, game_type)
                    if isinstance(res, dict) and res.get("code") == 0:
                        if res.get("data") and res["data"].get("settled"):
                            data = [res["data"]["settled"]]
                    list_res = auto_get_trx_noaverage_emerd_list_request(session)
                    if isinstance(list_res, dict) and list_res.get("code") == 0:
                        for item in list_res.get("data", {}).get("list", []):
                            if not any(str(x.get("issueNumber", "")) == str(item.get("issueNumber", "")) for x in data):
                                data.append(item)
                    for iss, dig in TRX_LIVE_RESULTS[-30:]:
                        if not any(str(x.get("issueNumber", "")) == str(iss) for x in data):
                            data.append({"issueNumber": str(iss), "number": str(dig)})

                if user_id in auto_user_pending_bets:
                    for period, bet_info in list(auto_user_pending_bets[user_id].items()):
                        settled = next((item for item in data if str(item.get("issueNumber", "")) == str(period)), None)
                        if settled:
                            bet_type = bet_info[0]
                            amount = bet_info[1]
                            is_virtual = bet_info[2]
                            is_manual = bet_info[3] if len(bet_info) >= 4 else False
                            is_plan_step = bet_info[4] if len(bet_info) >= 5 else False
                            bet_msg_id = bet_info[5] if len(bet_info) >= 6 else None
                            strat_used = bet_info[6] if len(bet_info) >= 7 else SIGNAL_STRATEGY_NAMES.get(settings.get("strategy", ""), settings.get("strategy", ""))

                            number = int(settled.get("number", "0")) % 10
                            big_small = "B" if number >= 5 else "S"
                            is_win = (bet_type == "B" and big_small == "B") or (bet_type == "S" and big_small == "S")
                            outcome_badge = WIN if is_win else LOSE

                            if not is_manual:
                                if not is_win:
                                    settings["anti_tilt_loss_count"] = int(settings.get("anti_tilt_loss_count", 0)) + 1
                                    tilt_limit = max(1, int(settings.get("anti_tilt_losses", 3)))
                                    if settings.get("anti_tilt_enabled", False) and settings["anti_tilt_loss_count"] >= tilt_limit:
                                        wait_mins = int(settings.get("anti_tilt_wait_mins", 3))
                                        auto_user_delay_until[user_id] = int(time.time() * 1000) + (wait_mins * 60 * 1000)
                                        settings["anti_tilt_loss_count"] = 0
                                        try:
                                            await context.bot.send_message(
                                                chat_id=user_id,
                                                text=(
                                                    f"🛡️ <b>ANTI-TILT COOLDOWN ACTIVATED</b>\n"
                                                    f"━━━━━━━━━━━━━━━━━━━━\n"
                                                    f"💥 {tilt_limit} ကြိမ်ဆက်တိုက်ရှုံးသွားပါသဖြင့် Market ငြိမ်သွားစေရန် <b>{wait_mins} မိနစ်</b> ခဏရပ်နားပါမည်။\n"
                                                    f"⏳ အချိန်ပြည့်ပါက အလိုအလျောက် ပြန်စပေးပါမည်။\n"
                                                    f"━━━━━━━━━━━━━━━━━━━━"
                                                ),
                                                parse_mode=ParseMode.HTML
                                            )
                                        except Exception as e:
                                            logger.error(f"Anti-tilt alert error: {e}")
                                else:
                                    settings["anti_tilt_loss_count"] = 0

                                entry_layer = settings.get("entry_layer", 1)
                                tracking = settings.get("entry_layer_tracking", {})
                                if entry_layer > 1:
                                    if tracking.get("in_real_bet_mode", False):
                                        if is_win:
                                            tracking["in_real_bet_mode"] = False
                                            tracking["consecutive_losses"] = 0
                                    else:
                                        if not is_win:
                                            tracking["consecutive_losses"] = tracking.get("consecutive_losses", 0) + 1
                                        else:
                                            tracking["consecutive_losses"] = 0
                                    auto_save_user_settings()

                                for lst in [auto_user_all_results, auto_user_last_10_results, auto_user_ai_last_10_results]:
                                    if user_id not in lst:
                                        lst[user_id] = []
                                    lst[user_id].append(big_small)
                                    if len(lst[user_id]) > 500:
                                        lst[user_id] = lst[user_id][-500:]
                                    if len(lst[user_id]) > 10 and lst is not auto_user_all_results:
                                        lst[user_id] = lst[user_id][-10:]

                                if user_id not in auto_user_last_numbers:
                                    auto_user_last_numbers[user_id] = []
                                auto_user_last_numbers[user_id].append(str(number))
                                if len(auto_user_last_numbers[user_id]) > 500:
                                    auto_user_last_numbers[user_id] = auto_user_last_numbers[user_id][-500:]

                                if "trend_state" in settings:
                                    settings["trend_state"]["last_result"] = big_small
                                if "alternate_state" in settings:
                                    settings["alternate_state"]["last_result"] = big_small
                                if "leo_state" in settings:
                                    settings["leo_state"]["last_result"] = big_small
                                if "dream_state" in settings:
                                    d_pats = auto_load_dream_patterns()
                                    pat = d_pats.get(str(number), "BSBSBSBSBS")
                                    if settings["dream_state"].get("first_bet"):
                                        settings["dream_state"] = {"first_bet": False, "current_pattern": pat, "current_index": 0}
                                    else:
                                        settings["dream_state"]["current_index"] = settings["dream_state"].get("current_index", 0) + 1
                                        if settings["dream_state"]["current_index"] >= len(settings["dream_state"].get("current_pattern", "")):
                                            settings["dream_state"] = {"first_bet": False, "current_pattern": pat, "current_index": 0}
                                if "beatrix_state" in settings and number == 7:
                                    settings["beatrix_state"] = {"waiting_for_seven": False, "last_period_with_seven": period}

                                if not is_win:
                                    settings["consecutive_losses"] = settings.get("consecutive_losses", 0) + 1
                                else:
                                    settings["consecutive_losses"] = 0
                                    if user_id in auto_user_sl_skip_waiting_for_win:
                                        auto_user_sl_skip_waiting_for_win.pop(user_id, None)

                                if settings.get("betting_strategy") == "Martingale":
                                    if is_win:
                                        settings["martin_index"] = 0
                                    else:
                                        settings["martin_index"] = min(settings.get("martin_index", 0) + 1, len(settings.get("bet_sizes", [100])) - 1)
                                elif settings.get("betting_strategy") == "Anti-Martingale":
                                    if is_win:
                                        settings["martin_index"] = min(settings.get("martin_index", 0) + 1, len(settings.get("bet_sizes", [100])) - 1)
                                    else:
                                        settings["martin_index"] = 0
                                elif settings.get("betting_strategy") == "D'Alembert":
                                    if is_win:
                                        settings["dalembert_units"] = max(1, settings.get("dalembert_units", 1) - 1)
                                    else:
                                        settings["dalembert_units"] = settings.get("dalembert_units", 1) + 1
                                elif settings.get("betting_strategy") == "Custom":
                                    if is_win:
                                        idx = settings.get("custom_index", 0)
                                        settings["custom_index"] = max(0, idx - 1)
                                    else:
                                        idx = settings.get("custom_index", 0)
                                        max_idx = len(settings.get("bet_sizes", [100])) - 1
                                        settings["custom_index"] = min(idx + 1, max_idx)

                            if user_id not in auto_user_stats:
                                auto_user_stats[user_id] = {"virtual_balance": VIRTUAL_BALANCE, "profit": 0.0}

                            if is_virtual:
                                if is_win:
                                    auto_user_stats[user_id]["virtual_balance"] = auto_user_stats[user_id].get("virtual_balance", VIRTUAL_BALANCE) + amount * 0.96
                                else:
                                    auto_user_stats[user_id]["virtual_balance"] = auto_user_stats[user_id].get("virtual_balance", VIRTUAL_BALANCE) - amount
                                profit_change = amount * 0.96 if is_win else -amount
                                auto_user_stats[user_id]["profit"] = auto_user_stats[user_id].get("profit", 0) + profit_change
                            else:
                                profit_change = amount * 0.96 if is_win else -amount
                                auto_user_stats[user_id]["profit"] = auto_user_stats[user_id].get("profit", 0) + profit_change
                                await auto_get_balance(session, user_id)

                            total_profit = auto_user_stats[user_id]["profit"]
                            res_status = f"✅ WIN ({number})" if is_win else f"⭕ LOSE ({number})"

                            edited_message = auto_format_bet_message(
                                str(period),
                                bet_type,
                                amount,
                                strat_used if not is_manual else "Manual",
                                result_str=res_status,
                                profit=total_profit
                            )

                            await signal_edit_or_send_result(context.bot, user_id, bet_msg_id, edited_message)
                            await signal_maybe_send_sticker(context.bot, user_id, outcome_badge, enable=True, mode="auto")

                            del auto_user_pending_bets[user_id][period]
                            if not auto_user_pending_bets[user_id]:
                                del auto_user_pending_bets[user_id]

                            if not is_manual:
                                if user_id in auto_user_bet_history:
                                    for rec in reversed(auto_user_bet_history[user_id]):
                                        if str(rec.get("period")) == str(period) and rec.get("outcome") is None:
                                            rec["outcome"] = outcome_badge
                                            rec["number"] = number
                                            break
                                    if len(auto_user_bet_history[user_id]) > 200:
                                        auto_user_bet_history[user_id] = auto_user_bet_history[user_id][-200:]

                                if is_win and settings.get("auto_history_on_win", True):
                                    hist_txt = auto_build_bet_history_text(user_id, is_manual=False)
                                    await context.bot.send_message(
                                        chat_id=user_id,
                                        text=signal_pre_block(hist_txt),
                                        parse_mode=ParseMode.HTML
                                    )

                                await auto_check_and_apply_autoswitch(context.bot, user_id, settings, is_win=is_win)
                                if not auto_user_delay_until.get(user_id) or auto_user_delay_until[user_id] < int(time.time() * 1000) + DELAY_AFTER_RESULT:
                                    auto_user_delay_until[user_id] = int(time.time() * 1000) + DELAY_AFTER_RESULT
                                auto_user_waiting_for_result[user_id] = False
                            else:
                                plan = settings.get("manual_plan_sizes") or [100, 300, 900, 2700]
                                if is_plan_step:
                                    if is_win:
                                        settings["manual_plan_index"] = 0
                                    else:
                                        cur_idx = int(settings.get("manual_plan_index", 0))
                                        settings["manual_plan_index"] = min(cur_idx + 1, len(plan) - 1)
                                    auto_save_user_settings()

                                if user_id in auto_user_manual_bet_history:
                                    for item in reversed(auto_user_manual_bet_history[user_id]):
                                        if str(item.get("period")) == str(period) and item.get("outcome") is None:
                                            item["outcome"] = outcome_badge
                                            item["number"] = number
                                            break
                                    if len(auto_user_manual_bet_history[user_id]) > 200:
                                        auto_user_manual_bet_history[user_id] = auto_user_manual_bet_history[user_id][-200:]

                                header_mid = settings.get("manual_header_msg_id")
                                if header_mid:
                                    next_issue, latest_bal, g_type, is_virt = await auto_get_current_period_and_balance(user_id)
                                    plan_str = "-".join(str(x) for x in plan)
                                    mode_lbl = "💵 Real" if not is_virt else "🖥 Virtual"
                                    style_lbl = "Auto Step" if settings.get("manual_auto_step_enabled", False) else "Custom"
                                    tot_prof = auto_user_stats.get(user_id, {}).get("profit", 0.0)
                                    if settings.get("bet_allowance_enabled"):
                                        allow_str = f"{int(settings.get('bet_allowance_remaining', 0)):,} / {int(settings.get('bet_allowance_initial', 0)):,} Ks"
                                    else:
                                        allow_str = "OFF"
                                    g50_str = "🟢 ON" if settings.get("max_50_percent_guard") else "🔴 OFF"
                                    updated_card = auto_build_manual_bet_card(
                                        g_type, next_issue, latest_bal, tot_prof, plan_str, mode_lbl, style_lbl, allow_str, g50_str
                                    )
                                    try:
                                        await context.bot.edit_message_text(
                                            chat_id=user_id,
                                            message_id=header_mid,
                                            text=updated_card,
                                            parse_mode=ParseMode.HTML
                                        )
                                    except Exception:
                                        pass

                # Check skipped bets
                if user_id in auto_user_skipped_bets:
                    for period, bet_info in list(auto_user_skipped_bets[user_id].items()):
                        settled = next((item for item in data if str(item.get("issueNumber", "")) == str(period)), None)
                        if settled:
                            bet_type = bet_info[0]
                            skip_reason = bet_info[2]
                            skip_msg_id = bet_info[3] if len(bet_info) >= 4 else None
                            strat_used = bet_info[4] if len(bet_info) >= 5 else ""

                            number = int(settled.get("number", "0")) % 10
                            big_small = "B" if number >= 5 else "S"
                            is_win = (bet_type == "B" and big_small == "B") or (bet_type == "S" and big_small == "S")

                            entry_layer = settings.get("entry_layer", 1)
                            if entry_layer > 1 and "Entry Layer" in skip_reason:
                                tracking = settings.get("entry_layer_tracking", {})
                                if not is_win and tracking.get("consecutive_losses", 0) < (entry_layer - 1):
                                    tracking["consecutive_losses"] = tracking.get("consecutive_losses", 0) + 1

                                if tracking.get("consecutive_losses", 0) >= (entry_layer - 1) and not tracking.get("in_real_bet_mode", False):
                                    tracking["in_real_bet_mode"] = True
                                auto_save_user_settings()

                            if is_win and user_id in auto_user_sl_skip_waiting_for_win:
                                auto_user_sl_skip_waiting_for_win.pop(user_id, None)
                                settings["consecutive_losses"] = 0

                            res_txt = f"SKIP WIN✅({number})" if is_win else f"SKIP LOSE❌({number})"
                            message = auto_format_bet_message(str(period), bet_type, 0, strat_used, result_str=res_txt)
                            await signal_edit_or_send_result(context.bot, user_id, skip_msg_id, message)
                            del auto_user_skipped_bets[user_id][period]
                            if not auto_user_skipped_bets[user_id]:
                                del auto_user_skipped_bets[user_id]

            await asyncio.sleep(WIN_LOSE_CHECK_INTERVAL)
        except Exception as e:
            logger.error(f"Auto win/lose checker error: {e}")
            await asyncio.sleep(10)

async def auto_continuous_signal_checker(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Auto signal & smart opportunity checker started")
    while True:
        try:
            cur_ms = int(time.time() * 1000)
            for cid in list(channel_signals.keys()):
                if cur_ms - channel_signals[cid].get("receivedAt", 0) > CHANNEL_SIGNAL_EXPIRY_TIME:
                    channel_signals.pop(cid, None)

            for uid, settings in list(auto_user_settings.items()):
                if user_mode.get(uid) != "auto" or not settings.get("smart_alert_enabled", True):
                    continue
                if uid not in auto_user_sessions:
                    continue
                game_type = settings.get("game_type", "WINGO")
                hist = WINGO_LIVE_RESULTS if game_type == "WINGO" else TRX_LIVE_RESULTS
                if not hist:
                    continue
                latest_period = hist[-1][0]
                if auto_user_last_smart_alert_period.get(uid) == latest_period:
                    continue
                digits = [d for _, d in hist]
                analysis = analyze_ai_trt_pro(digits)
                if analysis["confidence"] >= 76 and ("Dragon" in analysis["trend_name"] or analysis.get("overdue_ago", 0) >= 20):
                    auto_user_last_smart_alert_period[uid] = latest_period
                    alert_card = build_smart_alert_card(analysis, game_type)
                    try:
                        await context.bot.send_message(chat_id=uid, text=alert_card, parse_mode=ParseMode.HTML)
                    except Exception:
                        pass

            await asyncio.sleep(8)
        except Exception as e:
            logger.error(f"Auto signal checker error: {e}")
            await asyncio.sleep(5)

# ================= AUTO MODE KEYBOARDS =================
def auto_make_login_keyboard():
    return ReplyKeyboardMarkup(
        [["🔐 Login"], ["⬅ Back"]],
        resize_keyboard=True, one_time_keyboard=False
    )

def auto_make_main_keyboard(logged_in: bool = False, user_id: int = None):
    if not logged_in:
        return auto_make_login_keyboard()
    settings = auto_user_settings.get(user_id, {}) if user_id else {}
    g50_lbl = "🛡 50% Guard: ON" if settings.get("max_50_percent_guard", False) else "🛡 50% Guard: OFF"
    return ReplyKeyboardMarkup(
        [
            ["▶️ Start", "🛑 Stop"],
            ["🎲 Manual Bet", "📊 Info"],
            ["🔄 Refresh", "🎮 WINGO/TRX"],
            ["🎯 Strategy", "🏆 Leaderboard"],
            ["🔄 Auto Switch", "🛡️ Anti-Tilt"],
            ["💰 Bet_Size", "💳 Bet Allowance"],
            ["📈 Anti/Martingale", g50_lbl],
            ["🎯 Profit Target", "🚫 Stop Loss Limit"],
            ["🎰 Entry Layer", "🛡️ Bet_SL"],
            ["🖥️ Virtual/Real Mode", "🚨 Smart Alert"],
            ["📋 Bet History", "📜 History"],
            ["🧩 Sticker", "🎮 Game ID List"],
            ["📡 Signal"],
        ],
        resize_keyboard=True, one_time_keyboard=False
    )

def auto_make_manual_reply_keyboard(settings: dict):
    plan_amt = auto_get_manual_plan_current_amount(settings)
    auto_on = settings.get("manual_auto_step_enabled", False)
    auto_label = f"⚡ Auto Step: ON ({plan_amt})" if auto_on else f"⚡ Auto Step: OFF ({plan_amt})"
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("🔵 BIG"), KeyboardButton("🔴 SMALL")],
            [KeyboardButton("Strategy 💡"), KeyboardButton(auto_label)],
            [KeyboardButton("📊 Set Plan"), KeyboardButton("📊 Info")],
            [KeyboardButton("📋 Bet History"), KeyboardButton("📜 History")],
            [KeyboardButton("🔄 Refresh"), KeyboardButton("⬅ Back")],
        ],
        resize_keyboard=True, one_time_keyboard=False
    )

def auto_make_manual_amount_keyboard(settings: dict):
    plan = settings.get("manual_plan_sizes") or [100, 300, 900, 2700]
    triple_amt = auto_get_manual_plan_3x_button_amount(settings)
    quick_row = [KeyboardButton(f"📌 Plan ({triple_amt})")]
    for val in plan[:3]:
        if val != triple_amt:
            quick_row.append(KeyboardButton(str(val)))
    return ReplyKeyboardMarkup(
        [
            quick_row,
            [KeyboardButton("100"), KeyboardButton("500"), KeyboardButton("1000"), KeyboardButton("5000")],
            [KeyboardButton("⬅ Back")],
        ],
        resize_keyboard=True, one_time_keyboard=False
    )

def auto_make_game_type_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("WINGO", callback_data="auto_game_type:WINGO")],
        [InlineKeyboardButton("TRX", callback_data="auto_game_type:TRX")]
    ])

def auto_make_strategy_keyboard(user_id: int = None, is_manual_panel: bool = False):
    settings = auto_user_settings.get(user_id, {}) if user_id else {}
    game_type = settings.get("game_type", "TRX")
    cb_prefix = "manual_strat:" if is_manual_panel else "auto_strategy:"

    base_strategies = [
        ("🧠 AI TRT PRO", f"{cb_prefix}AI_TRT"),
        ("📈 TREND_FOLLOW", f"{cb_prefix}TREND_FOLLOW"),
        ("🔄 ALTERNATE", f"{cb_prefix}ALTERNATE"),
        ("🤖 AI_PREDICTION", f"{cb_prefix}AI_PREDICTION"),
        ("💭 DREAM", f"{cb_prefix}DREAM"),
        ("🌙 BABIO", f"{cb_prefix}BABIO"),
        ("🦁 LEO", f"{cb_prefix}LEO"),
        ("🚬 ALINKAR", f"{cb_prefix}ALINKAR"),
        ("🐰 MAY BARANI", f"{cb_prefix}MAY_BARANI"),
    ]
    if not is_manual_panel:
        base_strategies.insert(1, ("📡 CHANNEL SIGNAL", "auto_strategy:CHANNEL_SIGNAL"))
        base_strategies.append(("📜 BS-Order", "auto_strategy:BS_ORDER"))

    if game_type == "WINGO":
        extra = [("👑 BEATRIX", f"{cb_prefix}BEATRIX")]
    else:
        extra = [("🔮 LYZO", f"{cb_prefix}LYZO")]

    all_strategies = base_strategies + extra
    buttons = []
    for i in range(0, len(all_strategies), 2):
        row = []
        for j in range(2):
            if i+j < len(all_strategies):
                label, cb = all_strategies[i+j]
                row.append(InlineKeyboardButton(label, callback_data=cb))
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)

def auto_make_betting_strategy_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Anti-Martingale", callback_data="auto_betting_strategy:Anti-Martingale")],
        [InlineKeyboardButton("Martingale", callback_data="auto_betting_strategy:Martingale")],
        [InlineKeyboardButton("D'Alembert", callback_data="auto_betting_strategy:D'Alembert")]
    ])

def auto_make_mode_selection_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🖥️ Virtual Mode", callback_data="auto_mode:virtual")],
        [InlineKeyboardButton("💵 Real Mode", callback_data="auto_mode:real")]
    ])

def auto_make_entry_layer_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Entry Layer 1", callback_data="auto_entry_layer:1")],
        [InlineKeyboardButton("Entry Layer 2", callback_data="auto_entry_layer:2")],
        [InlineKeyboardButton("Entry Layer 3", callback_data="auto_entry_layer:3")],
        [InlineKeyboardButton("Entry Layer 4", callback_data="auto_entry_layer:4")],
        [InlineKeyboardButton("Entry Layer 5", callback_data="auto_entry_layer:5")],
        [InlineKeyboardButton("Entry Layer 6", callback_data="auto_entry_layer:6")],
        [InlineKeyboardButton("Entry Layer 7", callback_data="auto_entry_layer:7")],
        [InlineKeyboardButton("Entry Layer 8", callback_data="auto_entry_layer:8")]
    ])

def auto_make_sl_layer_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("0 (disable)", callback_data="auto_sl_layer:0")],
        [InlineKeyboardButton("1", callback_data="auto_sl_layer:1"), InlineKeyboardButton("2", callback_data="auto_sl_layer:2"), InlineKeyboardButton("3", callback_data="auto_sl_layer:3")],
        [InlineKeyboardButton("4", callback_data="auto_sl_layer:4"), InlineKeyboardButton("5", callback_data="auto_sl_layer:5"), InlineKeyboardButton("6", callback_data="auto_sl_layer:6")],
        [InlineKeyboardButton("7", callback_data="auto_sl_layer:7"), InlineKeyboardButton("8", callback_data="auto_sl_layer:8")]
    ])

async def auto_send_manual_bet_screen(update: Update, user_id: int, reset_profit: bool = False):
    settings = auto_user_settings.get(user_id, auto_get_default_user_settings())
    settings["manual_mode_active"] = True
    if reset_profit:
        if user_id not in auto_user_stats:
            auto_user_stats[user_id] = {"virtual_balance": VIRTUAL_BALANCE, "profit": 0.0}
        auto_user_stats[user_id]["profit"] = 0.0

    plan = settings.get("manual_plan_sizes") or [100, 300, 900, 2700]
    plan_str = "-".join(str(x) for x in plan)
    auto_on = settings.get("manual_auto_step_enabled", False)

    current_issue, bal, game_type, is_virtual = await auto_get_current_period_and_balance(user_id)
    profit = auto_user_stats.get(user_id, {}).get("profit", 0.0)
    mode_label = "🖥 Virtual" if is_virtual else "💵 Real"
    style_label = "Auto Step" if auto_on else "Custom"
    if settings.get("bet_allowance_enabled"):
        allow_str = f"{int(settings.get('bet_allowance_remaining', 0)):,} / {int(settings.get('bet_allowance_initial', 0)):,} Ks"
    else:
        allow_str = "OFF"
    g50_str = "🟢 ON" if settings.get("max_50_percent_guard") else "🔴 OFF"

    prompt_text = auto_build_manual_bet_card(game_type, current_issue, bal, profit, plan_str, mode_label, style_label, allow_str, g50_str)
    sent_header = await update.message.reply_text(
        prompt_text,
        parse_mode=ParseMode.HTML,
        reply_markup=auto_make_manual_reply_keyboard(settings)
    )
    settings["manual_header_msg_id"] = sent_header.message_id

async def auto_execute_manual_bet(message_obj, user_id: int, side: str, bet_amount: int, is_plan_step: bool):
    settings = auto_user_settings.get(user_id, auto_get_default_user_settings())
    session = auto_user_sessions.get(user_id)
    current_issue, current_balance, game_type, is_virtual = await auto_get_current_period_and_balance(user_id)

    # 50% MAX BET GUARD CHECK IN MANUAL BET
    if settings.get("max_50_percent_guard", False):
        max_50_amt = int(current_balance * 0.5)
        if bet_amount > max_50_amt:
            await message_obj.reply_text(
                f"🛡 <b>50% MAX BET GUARD ACTIVE</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"❌ လက်ရှိ Balance ရဲ့ 50% ထက်ကျော်ပြီး တစ်ခါတည်း ထိုးခွင့်မပြုပါ!\n"
                f"💰 လက်ရှိ Balance : <b>{current_balance:,.2f} MMK</b>\n"
                f"🔒 အများဆုံးထိုးနိုင်ငွေ (50%) : <b>{max_50_amt:,} Ks</b>\n"
                f"💸 သင်ထိုးလိုသောငွေ : <b>{bet_amount:,} Ks</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=auto_make_manual_reply_keyboard(settings)
            )
            return

    if bet_amount > current_balance:
        await message_obj.reply_text(
            f"❌ လက်ကျန်ငွေ မလုံလောက်ပါ!\n"
            f"လိုအပ်ငွေ: {bet_amount} MMK\n"
            f"လက်ရှိငွေ: {current_balance:.2f} MMK",
            reply_markup=auto_make_manual_reply_keyboard(settings)
        )
        return

    if current_issue in ("Unknown", "", "None"):
        await message_obj.reply_text(
            "❌ Period နံပါတ် ရယူ၍မရပါ။ 🔄 Refresh နှိပ်ပြီး ပြန်ကြိုးစားပါ။",
            reply_markup=auto_make_manual_reply_keyboard(settings)
        )
        return

    if user_id in auto_user_pending_bets and current_issue in auto_user_pending_bets[user_id]:
        await message_obj.reply_text(
            f"⚠️ Period <code>{current_issue}</code> အတွက် Bet တင်ထားပြီးသား ဖြစ်နေပါသည်။ ရလဒ်ထွက်သည်အထိ ခဏစောင့်ပါ။",
            parse_mode=ParseMode.HTML,
            reply_markup=auto_make_manual_reply_keyboard(settings)
        )
        return

    select_type = auto_get_select_map(game_type).get(side)
    if not is_virtual:
        bet_resp = await auto_place_bet_request(session, current_issue, select_type, bet_amount, game_type, user_id)
        if isinstance(bet_resp, dict) and (bet_resp.get("error") or bet_resp.get("code") != 0):
            error_msg = bet_resp.get("msg", bet_resp.get("error", "Unknown error"))
            await message_obj.reply_text(
                f"❌ Manual Bet မအောင်မြင်ပါ: {error_msg}",
                reply_markup=auto_make_manual_reply_keyboard(settings)
            )
            return

    settings["manual_last_bet_amount"] = int(bet_amount)
    auto_save_user_settings()

    bet_msg = auto_format_bet_message(str(current_issue), side, bet_amount, "Manual", result_str="Waiting.....")
    sent_msg = await message_obj.reply_text(bet_msg, reply_markup=auto_make_manual_reply_keyboard(settings))

    if user_id not in auto_user_pending_bets:
        auto_user_pending_bets[user_id] = {}
    auto_user_pending_bets[user_id][current_issue] = (side, bet_amount, is_virtual, True, is_plan_step, sent_msg.message_id, "Manual")

    if user_id not in auto_user_manual_bet_history:
        auto_user_manual_bet_history[user_id] = []
    auto_user_manual_bet_history[user_id].append({
        "period": current_issue,
        "game": game_type,
        "side": side,
        "amount": bet_amount,
        "virtual": is_virtual,
        "outcome": None,
        "number": None,
        "time": int(time.time())
    })

    await auto_deduct_bet_allowance(message_obj.get_bot(), user_id, bet_amount)

# ================= AUTO MODE CALLBACK HANDLER =================
async def auto_callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    user_id = q.from_user.id
    data = q.data

    if not (data.startswith("auto_") or data.startswith("manual_")):
        return

    if user_mode.get(user_id) != "auto":
        await q.edit_message_text("Please switch to Auto Bet mode first.")
        return

    parts = data.split(":")
    action = parts[0]

    if action == "manual_strat":
        strat_key = parts[1]
        settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
        settings["strategy"] = strat_key
        auto_save_user_settings()

        game_type = settings.get("game_type", "WINGO")
        session = auto_user_sessions.get(user_id)
        current_issue, _, _, _ = await auto_get_current_period_and_balance(user_id)
        all_digits = fetch_all_digits_for_game(game_type, session)

        analysis = analyze_ai_trt_pro(
            all_digits,
            next_period=str(current_issue),
            allow_smart_skip=bool(settings.get("ai_trt_smart_skip", False))
        )
        strat_pred = await auto_compute_strategy_signal_for_user(user_id, strat_key, game_type, str(current_issue))
        strat_name = SIGNAL_STRATEGY_NAMES.get(strat_key, strat_key)
        side_icon = "🔵 BIG" if strat_pred == "B" else "🔴 SMALL"

        ai_msg = auto_format_ai_trt_card(
            game_type,
            str(current_issue),
            analysis,
            bool(settings.get("ai_trt_smart_skip", False)),
            strategy_name=strat_name,
            override_pred=strat_pred
        )
        follow_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"✅ Follow AI Bet ({side_icon})", callback_data=f"auto_aitrt:follow:{strat_pred}")],
            [InlineKeyboardButton(
                f"🛡 Smart Skip (<60%): {'🟢 ON' if settings.get('ai_trt_smart_skip') else '🔴 OFF'}",
                callback_data="auto_aitrt:toggle_skip_manual"
            )],
            [InlineKeyboardButton("🔄 Change Strategy", callback_data="manual_strat_menu:open")]
        ])
        await q.edit_message_text(ai_msg, parse_mode=ParseMode.HTML, reply_markup=follow_kb)
        return

    if action == "manual_strat_menu":
        await q.edit_message_text(
            "💡 <b>Select Strategy for Analysis &amp; Follow Bet:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=auto_make_strategy_keyboard(user_id, is_manual_panel=True)
        )
        return

    if action == "auto_game_type":
        game = parts[1]
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["game_type"] = game
        auto_save_user_settings()
        await q.edit_message_text(f"✅ Game type set to {game}")
        return

    elif action == "auto_strategy":
        strategy = parts[1]
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["strategy"] = strategy
        auto_user_settings[user_id]["target_channel_id"] = None
        auto_user_settings[user_id]["auto_switch_loss_counter"] = 0
        auto_save_user_settings()
        if strategy == "BS_ORDER":
            context.user_data["awaiting_bs_pattern"] = True
            await q.edit_message_text("Please enter your BS pattern (e.g., BSBSSBBS):")
        elif strategy == "CHANNEL_SIGNAL":
            await q.edit_message_text("Select a channel to copy signals from:", reply_markup=auto_make_channel_selection_keyboard())
        elif strategy == "AI_TRT":
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    f"🛡 Smart Skip (<60%): {'🟢 ON' if auto_user_settings[user_id].get('ai_trt_smart_skip') else '🔴 OFF'}",
                    callback_data="auto_aitrt:toggle_skip"
                )]
            ])
            await q.edit_message_text(
                "✅ Strategy set to <b>🧠 AI TRT PRO (All Live Rounds)</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=kb
            )
        else:
            await q.edit_message_text(f"✅ Strategy set to {strategy}")
        return

    elif action == "auto_lb":
        settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
        sub = parts[1] if len(parts) > 1 else ""
        game_type = settings.get("game_type", "WINGO")
        session = auto_user_sessions.get(user_id)
        digits = fetch_all_digits_for_game(game_type, session)
        if sub == "close":
            await q.edit_message_text("⬅ Closed Leaderboard.")
            return
        if sub == "toggle_autoselect":
            new_val = not bool(settings.get("leaderboard_auto_select", False))
            settings["leaderboard_auto_select"] = new_val
            if new_val:
                ranks = backtest_strategies_ranking(digits)
                if ranks:
                    top_key = ranks[0][0]
                    settings["strategy"] = top_key
                    auto_init_strategy_state(user_id, settings, top_key)
            auto_save_user_settings()
            await q.edit_message_text(
                build_leaderboard_card(digits, game_type, settings),
                parse_mode=ParseMode.HTML,
                reply_markup=build_leaderboard_keyboard(settings)
            )
            return
        if sub == "apply_top1":
            ranks = backtest_strategies_ranking(digits)
            if ranks:
                top_key, top_name, _ = ranks[0]
                settings["strategy"] = top_key
                auto_init_strategy_state(user_id, settings, top_key)
                auto_save_user_settings()
                await q.edit_message_text(
                    build_leaderboard_card(digits, game_type, settings),
                    parse_mode=ParseMode.HTML,
                    reply_markup=build_leaderboard_keyboard(settings)
                )
            return

    elif action == "auto_tilt":
        settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
        sub = parts[1] if len(parts) > 1 else ""
        if sub == "close":
            await q.edit_message_text("⬅ Closed Anti-Tilt Menu.")
            return
        if sub == "toggle":
            settings["anti_tilt_enabled"] = not bool(settings.get("anti_tilt_enabled", False))
            settings["anti_tilt_loss_count"] = 0
        elif sub == "loss" and len(parts) >= 3:
            settings["anti_tilt_losses"] = int(parts[2])
            settings["anti_tilt_loss_count"] = 0
        elif sub == "time" and len(parts) >= 3:
            settings["anti_tilt_wait_mins"] = int(parts[2])
        auto_save_user_settings()
        await q.edit_message_text(
            format_anti_tilt_text(settings),
            parse_mode=ParseMode.HTML,
            reply_markup=build_anti_tilt_keyboard(settings)
        )
        return

    elif action == "auto_alert":
        settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
        sub = parts[1] if len(parts) > 1 else ""
        if sub == "close":
            await q.edit_message_text("⬅ Closed Smart Alert.")
            return
        if sub == "toggle":
            settings["smart_alert_enabled"] = not bool(settings.get("smart_alert_enabled", True))
            auto_save_user_settings()
            await q.edit_message_reply_markup(reply_markup=build_smart_alert_keyboard(settings))
            return

    elif action == "auto_aitrt":
        sub = parts[1] if len(parts) > 1 else ""
        if sub == "toggle_skip":
            settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
            settings["ai_trt_smart_skip"] = not bool(settings.get("ai_trt_smart_skip", False))
            auto_save_user_settings()
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    f"🛡 Smart Skip (<60%): {'🟢 ON' if settings['ai_trt_smart_skip'] else '🔴 OFF'}",
                    callback_data="auto_aitrt:toggle_skip"
                )]
            ])
            await q.edit_message_text(
                "✅ Strategy set to <b>🧠 AI TRT PRO (All Live Rounds)</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=kb
            )
        elif sub == "toggle_skip_manual":
            settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
            settings["ai_trt_smart_skip"] = not bool(settings.get("ai_trt_smart_skip", False))
            auto_save_user_settings()
            game_type = settings.get("game_type", "WINGO")
            strat_key = settings.get("strategy", "AI_TRT")
            session = auto_user_sessions.get(user_id)
            current_issue, _, _, _ = await auto_get_current_period_and_balance(user_id)
            all_digits = fetch_all_digits_for_game(game_type, session)
            analysis = analyze_ai_trt_pro(
                all_digits,
                next_period=str(current_issue),
                allow_smart_skip=bool(settings.get("ai_trt_smart_skip", False))
            )
            strat_pred = await auto_compute_strategy_signal_for_user(user_id, strat_key, game_type, str(current_issue))
            strat_name = SIGNAL_STRATEGY_NAMES.get(strat_key, strat_key)
            side_icon = "🔵 BIG" if strat_pred == "B" else "🔴 SMALL"
            ai_msg = auto_format_ai_trt_card(
                game_type,
                str(current_issue),
                analysis,
                bool(settings.get("ai_trt_smart_skip", False)),
                strategy_name=strat_name,
                override_pred=strat_pred
            )
            follow_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"✅ Follow AI Bet ({side_icon})", callback_data=f"auto_aitrt:follow:{strat_pred}")],
                [InlineKeyboardButton(
                    f"🛡 Smart Skip (<60%): {'🟢 ON' if settings.get('ai_trt_smart_skip') else '🔴 OFF'}",
                    callback_data="auto_aitrt:toggle_skip_manual"
                )],
                [InlineKeyboardButton("🔄 Change Strategy", callback_data="manual_strat_menu:open")]
            ])
            await q.edit_message_text(ai_msg, parse_mode=ParseMode.HTML, reply_markup=follow_kb)
        elif sub == "follow" and len(parts) >= 3:
            side = parts[2]
            settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
            if settings.get("manual_auto_step_enabled", False):
                amt = auto_get_manual_plan_current_amount(settings)
                await auto_execute_manual_bet(q.message, user_id, side, amt, is_plan_step=True)
            else:
                side_lbl = "BIG 🔵" if side == "B" else "SMALL 🔴"
                context.user_data["awaiting_manual_bet_side"] = side
                await q.message.reply_text(
                    f"🎲 Strategy Follow: <b>{side_lbl}</b>\n\n💵 ဘယ်လောက်ထိုးမလဲ ရိုက်ထည့်ပါ (သို့) အောက်က ခလုတ်ကို နှိပ်ပါ:",
                    parse_mode=ParseMode.HTML,
                    reply_markup=auto_make_manual_amount_keyboard(settings)
                )
        return

    elif action in ("auto_hist", "manual_hist"):
        is_manual = (action == "manual_hist")
        settings = auto_user_settings.setdefault(user_id, auto_get_default_user_settings())
        sub = parts[1] if len(parts) > 1 else ""
        if sub == "close":
            await q.edit_message_text("⬅ Closed History Menu.")
            return
        if sub == "toggle" and not is_manual:
            settings["auto_history_on_win"] = not bool(settings.get("auto_history_on_win", True))
            auto_save_user_settings()
            await q.edit_message_reply_markup(reply_markup=auto_build_history_menu_keyboard(settings, is_manual=False))
            return
        if sub in ("view", "view_bet"):
            hist_txt = auto_build_bet_history_text(user_id, is_manual=is_manual)
            await q.message.reply_text(signal_pre_block(hist_txt), parse_mode=ParseMode.HTML)
            return
        if sub == "clear":
            if is_manual:
                auto_user_manual_bet_history[user_id] = []
            else:
                auto_user_bet_history[user_id] = []
            await q.answer("✅ Bet History cleared!", show_alert=True)
            return

    elif action == "auto_asw":
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        settings = auto_user_settings[user_id]
        sub = parts[1] if len(parts) > 1 else ""

        if sub == "close":
            await q.edit_message_text("⬅ Closed Auto Switch Menu.")
            return

        if sub == "main":
            await q.edit_message_text(
                auto_format_autoswitch_text(settings),
                parse_mode=ParseMode.HTML,
                reply_markup=auto_build_autoswitch_keyboard(settings)
            )
            return

        if sub == "toggle":
            new_val = not bool(settings.get("auto_switch_enabled", False))
            if new_val and not settings.get("auto_switch_strategies"):
                await q.answer("⚠️ အရင်ဆုံး Select Strategies ထဲမှာ Strategy များ ရွေးချယ်ပါ!", show_alert=True)
                return
            settings["auto_switch_enabled"] = new_val
            settings["auto_switch_loss_counter"] = 0
            if new_val and settings.get("auto_switch_strategies"):
                settings["strategy"] = settings["auto_switch_strategies"][0]
                settings["auto_switch_index"] = 1 % len(settings["auto_switch_strategies"])
                auto_init_strategy_state(user_id, settings, settings["strategy"])
            auto_save_user_settings()
            await q.edit_message_text(
                auto_format_autoswitch_text(settings),
                parse_mode=ParseMode.HTML,
                reply_markup=auto_build_autoswitch_keyboard(settings)
            )
            return

        if sub == "loss_menu":
            rows = []
            nums = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
            for i in range(0, len(nums), 5):
                rows.append([InlineKeyboardButton(f"{n}x", callback_data=f"auto_asw:set_loss:{n}") for n in nums[i:i+5]])
            rows.append([InlineKeyboardButton("⬅ Back", callback_data="auto_asw:main")])
            await q.edit_message_text(
                "💥 <b>ဘယ်နှစ်ကြိမ်ဆက်တိုက် ရှုံးရင် Strategy ပြောင်းမလဲ ရွေးပါ:</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(rows)
            )
            return

        if sub == "set_loss" and len(parts) >= 3:
            settings["auto_switch_loss_limit"] = int(parts[2])
            settings["auto_switch_loss_counter"] = 0
            auto_save_user_settings()
            await q.edit_message_text(
                auto_format_autoswitch_text(settings),
                parse_mode=ParseMode.HTML,
                reply_markup=auto_build_autoswitch_keyboard(settings)
            )
            return

        if sub == "strat_menu":
            seq = settings.get("auto_switch_strategies") or []
            items = list(AUTO_SWITCH_STRATEGIES.items())
            rows = []
            for i in range(0, len(items), 2):
                row = []
                for key, label in items[i:i+2]:
                    if key in seq:
                        idx_num = seq.index(key) + 1
                        btn_lbl = f"✅ #{idx_num} {label}"
                    else:
                        btn_lbl = label
                    row.append(InlineKeyboardButton(btn_lbl, callback_data=f"auto_asw:toggle_strat:{key}"))
                rows.append(row)
            rows.append([InlineKeyboardButton("✅ Done", callback_data="auto_asw:main")])
            seq_preview = " ➔ ".join(f"{i+1}.{AUTO_SWITCH_STRATEGIES.get(s, s)}" for i, s in enumerate(seq)) if seq else "(None)"
            await q.edit_message_text(
                f"📋 <b>ပြောင်းလဲမည့် Strategy များကို အစဉ်လိုက် နှိပ်ရွေးပါ:</b>\n\nSelected: <code>{seq_preview}</code>",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(rows)
            )
            return

        if sub == "toggle_strat" and len(parts) >= 3:
            skey = parts[2]
            seq = list(settings.get("auto_switch_strategies") or [])
            if skey in seq:
                seq.remove(skey)
            else:
                seq.append(skey)
            settings["auto_switch_strategies"] = seq
            if not seq:
                settings["auto_switch_enabled"] = False
            auto_save_user_settings()
            items = list(AUTO_SWITCH_STRATEGIES.items())
            rows = []
            for i in range(0, len(items), 2):
                row = []
                for key, label in items[i:i+2]:
                    if key in seq:
                        idx_num = seq.index(key) + 1
                        btn_lbl = f"✅ #{idx_num} {label}"
                    else:
                        btn_lbl = label
                    row.append(InlineKeyboardButton(btn_lbl, callback_data=f"auto_asw:toggle_strat:{key}"))
                rows.append(row)
            rows.append([InlineKeyboardButton("✅ Done", callback_data="auto_asw:main")])
            seq_preview = " ➔ ".join(f"{i+1}.{AUTO_SWITCH_STRATEGIES.get(s, s)}" for i, s in enumerate(seq)) if seq else "(None)"
            await q.edit_message_text(
                f"📋 <b>ပြောင်းလဲမည့် Strategy များကို အစဉ်လိုက် နှိပ်ရွေးပါ:</b>\n\nSelected: <code>{seq_preview}</code>",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(rows)
            )
            return

        if sub == "clear":
            settings["auto_switch_strategies"] = []
            settings["auto_switch_enabled"] = False
            settings["auto_switch_loss_counter"] = 0
            auto_save_user_settings()
            await q.edit_message_text(
                auto_format_autoswitch_text(settings),
                parse_mode=ParseMode.HTML,
                reply_markup=auto_build_autoswitch_keyboard(settings)
            )
            return

    elif action == "auto_channel":
        channel_id = parts[1]
        if channel_id == "none":
            await q.edit_message_text("Channel selection cancelled.")
            return
        all_chs = auto_get_combined_channels()
        ch_name = next((ch['name'] for ch in all_chs if ch['id'] == channel_id), channel_id)
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["target_channel_id"] = channel_id
        auto_save_user_settings()
        await q.edit_message_text(f"✅ Channel set to: {ch_name}")
        return

    elif action == "auto_betting_strategy":
        strat = parts[1]
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["betting_strategy"] = strat
        auto_save_user_settings()
        await q.edit_message_text(f"✅ Betting strategy set to {strat}")
        return

    elif action == "auto_mode":
        mode = parts[1]
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        if mode == "virtual":
            auto_user_settings[user_id]["virtual_mode"] = True
            if user_id not in auto_user_stats:
                auto_user_stats[user_id] = {}
            if auto_user_stats[user_id].get("virtual_balance") is None:
                auto_user_stats[user_id]["virtual_balance"] = VIRTUAL_BALANCE
            msg = f"✅ Virtual Mode ({VIRTUAL_BALANCE} Ks)"
        else:
            auto_user_settings[user_id]["virtual_mode"] = False
            msg = "✅ Real Mode"
        auto_save_user_settings()
        await q.edit_message_text(msg)
        return

    elif action == "auto_entry_layer":
        layer = int(parts[1])
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["entry_layer"] = layer
        auto_user_settings[user_id]["entry_layer_tracking"] = {
            "consecutive_losses": 0,
            "waiting_for_consecutive_losses": max(0, layer - 1),
            "in_real_bet_mode": False,
            "layer_applied": layer
        }
        auto_save_user_settings()
        await q.edit_message_text(f"✅ Entry Layer set to {layer}")
        return

    elif action == "auto_sl_layer":
        sl = int(parts[1])
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["sl_layer"] = sl
        auto_save_user_settings()
        if sl == 0:
            msg = "✅ SL Layer disabled"
        else:
            msg = f"✅ SL Layer set to {sl}"
        await q.edit_message_text(msg)
        return

    elif action == "auto_number":
        number = int(parts[1])
        if user_id not in auto_user_settings:
            auto_user_settings[user_id] = auto_get_default_user_settings()
        auto_user_settings[user_id]["bs_wait_count"] = number
        auto_save_user_settings()
        if number == 0:
            await q.edit_message_text("✅ BS Wait disabled.")
        else:
            await q.edit_message_text(f"✅ BS Wait count set to {number}.")
        return

# ================= AUTO MODE TEXT HANDLER =================
async def auto_text_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id not in ADMINS and user_id not in ALLOWED_USERS:
        await update.message.reply_text("❌ Your Telegram ID is not authorized. Contact admin.")
        return

    text = auto_normalize_text(update.message.text)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    clean_cmd = auto_clean_text(text)

    if user_id not in auto_user_settings:
        auto_user_settings[user_id] = auto_get_default_user_settings()
    settings = auto_user_settings[user_id]

    # ================= STEP-BY-STEP BACK HANDLER IN AUTO/MANUAL MODE =================
    if clean_cmd == "BACK":
        if context.user_data.get("awaiting_manual_bet_side"):
            context.user_data.pop("awaiting_manual_bet_side", None)
            await update.message.reply_text("⬅ Bet input cancelled.", reply_markup=auto_make_manual_reply_keyboard(settings))
            return

        if context.user_data.get("awaiting_manual_plan_input"):
            context.user_data.pop("awaiting_manual_plan_input", None)
            await update.message.reply_text("⬅ Plan input cancelled.", reply_markup=auto_make_manual_reply_keyboard(settings))
            return

        if context.user_data.get("awaiting_bet_allowance"):
            context.user_data.pop("awaiting_bet_allowance", None)
            await update.message.reply_text("⬅ Allowance input cancelled.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        if context.user_data.get("awaiting_bet_sizes"):
            context.user_data.pop("awaiting_bet_sizes", None)
            await update.message.reply_text("⬅ Bet size input cancelled.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        if context.user_data.get("awaiting_profit_target"):
            context.user_data.pop("awaiting_profit_target", None)
            await update.message.reply_text("⬅ Profit target cancelled.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        if context.user_data.get("awaiting_stop_loss"):
            context.user_data.pop("awaiting_stop_loss", None)
            await update.message.reply_text("⬅ Stop loss cancelled.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        if context.user_data.get("awaiting_bs_pattern"):
            context.user_data.pop("awaiting_bs_pattern", None)
            await update.message.reply_text("⬅ BS Pattern input cancelled.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        st_sig = signal_get_state(user_id)
        if st_sig.get("ui_menu") == "auto_sticker" or (st_sig.get("sticker_setup_mode") in ("auto_win", "auto_lose")):
            signal_reset_all_modes(st_sig)
            await update.message.reply_text("⬅ Back to Auto Bet Menu.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        if settings.get("manual_mode_active"):
            settings["manual_mode_active"] = False
            await update.message.reply_text("⬅ Exited Manual Bet Mode.", reply_markup=auto_make_main_keyboard(user_id in auto_user_sessions, user_id))
            return

        user_mode[user_id] = "signal"
        signal_get_state(user_id)
        await update.message.reply_text("⬅ Switched back to Signal Mode.", reply_markup=signal_make_main_keyboard(user_id))
        return

    if context.user_data.get("awaiting_bs_pattern"):
        pattern = text.upper().replace(' ', '')
        if all(c in "BS" for c in pattern) and pattern:
            settings["pattern"] = pattern
            settings["pattern_index"] = 0
            auto_save_user_settings()
            await update.message.reply_text(f"✅ BS Pattern set: {pattern}", reply_markup=auto_make_main_keyboard(True, user_id))
            context.user_data.pop("awaiting_bs_pattern", None)
        else:
            await update.message.reply_text("❌ Invalid pattern. Use only B and S (e.g., BSBSSBBS).")
        return

    if clean_cmd == "LOGIN" or (lines and lines[0].lower() == "login"):
        if len(lines) >= 3:
            phone = lines[1]
            password = lines[2]
            await update.message.reply_text("Logging in...")
            res, session = auto_login_request(phone, password)
            if session:
                info = await auto_get_user_info(session, user_id)
                if info and info.get("user_id"):
                    game_uid = info["user_id"]
                    if user_id in ADMINS:
                        if game_uid not in allowed_game_ids:
                            allowed_game_ids.add(game_uid)
                            auto_save_allowed_users()
                    elif game_uid not in allowed_game_ids:
                        await update.message.reply_text("❌ Game id အားခွင့်ပြုချက်မရသေး၍Auto betအသုံးမပြုနိုင်သေးပါ\nAdmin- @TRTmanager1 သို့Game id ပို့ပါ.")
                        return
                    auto_user_sessions[user_id] = session
                    auto_user_game_info[user_id] = info
                    auto_user_login_credentials[user_id] = {"phone": phone, "password": password}
                    auto_save_user_credentials()
                    auto_user_session_expiry[user_id] = int(time.time() * 1000) + SESSION_EXPIRY_TIME
                    bal = await auto_get_balance(session, user_id)
                    auto_user_stats[user_id] = {"start_balance": bal or 0, "profit": 0.0}
                    await update.message.reply_text(
                        f"✅ Login success!\n"
                        f"🔍Game ID: <code>{game_uid}</code>\n"
                        f"💵Balance: {bal:,.2f} MMK",
                        parse_mode=ParseMode.HTML,
                        reply_markup=auto_make_main_keyboard(True, user_id)
                    )
                else:
                    await update.message.reply_text("❌ Login failed: could not get user info")
            else:
                await update.message.reply_text(f"❌ Login error: {res.get('msg', 'Unknown')}")
        else:
            await update.message.reply_text("Send login as:\nLogin\n<phone>\n<password>")
        return

    if user_id not in auto_user_sessions:
        await update.message.reply_text("Please login first.", reply_markup=auto_make_login_keyboard())
        return

    # ================= BET ALLOWANCE INPUT HANDLER =================
    if context.user_data.get("awaiting_bet_allowance"):
        context.user_data.pop("awaiting_bet_allowance", None)
        try:
            allow_val = int(float(text.replace(",", "").strip()))
            if allow_val <= 0:
                settings["bet_allowance_enabled"] = False
                settings["bet_allowance_initial"] = 0
                settings["bet_allowance_remaining"] = 0
                settings["bet_allowance_zero_notified"] = False
                auto_save_user_settings()
                await update.message.reply_text(
                    "🔴 <b>ထိုးကြေးသတ်မှတ်ခြင်း ပိတ်လိုက်ပါပြီ (OFF)</b>",
                    parse_mode=ParseMode.HTML,
                    reply_markup=auto_make_main_keyboard(True, user_id)
                )
            else:
                settings["bet_allowance_enabled"] = True
                settings["bet_allowance_initial"] = allow_val
                settings["bet_allowance_remaining"] = allow_val
                settings["bet_allowance_zero_notified"] = False
                auto_save_user_settings()
                await update.message.reply_text(
                    f"✅ <b>ထိုးကြေးသတ်မှတ်ပြီးပါပြီ: {allow_val:,} Ks</b>\n"
                    f"Manual Bet နှင့် Auto Bet ထိုးသမျှ Amount အတိုင်း လျော့သွားမည်ဖြစ်ပြီး 0 ဖြစ်ပါက အသိပေးပါမည် (Bot မရပ်ပါ)။",
                    parse_mode=ParseMode.HTML,
                    reply_markup=auto_make_main_keyboard(True, user_id)
                )
        except Exception:
            await update.message.reply_text("❌ ဂဏန်းသီးသန့် ရိုက်ထည့်ပါ (ဥပမာ - <code>10000</code>):", parse_mode=ParseMode.HTML)
            context.user_data["awaiting_bet_allowance"] = True
        return

    # ================= MANUAL BET MODE CONTROLS =================
    if clean_cmd == "MANUALBET":
        context.user_data.pop("awaiting_manual_bet_side", None)
        context.user_data.pop("awaiting_manual_plan_input", None)
        await auto_send_manual_bet_screen(update, user_id, reset_profit=False)
        return

    if context.user_data.get("awaiting_manual_plan_input"):
        context.user_data.pop("awaiting_manual_plan_input", None)
        parsed_plan = auto_parse_plan_sizes(text)
        if not parsed_plan:
            await update.message.reply_text(
                "❌ ပုံစံမှားယွင်းနေပါသည်။ ဥပမာ - <code>100-300-900-2700</code> ဟု ပြန်ရိုက်ထည့်ပါ:",
                parse_mode=ParseMode.HTML
            )
            context.user_data["awaiting_manual_plan_input"] = True
            return
        settings["manual_plan_sizes"] = parsed_plan
        settings["manual_plan_index"] = 0
        settings["manual_last_bet_amount"] = 0
        settings["manual_auto_step_enabled"] = True
        auto_save_user_settings()
        plan_str = "-".join(str(x) for x in parsed_plan)
        await update.message.reply_text(
            f"✅ Plan သတ်မှတ်ပြီးပါပြီ: <code>{plan_str}</code>\n"
            f"⚡ Auto Step ကို ON ထားပေးပါပြီ (လက်ရှိအဆင့်: <b>{parsed_plan[0]} Ks</b>)။\n"
            f"👇 <b>🔵 BIG</b> သို့မဟုတ် <b>🔴 SMALL</b> နှိပ်ပြီး စထိုးနိုင်ပါပြီ:",
            parse_mode=ParseMode.HTML,
            reply_markup=auto_make_manual_reply_keyboard(settings)
        )
        return

    if context.user_data.get("awaiting_manual_bet_side"):
        side = context.user_data.pop("awaiting_manual_bet_side")
        is_plan_step = False
        if text.startswith("📌 Plan") or clean_cmd.startswith("PLAN"):
            m_plan = re.search(r'\((\d+)\)', text)
            if m_plan:
                bet_amount = int(m_plan.group(1))
            else:
                bet_amount = auto_get_manual_plan_3x_button_amount(settings)
            is_plan_step = False
        elif text.isdigit() and int(text) > 0:
            bet_amount = int(text)
            is_plan_step = False
        else:
            side_lbl = "BIG 🔵" if side == "B" else "SMALL 🔴"
            await update.message.reply_text(
                f"❌ ငွေပမာဏ မှားယွင်းနေပါသည်။ <b>{side_lbl}</b> အတွက် ဂဏန်းသီးသန့် ရိုက်ထည့်ပါ (ဥပမာ - <code>500</code>):",
                parse_mode=ParseMode.HTML,
                reply_markup=auto_make_manual_amount_keyboard(settings)
            )
            context.user_data["awaiting_manual_bet_side"] = side
            return

        await auto_execute_manual_bet(update.message, user_id, side, bet_amount, is_plan_step)
        return

    if settings.get("manual_mode_active"):
        if clean_cmd == "STRATEGY" or text == "Strategy 💡":
            game_type = settings.get("game_type", "WINGO")
            strat_key = settings.get("strategy", "AI_TRT")
            if strat_key in ("CHANNEL_SIGNAL", "BS_ORDER"):
                strat_key = "AI_TRT"
                settings["strategy"] = strat_key
                auto_save_user_settings()
            session = auto_user_sessions.get(user_id)
            current_issue, _, _, _ = await auto_get_current_period_and_balance(user_id)
            all_digits = fetch_all_digits_for_game(game_type, session)

            analysis = analyze_ai_trt_pro(
                all_digits,
                next_period=str(current_issue),
                allow_smart_skip=bool(settings.get("ai_trt_smart_skip", False))
            )
            strat_pred = await auto_compute_strategy_signal_for_user(user_id, strat_key, game_type, str(current_issue))
            strat_name = SIGNAL_STRATEGY_NAMES.get(strat_key, strat_key)
            side_icon = "🔵 BIG" if strat_pred == "B" else "🔴 SMALL"

            ai_msg = auto_format_ai_trt_card(
                game_type,
                str(current_issue),
                analysis,
                bool(settings.get("ai_trt_smart_skip", False)),
                strategy_name=strat_name,
                override_pred=strat_pred
            )
            follow_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"✅ Follow AI Bet ({side_icon})", callback_data=f"auto_aitrt:follow:{strat_pred}")],
                [InlineKeyboardButton(
                    f"🛡 Smart Skip (<60%): {'🟢 ON' if settings.get('ai_trt_smart_skip') else '🔴 OFF'}",
                    callback_data="auto_aitrt:toggle_skip_manual"
                )],
                [InlineKeyboardButton("🔄 Change Strategy", callback_data="manual_strat_menu:open")]
            ])
            await update.message.reply_text(
                ai_msg,
                parse_mode=ParseMode.HTML,
                reply_markup=follow_kb
            )
            return

        if clean_cmd == "INFO" or text == "📊 Info":
            manual_info_text = await auto_build_manual_info_copy_card(user_id)
            await update.message.reply_text(
                manual_info_text,
                parse_mode=ParseMode.HTML,
                reply_markup=auto_make_manual_reply_keyboard(settings)
            )
            return

        if text.startswith("⚡ Auto Step") or clean_cmd.startswith("AUTOSTEP"):
            new_state = not bool(settings.get("manual_auto_step_enabled", False))
            settings["manual_auto_step_enabled"] = new_state
            if new_state:
                settings["manual_plan_index"] = 0
            auto_save_user_settings()
            plan = settings.get("manual_plan_sizes") or [100, 300, 900, 2700]
            plan_str = "-".join(str(x) for x in plan)
            status_msg = (
                f"✅ <b>Auto Step: ON</b> (Plan: <code>{plan_str}</code>)\n"
                f"ယခု <b>🔵 BIG</b> သို့မဟုတ် <b>🔴 SMALL</b> နှိပ်လိုက်တာနဲ့ <b>{plan[0]} Ks</b> ကနေ အလိုအလျောက် စထိုးပေးပါမယ်။"
                if new_state else
                "✅ <b>Auto Step: OFF</b>\nယခု <b>🔵 BIG</b> သို့မဟုတ် <b>🔴 SMALL</b> နှိပ်တိုင်း ကြိုက်သလောက် Amount ရိုက်ထည့်နိုင်ပါပြီ။"
            )
            await update.message.reply_text(
                status_msg,
                parse_mode=ParseMode.HTML,
                reply_markup=auto_make_manual_reply_keyboard(settings)
            )
            return

        if clean_cmd == "SETPLAN" or text == "📊 Set Plan":
            context.user_data["awaiting_manual_plan_input"] = True
            cur_plan = "-".join(str(x) for x in (settings.get("manual_plan_sizes") or [100, 300, 900, 2700]))
            await update.message.reply_text(
                f"📊 လက်ရှိ Plan: <code>{cur_plan}</code>\n\n"
                f"အသစ်သတ်မှတ်ချင်တဲ့ အဆင့်တွေကို ရိုက်ထည့်ပါ (ဥပမာ - <code>100-300-900-2700</code>):",
                parse_mode=ParseMode.HTML
            )
            return

        if clean_cmd == "BETHISTORY" or text == "📋 Bet History":
            bet_hist_txt = auto_build_bet_history_text(user_id, is_manual=True)
            await update.message.reply_text(
                signal_pre_block(bet_hist_txt),
                parse_mode=ParseMode.HTML,
                reply_markup=auto_make_manual_reply_keyboard(settings)
            )
            return

        if clean_cmd == "HISTORY" or text == "📜 History":
            game_type = settings.get("game_type", "WINGO")
            history_txt = auto_build_game_history_text(user_id, game_type)
            await update.message.reply_text(
                signal_pre_block(history_txt),
                parse_mode=ParseMode.HTML,
                reply_markup=auto_make_manual_reply_keyboard(settings)
            )
            return

        if clean_cmd == "REFRESH" or text == "🔄 Refresh":
            await auto_send_manual_bet_screen(update, user_id, reset_profit=True)
            return

        if clean_cmd in ("BIG", "SMALL") or text in ("🔵 BIG", "🔴 SMALL"):
            side = "B" if "BIG" in clean_cmd else "S"
            if settings.get("manual_auto_step_enabled", False):
                plan_amt = auto_get_manual_plan_current_amount(settings)
                await auto_execute_manual_bet(update.message, user_id, side, plan_amt, is_plan_step=True)
            else:
                side_lbl = "BIG 🔵" if side == "B" else "SMALL 🔴"
                context.user_data["awaiting_manual_bet_side"] = side
                await update.message.reply_text(
                    f"🎲 Selected: <b>{side_lbl}</b>\n\n"
                    f"💵 ဘယ်လောက်ထိုးမလဲ ရိုက်ထည့်ပါ (သို့) အောက်က ခလုတ်ကို နှိပ်ပါ:",
                    parse_mode=ParseMode.HTML,
                    reply_markup=auto_make_manual_amount_keyboard(settings)
                )
            return

    # ================= STANDARD AUTO BET COMMANDS =================
    if text.startswith("🛡 50% Guard") or clean_cmd.startswith("50GUARD"):
        new_guard = not bool(settings.get("max_50_percent_guard", False))
        settings["max_50_percent_guard"] = new_guard
        auto_save_user_settings()
        msg = (
            "🛡 <b>50% Max Bet Guard: 🟢 ON</b>\n"
            "တစ်ခါတည်း အချိန်တိုအတွင်း ငွေအများကြီး မဆုံးရှုံးစေရန် Balance ရဲ့ 50% ထက်ကျော်သော ပမာဏကို ထိုးခွင့်မပြုတော့ပါ။"
            if new_guard else
            "🛡 <b>50% Max Bet Guard: 🔴 OFF</b>\n50% ကန့်သတ်ချက်ကို ပိတ်လိုက်ပါပြီ။"
        )
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=auto_make_main_keyboard(True, user_id))
        return

    if clean_cmd == "STOP":
        if settings.get("running"):
            settings["running"] = False
            if settings.get("task"):
                settings["task"].cancel()
                settings["task"] = None
            auto_user_stop_initiated[user_id] = True
            await update.message.reply_text("🛑 Auto bot stopping...", reply_markup=auto_make_main_keyboard(True, user_id))
        else:
            await update.message.reply_text("Bot not running.", reply_markup=auto_make_main_keyboard(True, user_id))
        return

    elif clean_cmd == "START":
        if not settings.get("bet_sizes"):
            await update.message.reply_text("Set BET SIZE first.")
            return
        if settings.get("strategy") == "CHANNEL_SIGNAL" and not settings.get("target_channel_id"):
            await update.message.reply_text("Please select a channel first via Strategy -> CHANNEL SIGNAL.")
            return
        if settings.get("running"):
            await update.message.reply_text("Already running.")
            return
        settings["running"] = True
        task = asyncio.create_task(auto_betting_worker(user_id, update.effective_chat.id, context))
        settings["task"] = task
        return

    elif clean_cmd == "REFRESH" or text == "🔄 Refresh":
        dashboard_text = await auto_build_dashboard_card(user_id, reset_profit=True)
        await update.message.reply_text(
            dashboard_text,
            parse_mode=ParseMode.HTML,
            reply_markup=auto_make_main_keyboard(True, user_id)
        )
        return

    elif clean_cmd == "INFO" or text == "📊 Info":
        dashboard_text = await auto_build_dashboard_card(user_id, reset_profit=False)
        await update.message.reply_text(
            dashboard_text,
            parse_mode=ParseMode.HTML,
            reply_markup=auto_make_main_keyboard(True, user_id)
        )
        return

    elif clean_cmd == "BETALLOWANCE" or text == "💳 Bet Allowance":
        context.user_data["awaiting_bet_allowance"] = True
        if settings.get("bet_allowance_enabled"):
            cur_str = f"{int(settings.get('bet_allowance_remaining', 0)):,} / {int(settings.get('bet_allowance_initial', 0)):,} Ks"
        else:
            cur_str = "Not Set (OFF)"
        await update.message.reply_text(
            f"💳 <b>ထိုးကြေးသတ်မှတ်ခြင်း (BET ALLOWANCE)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 လက်ရှိသတ်မှတ်ချက်: <b>{cur_str}</b>\n\n"
            f"💵 သတ်မှတ်လိုသော ထိုးကြေးပမာဏ ရိုက်ထည့်ပါ (ဥပမာ - <code>10000</code>):\n"
            f"<i>(ပိတ်လိုပါက <code>0</code> ရိုက်ထည့်ပါ)</i>",
            parse_mode=ParseMode.HTML
        )
        return

    elif clean_cmd == "WINGOTRX":
        await update.message.reply_text("Select game:", reply_markup=auto_make_game_type_keyboard())
        return

    elif clean_cmd == "STRATEGY":
        await update.message.reply_text("Select strategy:", reply_markup=auto_make_strategy_keyboard(user_id))
        return

    elif clean_cmd == "LEADERBOARD" or text == "🏆 Leaderboard":
        game_type = settings.get("game_type", "WINGO")
        session = auto_user_sessions.get(user_id)
        digits = fetch_all_digits_for_game(game_type, session)
        card = build_leaderboard_card(digits, game_type, settings)
        await update.message.reply_text(
            card,
            parse_mode=ParseMode.HTML,
            reply_markup=build_leaderboard_keyboard(settings)
        )
        return

    elif clean_cmd == "ANTITILT" or text == "🛡️ Anti-Tilt":
        await update.message.reply_text(
            format_anti_tilt_text(settings),
            parse_mode=ParseMode.HTML,
            reply_markup=build_anti_tilt_keyboard(settings)
        )
        return

    elif clean_cmd == "SMARTALERT" or text == "🚨 Smart Alert":
        game_type = settings.get("game_type", "TRX")
        session = auto_user_sessions.get(user_id)
        digits = fetch_all_digits_for_game(game_type, session)
        analysis = analyze_ai_trt_pro(digits)
        card = build_smart_alert_card(analysis, game_type)
        await update.message.reply_text(
            card,
            parse_mode=ParseMode.HTML,
            reply_markup=build_smart_alert_keyboard(settings)
        )
        return

    elif clean_cmd == "AUTOSWITCH":
        await update.message.reply_text(
            auto_format_autoswitch_text(settings),
            parse_mode=ParseMode.HTML,
            reply_markup=auto_build_autoswitch_keyboard(settings)
        )
        return

    elif clean_cmd == "BETHISTORY" or text == "📋 Bet History":
        on_win = "🟢 ON" if settings.get("auto_history_on_win", True) else "🔴 OFF"
        await update.message.reply_text(
            f"📋 <b>AUTO BET HISTORY MENU</b>\n━━━━━━━━━━━━━━━━━━━\nAuto Send Bet History on WIN: <b>{on_win}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=auto_build_history_menu_keyboard(settings, is_manual=False)
        )
        return

    elif clean_cmd == "HISTORY" or text == "📜 History":
        game_type = settings.get("game_type", "WINGO")
        history_txt = auto_build_game_history_text(user_id, game_type)
        await update.message.reply_text(
            signal_pre_block(history_txt),
            parse_mode=ParseMode.HTML,
            reply_markup=auto_make_main_keyboard(True, user_id)
        )
        return

    elif clean_cmd == "BETSIZE":
        context.user_data["awaiting_bet_sizes"] = True
        await update.message.reply_text("Enter bet sizes\n (⬇အောက်ကအတိုင်းပို့ပါ)\n100\n300\n900\n▫ထောင်လိုက်ပို့ပါ▫✅")
        return

    elif clean_cmd == "ANTIMARTINGALE":
        await update.message.reply_text("Select betting strategy:", reply_markup=auto_make_betting_strategy_keyboard())
        return

    elif clean_cmd == "PROFITTARGET":
        context.user_data["awaiting_profit_target"] = True
        await update.message.reply_text("Enter profit target amount:")
        return

    elif clean_cmd == "STOPLOSSLIMIT":
        context.user_data["awaiting_stop_loss"] = True
        await update.message.reply_text("Enter stop loss amount:")
        return

    elif clean_cmd == "ENTRYLAYER":
        await update.message.reply_text("Select entry layer:", reply_markup=auto_make_entry_layer_keyboard())
        return

    elif clean_cmd == "BETSL":
        await update.message.reply_text("Select SL layer:", reply_markup=auto_make_sl_layer_keyboard())
        return

    elif clean_cmd == "VIRTUALREALMODE":
        await update.message.reply_text("Select mode:", reply_markup=auto_make_mode_selection_keyboard())
        return

    elif clean_cmd == "STICKER":
        if user_id not in ADMINS:
            await update.message.reply_text("Admin only!")
            return
        st = signal_get_state(user_id)
        signal_reset_all_modes(st)
        st["ui_menu"] = "auto_sticker"
        await update.message.reply_text("🧩 Auto Bet Sticker Menu", reply_markup=signal_make_sticker_keyboard(mode="auto"))
        return

    elif user_id in ADMINS and text in ("🏆 Set WIN Sticker", "💀 Set LOSE Sticker", "🧹 Clear WIN", "🧹 Clear LOSE", "🧹 Clear BOTH", "📄 Show Sticker"):
        st = signal_get_state(user_id)
        if text == "🏆 Set WIN Sticker":
            st["sticker_setup_mode"] = "auto_win"
            await update.message.reply_text("Send the Auto Bet WIN sticker.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
            return
        if text == "💀 Set LOSE Sticker":
            st["sticker_setup_mode"] = "auto_lose"
            await update.message.reply_text("Send the Auto Bet LOSE sticker.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
            return
        if text == "🧹 Clear WIN":
            ADMIN_SETTINGS["auto_win_sticker_id"] = None
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text("✅ Auto Bet WIN sticker cleared.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
            return
        if text == "🧹 Clear LOSE":
            ADMIN_SETTINGS["auto_lose_sticker_id"] = None
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text("✅ Auto Bet LOSE sticker cleared.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
            return
        if text == "🧹 Clear BOTH":
            ADMIN_SETTINGS["auto_win_sticker_id"] = None
            ADMIN_SETTINGS["auto_lose_sticker_id"] = None
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text("✅ Auto Bet WIN/LOSE stickers cleared.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
            return
        if text == "📄 Show Sticker":
            sent = False
            if signal_get_win_sticker("auto"):
                try:
                    await context.bot.send_sticker(chat_id=user_id, sticker=signal_get_win_sticker("auto"))
                    sent = True
                except Exception:
                    pass
            if signal_get_lose_sticker("auto"):
                try:
                    await context.bot.send_sticker(chat_id=user_id, sticker=signal_get_lose_sticker("auto"))
                    sent = True
                except Exception:
                    pass
            if not sent:
                await update.message.reply_text("No Auto Bet stickers saved.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
            return

    elif clean_cmd == "SIGNAL":
        if settings.get("running"):
            settings["running"] = False
            if settings.get("task"):
                settings["task"].cancel()
        settings["manual_mode_active"] = False
        user_mode[user_id] = "signal"
        signal_get_state(user_id)
        await update.message.reply_text("Switched to Signal Mode.", reply_markup=signal_make_main_keyboard(user_id))
        return

    elif clean_cmd == "GAMEIDLIST" or text == "🎮 Game ID List":
        if user_id in ADMINS:
            ids = sorted(allowed_game_ids)
            if not ids:
                msg = "No game IDs allowed yet."
            else:
                msg = "🎮 Allowed Game IDs:\n" + "\n".join(f"<code>{i}</code>" for i in ids)
        else:
            if user_id in auto_user_game_info:
                gid = auto_user_game_info[user_id].get("user_id")
                if gid in allowed_game_ids:
                    msg = f"✅ Your game ID <code>{gid}</code> is allowed."
                else:
                    msg = f"❌ Your game ID <code>{gid}</code> is NOT allowed. Contact admin."
            else:
                msg = "You are not logged in."
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=auto_make_main_keyboard(True, user_id))
        return

    if context.user_data.get("awaiting_bet_sizes"):
        sizes = []
        if '-' in text:
            parts = text.split('-')
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                start, end = int(parts[0]), int(parts[1])
                if start < end:
                    step = 100 if end - start > 1000 else 10
                    sizes = list(range(start, end+1, step))
                else:
                    sizes = [start]
        else:
            for line in lines:
                if line.isdigit():
                    sizes.append(int(line))
        if sizes:
            settings["bet_sizes"] = sizes
            settings["original_martin_index"] = 0
            settings["original_dalembert_units"] = 1
            settings["original_custom_index"] = 0
            auto_save_user_settings()
            await update.message.reply_text(f"✅ Bet sizes set: {'-'.join(map(str, sizes))}", reply_markup=auto_make_main_keyboard(True, user_id))
        else:
            await update.message.reply_text("❌ Invalid bet sizes.")
        context.user_data.pop("awaiting_bet_sizes", None)
        return

    if context.user_data.get("awaiting_profit_target"):
        try:
            target = float(text)
            settings["target_profit"] = target
            auto_save_user_settings()
            await update.message.reply_text(f"✅ Profit target set to {target}", reply_markup=auto_make_main_keyboard(True, user_id))
        except Exception:
            await update.message.reply_text("❌ Invalid number.")
        context.user_data.pop("awaiting_profit_target", None)
        return

    if context.user_data.get("awaiting_stop_loss"):
        try:
            loss = float(text)
            settings["stop_loss"] = loss
            auto_save_user_settings()
            await update.message.reply_text(f"✅ Stop loss set to {loss}", reply_markup=auto_make_main_keyboard(True, user_id))
        except Exception:
            await update.message.reply_text("❌ Invalid number.")
        context.user_data.pop("awaiting_stop_loss", None)
        return

    if text.isdigit():
        num = int(text)
        settings["bs_wait_count"] = num
        auto_save_user_settings()
        await update.message.reply_text(f"✅ BS Wait count set to {num}.", reply_markup=auto_make_main_keyboard(True, user_id))
        return

    await update.message.reply_text("Unknown command.", reply_markup=auto_make_main_keyboard(True, user_id))

# ================= SIGNAL MODE KEYBOARDS =================
def signal_make_main_keyboard(uid: int):
    if uid in ADMINS:
        return ReplyKeyboardMarkup(
            [
                [KeyboardButton("🎯 Wingo"), KeyboardButton("⚡ TRX")],
                [KeyboardButton("🧠 Strategy"), KeyboardButton("🏆 Leaderboard")],
                [KeyboardButton("🔄 Auto Switch"), KeyboardButton("🚨 Smart Alert")],
                [KeyboardButton("📊 Status"), KeyboardButton("📜 History")],
                [KeyboardButton("🤖 Auto Bet"), KeyboardButton("⛔ Stop")],
                [KeyboardButton("📣 Broadcast"), KeyboardButton("📡 Channel Sent")],
                [KeyboardButton("🧩 Sticker"), KeyboardButton("👥 List")],
                [KeyboardButton("👤 My ID"), KeyboardButton("🎮 Game ID List")],
            ],
            resize_keyboard=True,
        )
    else:
        return ReplyKeyboardMarkup(
            [
                [KeyboardButton("🎯 Wingo"), KeyboardButton("⚡ TRX")],
                [KeyboardButton("🧠 Strategy"), KeyboardButton("🏆 Leaderboard")],
                [KeyboardButton("🔄 Auto Switch"), KeyboardButton("🚨 Smart Alert")],
                [KeyboardButton("📊 Status"), KeyboardButton("📜 History")],
                [KeyboardButton("🤖 Auto Bet"), KeyboardButton("⛔ Stop")],
                [KeyboardButton("👤 My ID"), KeyboardButton("🎮 Game ID List")],
            ],
            resize_keyboard=True,
        )

def signal_make_broadcast_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("📝 Text"), KeyboardButton("🖼 Photo")],
            [KeyboardButton("🖼➕📝 Text&Photo")],
            [KeyboardButton("⬅ Back")],
        ],
        resize_keyboard=True,
    )

def signal_make_channel_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("📄 Channels"), KeyboardButton("➕ Add Channel")],
            [KeyboardButton("🗑 Remove Channel"), KeyboardButton("📄 Show Setting")],
            [KeyboardButton("⬅ Back")],
        ],
        resize_keyboard=True,
    )

def signal_make_sticker_keyboard(mode: str = "signal"):
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("🏆 Set WIN Sticker"), KeyboardButton("💀 Set LOSE Sticker")],
            [KeyboardButton("🧹 Clear WIN"), KeyboardButton("🧹 Clear LOSE")],
            [KeyboardButton("🧹 Clear BOTH")],
            [KeyboardButton("📄 Show Sticker"), KeyboardButton("⬅ Back")],
        ],
        resize_keyboard=True,
    )

# ================= SIGNAL MODE COMMANDS =================
async def signal_cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    signal_touch_user_registry(update)

    if uid not in ALLOWED_USERS and uid not in ADMINS:
        await update.message.reply_text(
            f"❌ ခွင့်ပြုချက်မရသေးပါ.\nYour ID: {signal_code_id(uid)}\nContact admin - @TRTmanager1 သို့ IDပို့ပေးပါ.",
            parse_mode=ParseMode.HTML,
        )
        return

    welcome = (
        "🔷━━━━━━━━━━━━━━━━━━━━🔷\n"
        "   ⚡️ 𝗦𝗛𝗪𝗘 𝗟𝗢𝗧𝗧𝗘𝗥𝗬 𝗕𝗢𝗧\n"
        "   🤖 𝗔𝗨𝗧𝗢 𝗦𝗬𝗦𝗧𝗘𝗠\n"
        "🔷━━━━━━━━━━━━━━━━━━━━🔷\n\n"
        "🎯 𝗙𝗘𝗔𝗧𝗨𝗥𝗘𝗦:\n"
        "┣━ 📡 Signal Mode: TRX/WINGO SIGNAL \n"
        "┣━ 🤖 Auto Bet Mode: AUTO BETTING SYSTEM.\n"
        "┗━ ⚡️ 24/7 Running\n\n"
        "👤 𝗖𝗢𝗡𝗧𝗔𝗖𝗧:\n"
        "┣━ 👑 Admin: @TRTmanager1\n"
        "┗━ 📲 Website: https://www.shwelottery.bet/#/register?invitationCode=42626125811\n\n"
        "🔷━━━━━━━━━━━━━━━━━━━━🔷\n\n"
        "Now! Signal mode.\nAdmin/Owner- @TRTmanager1"
    )
    signal_get_state(uid)
    await update.message.reply_text(welcome, reply_markup=signal_make_main_keyboard(uid))

async def signal_cmd_myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    await update.message.reply_text(f"Your ID: {signal_code_id(uid)}", parse_mode=ParseMode.HTML)

async def signal_cmd_adduser(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private" or update.effective_user.id not in ADMINS:
        return
    ids = [int(x) for x in re.findall(r"-?\d{5,}", update.message.text or "")]
    for x in ids:
        ALLOWED_USERS.add(x)
    signal_save_allowed_users(ALLOWED_USERS)
    msg = "✅ Added:\n" + ("\n".join([f"- {signal_code_id(i)}" for i in ids]) if ids else "❌ No IDs.")
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

async def signal_cmd_removeuser(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private" or update.effective_user.id not in ADMINS:
        return
    ids = [int(x) for x in re.findall(r"-?\d{5,}", update.message.text or "")]
    for x in ids:
        ALLOWED_USERS.discard(x)
    signal_save_allowed_users(ALLOWED_USERS)
    msg = "✅ Removed:\n" + ("\n".join([f"- {signal_code_id(i)}" for i in ids]) if ids else "❌ No IDs.")
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

async def signal_cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private" or update.effective_user.id not in ADMINS:
        return
    ids = sorted(ALLOWED_USERS)
    total = len(ids)
    if total == 0:
        await update.message.reply_text("No users.")
        return
    lines = ["────────────\nUSERS LIST\n────────────", f"TOTAL USERS: {total}", ""]
    for i, uid in enumerate(ids, 1):
        info = USER_REGISTRY.get(str(uid), {})
        name = info.get("name", "Unknown")
        uname = info.get("username", "")
        name_click = signal_user_profile_link(uid, name)
        uname_click = signal_username_link(uname, f"@{uname}") if uname else ""
        lines.append(f"{i}. {name_click}")
        if uname_click:
            lines.append(f"   {uname_click}")
        lines.append(f"   ID: {signal_code_id(uid)}")
        lines.append("────────────")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML, disable_web_page_preview=True)

async def cmd_gameid_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in ADMINS:
        ids = sorted(allowed_game_ids)
        if not ids:
            msg = "No game IDs allowed yet."
        else:
            msg = "🎮 Allowed Game IDs:\n" + "\n".join(f"<code>{i}</code>" for i in ids)
    else:
        if user_id in auto_user_game_info:
            gid = auto_user_game_info[user_id].get("user_id")
            if gid in allowed_game_ids:
                msg = f"✅ Your game ID <code>{gid}</code> is allowed."
            else:
                msg = f"❌ Your game ID <code>{gid}</code> is NOT allowed. Contact admin."
        else:
            msg = "You are not logged in."
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

# ================= SIGNAL MODE TEXT HANDLER =================
async def signal_text_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    signal_touch_user_registry(update)

    if uid not in ALLOWED_USERS and uid not in ADMINS:
        await update.message.reply_text(f"❌ ခွင့်ပြုချက်မရသေးပါ.\nYour ID: {signal_code_id(uid)}", parse_mode=ParseMode.HTML)
        return

    st = signal_get_state(uid)
    text = (update.message.text or "").strip()

    # ================= STEP-BY-STEP BACK HANDLER IN SIGNAL MODE =================
    if signal_is_back(text):
        if st.get("manual_channel_target"):
            st["manual_channel_target"] = None
            st["ui_menu"] = "channel"
            await update.message.reply_text("⬅ Exited Manual Channel Signal Mode.", reply_markup=signal_make_channel_keyboard())
            return

        if st.get("channel_setup_mode"):
            st["channel_setup_mode"] = None
            st["ui_menu"] = "channel"
            await update.message.reply_text("⬅ Cancelled.", reply_markup=signal_make_channel_keyboard())
            return

        if st.get("broadcast_mode") or st.get("broadcast_pending_photo"):
            st["broadcast_mode"] = None
            st["broadcast_pending_photo"] = None
            st["ui_menu"] = "broadcast"
            await update.message.reply_text("⬅ Cancelled.", reply_markup=signal_make_broadcast_keyboard())
            return

        if st.get("sticker_setup_mode"):
            st["sticker_setup_mode"] = None
            st["sticker_target_channel"] = None
            st["ui_menu"] = "sticker"
            await update.message.reply_text("⬅ Cancelled.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if st.get("ui_menu") in ("broadcast", "channel", "sticker"):
            signal_reset_all_modes(st)
            await update.message.reply_text("⬅ Back", reply_markup=signal_make_main_keyboard(uid))
            return

        signal_reset_all_modes(st)
        await update.message.reply_text("⬅ Back", reply_markup=signal_make_main_keyboard(uid))
        return

    # ================= MANUAL CHANNEL SIGNAL MODE CONTROLS =================
    if uid in ADMINS and st.get("manual_channel_target"):
        target_sid = st["manual_channel_target"]
        ch = signal_channels_dict()
        cfg = ch.get(target_sid)
        if not cfg:
            st["manual_channel_target"] = None
            st["ui_menu"] = "channel"
            await update.message.reply_text("❌ Channel မတွေ့တော့ပါ။", reply_markup=signal_make_channel_keyboard())
            return

        if text.startswith("🎮 Game:"):
            cur_g = cfg.get("manual_game_type", "TRX")
            new_g = "WINGO" if cur_g == "TRX" else "TRX"
            cfg["manual_game_type"] = new_g
            ADMIN_SETTINGS["channels"] = ch
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text(
                f"✅ Game switched to <b>{new_g}</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=signal_make_channel_manual_keyboard(target_sid)
            )
            return

        if text.startswith("🔄 Reset Step"):
            ch_st = signal_get_channel_state_multi(int(target_sid))
            ch_st["manual_ch_step"] = 1
            await update.message.reply_text(
                "✅ Step reset to <b>1×</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=signal_make_channel_manual_keyboard(target_sid)
            )
            return

        if text in ("🔵 BIG", "🔴 SMALL"):
            side = "B" if "BIG" in text else "S"
            await post_manual_signal_to_channel(context.bot, uid, target_sid, side, "ကိုယ်တိုင်ချနေတာပါ")
            return

        parsed_manual = parse_manual_channel_signal_input(text)
        if parsed_manual:
            side, note_str = parsed_manual
            await post_manual_signal_to_channel(context.bot, uid, target_sid, side, note_str)
            return

        await update.message.reply_text(
            "❌ ပုံစံမှားယွင်းနေပါသည်။\n"
            "• <b>🔵 BIG</b> / <b>🔴 SMALL</b> ခလုတ်နှိပ်ပါ သို့မဟုတ်\n"
            "• <code>small ကိုယ်တိုင်ချနေတာပါ</code> / <code>big ကြမ်းမယ်</code> ဟု ရိုက်ထည့်ပါ။",
            parse_mode=ParseMode.HTML,
            reply_markup=signal_make_channel_manual_keyboard(target_sid)
        )
        return

    fwd_origin = getattr(update.message, "forward_origin", None)
    fwd_chat = None
    if fwd_origin:
        fwd_chat = getattr(fwd_origin, "chat", None) or getattr(fwd_origin, "sender_chat", None)
    if not fwd_chat:
        fwd_chat = getattr(update.message, "forward_from_chat", None)

    if uid in ADMINS and (fwd_origin is not None or fwd_chat is not None):
        if fwd_chat and getattr(fwd_chat, "type", "") in ("channel", "supergroup"):
            signal_add_channel_multi(fwd_chat.id)
            await signal_refresh_channel_info(context.bot, fwd_chat.id)
            if not any(c['id'] == str(fwd_chat.id) for c in saved_channels):
                saved_channels.append({'id': str(fwd_chat.id), 'name': fwd_chat.title or str(fwd_chat.id), 'reliability': 85})
                auto_save_saved_channels()
            st["channel_setup_mode"] = None
            st["ui_menu"] = "channel"
            await update.message.reply_text(
                f"✅ Channel added from forward/share!\nName: {signal_safe_html(fwd_chat.title or 'Unknown')}\nID: {signal_code_id(fwd_chat.id)}",
                parse_mode=ParseMode.HTML,
                reply_markup=signal_make_channel_keyboard(),
            )
            return
        elif st.get("channel_setup_mode") == "add":
            await update.message.reply_text(
                "❌ Forward/Share လုပ်ထားသော Channel မှ ID ကို ဖတ်၍မရပါ။\nChannel ID (<code>-100xxxxxxxxxx</code>) ကို စာရိုက်ပြီး တိုက်ရိုက်ပို့ပေးပါ။",
                parse_mode=ParseMode.HTML,
                reply_markup=signal_make_channel_keyboard(),
            )
            return

    if uid in ADMINS and st.get("broadcast_mode") == "text":
        ok, fail = await signal_do_broadcast_text(context.bot, text)
        st["broadcast_mode"] = None
        st["ui_menu"] = "broadcast"
        await update.message.reply_text(f"✅ Broadcast done. OK={ok} FAIL={fail}", reply_markup=signal_make_broadcast_keyboard())
        return

    if uid in ADMINS and st.get("broadcast_mode") == "textphoto" and st.get("broadcast_pending_photo"):
        ok, fail = await signal_do_broadcast_photo(context.bot, st["broadcast_pending_photo"], text)
        st["broadcast_mode"] = None
        st["broadcast_pending_photo"] = None
        st["ui_menu"] = "broadcast"
        await update.message.reply_text(f"✅ Broadcast done. OK={ok} FAIL={fail}", reply_markup=signal_make_broadcast_keyboard())
        return

    if uid in ADMINS and st.get("channel_setup_mode") in ("add", "remove"):
        ids = signal_extract_ids(text)
        if not ids:
            await update.message.reply_text(
                "❌ Valid Channel ID (-100xxxxxxxxxx) မတွေ့ပါ။ Channel မှ Message ကို Forward/Share လုပ်ပို့ပါ သို့မဟုတ် -100 နှင့်စသော ID ကို ရိုက်ထည့်ပါ။",
                reply_markup=signal_make_channel_keyboard()
            )
            return
        if st["channel_setup_mode"] == "add":
            for cid in ids:
                signal_add_channel_multi(cid)
                await signal_refresh_channel_info(context.bot, cid)
                title = signal_channels_dict().get(str(cid), {}).get("title") or str(cid)
                if not any(c['id'] == str(cid) for c in saved_channels):
                    saved_channels.append({'id': str(cid), 'name': title, 'reliability': 85})
            auto_save_saved_channels()
            st["channel_setup_mode"] = None
            st["ui_menu"] = "channel"
            msg = "✅ Channels added:\n" + "\n".join([f"- {signal_code_id(i)}" for i in ids])
            await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=signal_make_channel_keyboard())
            return
        if st["channel_setup_mode"] == "remove":
            for cid in ids:
                signal_remove_channel_multi(cid)
                saved_channels[:] = [c for c in saved_channels if c['id'] != str(cid)]
            auto_save_saved_channels()
            st["channel_setup_mode"] = None
            st["ui_menu"] = "channel"
            msg = "✅ Channels removed:\n" + "\n".join([f"- {signal_code_id(i)}" for i in ids])
            await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=signal_make_channel_keyboard())
            return

    if text == "🎯 Wingo":
        st["mode"] = "wingo"
        st["auto_switch_loss_counter"] = 0
        signal_reset_pending_for_game(st, "wingo")
        signal_reset_all_modes(st)
        await update.message.reply_text("🎯 Wingo started. Waiting for signals...", reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "⚡ TRX":
        st["mode"] = "trx"
        st["auto_switch_loss_counter"] = 0
        signal_reset_pending_for_game(st, "trx")
        signal_reset_all_modes(st)
        await update.message.reply_text("⚡ TRX started. Waiting for signals...", reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "🧠 Strategy":
        signal_reset_all_modes(st)
        await update.message.reply_text("🧠 Choose Strategy:", reply_markup=signal_build_strategy_keyboard(st.get("strategy", "NIKO")))
        return

    if text == "🏆 Leaderboard":
        signal_reset_all_modes(st)
        g_type = "TRX" if st.get("mode") == "trx" else "WINGO"
        digits = fetch_all_digits_for_game(g_type)
        card = build_leaderboard_card(digits, g_type, st)
        await update.message.reply_text(card, parse_mode=ParseMode.HTML, reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "🚨 Smart Alert":
        signal_reset_all_modes(st)
        g_type = "TRX" if st.get("mode") == "trx" else "WINGO"
        digits = fetch_all_digits_for_game(g_type)
        analysis = analyze_ai_trt_pro(digits)
        card = build_smart_alert_card(analysis, g_type)
        await update.message.reply_text(card, parse_mode=ParseMode.HTML, reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "🔄 Auto Switch":
        signal_reset_all_modes(st)
        await update.message.reply_text(
            signal_format_autoswitch_text(st),
            parse_mode=ParseMode.HTML,
            reply_markup=signal_build_autoswitch_keyboard(st)
        )
        return

    if text == "📊 Status":
        signal_reset_all_modes(st)
        await update.message.reply_text(signal_pre_block(signal_build_status_text(st)), parse_mode=ParseMode.HTML, reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "📜 History":
        signal_reset_all_modes(st)
        if st.get("mode") == "trx":
            txt = signal_build_history_text(st["trx_history_20"], st["trx_win"], st["trx_lose"], "TRX HISTORY")
        else:
            txt = signal_build_history_text(st["wingo_history_20"], st["wingo_win"], st["wingo_lose"], "WINGO HISTORY")
        await update.message.reply_text(signal_pre_block(txt), parse_mode=ParseMode.HTML, reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "👤 My ID":
        await update.message.reply_text(f"Your ID: {signal_code_id(uid)}", parse_mode=ParseMode.HTML, reply_markup=signal_make_main_keyboard(uid))
        return

    if text == "🎮 Game ID List":
        await cmd_gameid_list(update, context)
        return

    if uid in ADMINS:
        if text == "👥 List":
            signal_reset_all_modes(st)
            await signal_cmd_list(update, context)
            return

        if text == "📣 Broadcast":
            signal_reset_all_modes(st)
            st["ui_menu"] = "broadcast"
            await update.message.reply_text("📣 Broadcast Menu", reply_markup=signal_make_broadcast_keyboard())
            return

        if text == "📝 Text":
            st["ui_menu"] = "broadcast"
            st["broadcast_mode"] = "text"
            await update.message.reply_text("Send the broadcast text.", reply_markup=signal_make_broadcast_keyboard())
            return

        if text == "🖼 Photo":
            st["ui_menu"] = "broadcast"
            st["broadcast_mode"] = "photo"
            await update.message.reply_text("Send the photo.", reply_markup=signal_make_broadcast_keyboard())
            return

        if text == "🖼➕📝 Text&Photo":
            st["ui_menu"] = "broadcast"
            st["broadcast_mode"] = "textphoto"
            st["broadcast_pending_photo"] = None
            await update.message.reply_text("Send the photo first, then the caption.", reply_markup=signal_make_broadcast_keyboard())
            return

        if text == "📡 Channel Sent":
            signal_reset_all_modes(st)
            st["ui_menu"] = "channel"
            await update.message.reply_text("📡 Channel Menu", reply_markup=signal_make_channel_keyboard())
            return

        if text == "📄 Channels":
            st["ui_menu"] = "channel"
            msg, kb = await signal_build_channels_list_message_and_kb(context.bot)
            await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
            return

        if text == "➕ Add Channel":
            st["ui_menu"] = "channel"
            st["channel_setup_mode"] = "add"
            await update.message.reply_text("Channel မှ မည်သည့်စာသားမဆို Forward/Share လုပ်ပို့ပါ သို့မဟုတ် Channel ID (-100xxxxxxxxxx) ကို ရိုက်ထည့်ပါ:", reply_markup=signal_make_channel_keyboard())
            return

        if text == "🗑 Remove Channel":
            st["ui_menu"] = "channel"
            st["channel_setup_mode"] = "remove"
            await update.message.reply_text("Send channel IDs (-100xxxxxxxxxx) to remove.", reply_markup=signal_make_channel_keyboard())
            return

        if text == "📄 Show Setting":
            st["ui_menu"] = "channel"
            ch = signal_channels_dict()
            lines = ["MULTI-CHANNEL SETTING", "────────────"]
            if not ch:
                lines.append("(empty)")
            else:
                for sid, cfg in ch.items():
                    title = cfg.get("title", "Unknown")
                    username = cfg.get("username", "")
                    asw_txt = f"ON ({cfg.get('auto_switch_loss_limit', 2)}L)" if cfg.get("auto_switch_enabled") else "OFF"
                    lines.append(f"NAME: {title}")
                    lines.append(f"USERNAME: @{username}" if username else "USERNAME: -")
                    lines.append(f"ID: {sid}")
                    lines.append(f"WINGO: {'RUN' if cfg.get('wingo_running') else 'STOP'}")
                    lines.append(f"TRX  : {'RUN' if cfg.get('trx_running') else 'STOP'}")
                    lines.append(f"STR  : {SIGNAL_STRATEGY_NAMES.get(cfg.get('strategy','NIKO'), cfg.get('strategy','NIKO'))}")
                    lines.append(f"AI_TRT_SKIP: {'ON' if cfg.get('ai_trt_smart_skip') else 'OFF'}")
                    lines.append(f"AUTO_SWITCH: {asw_txt}")
                    lines.append(f"HIST_ON_WIN: {'ON' if cfg.get('history_on_win') else 'OFF'}")
                    lines.append(f"STICKER    : {'ON' if cfg.get('sticker_on', True) else 'OFF'}")
                    lines.append("────────────")
            await update.message.reply_text("\n".join(lines), reply_markup=signal_make_channel_keyboard())
            return

        if text == "🧩 Sticker":
            signal_reset_all_modes(st)
            st["ui_menu"] = "sticker"
            await update.message.reply_text("🧩 Signal Mode Sticker Menu", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if text == "🏆 Set WIN Sticker":
            st["ui_menu"] = "sticker"
            st["sticker_setup_mode"] = "win"
            await update.message.reply_text("Send the Signal WIN sticker.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if text == "💀 Set LOSE Sticker":
            st["ui_menu"] = "sticker"
            st["sticker_setup_mode"] = "lose"
            await update.message.reply_text("Send the Signal LOSE sticker.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if text == "🧹 Clear WIN":
            ADMIN_SETTINGS["win_sticker_id"] = None
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text("✅ Signal WIN sticker cleared.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if text == "🧹 Clear LOSE":
            ADMIN_SETTINGS["lose_sticker_id"] = None
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text("✅ Signal LOSE sticker cleared.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if text == "🧹 Clear BOTH":
            ADMIN_SETTINGS["win_sticker_id"] = None
            ADMIN_SETTINGS["lose_sticker_id"] = None
            signal_save_admin_settings(ADMIN_SETTINGS)
            await update.message.reply_text("✅ Signal WIN/LOSE stickers cleared.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

        if text == "📄 Show Sticker":
            sent = False
            if signal_get_win_sticker("signal"):
                try:
                    await context.bot.send_sticker(chat_id=uid, sticker=signal_get_win_sticker("signal"))
                    sent = True
                except Exception:
                    pass
            if signal_get_lose_sticker("signal"):
                try:
                    await context.bot.send_sticker(chat_id=uid, sticker=signal_get_lose_sticker("signal"))
                    sent = True
                except Exception:
                    pass
            if not sent:
                await update.message.reply_text("No Signal stickers saved.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
            return

    if text == "🤖 Auto Bet":
        st["mode"] = None
        signal_reset_all_modes(st)
        user_mode[uid] = "auto"
        if uid not in auto_user_settings:
            auto_user_settings[uid] = auto_get_default_user_settings()
        auto_user_settings[uid]["manual_mode_active"] = False
        if uid in auto_user_sessions:
            await update.message.reply_text("Switched to Auto Bet Mode (Channel Signals remain active).", reply_markup=auto_make_main_keyboard(True, uid))
        else:
            await update.message.reply_text("Switched to Auto Bet Mode. Please login.", reply_markup=auto_make_login_keyboard())
        return

    if text == "⛔ Stop":
        st["mode"] = None
        signal_reset_pending_for_game(st, "wingo")
        signal_reset_pending_for_game(st, "trx")
        signal_reset_all_modes(st)
        await update.message.reply_text("⛔ Signal Stopped", reply_markup=signal_make_main_keyboard(uid))
        return

    await update.message.reply_text("✅ OK", reply_markup=signal_make_main_keyboard(uid))

# ================= SIGNAL MODE PHOTO/STICKER HANDLERS =================
async def signal_photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    if uid not in ADMINS:
        return
    st = signal_get_state(uid)

    fwd_origin = getattr(update.message, "forward_origin", None)
    fwd_chat = None
    if fwd_origin:
        fwd_chat = getattr(fwd_origin, "chat", None) or getattr(fwd_origin, "sender_chat", None)
    if not fwd_chat:
        fwd_chat = getattr(update.message, "forward_from_chat", None)
    if fwd_chat and getattr(fwd_chat, "type", "") in ("channel", "supergroup") and st.get("channel_setup_mode") == "add":
        signal_add_channel_multi(fwd_chat.id)
        await signal_refresh_channel_info(context.bot, fwd_chat.id)
        if not any(c['id'] == str(fwd_chat.id) for c in saved_channels):
            saved_channels.append({'id': str(fwd_chat.id), 'name': fwd_chat.title or str(fwd_chat.id), 'reliability': 85})
            auto_save_saved_channels()
        st["channel_setup_mode"] = None
        st["ui_menu"] = "channel"
        await update.message.reply_text(
            f"✅ Channel added from forward!\nName: {signal_safe_html(fwd_chat.title or 'Unknown')}\nID: {signal_code_id(fwd_chat.id)}",
            parse_mode=ParseMode.HTML,
            reply_markup=signal_make_channel_keyboard(),
        )
        return

    if st.get("broadcast_mode") == "photo" and update.message.photo:
        file_id = update.message.photo[-1].file_id
        ok, fail = await signal_do_broadcast_photo(context.bot, file_id, None)
        st["broadcast_mode"] = None
        st["ui_menu"] = "broadcast"
        await update.message.reply_text(f"✅ Broadcast done. OK={ok} FAIL={fail}", reply_markup=signal_make_broadcast_keyboard())
        return
    if st.get("broadcast_mode") == "textphoto" and update.message.photo:
        st["broadcast_pending_photo"] = update.message.photo[-1].file_id
        await update.message.reply_text("✅ Photo saved. Now send the caption.", reply_markup=signal_make_broadcast_keyboard())
        return

async def signal_sticker_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        return
    uid = update.effective_user.id
    if uid not in ADMINS:
        return
    st = signal_get_state(uid)
    mode = st.get("sticker_setup_mode")
    if not update.message.sticker:
        return

    fid = update.message.sticker.file_id

    if mode in ("win", "lose"):
        if mode == "win":
            ADMIN_SETTINGS["win_sticker_id"] = fid
        else:
            ADMIN_SETTINGS["lose_sticker_id"] = fid
        signal_save_admin_settings(ADMIN_SETTINGS)
        st["sticker_setup_mode"] = None
        st["ui_menu"] = "sticker"
        await update.message.reply_text("✅ Signal sticker saved.", reply_markup=signal_make_sticker_keyboard(mode="signal"))
        return

    if mode in ("auto_win", "auto_lose"):
        if mode == "auto_win":
            ADMIN_SETTINGS["auto_win_sticker_id"] = fid
        else:
            ADMIN_SETTINGS["auto_lose_sticker_id"] = fid
        signal_save_admin_settings(ADMIN_SETTINGS)
        st["sticker_setup_mode"] = None
        st["ui_menu"] = "auto_sticker"
        await update.message.reply_text("✅ Auto Bet sticker saved.", reply_markup=signal_make_sticker_keyboard(mode="auto"))
        return

    if mode in ("ch_win", "ch_lose"):
        sid = st.get("sticker_target_channel")
        ch = signal_channels_dict()
        if sid and sid in ch:
            if mode == "ch_win":
                ch[sid]["win_sticker_id"] = fid
            else:
                ch[sid]["lose_sticker_id"] = fid
            ADMIN_SETTINGS["channels"] = ch
            signal_save_admin_settings(ADMIN_SETTINGS)
            st["sticker_setup_mode"] = None
            st["sticker_target_channel"] = None
            await update.message.reply_text(
                f"✅ Channel (<code>{sid}</code>) sticker saved!",
                parse_mode=ParseMode.HTML,
                reply_markup=signal_build_channel_detail_kb(sid)
            )
        return

# ================= GLOBAL CHANNEL POST HANDLER =================
async def global_channel_post_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.channel_post
    if not message or not message.text:
        return
    raw = message.text
    source_id = str(message.chat.id)
    logger.info(f"📨 RAW CHANNEL MESSAGE from {source_id}: {raw[:200]}")

    is_tracked = False
    name = "Unknown"

    for ch in saved_channels:
        if ch['id'] == source_id:
            is_tracked = True
            name = ch['name']
            break

    if not is_tracked and source_id in signal_channels_dict():
        is_tracked = True
        name = signal_channels_dict()[source_id].get("title", "Unknown")

    if is_tracked:
        signal = auto_parse_channel_signal(raw, source_id)
        if signal['valid']:
            signal['name'] = name
            signal['used'] = False
            channel_signals[source_id] = signal
            logger.info(f"✅ Signal stored for channel {source_id}: {signal}")
        else:
            logger.warning(f"❌ Failed to parse from channel {source_id}: {raw}")
    else:
        logger.info(f"ℹ️ Message from untracked channel {source_id}: {raw[:100]}")

# ================= JOB QUEUE FUNCTIONS =================
async def signal_global_wingo_loop(context: ContextTypes.DEFAULT_TYPE):
    signal_get_latest_wingo_result(requests.Session())
    for uid in list(signal_user_state.keys()):
        if (uid in ALLOWED_USERS or uid in ADMINS) and signal_get_state(uid)["mode"] == "wingo":
            try:
                await signal_wingo_tick(context, uid)
            except Exception as e:
                logger.error(f"signal wingo tick {uid}: {e}")

async def signal_global_trx_loop(context: ContextTypes.DEFAULT_TYPE):
    if signal_ensure_trx_session() and signal_global_trx_session:
        signal_get_trx_game_issue(signal_global_trx_session)

    for uid in list(signal_user_state.keys()):
        if (uid in ALLOWED_USERS or uid in ADMINS) and signal_get_state(uid)["mode"] == "trx":
            try:
                await signal_trx_tick(context, uid)
            except Exception as e:
                logger.error(f"signal trx tick {uid}: {e}")

async def signal_global_multi_channel_wingo_loop(context: ContextTypes.DEFAULT_TYPE):
    ch = signal_channels_dict()
    active = []
    for sid, cfg in ch.items():
        cid = int(sid)
        st = signal_get_channel_state_multi(cid)
        has_manual_wingo = bool(st.get("manual_ch_pending") and st["manual_ch_pending"].get("game") == "WINGO")
        if cfg.get("wingo_running") or has_manual_wingo:
            active.append(cid)
    if not active:
        return
    latest = signal_get_latest_wingo_result(requests.Session())
    if not latest:
        return
    period = str(latest.get("issueNumber"))
    number_int = int(latest.get("number"))
    for cid in active:
        try:
            await signal_wingo_multi_channel_tick(context, cid, period, number_int)
        except Exception as e:
            logger.error(f"multi wingo tick {cid}: {e}")

async def signal_global_multi_channel_trx_loop(context: ContextTypes.DEFAULT_TYPE):
    ch = signal_channels_dict()
    active = []
    for sid, cfg in ch.items():
        cid = int(sid)
        st = signal_get_channel_state_multi(cid)
        has_manual_trx = bool(st.get("manual_ch_pending") and st["manual_ch_pending"].get("game") == "TRX")
        if cfg.get("trx_running") or has_manual_trx:
            active.append(cid)
    if not active:
        return
    if not signal_ensure_trx_session():
        return
    global signal_global_trx_session
    data = signal_get_trx_game_issue(signal_global_trx_session)
    if not data:
        signal_global_trx_session = None
        if not signal_ensure_trx_session():
            return
        data = signal_get_trx_game_issue(signal_global_trx_session)
        if not data:
            return
    predraw = str(data["predraw"]["issueNumber"])
    settled = str(data["settled"]["issueNumber"])
    settled_num = int(data["settled"]["number"])
    for cid in active:
        try:
            await signal_trx_multi_channel_tick(context, cid, predraw, settled, settled_num)
        except Exception as e:
            logger.error(f"multi trx tick {cid}: {e}")

# ================= ADMIN COMMANDS FOR AUTO MODE =================
async def cmd_allow_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Admin only!")
        return
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /allow {ck lottery_id1} {ck lottery_id2} ...")
        return
    added = []
    for arg in args:
        try:
            bigwin_id = int(arg)
            if bigwin_id in allowed_777bigwin_ids:
                continue
            allowed_777bigwin_ids.add(bigwin_id)
            added.append(bigwin_id)
        except ValueError:
            pass
    auto_save_allowed_users()
    if added:
        await update.message.reply_text(f"✅ Added: {', '.join(str(i) for i in added)}")
    else:
        await update.message.reply_text("No new IDs added.")

async def cmd_remove_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Admin only!")
        return
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /remove {ck lottery_id1} {ck lottery_id2} ...")
        return
    removed = []
    for arg in args:
        try:
            bigwin_id = int(arg)
            if bigwin_id in allowed_777bigwin_ids:
                allowed_777bigwin_ids.remove(bigwin_id)
                removed.append(bigwin_id)
        except ValueError:
            pass
    auto_save_allowed_users()
    if removed:
        await update.message.reply_text(f"✅ Removed: {', '.join(str(i) for i in removed)}")
    else:
        await update.message.reply_text("No IDs removed.")

async def cmd_addchannel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Admin only!")
        return
    args = update.message.text.split()
    if len(args) < 4:
        await update.message.reply_text(
            "Usage: /addchannel ID \"Name\" Confidence\n"
            "Example: /addchannel -100123456 \"Channel Name\" 80")
        return
    if len(saved_channels) >= 10:
        await update.message.reply_text("❌ Max 10 channels allowed!")
        return
    channel_id = args[1]
    name_parts = []
    for i in range(2, len(args)-1):
        name_parts.append(args[i])
    name = ' '.join(name_parts)
    if name.startswith('"') and name.endswith('"'):
        name = name[1:-1]
    try:
        confidence = int(args[-1])
        if confidence < 0 or confidence > 100:
            raise ValueError
    except Exception:
        await update.message.reply_text("Confidence must be a number between 0-100")
        return
    for channel in saved_channels:
        if channel['id'] == channel_id:
            await update.message.reply_text("⚠️ Channel ID already exists. Remove it first.")
            return
    new_channel = {'id': channel_id, 'name': name, 'reliability': confidence}
    saved_channels.append(new_channel)
    auto_save_saved_channels()
    await update.message.reply_text(f"✅ Added Channel:\nName: {name}\nID: {channel_id}\nConf: {confidence}%")

async def cmd_removechannel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Admin only!")
        return
    args = update.message.text.split()
    if len(args) < 2:
        await update.message.reply_text("Usage: /removechannel <ChannelID>")
        return
    channel_id = args[1]
    initial_length = len(saved_channels)
    saved_channels[:] = [ch for ch in saved_channels if ch['id'] != channel_id]
    auto_save_saved_channels()
    if len(saved_channels) < initial_length:
        await update.message.reply_text(f"✅ Channel {channel_id} removed.")
    else:
        await update.message.reply_text("❌ Channel ID not found.")

async def cmd_signal_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("Admin only!")
        return
    if not saved_channels:
        await update.message.reply_text("📡 No channels added yet.")
        return
    msg = "📡 **CHANNEL SIGNAL STATUS**\n\n"
    cur_time = int(time.time()*1000)
    for ch in saved_channels:
        sig = channel_signals.get(ch['id'])
        msg += f"**{ch['name']}**\n"
        if sig:
            age = (cur_time - sig['receivedAt'])//1000
            msg += f"   Period: {sig['period']}\n   Pred: {sig['prediction']}\n   Age: {age}s\n"
        else:
            msg += "   No signal\n"
    await update.message.reply_text(msg)

# ================= MAIN =================
async def post_init(application):
    asyncio.create_task(auto_win_lose_checker(application))
    asyncio.create_task(auto_continuous_signal_checker(application))

def main():
    signal_ensure_trx_session()

    app = ApplicationBuilder().token(SIGNAL_TOKEN).post_init(post_init).build()

    # Signal mode command handlers
    app.add_handler(CommandHandler("start", signal_cmd_start))
    app.add_handler(CommandHandler("myid", signal_cmd_myid))
    app.add_handler(CommandHandler("adduser", signal_cmd_adduser))
    app.add_handler(CommandHandler("removeuser", signal_cmd_removeuser))
    app.add_handler(CommandHandler("list", signal_cmd_list))
    app.add_handler(CommandHandler("gameidlist", cmd_gameid_list))

    # Auto mode admin commands
    app.add_handler(CommandHandler("allow", cmd_allow_handler))
    app.add_handler(CommandHandler("remove", cmd_remove_handler))
    app.add_handler(CommandHandler("addchannel", cmd_addchannel_handler))
    app.add_handler(CommandHandler("removechannel", cmd_removechannel_handler))
    app.add_handler(CommandHandler("signal", cmd_signal_handler))

    # Signal mode callback handlers
    app.add_handler(CallbackQueryHandler(signal_strategy_callback, pattern=r"^strategy:"))
    app.add_handler(CallbackQueryHandler(signal_autoswitch_callback, pattern=r"^sig_asw:"))
    app.add_handler(CallbackQueryHandler(signal_multi_channel_callback, pattern=r"^mch:"))

    # Auto mode callback handlers
    app.add_handler(CallbackQueryHandler(auto_callback_query_handler, pattern=r"^(auto_|manual_)"))

    # Channel post handler
    app.add_handler(MessageHandler(filters.ChatType.CHANNEL, global_channel_post_handler))

    # Signal mode media handlers
    app.add_handler(MessageHandler(filters.Sticker.ALL & filters.ChatType.PRIVATE, signal_sticker_handler))
    app.add_handler(MessageHandler(filters.PHOTO & filters.ChatType.PRIVATE, signal_photo_handler))

    # Main text handler – dispatch based on mode
    async def main_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.channel_post:
            return
        uid = update.effective_user.id
        if uid not in user_mode:
            user_mode[uid] = "signal"
        if user_mode[uid] == "signal":
            await signal_text_message_handler(update, context)
        else:
            await auto_text_message_handler(update, context)

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, main_text_handler))

        # Job queues for signal mode
    app.job_queue.run_repeating(signal_global_wingo_loop, interval=POLL_WINGO, first=3)
    app.job_queue.run_repeating(signal_global_trx_loop, interval=POLL_TRX, first=3)
    app.job_queue.run_repeating(signal_global_multi_channel_wingo_loop, interval=POLL_WINGO, first=3)
    app.job_queue.run_repeating(signal_global_multi_channel_trx_loop, interval=POLL_TRX, first=3)

    logger.info("🚀 Merged bot started with 50% Max Guard, Step-by-Step Back & Updated Channel Signal.")
    app.run_polling()

if __name__ == "__main__":
    main()

