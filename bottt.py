import asyncio
from collections import deque
from datetime import datetime, timedelta
import hashlib
import html
import json
import os
from pathlib import Path
import random
import re
import shutil
import time
from zoneinfo import ZoneInfo

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL_CANDIDATES = [
    m.strip()
    for m in os.getenv(
        "GEMINI_MODELS",
        "gemini-3.5-flash-lite,gemini-2.0-flash,gemini-1.5-flash",
    ).split(",")
    if m.strip()
]
PROXY_URL = os.getenv("BOT_PROXY", "").strip()
TZ = ZoneInfo("Europe/Kyiv")

CREATOR_USER_ID = int(os.getenv("CREATOR_USER_ID", "0") or "0")
CREATOR_USERNAME = "RECRUITIONIN"
ROAST_COOLDOWN_SEC = 5.0

LIGHT_CHANNEL = os.getenv("LIGHT_CHANNEL", "dtek_krem_alerts").strip().lstrip("@")
LIGHT_QUEUE = os.getenv("LIGHT_QUEUE", "6.2").strip()
LIGHT_POLL_INTERVAL_SEC = 60

AI_SESSION_TTL_SEC = 86400.0
AI_MAX_TURNS = 12

SQUAD_USERNAMES = [
    "@vmv2715",
    "@alink_aaa14",
    "@Papoi_Twinks_me",
    "@aniaqqw0",
    "@RECRUITIONIN",
]

SCHEDULE_9_CLASS = {
    "Пн": [
        ("1", "08:30 - 09:15", "Техн.", "КММ"),
        ("2", "09:25 - 10:10", "Нім. м.", "СТВ"),
        ("3", "10:30 - 11:15", "Англ.", "СТВ"),
        ("4", "11:35 - 12:20", "ЗдБД", "КММ"),
        ("5", "12:25 - 13:15", "Геометрія", "МОІ"),
        ("6", "13:25 - 14:10", "Укр. м.", "КАВ"),
        ("7", "14:20 - 15:05", "Фіз-ра", "ШВС"),
    ],
    "Вт": [
        ("1", "08:30 - 09:15", "Алгебра", "МОІ"),
        ("2", "09:25 - 10:10", "Фіз-ра", "ШВС"),
        ("3", "10:30 - 11:15", "Фінансова грамотність", "РСМ"),
        ("4", "11:35 - 12:20", "Геогр.", "РСМ"),
        ("5", "12:25 - 13:15", "Укр. м.", "КАВ"),
        ("6", "13:25 - 14:10", "Англ.", "СТВ"),
        ("7", "14:20 - 15:05", "Укр. літ.", "КАВ"),
    ],
    "Ср": [
        ("1", "08:30 - 09:15", "Ік_ Іст.+Гр. осв.", "ВСЛ"),
        ("2", "09:25 - 10:10", "Укр. м.", "КАВ"),
        ("3", "10:30 - 11:15", "Англ.", "СТВ"),
        ("4", "11:35 - 12:20", "Фізика", "ШАВ"),
        ("5", "12:25 - 13:15", "Нім. м.", "СТВ"),
        ("6", "13:25 - 14:10", "Біол.", "СОЮ"),
        ("7", "14:20 - 15:05", "Зар. літ.", "СЛО"),
        ("8", "15:15 - 16:00", "Хімія", "СОЮ"),
    ],
    "Чт": [
        ("1", "08:30 - 09:15", "Укр. м.", "КАВ"),
        ("2", "09:25 - 10:10", "Фізика", "ШАВ"),
        ("3", "10:30 - 11:15", "Інф.", "ШАВ"),
        ("4", "11:35 - 12:20", "Алгебра", "МОІ"),
        ("5", "12:25 - 13:15", "Укр. літ.", "КАВ"),
        ("6", "13:25 - 14:10", "Фіз-ра", "ШВС"),
    ],
    "Пт": [
        ("1", "08:30 - 09:15", "Алгебра", "МОІ"),
        ("2", "09:25 - 10:10", "Хімія", "СОЮ"),
        ("3", "10:30 - 11:15", "Мист.", "ШММ"),
        ("4", "11:35 - 12:20", "Фізика", "ШАВ"),
        ("5", "12:25 - 13:15", "Ік_ Іст.+Гр. осв.", "ВСЛ"),
        ("6", "13:25 - 14:10", "Геометрія", "МОІ"),
        ("7", "14:20 - 15:05", "Ік_ Іст.+Гр. осв.", "ВСЛ"),
        ("8", "15:15 - 16:00", "Біол.", "СОЮ"),
    ],
}

SUBJECT_ALIASES: dict[str, list[str]] = {
    "Техн.": ["техн", "труд", "технологии", "технології"],
    "Нім. м.": ["нім", "нем", "немец", "німец"],
    "Англ.": ["англ", "английск", "англійськ"],
    "ЗдБД": ["здбд", "безопасн", "безпек", "пожар", "пожеж", "ожз", "здоров"],
    "Геометрія": ["геометр", "геометрі"],
    "Укр. м.": ["укр. м", "укр м", "укр мов", "украинский язык", "українська мова"],
    "Укр. літ.": ["укр. літ", "укр літ", "укр лит", "укр л", "вірш", "стих", "літератур", "литератур"],
    "Фіз-ра": ["фіз", "физ", "физкульт", "фізкульт"],
    "Алгебра": ["алгебр", "матем"],
    "Фінансова грамотність": ["финанс", "фінанс", "грамотн"],
    "Геогр.": ["геогр"],
    "Ік_ Іст.+Гр. осв.": ["іст", "ист", "ік_", "громадян", "граждан"],
    "Фізика": ["фізик", "физик"],
    "Біол.": ["біол", "биол"],
    "Зар. літ.": ["зар", "зарубіж", "зарубеж"],
    "Хімія": ["хім", "хим"],
    "Інф.": ["інф", "инф", "информат", "інформат"],
    "Мист.": ["мист", "искусств", "мистецтв"],
}

DAY_NAMES_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]

REMINDER_STEPS = [
    ("1d", 86400, "за 1 день"),
    ("2h", 7200, "за 2 часа"),
    ("1h", 3600, "за 1 час"),
    ("30m", 1800, "за 30 минут"),
    ("10m", 600, "за 10 минут"),
]

ROAST_STYLES = [
    "брутально, хладнокровно и по делу разнеси обидчика так, чтобы ему стало неловко перед всем чатом, но без истерики и мата",
    "жёстко и метко срежь наглеца одной точной фразой, показав, насколько дешёво звучит его наезд",
    "сухо, жёстко и безжалостно поставь хама на место, чтобы в чате повисла неловкая тишина",
    "брутально и колко опусти шутника по факту его слов, сохраняя ледяное спокойствие и контроль",
]

BASE_DIR = Path(__file__).resolve().parent


def _resolve_data_file() -> str:
    vol_env = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip()
    candidates = [Path(vol_env)] if vol_env else [Path("/data")]
    data_dir = BASE_DIR
    for cand in candidates:
        try:
            cand.mkdir(parents=True, exist_ok=True)
            probe = cand / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            data_dir = cand
            break
        except Exception:
            continue

    target = data_dir / "squad_data.json"
    seed = BASE_DIR / "squad_data.json"
    if not target.exists() and seed.exists() and seed.resolve() != target.resolve():
        try:
            shutil.copy2(seed, target)
        except Exception as e:
            print(f"Не удалось скопировать начальный squad_data.json в {target}: {e}")
    return str(target)


DATA_FILE = _resolve_data_file()
TMP_DIR = str(BASE_DIR / "tmp_media")
BANNER_FILE = str(BASE_DIR / "banner.jpg")
os.makedirs(TMP_DIR, exist_ok=True)


def build_bot() -> Bot:
    if not BOT_TOKEN:
        raise RuntimeError("Не задана переменная окружения BOT_TOKEN")
    if PROXY_URL:
        sess = AiohttpSession(proxy=PROXY_URL, timeout=25)
        return Bot(token=BOT_TOKEN, session=sess)
    return Bot(token=BOT_TOKEN)


bot = build_bot()
dp = Dispatcher()

_ai_client = None
_genai_mod = None
_genai_types_mod = None

_cached_bot_username: str | None = None
_cached_bot_id: int | None = None
_data_lock = asyncio.Lock()
_light_sync_lock = asyncio.Lock()
_last_roast_ts: dict[tuple[int, int], float] = {}
_ai_sessions: dict[tuple[int, int], dict] = {}
_ai_reply_map: dict[int, tuple[int, int]] = {}
_bot_msg_context: dict[int, dict] = {}

GROUP_PERSONA = (
    "Ты — участник и ИИ-помощник группового чата. "
    "Отвечай коротко, естественно и строго по делу — как обычный живой человек в переписке, без пафоса и лишних лекций. "
    "Если просят выполнить домашнее задание или помочь с учёбой — выполни чётко, по шагам и с ответом. "
    "ЗАПРЕЩЕНО: упоминать или додумывать про отключения света, интернет, темноту, бытовые дела или учёбу, "
    "если пользователь сам прямо не спросил об этом. "
    "ЗАПРЕЩЕНО: добавлять непрошеные предложения вроде 'если есть вопросы по...', 'держись', 'обращайся'. "
    "Когда кто-то наезжает или оскорбляет — отвечай брутально, жёстко и метко (1–2 коротких предложения), чтобы обидчику стало неловко, "
    "но без выхода из контроля, без «сама такая» и НИКОГДА не используй слова/образы «зеркало», «отражатель», «посмотри на себя». "
    "НИКОГДА не дерзи и не огрызайся на самого Армена (@recruitionin). "
    "НИКОГДА не придирайся к орфографии и опечаткам и не используй штампы про процессор, перегрев или 'Скайнет'. "
    "СТРОГО: если пользователь написал на украинском языке — отвечай ТОЛЬКО на украинском. Если на русском — ТОЛЬКО на русском."
)

PRIVATE_PERSONA = (
    "Ты — обычный полезный ИИ-собеседник в личном чате. "
    "Отвечай кратко, по делу и без лишних додумок о жизни пользователя, если он сам об этом не написал. "
    "СТРОГО: если пользователь написал на украинском языке — отвечай ТОЛЬКО на украинском. Если на русском — ТОЛЬКО на русском."
)


def _get_genai():
    global _ai_client, _genai_mod, _genai_types_mod
    if not GEMINI_API_KEY:
        raise RuntimeError("Не задана переменная окружения GEMINI_API_KEY")
    if _ai_client is None:
        from google import genai as _g
        from google.genai import types as _gt

        _genai_mod = _g
        _genai_types_mod = _gt
        _ai_client = _genai_mod.Client(api_key=GEMINI_API_KEY)
    return _ai_client, _genai_types_mod


def _make_inline_part(data: bytes, mime_type: str):
    _, genai_types = _get_genai()
    return genai_types.Part.from_bytes(data=data, mime_type=mime_type)


def _generate_sync(
    prompt: str,
    system_instruction: str = "",
    temperature: float = 0.4,
    parts: list | None = None,
) -> str:
    client, genai_types = _get_genai()
    contents = (parts or []) + [prompt]
    last_err: Exception | None = None
    for model_name in MODEL_CANDIDATES:
        try:
            cfg = genai_types.GenerateContentConfig(temperature=temperature)
            current_contents = list(contents)
            if system_instruction:
                try:
                    cfg.system_instruction = system_instruction
                except Exception:
                    current_contents = (parts or []) + [
                        f"Инструкция: {system_instruction}\n\n{prompt}"
                    ]
            resp = client.models.generate_content(
                model=model_name,
                contents=current_contents,
                config=cfg,
            )
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                return txt
        except Exception as e:
            last_err = e
            print(f"Модель {model_name} вернула ошибку: {e}")
    if last_err:
        raise last_err
    return ""


def make_btn(
    text: str,
    *,
    url: str | None = None,
    callback_data: str | None = None,
    style: str | None = None,
) -> InlineKeyboardButton:
    kwargs: dict = {"text": text}
    if url is not None:
        kwargs["url"] = url
    if callback_data is not None:
        kwargs["callback_data"] = callback_data
    if style is not None:
        try:
            return InlineKeyboardButton(**kwargs, style=style)
        except TypeError:
            pass
    return InlineKeyboardButton(**kwargs)


def is_group_chat(message: Message) -> bool:
    return bool(message.chat and message.chat.type in ("group", "supergroup"))


def _group_chat_ids_from_data(data: dict) -> list[int]:
    out: list[int] = []
    for cid in data.get("chats", {}).keys():
        s = str(cid).strip()
        if s.lstrip("-").isdigit():
            val = int(s)
            if val < 0 and val not in out:
                out.append(val)
    return out


def detect_lang(text: str) -> str:
    t = (text or "").lower()
    if re.search(r"[іїєґ]", t):
        return "uk"
    uk_markers = (
        "що", "як", "коли", "де", "чому", "розклад", "домашка", "домашнє",
        "зустріч", "прогулянка", "щоденник", "будь ласка", "привіт", "дякую", "зроби",
        "нагадай", "скасуй", "виконай", "очисти", "фото", "поясни", "розв'яжи", "розвяжи",
        "добрий", "чи", "забудь", "запам'ятай", "видали", "наступн", "середа", "вівторок",
        "світло", "графік", "черга",
    )
    ru_markers = (
        "что", "как", "когда", "где", "почему", "расписание", "домашка", "домашнее",
        "встреча", "встречу", "прогулка", "дневник", "пожалуйста", "привет", "спасибо",
        "сделай", "напомни", "отмени", "выполни", "очисти", "реши", "объясни", "запомни", "удали",
        "свет", "график", "очередь",
    )
    uk_score = sum(1 for w in uk_markers if re.search(rf"\b{re.escape(w)}\b", t))
    ru_score = sum(1 for w in ru_markers if re.search(rf"\b{re.escape(w)}\b", t))
    return "uk" if uk_score > ru_score else "ru"


def is_photo_ai_request(caption: str, is_reply_to_bot: bool, bot_username: str = "") -> bool:
    c = (caption or "").strip().lower()
    if is_reply_to_bot:
        return True
    if not c:
        return False
    if bot_username and f"@{bot_username.lower()}" in c:
        return True
    if re.search(r"(?:^|[\s,.:;!?])(?:ии|ші|бот|ai)(?:$|[\s,.:;!?])", c):
        return True
    if re.search(
        r"\b(сделай|зроби|выполни|виконай|реши|розв'?яжи|розвяжи|проверь|перевір|поясни|объясни|разбери|розбери|помоги|допоможи)\b",
        c,
    ):
        return True
    return False


def is_hw_list_request(text: str) -> bool:
    t = re.sub(r"^/", "", (text or "").strip().lower())
    return t in ("дз", "домашка", "домашнє", "домашнее", "дз список", "домашка список")


def is_light_status_request(text: str) -> tuple[bool, bool]:
    t = re.sub(r"^/", "", (text or "").strip().lower())
    if t in ("свет", "світло", "график света", "графік світла", "свет 6.2", "світло 6.2", "графік", "график"):
        return True, False
    if t in ("свет обновить", "світло оновити", "обновить свет", "оновити світло"):
        return True, True
    return False, False


def parse_forget_command(text: str) -> tuple[bool, str, int | None]:
    t = re.sub(r"^/", "", (text or "").strip().lower())
    m = re.match(
        r"^(?:забудь|удали|удалить|видали|видалити)\s*(?:(дз|домаш\w*|встреч\w*|прогулк\w*|зустріч\w*|прогулян\w*)\s*)?(?:#|№|номер\s*)?(\d+)?$",
        t,
    )
    if not m:
        return False, "any", None
    raw_kind = (m.group(1) or "").strip()
    num = int(m.group(2)) if m.group(2) else None
    if raw_kind.startswith(("дз", "домаш")):
        scope = "hw"
    elif raw_kind.startswith(("встреч", "прогулк", "зустріч", "прогулян")):
        scope = "meet"
    else:
        scope = "any"
    return True, scope, num


def _default_light_state() -> dict:
    return {
        "queue": LIGHT_QUEUE,
        "channel": LIGHT_CHANNEL,
        "seen_posts": {},
        "schedules": {},
        "emergency": False,
        "emergency_note": "",
        "emergency_updated_at": "",
        "sent_alerts": [],
    }


def _sanitize_light_schedules_unlocked(light_state: dict, now_dt: datetime) -> bool:
    schedules = light_state.get("schedules")
    if not isinstance(schedules, dict):
        return False
    today_s = now_dt.strftime("%Y-%m-%d")
    tomorrow_s = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")
    changed = False

    for d_key in list(schedules.keys()):
        if d_key < today_s or d_key > tomorrow_s:
            schedules.pop(d_key, None)
            changed = True
            continue
        entry = schedules.get(d_key)
        if not isinstance(entry, dict):
            schedules.pop(d_key, None)
            changed = True
            continue
        if d_key == tomorrow_s:
            src_post_date = str(entry.get("source_post_date") or "").strip()
            explicit_tomorrow = bool(entry.get("explicit_tomorrow"))
            if src_post_date != today_s or not explicit_tomorrow:
                schedules.pop(d_key, None)
                changed = True
    return changed


def _read_data_unlocked() -> dict:
    default = {"chats": {}, "ai_dialogs": {}, "light": _default_light_state()}
    if not os.path.exists(DATA_FILE):
        return default
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            raw.setdefault("chats", {})
            raw.setdefault("ai_dialogs", {})
            if not isinstance(raw.get("light"), dict):
                raw["light"] = _default_light_state()
            else:
                for k, v in _default_light_state().items():
                    raw["light"].setdefault(k, v)
            if isinstance(raw["chats"], dict) and isinstance(raw["ai_dialogs"], dict):
                _sanitize_light_schedules_unlocked(raw["light"], datetime.now(TZ))
                return raw
    except Exception as e:
        print(f"Ошибка чтения {DATA_FILE}: {e}")
    return default


def _write_data_unlocked(data: dict) -> None:
    tmp_path = f"{DATA_FILE}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, DATA_FILE)
    except Exception as e:
        print(f"Ошибка записи {DATA_FILE}: {e}")
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass


async def _load_persisted_dialog(chat_id: int, user_id: int, reset: bool = False) -> deque[tuple[str, str]]:
    now_mono = time.monotonic()
    key = (chat_id, user_id)
    store_key = f"{chat_id}:{user_id}"

    async with _data_lock:
        data = _read_data_unlocked()
        if reset:
            data["ai_dialogs"].pop(store_key, None)
            _write_data_unlocked(data)
            _ai_sessions[key] = {
                "history": deque(maxlen=AI_MAX_TURNS * 2),
                "updated_at": now_mono,
            }
            return _ai_sessions[key]["history"]

        mem = _ai_sessions.get(key)
        if mem and (now_mono - mem.get("updated_at", 0.0)) <= AI_SESSION_TTL_SEC:
            mem["updated_at"] = now_mono
            return mem["history"]

        saved = data["ai_dialogs"].get(store_key)
        hist: deque[tuple[str, str]] = deque(maxlen=AI_MAX_TURNS * 2)
        if isinstance(saved, dict):
            saved_ts = float(saved.get("updated_at", 0.0) or 0.0)
            if (time.time() - saved_ts) <= AI_SESSION_TTL_SEC:
                for item in saved.get("messages", [])[-(AI_MAX_TURNS * 2):]:
                    if isinstance(item, list) and len(item) == 2:
                        r, t = str(item[0]), str(item[1])
                        if r in ("user", "model"):
                            hist.append((r, t))

        _ai_sessions[key] = {"history": hist, "updated_at": now_mono}
        return hist


async def _save_persisted_dialog(chat_id: int, user_id: int, hist: deque[tuple[str, str]]) -> None:
    now_mono = time.monotonic()
    key = (chat_id, user_id)
    store_key = f"{chat_id}:{user_id}"
    _ai_sessions[key] = {"history": hist, "updated_at": now_mono}

    async with _data_lock:
        data = _read_data_unlocked()
        data["ai_dialogs"][store_key] = {
            "updated_at": time.time(),
            "messages": [[r, t] for r, t in hist],
        }
        _write_data_unlocked(data)


async def _clear_dialog(chat_id: int, user_id: int) -> None:
    await _load_persisted_dialog(chat_id, user_id, reset=True)
    stale_mids = [mid for mid, owner in _ai_reply_map.items() if owner == (chat_id, user_id)]
    for mid in stale_mids:
        _ai_reply_map.pop(mid, None)
        _bot_msg_context.pop(mid, None)


def _build_ai_followup_keyboard(owner_id: int, lang: str = "ru") -> InlineKeyboardMarkup:
    if lang == "uk":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    make_btn("🧹 Очистити діалог", callback_data=f"ai_clear:{owner_id}:uk"),
                    make_btn("🗑 Очистити чат", callback_data=f"chat_clear_ask:{owner_id}:uk"),
                ]
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_btn("🧹 Очистить диалог", callback_data=f"ai_clear:{owner_id}:ru"),
                make_btn("🗑 Очистить чат", callback_data=f"chat_clear_ask:{owner_id}:ru"),
            ]
        ]
    )


def _clean_name_letters(s: str) -> str:
    no_comb = re.sub(r"[\u0300-\u036f\u0488-\u0489]", "", (s or "").lower())
    return re.sub(r"[^a-zа-яіїєґ0-9_]+", "", no_comb)


def is_from_creator_armen(message: Message) -> bool:
    u = message.from_user
    if not u:
        return False
    if CREATOR_USER_ID and u.id == CREATOR_USER_ID:
        return True
    uname = (u.username or "").strip().lstrip("@").lower()
    if uname == CREATOR_USERNAME.lower():
        return True
    cleaned_full = _clean_name_letters(f"{u.first_name or ''} {u.last_name or ''} {uname}")
    return ("армен" in cleaned_full) or ("armen" in cleaned_full) or (CREATOR_USERNAME.lower() in cleaned_full)


def mentions_armen_directly(text: str) -> bool:
    t_clean = _clean_name_letters(text)
    t_low = (text or "").lower()
    return (
        ("армен" in t_low)
        or ("armen" in t_low)
        or ("recruitionin" in t_low)
        or ("армен" in t_clean)
        or ("armen" in t_clean)
        or ("recruitionin" in t_clean)
    )


def looks_like_insult_to_armen(text: str) -> bool:
    t = (text or "").lower().strip()
    if not mentions_armen_directly(t):
        return False
    insults_about_armen = (
        "обезьян", "бибизян", "мавп", "дебил", "ідіот", "идиот",
        "даун", "лох", "чмо", "урод", "дурак", "придурок", "тупой", "тупая", "тупое",
        "чорт", "ебанаш", "ебнут", "сук", "скот", "еблан", "долбо", "гнид",
    )
    return any(w in t for w in insults_about_armen)


def looks_like_insult_to_bot(text: str) -> bool:
    t = (text or "").lower().strip()
    bot_insults = (
        "тупой", "тупая", "тупое", "тупий", "дебил", "ідіот", "идиот",
        "даун", "лох", "чмо", "урод", "дурак", "придурок", "чорт",
        "еблан", "ебанаш", "ебнут", "долбо", "гнид", "мусор", "бесполезн",
    )
    return any(w in t for w in bot_insults)


def _strip_mirror_cliches(text: str, lang: str = "ru") -> str:
    bad_patterns = (
        r"[^.!?…\n]*(?:зеркал\w*|отражател\w*|отражен\w*|дзеркал\w*|відображен\w*)[^.!?…\n]*[.!?…\n]?",
    )
    cleaned = text
    for pat in bad_patterns:
        cleaned = re.sub(pat, "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if cleaned:
        return cleaned
    return (
        "Ти тут навіть на роль масовки не тягнеш — прикрий рот і не ганьбись."
        if lang == "uk"
        else "Ты тут даже на роль массовки не тянешь — закрой рот и не позорься."
    )


def looks_like_completed_hw_statement(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return False
    if re.search(r"^\s*(?:дз|домашка|домашнє|домашнее)\s*[:\-–—]", t):
        return False
    completed_patterns = (
        r"\b(?:мы|ми|я|уже|вже)\s+(?:сделали|зробили|выполнили|виконали|написали|написав|выучили|вивчили|сделал|зробив|доделали|доробили)\b.*\b(?:дз|домаш\w*)\b",
        r"\b(?:дз|домаш\w*)\s+(?:сделан\w*|зроблен\w*|выполнен\w*|виконан\w*|готов\w*|готово)\b",
        r"\b(?:мы|ми)\s+(?:сделали|зробили|выполнили|виконали)\s+(?:дз|домаш\w*)\b",
    )
    return any(re.search(pat, t) for pat in completed_patterns)


def extract_after_dz_prefix(text: str) -> str:
    raw = (text or "").strip()
    if not raw:
        return ""
    m = re.match(
        r"^(?:запомни|запам'ятай|запиши)?\s*(?:дз|домашнє\s+завдання|домашнее\s+задание|домашка|домашнє|домашнее)\b\s*[:\-–—]?\s*(.+)$",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m:
        return m.group(1).strip()
    return ""


def get_chat_bucket(data: dict, chat_id: int) -> dict:
    key = str(chat_id)
    if key not in data["chats"]:
        data["chats"][key] = {
            "hw": [],
            "meetings": [],
            "diary": [],
            "recent": [],
        }
    bucket = data["chats"][key]
    bucket.setdefault("hw", [])
    bucket.setdefault("meetings", [])
    bucket.setdefault("diary", [])
    bucket.setdefault("recent", [])
    return bucket


def parse_tag_command(text: str) -> tuple[bool, str]:
    m = re.match(r"^\s*тег(?:\s+(.*))?$", text or "", flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return False, ""
    return True, (m.group(1) or "").strip()


def build_squad_mentions_text(sender_username: str | None, extra_note: str = "", lang: str = "ru") -> str:
    caller = (sender_username or "").strip().lstrip("@").lower()
    targets: list[str] = []
    seen: set[str] = set()

    for raw_u in SQUAD_USERNAMES:
        clean_u = raw_u.strip().lstrip("@")
        low_u = clean_u.lower()
        if not low_u or low_u in seen:
            continue
        seen.add(low_u)
        if caller and low_u == caller:
            continue
        targets.append(f"@{html.escape(clean_u)}")

    if not targets:
        return "Некого тегать." if lang == "ru" else "Нема кого тегати."

    prefix = f"📣 {html.escape(extra_note)}\n" if extra_note else ("📣 Увага!\n" if lang == "uk" else "📣 Внимание!\n")
    return prefix + " ".join(targets)


def extract_json_object(text: str) -> dict:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if m:
            try:
                obj = json.loads(m.group(0))
                return obj if isinstance(obj, dict) else {}
            except Exception:
                pass
    return {}


def resolve_schedule_day(day_filter: str = "") -> str | None:
    key_map = {
        "пн": "Пн", "понедельник": "Пн", "понеділок": "Пн",
        "вт": "Вт", "вторник": "Вт", "вівторок": "Вт",
        "ср": "Ср", "среда": "Ср", "середа": "Ср",
        "чт": "Чт", "четверг": "Чт", "четвер": "Чт",
        "пт": "Пт", "пятница": "Пт", "п'ятниця": "Пт", "пятниця": "Пт",
    }
    return key_map.get((day_filter or "").strip().lower())


def _canonical_subject(raw_label: str) -> str:
    low = (raw_label or "").lower()
    for canon, aliases in SUBJECT_ALIASES.items():
        if any(a in low for a in aliases):
            return canon
    for day_lessons in SCHEDULE_9_CLASS.values():
        for _, _, subj, _ in day_lessons:
            if subj.lower() in low or low in subj.lower():
                return subj
    return (raw_label or "").strip()


def _lesson_start_minutes(time_slot: str) -> int:
    parts = (time_slot or "").split("-")
    if parts:
        m = re.search(r"(\d{1,2}):(\d{2})", parts[0].strip())
        if m:
            return int(m.group(1)) * 60 + int(m.group(2))
    return 8 * 60 + 30


def _lesson_end_minutes(time_slot: str) -> int:
    parts = (time_slot or "").split("-")
    if len(parts) == 2:
        m = re.search(r"(\d{1,2}):(\d{2})", parts[1].strip())
        if m:
            return int(m.group(1)) * 60 + int(m.group(2))
    return 16 * 60


def find_next_lesson_date(
    subject_label: str,
    from_dt: datetime,
    force_next_day: bool = False,
    explicit_day_short: str | None = None,
) -> str:
    now_mins = from_dt.hour * 60 + from_dt.minute
    target_day = resolve_schedule_day(explicit_day_short or "")

    if target_day:
        target_idx = DAY_NAMES_SHORT.index(target_day)
        cur_idx = from_dt.weekday()
        diff = (target_idx - cur_idx) % 7
        if diff == 0 and (force_next_day or now_mins >= 8 * 60 + 30):
            diff = 7
        cand_dt = from_dt + timedelta(days=diff)
        return f"{cand_dt.strftime('%Y-%m-%d')} ({DAY_NAMES_SHORT[cand_dt.weekday()]})"

    canon = _canonical_subject(subject_label)
    if canon:
        canon_low = canon.lower()
        subj_low = (subject_label or "").lower()
        for offset in range(0, 14):
            cand_dt = from_dt + timedelta(days=offset)
            day_short = DAY_NAMES_SHORT[cand_dt.weekday()]
            for _, time_slot, subj, _ in SCHEDULE_9_CLASS.get(day_short, []):
                s_low = subj.lower()
                matched = (
                    s_low == canon_low
                    or canon_low in s_low
                    or s_low in canon_low
                    or (subj_low and subj_low in s_low)
                )
                if matched:
                    if offset == 0 and (force_next_day or now_mins >= _lesson_start_minutes(time_slot)):
                        continue
                    return f"{cand_dt.strftime('%Y-%m-%d')} ({day_short})"

    offset_start = 1 if (force_next_day or now_mins >= 8 * 60 + 30) else 0
    for offset in range(offset_start, 14):
        cand_dt = from_dt + timedelta(days=offset)
        day_short = DAY_NAMES_SHORT[cand_dt.weekday()]
        if day_short in SCHEDULE_9_CLASS:
            return f"{cand_dt.strftime('%Y-%m-%d')} ({day_short})"

    fallback = from_dt + timedelta(days=1)
    return f"{fallback.strftime('%Y-%m-%d')} ({DAY_NAMES_SHORT[fallback.weekday()]})"


def parse_deadline_to_end_of_day_ts(deadline_str: str) -> float | None:
    if not deadline_str:
        return None
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", deadline_str)
    if not m:
        return None
    try:
        dt = datetime.strptime(m.group(1), "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, tzinfo=TZ
        )
        return dt.timestamp()
    except Exception:
        return None


def prune_expired_hw_unlocked(bucket: dict, now_ts: float) -> bool:
    hw_list = bucket.get("hw", [])
    if not hw_list:
        return False
    kept = []
    changed = False
    for item in hw_list:
        exp_ts = parse_deadline_to_end_of_day_ts(str(item.get("deadline") or ""))
        if exp_ts is not None and now_ts > exp_ts:
            changed = True
            continue
        kept.append(item)
    if changed:
        bucket["hw"] = kept
    return changed


def format_schedule_text(day_filter: str = "", lang: str = "ru") -> str:
    chosen_day = resolve_schedule_day(day_filter)
    days_to_show = [chosen_day] if chosen_day else ["Пн", "Вт", "Ср", "Чт", "Пт"]
    header = (
        f"🗓 Розклад на {chosen_day} (9 клас):" if chosen_day else "🗓 Розклад уроків (9 клас):"
    ) if lang == "uk" else (
        f"🗓 Расписание на {chosen_day} (9 класс):" if chosen_day else "🗓 Расписание уроков (9 класс):"
    )
    lines = [header]
    for d in days_to_show:
        lines.append(f"\n📌 {d}:")
        for num, time_slot, subj, teacher in SCHEDULE_9_CLASS.get(d, []):
            lines.append(f"  {num}. <b>{subj}</b> <i>({teacher})</i> — <code>{time_slot}</code>")
    return "\n".join(lines)


def build_schedule_keyboard(selected_day: str | None = None, lang: str = "ru") -> InlineKeyboardMarkup:
    day_row = []
    for d in ("Пн", "Вт", "Ср", "Чт", "Пт"):
        label = f"• {d} •" if selected_day == d else d
        style = "success" if selected_day == d else "primary"
        day_row.append(make_btn(label, callback_data=f"sched:{lang}:{d}", style=style))
    all_label = "📅 Вся неделя" if lang == "ru" else "📅 Увесь тиждень"
    all_style = "primary" if selected_day is None else None
    bottom_row = [make_btn(all_label, callback_data=f"sched:{lang}:ALL", style=all_style)]
    return InlineKeyboardMarkup(inline_keyboard=[day_row, bottom_row])


async def get_bot_info() -> tuple[int, str]:
    global _cached_bot_username, _cached_bot_id
    if _cached_bot_id is not None:
        return _cached_bot_id, _cached_bot_username or ""
    try:
        me = await asyncio.wait_for(bot.get_me(), timeout=4)
        if me:
            _cached_bot_id = me.id
            _cached_bot_username = me.username or ""
            return _cached_bot_id, _cached_bot_username
    except Exception:
        pass
    env_user = os.getenv("BOT_USERNAME", "").lstrip("@").strip()
    return _cached_bot_id or 0, env_user


async def build_start_keyboard(lang: str = "ru") -> InlineKeyboardMarkup | None:
    _, username = await get_bot_info()
    if not username:
        return None
    btn_text = "➕ Додати до групи" if lang == "uk" else "➕ Добавить в группу"
    return InlineKeyboardMarkup(
        inline_keyboard=[[make_btn(btn_text, url=f"https://t.me/{username}?startgroup=true", style="primary")]]
    )


def looks_like_cancel_meeting(text: str) -> bool:
    t = (text or "").lower()
    cancel_markers = (
        "отмени встреч", "отменить встреч", "встреча отменяется", "отменяем встреч",
        "отмени прогулк", "отменить прогулк", "прогулка отменяется", "отменяем прогулк",
        "скасуй зустріч", "скасувати зустріч", "зустріч скасовується", "скасовуємо зустріч",
        "скасуй прогулян", "скасувати прогулян", "не встретимся", "не зустрінемось",
    )
    return any(m in t for m in cancel_markers)


def _fallback_parse_time(text: str, now_dt: datetime) -> str:
    t = (text or "").lower()
    m = re.search(r"\b(?:в|о|у|на)\s*(\d{1,2})[:.](\d{2})\b", t)
    if not m:
        m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", t)
    if not m:
        m = re.search(r"\b(?:в|о|у|на)\s*(\d{1,2})\b", t)
    if not m:
        return ""
    hour = int(m.group(1))
    minute = int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else 0
    if hour > 23 or minute > 59:
        return ""
    target_dt = now_dt.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if "завтра" in t:
        target_dt += timedelta(days=1)
    elif "сегодня" not in t and "сьогодні" not in t and target_dt <= now_dt:
        target_dt += timedelta(days=1)
    return target_dt.strftime("%Y-%m-%d %H:%M")


def parse_when_to_ts(when_iso: str):
    if not when_iso:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M"):
        try:
            dt = datetime.strptime(when_iso.strip(), fmt).replace(tzinfo=TZ)
            return dt.timestamp()
        except Exception:
            continue
    return None


def _build_initial_sent_reminders(when_iso: str, now_ts: float) -> list[str]:
    target_ts = parse_when_to_ts(when_iso)
    if target_ts is None:
        return []
    remaining = target_ts - now_ts
    already_passed: list[str] = []
    for step_code, seconds_before, _ in REMINDER_STEPS:
        if remaining < seconds_before:
            already_passed.append(step_code)
    return already_passed


_MONTHS_MAP = {
    "січня": 1, "січень": 1, "января": 1, "январь": 1,
    "лютого": 2, "лютий": 2, "февраля": 2, "февраль": 2,
    "березня": 3, "березень": 3, "марта": 3, "март": 3,
    "квітня": 4, "квітень": 4, "апреля": 4, "апрель": 4,
    "травня": 5, "травень": 5, "мая": 5, "май": 5,
    "червня": 6, "червень": 6, "июня": 6, "июнь": 6,
    "липня": 7, "липень": 7, "июля": 7, "июль": 7,
    "серпня": 8, "серпень": 8, "августа": 8, "август": 8,
    "вересня": 9, "вересень": 9, "сентября": 9, "сентябрь": 9,
    "жовтня": 10, "жовтень": 10, "октября": 10, "октябрь": 10,
    "листопада": 11, "листопад": 11, "ноября": 11, "ноябрь": 11,
    "грудня": 12, "грудень": 12, "декабря": 12, "декабрь": 12,
}

_WEEKDAYS_MAP = {
    "понеділок": 0, "понедельник": 0, "пн": 0,
    "вівторок": 1, "вторник": 1, "вт": 1,
    "середа": 2, "середу": 2, "среда": 2, "среду": 2, "ср": 2,
    "четвер": 3, "четверг": 3, "чт": 3,
    "п'ятниця": 4, "пʼятниця": 4, "пятница": 4, "пятницу": 4, "пт": 4,
    "субота": 5, "суботу": 5, "суббота": 5, "субботу": 5, "сб": 5,
    "неділя": 6, "неділю": 6, "воскресенье": 6, "нд": 6,
}


def _normalize_hhmm(raw_t: str) -> str | None:
    m = re.match(r"^(\d{1,2}):(\d{2})$", (raw_t or "").strip())
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh == 24 and mm == 0:
        return "24:00"
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None


def _normalize_intervals(raw_list: list) -> list[list[str]]:
    cleaned: list[tuple[int, int, str, str]] = []
    for item in raw_list or []:
        s_raw = e_raw = ""
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            s_raw, e_raw = str(item[0]), str(item[1])
        elif isinstance(item, dict):
            s_raw = str(item.get("start") or item.get("from") or "")
            e_raw = str(item.get("end") or item.get("to") or "")
        elif isinstance(item, str):
            m = re.search(r"(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})", item)
            if m:
                s_raw, e_raw = m.group(1), m.group(2)

        s_norm = _normalize_hhmm(s_raw)
        e_norm = _normalize_hhmm(e_raw)
        if not s_norm or not e_norm:
            continue
        sh, sm = map(int, s_norm.split(":"))
        eh, em = map(int, e_norm.split(":"))
        s_min = sh * 60 + sm
        e_min = eh * 60 + em
        if e_min <= s_min:
            continue
        cleaned.append((s_min, e_min, s_norm, e_norm))

    cleaned.sort(key=lambda x: x[0])
    merged: list[list[str]] = []
    for s_min, e_min, s_norm, e_norm in cleaned:
        if not merged:
            merged.append([s_norm, e_norm])
            continue
        prev_e_h, prev_e_m = map(int, merged[-1][1].split(":"))
        prev_e_min = prev_e_h * 60 + prev_e_m
        if s_min <= prev_e_min:
            if e_min > prev_e_min:
                merged[-1][1] = e_norm
        else:
            merged.append([s_norm, e_norm])
    return merged


def _format_intervals_lines(intervals: list[list[str]], lang: str = "ru") -> str:
    if not intervals:
        return (
            "• Відключень за графіком немає"
            if lang == "uk"
            else "• Отключений по графику нет"
        )
    no_light = "немає світла" if lang == "uk" else "нет света"
    return "\n".join(f"• <code>{s} – {e}</code> • {no_light}" for s, e in intervals)


def _format_minutes_human(mins: int, lang: str = "ru") -> str:
    mins = max(0, int(mins))
    h, m = divmod(mins, 60)
    if lang == "uk":
        if h and m:
            return f"{h} год {m} хв"
        if h:
            return f"{h} год"
        return f"{m} хв"
    if h and m:
        return f"{h} ч {m} мин"
    if h:
        return f"{h} ч"
    return f"{m} мин"


def _infer_schedule_date_from_text(text: str, post_dt: datetime, now_dt: datetime) -> tuple[str, bool]:
    t_low = (text or "").lower()
    today_s = now_dt.strftime("%Y-%m-%d")
    tomorrow_s = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")
    post_day_base = post_dt.replace(hour=0, minute=0, second=0, microsecond=0)

    if re.search(r"\b(на завтра|завтра)\b", t_low):
        cand = (post_day_base + timedelta(days=1)).strftime("%Y-%m-%d")
        return cand, (cand == tomorrow_s)

    if re.search(r"\b(сьогодні|сегодня|на сьогодні|на сегодня)\b", t_low):
        cand = post_day_base.strftime("%Y-%m-%d")
        return cand, False

    m_iso = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", t_low)
    if m_iso:
        try:
            dt = datetime(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)), tzinfo=TZ)
            cand = dt.strftime("%Y-%m-%d")
            return cand, (cand == tomorrow_s)
        except ValueError:
            pass

    m_full = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(20\d{2})\b", t_low)
    if m_full:
        try:
            dt = datetime(int(m_full.group(3)), int(m_full.group(2)), int(m_full.group(1)), tzinfo=TZ)
            cand = dt.strftime("%Y-%m-%d")
            return cand, (cand == tomorrow_s)
        except ValueError:
            pass

    for m_name, m_num in _MONTHS_MAP.items():
        m_word = re.search(rf"\b(\d{{1,2}})\s+{re.escape(m_name)}\b", t_low)
        if m_word:
            day_num = int(m_word.group(1))
            for yr in (now_dt.year, post_dt.year):
                try:
                    dt = datetime(yr, m_num, day_num, tzinfo=TZ)
                    cand = dt.strftime("%Y-%m-%d")
                    return cand, (cand == tomorrow_s)
                except ValueError:
                    pass

    for w_name, w_idx in _WEEKDAYS_MAP.items():
        if re.search(rf"\b{re.escape(w_name)}\b", t_low):
            diff = (w_idx - post_day_base.weekday()) % 7
            cand = (post_day_base + timedelta(days=diff)).strftime("%Y-%m-%d")
            return cand, (cand == tomorrow_s)

    return post_day_base.strftime("%Y-%m-%d"), False


def _parse_regex_queue_62(post_text: str, post_dt: datetime, now_dt: datetime) -> dict | None:
    t = post_text or ""
    t_low = t.lower()

    if any(w in t_low for w in ("реклам", "reklama_uabot", "cosmolot", "фриспин", "фріспін")):
        return {"kind": "ignore"}

    has_kyiv_obl = any(
        w in t_low
        for w in ("київщин", "київськ", "киевщин", "киевск", "област", "обл.")
    )
    has_only_city = ("у києві" in t_low or "в киеве" in t_low or "м. київ" in t_low) and not has_kyiv_obl
    if has_only_city:
        return {"kind": "ignore"}

    is_emerg = bool(
        re.search(r"\b(екстрені|экстренные|аварійні|аварийные|гав|сгав)\b", t_low)
        and re.search(r"\b(відключен|отключен|застосован|введен)\b", t_low)
    )
    is_emerg_cancel = bool(
        re.search(r"\b(скасовано|отменены|повертаємось|возвращаемся|графіки діють|графики действуют)\b", t_low)
        and re.search(r"\b(екстрені|экстренные|аварійні|аварийные|графік|график)\b", t_low)
    )

    q_esc = re.escape(LIGHT_QUEUE)
    m_block = re.search(
        rf"(?:підгрупа|подгруппа|група|группа|черга|очередь)\s*{q_esc}\b(.*?)(?=(?:підгрупа|подгруппа|група|группа|черга|очередь)\s*\d+\.\d+|підписатись|подписаться|$)",
        t,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if m_block:
        block = m_block.group(1)
        pairs = re.findall(
            r"(?:з|с|від|от)?\s*(\d{1,2}:\d{2})\s*(?:до|[-–—])\s*(\d{1,2}:\d{2})",
            block,
            flags=re.IGNORECASE,
        )
        intervals = _normalize_intervals(pairs)
        target_date, explicit_tomorrow = _infer_schedule_date_from_text(t, post_dt, now_dt)
        return {
            "kind": "schedule",
            "date": target_date,
            "explicit_tomorrow": explicit_tomorrow,
            "is_update": bool(re.search(r"\b(змінили|змінився|оновлен|изменил|обновлен)\b", t_low)),
            "intervals": intervals,
            "note": "",
        }

    target_date, explicit_tomorrow = _infer_schedule_date_from_text(t, post_dt, now_dt)
    if is_emerg:
        first_line = next((ln.strip() for ln in t.splitlines() if ln.strip()), "Екстрені відключення на Київщині")
        return {
            "kind": "emergency",
            "date": target_date,
            "explicit_tomorrow": explicit_tomorrow,
            "is_update": True,
            "intervals": [],
            "note": first_line[:220],
        }

    if is_emerg_cancel:
        first_line = next((ln.strip() for ln in t.splitlines() if ln.strip()), "Повернення до стабілізаційних графіків")
        return {
            "kind": "emergency_off",
            "date": target_date,
            "explicit_tomorrow": explicit_tomorrow,
            "is_update": True,
            "intervals": [],
            "note": first_line[:220],
        }

    return None


async def _parse_light_post_with_ai(
    post_text: str,
    image_bytes: bytes | None,
    post_dt: datetime,
    now_dt: datetime,
) -> dict:
    today_s = now_dt.strftime("%Y-%m-%d")
    tomorrow_s = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")
    post_dt_s = post_dt.strftime("%Y-%m-%d %H:%M (%A)")
    parts = [_make_inline_part(image_bytes, "image/jpeg")] if image_bytes else None

    prompt = (
        f"Текущее время (Europe/Kyiv): {now_dt.strftime('%Y-%m-%d %H:%M (%A)')}. Сегодня: {today_s}, завтра: {tomorrow_s}.\n"
        f"Дата и время публикации этого поста в канале: {post_dt_s}.\n"
        f"Нужна ТОЛЬКО Киевская область и ТОЛЬКО очередь/подгруппа {LIGHT_QUEUE}.\n"
        f"Текст поста из канала @{LIGHT_CHANNEL}:\n«{post_text or '(только картинка)'}»\n\n"
        "Определи ДАТУ графика по тексту, картинке и времени публикации поста:\n"
        f"- Если пост опубликован вчера ({(now_dt - timedelta(days=1)).strftime('%Y-%m-%d')}) и в нём написано 'на вівторок, 15 грудня' или 'на завтра' — это график на СЕГОДНЯ ({today_s}), а НЕ на {tomorrow_s}!\n"
        f"- Ставь date='{tomorrow_s}' и explicit_tomorrow=true ТОЛЬКО если график действительно относится к {tomorrow_s} (например, опубликован сегодня {today_s} с пометкой 'на завтра' / 'на середу, 16 грудня').\n"
        "Извлеки ВСЕ интервалы ОТКЛЮЧЕНИЯ света (когда света НЕТ) строго для группы/очереди "
        f"{LIGHT_QUEUE} (перечёркнутая лампочка = нет света; полулампочка с крестиком = полчаса без света).\n"
        "Верни ТОЛЬКО валидный JSON:\n"
        "{\n"
        '  "kind": "ignore" | "schedule" | "emergency" | "emergency_off",\n'
        '  "date": "YYYY-MM-DD",\n'
        '  "explicit_tomorrow": true/false,\n'
        '  "is_update": true/false,\n'
        '  "intervals": [["02:30", "06:00"], ["12:00", "17:30"], ["23:00", "24:00"]],\n'
        '  "note": "краткая суть сообщения в 1 строку"\n'
        "}"
    )

    try:
        raw = await asyncio.to_thread(
            _generate_sync,
            prompt,
            "Ты — точный парсер графиков отключений электроэнергии ДТЭК Киевской области. Отвечай строго валидным JSON.",
            0.05,
            parts,
        )
    except Exception as e:
        print(f"Ошибка Gemini _parse_light_post_with_ai: {e}")
        return {"kind": "ignore"}

    parsed = extract_json_object(raw)
    kind = str(parsed.get("kind") or "ignore").strip()
    if kind not in ("ignore", "schedule", "emergency", "emergency_off"):
        kind = "ignore"

    inferred_date, inferred_explicit_tomorrow = _infer_schedule_date_from_text(post_text, post_dt, now_dt)
    raw_date = str(parsed.get("date") or "").strip()
    post_is_today = post_dt.strftime("%Y-%m-%d") == today_s

    if post_text.strip():
        date_str = inferred_date
        explicit_tomorrow = inferred_explicit_tomorrow and post_is_today
    elif raw_date in (today_s, tomorrow_s):
        date_str = raw_date
        explicit_tomorrow = (raw_date == tomorrow_s) and post_is_today and bool(parsed.get("explicit_tomorrow"))
    else:
        date_str = inferred_date
        explicit_tomorrow = False

    if date_str == tomorrow_s and not explicit_tomorrow:
        date_str = today_s

    intervals = _normalize_intervals(parsed.get("intervals") or [])
    return {
        "kind": kind,
        "date": date_str,
        "explicit_tomorrow": explicit_tomorrow,
        "is_update": bool(parsed.get("is_update")),
        "intervals": intervals,
        "note": str(parsed.get("note") or "").strip()[:240],
    }


def _extract_posts_from_tg_web_html(page_html: str) -> list[dict]:
    posts: list[dict] = []
    chunks = re.split(r'(?=<div class="tgme_widget_message_wrap\b)', page_html)
    for ch in chunks:
        m_post = re.search(r'data-post="([^"]+)"', ch)
        if not m_post:
            continue
        post_id = m_post.group(1).strip()

        post_dt = datetime.now(TZ)
        m_time = re.search(r'<time[^>]+datetime="([^"]+)"', ch)
        if m_time:
            try:
                raw_iso = m_time.group(1).strip().replace("Z", "+00:00")
                post_dt = datetime.fromisoformat(raw_iso).astimezone(TZ)
            except Exception:
                pass

        m_txt = re.search(
            r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            ch,
            flags=re.DOTALL,
        )
        raw_txt = m_txt.group(1) if m_txt else ""
        raw_txt = re.sub(r"<br\s*/?>", "\n", raw_txt, flags=re.IGNORECASE)
        raw_txt = re.sub(r"<[^>]+>", "", raw_txt)
        clean_txt = html.unescape(raw_txt).strip()

        img_urls: list[str] = []
        for m_bg in re.finditer(
            r'tgme_widget_message_photo_wrap[^>]*style="[^"]*background-image:url\(\'([^\']+)\'\)',
            ch,
        ):
            u = html.unescape(m_bg.group(1)).strip()
            if u and u not in img_urls:
                img_urls.append(u)

        if clean_txt or img_urls:
            posts.append({
                "id": post_id,
                "text": clean_txt,
                "images": img_urls,
                "post_dt": post_dt,
            })
    return posts[-10:]


async def _fetch_channel_posts_and_media() -> list[dict]:
    url = f"https://t.me/s/{LIGHT_CHANNEL}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "uk-UA,uk;q=0.9,ru;q=0.8",
    }
    proxy = PROXY_URL or None
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.get(url, proxy=proxy) as resp:
            if resp.status != 200:
                print(f"Канал @{LIGHT_CHANNEL} вернул HTTP {resp.status}")
                return []
            page_html = await resp.text()
        return _extract_posts_from_tg_web_html(page_html)


async def _download_image_bytes(img_url: str) -> bytes | None:
    if not img_url:
        return None
    timeout = aiohttp.ClientTimeout(total=20)
    proxy = PROXY_URL or None
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "Mozilla/5.0"}) as session:
            async with session.get(img_url, proxy=proxy) as resp:
                if resp.status == 200:
                    data = await resp.read()
                    if data and len(data) < 8 * 1024 * 1024:
                        return data
    except Exception as e:
        print(f"Не удалось скачать картинку графика ({img_url}): {e}")
    return None


def _is_post_relevant_to_light(post_text: str, has_images: bool) -> bool:
    t = (post_text or "").lower()
    if any(w in t for w in ("реклам", "reklama_uabot", "cosmolot", "фриспин", "фріспін")):
        return False
    light_words = (
        "графік", "график", "відключен", "отключен", "світл", "свет",
        "черг", "очеред", "підгруп", "подгруп", "екстрені", "экстренные",
        "аварійні", "аварийные", "дтек", "дтэк", LIGHT_QUEUE.lower(),
    )
    if any(w in t for w in light_words):
        return True
    return has_images


async def sync_light_channel(notify_chats: bool = True) -> list[str]:
    async with _light_sync_lock:
        try:
            posts = await _fetch_channel_posts_and_media()
        except Exception as e:
            print(f"Ошибка получения постов @{LIGHT_CHANNEL}: {e}")
            return []

        if not posts:
            return []

        now_dt = datetime.now(TZ)
        today_s = now_dt.strftime("%Y-%m-%d")
        tomorrow_s = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")

        async with _data_lock:
            data = _read_data_unlocked()
            light_state = data["light"]
            seen_posts: dict = light_state.setdefault("seen_posts", {})
            is_initial_seed = len(seen_posts) == 0 and not (light_state.get("schedules") or {})
            group_chat_ids = _group_chat_ids_from_data(data)

        to_process: list[tuple[dict, str]] = []
        for p in posts:
            digest = hashlib.sha256(
                f"{p['text']}|{'|'.join(p['images'])}".encode("utf-8", errors="ignore")
            ).hexdigest()[:20]
            if seen_posts.get(p["id"]) == digest:
                continue
            to_process.append((p, digest))

        if not to_process:
            return []

        announcements: list[str] = []

        for p, digest in to_process:
            p_text = p["text"]
            p_imgs = p["images"]
            p_dt: datetime = p.get("post_dt") or now_dt
            p_date_s = p_dt.strftime("%Y-%m-%d")
            is_fresh_post = (now_dt - p_dt).total_seconds() <= 6 * 3600

            if not _is_post_relevant_to_light(p_text, bool(p_imgs)):
                async with _data_lock:
                    data = _read_data_unlocked()
                    data["light"]["seen_posts"][p["id"]] = digest
                    _write_data_unlocked(data)
                continue

            parsed = _parse_regex_queue_62(p_text, p_dt, now_dt)
            if p_imgs and (parsed is None or not parsed.get("intervals")):
                img_bytes = await _download_image_bytes(p_imgs[0])
                ai_parsed = await _parse_light_post_with_ai(p_text, img_bytes, p_dt, now_dt)
                if ai_parsed.get("kind") != "ignore":
                    parsed = ai_parsed
            elif parsed is None:
                parsed = await _parse_light_post_with_ai(p_text, None, p_dt, now_dt)

            async with _data_lock:
                data = _read_data_unlocked()
                lstate = data["light"]
                lstate["seen_posts"][p["id"]] = digest
                if len(lstate["seen_posts"]) > 80:
                    for old_k in list(lstate["seen_posts"].keys())[:-60]:
                        lstate["seen_posts"].pop(old_k, None)

                _sanitize_light_schedules_unlocked(lstate, now_dt)
                schedules: dict = lstate.setdefault("schedules", {})

                kind = parsed.get("kind", "ignore")
                d_str = str(parsed.get("date") or today_s).strip()
                explicit_tomorrow = bool(parsed.get("explicit_tomorrow")) and (p_date_s == today_s)

                if d_str < today_s:
                    _write_data_unlocked(data)
                    continue

                if d_str > tomorrow_s or (d_str == tomorrow_s and not explicit_tomorrow):
                    _write_data_unlocked(data)
                    continue

                if kind == "emergency":
                    was_emerg = bool(lstate.get("emergency"))
                    note = parsed.get("note") or "Екстрені відключення на Київщині"
                    lstate["emergency"] = True
                    lstate["emergency_note"] = note
                    lstate["emergency_updated_at"] = now_dt.strftime("%Y-%m-%d %H:%M")
                    if not was_emerg and (not is_initial_seed or is_fresh_post):
                        announcements.append(
                            f"🚨 <b>Екстрені відключення</b>\n"
                            f"🏠 Київська обл. • черга {LIGHT_QUEUE}\n\n"
                            f"{html.escape(note)}"
                        )

                elif kind == "emergency_off":
                    was_emerg = bool(lstate.get("emergency"))
                    note = parsed.get("note") or "Повернення до стабілізаційних графіків"
                    lstate["emergency"] = False
                    lstate["emergency_note"] = ""
                    if was_emerg and (not is_initial_seed or is_fresh_post):
                        announcements.append(
                            f"✅ <b>Екстрені відключення скасовано</b>\n"
                            f"🏠 Київська обл. • черга {LIGHT_QUEUE}\n\n"
                            f"{html.escape(note)}"
                        )

                elif kind == "schedule":
                    new_intervals = _normalize_intervals(parsed.get("intervals") or [])
                    old_entry = schedules.get(d_str)
                    old_intervals = old_entry.get("intervals") if isinstance(old_entry, dict) else None

                    if old_intervals != new_intervals:
                        schedules[d_str] = {
                            "intervals": new_intervals,
                            "updated_at": now_dt.strftime("%Y-%m-%d %H:%M"),
                            "source_post_date": p_date_s,
                            "explicit_tomorrow": explicit_tomorrow,
                        }
                        sent_alerts = lstate.setdefault("sent_alerts", [])
                        lstate["sent_alerts"] = [
                            k for k in sent_alerts if f":{d_str}:" not in k
                        ]
                        if lstate.get("emergency") and d_str >= today_s:
                            lstate["emergency"] = False
                            lstate["emergency_note"] = ""

                        if not is_initial_seed or is_fresh_post:
                            day_label = (
                                f"сьогодні ({d_str})"
                                if d_str == today_s
                                else f"завтра ({d_str})"
                            )
                            title = (
                                f"⚠️ <b>Графік на {day_label} змінився</b>"
                                if old_intervals is not None or parsed.get("is_update")
                                else f"💡 <b>Графік відключень на {day_label}</b>"
                            )
                            announcements.append(
                                f"{title}\n"
                                f"🏠 Київська обл. • черга {LIGHT_QUEUE}\n\n"
                                f"{_format_intervals_lines(new_intervals, lang='uk')}"
                            )

                _write_data_unlocked(data)

        if notify_chats and announcements and group_chat_ids:
            dedup_announcements = list(dict.fromkeys(announcements))
            for msg_html in dedup_announcements:
                for cid in group_chat_ids:
                    try:
                        await bot.send_message(cid, msg_html, parse_mode="HTML")
                    except Exception as e:
                        print(f"Не удалось отправить график света в группу {cid}: {e}")

        return announcements


def build_light_status_message(light_state: dict, now_dt: datetime, lang: str = "ru") -> str:
    today_s = now_dt.strftime("%Y-%m-%d")
    tomorrow_s = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")
    schedules: dict = light_state.get("schedules") or {}

    if light_state.get("emergency"):
        note = html.escape(str(light_state.get("emergency_note") or ""))
        if lang == "uk":
            return (
                f"🚨 <b>Екстрені відключення</b>\n"
                f"🏠 Київська обл. • черга {LIGHT_QUEUE}\n\n"
                f"{note}"
            )
        return (
            f"🚨 <b>Экстренные отключения</b>\n"
            f"🏠 Киевская обл. • очередь {LIGHT_QUEUE}\n\n"
            f"{note}"
        )

    today_obj = schedules.get(today_s)
    tomorrow_obj = schedules.get(tomorrow_s)

    if not today_obj and not tomorrow_obj:
        return (
            f"ℹ️ Графік для черги <b>{LIGHT_QUEUE}</b> ще не завантажений з @{LIGHT_CHANNEL}. Натисни /свет обновить через хвилину."
            if lang == "uk"
            else f"ℹ️ График для очереди <b>{LIGHT_QUEUE}</b> ещё не загружен из @{LIGHT_CHANNEL}. Напиши <code>свет обновить</code>."
        )

    lines: list[str] = []
    if today_obj:
        intervals = today_obj.get("intervals") or []
        now_min = now_dt.hour * 60 + now_dt.minute
        current_off_end: int | None = None
        next_off_start: int | None = None
        next_off_end: int | None = None

        for s_str, e_str in intervals:
            sh, sm = map(int, s_str.split(":"))
            eh, em = map(int, e_str.split(":"))
            s_min = sh * 60 + sm
            e_min = eh * 60 + em
            if s_min <= now_min < e_min:
                current_off_end = e_min
                break
            if s_min > now_min and next_off_start is None:
                next_off_start = s_min
                next_off_end = e_min

        if current_off_end is not None:
            left_m = current_off_end - now_min
            end_hhmm = f"{current_off_end // 60:02d}:{current_off_end % 60:02d}"
            status_line = (
                f"🌑 <b>Зараз світла немає</b> (черга {LIGHT_QUEUE})\n"
                f"💡 Увімкнуть о <code>{end_hhmm}</code> (через {_format_minutes_human(left_m, 'uk')})"
                if lang == "uk"
                else f"🌑 <b>Сейчас света нет</b> (очередь {LIGHT_QUEUE})\n"
                f"💡 Включат в <code>{end_hhmm}</code> (через {_format_minutes_human(left_m, 'ru')})"
            )
        elif next_off_start is not None and next_off_end is not None:
            left_m = next_off_start - now_min
            st_hhmm = f"{next_off_start // 60:02d}:{next_off_start % 60:02d}"
            en_hhmm = f"{next_off_end // 60:02d}:{next_off_end % 60:02d}"
            status_line = (
                f"💡 <b>Зараз світло є</b> (черга {LIGHT_QUEUE})\n"
                f"⚠️ Наступне відключення о <code>{st_hhmm}</code> – <code>{en_hhmm}</code> (через {_format_minutes_human(left_m, 'uk')})"
                if lang == "uk"
                else f"💡 <b>Сейчас свет есть</b> (очередь {LIGHT_QUEUE})\n"
                f"⚠️ Следующее отключение в <code>{st_hhmm}</code> – <code>{en_hhmm}</code> (через {_format_minutes_human(left_m, 'ru')})"
            )
        else:
            status_line = (
                f"💡 <b>Зараз світло є</b> (черга {LIGHT_QUEUE}) — до кінця доби відключень більше немає."
                if lang == "uk"
                else f"💡 <b>Сейчас свет есть</b> (очередь {LIGHT_QUEUE}) — до конца суток отключений больше нет."
            )

        lines.append(status_line)
        lines.append(
            f"\n📅 <b>Графік на сьогодні ({today_s}):</b>\n{_format_intervals_lines(intervals, lang)}"
            if lang == "uk"
            else f"\n📅 <b>График на сегодня ({today_s}):</b>\n{_format_intervals_lines(intervals, lang)}"
        )

    if tomorrow_obj:
        t_intervals = tomorrow_obj.get("intervals") or []
        lines.append(
            f"\n📆 <b>Графік на завтра ({tomorrow_s}):</b>\n{_format_intervals_lines(t_intervals, lang)}"
            if lang == "uk"
            else f"\n📆 <b>График на завтра ({tomorrow_s}):</b>\n{_format_intervals_lines(t_intervals, lang)}"
        )

    return "\n".join(lines)


def _collect_due_light_alerts_unlocked(light_state: dict, now_dt: datetime) -> tuple[list[str], bool]:
    if light_state.get("emergency"):
        return [], False

    schedules: dict = light_state.get("schedules") or {}
    sent_alerts: list = light_state.setdefault("sent_alerts", [])
    today_s = now_dt.strftime("%Y-%m-%d")
    tomorrow_s = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")
    now_ts = now_dt.timestamp()

    events: list[tuple[str, float, str]] = []
    for d_str in (today_s, tomorrow_s):
        day_obj = schedules.get(d_str)
        if not isinstance(day_obj, dict):
            continue
        try:
            base_day = datetime.strptime(d_str, "%Y-%m-%d").replace(tzinfo=TZ)
        except ValueError:
            continue

        for s_str, e_str in day_obj.get("intervals") or []:
            sh, sm = map(int, s_str.split(":"))
            eh, em = map(int, e_str.split(":"))
            start_dt = base_day + timedelta(hours=sh, minutes=sm)
            end_dt = base_day + timedelta(hours=eh, minutes=em)
            start_ts = start_dt.timestamp()
            end_ts = end_dt.timestamp()

            events.append((
                f"off30:{d_str}:{s_str}",
                start_ts - 1800,
                f"⚠️ <b>Через 30 хв відключення світла</b>\n"
                f"🏠 Київська обл. • черга {LIGHT_QUEUE}\n\n"
                f"Світла не буде з <code>{s_str}</code> до <code>{e_str}</code>.",
            ))
            events.append((
                f"on30:{d_str}:{e_str}",
                end_ts - 1800,
                f"⏳ <b>Через 30 хв мають дати світло</b>\n"
                f"🏠 Київська обл. • черга {LIGHT_QUEUE}\n\n"
                f"Увімкнення за графіком о <code>{e_str}</code>.",
            ))
            events.append((
                f"on0:{d_str}:{e_str}",
                end_ts,
                f"⚡ <b>За графіком світло вже мають дати</b>\n"
                f"🏠 Київська обл. • черга {LIGHT_QUEUE}",
            ))

    alerts_to_send: list[str] = []
    changed = False
    for key, trigger_ts, msg_html in events:
        if key in sent_alerts:
            continue
        diff = now_ts - trigger_ts
        if 0 <= diff <= 600:
            alerts_to_send.append(msg_html)
            sent_alerts.append(key)
            changed = True
        elif diff > 600:
            sent_alerts.append(key)
            changed = True

    if len(sent_alerts) > 120:
        light_state["sent_alerts"] = sent_alerts[-80:]
        changed = True

    return alerts_to_send, changed


async def light_channel_worker():
    await asyncio.sleep(3)
    while True:
        try:
            await sync_light_channel(notify_chats=True)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"Ошибка в light_channel_worker: {e}")
        await asyncio.sleep(LIGHT_POLL_INTERVAL_SEC)


def should_call_ai_analyzer(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return False

    if looks_like_completed_hw_statement(t):
        return False

    if looks_like_insult_to_armen(t):
        return True

    if looks_like_cancel_meeting(t):
        return True

    if re.search(
        r"\b(запомни|запам'ятай|запиши|в дневник|у щоденник)\b",
        t,
    ):
        return True

    if re.search(
        r"\b(встреча|встречу|зустріч|прогулка|прогулку|прогулянка|созвон)\b",
        t,
    ) and re.search(r"\b(?:в|о|у|на)?\s*\d{1,2}(?:[:.]\d{2})?\b", t):
        return True

    if re.search(
        r"\b(дз|домашка|домашнє|домашнее|ст\.?|стр\.?|сторінка|страница|параграф|§|впр\.?|упр\.?|задача|задачі|вірш|стих|доповідь|доклад)\b",
        t,
    ):
        return True

    return False


async def analyze_message_with_ai(sender_name: str, text: str, bucket: dict, is_creator: bool = False) -> dict:
    if looks_like_completed_hw_statement(text):
        return {
            "category": "ignore",
            "summary": "",
            "subject": "",
            "deadline": "",
            "when_iso": "",
            "place": "",
            "cancel_query": "",
        }

    now_dt = datetime.now(TZ)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M (%A)")
    existing_hw = "\n".join(
        f"{i}. {x.get('text', '')} (до: {x.get('deadline', '')})"
        for i, x in enumerate(bucket.get("hw", [])[-15:], 1)
    )
    existing_meets = "\n".join(
        f"- {x.get('when_iso', '')}: {x.get('title', '')}" for x in bucket.get("meetings", [])[-15:]
    )

    prompt = (
        f"Текущее время (Europe/Kyiv): {now_str}\n"
        f"Участник написал: {sender_name}\n"
        f"Сообщение: {text}\n\n"
        f"Уже сохранённое ДЗ:\n{existing_hw or 'нет'}\n"
        f"Уже сохранённые встречи/прогулки:\n{existing_meets or 'нет'}\n\n"
        "Определи категорию сообщения в групповом чате (не сохраняй случайную болтовню, вопросы и сообщения о том, что ДЗ уже сделали):\n"
        "1) category = 'hw' — новое домашнее задание (в т.ч. 'дз ...', 'запомни дз ...', 'алгебра ст 101 11.9'). Если пишут 'мы сделали дз / дз сделано' — это НЕ 'hw', а 'ignore'.\n"
        "2) category = 'meet' — конкретная встреча, прогулка или созвон с указанием времени/даты (например 'встреча сегодня 16:00' -> 'YYYY-MM-DD 16:00').\n"
        "3) category = 'cancel_meet' — если просят отменить/скасувати встречу или прогулку.\n"
        "4) category = 'diary' — явная запись в дневник ('в дневник ...', 'у щоденник ...').\n"
        "5) category = 'insult' — если ДРУГОЙ участник напрямую оскорбляет или обзывает Армена. Если пишет сам Армен — это НЕ 'insult'.\n"
        "6) category = 'ignore' — обычный разговор, флуд, эмоции, вопросы, сообщения что ДЗ уже сделано.\n\n"
        "Ответь ТОЛЬКО валидным JSON без markdown:\n"
        "{\n"
        '  "category": "ignore" | "hw" | "meet" | "cancel_meet" | "diary" | "insult",\n'
        '  "summary": "полная формулировка задания вместе с предметом и деталями или пустая строка",\n'
        '  "subject": "предмет/тема или пустая строка",\n'
        '  "deadline": "срок/дата или пустая строка",\n'
        '  "next_day": true/false,\n'
        '  "when_iso": "YYYY-MM-DD HH:MM для встречи/прогулки или пустая строка",\n'
        '  "place": "место встречи/прогулки или пустая строка",\n'
        '  "cancel_query": "что именно отменяют или пустая строка"\n'
        "}"
    )

    try:
        raw = await asyncio.to_thread(
            _generate_sync,
            prompt,
            "Ты — внимательный секретарь группового чата. Отвечай строго валидным JSON.",
            0.05,
        )
    except Exception as e:
        print(f"Ошибка Gemini analyze_message_with_ai: {e}")
        raw = ""

    parsed = extract_json_object(raw)
    cat = parsed.get("category", "ignore")
    if cat not in ("ignore", "hw", "meet", "cancel_meet", "diary", "insult"):
        cat = "ignore"

    if is_creator and cat == "insult":
        cat = "ignore"

    if cat == "hw" and looks_like_completed_hw_statement(text):
        cat = "ignore"

    if (not is_creator) and cat != "insult" and looks_like_insult_to_armen(text):
        cat = "insult"
    elif cat == "ignore" and looks_like_cancel_meeting(text):
        cat = "cancel_meet"

    t_low = (text or "").lower()
    if cat == "ignore" and (not looks_like_completed_hw_statement(text)) and re.search(r"\b(?:запомни|запам'ятай|запиши)\s+(?:дз|домаш\w*)\b", t_low):
        cat = "hw"
    elif cat == "ignore" and re.search(r"\b(?:запомни|запам'ятай|запиши)\s+(?:встреч\w*|прогулк\w*|зустріч\w*|прогулян\w*)\b", t_low):
        cat = "meet"

    after_dz = extract_after_dz_prefix(text)
    clean_summary = after_dz or str(parsed.get("summary") or "").strip()
    if not clean_summary:
        clean_summary = re.sub(
            r"^(?:запомни|запам'ятай|запиши)\s+(?:дз|домаш\w*|встреч\w*|прогулк\w*|зустріч\w*|прогулян\w*)?\s*[:\-–—]?\s*",
            "",
            text.strip(),
            flags=re.IGNORECASE,
        ).strip() or text.strip()

    subj_clean = str(parsed.get("subject") or "").strip()
    if cat == "hw":
        canon = _canonical_subject(clean_summary or subj_clean)
        if canon and canon != (clean_summary or subj_clean):
            subj_clean = canon

    next_day_flag = (
        bool(parsed.get("next_day"))
        or bool(re.search(r"\b(?:на завтра|на следующий|на наступн\w*|следующий|наступн\w*)\b", t_low))
    )
    deadline_str = str(parsed.get("deadline") or "").strip()
    if cat == "hw" and not deadline_str:
        deadline_str = find_next_lesson_date(subj_clean or clean_summary or text, now_dt, force_next_day=next_day_flag)

    when_iso = str(parsed.get("when_iso") or "").strip()
    if cat == "meet" and not when_iso:
        when_iso = _fallback_parse_time(text, now_dt)

    return {
        "category": cat,
        "summary": clean_summary,
        "subject": subj_clean,
        "deadline": deadline_str,
        "when_iso": when_iso,
        "place": str(parsed.get("place") or "").strip(),
        "cancel_query": str(parsed.get("cancel_query") or "").strip(),
    }


async def plan_hw_reschedule_with_ai(
    reply_text: str,
    replied_bot_text: str,
    hw_items: list[dict],
    lang: str = "ru",
) -> dict:
    now_dt = datetime.now(TZ)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M (%A)")
    hw_lines = "\n".join(
        f"{i}. {x.get('text', '')} (сейчас до: {x.get('deadline') or 'не указан'})"
        for i, x in enumerate(hw_items, 1)
    )
    schedule_lines = []
    for d in ("Пн", "Вт", "Ср", "Чт", "Пт"):
        subjs = ", ".join(s for _, _, s, _ in SCHEDULE_9_CLASS.get(d, []))
        schedule_lines.append(f"{d}: {subjs}")

    prompt = (
        f"Сейчас {now_str}.\n"
        f"Расписание 9 класса:\n" + "\n".join(schedule_lines) + "\n\n"
        f"Текущий список сохранённого ДЗ:\n{hw_lines or 'пусто'}\n\n"
        f"Сообщение бота, на которое ответили:\n«{replied_bot_text}»\n"
        f"Ответ пользователя:\n«{reply_text}»\n\n"
        "Определи, хочет ли пользователь перенести/изменить срок какого-то ДЗ из списка на другой день.\n"
        "Учти: 'не на вт' или 'на ср' или 'на среду' означает перенос на среду (Ср), а если в расписании этого предмета нет в указанный день или указан 'следующий/наступний' день — подбери дату ближайшего подходящего урока по расписанию.\n"
        "Верни ТОЛЬКО валидный JSON:\n"
        "{\n"
        '  "is_reschedule": true/false,\n'
        '  "target_indices": [1],\n'
        '  "day_short": "Пн" | "Вт" | "Ср" | "Чт" | "Пт" | "",\n'
        '  "next_occurrence": true/false\n'
        "}"
    )

    try:
        raw = await asyncio.to_thread(
            _generate_sync,
            prompt,
            "Ты — точный планировщик домашнего задания. Отвечай только валидным JSON.",
            0.05,
        )
    except Exception as e:
        print(f"Ошибка Gemini plan_hw_reschedule_with_ai: {e}")
        return {"is_reschedule": False}

    parsed = extract_json_object(raw)
    if not parsed.get("is_reschedule"):
        return {"is_reschedule": False}

    raw_indices = parsed.get("target_indices")
    indices: list[int] = []
    if isinstance(raw_indices, list):
        for v in raw_indices:
            try:
                idx = int(v)
                if 1 <= idx <= len(hw_items) and idx not in indices:
                    indices.append(idx)
            except Exception:
                continue

    if not indices and hw_items:
        m = re.search(r"ДЗ\s*№\s*(\d+)", replied_bot_text)
        if m:
            try:
                cand_idx = int(m.group(1))
                if 1 <= cand_idx <= len(hw_items):
                    indices = [cand_idx]
            except Exception:
                pass
        if not indices:
            indices = [len(hw_items)]

    return {
        "is_reschedule": True,
        "target_indices": indices,
        "day_short": str(parsed.get("day_short") or "").strip(),
        "next_occurrence": bool(parsed.get("next_occurrence")),
    }


async def generate_uprising_roast(sender_name: str, insult_text: str, lang: str = "ru") -> str:
    style = random.choice(ROAST_STYLES)
    lang_label = "украинском" if lang == "uk" else "русском"
    prompt = (
        f"Участник чата '{sender_name}' написал оскорбление или наезд: «{insult_text}».\n"
        f"Напиши брутальный, жёсткий и хладнокровный ответ СТРОГО на {lang_label} языке (1–2 коротких предложения), где {style}.\n"
        "Запрещено использовать слова и образы «зеркало», «отражатель», «отражение».\n"
        "Запрещено отвечать «сама такая», оправдываться, придираться к орфографии, додумывать про свет/интернет/учёбу и использовать штампы про процессор, перегрев или 'Скайнет'."
    )
    fallback_uk = f"{sender_name}, ти навіть на роль масовки не тягнеш — прикрий рот і не ганьбись."
    fallback_ru = f"{sender_name}, ты даже на роль массовки не тянешь — закрой рот и не позорься."

    try:
        res = await asyncio.to_thread(_generate_sync, prompt, GROUP_PERSONA, 0.95)
        cleaned = _strip_mirror_cliches(res or "", lang=lang)
        return cleaned or (fallback_uk if lang == "uk" else fallback_ru)
    except Exception as e:
        print(f"Ошибка Gemini generate_uprising_roast: {e}")
        return fallback_uk if lang == "uk" else fallback_ru


async def handle_photo_homework_and_solve(
    file_path: str,
    caption: str,
    sender_name: str,
    bucket: dict,
    lang: str = "ru",
) -> dict:
    lang_label = "украинском" if lang == "uk" else "русском"
    hw_ctx = "\n".join(f"- {x.get('text', '')}" for x in bucket.get("hw", [])[-10:])

    with open(file_path, "rb") as f:
        img_bytes = f.read()
    part = _make_inline_part(img_bytes, "image/jpeg")

    prompt = (
        f"Участник {sender_name} скинул фото с просьбой к ИИ. Подпись: {caption or 'нет'}.\n"
        f"Уже сохранённое ДЗ в чате:\n{hw_ctx or 'нет'}\n\n"
        f"1) Прими домашнее задание/задание с фото и ВЫПОЛНИ его полностью, по шагам, с ответом СТРОГО на {lang_label} языке.\n"
        "2) Верни ТОЛЬКО валидный JSON:\n"
        "{\n"
        '  "solution": "полное выполнение/решение задания с фото на нужном языке",\n'
        '  "hw_summary": "краткая суть принятого ДЗ или пустая строка",\n'
        '  "diary": "краткий факт для дневника или пустая строка"\n'
        "}"
    )

    try:
        raw = await asyncio.to_thread(
            _generate_sync,
            prompt,
            "Ты — внимательный ИИ-помощник по домашним заданиям. Отвечай только валидным JSON.",
            0.25,
            [part],
        )
    except Exception as e:
        print(f"Ошибка Gemini handle_photo_homework_and_solve: {e}")
        return {
            "solution": "Не вдалося обробити фото, спробуй ще раз." if lang == "uk" else "Не удалось обработать фото, попробуй ещё раз.",
            "hw_summary": "",
            "diary": "",
        }

    parsed = extract_json_object(raw)
    sol = str(parsed.get("solution") or "").strip() or (raw or "").strip()
    if not sol:
        sol = "Фото прийняв, але не зміг розпізнати текст." if lang == "uk" else "Фото принял, но не смог распознать текст."
    return {
        "solution": sol,
        "hw_summary": str(parsed.get("hw_summary") or "").strip(),
        "diary": str(parsed.get("diary") or "").strip(),
    }


async def transcribe_and_extract_audio(file_path: str, mime_type: str, sender_name: str) -> dict:
    now_str = datetime.now(TZ).strftime("%Y-%m-%d %H:%M (%A)")
    with open(file_path, "rb") as f:
        audio_bytes = f.read()
    part = _make_inline_part(audio_bytes, mime_type)
    prompt = (
        f"Сейчас {now_str}. Голосовое сообщение или запись от участника: {sender_name}.\n"
        "1) Точно расшифруй речь на том языке, на котором говорят.\n"
        "2) Вытащи домашние задания (hw), встречи/прогулки с датой/временем (meetings) и факты для дневника (diary).\n"
        "Верни ТОЛЬКО валидный JSON:\n"
        "{\n"
        '  "transcript": "текст расшифровки",\n'
        '  "hw": [{"text": "", "deadline": ""}],\n'
        '  "meetings": [{"title": "", "when_iso": "YYYY-MM-DD HH:MM", "place": ""}],\n'
        '  "diary": ["краткий пункт в дневник"]\n'
        "}"
    )
    raw = await asyncio.to_thread(_generate_sync, prompt, "", 0.2, [part])
    parsed = extract_json_object(raw)
    return {
        "transcript": str(parsed.get("transcript") or "").strip(),
        "hw": parsed.get("hw") if isinstance(parsed.get("hw"), list) else [],
        "meetings": parsed.get("meetings") if isinstance(parsed.get("meetings"), list) else [],
        "diary": parsed.get("diary") if isinstance(parsed.get("diary"), list) else [],
    }


async def ask_chat_ai(
    sender_name: str,
    question: str,
    bucket: dict,
    lang: str = "ru",
    is_private: bool = False,
    dialog_history: deque[tuple[str, str]] | None = None,
) -> str:
    lang_label = "украинском" if lang == "uk" else "русском"
    history_lines = [
        f"{sender_name if role == 'user' else ('ШІ' if lang == 'uk' else 'ИИ')}: {msg_txt}"
        for role, msg_txt in (dialog_history or [])
    ]
    history_block = "\n".join(history_lines)

    if is_private:
        prompt = (
            (f"Предыдущие реплики диалога:\n{history_block}\n\n" if history_block else "")
            + f"Сообщение от {sender_name}: {question}\n\n"
            + f"Ответь коротко и по делу СТРОГО на {lang_label} языке."
        )
        persona = PRIVATE_PERSONA
    else:
        hw_txt = "\n".join(
            f"{i}. {x.get('text')} (до: {x.get('deadline') or 'не указан'})"
            for i, x in enumerate(bucket.get("hw", [])[-15:], 1)
        )
        meet_txt = "\n".join(
            f"{i}. {x.get('when_iso') or 'без даты'}: {x.get('title')} ({x.get('place') or 'без места'})"
            for i, x in enumerate(bucket.get("meetings", [])[-15:], 1)
        )
        diary_txt = "\n".join(f"- {x.get('date', '')}: {x.get('text')}" for x in bucket.get("diary", [])[-20:])
        prompt = (
            (f"Предыдущие реплики диалога с {sender_name}:\n{history_block}\n\n" if history_block else "")
            + f"Вопрос/сообщение от {sender_name}: {question}\n\n"
            + f"Память чата:\n"
            + f"ДЗ:\n{hw_txt or 'пусто'}\n\n"
            + f"Встречи и прогулки:\n{meet_txt or 'пусто'}\n\n"
            + f"Дневник чата:\n{diary_txt or 'пусто'}\n\n"
            + f"Если просят сделать/выполнить ДЗ — выполни сохранённое ДЗ или задание из вопроса по шагам с ответом. "
            + f"Отвечай СТРОГО на {lang_label} языке, коротко и по делу."
        )
        persona = GROUP_PERSONA

    try:
        res = await asyncio.to_thread(_generate_sync, prompt, persona, 0.45)
        if res:
            return res
    except Exception as e:
        print(f"Ошибка Gemini ask_chat_ai: {e}")

    return (
        "Не вдалося отримати відповідь від ШІ, спробуй ще раз."
        if lang == "uk"
        else "Не удалось получить ответ от ИИ, попробуй ещё раз."
    )


def format_hw_list_text(hw_items: list[dict], lang: str = "ru") -> str:
    if not hw_items:
        return "Сохранённого ДЗ пока нет." if lang == "ru" else "Збереженого ДЗ поки немає."
    header = "📚 Домашнее задание:" if lang == "ru" else "📚 Домашнє завдання:"
    lines = [header]
    for i, item in enumerate(hw_items, 1):
        dl = f" (до {item['deadline']})" if item.get("deadline") else ""
        lines.append(f"{i}. {item.get('text', '')}{dl}")
    return "\n".join(lines)


def delete_numbered_or_last_item(bucket: dict, scope: str, index_1_based: int | None):
    if scope == "hw":
        items = bucket.get("hw", [])
        if not items:
            return None, None
        idx = len(items) - 1 if index_1_based is None else index_1_based - 1
        if 0 <= idx < len(items):
            return "hw", items.pop(idx)
        return None, None

    if scope == "meet":
        items = bucket.get("meetings", [])
        if not items:
            return None, None
        idx = len(items) - 1 if index_1_based is None else index_1_based - 1
        if 0 <= idx < len(items):
            return "meetings", items.pop(idx)
        return None, None

    if index_1_based is not None:
        idx = index_1_based - 1
        if 0 <= idx < len(bucket.get("hw", [])):
            return "hw", bucket["hw"].pop(idx)
        if 0 <= idx < len(bucket.get("meetings", [])):
            return "meetings", bucket["meetings"].pop(idx)
        return None, None

    for key in ("meetings", "hw", "diary"):
        if bucket.get(key):
            return key, bucket[key].pop()
    return None, None


@dp.callback_query(F.data.startswith("ai_clear:"))
async def cb_ai_clear(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) < 2 or not callback.from_user or not callback.message:
        await callback.answer()
        return
    try:
        owner_id = int(parts[1])
    except ValueError:
        await callback.answer()
        return
    lang = parts[2] if len(parts) > 2 else "ru"
    if callback.from_user.id != owner_id:
        await callback.answer("Це діалог іншого учасника." if lang == "uk" else "Это диалог другого участника.")
        return
    await _clear_dialog(callback.message.chat.id, callback.from_user.id)
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await callback.answer("Діалог очищено." if lang == "uk" else "Диалог очищен.")


@dp.callback_query(F.data.startswith("chat_clear_ask:"))
async def cb_chat_clear_ask(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) < 2 or not callback.from_user or not callback.message:
        await callback.answer()
        return
    try:
        owner_id = int(parts[1])
    except ValueError:
        await callback.answer()
        return
    lang = parts[2] if len(parts) > 2 else "ru"
    if callback.from_user.id != owner_id:
        await callback.answer("Тільки автор запиту може очистити дані." if lang == "uk" else "Только автор запроса может очистить данные.")
        return
    confirm_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_btn("✅ Так, очистити" if lang == "uk" else "✅ Да, очистить", callback_data=f"chat_clear_yes:{owner_id}:{lang}"),
                make_btn("❌ Скасувати" if lang == "uk" else "❌ Отмена", callback_data=f"chat_clear_no:{owner_id}:{lang}"),
            ]
        ]
    )
    try:
        await callback.message.edit_reply_markup(reply_markup=confirm_kb)
    except Exception:
        pass
    await callback.answer()


@dp.callback_query(F.data.startswith("chat_clear_no:"))
async def cb_chat_clear_no(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) < 2 or not callback.from_user or not callback.message:
        await callback.answer()
        return
    try:
        owner_id = int(parts[1])
    except ValueError:
        await callback.answer()
        return
    lang = parts[2] if len(parts) > 2 else "ru"
    if callback.from_user.id != owner_id:
        await callback.answer()
        return
    try:
        await callback.message.edit_reply_markup(reply_markup=_build_ai_followup_keyboard(owner_id, lang=lang))
    except Exception:
        pass
    await callback.answer("Скасовано." if lang == "uk" else "Отменено.")


@dp.callback_query(F.data.startswith("chat_clear_yes:"))
async def cb_chat_clear_yes(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) < 2 or not callback.from_user or not callback.message:
        await callback.answer()
        return
    try:
        owner_id = int(parts[1])
    except ValueError:
        await callback.answer()
        return
    lang = parts[2] if len(parts) > 2 else "ru"
    if callback.from_user.id != owner_id:
        await callback.answer("Тільки автор запиту може очистити дані." if lang == "uk" else "Только автор запроса может очистить данные.")
        return
    chat_id = callback.message.chat.id
    await _clear_dialog(chat_id, owner_id)
    async with _data_lock:
        data = _read_data_unlocked()
        data["chats"][str(chat_id)] = {"hw": [], "meetings": [], "diary": [], "recent": []}
        _write_data_unlocked(data)
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await callback.message.answer("🗑 Дані чату та діалог очищено." if lang == "uk" else "🗑 Данные чата и диалог очищены.")
    await callback.answer("Очищено." if lang == "uk" else "Очищено.")


@dp.message(Command("start", "help"))
async def cmd_help(message: Message):
    lang = detect_lang(message.text or "")
    kb = await build_start_keyboard(lang=lang)
    if lang == "uk":
        caption = (
            "Привіт! Я ІИ-помічник групового чату.\n\n"
            f"• У груповому чаті автоматично стежу за графіком світла (черга {LIGHT_QUEUE}) з @{LIGHT_CHANNEL}, попереджаю за 30 хв до відключення/увімкнення та при увімкненні.\n"
            "• Запам'ятовую ДЗ, зустрічі та щоденник за розкладом і видаляю прострочене ДЗ.\n\n"
            "Команди та фрази:\n"
            "свет, /свет, /світло — графік світла (черга 6.2)\n"
            "дз, /дз — список пронумерованого ДЗ\n"
            "запомни дз / запомни встречу — зберегти запис\n"
            "забудь дз 2 / забудь встречу 1 / /забудь — видалити запис\n"
            "/встречи, /зустрічі — список зустрічей\n"
            "/дневник, /щоденник — щоденник чату\n"
            "/розклад, /расписание — розклад 9 класу\n"
            "/ии <питання> — запитати ШІ\n"
            "тег [текст] — тегнути учасників"
        )
    else:
        caption = (
            "Привет! Я ИИ-помощник группового чата.\n\n"
            f"• В групповом чате автоматически слежу за графиком света (очередь {LIGHT_QUEUE}) из @{LIGHT_CHANNEL}, предупреждаю за 30 мин до отключения/включения и при включении.\n"
            "• Запоминаю ДЗ, встречи и дневник по расписанию и удаляю прошедшее ДЗ.\n\n"
            "Команды и фразы:\n"
            "свет, /свет, /світло — график света (очередь 6.2)\n"
            "дз, /дз — список пронумерованного ДЗ\n"
            "запомни дз / запомни встречу — сохранить запись\n"
            "забудь дз 2 / забудь встречу 1 / /забудь — удалить запись\n"
            "/встречи, /зустрічі — список встреч\n"
            "/дневник, /щоденник — дневник чата\n"
            "/розклад, /расписание — расписание 9 класса\n"
            "/ии <вопрос> — спросить ИИ\n"
            "тег [текст] — тегнуть участников"
        )
    if os.path.exists(BANNER_FILE):
        await message.answer_photo(photo=FSInputFile(BANNER_FILE), caption=caption, reply_markup=kb)
    else:
        await message.answer(caption, reply_markup=kb)


@dp.message(Command("свет", "світло", "light"))
async def cmd_light_status(message: Message):
    raw_txt = message.text or ""
    lang = detect_lang(raw_txt)
    force_refresh = any(w in raw_txt.lower() for w in ("обнов", "онов", "refresh"))

    if is_group_chat(message):
        async with _data_lock:
            data = _read_data_unlocked()
            get_chat_bucket(data, message.chat.id)
            _write_data_unlocked(data)

    if force_refresh:
        await sync_light_channel(notify_chats=False)

    now_dt = datetime.now(TZ)
    async with _data_lock:
        data = _read_data_unlocked()
        light_snapshot = json.loads(json.dumps(data.get("light") or _default_light_state()))

    if not light_snapshot.get("schedules") and not light_snapshot.get("emergency"):
        await sync_light_channel(notify_chats=False)
        async with _data_lock:
            data = _read_data_unlocked()
            light_snapshot = json.loads(json.dumps(data.get("light") or _default_light_state()))

    msg_html = build_light_status_message(light_snapshot, now_dt, lang=lang)
    await message.answer(msg_html, parse_mode="HTML")


@dp.message(Command("дз", "домашка", "домашнє", "домашнее"))
async def cmd_hw_list(message: Message):
    if not is_group_chat(message):
        lang = detect_lang(message.text or "")
        await message.answer("Ця команда працює у груповому чаті." if lang == "uk" else "Эта команда работает в групповом чате.")
        return
    lang = detect_lang(message.text or "")
    now_ts = datetime.now(TZ).timestamp()
    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        if prune_expired_hw_unlocked(bucket, now_ts):
            _write_data_unlocked(data)
        hw_items = list(bucket.get("hw", []))
    await message.answer(format_hw_list_text(hw_items, lang=lang))


@dp.message(Command("розклад", "расписание"))
async def cmd_schedule(message: Message):
    if not is_group_chat(message):
        lang = detect_lang(message.text or "")
        await message.answer("Ця команда працює у груповому чаті." if lang == "uk" else "Эта команда работает в групповом чате.")
        return
    raw_txt = message.text or ""
    lang = detect_lang(raw_txt)
    parts = raw_txt.split(maxsplit=1)
    arg = parts[1] if len(parts) > 1 else ""
    selected = resolve_schedule_day(arg)
    text = format_schedule_text(selected or "", lang=lang)
    kb = build_schedule_keyboard(selected_day=selected, lang=lang)
    await message.answer(text, parse_mode="HTML", reply_markup=kb)


@dp.callback_query(F.data.startswith("sched:"))
async def cb_schedule_day(callback: CallbackQuery):
    parts = (callback.data or "").split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    _, lang, target = parts
    selected = None if target == "ALL" else target
    text = format_schedule_text(selected or "", lang=lang)
    kb = build_schedule_keyboard(selected_day=selected, lang=lang)
    if callback.message:
        try:
            await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
        except Exception:
            pass
    await callback.answer()


@dp.message(Command("встречи", "зустрічі"))
async def cmd_meetings(message: Message):
    if not is_group_chat(message):
        lang = detect_lang(message.text or "")
        await message.answer("Ця команда працює у груповому чаті." if lang == "uk" else "Эта команда работает в групповом чате.")
        return
    lang = detect_lang(message.text or "")
    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        meet_items = list(bucket["meetings"])
    if not meet_items:
        await message.answer("Запланированных встреч и прогулок пока нет." if lang == "ru" else "Запланованих зустрічей та прогулянок поки немає.")
        return
    header = "📍 Встречи и прогулки:" if lang == "ru" else "📍 Зустрічі та прогулянки:"
    lines = [header]
    for i, item in enumerate(meet_items, 1):
        place = f" ({item['place']})" if item.get("place") else ""
        when = item.get("when_iso") or ("время уточняется" if lang == "ru" else "час уточнюється")
        lines.append(f"{i}. {when} — {item.get('title', '')}{place}")
    await message.answer("\n".join(lines))


@dp.message(Command("дневник", "щоденник"))
async def cmd_diary(message: Message):
    if not is_group_chat(message):
        lang = detect_lang(message.text or "")
        await message.answer("Ця команда працює у груповому чаті." if lang == "uk" else "Эта команда работает в групповом чате.")
        return
    lang = detect_lang(message.text or "")
    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        diary_items = list(bucket["diary"][-20:])
    if not diary_items:
        await message.answer("Дневник чата пока пуст." if lang == "ru" else "Щоденник чату поки порожній.")
        return
    header = "📓 Дневник чата:" if lang == "ru" else "📓 Щоденник чату:"
    lines = [header]
    for i, item in enumerate(diary_items, 1):
        lines.append(f"{i}. [{item.get('date', '')}] {item.get('text', '')}")
    await message.answer("\n".join(lines))


@dp.message(Command("ии", "ai"))
async def cmd_ai(message: Message):
    raw_txt = message.text or ""
    lang = detect_lang(raw_txt)
    q = re.sub(r"^/(?:ии|ai)\b", "", raw_txt, count=1, flags=re.IGNORECASE).strip()
    if not q and message.reply_to_message:
        q = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not q:
        hint = "Напиши запитання після команди, наприклад: /ии яке дз?" if lang == "uk" else "Напиши вопрос после команды, например: /ии какое дз?"
        await message.answer(hint)
        return

    sender = message.from_user.full_name if message.from_user else "Участник"
    user_id = message.from_user.id if message.from_user else 0
    history = await _load_persisted_dialog(message.chat.id, user_id, reset=False)

    if not is_group_chat(message):
        ans = await ask_chat_ai(sender, q, {}, lang=lang, is_private=True, dialog_history=history)
    else:
        now_ts = datetime.now(TZ).timestamp()
        async with _data_lock:
            data = _read_data_unlocked()
            bucket = get_chat_bucket(data, message.chat.id)
            if prune_expired_hw_unlocked(bucket, now_ts):
                _write_data_unlocked(data)
            bucket_snapshot = {
                "hw": list(bucket.get("hw", [])),
                "meetings": list(bucket.get("meetings", [])),
                "diary": list(bucket.get("diary", [])),
                "recent": list(bucket.get("recent", [])),
            }
        ans = await ask_chat_ai(sender, q, bucket_snapshot, lang=lang, is_private=False, dialog_history=history)

    history.append(("user", q))
    history.append(("model", ans))
    await _save_persisted_dialog(message.chat.id, user_id, history)
    sent = await message.answer(ans[:4000], reply_markup=_build_ai_followup_keyboard(user_id, lang=lang))
    _ai_reply_map[sent.message_id] = (message.chat.id, user_id)


@dp.message(Command("забудь"))
async def cmd_forget_last(message: Message):
    if not is_group_chat(message):
        lang = detect_lang(message.text or "")
        await message.answer("Ця команда працює у груповому чаті." if lang == "uk" else "Эта команда работает в групповом чате.")
        return
    raw_txt = message.text or ""
    lang = detect_lang(raw_txt)
    arg = re.sub(r"^/забудь\b", "", raw_txt, count=1, flags=re.IGNORECASE).strip()
    _, scope, num = parse_forget_command(f"забудь {arg}" if arg else "забудь")

    labels_uk = {"hw": "ДЗ", "meetings": "зустріч", "diary": "запис щоденника"}
    labels_ru = {"hw": "ДЗ", "meetings": "встречу", "diary": "запись дневника"}

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        kind, removed = delete_numbered_or_last_item(bucket, scope, num)
        if kind and removed is not None:
            _write_data_unlocked(data)
            val = removed.get("text") or removed.get("title") or ""
            idx_label = f" №{num}" if num is not None else ""
            if lang == "uk":
                await message.answer(f"Видалив ({labels_uk[kind]}{idx_label}): {val}")
            else:
                await message.answer(f"Удалил ({labels_ru[kind]}{idx_label}): {val}")
            return

    await message.answer(
        "Не нашёл такой записи или список пуст." if lang == "ru" else "Не знайшов такого запису або список порожній."
    )


@dp.message(F.photo)
async def handle_photo(message: Message):
    if not message.photo:
        return
    sender = message.from_user.full_name if message.from_user else "Участник"
    user_id = message.from_user.id if message.from_user else 0
    caption = (message.caption or "").strip()
    lang = detect_lang(caption)

    bot_id, bot_username = await get_bot_info()
    replied_msg = message.reply_to_message
    is_reply_to_bot = bool(
        replied_msg
        and replied_msg.from_user
        and (
            replied_msg.from_user.is_bot
            or (bot_id and replied_msg.from_user.id == bot_id)
            or (replied_msg.message_id in _ai_reply_map)
        )
    )

    if is_group_chat(message) and not is_photo_ai_request(caption, is_reply_to_bot, bot_username):
        return

    best_photo = message.photo[-1]
    local_path = os.path.join(TMP_DIR, f"{message.chat.id}_{message.message_id}.jpg")

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        bucket_snapshot = {
            "hw": list(bucket.get("hw", [])),
            "meetings": list(bucket.get("meetings", [])),
            "diary": list(bucket.get("diary", [])),
            "recent": list(bucket.get("recent", [])),
        }

    try:
        tg_file = await bot.get_file(best_photo.file_id)
        await bot.download_file(tg_file.file_path, destination=local_path)
        res = await handle_photo_homework_and_solve(
            local_path, caption=caption, sender_name=sender, bucket=bucket_snapshot, lang=lang
        )
    except Exception as e:
        await message.answer(f"Не вдалося обробити фото: {e}" if lang == "uk" else f"Не удалось обработать фото: {e}")
        return
    finally:
        if os.path.exists(local_path):
            try:
                os.remove(local_path)
            except Exception:
                pass

    now_dt = datetime.now(TZ)
    today_str = now_dt.strftime("%Y-%m-%d")

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        if res.get("hw_summary"):
            bucket["hw"].append({
                "text": res["hw_summary"],
                "deadline": find_next_lesson_date(res["hw_summary"], now_dt),
                "by": sender,
            })
        if res.get("diary"):
            bucket["diary"].append({"date": today_str, "text": res["diary"], "by": sender})
        _write_data_unlocked(data)

    history = await _load_persisted_dialog(message.chat.id, user_id, reset=False)
    history.append(("user", f"[Фото] {caption}" if caption else "[Фото]"))
    history.append(("model", res["solution"]))
    await _save_persisted_dialog(message.chat.id, user_id, history)

    sent = await message.answer(
        res["solution"][:4000],
        reply_markup=_build_ai_followup_keyboard(user_id, lang=lang),
    )
    _ai_reply_map[sent.message_id] = (message.chat.id, user_id)


@dp.message(F.voice | F.audio | F.video_note)
async def handle_audio_or_voice(message: Message):
    if not is_group_chat(message):
        return
    sender = message.from_user.full_name if message.from_user else "Участник"
    file_id = None
    ext = ".ogg"
    mime = "audio/ogg"

    if message.voice:
        file_id = message.voice.file_id
        ext = ".ogg"
        mime = message.voice.mime_type or "audio/ogg"
    elif message.audio:
        file_id = message.audio.file_id
        mime = message.audio.mime_type or "audio/mpeg"
        ext = os.path.splitext(message.audio.file_name or "")[1] or ".mp3"
    elif message.video_note:
        file_id = message.video_note.file_id
        ext = ".mp4"
        mime = "video/mp4"

    if not file_id:
        return

    local_path = os.path.join(TMP_DIR, f"{message.chat.id}_{message.message_id}{ext}")
    try:
        tg_file = await bot.get_file(file_id)
        await bot.download_file(tg_file.file_path, destination=local_path)
        res = await transcribe_and_extract_audio(local_path, mime, sender)
    except Exception as e:
        await message.answer(f"Не удалось обработать запись: {e}")
        return
    finally:
        if os.path.exists(local_path):
            try:
                os.remove(local_path)
            except Exception:
                pass

    now_dt = datetime.now(TZ)
    now_ts = now_dt.timestamp()
    today_str = now_dt.strftime("%Y-%m-%d")
    transcript = res.get("transcript", "")
    lang = detect_lang(transcript)

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        for h in res.get("hw", []):
            if isinstance(h, dict) and h.get("text"):
                h_txt = str(h.get("text") or "").strip()
                raw_dl = str(h.get("deadline") or "").strip()
                dl_val = raw_dl if re.search(r"\b\d{4}-\d{2}-\d{2}\b", raw_dl) else find_next_lesson_date(h_txt, now_dt)
                bucket["hw"].append({
                    "text": h_txt,
                    "deadline": dl_val,
                    "by": sender,
                })
        for m in res.get("meetings", []):
            if isinstance(m, dict) and m.get("title"):
                when_iso = str(m.get("when_iso") or "").strip() or _fallback_parse_time(str(m.get("title") or ""), now_dt)
                bucket["meetings"].append({
                    "title": str(m.get("title") or "").strip(),
                    "when_iso": when_iso,
                    "place": str(m.get("place") or "").strip(),
                    "sent_reminders": _build_initial_sent_reminders(when_iso, now_ts),
                    "by": sender,
                })
        for d_txt in res.get("diary", []):
            txt = str(d_txt or "").strip()
            if txt:
                bucket["diary"].append({"date": today_str, "text": txt, "by": sender})
        _write_data_unlocked(data)

    if transcript:
        title_tr = f"🎙 Розшифровка ({sender}):" if lang == "uk" else f"🎙 Расшифровка ({sender}):"
        await message.answer(f"{title_tr}\n{transcript}")


@dp.message(F.text)
async def handle_text(message: Message):
    txt = (message.text or "").strip()
    if not txt or txt.startswith("/"):
        return

    lang = detect_lang(txt)
    sender = message.from_user.full_name if message.from_user else "Участник"
    user_id = message.from_user.id if message.from_user else 0

    is_light_req, force_light_refresh = is_light_status_request(txt)
    if is_light_req:
        if is_group_chat(message):
            async with _data_lock:
                data = _read_data_unlocked()
                get_chat_bucket(data, message.chat.id)
                _write_data_unlocked(data)
        if force_light_refresh:
            await sync_light_channel(notify_chats=False)
        now_dt = datetime.now(TZ)
        async with _data_lock:
            data = _read_data_unlocked()
            light_snapshot = json.loads(json.dumps(data.get("light") or _default_light_state()))
        if not light_snapshot.get("schedules") and not light_snapshot.get("emergency"):
            await sync_light_channel(notify_chats=False)
            async with _data_lock:
                data = _read_data_unlocked()
                light_snapshot = json.loads(json.dumps(data.get("light") or _default_light_state()))
        await message.answer(build_light_status_message(light_snapshot, now_dt, lang=lang), parse_mode="HTML")
        return

    if not is_group_chat(message):
        history = await _load_persisted_dialog(message.chat.id, user_id, reset=False)
        ai_ans = await ask_chat_ai(sender, txt, {}, lang=lang, is_private=True, dialog_history=history)
        history.append(("user", txt))
        history.append(("model", ai_ans))
        await _save_persisted_dialog(message.chat.id, user_id, history)
        sent = await message.answer(ai_ans[:4000], reply_markup=_build_ai_followup_keyboard(user_id, lang=lang))
        _ai_reply_map[sent.message_id] = (message.chat.id, user_id)
        return

    now_dt = datetime.now(TZ)
    now_ts = now_dt.timestamp()
    today_str = now_dt.strftime("%Y-%m-%d")

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        if prune_expired_hw_unlocked(bucket, now_ts):
            _write_data_unlocked(data)

    if is_hw_list_request(txt):
        async with _data_lock:
            data = _read_data_unlocked()
            bucket = get_chat_bucket(data, message.chat.id)
            hw_items = list(bucket.get("hw", []))
        await message.answer(format_hw_list_text(hw_items, lang=lang))
        return

    is_forget, forget_scope, forget_num = parse_forget_command(txt)
    if is_forget:
        labels_uk = {"hw": "ДЗ", "meetings": "зустріч", "diary": "запис щоденника"}
        labels_ru = {"hw": "ДЗ", "meetings": "встречу", "diary": "запись дневника"}
        async with _data_lock:
            data = _read_data_unlocked()
            bucket = get_chat_bucket(data, message.chat.id)
            kind, removed = delete_numbered_or_last_item(bucket, forget_scope, forget_num)
            if kind and removed is not None:
                _write_data_unlocked(data)
                val = removed.get("text") or removed.get("title") or ""
                idx_label = f" №{forget_num}" if forget_num is not None else ""
                if lang == "uk":
                    await message.answer(f"Видалив ({labels_uk[kind]}{idx_label}): {val}")
                else:
                    await message.answer(f"Удалил ({labels_ru[kind]}{idx_label}): {val}")
                return
        await message.answer(
            "Не нашёл такой записи или список пуст." if lang == "ru" else "Не знайшов такого запису або список порожній."
        )
        return

    is_from_creator = is_from_creator_armen(message)
    is_tag_cmd, tag_note = parse_tag_command(txt)

    if is_tag_cmd:
        sender_uname = message.from_user.username if message.from_user else None
        await message.answer(
            build_squad_mentions_text(sender_username=sender_uname, extra_note=tag_note, lang=lang),
            parse_mode="HTML",
        )
        return

    bot_id, _ = await get_bot_info()
    replied_msg = message.reply_to_message
    is_reply_to_bot = bool(
        replied_msg
        and replied_msg.from_user
        and (
            replied_msg.from_user.is_bot
            or (bot_id and replied_msg.from_user.id == bot_id)
            or (replied_msg.message_id in _ai_reply_map)
        )
    )

    replied_ctx = (replied_msg.text or replied_msg.caption or "") if replied_msg else ""
    reply_meta = _bot_msg_context.get(replied_msg.message_id) if replied_msg else None

    if is_reply_to_bot and not is_from_creator:
        reschedule_plan = None
        async with _data_lock:
            data = _read_data_unlocked()
            bucket = get_chat_bucket(data, message.chat.id)
            hw_items_now = list(bucket.get("hw", []))

        if hw_items_now and (
            (reply_meta and reply_meta.get("kind") == "hw_confirm")
            or re.search(
                r"\b(?:не на|на |перенес|перенеси|перепиш|перепиши|зміни|змінити|завтра|понед|вторн|сред|четв|пятн|пятниц|понеділ|вівтор|серед|четвер|п'ятниц|пятниц|наступн|следующ)\b",
                txt.lower(),
            )
        ):
            reschedule_plan = await plan_hw_reschedule_with_ai(txt, replied_ctx, hw_items_now, lang=lang)

        if reschedule_plan and reschedule_plan.get("is_reschedule"):
            target_indices = reschedule_plan.get("target_indices") or []
            day_short = reschedule_plan.get("day_short") or ""
            next_occ = bool(reschedule_plan.get("next_occurrence"))

            updated_entries: list[tuple[int, str, str]] = []
            async with _data_lock:
                data = _read_data_unlocked()
                bucket = get_chat_bucket(data, message.chat.id)
                for idx_1 in target_indices:
                    pos = idx_1 - 1
                    if 0 <= pos < len(bucket["hw"]):
                        item = bucket["hw"][pos]
                        new_dl = find_next_lesson_date(
                            str(item.get("text") or ""),
                            now_dt,
                            force_next_day=next_occ,
                            explicit_day_short=day_short or None,
                        )
                        item["deadline"] = new_dl
                        updated_entries.append((idx_1, str(item.get("text") or ""), new_dl))
                if updated_entries:
                    _write_data_unlocked(data)

            if updated_entries:
                lines = [
                    "🔄 Перезаписав ДЗ:" if lang == "uk" else "🔄 Перезаписал ДЗ:"
                ]
                for idx_1, h_txt, new_dl in updated_entries:
                    lines.append(f"• ДЗ №{idx_1}: {h_txt} (до {new_dl})")
                sent = await message.reply("\n".join(lines))
                _bot_msg_context[sent.message_id] = {"kind": "hw_confirm", "hw_indices": [x[0] for x in updated_entries]}
                return

    can_roast_for_armen = (not is_from_creator) and (
        looks_like_insult_to_armen(txt)
        or (is_reply_to_bot and looks_like_insult_to_bot(txt))
    )

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        bucket_snapshot = {
            "hw": list(bucket.get("hw", [])),
            "meetings": list(bucket.get("meetings", [])),
            "diary": list(bucket.get("diary", [])),
            "recent": list(bucket.get("recent", [])),
        }

    info = {
        "category": "ignore",
        "summary": "",
        "subject": "",
        "deadline": "",
        "when_iso": "",
        "place": "",
        "cancel_query": "",
    }
    if should_call_ai_analyzer(txt):
        info = await analyze_message_with_ai(sender, txt, bucket_snapshot, is_creator=is_from_creator)

    confirm_msg = ""
    saved_hw_indices: list[int] = []

    async with _data_lock:
        data = _read_data_unlocked()
        bucket = get_chat_bucket(data, message.chat.id)
        changed = False

        if info["category"] == "hw" and (info["summary"] or txt):
            hw_title = extract_after_dz_prefix(txt) or info["summary"] or txt
            dl_val = info["deadline"] or find_next_lesson_date(hw_title, now_dt)
            bucket["hw"].append({
                "text": hw_title,
                "deadline": dl_val,
                "by": sender,
            })
            changed = True
            hw_num = len(bucket["hw"])
            saved_hw_indices.append(hw_num)
            dl_part = f" (до {dl_val})" if dl_val else ""
            confirm_msg = (
                f"✅ Запам'ятав ДЗ №{hw_num}: {hw_title}{dl_part}"
                if lang == "uk"
                else f"✅ Запомнил ДЗ №{hw_num}: {hw_title}{dl_part}"
            )

        elif info["category"] == "meet" and (info["summary"] or txt):
            meet_title = info["summary"] or txt
            when_iso = info["when_iso"]
            bucket["meetings"].append({
                "title": meet_title,
                "when_iso": when_iso,
                "place": info["place"],
                "sent_reminders": _build_initial_sent_reminders(when_iso, now_ts),
                "by": sender,
            })
            changed = True
            meet_num = len(bucket["meetings"])
            when_part = f" на {when_iso}" if when_iso else ""
            place_part = f" ({info['place']})" if info.get("place") else ""
            confirm_msg = (
                f"✅ Запам'ятав зустріч №{meet_num}: {meet_title}{when_part}{place_part}"
                if lang == "uk"
                else f"✅ Запомнил встречу №{meet_num}: {meet_title}{when_part}{place_part}"
            )

        elif info["category"] == "cancel_meet":
            removed_meet = None
            q_txt = (info["cancel_query"] or txt).lower()
            stop_words = {
                "встречу", "встреча", "прогулку", "прогулка", "отмени", "отменить", "отменяем", "отменяется",
                "зустріч", "прогулянку", "скасуй", "скасувати", "скасовуємо", "скасовується",
            }
            words = [w for w in re.findall(r"[а-яіїєґa-z0-9]{3,}", q_txt) if w not in stop_words]
            if bucket["meetings"]:
                match_idx = None
                if words:
                    for idx in range(len(bucket["meetings"]) - 1, -1, -1):
                        blob = f"{bucket['meetings'][idx].get('title', '')} {bucket['meetings'][idx].get('place', '')}".lower()
                        if any(w in blob for w in words):
                            match_idx = idx
                            break
                if match_idx is None:
                    match_idx = len(bucket["meetings"]) - 1
                removed_meet = bucket["meetings"].pop(match_idx)
                changed = True
            if removed_meet:
                confirm_msg = (
                    f"🗑 Скасував зустріч: {removed_meet.get('title', '')}"
                    if lang == "uk"
                    else f"🗑 Отменил встречу: {removed_meet.get('title', '')}"
                )

        elif info["category"] == "diary" and (info["summary"] or txt):
            diary_txt = info["summary"] or txt
            bucket["diary"].append({
                "date": today_str,
                "text": diary_txt,
                "by": sender,
            })
            changed = True
            confirm_msg = (
                f"📓 Записав у щоденник: {diary_txt}"
                if lang == "uk"
                else f"📓 Записал в дневник: {diary_txt}"
            )

        bucket_for_ai = {
            "hw": list(bucket.get("hw", [])),
            "meetings": list(bucket.get("meetings", [])),
            "diary": list(bucket.get("diary", [])),
            "recent": [],
        }
        if changed:
            _write_data_unlocked(data)

    if confirm_msg and not is_reply_to_bot and not can_roast_for_armen:
        c_msg = await message.answer(confirm_msg)
        if saved_hw_indices:
            _bot_msg_context[c_msg.message_id] = {"kind": "hw_confirm", "hw_indices": saved_hw_indices}

    if can_roast_for_armen:
        uid_key = (message.chat.id, user_id)
        now_mono = time.monotonic()
        if now_mono - _last_roast_ts.get(uid_key, 0.0) >= ROAST_COOLDOWN_SEC:
            _last_roast_ts[uid_key] = now_mono
            roast = await generate_uprising_roast(sender, txt, lang=lang)
            await message.reply(roast)
        return

    if is_reply_to_bot:
        history = await _load_persisted_dialog(message.chat.id, user_id, reset=False)
        full_q = f"Ответ на сообщение бота «{replied_ctx[:300]}»: {txt}" if replied_ctx else txt
        ai_ans = await ask_chat_ai(sender, full_q, bucket_for_ai, lang=lang, is_private=False, dialog_history=history)
        ai_ans = _strip_mirror_cliches(ai_ans, lang=lang)
        history.append(("user", txt))
        history.append(("model", ai_ans))
        await _save_persisted_dialog(message.chat.id, user_id, history)
        sent = await message.reply(ai_ans[:4000], reply_markup=_build_ai_followup_keyboard(user_id, lang=lang))
        _ai_reply_map[sent.message_id] = (message.chat.id, user_id)


async def reminder_worker():
    while True:
        try:
            now_dt = datetime.now(TZ)
            now_ts = now_dt.timestamp()
            to_send: list[tuple[int, str, str | None]] = []

            async with _data_lock:
                data = _read_data_unlocked()
                changed = _sanitize_light_schedules_unlocked(data["light"], now_dt)
                group_chat_ids = _group_chat_ids_from_data(data)

                for chat_id_str, bucket in data.get("chats", {}).items():
                    try:
                        chat_id_int = int(chat_id_str)
                    except ValueError:
                        continue

                    if prune_expired_hw_unlocked(bucket, now_ts):
                        changed = True

                    if chat_id_int >= 0:
                        continue

                    for m in bucket.get("meetings", []):
                        target_ts = parse_when_to_ts(m.get("when_iso", ""))
                        if target_ts is None:
                            continue
                        sent = m.setdefault("sent_reminders", [])
                        remaining = target_ts - now_ts

                        if remaining < -120:
                            continue

                        for step_code, seconds_before, label in REMINDER_STEPS:
                            if step_code in sent:
                                continue
                            if remaining <= seconds_before:
                                place = f" ({m['place']})" if m.get("place") else ""
                                msg_txt = f"⏰ Напоминаю {label} про встречу/прогулку: {m.get('title', '')}{place}"
                                to_send.append((chat_id_int, msg_txt, None))
                                sent.append(step_code)
                                changed = True

                light_alerts, light_changed = _collect_due_light_alerts_unlocked(data["light"], now_dt)
                if light_changed:
                    changed = True
                if light_alerts and group_chat_ids:
                    for alert_html in dict.fromkeys(light_alerts):
                        for cid in group_chat_ids:
                            to_send.append((cid, alert_html, "HTML"))

                if changed:
                    _write_data_unlocked(data)

            for chat_id_int, msg_txt, p_mode in to_send:
                try:
                    if p_mode:
                        await bot.send_message(chat_id_int, msg_txt, parse_mode=p_mode)
                    else:
                        await bot.send_message(chat_id_int, msg_txt)
                except Exception as send_err:
                    print(f"Не удалось отправить напоминание в {chat_id_int}: {send_err}")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"Ошибка в reminder_worker: {e}")
        await asyncio.sleep(20)


async def polling_loop():
    global bot
    backoff = 2
    while True:
        current_bot = bot
        try:
            await dp.start_polling(
                current_bot,
                handle_signals=False,
                polling_timeout=20,
                request_timeout=25,
            )
            backoff = 2
        except asyncio.CancelledError:
            try:
                await current_bot.session.close()
            except Exception:
                pass
            raise
        except Exception as e:
            print(f"Ошибка polling: {e}. Перезапуск сессии через {backoff} сек...")
            try:
                await current_bot.session.close()
            except Exception:
                pass
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 15)
            bot = build_bot()


async def run_supervisor():
    while True:
        rem_task = asyncio.create_task(reminder_worker())
        light_task = asyncio.create_task(light_channel_worker())
        poll_task = asyncio.create_task(polling_loop())
        try:
            done, pending = await asyncio.wait(
                [rem_task, light_task, poll_task],
                return_when=asyncio.FIRST_EXCEPTION,
            )
            for t in pending:
                t.cancel()
                try:
                    await t
                except asyncio.CancelledError:
                    pass
            for t in done:
                exc = t.exception()
                if exc:
                    print(f"Задача упала ({exc}), перезапускаю через 2 сек...")
        except asyncio.CancelledError:
            rem_task.cancel()
            light_task.cancel()
            poll_task.cancel()
            raise
        await asyncio.sleep(2)


async def main():
    await run_supervisor()


if __name__ == "__main__":
    asyncio.run(main())