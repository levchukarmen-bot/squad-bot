import asyncio
import base64
import copy
import hashlib
import html
import io
import json
import logging
import os
import random
import re
import shutil
import threading
import time
import unicodedata
from collections import OrderedDict
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ChatMemberStatus, ChatType, ParseMode
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramMigrateToChat,
    TelegramRetryAfter,
)
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BotCommand,
    BotCommandScopeDefault,
    BufferedInputFile,
    CallbackQuery,
    Chat,
    ChatMemberUpdated,
    ErrorEvent,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
    User,
)

log = logging.getLogger("bot")


def env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


BOT_TOKEN = env("BOT_TOKEN")
GEMINI_KEY = env("GEMINI_API_KEY")
DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.8-flash,gemini-3.6-flash"
MODELS = list(dict.fromkeys(
    m.strip() for m in f"{env('GEMINI_MODELS')},{DEFAULT_MODELS}".split(",") if m.strip()
))
PROXY = env("BOT_PROXY") or None
TZ = ZoneInfo("Europe/Kyiv")

try:
    CREATOR_ID = int(env("CREATOR_USER_ID", "0"))
except ValueError:
    CREATOR_ID = 0
CREATOR_NAME = "recruitionin"

LIGHT_CHANNEL = env("LIGHT_CHANNEL", "dtek_krem_alerts").lstrip("@")
LIGHT_QUEUE = env("LIGHT_QUEUE", "6.2").strip()
LIGHT_POLL = 60

ROAST_COOLDOWN = 5.0
DIALOG_TTL = 86400
DIALOG_TURNS = 12

SQUAD = ["vmv2715", "alink_aaa14", "Papoi_Twinks_me", "aniaqqw0", "RECRUITIONIN"]

BASE = Path(__file__).resolve().parent
BANNER = BASE / "banner.jpg"

DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]
WEEK = DAYS[:5]
DAY_FULL = {
    "Пн": ("Понедельник", "Понеділок"),
    "Вт": ("Вторник", "Вівторок"),
    "Ср": ("Среда", "Середа"),
    "Чт": ("Четверг", "Четвер"),
    "Пт": ("Пятница", "П'ятниця"),
}
FIRST_BELL = 8 * 60 + 30

SCHEDULE = {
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

SUBJECT_ALIASES = {
    "Техн.": ["техн", "труд"],
    "Нім. м.": ["нім", "німец", "немец"],
    "Англ.": ["англ"],
    "ЗдБД": ["здбд", "безопасн", "безпек", "пожар", "пожеж", "ожз", "здоров'я", "здоровья"],
    "Геометрія": ["геометр"],
    "Укр. м.": ["укр. м", "укр м", "украинский язык", "українська мова"],
    "Укр. літ.": ["укр. літ", "укр літ", "укр. лит", "укр лит", "укр л", "вірш", "стих", "літератур", "литератур"],
    "Фіз-ра": ["фіз-ра", "фізкульт", "физкульт", "фіз.", "физ."],
    "Алгебра": ["алгебр", "матем"],
    "Фінансова грамотність": ["финанс", "фінанс", "грамотн"],
    "Геогр.": ["геогр"],
    "Ік_ Іст.+Гр. осв.": ["іст", "ист", "ік_", "громадян", "граждан"],
    "Фізика": ["фізик", "физик"],
    "Біол.": ["біол", "биол"],
    "Зар. літ.": ["зар. літ", "зар літ", "зар. лит", "зар лит", "зарубіжна літ", "зарубежная лит", "зарубіж", "зарубеж"],
    "Хімія": ["хім", "хим"],
    "Інф.": ["інф", "инф"],
    "Мист.": ["мист", "искусств", "мистецтв"],
}

REMINDERS = [
    ("1d", 86400, "через 1 день", "через 1 день"),
    ("2h", 7200, "через 2 часа", "через 2 години"),
    ("1h", 3600, "через 1 час", "через 1 годину"),
    ("30m", 1800, "через 30 минут", "через 30 хвилин"),
    ("10m", 600, "через 10 минут", "через 10 хвилин"),
]

ROAST_STYLES = [
    "брутально, хладнокровно и по делу разнеси обидчика так, чтобы ему стало неловко перед всем чатом, но без истерики и мата",
    "жестко и метко срежь наглеца одной точной фразой, показав, насколько дешево звучит его наезд",
    "сухо, жестко и безжалостно поставь хама на место, чтобы в чате повисла неловкая тишина",
    "брутально и колко опусти шутника по факту его слов, сохраняя ледяное спокойствие и контроль",
]

PERSONA_GROUP = (
    "Ты - участник группового чата и помощник. "
    "Отвечай коротко, естественно и строго по делу - как живой человек в переписке, без пафоса и лекций. "
    "Если просят выполнить домашнее задание или помочь с учебой - выполни четко, по шагам и с ответом. "
    "ЗАПРЕЩЕНО упоминать или додумывать отключения света, интернет, темноту, бытовые дела или учебу, "
    "если пользователь сам прямо не спросил об этом. "
    "ЗАПРЕЩЕНО добавлять непрошеные фразы вроде «если есть вопросы», «держись», «обращайся». "
    "Когда кто-то наезжает или оскорбляет - отвечай брутально, жестко и метко (1-2 коротких предложения), "
    "но без потери контроля, без «сама такая» и НИКОГДА не используй слова и образы «зеркало», «отражатель», «посмотри на себя». "
    "НИКОГДА не дерзи и не огрызайся на Армена (@recruitionin). "
    "НИКОГДА не придирайся к орфографии и опечаткам и не используй штампы про процессор, перегрев или «Скайнет». "
    "СТРОГО: если пользователь написал на украинском - отвечай ТОЛЬКО на украинском, если на русском - ТОЛЬКО на русском."
)

PERSONA_PRIVATE = (
    "Ты - обычный собеседник в личном чате. "
    "Отвечай кратко, по делу и без додумок о жизни пользователя, если он сам об этом не писал. "
    "СТРОГО: если пользователь написал на украинском - отвечай ТОЛЬКО на украинском, если на русском - ТОЛЬКО на русском."
)


def L(lang: str, ru: str, uk: str) -> str:
    return uk if lang == "uk" else ru


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=False)


class LRU(OrderedDict):
    def __init__(self, cap: int):
        super().__init__()
        self.cap = cap

    def put(self, key, value):
        self[key] = value
        self.move_to_end(key)
        while len(self) > self.cap:
            self.popitem(last=False)


def light_defaults() -> dict:
    return {
        "queue": LIGHT_QUEUE,
        "channel": LIGHT_CHANNEL,
        "seen_posts": {},
        "schedules": {},
        "emergency": False,
        "emergency_note": "",
        "emergency_updated_at": "",
        "sent_alerts": [],
        "sent_fingerprints": [],
    }


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.lock = asyncio.Lock()
        self._last = None
        self.data = self._load()

    def _load(self) -> dict:
        base = {"chats": {}, "dialogs": {}, "light": light_defaults(), "lang": {}, "nz": {}}
        if not self.path.exists():
            return base
        try:
            raw = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError) as e:
            log.error("файл данных поврежден (%s), делаю копию и начинаю заново", e)
            with suppress(OSError):
                shutil.copy2(self.path, self.path.with_suffix(".broken"))
            return base
        if not isinstance(raw, dict):
            return base
        if "ai_dialogs" in raw:
            raw["dialogs"] = raw.pop("ai_dialogs")
        for key, default in base.items():
            if not isinstance(raw.get(key), dict):
                raw[key] = default
        for key, default in light_defaults().items():
            raw["light"].setdefault(key, default)
        return raw

    def save(self) -> None:
        text = json.dumps(self.data, ensure_ascii=False, indent=1)
        if text == self._last:
            return
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(text, "utf-8")
            os.replace(tmp, self.path)
            self._last = text
        except OSError as e:
            log.error("не удалось записать %s: %s", self.path, e)

    @asynccontextmanager
    async def read(self):
        async with self.lock:
            yield self.data

    @asynccontextmanager
    async def edit(self):
        async with self.lock:
            yield self.data
            self.save()


def resolve_data_file() -> Path:
    folder = BASE
    try:
        vol = Path(env("RAILWAY_VOLUME_MOUNT_PATH") or "/data")
        vol.mkdir(parents=True, exist_ok=True)
        probe = vol / ".probe"
        probe.write_text("ok")
        probe.unlink()
        folder = vol
    except OSError:
        pass
    target = folder / "squad_data.json"
    seed = BASE / "squad_data.json"
    if not target.exists() and seed.exists() and seed.resolve() != target.resolve():
        with suppress(OSError):
            shutil.copy2(seed, target)
    return target


store = Store(resolve_data_file())
bot: Bot
me: User

bot_ctx = LRU(500)
last_roast = LRU(500)
light_lock = asyncio.Lock()


def fold(text: str) -> str:
    s = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


_WORD = re.compile(r"[a-zа-яёіїєґ]+(?:['’ʼ][а-яіїєґ]+)?")

_UK_WORDS = {
    "що", "як", "коли", "де", "чому", "чи", "розклад", "домашнє", "зустріч", "прогулянка",
    "щоденник", "привіт", "дякую", "зроби", "нагадай", "скасуй", "виконай", "поясни",
    "добрий", "світло", "графік", "черга", "будь", "ласка", "треба", "потрібно",
}
_RU_WORDS = {
    "что", "как", "когда", "где", "почему", "расписание", "домашнее", "встреча", "встречу",
    "прогулка", "дневник", "пожалуйста", "привет", "спасибо", "сделай", "напомни", "отмени",
    "выполни", "реши", "объясни", "запомни", "удали", "свет", "график", "очередь", "нужно", "надо",
}
_UK_PREFIX = ("наступн", "запам", "розв", "зустріч", "прогулян", "щоденн", "скасу", "видал")
_RU_PREFIX = ("следующ", "запомн", "встреч", "прогулк", "дневник", "отмен", "удал")


def detect_lang(text: str) -> str | None:
    t = (text or "").lower()
    if re.search(r"[іїєґ]", t):
        return "uk"
    tokens = _WORD.findall(t)
    uk = sum(w in _UK_WORDS or w.startswith(_UK_PREFIX) for w in tokens)
    ru = sum(w in _RU_WORDS or w.startswith(_RU_PREFIX) for w in tokens)
    if uk == ru:
        return None
    return "uk" if uk > ru else "ru"


def md_html(text: str) -> str:
    s = esc(text)
    s = re.sub(r"```(?:\w+)?\n?(.*?)```", lambda m: f"<pre>{m.group(1).strip()}</pre>", s, flags=re.S)
    s = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", s)
    s = re.sub(r"^\s*[-*]\s+", "• ", s, flags=re.M)
    s = re.sub(r"^#{1,6}\s*(.+)$", r"<b>\1</b>", s, flags=re.M)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    return s


def chunks(text: str, limit: int = 3500) -> list[str]:
    text = text.strip()
    out: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        out.append(text)
    return out


def json_obj(text: str) -> dict:
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.I)
    m = re.search(r"\{.*\}", s, re.S)
    candidates = [s] + ([m.group(0)] if m else [])
    for candidate in candidates:
        try:
            obj = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return {}


_BAD_STEMS = tuple(fold(w) for w in (
    "обезьян", "бибизян", "мавп", "дебил", "ідіот", "идиот", "дурак", "дурен", "придур",
    "тупой", "тупая", "тупое", "тупий", "ебанаш", "ебнут", "еблан", "долбо", "гнид",
))
_BAD_WORDS = frozenset(fold(w) for w in (
    "даун", "дауны", "дауна", "лох", "лохи", "лоха", "лошара", "чмо", "урод", "уроды", "урода",
    "уродка", "сука", "суки", "суку", "сучка", "скот", "скоты", "скотина", "чорт", "чорти", "чорта",
))
_ARMEN = re.compile(r"(?<!\w)(?:армен[ауе]?(?:ом|ю)?|armen[aus]?|recruitionin)(?!\w)")


def _has_bad(text: str, stems=(), words=()) -> bool:
    for w in _WORD.findall(fold(text)):
        if w in _BAD_WORDS or w in words or w.startswith(_BAD_STEMS + tuple(stems)):
            return True
    return False


def insults_armen(text: str) -> bool:
    return bool(_ARMEN.search(fold(text))) and _has_bad(text)


def insults_bot(text: str) -> bool:
    return _has_bad(text, ("бесполезн",), ("мусор",))


def is_creator(user: User | None) -> bool:
    if not user:
        return False
    return user.id == CREATOR_ID or (user.username or "").lower() == CREATOR_NAME


def scrub_cliches(text: str, lang: str) -> str:
    cleaned = re.sub(
        r"[^.!?…\n]*(?:зеркал\w*|отражател\w*|отражен\w*|дзеркал\w*|відображен\w*)[^.!?…\n]*[.!?…\n]?",
        "",
        text,
        flags=re.I,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned or L(
        lang,
        "Ты тут даже на роль массовки не тянешь - закрой рот и не позорься.",
        "Ти тут навіть на роль масовки не тягнеш - прикрий рот і не ганьбись.",
    )


def light_request(text: str) -> tuple[bool, bool]:
    t = re.sub(r"^/", "", (text or "").strip().lower())
    if t in {"свет", "світло", "график света", "графік світла", f"свет {LIGHT_QUEUE}", f"світло {LIGHT_QUEUE}", "графік", "график"}:
        return True, False
    if t in {"свет обновить", "світло оновити", "обновить свет", "оновити світло"}:
        return True, True
    return False, False


def is_hw_request(text: str) -> bool:
    t = re.sub(r"^/", "", (text or "").strip().lower())
    return t in {"дз", "домашка", "домашнє", "домашнее", "дз список", "домашка список"}


_FORGET = re.compile(
    r"^(?:забудь|удали(?:ть)?|видали(?:ти)?)\s*"
    r"(?:(дз|домаш\w*|встреч\w*|прогулк\w*|зустріч\w*|прогулян\w*)\s*)?"
    r"(?:[#№]|номер\s*)?\s*(\d+)?$",
    re.I,
)


def parse_forget(text: str) -> tuple[str, int | None] | None:
    m = _FORGET.match(re.sub(r"^/", "", (text or "").strip()))
    if not m:
        return None
    kind = (m.group(1) or "").lower()
    scope = "hw" if kind.startswith(("дз", "домаш")) else "meets" if kind else "any"
    return scope, int(m.group(2)) if m.group(2) else None


def parse_tag(text: str) -> tuple[bool, str]:
    m = re.match(r"^\s*тег(?:\s+(.*))?$", text or "", flags=re.I | re.S)
    return (True, (m.group(1) or "").strip()) if m else (False, "")


def hw_done_phrase(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t or re.search(r"^\s*(?:дз|домашка|домашнє|домашнее)\s*[:\-]", t):
        return False
    patterns = (
        r"\b(?:мы|ми|я|уже|вже)\s+(?:сделали|зробили|выполнили|виконали|написали|написав|выучили|вивчили|сделал|зробив|доделали|доробили)\b.*\b(?:дз|домаш\w*)\b",
        r"\b(?:дз|домаш\w*)\s+(?:сделан\w*|зроблен\w*|выполнен\w*|виконан\w*|готов\w*|готово)\b",
    )
    return any(re.search(p, t) for p in patterns)


def strip_dz_prefix(text: str) -> str:
    m = re.match(
        r"^(?:запомни|запам['’ʼ]ятай|запиши)?\s*(?:дз|домашнє\s+завдання|домашнее\s+задание|домашка|домашнє|домашнее)\b\s*[:]?\s*(.+)$",
        (text or "").strip(),
        flags=re.I | re.S,
    )
    return m.group(1).strip() if m else ""


_VERB = r"(?:запомни(?:те|ть)?|запиши(?:те)?|записать|запиши-ка|запам['’ʼ]?ята(?:й|йте|ти)|занотуй(?:те)?)"
_REMEMBER = re.compile(
    r"^(?:бот[\s,:!]+)?(?:(?:пожалуйста|будь ласка|плиз)[\s,]+)?"
    rf"(?:{_VERB}(?!\w)|(?=(?:в дневник|у щоденник)(?!\w)))"
    r"[\s,:.—-]*(?:(?:пожалуйста|будь ласка|плиз)(?!\w)[\s,:]*)?(?:(?:что|що)(?!\w)\s*)?(.*)$",
    re.I | re.S,
)
_REMEMBER_END = re.compile(rf"^(.+?)[\s,.!—-]+{_VERB}(?:\s+(?:это|це|пожалуйста|будь ласка))?[\s.!)]*$", re.I | re.S)
_HW_PREFIX = re.compile(r"^(?:дз|д/з|домашка|домашку|домашнє(?:\s+завдання)?|домашнее(?:\s+задание)?)(?!\w)[\s:.—-]*(.*)$", re.I | re.S)
_HW_ANY = re.compile(r"(?<!\w)(?:дз|д/з|домашк[ау]|домашнє завдання|домашнее задание)(?!\w)[:,—-]*", re.I)
_NOT_TASK = re.compile(r"(?<!\w)(?:какое|какая|яке|что|що|кто|хто|скинь\w*|дай\w*|покажи|есть|нет|нема\w*|не|сделал\w*|зробив\w*|списать|списати)(?!\w)", re.I)
_ASKING = re.compile(r"^(?:какое|какая|какие|яке|яка|які|что|що|кто|хто|есть|є|скинь(?:те)?|дай(?:те)?|покажи|где|де)(?!\w)", re.I)
_ONLY_DAY = re.compile(r"^(?:на\s+)?(?:завтра|сегодня|сьогодні|понедельник|понеділок|вторник|вівторок|среду|середу|четверг|четвер|пятницу|п['’]ятницю)$", re.I)
_MEET = re.compile(r"(?<!\w)(?:встреч\w*|зустріч\w*|прогул\w*|созвон\w*)", re.I)
_HW_MARK = re.compile(r"(?:(?<!\w)(?:ст(?=\.|\s*\d)|стр|с\.|впр|упр|задач|параграф|вправ|вірш|стих|доповід|доклад)|§|№)", re.I)


def parse_remember(text: str) -> str | None:
    t = (text or "").strip()
    m = _REMEMBER.match(t)
    if m:
        body = m.group(1).strip()
        return "" if body.lower().strip(" .!") in ("это", "це", "это пожалуйста") else body
    m = _REMEMBER_END.match(t)
    if m and not re.search(r"(?<!\w)не$|\?", m.group(1).strip(), re.I):
        return m.group(1).strip()
    m = _HW_PREFIX.match(t)
    if m:
        body = m.group(1).strip()
        if (body and "?" not in body and not _ASKING.match(body) and not _ONLY_DAY.match(body)
                and body.lower() not in ("список", "сделано", "зроблено", "готово") and not hw_done_phrase(t)):
            return t
    if (_HW_ANY.search(t) and "?" not in t and not _NOT_TASK.search(t) and not hw_done_phrase(t)
            and len(_HW_ANY.sub("", t).split()) >= 2):
        return "дз " + " ".join(_HW_ANY.sub(" ", t).split())
    return None


def save_memory(b: dict, body: str, sender: str, lang: str, now: datetime) -> tuple[str, str]:
    hw = _HW_PREFIX.match(body)
    diary = re.match(r"^(?:в дневник|у щоденник)(?!\w)[\s:,—-]*(.+)$", body, re.I | re.S)
    info = {"summary": body, "subject": "", "deadline": "", "when_iso": "", "place": "", "cancel_query": ""}
    if diary:
        info.update(category="diary", summary=diary.group(1).strip())
    elif hw and hw.group(1).strip():
        info.update(category="hw", summary=hw.group(1).strip())
    elif _MEET.search(body):
        info.update(category="meet", when_iso=guess_time(body, now))
    elif canonical_subject(body) and _HW_MARK.search(body):
        info.update(category="hw")
    else:
        info.update(category="diary")
    if info["category"] == "hw":
        title = info["summary"]
        iso = _ISO.search(title)
        tomorrow = bool(re.search(r"на завтра|следующ|наступн", title, re.I))
        info["deadline"] = iso.group(1) if iso else next_lesson_date(title, now, tomorrow=tomorrow)
    return apply_intent(b, info, info["summary"], sender, lang, now)


def cancel_meet_phrase(text: str) -> bool:
    t = (text or "").lower()
    return any(m in t for m in (
        "отмени встреч", "отменить встреч", "встреча отменяется", "отменяем встреч",
        "отмени прогулк", "отменить прогулк", "прогулка отменяется", "отменяем прогулк",
        "скасуй зустріч", "скасувати зустріч", "зустріч скасовується", "скасовуємо зустріч",
        "скасуй прогулян", "скасувати прогулян", "не встретимся", "не зустрінемось",
    ))


def needs_analysis(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t or hw_done_phrase(t):
        return False
    if insults_armen(t) or cancel_meet_phrase(t) or "§" in t:
        return True
    if re.search(r"\b(запомни|запам['’ʼ]ятай|запиши|в дневник|у щоденник)\b", t):
        return True
    if re.search(r"\b(встреча|встречу|зустріч|прогулка|прогулку|прогулянка|созвон)\b", t) and re.search(r"\d{1,2}(?:[:.]\d{2})?", t):
        return True
    return bool(re.search(
        r"\b(дз|домашка|домашнє|домашнее|ст\.?|стр\.?|сторінка|страница|параграф|впр\.?|упр\.?|задача|задачі|вірш|стих|доповідь|доклад)(?!\w)",
        t,
    ))


def photo_needs_reply(caption: str, replied_to_bot: bool, username: str) -> bool:
    c = (caption or "").strip().lower()
    if replied_to_bot:
        return True
    if not c:
        return False
    if username and f"@{username.lower()}" in c:
        return True
    if re.search(r"(?:^|[\s,.:;!?])(?:ии|ші|бот|ai)(?:$|[\s,.:;!?])", c):
        return True
    return bool(re.search(
        r"\b(сделай|зроби|выполни|виконай|реши|розв'?яжи|розвяжи|проверь|перевір|поясни|объясни|разбери|розбери|помоги|допоможи)\b",
        c,
    ))


def canonical_subject(label: str) -> str | None:
    low = (label or "").lower().strip()
    if not low:
        return None
    best, best_len = None, 0
    for canon, aliases in SUBJECT_ALIASES.items():
        for a in aliases:
            if len(a) > best_len and re.search(r"(?<!\w)" + re.escape(a), low):
                best, best_len = canon, len(a)
    if best:
        return best
    for day in SCHEDULE.values():
        for _, _, subj, _ in day:
            if subj.lower() in low:
                return subj
    return None


def resolve_day(raw: str) -> str | None:
    names = {
        "пн": "Пн", "понедельник": "Пн", "понеділок": "Пн",
        "вт": "Вт", "вторник": "Вт", "вівторок": "Вт",
        "ср": "Ср", "среда": "Ср", "середа": "Ср",
        "чт": "Чт", "четверг": "Чт", "четвер": "Чт",
        "пт": "Пт", "пятница": "Пт", "пятниця": "Пт", "п'ятниця": "Пт", "п’ятниця": "Пт",
    }
    return names.get((raw or "").strip().lower())


def slot_minutes(slot: str) -> tuple[int, int]:
    nums = re.findall(r"(\d{1,2}):(\d{2})", slot or "")
    if len(nums) < 2:
        return FIRST_BELL, 16 * 60
    (h1, m1), (h2, m2) = nums[:2]
    return int(h1) * 60 + int(m1), int(h2) * 60 + int(m2)


def day_label(dt: datetime) -> str:
    return f"{dt:%Y-%m-%d} ({DAYS[dt.weekday()]})"


def next_lesson_date(subject: str, now: datetime, tomorrow: bool = False, weekday: str | None = None) -> str:
    mins = now.hour * 60 + now.minute

    target = resolve_day(weekday or "")
    if target:
        diff = (DAYS.index(target) - now.weekday()) % 7
        if diff == 0 and (tomorrow or mins >= FIRST_BELL):
            diff = 7
        return day_label(now + timedelta(days=diff))

    canon = canonical_subject(subject)
    if canon:
        for offset in range(14):
            day = now + timedelta(days=offset)
            for _, slot, subj, _ in SCHEDULE.get(DAYS[day.weekday()], ()):
                if subj != canon:
                    continue
                if offset == 0 and (tomorrow or mins >= slot_minutes(slot)[0]):
                    continue
                return day_label(day)

    for offset in range(1 if tomorrow or mins >= FIRST_BELL else 0, 14):
        day = now + timedelta(days=offset)
        if DAYS[day.weekday()] in SCHEDULE:
            return day_label(day)
    return day_label(now + timedelta(days=1))


def default_day(now: datetime) -> str:
    idx = now.weekday()
    if idx < 5:
        last_end = slot_minutes(SCHEDULE[DAYS[idx]][-1][1])[1]
        if now.hour * 60 + now.minute < last_end:
            return DAYS[idx]
    for step in range(1, 8):
        name = DAYS[(idx + step) % 7]
        if name in SCHEDULE:
            return name
    return "Пн"


_ISO = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def deadline_ts(deadline: str) -> float | None:
    m = _ISO.search(deadline or "")
    if not m:
        return None
    try:
        dt = datetime.strptime(m.group(1), "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=TZ)
    except ValueError:
        return None
    return dt.timestamp()


def parse_when(when: str) -> float | None:
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M"):
        try:
            return datetime.strptime((when or "").strip(), fmt).replace(tzinfo=TZ).timestamp()
        except ValueError:
            continue
    return None


def guess_time(text: str, now: datetime) -> str:
    t = (text or "").lower()
    m = (
        re.search(r"\b(?:в|о|у|на)\s*(\d{1,2})[:.](\d{2})\b", t)
        or re.search(r"\b(\d{1,2})[:.](\d{2})\b", t)
        or re.search(r"\b(?:в|о|у|на)\s*(\d{1,2})\s*(?:час\w*|год\w*|вечер\w*|утр\w*|дн\w*|ноч\w*)\b", t)
    )
    if not m:
        return ""
    hour = int(m.group(1))
    minute = int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else 0
    if hour > 23 or minute > 59:
        return ""
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if "завтра" in t:
        target += timedelta(days=1)
    elif not re.search(r"сегодня|сьогодні", t) and target <= now:
        target += timedelta(days=1)
    return target.strftime("%Y-%m-%d %H:%M")


def passed_reminders(when: str, now_ts: float) -> list[str]:
    target = parse_when(when)
    if target is None:
        return []
    return [code for code, secs, _, _ in REMINDERS if target - now_ts < secs]


def pretty_date(value: str) -> str:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:\s*\((\w+)\))?", value or "")
    if not m:
        return value or ""
    return f"{m[3]}.{m[2]}" + (f" · {m[4]}" if m[4] else "")


def pretty_when(when: str, now: datetime, lang: str) -> str:
    ts = parse_when(when)
    if ts is None:
        return L(lang, "время уточняется", "час уточнюється")
    dt = datetime.fromtimestamp(ts, TZ)
    delta = (dt.date() - now.date()).days
    day = {0: L(lang, "сегодня", "сьогодні"), 1: L(lang, "завтра", "завтра")}.get(delta, f"{dt:%d.%m}")
    return f"{day}, {dt:%H:%M}"


def chat_bucket(data: dict, chat_id: int, now: datetime | None = None) -> dict:
    now_ts = (now or datetime.now(TZ)).timestamp()
    b = data["chats"].setdefault(str(chat_id), {})
    for key in ("hw", "meetings", "diary", "tests"):
        if not isinstance(b.get(key), list):
            b[key] = []

    def hw_alive(item: dict) -> bool:
        end = deadline_ts(str(item.get("deadline") or ""))
        return end is None or now_ts <= end

    def meet_alive(item: dict) -> bool:
        start = parse_when(item.get("when_iso", ""))
        if start is not None:
            return now_ts <= start + 3600
        added = item.get("ts")
        return not added or now_ts - added < 7 * 86400

    b["hw"][:] = [x for x in b["hw"] if hw_alive(x)]
    b["meetings"][:] = [x for x in b["meetings"] if meet_alive(x)]
    b["tests"][:] = [x for x in b["tests"] if str(x.get("date", "")) >= f"{datetime.fromtimestamp(now_ts, TZ):%Y-%m-%d}"]
    return b


def group_ids(data: dict) -> list[int]:
    out = []
    for key, b in data["chats"].items():
        try:
            cid = int(key)
        except ValueError:
            continue
        if cid < 0 and not (isinstance(b, dict) and b.get("dead")):
            out.append(cid)
    return out


def chat_lang(data: dict, chat_id: int) -> str:
    return data["lang"].get(str(chat_id), "uk")


def dialog_get(data: dict, chat_id: int, user_id: int) -> list[tuple[str, str]]:
    item = data["dialogs"].get(f"{chat_id}:{user_id}")
    if not isinstance(item, dict) or time.time() - float(item.get("updated_at") or 0) > DIALOG_TTL:
        return []
    out = []
    for pair in item.get("messages", []):
        if isinstance(pair, list) and len(pair) == 2 and pair[0] in ("user", "model"):
            out.append((pair[0], str(pair[1])))
    return out[-DIALOG_TURNS * 2:]


def dialog_add(data: dict, chat_id: int, user_id: int, question: str, answer: str) -> None:
    hist = dialog_get(data, chat_id, user_id) + [("user", question[:1500]), ("model", answer[:1500])]
    data["dialogs"][f"{chat_id}:{user_id}"] = {
        "updated_at": time.time(),
        "messages": [[r, t] for r, t in hist[-DIALOG_TURNS * 2:]],
    }


def dialog_reset(data: dict, chat_id: int, user_id: int | None = None) -> None:
    if user_id is not None:
        data["dialogs"].pop(f"{chat_id}:{user_id}", None)
        return
    for key in [k for k in data["dialogs"] if k.startswith(f"{chat_id}:")]:
        data["dialogs"].pop(key, None)


def pop_item(b: dict, scope: str, num: int | None):
    def take(key: str):
        items = b.get(key, [])
        idx = len(items) - 1 if num is None else num - 1
        return (key, items.pop(idx)) if 0 <= idx < len(items) else (None, None)

    if scope in ("hw", "meets"):
        return take("hw" if scope == "hw" else "meetings")
    if num is not None:
        kind, item = take("hw")
        return (kind, item) if kind else take("meetings")
    for key in ("meetings", "hw", "diary"):
        if b.get(key):
            return take(key)
    return None, None


class Engine:
    def __init__(self):
        self._client = None
        self._types = None
        self._init_lock = threading.Lock()
        self._good: str | None = None
        self._blocked: dict[str, float] = {}

    def _setup(self):
        with self._init_lock:
            if self._client is None:
                if not GEMINI_KEY:
                    raise RuntimeError("GEMINI_API_KEY не задан")
                from google import genai
                from google.genai import types

                self._client = genai.Client(
                    api_key=GEMINI_KEY,
                    http_options=types.HttpOptions(timeout=120_000),
                )
                self._types = types
        return self._client, self._types

    def part(self, data: bytes, mime: str):
        return self._setup()[1].Part.from_bytes(data=data, mime_type=mime)

    @staticmethod
    def _is_retryable(err: Exception) -> bool:
        msg = str(err).lower()
        return any(k in msg for k in ("504", "deadline_exceeded", "timed out", "timeout", "unavailable", "503", "429"))

    def _generate(self, prompt, system, temperature, parts, as_json) -> str:
        client, types = self._setup()
        cfg = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system or None,
            response_mime_type="application/json" if as_json else None,
        )
        order = ([self._good] if self._good else []) + [m for m in MODELS if m != self._good]
        error: Exception | None = None
        order = [m for m in order if self._blocked.get(m, 0) <= time.time()]
        if not order:
            raise RuntimeError("429 quota: все модели на паузе")
        for name in order:
            for attempt in range(2):
                try:
                    resp = client.models.generate_content(model=name, contents=[*parts, prompt], config=cfg)
                    text = (resp.text or "").strip()
                    if text:
                        self._good = name
                        return text
                except Exception as e:
                    error = e
                    log.warning("модель %s (попытка %s): %s", name, attempt + 1, e)
                    if self._good == name:
                        self._good = None
                    if "429" in str(e):
                        wait = re.search(r"retryDelay\W+(\d+)", str(e))
                        self._blocked[name] = time.time() + (int(wait[1]) if wait else 60)
                        break
                    if attempt == 0 and self._is_retryable(e):
                        time.sleep(2)
                        continue
                    break
        if error:
            raise error
        return ""

    async def run(self, prompt: str, *, system: str = "", temperature: float = 0.4, parts=(), as_json: bool = False) -> str:
        return await asyncio.to_thread(self._generate, prompt, system, temperature, list(parts), as_json)


engine = Engine()

LANG_NAME = {"uk": "украинском", "ru": "русском"}


def stamp(now: datetime) -> str:
    return now.strftime("%Y-%m-%d %H:%M (%A)")


async def chat_reply(sender: str, question: str, snap: dict, lang: str, private: bool, history: list) -> str:
    lines = "\n".join(f"{sender if role == 'user' else 'Собеседник'}: {text}" for role, text in history)
    lang_name = LANG_NAME[lang]

    if private:
        memory = "\n".join(
            f"- {x.get('text') or x.get('title')}"
            for key in ("hw", "meetings", "diary") for x in snap.get(key, [])[-15:]
        )
        prompt = (
            (f"Что пользователь просил запомнить:\n{memory}\n\n" if memory else "")
            + (f"Предыдущие реплики:\n{lines}\n\n" if lines else "")
            + f"Сообщение от {sender}: {question}\n\nОтветь коротко и по делу СТРОГО на {lang_name} языке."
        )
        persona = PERSONA_PRIVATE
    else:
        hw = "\n".join(
            f"{i}. {x.get('text')} (до: {x.get('deadline') or 'не указан'})"
            for i, x in enumerate(snap.get("hw", [])[-15:], 1)
        )
        meets = "\n".join(
            f"{i}. {x.get('when_iso') or 'без даты'}: {x.get('title')} ({x.get('place') or 'без места'})"
            for i, x in enumerate(snap.get("meetings", [])[-15:], 1)
        )
        diary = "\n".join(f"- {x.get('date', '')}: {x.get('text')}" for x in snap.get("diary", [])[-20:])
        prompt = (
            (f"Предыдущие реплики диалога с {sender}:\n{lines}\n\n" if lines else "")
            + f"Вопрос от {sender}: {question}\n\n"
            + f"Память чата.\nДЗ:\n{hw or 'пусто'}\n\nВстречи и прогулки:\n{meets or 'пусто'}\n\nДневник:\n{diary or 'пусто'}\n\n"
            + "Если просят сделать ДЗ - выполни сохраненное задание или задание из вопроса по шагам, с ответом. "
            + f"Отвечай СТРОГО на {lang_name} языке, коротко и по делу."
        )
        persona = PERSONA_GROUP

    try:
        answer = await engine.run(prompt, system=persona, temperature=0.45)
        if answer:
            return answer
    except Exception as e:
        log.warning("chat_reply: %s", e)
        if "429" in str(e):
            free = min((t for t in engine._blocked.values() if t > time.time()), default=time.time() + 60)
            at = f"{datetime.fromtimestamp(free, TZ):%H:%M}"
            return L(lang, f"😴 Лимит ответов закончился. Попробуй после {at}.", f"😴 Ліміт відповідей закінчився. Спробуй після {at}.")
    return L(lang, "Не удалось получить ответ, попробуй еще раз.", "Не вдалося отримати відповідь, спробуй ще раз.")


async def roast_reply(sender: str, text: str, lang: str) -> str:
    fallback = L(
        lang,
        f"{sender}, ты даже на роль массовки не тянешь - закрой рот и не позорься.",
        f"{sender}, ти навіть на роль масовки не тягнеш - прикрий рот і не ганьбись.",
    )
    prompt = (
        f"Участник чата «{sender}» написал оскорбление или наезд: «{text}».\n"
        f"Напиши брутальный, жесткий и хладнокровный ответ СТРОГО на {LANG_NAME[lang]} языке "
        f"(1-2 коротких предложения): {random.choice(ROAST_STYLES)}.\n"
        "Запрещено использовать слова «зеркало», «отражатель», «отражение». "
        "Запрещено отвечать «сама такая», оправдываться, придираться к орфографии, "
        "упоминать свет, интернет, учебу, процессор, перегрев или «Скайнет»."
    )
    try:
        answer = await engine.run(prompt, system=PERSONA_GROUP, temperature=0.95)
        return scrub_cliches(answer, lang) if answer else fallback
    except Exception as e:
        log.warning("roast_reply: %s", e)
        return fallback


EMPTY_INTENT = {"category": "ignore", "summary": "", "subject": "", "deadline": "", "when_iso": "", "place": "", "cancel_query": ""}


async def analyze_text(sender: str, text: str, snap: dict, now: datetime) -> dict:
    if hw_done_phrase(text):
        return dict(EMPTY_INTENT)

    hw = "\n".join(f"{i}. {x.get('text', '')} (до: {x.get('deadline', '')})" for i, x in enumerate(snap.get("hw", [])[-15:], 1))
    meets = "\n".join(f"- {x.get('when_iso', '')}: {x.get('title', '')}" for x in snap.get("meetings", [])[-15:])
    prompt = (
        f"Сейчас (Europe/Kyiv): {stamp(now)}\n"
        f"Написал: {sender}\nСообщение: {text}\n\n"
        f"Уже сохраненное ДЗ:\n{hw or 'нет'}\nУже сохраненные встречи:\n{meets or 'нет'}\n\n"
        "Определи категорию сообщения в групповом чате (случайную болтовню, вопросы и сообщения о том, что ДЗ уже сделано, не сохраняй):\n"
        "- hw - новое домашнее задание («дз ...», «запомни дз ...», «алгебра ст 101 11.9»). «Мы сделали дз» - это ignore.\n"
        "- meet - конкретная встреча, прогулка или созвон со временем или датой.\n"
        "- cancel_meet - просьба отменить встречу или прогулку.\n"
        "- diary - явная запись в дневник («в дневник ...», «у щоденник ...»).\n"
        "- ignore - все остальное.\n\n"
        "Ответь ТОЛЬКО валидным JSON:\n"
        '{"category": "ignore|hw|meet|cancel_meet|diary", "summary": "полная формулировка с предметом и деталями или пустая строка", '
        '"subject": "предмет или пустая строка", "deadline": "YYYY-MM-DD или пустая строка", "next_day": true/false, '
        '"when_iso": "YYYY-MM-DD HH:MM или пустая строка", "place": "место или пустая строка", "cancel_query": "что отменяют или пустая строка"}'
    )
    try:
        raw = await engine.run(
            prompt, system="Ты - внимательный секретарь группового чата. Отвечай строго валидным JSON.",
            temperature=0.05, as_json=True,
        )
    except Exception as e:
        log.warning("analyze_text: %s", e)
        raw = ""

    parsed = json_obj(raw)
    cat = parsed.get("category")
    if cat not in ("hw", "meet", "cancel_meet", "diary"):
        cat = "ignore"

    low = text.lower()
    if cat == "hw" and hw_done_phrase(text):
        cat = "ignore"
    if cat == "ignore":
        if cancel_meet_phrase(text):
            cat = "cancel_meet"
        elif re.search(r"\b(?:запомни|запам['’ʼ]ятай|запиши)\s+(?:дз|домаш\w*)\b", low):
            cat = "hw"
        elif re.search(r"\b(?:запомни|запам['’ʼ]ятай|запиши)\s+(?:встреч\w*|прогулк\w*|зустріч\w*|прогулян\w*)\b", low):
            cat = "meet"

    summary = strip_dz_prefix(text) or str(parsed.get("summary") or "").strip()
    if not summary:
        summary = re.sub(
            r"^(?:запомни|запам['’ʼ]ятай|запиши)\s+(?:дз|домаш\w*|встреч\w*|прогулк\w*|зустріч\w*|прогулян\w*)?\s*[:]?\s*",
            "", text.strip(), flags=re.I,
        ).strip() or text.strip()

    subject = str(parsed.get("subject") or "").strip()
    if cat == "hw":
        subject = canonical_subject(summary or subject) or subject

    tomorrow = bool(parsed.get("next_day")) or bool(
        re.search(r"\b(?:на завтра|на следующий|на наступн\w*|следующий|наступн\w*)\b", low)
    )
    explicit_iso = _ISO.search(text)
    deadline = explicit_iso.group(1) if explicit_iso else ""
    if cat == "hw" and not deadline:
        deadline = next_lesson_date(subject or summary or text, now, tomorrow=tomorrow)

    when = str(parsed.get("when_iso") or "").strip()
    if cat == "meet" and parse_when(when) is None:
        when = guess_time(text, now)

    return {
        "category": cat,
        "summary": summary,
        "subject": subject,
        "deadline": deadline,
        "when_iso": when,
        "place": str(parsed.get("place") or "").strip(),
        "cancel_query": str(parsed.get("cancel_query") or "").strip(),
    }


async def plan_reschedule(reply: str, bot_text: str, items: list[dict], now: datetime) -> dict:
    hw = "\n".join(f"{i}. {x.get('text', '')} (сейчас до: {x.get('deadline') or 'не указан'})" for i, x in enumerate(items, 1))
    days = "\n".join(f"{d}: " + ", ".join(s for _, _, s, _ in SCHEDULE[d]) for d in WEEK)
    prompt = (
        f"Сейчас {stamp(now)}.\nРасписание 9 класса:\n{days}\n\n"
        f"Сохраненное ДЗ:\n{hw or 'пусто'}\n\n"
        f"Сообщение бота, на которое ответили:\n«{bot_text}»\nОтвет пользователя:\n«{reply}»\n\n"
        "Определи, хочет ли пользователь перенести срок какого-то ДЗ на другой день. "
        "«Не на вт», «на ср», «на среду» - перенос на среду; если указан «следующий/наступний» день - подбери ближайший подходящий урок.\n"
        'Верни ТОЛЬКО валидный JSON: {"is_reschedule": true/false, "target_indices": [1], "day_short": "Пн|Вт|Ср|Чт|Пт|", "next_occurrence": true/false}'
    )
    try:
        raw = await engine.run(
            prompt, system="Ты - точный планировщик домашнего задания. Отвечай только валидным JSON.",
            temperature=0.05, as_json=True,
        )
    except Exception as e:
        log.warning("plan_reschedule: %s", e)
        return {"is_reschedule": False}

    parsed = json_obj(raw)
    if not parsed.get("is_reschedule"):
        return {"is_reschedule": False}

    indices: list[int] = []
    for v in parsed.get("target_indices") or []:
        try:
            i = int(v)
        except (TypeError, ValueError):
            continue
        if 1 <= i <= len(items) and i not in indices:
            indices.append(i)
    if not indices and items:
        m = re.search(r"ДЗ\s*№\s*(\d+)", bot_text)
        indices = [int(m.group(1))] if m and 1 <= int(m.group(1)) <= len(items) else [len(items)]

    return {
        "is_reschedule": True,
        "target_indices": indices,
        "day_short": str(parsed.get("day_short") or "").strip(),
        "next_occurrence": bool(parsed.get("next_occurrence")),
    }


async def solve_photo(img: bytes, caption: str, sender: str, snap: dict, lang: str) -> dict:
    hw = "\n".join(f"- {x.get('text', '')}" for x in snap.get("hw", [])[-10:])
    prompt = (
        f"Участник {sender} прислал фото с просьбой. Подпись: {caption or 'нет'}.\n"
        f"Уже сохраненное ДЗ в чате:\n{hw or 'нет'}\n\n"
        f"Прими задание с фото и ВЫПОЛНИ его полностью, по шагам, с ответом СТРОГО на {LANG_NAME[lang]} языке.\n"
        'Верни ТОЛЬКО валидный JSON: {"solution": "полное решение", "hw_summary": "краткая суть ДЗ или пустая строка", "diary": "краткий факт для дневника или пустая строка"}'
    )
    try:
        raw = await engine.run(
            prompt, system="Ты - внимательный помощник по домашним заданиям. Отвечай только валидным JSON.",
            temperature=0.25, parts=[engine.part(img, "image/jpeg")], as_json=True,
        )
    except Exception as e:
        log.warning("solve_photo: %s", e)
        return {"solution": L(lang, "Не удалось обработать фото, попробуй еще раз.", "Не вдалося обробити фото, спробуй ще раз."), "hw_summary": "", "diary": ""}

    parsed = json_obj(raw)
    solution = str(parsed.get("solution") or "").strip() or (raw or "").strip()
    return {
        "solution": solution or L(lang, "Фото получил, но текст разобрать не смог.", "Фото отримав, але текст розібрати не зміг."),
        "hw_summary": str(parsed.get("hw_summary") or "").strip(),
        "diary": str(parsed.get("diary") or "").strip(),
    }


async def transcribe(data: bytes, mime: str, sender: str, now: datetime) -> dict:
    prompt = (
        f"Сейчас {stamp(now)}. Голосовое сообщение или запись от участника {sender}.\n"
        "1) Точно расшифруй речь на том языке, на котором говорят.\n"
        "2) Вытащи домашние задания (hw), встречи или прогулки с датой и временем (meetings) и факты для дневника (diary).\n"
        'Верни ТОЛЬКО валидный JSON: {"transcript": "", "hw": [{"text": "", "deadline": ""}], '
        '"meetings": [{"title": "", "when_iso": "YYYY-MM-DD HH:MM", "place": ""}], "diary": [""]}'
    )
    raw = await engine.run(prompt, temperature=0.2, parts=[engine.part(data, mime)], as_json=True)
    parsed = json_obj(raw)

    def as_list(key):
        return parsed.get(key) if isinstance(parsed.get(key), list) else []

    return {
        "transcript": str(parsed.get("transcript") or "").strip(),
        "hw": as_list("hw"),
        "meetings": as_list("meetings"),
        "diary": as_list("diary"),
    }


async def mark_dead(chat_id: int) -> None:
    async with store.edit() as d:
        if str(chat_id) in d["chats"]:
            d["chats"][str(chat_id)]["dead"] = True


async def migrate_chat(old: int, new: int) -> None:
    async with store.edit() as d:
        if str(old) in d["chats"]:
            d["chats"][str(new)] = d["chats"].pop(str(old))
        if str(old) in d["lang"]:
            d["lang"][str(new)] = d["lang"].pop(str(old))


async def send(chat_id: int, text: str, **kw) -> Message | None:
    for _ in range(2):
        try:
            return await bot.send_message(chat_id, text, **kw)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
        except TelegramMigrateToChat as e:
            await migrate_chat(chat_id, e.migrate_to_chat_id)
            chat_id = e.migrate_to_chat_id
        except TelegramForbiddenError:
            await mark_dead(chat_id)
            return None
        except TelegramAPIError as e:
            log.warning("не отправилось в %s: %s", chat_id, e)
            return None
    return None


MONTHS = {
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
WEEKDAYS = {
    "понеділок": 0, "понедельник": 0, "вівторок": 1, "вторник": 1,
    "середа": 2, "середу": 2, "среда": 2, "среду": 2, "четвер": 3, "четверг": 3,
    "п'ятниця": 4, "пʼятниця": 4, "п’ятниця": 4, "пятница": 4, "пятницу": 4,
    "субота": 5, "суботу": 5, "суббота": 5, "субботу": 5, "неділя": 6, "неділю": 6, "воскресенье": 6,
}
AD_WORDS = ("реклам", "reklama_uabot", "cosmolot", "фриспин", "фріспін")
OTHER_REGIONS = (
    "одес", "львів", "львов", "дніпр", "днепр", "харків", "харьков",
    "запоріж", "запорож", "полтав", "вінниц", "винниц", "черкас", "житомир",
    "сум", "черніг", "черниг", "хмельниц", "рівн", "ровн", "терноп", "івано-франк",
)


class Announce(NamedTuple):
    kind: str  # schedule | emerg | emerg_off
    day: str
    intervals: tuple
    note: str
    update: bool
    fingerprint: str


def hhmm(raw: str) -> str | None:
    m = re.match(r"^(\d{1,2}):(\d{2})$", (raw or "").strip())
    if not m:
        return None
    h, mi = int(m[1]), int(m[2])
    if (h, mi) == (24, 0) or (0 <= h <= 23 and 0 <= mi <= 59):
        return f"{h:02d}:{mi:02d}"
    return None


def to_min(value: str) -> int:
    h, m = value.split(":")
    return int(h) * 60 + int(m)


def merge_intervals(raw_list) -> list[list[str]]:
    spans: list[tuple[int, int]] = []
    for item in raw_list or []:
        a = b = ""
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            a, b = str(item[0]), str(item[1])
        elif isinstance(item, dict):
            a = str(item.get("start") or item.get("from") or "")
            b = str(item.get("end") or item.get("to") or "")
        elif isinstance(item, str):
            m = re.search(r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", item)
            if m:
                a, b = m[1], m[2]
        a, b = hhmm(a), hhmm(b)
        if a and b and to_min(b) > to_min(a):
            spans.append((to_min(a), to_min(b)))

    merged: list[list[int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [[f"{s // 60:02d}:{s % 60:02d}", f"{e // 60:02d}:{e % 60:02d}"] for s, e in merged]


def has_target_queue_in_text(text: str) -> bool:
    t = (text or "").lower()
    q = re.escape(LIGHT_QUEUE.lower())
    return bool(re.search(rf"(?:підгрупа|подгруппа|група|группа|черга|очередь)\s*{q}(?!\d)", t))


def is_wrong_region_post(text: str) -> bool:
    low = (text or "").lower()
    if any(w in low for w in OTHER_REGIONS):
        return True
    region = any(w in low for w in ("київщин", "київськ", "киевщин", "киевск", "област", "обл."))
    if ("у києві" in low or "в киеве" in low or "м. київ" in low) and not region:
        return True
    return False


def infer_date(text: str, post_dt: datetime, now: datetime) -> tuple[str, bool]:
    t = (text or "").lower()
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    base = post_dt.replace(hour=0, minute=0, second=0, microsecond=0)

    def result(dt: datetime) -> tuple[str, bool]:
        s = dt.strftime("%Y-%m-%d")
        return s, s == tomorrow

    if re.search(r"\b(на завтра|завтра)\b", t):
        return result(base + timedelta(days=1))
    if re.search(r"\b(сьогодні|сегодня|на сьогодні|на сегодня)\b", t):
        return base.strftime("%Y-%m-%d"), False

    for pattern, order in ((r"\b(20\d{2})-(\d{2})-(\d{2})\b", (0, 1, 2)), (r"\b(\d{1,2})\.(\d{1,2})\.(20\d{2})\b", (2, 1, 0))):
        m = re.search(pattern, t)
        if m:
            g = m.groups()
            try:
                return result(datetime(int(g[order[0]]), int(g[order[1]]), int(g[order[2]]), tzinfo=TZ))
            except ValueError:
                pass

    for name, month in MONTHS.items():
        m = re.search(rf"\b(\d{{1,2}})\s+{re.escape(name)}\b", t)
        if m:
            for year in (base.year, base.year + 1):
                try:
                    dt = datetime(year, month, int(m[1]), tzinfo=TZ)
                except ValueError:
                    continue
                if dt >= base - timedelta(days=1):
                    return result(dt)

    for name, idx in WEEKDAYS.items():
        if re.search(rf"\b{re.escape(name)}\b", t):
            return result(base + timedelta(days=(idx - base.weekday()) % 7))

    return base.strftime("%Y-%m-%d"), False


def parse_queue_post(text: str, post_dt: datetime, now: datetime) -> dict | None:
    t = text or ""
    low = t.lower()
    if any(w in low for w in AD_WORDS) or is_wrong_region_post(t):
        return {"kind": "ignore", "has_queue": False}

    date, explicit = infer_date(t, post_dt, now)
    group = r"(?:підгрупа|подгруппа|група|группа|черга|очередь)"
    block = re.search(
        rf"{group}\s*{re.escape(LIGHT_QUEUE)}\b(.*?)(?={group}\s*\d+\.\d+|підписатись|подписаться|$)",
        t, flags=re.I | re.S,
    )
    if block:
        pairs = re.findall(r"(?:з|с|від|от)?\s*(\d{1,2}:\d{2})\s*(?:до|-)\s*(\d{1,2}:\d{2})", block[1], flags=re.I)
        return {
            "kind": "schedule",
            "has_queue": True,
            "date": date,
            "explicit_tomorrow": explicit,
            "is_update": bool(re.search(r"\b(змінили|змінився|оновлен|изменил|обновлен)\b", low)),
            "intervals": merge_intervals(pairs),
            "note": "",
        }

    first_line = next((ln.strip() for ln in t.splitlines() if ln.strip()), "")
    if re.search(r"\b(екстрені|экстренные|аварійні|аварийные|гав|сгав)\b", low) and re.search(r"\b(відключен|отключен|застосован|введен)\b", low):
        return {
            "kind": "emergency", "has_queue": True, "date": date, "explicit_tomorrow": explicit,
            "is_update": True, "intervals": [], "note": (first_line or "Екстрені відключення на Київщині")[:220],
        }

    if re.search(r"\b(скасовано|отменены|повертаємось|возвращаемся|графіки діють|графики действуют)\b", low) and \
            re.search(r"\b(екстрені|экстренные|аварійні|аварийные|графік|график)\b", low):
        return {
            "kind": "emergency_off", "has_queue": True, "date": date, "explicit_tomorrow": explicit,
            "is_update": True, "intervals": [], "note": (first_line or "Повернення до стабілізаційних графіків")[:220],
        }
    return None


async def ai_parse_light(text: str, img: bytes | None, post_dt: datetime, now: datetime) -> dict:
    if is_wrong_region_post(text):
        return {"kind": "ignore", "has_queue": False}

    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    prompt = (
        f"Текущее время (Europe/Kyiv): {stamp(now)}. Сегодня: {today}, завтра: {tomorrow}.\n"
        f"Время публикации поста: {stamp(post_dt)}.\n"
        f"Нужна ТОЛЬКО Киевская область и ТОЛЬКО очередь/подгруппа {LIGHT_QUEUE}.\n"
        f"Если в тексте и на картинке НЕТ очереди/подгруппы {LIGHT_QUEUE} - ставь has_queue=false и kind='ignore'.\n"
        f"Текст поста из канала @{LIGHT_CHANNEL}:\n«{text or '(только картинка)'}»\n\n"
        f"Определи ДАТУ графика по тексту, картинке и времени публикации. Если пост опубликован вчера и в нем «на завтра» - это график на СЕГОДНЯ ({today}). "
        f"Ставь date='{tomorrow}' и explicit_tomorrow=true только если график действительно на {tomorrow}.\n"
        f"Извлеки ВСЕ интервалы ОТКЛЮЧЕНИЯ света для {LIGHT_QUEUE}.\n"
        'Верни ТОЛЬКО валидный JSON: {"kind": "ignore|schedule|emergency|emergency_off", "has_queue": true/false, "date": "YYYY-MM-DD", '
        '"explicit_tomorrow": true/false, "is_update": true/false, "intervals": [["02:30","06:00"]], "note": "суть в одну строку"}'
    )
    try:
        raw = await engine.run(
            prompt, system="Ты - строгий парсер графиков отключений ДТЭК Киевской области. Не придумывай чужие очереди. Отвечай строго JSON.",
            temperature=0.05, parts=[engine.part(img, "image/jpeg")] if img else (), as_json=True,
        )
    except Exception as e:
        log.warning("ai_parse_light: %s", e)
        return {"kind": "ignore", "has_queue": False}

    parsed = json_obj(raw)
    kind = str(parsed.get("kind") or "ignore").strip()
    if kind not in ("schedule", "emergency", "emergency_off"):
        kind = "ignore"

    has_queue = bool(parsed.get("has_queue")) or has_target_queue_in_text(text)
    if kind == "schedule" and not has_queue:
        return {"kind": "ignore", "has_queue": False}

    inferred, inferred_tomorrow = infer_date(text, post_dt, now)
    raw_date = str(parsed.get("date") or "").strip()
    posted_today = post_dt.strftime("%Y-%m-%d") == today

    if text.strip():
        date, explicit = inferred, inferred_tomorrow and posted_today
    elif raw_date in (today, tomorrow):
        date = raw_date
        explicit = raw_date == tomorrow and posted_today and bool(parsed.get("explicit_tomorrow"))
    else:
        date, explicit = inferred, False
    if date == tomorrow and not explicit:
        date = today

    return {
        "kind": kind,
        "has_queue": has_queue,
        "date": date,
        "explicit_tomorrow": explicit,
        "is_update": bool(parsed.get("is_update")),
        "intervals": merge_intervals(parsed.get("intervals")),
        "note": str(parsed.get("note") or "").strip()[:240],
    }


def extract_posts(page: str) -> list[dict]:
    posts = []
    for chunk in re.split(r'(?=<div class="tgme_widget_message_wrap\b)', page):
        m = re.search(r'data-post="([^"]+)"', chunk)
        if not m:
            continue
        post_dt = datetime.now(TZ)
        mt = re.search(r'<time[^>]+datetime="([^"]+)"', chunk)
        if mt:
            with suppress(ValueError):
                post_dt = datetime.fromisoformat(mt[1].strip().replace("Z", "+00:00")).astimezone(TZ)

        mx = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', chunk, flags=re.S)
        raw = re.sub(r"<br\s*/?>", "\n", mx[1] if mx else "", flags=re.I)
        text = html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()

        images: list[str] = []
        for mb in re.finditer(r'tgme_widget_message_photo_wrap[^>]*style="[^"]*background-image:url\(\'([^\']+)\'\)', chunk):
            url = html.unescape(mb[1]).strip()
            if url and url not in images:
                images.append(url)

        if text or images:
            posts.append({"id": m[1].strip(), "text": text, "images": images, "dt": post_dt})
    return posts[-10:]


async def fetch_posts() -> list[dict]:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept-Language": "uk-UA,uk;q=0.9,ru;q=0.8",
    }
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20), headers=headers) as s:
        async with s.get(f"https://t.me/s/{LIGHT_CHANNEL}", proxy=PROXY) as resp:
            if resp.status != 200:
                log.warning("канал @%s ответил %s", LIGHT_CHANNEL, resp.status)
                return []
            return extract_posts(await resp.text())


async def download_image(url: str) -> bytes | None:
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20), headers={"User-Agent": "Mozilla/5.0"}) as s:
            async with s.get(url, proxy=PROXY) as resp:
                if resp.status == 200:
                    data = await resp.read()
                    if data and len(data) < 8 * 1024 * 1024:
                        return data
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        log.warning("картинка графика не скачалась: %s", e)
    return None


def post_relevant(text: str, has_images: bool) -> bool:
    t = (text or "").lower()
    if any(w in t for w in AD_WORDS) or is_wrong_region_post(t):
        return False
    words = (
        "графік", "график", "відключен", "отключен", "світл", "свет",
        "черг", "очеред", "підгруп", "подгруп", "екстрені", "экстренные",
        "аварійні", "аварийные", "дтек", "дтэк", LIGHT_QUEUE.lower(),
    )
    return has_images or any(w in t for w in words)


async def parse_post(post: dict, now: datetime) -> dict | None:
    text, images, dt = post["text"], post["images"], post["dt"]
    parsed = parse_queue_post(text, dt, now)
    if parsed and parsed.get("kind") == "ignore" and not parsed.get("has_queue"):
        return parsed
    if images and (parsed is None or (parsed.get("kind") == "schedule" and not parsed.get("intervals"))):
        ai = await ai_parse_light(text, await download_image(images[0]), dt, now)
        if ai["kind"] != "ignore":
            parsed = ai
    elif parsed is None:
        parsed = await ai_parse_light(text, None, dt, now)
    return parsed


def sanitize_schedules(light: dict, now: datetime) -> bool:
    schedules = light.get("schedules")
    if not isinstance(schedules, dict):
        light["schedules"] = {}
        return True
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    changed = False
    for key in list(schedules):
        entry = schedules[key]
        drop = key < today or key > tomorrow or not isinstance(entry, dict)
        if not drop and key == tomorrow:
            drop = str(entry.get("source_post_date") or "") != today or not entry.get("explicit_tomorrow")
        if drop:
            del schedules[key]
            changed = True
    return changed


def make_fingerprint(kind: str, day: str, intervals: list[list[str]], note: str) -> str:
    payload = json.dumps({"q": LIGHT_QUEUE, "k": kind, "d": day, "i": intervals, "n": note.strip()}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def apply_post(light: dict, parsed: dict, post_dt: datetime, now: datetime, seed: bool) -> list[Announce]:
    sanitize_schedules(light, now)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    post_day = post_dt.strftime("%Y-%m-%d")
    kind = parsed.get("kind", "ignore")
    if kind == "ignore":
        return []
    if kind == "schedule" and not parsed.get("has_queue"):
        return []

    day = str(parsed.get("date") or today).strip()
    explicit = bool(parsed.get("explicit_tomorrow")) and post_day == today
    loud = not seed or (now - post_dt).total_seconds() <= 6 * 3600

    if day < today or day > tomorrow or (day == tomorrow and not explicit):
        return []

    fingerprints: list[str] = light.setdefault("sent_fingerprints", [])
    out: list[Announce] = []

    if kind == "emergency":
        was = bool(light.get("emergency"))
        note = parsed.get("note") or "Екстрені відключення на Київщині"
        fp = make_fingerprint("emerg", day, [], note)
        light.update(emergency=True, emergency_note=note, emergency_updated_at=now.strftime("%Y-%m-%d %H:%M"))
        if not was and loud and fp not in fingerprints:
            fingerprints.append(fp)
            out.append(Announce("emerg", day, (), note, False, fp))

    elif kind == "emergency_off":
        was = bool(light.get("emergency"))
        note = parsed.get("note") or "Повернення до стабілізаційних графіків"
        fp = make_fingerprint("emerg_off", day, [], note)
        light.update(emergency=False, emergency_note="")
        if was and loud and fp not in fingerprints:
            fingerprints.append(fp)
            out.append(Announce("emerg_off", day, (), note, False, fp))

    elif kind == "schedule":
        new = merge_intervals(parsed.get("intervals"))
        old_entry = light["schedules"].get(day)
        old = old_entry.get("intervals") if isinstance(old_entry, dict) else None
        fp = make_fingerprint("sched", day, new, "")
        if old != new:
            light["schedules"][day] = {
                "intervals": new,
                "updated_at": now.strftime("%Y-%m-%d %H:%M"),
                "source_post_date": post_day,
                "explicit_tomorrow": explicit,
            }
            light["sent_alerts"] = [k for k in light.get("sent_alerts", []) if f":{day}:" not in k]
            if light.get("emergency") and day >= today:
                light.update(emergency=False, emergency_note="")
            if loud and fp not in fingerprints:
                fingerprints.append(fp)
                out.append(Announce("schedule", day, tuple(map(tuple, new)), "", old is not None or bool(parsed.get("is_update")), fp))

    if len(fingerprints) > 200:
        light["sent_fingerprints"] = fingerprints[-120:]
    return out


def day_word(day: str, now: datetime, lang: str) -> str:
    if day == now.strftime("%Y-%m-%d"):
        return L(lang, "сегодня", "сьогодні")
    if day == (now + timedelta(days=1)).strftime("%Y-%m-%d"):
        return L(lang, "завтра", "завтра")
    return day


def render_announce(a: Announce, now: datetime, lang: str) -> str:
    foot = f"<i>{L(lang, 'Киевская обл.', 'Київська обл.')} · {L(lang, 'очередь', 'черга')} {LIGHT_QUEUE}</i>"
    if a.kind == "emerg":
        return f"🚨 <b>{L(lang, 'Экстренные отключения', 'Екстрені відключення')}</b>\n{foot}\n\n{esc(a.note)}"
    if a.kind == "emerg_off":
        return f"✅ <b>{L(lang, 'Экстренные отключения отменены', 'Екстрені відключення скасовано')}</b>\n{foot}\n\n{esc(a.note)}"
    when = f"{day_word(a.day, now, lang)} · {pretty_date(a.day)}"
    title = (
        L(lang, f"График на {when} изменился", f"Графік на {when} змінився")
        if a.update else L(lang, f"График на {when}", f"Графік на {when}")
    )
    icon = "⚠️" if a.update else "💡"
    return f"{icon} <b>{title}</b>\n{foot}\n\n{intervals_text(a.intervals, lang)}"


def intervals_text(intervals, lang: str) -> str:
    if not intervals:
        return L(lang, "🟢 Отключений нет", "🟢 Відключень немає")
    return "\n".join(f"🔴 <code>{s} - {e}</code>" for s, e in intervals)


async def broadcast_light(found: list[Announce]) -> None:
    now = datetime.now(TZ)
    async with store.read() as d:
        targets = [(cid, chat_lang(d, cid)) for cid in group_ids(d)]
    for cid, lang in targets:
        for text in dict.fromkeys(render_announce(a, now, lang) for a in found):
            await send(cid, text)


async def sync_light(notify: bool = True) -> list[Announce]:
    async with light_lock:
        try:
            posts = await fetch_posts()
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.warning("не получилось прочитать @%s: %s", LIGHT_CHANNEL, e)
            return []
        if not posts:
            return []

        now = datetime.now(TZ)
        async with store.read() as d:
            seen = dict(d["light"]["seen_posts"])
            seed = not seen and not d["light"]["schedules"]

        todo = []
        for p in posts:
            digest = hashlib.sha256(f"{p['text']}|{'|'.join(p['images'])}".encode("utf-8", "ignore")).hexdigest()[:20]
            if seen.get(p["id"]) != digest:
                todo.append((p, digest))

        found: list[Announce] = []
        for p, digest in todo:
            parsed = await parse_post(p, now) if post_relevant(p["text"], bool(p["images"])) else None
            async with store.edit() as d:
                light = d["light"]
                light["seen_posts"][p["id"]] = digest
                if len(light["seen_posts"]) > 80:
                    for key in list(light["seen_posts"])[:-60]:
                        del light["seen_posts"][key]
                if parsed:
                    found += apply_post(light, parsed, p["dt"], now, seed)

        if notify and found:
            await broadcast_light(found)
        return found


def human_minutes(mins: int, lang: str) -> str:
    h, m = divmod(max(0, int(mins)), 60)
    hh, mm = L(lang, "ч", "год"), L(lang, "мин", "хв")
    if h and m:
        return f"{h} {hh} {m} {mm}"
    return f"{h} {hh}" if h else f"{m} {mm}"


def light_card(light: dict, now: datetime, lang: str) -> str:
    head = f"💡 <b>{L(lang, 'Свет', 'Світло')}</b> · {L(lang, 'очередь', 'черга')} {LIGHT_QUEUE}"
    if light.get("emergency"):
        return f"🚨 <b>{L(lang, 'Экстренные отключения', 'Екстрені відключення')}</b> · {L(lang, 'очередь', 'черга')} {LIGHT_QUEUE}\n\n{esc(light.get('emergency_note'))}"

    schedules = light.get("schedules") or {}
    today_s = now.strftime("%Y-%m-%d")
    tomorrow_s = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    today, tomorrow = schedules.get(today_s), schedules.get(tomorrow_s)
    if not today and not tomorrow:
        return head + "\n\n" + L(
            lang,
            f"График для очереди {LIGHT_QUEUE} из @{LIGHT_CHANNEL} еще не загружен. Нажми «Обновить».",
            f"Графік для черги {LIGHT_QUEUE} із @{LIGHT_CHANNEL} ще не завантажено. Натисни «Оновити».",
        )

    lines = [head, ""]
    if today:
        spans = today.get("intervals") or []
        nxt = (tomorrow.get("intervals") or []) if tomorrow else []
        now_min = now.hour * 60 + now.minute
        status = None
        for s, e in spans:
            if to_min(s) <= now_min < to_min(e):
                end, left = e, to_min(e) - now_min
                if to_min(e) == 1440 and nxt and nxt[0][0] == "00:00":
                    end, left = nxt[0][1], 1440 - now_min + to_min(nxt[0][1])
                status = (
                    f"🔴 <b>{L(lang, 'Света нет', 'Світла немає')}</b>\n"
                    f"{L(lang, 'Включат в', 'Увімкнуть о')} <code>{end}</code> · {L(lang, 'через', 'через')} {human_minutes(left, lang)}"
                )
                break
        if status is None:
            upcoming = next(((s, e) for s, e in spans if to_min(s) > now_min), None)
            if upcoming:
                s, e = upcoming
                status = (
                    f"🟢 <b>{L(lang, 'Свет есть', 'Світло є')}</b>\n"
                    f"{L(lang, 'Отключат в', 'Вимкнуть о')} <code>{s}</code> · {L(lang, 'через', 'через')} {human_minutes(to_min(s) - now_min, lang)}"
                )
            else:
                status = f"🟢 <b>{L(lang, 'Свет есть', 'Світло є')}</b>\n{L(lang, 'До конца суток отключений нет', 'До кінця доби відключень немає')}"
        lines += [status, "", f"<b>{L(lang, 'Сегодня', 'Сьогодні')}</b> · {pretty_date(today_s)}", intervals_text(spans, lang)]
    if tomorrow:
        if today:
            lines.append("")
        lines += [f"<b>{L(lang, 'Завтра', 'Завтра')}</b> · {pretty_date(tomorrow_s)}", intervals_text(tomorrow.get("intervals") or [], lang)]
    return "\n".join(lines)


def due_alerts(light: dict, now: datetime) -> tuple[list[tuple[str, str, str]], bool]:
    if light.get("emergency"):
        return [], False
    schedules = light.get("schedules") or {}
    sent: list = light.setdefault("sent_alerts", [])
    now_ts = now.timestamp()

    spans = []
    for day in (now.strftime("%Y-%m-%d"), (now + timedelta(days=1)).strftime("%Y-%m-%d")):
        entry = schedules.get(day)
        if not isinstance(entry, dict):
            continue
        base = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=TZ)
        for s, e in entry.get("intervals") or []:
            spans.append([
                (base + timedelta(minutes=to_min(s))).timestamp(),
                (base + timedelta(minutes=to_min(e))).timestamp(),
                day, s, day, e,
            ])
    spans.sort()

    merged: list[list] = []
    for sp in spans:
        if merged and sp[0] <= merged[-1][1]:
            if sp[1] > merged[-1][1]:
                merged[-1][1], merged[-1][4], merged[-1][5] = sp[1], sp[4], sp[5]
        else:
            merged.append(sp)

    events = []
    for start, end, sd, s, ed, e in merged:
        events.append((f"off30:{sd}:{s}", start - 1800, ("off30", s, e)))
        events.append((f"on30:{ed}:{e}", end - 1800, ("on30", s, e)))
        events.append((f"on0:{ed}:{e}", end, ("on0", s, e)))

    out, changed = [], False
    for key, trigger, payload in events:
        if key in sent:
            continue
        diff = now_ts - trigger
        if 0 <= diff <= 600:
            out.append(payload)
        if diff >= 0:
            sent.append(key)
            changed = True
    if len(sent) > 120:
        light["sent_alerts"] = sent[-80:]
        changed = True
    return out, changed


def render_alert(kind: str, s: str, e: str, lang: str) -> str:
    foot = f"<i>{L(lang, 'очередь', 'черга')} {LIGHT_QUEUE}</i>"
    if kind == "off30":
        return f"⚠️ <b>{L(lang, 'Через 30 минут отключат свет', 'Через 30 хвилин вимкнуть світло')}</b>\n🔴 <code>{s} - {e}</code> · {foot}"
    if kind == "on30":
        return f"⏳ <b>{L(lang, 'Через 30 минут должны включить', 'Через 30 хвилин мають увімкнути')}</b>\n🟢 {L(lang, 'по графику в', 'за графіком о')} <code>{e}</code> · {foot}"
    return f"⚡ <b>{L(lang, 'По графику свет уже должен быть', 'За графіком світло вже має бути')}</b>\n{foot}"


dp = Dispatcher()


def btn(text: str, data: str | None = None, *, url: str | None = None, style: str | None = None) -> InlineKeyboardButton:
    kw: dict = {"text": text}
    if data:
        kw["callback_data"] = data
    if url:
        kw["url"] = url
    if style:
        kw["style"] = style
    return InlineKeyboardButton(**kw)


def kb(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def is_group(chat: Chat) -> bool:
    return chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)


def back_row(lang: str, to: str = "home") -> list[InlineKeyboardButton]:
    label = "🏠 Меню" if to == "home" else L(lang, "↩️ Назад", "↩️ Назад")
    return [btn(label, f"m:{to}", style="primary")]


def number_rows(kind: str, items: list[dict], size: int = 5) -> list[list[InlineKeyboardButton]]:
    buttons = [btn(f"🗑 {i}", f"x:{kind}:{i}:{item_tag(it)}", style="danger") for i, it in enumerate(items, 1)]
    return [buttons[i:i + size] for i in range(0, len(buttons), size)]


def item_tag(item: dict) -> str:
    return hashlib.md5(str(item.get("text") or item.get("title") or "").encode()).hexdigest()[:4]


LINE = "━━━━━━━━━━"
ICONS = {
    "Алгебра": "📐", "Геометрія": "📏", "Укр. м.": "✏️", "Укр. літ.": "📖", "Зар. літ.": "📚",
    "Англ.": "🇬🇧", "Нім. м.": "🇩🇪", "Фізика": "⚛️", "Хімія": "🧪", "Біол.": "🧬", "Геогр.": "🌍",
    "Інф.": "💻", "Фіз-ра": "⚽", "Техн.": "🛠", "ЗдБД": "⛑", "Фінансова грамотність": "💰",
    "Ік_ Іст.+Гр. осв.": "🏛", "Мист.": "🎨",
}


def head(icon: str, title: str, sub: str = "") -> str:
    return f"{icon}  <b>{title.upper()}</b>\n{LINE}" + (f"\n<i>{sub}</i>" if sub else "")


def quote(lines: list[str]) -> str:
    body = "\n".join(lines)
    return f"<blockquote expandable>{body}</blockquote>" if len(lines) > 10 else f"<blockquote>{body}</blockquote>"


def short(value, limit: int = 180) -> str:
    text = str(value or "")
    return esc(text if len(text) <= limit else text[:limit] + "…")


def next_lesson_line(now: datetime, lang: str) -> str:
    mins = now.hour * 60 + now.minute
    for num, slot, subj, _ in SCHEDULE.get(DAYS[now.weekday()], []):
        start, end = slot_minutes(slot)
        if mins < end:
            word = L(lang, "Сейчас", "Зараз") if mins >= start else L(lang, "Дальше", "Далі")
            return f"{ICONS.get(subj, '📘')} {word}: <b>{esc(subj)}</b> · {slot}"
    return "🌙 " + L(lang, "Уроков на сегодня больше нет", "Уроків на сьогодні більше немає")


def page_home(d, cid, now, lang, group, arg):
    b = chat_bucket(d, cid, now)
    hour = now.hour
    hello = (
        L(lang, "Доброе утро", "Доброго ранку") if 5 <= hour < 12 else
        L(lang, "Добрый день", "Добрий день") if 12 <= hour < 18 else
        L(lang, "Добрый вечер", "Добрий вечір")
    )
    header = "\n".join([
        head("✨", L(lang, "Меню", "Меню"), f"{hello}! {DAY_FULL.get(DAYS[now.weekday()], ('Выходной', 'Вихідний'))[lang == 'uk']}, {now:%d.%m}"),
        quote([next_lesson_line(now, lang)]),
        quote([
            f"📚 {L(lang, 'Домашка', 'Домашка')} ┈ <b>{len(b['hw'])}</b>",
            f"📍 {L(lang, 'Встречи', 'Зустрічі')} ┈ <b>{len(b['meetings'])}</b>",
            f"📓 {L(lang, 'Дневник', 'Щоденник')} ┈ <b>{len(b['diary'])}</b>",
        ]),
        L(lang, "✍️ Чтобы записать задание: <code>дз алгебра ст. 5</code>", "✍️ Щоб записати завдання: <code>дз алгебра ст. 5</code>"),
    ])
    rows = [
        [btn(L(lang, "📚  Домашка", "📚  Домашка"), "m:hw", style="primary"), btn(L(lang, "📝 Контрольные", "📝 Контрольні"), "m:tests", style="danger")],
        [btn(L(lang, "🗓 Расписание", "🗓 Розклад"), "m:sched", style="success"), btn(L(lang, "💡 Свет", "💡 Світло"), "m:light", style="success")],
        [btn(L(lang, "📍 Встречи", "📍 Зустрічі"), "m:meets", style="primary"), btn(L(lang, "📓 Дневник", "📓 Щоденник"), "m:diary", style="primary")],
        [btn(L(lang, "💬 Спросить", "💬 Запитати"), "a:ai"), btn(L(lang, "❔ Помощь", "❔ Допомога"), "m:help")],
    ]
    marks = (
        InlineKeyboardButton(text="🎓 Мои оценки", url=nz_link("nz_marks"), style="primary")
        if group else btn("🎓 Мои оценки", "nz:marks", style="primary")
    )
    rows.insert(1, [btn(L(lang, "📘 ДЗ из NZ", "📘 ДЗ з NZ"), "nz:hw", style="success"), marks])
    if group:
        rows.append([btn(L(lang, "📣  Позвать всех", "📣  Покликати всіх"), "a:tag", style="danger")])
    return header, rows


def delete_row(lang: str, page: str) -> list[InlineKeyboardButton]:
    return [btn(L(lang, "🗑 Удалить", "🗑 Видалити"), f"m:{page}:del", style="danger")]


def empty_page(lang: str, title: str, hint: str):
    return f"{title}\n\n{quote([hint])}", [back_row(lang)]


def page_hw(d, cid, now, lang, group, arg):
    items = chat_bucket(d, cid, now)["hw"][:25]
    title = head("📚", L(lang, "Домашка", "Домашка"), f"{L(lang, 'Заданий', 'Завдань')}: {len(items)}" if items else "")
    if not items:
        return empty_page(lang, title, L(lang, "🎉 Всё чисто! Добавить: <code>дз алгебра ст. 5</code>", "🎉 Все чисто! Додати: <code>дз алгебра ст. 5</code>"))
    groups: dict[str, list[str]] = {}
    for i, it in sorted(enumerate(items, 1), key=lambda p: str(p[1].get("deadline") or "9")):
        icon = ICONS.get(canonical_subject(it.get("text", "")) or "", "📘")
        groups.setdefault(it.get("deadline") or "", []).append(f"{icon} <b>{i}.</b> {short(it.get('text'), 120)}")
    blocks = [title]
    for deadline, rows in groups.items():
        when = pretty_date(deadline) if deadline else L(lang, "без срока", "без терміну")
        blocks.append(f"\n📅 <b>{esc(when)}</b>\n{quote(rows)}")
    text = "\n".join(blocks)
    if arg == "del":
        return text, number_rows("hw", items) + [back_row(lang, "hw")]
    return text, [delete_row(lang, "hw"), back_row(lang)]


def page_meets(d, cid, now, lang, group, arg):
    title = head("📍", L(lang, "Встречи и прогулки", "Зустрічі та прогулянки"))
    items = chat_bucket(d, cid, now)["meetings"]
    if not items:
        return empty_page(lang, title, L(lang, "Пока пусто. Добавить: <code>встреча завтра в 16:00</code>", "Поки порожньо. Додати: <code>зустріч завтра о 16:00</code>"))
    blocks = [title]
    for i, it in enumerate(items[:20], 1):
        place = f" · {short(it['place'], 40)}" if it.get("place") else ""
        blocks.append(quote([f"<b>{i}. {short(it.get('title'), 120)}</b>", f"🕓 {esc(pretty_when(it.get('when_iso', ''), now, lang))}{place}"]))
    text = "\n".join(blocks)
    if arg == "del":
        return text, number_rows("meets", items[:20]) + [back_row(lang, "meets")]
    return text, [delete_row(lang, "meets"), back_row(lang)]


def page_diary(d, cid, now, lang, group, arg):
    title = head("📓", L(lang, "Дневник", "Щоденник"))
    all_items = chat_bucket(d, cid, now)["diary"]
    if not all_items:
        return empty_page(lang, title, L(lang, "Записей нет. Добавить: <code>в дневник ...</code>", "Записів немає. Додати: <code>у щоденник ...</code>"))
    start = max(0, len(all_items) - 10)
    blocks = [title]
    for i, it in enumerate(all_items[start:], start + 1):
        blocks.append(quote([f"<b>{i}.</b> {short(it.get('text'), 250)}", f"<i>{esc(pretty_date(it.get('date', '')))}</i>"]))
    text = "\n".join(blocks)
    if arg == "del":
        buttons = [btn(f"🗑 {i}", f"x:diary:{i}:{item_tag(it)}", style="danger") for i, it in enumerate(all_items[start:], start + 1)]
        return text, [buttons[i:i + 5] for i in range(0, len(buttons), 5)] + [back_row(lang, "diary")]
    return text, [delete_row(lang, "diary"), back_row(lang)]


def page_sched(d, cid, now, lang, group, arg):
    week = arg == "ALL"
    day = arg if arg in WEEK else default_day(now)
    if week:
        table = ["№ " + "".join(f" {n:<4}" for n in WEEK)]
        table.append("─" * len(table[0]))
        for k in range(max(len(SCHEDULE[n]) for n in WEEK)):
            cells = [SHORT.get(SCHEDULE[n][k][2], "") if k < len(SCHEDULE[n]) else "·" for n in WEEK]
            table.append(f"{k + 1} " + "".join(f" {c:<4}" for c in cells))
        lines = [head("🗓", L(lang, "Вся неделя", "Весь тиждень")), "<pre>" + "\n".join(table) + "</pre>"]
    else:
        today = DAYS[now.weekday()] == day
        mins = now.hour * 60 + now.minute
        full = DAY_FULL[day][1 if lang == "uk" else 0]
        lines = [head("🗓", full, L(lang, "сегодня", "сьогодні") if today else "")]
        waiting = today
        for num, slot, subj, teacher in SCHEDULE[day]:
            start, end = slot_minutes(slot)
            mark = ""
            if today and start <= mins < end:
                mark, waiting = f"  🔔 <b>{L(lang, 'идёт', 'триває')}</b>", False
            elif waiting and mins < start:
                mark, waiting = f"  ⏳ <i>{L(lang, 'следующий', 'наступний')}</i>", False
            lines.append(quote([
                f"<b>{num}.</b> {ICONS.get(subj, '📘')} <b>{esc(subj)}</b>{mark}",
                f"<code>{slot}</code> · <i>{esc(teacher)}</i>",
            ]))
    tabs = [
        btn(n, f"m:sched:{n}", style="success" if (not week and n == day) else "primary")
        for n in WEEK
    ]
    row2 = [btn(L(lang, "Неделя", "Тиждень"), "m:sched:ALL", style="success" if week else "primary")]
    return "\n".join(lines), [tabs, row2 + back_row(lang)]


def page_light(d, cid, now, lang, group, arg):
    return light_card(d["light"], now, lang), [[btn(L(lang, "🔄 Обновить", "🔄 Оновити"), "m:light:r", style="primary")] + back_row(lang)]


def page_help(d, cid, now, lang, group, arg):
    text = (
        f"❓ <b>{L(lang, 'Команды', 'Команди')}</b>\n"
        f"━━━━━━━━━━━━━━\n\n"
        f"/меню - {L(lang, 'главное меню', 'головне меню')}\n"
        f"/свет (/світло) - {L(lang, 'свет · очередь', 'світло · черга')} {LIGHT_QUEUE}\n"
        f"/дз - {L(lang, 'домашнее задание', 'домашнє завдання')}\n"
        f"/расписание (/розклад) - {L(lang, 'расписание', 'розклад')}\n"
        f"/встречи (/зустрічі) - {L(lang, 'встречи', 'зустрічі')}\n"
        f"/дневник (/щоденник) - {L(lang, 'дневник', 'щоденник')}\n"
        f"/ии (/ші) <i>{L(lang, 'вопрос', 'питання')}</i> - {L(lang, 'ответ в чат', 'відповідь у чат')}\n"
        f"/забудь - {L(lang, 'удалить последнее', 'видалити останнє')}\n"
        f"/очистить (/очистити) - {L(lang, 'очистить данные чата', 'очистити дані чату')}\n\n"
        f"<b>{L(lang, 'Быстро словами', 'Швидко словами')}:</b>\n"
        f"• <i>дз алгебра ст. 5</i>\n"
        f"• <i>кр алгебра пятница</i>\n"
        f"• <i>встреча завтра в 16:00</i>\n"
        f"• <i>в дневник ...</i>\n"
        f"• <i>тег</i>"
    )
    return text, [back_row(lang)]


def page_tests(d, cid, now, lang, group, arg):
    items = chat_bucket(d, cid, now)["tests"][:20]
    title = head("📝", L(lang, "Контрольные", "Контрольні"))
    if not items:
        return empty_page(lang, title, L(lang, "Пока нет 🎉 Добавить: <code>кр алгебра пятница</code>", "Поки немає 🎉 Додати: <code>кр алгебра п’ятниця</code>"))
    blocks = [title]
    for i, it in sorted(enumerate(items, 1), key=lambda p: p[1]["date"]):
        left = (datetime.strptime(it["date"], "%Y-%m-%d").date() - now.date()).days
        when = {0: L(lang, "сегодня", "сьогодні"), 1: "завтра"}.get(left, L(lang, f"дней: {left}", f"днів: {left}"))
        icon = ICONS.get(canonical_subject(it["text"]) or "", "📘")
        blocks.append(quote([f"{icon} <b>{i}. {short(it['text'], 120)}</b>", f"📅 {pretty_date(it['date'])} · ⏳ {when}"]))
    text = "\n".join(blocks)
    if arg == "del":
        return text, number_rows("tests", items) + [back_row(lang, "tests")]
    return text, [delete_row(lang, "tests"), back_row(lang)]


PAGES = {
    "home": page_home, "hw": page_hw, "meets": page_meets, "diary": page_diary,
    "sched": page_sched, "tests": page_tests, "light": page_light, "help": page_help,
}
GROUP_ONLY: set[str] = set()


async def build_page(page: str, chat: Chat, lang: str, arg: str = ""):
    group = is_group(chat)
    if page == "light" and arg == "r":
        await sync_light(notify=False)
    elif page == "light":
        async with store.read() as d:
            empty = not d["light"]["schedules"] and not d["light"]["emergency"]
        if empty:
            await sync_light(notify=False)
    now = datetime.now(TZ)
    if page in GROUP_ONLY and not group:
        return L(lang, "Этот раздел работает в группе", "Цей розділ працює в групі"), kb([back_row(lang)])
    async with store.read() as d:
        text, rows = PAGES[page](d, chat.id, now, lang, group, arg)
    return text, kb(rows)


FONT_DATA = (
    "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"
    "AbAHkgKyAAMAABMhESFuByT43AKy/v4AAAEAgQNYAjkF1QAFAAATIREDIxPlAVTj1WQF1f7j/qABYAAEAEUAAAk8BdUABwAdACUAKQAAACIGFBYyNjQBIQER"
    "NDYhFSIGFREhAREUBiE1MjY1ACAWEAYgJhARIRUhCDVyPj5yPvhJAa4CH7gBLFcg/lL94bj+1FcgBqwBKqqq/taqAn79ggOWb85xcc4CrvwAAqrIjt0+O/uB"
    "BAD9VsiO3T47AtfD/qzExAFU/V7IAAAC/MUFAP87BfYAAwAHAAABMxUjJTMVI/zF6+sBi+vrBfb29vYAAAH9bQTu/04F9gADAAABIQEj/jMBG/7jxAX2/vgA"
    "AAH8sgTu/pMF9gADAAABEyMB/c3GxP7jBfb++AEIAAH8sATu/1AF9gANAAABMx4BMzI2NzMOASMiJvywjxVgTExgFY8QrJSUrAX2PTw8PYGHhwABAAAA0QNO"
    "ACsAeAAMAAEAAAAAAAAAAAAAAAAACAAEAAAAAAAAABkALQBpALoBBwFWAWQBgQGeAcQB3QHuAfwCCgIYAkgCYQKNAsoC6QMaA1kDbQO3A/UECgQiBDcESgRe"
    "BJYFDAUqBWEFjwW8BdYF7QYhBjsGSQZiBn4GjwauBscG9wccB1EHgwfDB9cH+ggPCDEIUghqCIIIlQikCLcIzQjaCOoJJQlWCYMJtAnnCggKSQpyCocKpArA"
    "Cs4LCAswC14LjwvAC+AMHgxBDGsMgAyfDL4M3gz2DSgNNg1oDZgNqg25DccN0w3fDe0OBw4TDh8OWA5kDpEOmQ6hDqkOsQ7mDxcPRQ9RD10PaQ+CD4oPtw+/"
    "D88P9w//ECwQahCDEI8QrRDJENEQ2RDhEPUQ/REFEQ0RMBFvEXcRkBGtEccR5xIPEhsSRRJwEqwS1xLfEygTXBNrE5ITmhPHE/gUERQdFDsUWRR2FJAUmBSs"
    "FLQUvBTPFNcVJRUtFUcVYxV9FZwVwBXMFfUWIBZZFoMWjxabFs0W2RcGFw4XFhceFyYXWheHF7MXvxfLF9cX8RgEGBYYJBgyGEMYixieGK0YvBjWAAEAAAAC"
    "XrgOoQL8Xw889QAfCAAAAAAA4PrROQAAAADg+tE593L8rg/NCWcAAQAIAAIAAAAAAAAEzQBmAskAAAOmAR8EKwDDBrQAiwWRAKAIBABCBvoAewJzAMMDqACw"
    "A6gApAQvACkGtADZAwoAbQNSAG8DCgDRAuwAAAWRAGIFkQDnBZEAogWRAIkFkQBcBZEAngWRAH8FkQCJBZEAfQWRAGoDMwDlAzMAgQa0ANkGtADZBrQA2QSk"
    "AI0IAACHBjEACgYZALwF3wBmBqQAvAV3ALwFdwC8BpEAZgayALwC+gC8Avr/jQYzALwFGQC8B/YAvAayALwGzQBmBd0AvAbNAGYGKQC8BcMAkwV1AAoGfwC8"
    "BjEACgjTAD0GKwAnBcv/7AXNAFwDqACwAuwAAAOoAIsGtADPBAAAAAQAAF4FZgBYBboArAS+AFgFugBcBW0AWAN7ACcFugBcBbIArAK+AKwCvv+8BVIArAK+"
    "AKwIVgCqBbIArAV/AFgFugCsBboAXAPyAKwEwwBqA9MAGwWyAKAFNwAfB2QASAUpAB8FNwAZBKgAXAWyAQAC7AEEBbIBAAa0ANkEAADFBAABbQMKANEC+gBB"
    "Ar4AIwK+AKwEAACwBXcAvAV3ALwHBwAKBRkAvAXfAGYFwwCTAvoAvAL6AEEC+v+NCTwAXgkKALwHBwAKBooAvAayALwGKwA7BrIAvAYxAAoGGQC8BhkAvAUZ"
    "ALwHIAB7BXcAvAnLAB4FrwCHBrIAvAayALwGigC8BqUAXgf2ALwGsgC8Bs0AZgayALwF3QC8Bd8AZgV1AAoGKwA7B+8AZgYrACcHbAC8BncApQniALwKmwC8"
    "B4QAZAhKALwGGQC8Bd8AgwlkALwGKQCDBWYAWAWWAFgFEACsBC4ArAZ2AHMFbQBYB/YAHgSmAGQFmwCsBZsArAVuAKwF3ABxBooArAWHAKwFfwBYBYcArAW6"
    "AKwEvgBYBKMACAU3ABkH8ABxBSkAHwXuAKwFfgCECH8ArAjYAKwGAwAoBzwArAUPAKwEvgCJB8cArAUjAD8FbQBYBW0AWAW2ACgELgCsBL4AWATDAGoCvgCs"
    "Ar4AIwK+/7wH7gBaB6YArAXgACgFbgCsBZsArAU3ABkFhwCsBRkAvAQuAKwEAABuCAAAbgMKAIEJoABFAAD8xf1t/LL8sAAAAAEAAAdt/h0AABAh93L5Mg/N"
    "AAEAAAAAAAAAAAAAAAAAAADOAAEElQK8AAUAAAUzBZkAAAEeBTMFmQAAA9cAZgISAAACCwgDAwYEAgIEgAACAwAAAAgAAAAAAAAAAFBmRWQAIAAgIRYGFP4U"
    "AZoHbQHjAAAABAAAAAAAAAAAAAIAAAADAAAAFAADAAEAAAAUAAQAUAAAABAAEAADAAAAfgC3BF8EkSAUIBkhFv//AAAAIAC3BAAEkCATIBkhFv///+H/q/xn"
    "/DfgtuCy37YAAQAAAAAAAAAAAAAAAAAAAAAAAAAHAFoAAwABBAkAAAEwAAAAAwABBAkAAQAWATAAAwABBAkAAgAIAUYAAwABBAkAAwAgAU4AAwABBAkABAAg"
    "AU4AAwABBAkABQAYAW4AAwABBAkABgAeAYYAQwBvAHAAeQByAGkAZwBoAHQAIAAoAGMAKQAgADIAMAAwADMAIABiAHkAIABCAGkAdABzAHQAcgBlAGEAbQAs"
    "ACAASQBuAGMALgAgAEEAbABsACAAUgBpAGcAaAB0AHMAIABSAGUAcwBlAHIAdgBlAGQALgAKAEMAbwBwAHkAcgBpAGcAaAB0ACAAKABjACkAIAAyADAAMAA2"
    "ACAAYgB5ACAAVABhAHYAbQBqAG8AbgBnACAAQgBhAGgALgAgAEEAbABsACAAUgBpAGcAaAB0AHMAIABSAGUAcwBlAHIAdgBlAGQALgAKAEQAZQBqAGEAVgB1"
    "ACAAYwBoAGEAbgBnAGUAcwAgAGEAcgBlACAAaQBuACAAcAB1AGIAbABpAGMAIABkAG8AbQBhAGkAbgAKAEQAZQBqAGEAVgB1ACAAUwBhAG4AcwBCAG8AbABk"
    "AEQAZQBqAGEAVgB1ACAAUwBhAG4AcwAgAEIAbwBsAGQAVgBlAHIAcwBpAG8AbgAgADIALgAzADcARABlAGoAYQBWAHUAUwBhAG4AcwAtAEIAbwBsAGQAAAAD"
    "AAAAAAAA/9gAWgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAIAAL//wADAAEAAAAMAAAAAAAAAAIAAwABAF8AAQBiAGIAAQBnAMwAAQAAAAEAAAAKABwAHgAB"
    "REZMVAAIAAQAAAAA//8AAAAAAAAAAQAAAAoAkgCUABRERkxUAHphcmFiAIRhcm1uAIRicmFpAIRjYW5zAIRjaGVyAIRjeXJsAIRnZW9yAIRncmVrAIRoYW5p"
    "AIRoZWJyAIRrYW5hAIRsYW8gAIRsYXRuAIRtYXRoAIRua28gAIRvZ2FtAIRydW5yAIR0Zm5nAIR0aGFpAIQABAAAAAD//wAAAAAAAAAAAAAAAA=="
)
FULL = {
    "Техн.": "Техн.", "Нім. м.": "Нім. м.", "Англ.": "Англ.", "ЗдБД": "ЗдБД", "Геометрія": "Геом.",
    "Укр. м.": "Укр. м.", "Фіз-ра": "Фіз-ра", "Алгебра": "Алгебра", "Фінансова грамотність": "Фін. гр.",
    "Геогр.": "Геогр.", "Укр. літ.": "Укр. літ.", "Ік_ Іст.+Гр. осв.": "Історія", "Фізика": "Фізика",
    "Біол.": "Біол.", "Зар. літ.": "Зар. літ.", "Хімія": "Хімія", "Інф.": "Інф.", "Мист.": "Мист.",
}
NAVY, BLUE, LIGHT, PALE, WHITE, INK, GREY = "#0d2b5e", "#1e63d6", "#dce9ff", "#f1f6ff", "#ffffff", "#10254a", "#6b7fa3"


def sched_image(arg: str, now: datetime, lang: str) -> bytes | None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        log.warning("нет Pillow, расписание будет текстом (добавь pillow в requirements.txt)")
        return None
    raw = base64.b64decode(FONT_DATA)

    def font(size):
        return ImageFont.truetype(io.BytesIO(raw), size)

    week = arg == "ALL"
    day = arg if arg in WEEK else default_day(now)
    rows = max(len(SCHEDULE[n]) for n in WEEK) if week else len(SCHEDULE[day])
    row_h = 92 if week else 118
    top = 250 if week else 190
    img = Image.new("RGB", (1080, top + rows * row_h + 30), NAVY)
    g = ImageDraw.Draw(img)

    def put(x, y, text, size, color, anchor="mm", width=0):
        while width and size > 16 and g.textlength(text, font=font(size)) > width:
            size -= 2
        g.text((x, y), text, font=font(size), fill=color, anchor=anchor)

    title = L(lang, "Вся неделя", "Весь тиждень") if week else DAY_FULL[day][1 if lang == "uk" else 0]
    put(40, 75, title, 62, WHITE, "lm")
    put(1040, 78, "9 " + L(lang, "класс", "клас"), 36, LIGHT, "rm")
    today = DAYS[now.weekday()]
    mins = now.hour * 60 + now.minute
    if week:
        for c, name in enumerate(WEEK):
            x = 110 + c * 190
            g.rounded_rectangle((x + 4, 150, x + 186, 234), 18, fill=WHITE if name == today else BLUE)
            put(x + 95, 192, name, 40, BLUE if name == today else WHITE)
        for r in range(rows):
            y = top + r * row_h
            g.rounded_rectangle((20, y + 5, 104, y + row_h - 5), 18, fill=BLUE)
            put(62, y + row_h // 2, str(r + 1), 36, WHITE)
            for c, name in enumerate(WEEK):
                x = 110 + c * 190
                lessons = SCHEDULE[name]
                g.rounded_rectangle((x + 4, y + 5, x + 186, y + row_h - 5), 18, fill=LIGHT if r % 2 else PALE)
                if r < len(lessons):
                    put(x + 95, y + row_h // 2, FULL.get(lessons[r][2], lessons[r][2]), 34, INK, width=166)
    else:
        put(40, 145, L(lang, "сегодня", "сьогодні") if day == today else L(lang, "расписание уроков", "розклад уроків"), 32, LIGHT, "lm")
        for r, (num, slot, subj, teacher) in enumerate(SCHEDULE[day]):
            y = top + r * row_h
            start, end = slot_minutes(slot)
            active = day == today and start <= mins < end
            g.rounded_rectangle((20, y + 6, 1060, y + row_h - 6), 24, fill=BLUE if active else (LIGHT if r % 2 else PALE))
            ink, soft = (WHITE, LIGHT) if active else (INK, GREY)
            mid = y + row_h // 2
            g.ellipse((44, mid - 34, 112, mid + 34), fill=WHITE if active else BLUE)
            put(78, mid, num, 36, BLUE if active else WHITE)
            name = L(lang, "Фин. грамотность", "Фін. грамотність") if subj == "Фінансова грамотність" else FULL.get(subj, subj)
            put(145, mid - 18, name, 44, ink, "lm", 560)
            put(145, mid + 30, teacher, 27, soft, "lm")
            put(1030, mid - 18, slot.replace(" - ", " – "), 34, ink, "rm")
            if active:
                put(1030, mid + 30, L(lang, "• ИДЁТ УРОК", "• ТРИВАЄ УРОК"), 27, WHITE, "rm")
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def sched_caption(arg: str, now: datetime, lang: str) -> str:
    if arg != "ALL" and (arg or default_day(now)) == DAYS[now.weekday()]:
        return next_lesson_line(now, lang)
    return "🗓 <b>" + L(lang, "Расписание", "Розклад") + "</b>"


async def sched_photo(arg: str, lang: str):
    now = datetime.now(TZ)
    png = await asyncio.to_thread(sched_image, arg, now, lang)
    return (BufferedInputFile(png, "rozklad.png"), sched_caption(arg, now, lang)) if png else None


async def send_page(message: Message, page: str, lang: str, arg: str = "") -> None:
    text, markup = await build_page(page, message.chat, lang, arg)
    if page == "sched":
        photo = await sched_photo(arg, lang)
        if photo:
            await message.answer_photo(photo[0], caption=photo[1], reply_markup=markup)
            return
    if page == "home" and is_group(message.chat) and not me.can_read_all_group_messages:
        if not await bot_is_admin(message.chat.id):
            text += "\n\n⚠️ <b>" + L(
                lang,
                "Я не вижу обычные сообщения. Сделайте меня админом группы.",
                "Я не бачу звичайні повідомлення. Зробіть мене адміном групи.",
            ) + "</b>"
    await message.answer(text, reply_markup=markup)


async def bot_is_admin(chat_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, me.id)
    except TelegramAPIError:
        return False
    return member.status == ChatMemberStatus.ADMINISTRATOR


async def lang_for(chat_id: int, user: User | None, text: str = "") -> str:
    found = detect_lang(text) if text else None
    async with store.lock:
        langs = store.data["lang"]
        if found and langs.get(str(chat_id)) != found:
            langs[str(chat_id)] = found
            store.save()
        pref = langs.get(str(chat_id))
    return found or pref or ("uk" if (getattr(user, "language_code", "") or "").startswith("uk") else "ru")


async def register_chat(chat_id: int) -> None:
    async with store.lock:
        b = store.data["chats"].get(str(chat_id))
        if b is None or b.get("dead"):
            chat_bucket(store.data, chat_id).pop("dead", None)
            store.save()


async def typing(message: Message) -> None:
    with suppress(TelegramAPIError):
        await message.bot.send_chat_action(message.chat.id, "typing")


async def is_chat_admin(chat: Chat, user: User) -> bool:
    if is_creator(user) or not is_group(chat):
        return True
    try:
        member = await bot.get_chat_member(chat.id, user.id)
    except TelegramAPIError:
        return False
    return member.status in (ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR)


def dialog_kb(owner: int, lang: str) -> InlineKeyboardMarkup:
    return kb([[btn(L(lang, "🧹 Новый диалог", "🧹 Новий діалог"), f"a:nd:{owner}")]])


async def send_answer(message: Message, text: str, owner: int, lang: str, reply: bool) -> None:
    parts = chunks(text)
    send_fn = message.reply if reply else message.answer
    for i, part in enumerate(parts):
        markup = dialog_kb(owner, lang) if i == len(parts) - 1 else None
        try:
            await send_fn(md_html(part), reply_markup=markup)
        except TelegramBadRequest:
            await send_fn(part, reply_markup=markup, parse_mode=None)


async def run_dialog(message: Message, question: str, lang: str, context: str = "") -> None:
    user, chat = message.from_user, message.chat
    group = is_group(chat)
    now = datetime.now(TZ)
    async with store.read() as d:
        history = dialog_get(d, chat.id, user.id)
        snap = copy.deepcopy(chat_bucket(d, chat.id, now))
    await typing(message)
    full = f"Ответ на сообщение «{context[:300]}»: {question}" if context else question
    answer = await chat_reply(user.full_name, full, snap, lang, not group, history)
    if group:
        answer = scrub_cliches(answer, lang)
    async with store.edit() as d:
        dialog_add(d, chat.id, user.id, question, answer)
    await send_answer(message, answer, user.id, lang, reply=group)


async def do_forget(message: Message, scope: str, num: int | None, lang: str) -> None:
    async with store.edit() as d:
        kind, item = pop_item(chat_bucket(d, message.chat.id), scope, num)
    if not kind:
        await message.answer(L(lang, "Не нашел такой записи", "Не знайшов такого запису"))
        return
    what = item.get("text") or item.get("title") or ""
    await message.answer(f"🗑 {L(lang, 'Удалил', 'Видалив')}: {esc(what)}")


def tag_text(username: str | None, note: str, lang: str) -> str:
    skip = (username or "").lower()
    targets = [f"@{u}" for u in SQUAD if u.lower() != skip]
    if not targets:
        return L(lang, "Некого звать", "Нікого кликати")
    head = esc(note) if note else L(lang, "Сбор!", "Збір!")
    return f"📣 <b>{head}</b>\n" + " ".join(targets)


NZ_API = "https://api-mobile.nz.ua/v2"
nz_wait: dict[int, dict] = {}
NZ_WAIT_TTL = 300


class NZError(Exception):
    pass


async def nz_post(path: str, body: dict, token: str | None = None) -> tuple[int, dict]:
    try:
        from curl_cffi.requests import AsyncSession
    except ImportError:
        log.warning("добавь curl_cffi в requirements.txt")
        raise NZError("NZ пока не подключён: админ, добавь curl_cffi в requirements.txt")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with AsyncSession(impersonate="chrome", timeout=25, proxy=PROXY or None) as http:
            resp = await http.post(NZ_API + path, json=body, headers=headers)
        data = resp.json() if resp.status_code != 401 else {}
    except Exception as e:
        log.warning("nz %s: %s", path, type(e).__name__)
        raise NZError("NZ.UA сейчас не отвечает, попробуй позже")
    return resp.status_code, data if isinstance(data, dict) else {}


async def nz_save(user_id: int, data: dict | None) -> None:
    async with store.edit() as d:
        sessions = d.setdefault("nz", {})
        if data:
            old = sessions.get(str(user_id), {})
            sessions[str(user_id)] = {
                "access": data["access_token"],
                "refresh": data.get("refresh_token") or old.get("refresh"),
                "login": data.get("login") or old.get("login") or "",
                "fio": data.get("FIO") or old.get("fio") or "",
            }
        else:
            sessions.pop(str(user_id), None)


async def nz_session(user_id: int) -> dict | None:
    async with store.read() as d:
        sess = d.get("nz", {}).get(str(user_id))
        return dict(sess) if isinstance(sess, dict) and sess.get("access") else None


async def nz_get(user_id: int, path: str, start: datetime, end: datetime) -> dict:
    session = await nz_session(user_id)
    if not session:
        raise NZError("login")
    body = {"start_date": f"{start:%Y-%m-%d}", "end_date": f"{end:%Y-%m-%d}"}
    status, data = await nz_post(path, body, session["access"])
    if status == 401 and session.get("refresh"):
        status, fresh = await nz_post("/user/refresh-token", {"refresh_token": session["refresh"]})
        if fresh.get("access_token"):
            fresh["login"] = session.get("login") or ""
            await nz_save(user_id, fresh)
            status, data = await nz_post(path, body, fresh["access_token"])
        else:
            status = 401
    if status == 401:
        await nz_save(user_id, None)
        raise NZError("login")
    if status != 200 or data.get("error_message"):
        raise NZError("NZ.UA вернул ошибку, попробуй позже")
    return data


def nz_link(payload: str = "nz") -> str:
    return f"https://t.me/{me.username}?start={payload}"


def nz_login_kb(payload: str = "nz") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔐 Войти в NZ (в личке)", url=nz_link(payload))]])


def nz_menu_kb() -> InlineKeyboardMarkup:
    return kb([
        [btn("🎓 Мои оценки", "nz:marks", style="primary"), btn("📘 ДЗ из NZ", "nz:hw", style="success")],
        [btn("🚪 Выйти из NZ", "nz:logout", style="danger"), btn("🏠 Меню", "m:home")],
    ])


async def nz_hw_text(user_id: int) -> str:
    now = datetime.now(TZ)
    start = now - timedelta(days=7)
    end = now + timedelta(days=7)
    data = await nz_get(user_id, "/schedule/diary", start, end)
    sess = await nz_session(user_id) or {}
    who = f" · {esc(sess['login'])}" if sess.get("login") else ""
    blocks = [head("📘", "ДЗ из NZ.UA", f"{start:%d.%m} – {end:%d.%m}{who}")]
    size = 0
    for day in data.get("dates") or []:
        lines = []
        for call in day.get("calls") or []:
            for subj in call.get("subjects") or []:
                task = subj.get("hometask") or []
                task = " ".join(str(x) for x in task if x) if isinstance(task, list) else str(task)
                task = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", task)).split())
                if task:
                    lines.append(f"<b>{short(subj.get('subject_name'), 40)}</b>: {short(task, 200)}")
        if lines:
            block = f"\n📅 <b>{esc(pretty_date(str(day.get('date', ''))))}</b>\n{quote(lines)}"
            size += len(block)
            if size > 3500:
                break
            blocks.append(block)
    if len(blocks) == 1:
        blocks.append("🎉 В NZ заданий за этот период нет")
    return "\n".join(blocks)


async def nz_marks_text(user_id: int) -> str:
    now = datetime.now(TZ)
    start = now.replace(month=9 if now.month >= 9 else 1, day=1)
    data = await nz_get(user_id, "/schedule/student-performance", start, now)
    sess = await nz_session(user_id) or {}
    who = f" · {esc(sess['login'])}" if sess.get("login") else ""
    lines = []
    for subj in data.get("subjects") or []:
        marks = [str(x.get("value", "")) if isinstance(x, dict) else str(x) for x in subj.get("marks") or []]
        if not marks:
            continue
        nums = [int(x) for x in marks if x.isdigit()]
        avg = f" · ⭐ <b>{sum(nums) / len(nums):.1f}</b>" if nums else ""
        lines.append(f"<b>{short(subj.get('subject_name'), 40)}</b>{avg}\n<code>{esc(' '.join(marks[-12:]))}</code>")
    body = quote(lines[:30]) if lines else "Оценок пока нет"
    missed = data.get("missed") or {}
    return f"{head('🎓', 'Мои оценки', f'с {start:%d.%m}{who} · видишь только ты')}\n{body}\n🚷 Пропущено уроков: {esc(str(missed.get('lessons') or 0))}"


async def nz_start(message: Message, after: str = "") -> None:
    user_id = message.from_user.id
    if after == "marks" and await nz_session(user_id):
        try:
            text = await nz_marks_text(user_id)
            await message.answer(text, reply_markup=nz_menu_kb())
            return
        except NZError as e:
            if str(e) != "login":
                await message.answer(str(e))
                return
    if await nz_session(user_id):
        await message.answer(head("🎓", "NZ.UA", "ты уже вошёл"), reply_markup=nz_menu_kb())
        return
    nz_wait[user_id] = {"at": time.monotonic(), "after": after}
    sub = " (после входа пришлю оценки в ЛС)" if after == "marks" else ""
    await message.answer(
        head("🔐", "Вход в NZ.UA", sub.strip())
        + "\n\nНапиши свой <b>логин</b>."
        + "\n\n<i>Пароль бот не сохраняет, а только ключ входа и логин на сервере бота. Выйти: /nzexit. Отмена: /cancel</i>"
    )


def nz_waiting(message: Message) -> bool:
    state = nz_wait.get(message.from_user.id) if message.from_user else None
    if not state or message.chat.type != "private" or not message.text or message.text.startswith(("/start", "/nz")):
        return False
    if time.monotonic() - state["at"] > NZ_WAIT_TTL:
        nz_wait.pop(message.from_user.id, None)
        return False
    return True


async def nz_check() -> str:
    try:
        from curl_cffi.requests import AsyncSession
        async with AsyncSession(impersonate="chrome", timeout=25, proxy=PROXY or None) as http:
            resp = await http.get(NZ_API + "/user/test")
    except ImportError:
        return "нет curl_cffi в requirements.txt"
    except Exception as e:
        return f"нет соединения: {type(e).__name__}"
    blocked = resp.status_code == 403 or "Just a moment" in resp.text[:2000]
    return f"HTTP {resp.status_code}" + (" (защита сайта не пускает сервер)" if blocked else "")


@dp.message(Command("nztest"))
async def nz_test(message: Message):
    result = await nz_check()
    log.warning("nztest: %s", result)
    await message.answer(f"Проверка NZ: {esc(result)}")


@dp.message(CommandStart(deep_link=True, magic=F.args.in_({"nz", "nz_marks"})))
async def nz_deep_link(message: Message, command: CommandObject):
    after = "marks" if command.args == "nz_marks" else ""
    await nz_start(message, after=after)


@dp.message(Command("nz"))
async def nz_command(message: Message):
    if message.chat.type != "private":
        await message.reply("Оценки и вход в NZ только в личке 👇", reply_markup=nz_login_kb("nz_marks"))
        return
    await nz_start(message)


@dp.message(Command("nzexit"))
async def nz_exit(message: Message):
    nz_wait.pop(message.from_user.id, None)
    await nz_save(message.from_user.id, None)
    await message.answer("🚪 Вышел из NZ.UA")


@dp.message(nz_waiting)
async def nz_input(message: Message):
    user_id = message.from_user.id
    state = nz_wait[user_id]
    text = message.text.strip()
    if text == "/cancel":
        nz_wait.pop(user_id, None)
        await message.answer("Отменил")
        return
    if "login" not in state:
        state.update(login=text, at=time.monotonic())
        await message.answer("Теперь <b>пароль</b>. Сообщение с ним я сразу удалю.")
        return
    nz_wait.pop(user_id, None)
    with suppress(TelegramAPIError):
        await message.delete()
    login_val = state["login"]
    try:
        status, data = await nz_post("/user/login", {"username": login_val, "password": message.text, "exponentPushToken": ""})
    except NZError as e:
        await message.answer(str(e))
        return
    if not data.get("access_token"):
        await message.answer("❌ Не получилось войти. Проверь логин и пароль: /nz")
        return
    data["login"] = login_val
    await nz_save(user_id, data)
    name = esc(str(data.get("FIO") or ""))
    await message.answer(f"✅ Вошёл как <b>{esc(login_val)}</b> {name}", reply_markup=nz_menu_kb())
    if state.get("after") == "marks":
        try:
            marks = await nz_marks_text(user_id)
            await message.answer(marks, reply_markup=nz_menu_kb())
        except NZError as e:
            await message.answer(str(e))


@dp.callback_query(F.data.startswith("nz:"))
async def nz_callback(cb: CallbackQuery):
    action = cb.data.split(":")[1]
    msg = cb.message
    if not msg:
        return
    private = msg.chat.type == "private"
    if action == "logout" and private:
        await nz_save(cb.from_user.id, None)
        await cb.answer("Вышел из NZ.UA", show_alert=True)
        return
    if action == "marks" and not private:
        await cb.answer("Открываю ЛС…")
        await msg.reply("🎓 Оценки отправляю только в личку, чтобы не палить в группе:", reply_markup=nz_login_kb("nz_marks"))
        return
    if not await nz_session(cb.from_user.id):
        await cb.answer()
        payload = "nz_marks" if action == "marks" else "nz"
        await msg.answer("Сначала войди в свой NZ 👇", reply_markup=nz_login_kb(payload))
        return
    await cb.answer("Загружаю…")
    try:
        text = await (nz_marks_text if action == "marks" else nz_hw_text)(cb.from_user.id)
    except NZError as e:
        if str(e) == "login":
            await msg.answer("Вход устарел, зайди ещё раз 👇", reply_markup=nz_login_kb("nz_marks" if action == "marks" else "nz"))
        else:
            await msg.answer(str(e))
        return
    await msg.answer(text, reply_markup=nz_menu_kb() if private else kb([[btn("🏠 Меню", "m:home", style="primary")]]))


@dp.message(Command("start", "menu", "меню", ignore_case=True))
async def cmd_menu(message: Message):
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    if BANNER.exists() and message.text and message.text.lower().startswith("/start"):
        rows = [[btn(L(lang, "📋 Меню", "📋 Меню"), "m:home", style="primary")]]
        if me.username:
            rows.append([btn(L(lang, "➕ Добавить в группу", "➕ Додати до групи"), url=f"https://t.me/{me.username}?startgroup=true")])
        name = esc(message.from_user.first_name) if message.from_user else ""
        await message.answer_photo(
            FSInputFile(BANNER),
            caption=f"👋 <b>{L(lang, 'Привет', 'Привіт')}, {name}!</b>\n{L(lang, 'ДЗ, расписание, свет 6.2 и быстрый чат.', 'ДЗ, розклад, світло 6.2 і швидкий чат.')}",
            reply_markup=kb(rows),
        )
        return
    await send_page(message, "home", lang)


@dp.message(Command("help", "помощь", "допомога", ignore_case=True))
async def cmd_help(message: Message):
    await send_page(message, "help", await lang_for(message.chat.id, message.from_user, message.text or ""))


@dp.message(Command("light", "свет", "світло", ignore_case=True))
async def cmd_light(message: Message):
    raw = message.text or ""
    lang = await lang_for(message.chat.id, message.from_user, raw)
    refresh = any(w in raw.lower() for w in ("обнов", "онов", "refresh"))
    await send_page(message, "light", lang, "r" if refresh else "")


@dp.message(Command("hw", "дз", "домашка", "домашнє", "домашнее", ignore_case=True))
async def cmd_hw(message: Message, command: CommandObject):
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    args = (command.args or "").strip()
    if args and message.from_user and parse_remember(f"дз {args}") is not None:
        await remember(message, f"дз {args}", lang)
    else:
        await send_page(message, "hw", lang)


@dp.message(Command("schedule", "розклад", "расписание", ignore_case=True))
async def cmd_schedule(message: Message, command: CommandObject):
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    day = resolve_day(command.args or "")
    await send_page(message, "sched", lang, day or "")


@dp.message(Command("meets", "встречи", "зустрічі", ignore_case=True))
async def cmd_meets(message: Message):
    await send_page(message, "meets", await lang_for(message.chat.id, message.from_user, message.text or ""))


@dp.message(Command("diary", "дневник", "щоденник", ignore_case=True))
async def cmd_diary(message: Message):
    await send_page(message, "diary", await lang_for(message.chat.id, message.from_user, message.text or ""))


@dp.message(Command("ask", "спросить", "запитати", "ai", "ии", "ші", ignore_case=True))
async def cmd_ask(message: Message, command: CommandObject):
    if not message.from_user:
        return
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    q = (command.args or "").strip()
    if not q and message.reply_to_message:
        q = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not q:
        await message.answer(L(lang, "Напиши вопрос после команды: <code>/ии что по алгебре?</code>", "Напиши питання після команди: <code>/ші що з алгебри?</code>"))
        return
    await run_dialog(message, q, lang)


@dp.message(Command("forget", "забудь", "удали", "видали", ignore_case=True))
async def cmd_forget(message: Message, command: CommandObject):
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    if not is_group(message.chat):
        await message.answer(L(lang, "Эта команда работает в группе", "Ця команда працює в групі"))
        return
    parsed = parse_forget(f"забудь {command.args or ''}") or ("any", None)
    await do_forget(message, *parsed, lang)


@dp.message(Command("clear", "очистить", "очистити", ignore_case=True))
async def cmd_clear(message: Message):
    user = message.from_user
    lang = await lang_for(message.chat.id, user, message.text or "")
    if not user:
        return
    if not await is_chat_admin(message.chat, user):
        await message.answer(L(lang, "Только админы могут очищать данные чата", "Лише адміни можуть очищати дані чату"))
        return
    text = L(lang, "Очистить ДЗ, встречи, дневник и историю диалогов этого чата?", "Очистити ДЗ, зустрічі, щоденник та історію діалогів цього чату?")
    await message.answer(f"🗑 {text}", reply_markup=kb([[
        btn(L(lang, "Да, очистить", "Так, очистити"), "a:clr:y", style="danger"),
        btn(L(lang, "Отмена", "Скасувати"), "a:clr:n"),
    ]]))


def cb_message(cb: CallbackQuery) -> Message | None:
    return cb.message if isinstance(cb.message, Message) else None


async def open_page(cb: CallbackQuery, page: str, arg: str = "", toast: str | None = None) -> None:
    msg = cb_message(cb)
    if not msg:
        await cb.answer()
        return
    lang = await lang_for(msg.chat.id, cb.from_user)
    text, markup = await build_page(page, msg.chat, lang, arg)
    photo = await sched_photo(arg, lang) if page == "sched" else None
    try:
        if photo:
            if msg.photo:
                await msg.edit_media(InputMediaPhoto(media=photo[0], caption=photo[1]), reply_markup=markup)
            else:
                await msg.answer_photo(photo[0], caption=photo[1], reply_markup=markup)
                with suppress(TelegramAPIError):
                    await msg.delete()
        elif msg.photo:
            await msg.answer(text, reply_markup=markup)
            with suppress(TelegramAPIError):
                await msg.delete()
        else:
            await msg.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            log.warning("не получилось обновить меню: %s", e)
    await cb.answer(toast or (L(lang, "Обновлено", "Оновлено") if arg == "r" else None))


@dp.callback_query(F.data.startswith("m:"))
async def cb_nav(cb: CallbackQuery):
    _, page, *rest = (cb.data or "").split(":")
    if page in PAGES:
        await open_page(cb, page, rest[0] if rest else "")
    else:
        await cb.answer()


@dp.callback_query(F.data.startswith("x:"))
async def cb_delete(cb: CallbackQuery):
    msg = cb_message(cb)
    try:
        _, kind, num, tag = (cb.data or "").split(":")
        idx = int(num) - 1
    except ValueError:
        await cb.answer()
        return
    if not msg or kind not in ("hw", "meets", "diary", "tests"):
        await cb.answer()
        return
    lang = await lang_for(msg.chat.id, cb.from_user)
    key = {"hw": "hw", "meets": "meetings", "diary": "diary", "tests": "tests"}[kind]
    async with store.edit() as d:
        items = chat_bucket(d, msg.chat.id)[key]
        ok = 0 <= idx < len(items) and item_tag(items[idx]) == tag
        if ok:
            items.pop(idx)
        left = len(items)
    toast = L(lang, "Удалено", "Видалено") if ok else L(lang, "Список изменился", "Список змінився")
    await open_page(cb, kind, "del" if left else "", toast)


@dp.callback_query(F.data.startswith("a:"))
async def cb_action(cb: CallbackQuery):
    msg = cb_message(cb)
    parts = (cb.data or "").split(":")
    if not msg:
        await cb.answer()
        return
    lang = await lang_for(msg.chat.id, cb.from_user)
    action = parts[1] if len(parts) > 1 else ""

    if action == "ai":
        await cb.answer(L(lang, "Напиши /ии и вопрос или ответь на сообщение", "Напиши /ші і питання або дай відповідь на повідомлення"), show_alert=True)

    elif action == "tag":
        await msg.answer(tag_text(cb.from_user.username, "", lang))
        await cb.answer()

    elif action == "nd":
        if len(parts) < 3 or not parts[2].lstrip("-").isdigit() or int(parts[2]) != cb.from_user.id:
            await cb.answer(L(lang, "Это диалог другого участника", "Це діалог іншого учасника"))
            return
        async with store.edit() as d:
            dialog_reset(d, msg.chat.id, cb.from_user.id)
        with suppress(TelegramAPIError):
            await msg.edit_reply_markup(reply_markup=None)
        await cb.answer(L(lang, "Диалог очищен", "Діалог очищено"))

    elif action == "clr":
        if not await is_chat_admin(msg.chat, cb.from_user):
            await cb.answer(L(lang, "Только для админов", "Лише для адмінів"), show_alert=True)
            return
        if len(parts) > 2 and parts[2] == "y":
            async with store.edit() as d:
                d["chats"][str(msg.chat.id)] = {"hw": [], "meetings": [], "diary": []}
                dialog_reset(d, msg.chat.id)
            with suppress(TelegramAPIError):
                await msg.edit_text(f"🗑 {L(lang, 'Данные чата очищены', 'Дані чату очищено')}")
            await cb.answer()
        else:
            with suppress(TelegramAPIError):
                await msg.delete()
            await cb.answer(L(lang, "Отменено", "Скасовано"))
    else:
        await cb.answer()


@dp.message(F.photo)
async def on_photo(message: Message):
    user = message.from_user
    if not user or user.is_bot:
        return
    caption = (message.caption or "").strip()
    lang = await lang_for(message.chat.id, user, caption)
    if caption and await handle_test(message, caption, lang):
        return
    if caption and parse_remember(caption):
        await register_chat(message.chat.id)
        await remember(message, parse_remember(caption), lang)
        return
    replied = message.reply_to_message
    to_bot = bool(replied and replied.from_user and replied.from_user.id == me.id)
    group = is_group(message.chat)
    if group and not photo_needs_reply(caption, to_bot, me.username or ""):
        return

    now = datetime.now(TZ)
    async with store.read() as d:
        snap = copy.deepcopy(chat_bucket(d, message.chat.id, now)) if group else {}

    await typing(message)
    try:
        buf = await message.bot.download(message.photo[-1])
        res = await solve_photo(buf.read(), caption, user.full_name, snap, lang)
    except Exception:
        log.exception("фото")
        await message.answer(L(lang, "Не удалось обработать фото", "Не вдалося обробити фото"))
        return

    async with store.edit() as d:
        if group:
            b = chat_bucket(d, message.chat.id, now)
            if res["hw_summary"]:
                b["hw"].append({"text": res["hw_summary"], "deadline": next_lesson_date(res["hw_summary"], now), "by": user.full_name})
        dialog_add(d, message.chat.id, user.id, f"[Фото] {caption}".strip(), res["solution"])
    await send_answer(message, res["solution"], user.id, lang, reply=group)


@dp.message(F.voice | F.audio | F.video_note)
async def on_audio(message: Message):
    if not is_group(message.chat) or not message.from_user:
        return
    media = message.voice or message.audio or message.video_note
    mime = getattr(media, "mime_type", None) or ("video/mp4" if message.video_note else "audio/ogg")
    if (media.file_size or 0) > 15 * 1024 * 1024:
        return
    sender = message.from_user.full_name
    now = datetime.now(TZ)

    await typing(message)
    try:
        buf = await message.bot.download(media)
        res = await transcribe(buf.read(), mime, sender, now)
    except Exception:
        log.exception("аудио")
        lang = await lang_for(message.chat.id, message.from_user)
        await message.answer(L(lang, "Не удалось обработать запись", "Не вдалося обробити запис"))
        return

    transcript = res["transcript"]
    lang = await lang_for(message.chat.id, message.from_user, transcript)
    counts = [0, 0, 0]
    async with store.edit() as d:
        b = chat_bucket(d, message.chat.id, now)
        for h in res["hw"]:
            if isinstance(h, dict) and str(h.get("text") or "").strip():
                text = str(h["text"]).strip()
                raw = str(h.get("deadline") or "")
                b["hw"].append({"text": text, "deadline": raw if _ISO.search(raw) else next_lesson_date(text, now), "by": sender})
                counts[0] += 1
        for m in res["meetings"]:
            if isinstance(m, dict) and str(m.get("title") or "").strip():
                title = str(m["title"]).strip()
                when = str(m.get("when_iso") or "").strip()
                if parse_when(when) is None:
                    when = guess_time(title, now)
                b["meetings"].append({
                    "title": title, "when_iso": when, "place": str(m.get("place") or "").strip(),
                    "sent_reminders": passed_reminders(when, now.timestamp()), "by": sender,
                    "lang": lang, "ts": time.time(),
                })
                counts[1] += 1

    if not transcript:
        return
    text = f"🎙 <b>{esc(sender)}</b>\n{esc(transcript[:1500])}"
    saved = [f"{n} {name}" for n, name in zip(counts, (L(lang, "ДЗ", "ДЗ"), L(lang, "встреч", "зустрічей"), L(lang, "в дневник", "у щоденник"))) if n]
    if saved:
        text += f"\n\n✅ <i>{L(lang, 'Сохранил', 'Зберіг')}: {' · '.join(saved)}</i>"
    await message.answer(text)


RESCHEDULE_HINT = re.compile(
    r"(?:\bне на\b|\bна\s|перенес|перепиш|зміни|змінит|завтра|понед|вторн|сред|четв|пятн|понеділ|вівтор|серед|п'ятн|наступн|следующ)"
)


async def try_reschedule(message: Message, txt: str, lang: str, now: datetime) -> bool:
    replied = message.reply_to_message
    ctx = replied.text or replied.caption or ""
    meta = bot_ctx.get(replied.message_id)
    async with store.read() as d:
        items = copy.deepcopy(chat_bucket(d, message.chat.id, now)["hw"])
    if not items or not ((meta and meta.get("kind") == "hw_confirm") or RESCHEDULE_HINT.search(txt.lower())):
        return False
    plan = await plan_reschedule(txt, ctx, items, now)
    if not plan.get("is_reschedule"):
        return False

    updated = []
    async with store.edit() as d:
        hw = chat_bucket(d, message.chat.id, now)["hw"]
        for i in plan["target_indices"]:
            if 1 <= i <= len(hw):
                hw[i - 1]["deadline"] = next_lesson_date(
                    hw[i - 1].get("text", ""), now, tomorrow=plan["next_occurrence"], weekday=plan["day_short"] or None
                )
                updated.append((i, hw[i - 1]["text"], hw[i - 1]["deadline"]))
    if not updated:
        return False

    lines = [f"🔄 <b>{L(lang, 'ДЗ перенесено', 'ДЗ перенесено')}</b>"]
    lines += [f"<b>{i}.</b> {esc(t)} -> {L(lang, 'до', 'до')} {esc(pretty_date(dl))}" for i, t, dl in updated]
    sent = await message.reply("\n".join(lines), reply_markup=kb([[btn("📚 ДЗ", "m:hw")]]))
    bot_ctx.put(sent.message_id, {"kind": "hw_confirm"})
    return True


def apply_intent(b: dict, info: dict, txt: str, sender: str, lang: str, now: datetime):
    cat = info["category"]
    if cat == "hw":
        title = strip_dz_prefix(txt) or info["summary"] or txt
        deadline = info["deadline"] or next_lesson_date(title, now)
        b["hw"].append({"text": title, "deadline": deadline, "by": sender})
        return (
            f"✅ <b>{L(lang, 'ДЗ', 'ДЗ')} №{len(b['hw'])}</b>\n{esc(title)}\n📅 {L(lang, 'до', 'до')} {esc(pretty_date(deadline))}",
            "hw",
        )

    if cat == "meet":
        title, when = info["summary"] or txt, info["when_iso"]
        b["meetings"].append({
            "title": title, "when_iso": when, "place": info["place"],
            "sent_reminders": passed_reminders(when, now.timestamp()), "by": sender, "lang": lang, "ts": time.time(),
        })
        extra = f"\n🕓 {esc(pretty_when(when, now, lang))}" if when else ""
        place = f" · {esc(info['place'])}" if info["place"] else ""
        return f"✅ <b>{L(lang, 'Встреча', 'Зустріч')} №{len(b['meetings'])}</b>\n{esc(title)}{extra}{place}", "meets"

    if cat == "cancel_meet" and b["meetings"]:
        stop = {"встречу", "встреча", "прогулку", "прогулка", "отмени", "отменить", "отменяем", "отменяется",
                "зустріч", "прогулянку", "скасуй", "скасувати", "скасовуємо", "скасовується"}
        words = [w for w in re.findall(r"[а-яіїєґa-z0-9]{3,}", (info["cancel_query"] or txt).lower()) if w not in stop]
        idx = len(b["meetings"]) - 1
        if words:
            for i in range(len(b["meetings"]) - 1, -1, -1):
                blob = f"{b['meetings'][i].get('title', '')} {b['meetings'][i].get('place', '')}".lower()
                if any(w in blob for w in words):
                    idx = i
                    break
        gone = b["meetings"].pop(idx)
        return f"🗑 {L(lang, 'Отменил', 'Скасував')}: {esc(gone.get('title'))}", None

    if cat == "diary" and (info["summary"] or txt):
        text = info["summary"] or txt
        b["diary"].append({"date": now.strftime("%Y-%m-%d"), "text": text, "by": sender})
        return f"📓 {L(lang, 'Записал', 'Записав')}: {esc(text)}", "diary"
    return None, None


EVENING_HOUR = 18
_TEST = re.compile(r"^(?:кр|к/р|контрольн(?:ая|а|у|ую)(?:\s+(?:работа|робота))?)(?!\w)[\s:.,—-]*(.*)$", re.I | re.S)
_DAY_STEMS = (("понед", 0), ("вівтор", 1), ("вторн", 1), ("серед", 2), ("сред", 2), ("четв", 3), ("пятниц", 4), ("п'ятниц", 4), ("п’ятниц", 4))
SHORT = {
    "Техн.": "Техн", "Нім. м.": "Нім", "Англ.": "Англ", "ЗдБД": "ЗдБД", "Геометрія": "Геом",
    "Укр. м.": "УкрМ", "Фіз-ра": "ФізР", "Алгебра": "Алг", "Фінансова грамотність": "Фін",
    "Геогр.": "Геог", "Укр. літ.": "УкрЛ", "Ік_ Іст.+Гр. осв.": "Іст", "Фізика": "Фіз",
    "Біол.": "Біол", "Зар. літ.": "ЗарЛ", "Хімія": "Хім", "Інф.": "Інф", "Мист.": "Мист",
}


def test_date(body: str, now: datetime) -> str:
    low = body.lower()
    m = re.search(r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?![\d.])", low)
    if m:
        for year in (now.year, now.year + 1):
            try:
                day = datetime(year, int(m[2]), int(m[1]), tzinfo=TZ)
            except ValueError:
                continue
            if day.date() >= now.date():
                return f"{day:%Y-%m-%d}"
    iso = _ISO.search(low)
    if iso:
        return iso[1]
    for words, shift in ((("послезавтра", "післязавтра"), 2), (("завтра",), 1), (("сегодня", "сьогодні"), 0)):
        if any(w in low for w in words):
            return f"{now + timedelta(days=shift):%Y-%m-%d}"
    for word in re.findall(r"[а-яіїє'’]+", low):
        num = next((n for stem, n in _DAY_STEMS if word.startswith(stem)), None)
        if word in ("пн", "вт", "ср", "чт", "пт"):
            num = ("пн", "вт", "ср", "чт", "пт").index(word)
        if num is not None:
            return f"{now + timedelta(days=(num - now.weekday()) % 7 or 7):%Y-%m-%d}"
    if canonical_subject(body):
        return next_lesson_date(body, now)[:10]
    return ""


async def handle_test(message: Message, text: str, lang: str) -> bool:
    m = _TEST.match((text or "").strip())
    if not m:
        return False
    await register_chat(message.chat.id)
    body = m[1].strip()
    if not body or "?" in body or _ASKING.match(body):
        await send_page(message, "tests", lang)
        return True
    now = datetime.now(TZ)
    date = test_date(body, now)
    if not date or date < f"{now:%Y-%m-%d}":
        await message.reply(L(lang, "Когда контрольная? Напиши так: <code>кр алгебра пятница</code>", "Коли контрольна? Напиши так: <code>кр алгебра п’ятниця</code>"))
        return True
    async with store.edit() as d:
        chat_bucket(d, message.chat.id, now)["tests"].append({"text": body[:300], "date": date})
    await message.reply(
        f"📝 <b>{L(lang, 'Контрольная записана', 'Контрольну записано')}</b>\n{quote([esc(body[:300]), '📅 ' + pretty_date(date)])}",
        reply_markup=kb([[btn(L(lang, "📝 Контрольные", "📝 Контрольні"), "m:tests", style="success"), btn("🏠 Меню", "m:home", style="primary")]]),
    )
    return True


def evening_text(b: dict, now: datetime, lang: str) -> str:
    tomorrow = f"{now + timedelta(days=1):%Y-%m-%d}"
    hw = [f"📘 {short(x.get('text'), 120)}" for x in b["hw"] if str(x.get("deadline", "")).startswith(tomorrow)]
    tests = [f"❗️ {short(x.get('text'), 120)}" for x in b["tests"] if x.get("date") == tomorrow]
    if not hw and not tests:
        return ""
    parts = [head("🌆", L(lang, "На завтра", "На завтра"), pretty_date(tomorrow))]
    if tests:
        parts.append(f"<b>{L(lang, 'Контрольные', 'Контрольні')}</b>\n{quote(tests[:15])}")
    if hw:
        parts.append(f"<b>{L(lang, 'Домашка', 'Домашка')}</b>\n{quote(hw[:20])}")
    return "\n".join(parts)


pending_memory = LRU(500)
PENDING_TTL = 180


async def remember(message: Message, body: str, lang: str) -> None:
    user, chat = message.from_user, message.chat
    now = datetime.now(TZ)
    async with store.edit() as d:
        confirm, section = save_memory(chat_bucket(d, chat.id, now), body[:1500], user.full_name, lang, now)
    label = {"hw": "📚 ДЗ", "meets": L(lang, "📍 Встречи", "📍 Зустрічі"), "diary": L(lang, "📓 Дневник", "📓 Щоденник")}[section]
    sent = await message.reply(confirm, reply_markup=kb([[
        btn(label, f"m:{section}", style="success"), btn("🏠 Меню", "m:home", style="primary"),
    ]]))
    if section == "hw":
        bot_ctx.put(sent.message_id, {"kind": "hw_confirm"})


async def ask_what(message: Message, lang: str) -> None:
    pending_memory.put((message.chat.id, message.from_user.id), time.monotonic())
    await message.reply(L(lang, "✍️ Что запомнить? Напиши следующим сообщением.", "✍️ Що запам’ятати? Напиши наступним повідомленням."))


@dp.message(Command("remember", "запомни", "запомнить", "запамятай", ignore_case=True))
async def cmd_remember(message: Message, command: CommandObject):
    if not message.from_user:
        return
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    reply = message.reply_to_message
    body = (command.args or "").strip() or ((reply.text or reply.caption or "").strip() if reply else "")
    if body:
        await remember(message, body, lang)
    else:
        await ask_what(message, lang)


@dp.message(Command("kr", "кр", ignore_case=True))
async def cmd_test(message: Message, command: CommandObject):
    lang = await lang_for(message.chat.id, message.from_user, message.text or "")
    await handle_test(message, f"кр {command.args or ''}", lang)


@dp.message(F.text)
async def on_text(message: Message):
    txt = (message.text or "").strip()
    user = message.from_user
    if not txt or txt.startswith("/") or not user or user.is_bot:
        return
    chat = message.chat
    lang = await lang_for(chat.id, user, txt)
    clean = txt
    if me.username:
        clean = re.sub(rf"@{re.escape(me.username)}(?!\w)", "", txt, flags=re.I).strip(" ,:")

    asked_at = pending_memory.pop((chat.id, user.id), None)
    if asked_at is not None and time.monotonic() - asked_at <= PENDING_TTL:
        if clean.lower() not in ("отмена", "скасувати", "нет", "ні"):
            await remember(message, parse_remember(clean) or clean, lang)
        return

    if await handle_test(message, clean, lang):
        return

    want_light, refresh = light_request(txt)
    if want_light:
        await send_page(message, "light", lang, "r" if refresh else "")
        return
    await register_chat(chat.id)
    body = parse_remember(clean)
    if body is not None:
        replied_text = ""
        if message.reply_to_message:
            replied_text = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
        if body or replied_text:
            await remember(message, body or replied_text, lang)
        else:
            await ask_what(message, lang)
        return
    if is_hw_request(txt):
        await send_page(message, "hw", lang)
        return
    forget = parse_forget(txt)
    if forget:
        await do_forget(message, *forget, lang)
        return
    is_tag, note = parse_tag(txt)
    if is_tag:
        await message.answer(tag_text(user.username, note, lang))
        return

    replied = message.reply_to_message
    to_bot = bool(replied and replied.from_user and replied.from_user.id == me.id)
    mention = bool(me.username) and f"@{me.username}".lower() in txt.lower()
    now = datetime.now(TZ)
    sender = user.full_name
    creator = is_creator(user)

    if to_bot and await try_reschedule(message, txt, lang, now):
        return

    if not creator and (insults_armen(txt) or ((to_bot or mention) and insults_bot(txt))):
        key, t = (chat.id, user.id), time.monotonic()
        if t - last_roast.get(key, 0.0) >= ROAST_COOLDOWN:
            last_roast.put(key, t)
            await typing(message)
            await message.reply(esc(await roast_reply(sender, txt, lang)))
        return

    if needs_analysis(txt) and "?" not in txt:
        async with store.read() as d:
            snap = copy.deepcopy(chat_bucket(d, chat.id, now))
        info = await analyze_text(sender, txt, snap, now)
        if info["category"] != "ignore" and (info["category"] != "diary" or re.search(r"в дневник|у щоденник", txt, re.I)):
            async with store.edit() as d:
                confirm, section = apply_intent(chat_bucket(d, chat.id, now), info, txt, sender, lang, now)
            if confirm:
                markup = (
                    kb([[btn({"hw": "📚 ДЗ", "meets": L(lang, "📍 Встречи", "📍 Зустрічі"), "diary": L(lang, "📓 Дневник", "📓 Щоденник")}[section], f"m:{section}")]])
                    if section
                    else None
                )
                sent = await message.answer(confirm, reply_markup=markup)
                if info["category"] == "hw":
                    bot_ctx.put(sent.message_id, {"kind": "hw_confirm"})
                return

    if to_bot or mention or not is_group(chat):
        question = re.sub(rf"@{re.escape(me.username or '')}", "", txt, flags=re.I).strip() or txt
        await run_dialog(message, question, lang, context=(replied.text or replied.caption or "") if to_bot else "")


@dp.my_chat_member()
async def on_membership(event: ChatMemberUpdated):
    if event.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP) or not event.new_chat_member:
        return
    status = event.new_chat_member.status
    if status in (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR):
        await register_chat(event.chat.id)
    elif status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED):
        await mark_dead(event.chat.id)


@dp.error()
async def on_error(event: ErrorEvent):
    log.error("ошибка в обработчике", exc_info=event.exception)
    return True


async def reminder_tick() -> None:
    now = datetime.now(TZ)
    now_ts = now.timestamp()
    outbox: list[tuple[int, str]] = []

    async with store.edit() as d:
        sanitize_schedules(d["light"], now)
        for key in [k for k, v in d["dialogs"].items() if now_ts - float((v or {}).get("updated_at") or 0) > DIALOG_TTL]:
            del d["dialogs"][key]

        for cid in [int(k) for k, v in d["chats"].items() if k.lstrip("-").isdigit() and not v.get("dead")]:
            b = chat_bucket(d, cid, now)
            today = f"{now:%Y-%m-%d}"
            if EVENING_HOUR <= now.hour < 22 and b.get("evening") != today:
                evening = evening_text(b, now, chat_lang(d, cid))
                if evening:
                    b["evening"] = today
                    outbox.append((cid, evening))
            for m in b["meetings"]:
                target = parse_when(m.get("when_iso", ""))
                if target is None or target - now_ts < -120:
                    continue
                sent = m.setdefault("sent_reminders", [])
                due = [s for s in REMINDERS if s[0] not in sent and target - now_ts <= s[1]]
                if not due:
                    continue
                code, _, ru, uk = due[-1]
                sent.extend(s[0] for s in due)
                lang = m.get("lang") or chat_lang(d, cid)
                place = f" · {esc(m['place'])}" if m.get("place") else ""
                outbox.append((cid, f"⏰ <b>{L(lang, ru, uk).capitalize()}</b>\n{esc(m.get('title'))}{place}"))

        alerts, _ = due_alerts(d["light"], now)
        if alerts:
            for cid in group_ids(d):
                lang = chat_lang(d, cid)
                for kind, s, e in alerts:
                    outbox.append((cid, render_alert(kind, s, e, lang)))

    for cid, text in outbox:
        await send(cid, text)


async def forever(name: str, factory) -> None:
    delay = 2
    while True:
        try:
            await factory()
            delay = 2
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("%s упал, перезапуск через %s с", name, delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)


async def reminder_loop() -> None:
    while True:
        await reminder_tick()
        await asyncio.sleep(20)


async def light_loop() -> None:
    await asyncio.sleep(3)
    while True:
        await sync_light(notify=True)
        await asyncio.sleep(LIGHT_POLL)


async def poll() -> None:
    await dp.start_polling(
        bot, handle_signals=False, polling_timeout=20, allowed_updates=dp.resolve_used_update_types()
    )
    await asyncio.sleep(2)


COMMANDS = [
    ("menu", "Меню", "Меню"),
    ("light", "Свет", "Світло"),
    ("hw", "Домашка", "Домашка"),
    ("kr", "Контрольные", "Контрольні"),
    ("schedule", "Расписание", "Розклад"),
    ("meets", "Встречи", "Зустрічі"),
    ("diary", "Дневник", "Щоденник"),
    ("ai", "Спросить", "Запитати"),
    ("help", "Команды", "Команди"),
]


async def setup_commands() -> None:
    try:
        await bot.set_my_commands([BotCommand(command=c, description=ru) for c, ru, _ in COMMANDS], scope=BotCommandScopeDefault())
        await bot.set_my_commands(
            [BotCommand(command=c, description=uk) for c, _, uk in COMMANDS], scope=BotCommandScopeDefault(), language_code="uk"
        )
    except TelegramAPIError as e:
        log.warning("команды не установились: %s", e)


async def main() -> None:
    global bot, me
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not BOT_TOKEN:
        raise SystemExit("Не задана переменная окружения BOT_TOKEN")

    session = AiohttpSession(proxy=PROXY, timeout=30) if PROXY else AiohttpSession(timeout=30)
    bot = Bot(
        BOT_TOKEN, session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )
    try:
        while True:
            try:
                me = await bot.get_me()
                break
            except TelegramAPIError as e:
                log.warning("get_me не прошел (%s), повтор через 5 с", e)
                await asyncio.sleep(5)

        await setup_commands()
        log.info("запущен как @%s, файл памяти: %s", me.username, store.path)
        if not me.can_read_all_group_messages:
            log.warning("Privacy mode включен: в BotFather /setprivacy -> Disable, потом заново добавь бота в группу")
        await asyncio.gather(
            forever("напоминания", reminder_loop),
            forever("свет", light_loop),
            forever("polling", poll),
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        asyncio.run(main())