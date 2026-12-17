"""💪 Bot 8 — Salomatlik va unumdorlik: BMI, kaloriya, suv, uyqu, Pomodoro, maslahatlar."""

from __future__ import annotations

import asyncio
import random
import re
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from common import main_entry, progress_bar, register_basics, reply_menu, safe_edit, setup_logging

log = setup_logging("salomat")
router = Router()

BTN_BMI = "⚖️ BMI"
BTN_CAL = "🔥 Kaloriya"
BTN_WATER = "💧 Suv me'yori"
BTN_SLEEP = "😴 Uyqu"
BTN_POMO = "🍅 Pomodoro"
BTN_TIP = "💡 Maslahat"
MENU = reply_menu([[BTN_BMI, BTN_CAL], [BTN_WATER, BTN_SLEEP], [BTN_POMO, BTN_TIP]])

DISCLAIMER = "\n\n<i>⚠️ Bu umumiy ma'lumot, shifokor maslahatining o'rnini bosmaydi.</i>"

# Pomodoro vaqt birligi (soniya) va yangilanish oralig'i — testlarda o'zgartiriladi
UNIT = 60.0
UPDATE_EVERY = 10.0


class BMIState(StatesGroup):
    weight = State()
    height = State()


class CalState(StatesGroup):
    sex = State()
    age = State()
    weight = State()
    height = State()
    activity = State()


class WaterState(StatesGroup):
    weight = State()


class SleepState(StatesGroup):
    mode = State()
    time = State()


register_basics(
    router,
    title="💪 <b>Salomatlik boti</b>",
    body=(
        "Sog'lom va unumdor kun uchun yordamchingiz:\n\n⚖️ BMI hisoblash\n🔥 Kunlik kaloriya me'yori\n"
        "💧 Suv me'yori\n😴 Uyqu hisoblagich\n🍅 Pomodoro taymer (jonli!)\n💡 Kundalik maslahat"
    ),
    help_text="📚 Menyudan bo'limni tanlang. Jarayonni to'xtatish: /cancel",
    kb=MENU,
)


def btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def parse_num(text: str | None, lo: float, hi: float) -> float | None:
    try:
        v = float((text or "").strip().replace(",", "."))
    except ValueError:
        return None
    return v if lo <= v <= hi else None


# ═════════════════ ⚖️ BMI ═════════════════

def bmi_category(bmi: float) -> str:
    if bmi < 16:
        return "🔵 Og'ir darajada kam vazn"
    if bmi < 18.5:
        return "🔵 Kam vazn"
    if bmi < 25:
        return "🟢 Normal vazn"
    if bmi < 30:
        return "🟡 Ortiqcha vazn"
    if bmi < 35:
        return "🟠 1-darajali semizlik"
    if bmi < 40:
        return "🔴 2-darajali semizlik"
    return "🔴 3-darajali semizlik"


def bmi_scale(bmi: float, upto: int = 20) -> str:
    """15 dan 40 gacha 20 ta katak; BMI joyida 🔘 belgisi."""
    pos = int(max(0, min(19, (bmi - 15) / 25 * 19)))
    cells = []
    for i in range(20):
        v = 15 + i * 25 / 19
        color = "🟦" if v < 18.5 else "🟩" if v < 25 else "🟨" if v < 30 else "🟧" if v < 35 else "🟥"
        cells.append("🔘" if i == pos else color)
    return "".join(cells[:upto])


@router.message(F.text == BTN_BMI)
async def bmi_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(BMIState.weight)
    await m.answer("⚖️ <b>BMI hisoblagich</b>\n\nVazningizni kg da yozing (masalan: <code>72.5</code>):")


@router.message(BMIState.weight, F.text)
async def bmi_weight(m: Message, state: FSMContext) -> None:
    w = parse_num(m.text, 20, 300)
    if w is None:
        await m.answer("❗ 20 dan 300 gacha son yozing (kg).")
        return
    await state.update_data(weight=w)
    await state.set_state(BMIState.height)
    await m.answer("📏 Endi bo'yingizni sm da yozing (masalan: <code>175</code>):")


@router.message(BMIState.height, F.text)
async def bmi_height(m: Message, state: FSMContext) -> None:
    h = parse_num(m.text, 100, 250)
    if h is None:
        await m.answer("❗ 100 dan 250 gacha son yozing (sm).")
        return
    w = float((await state.get_data())["weight"])
    await state.clear()
    bmi = w / (h / 100) ** 2
    lo, hi = 18.5 * (h / 100) ** 2, 24.9 * (h / 100) ** 2
    msg = await m.answer("⚖️ <b>Hisoblanmoqda...</b>")
    for k in (5, 10, 15, 20):
        await safe_edit(msg, f"⚖️ <b>Hisoblanmoqda...</b>\n\n{bmi_scale(bmi, k)}")
        await asyncio.sleep(0.35)
    await safe_edit(
        msg,
        f"⚖️ <b>Sizning BMI: {bmi:.1f}</b>\n\n{bmi_scale(bmi)}\n"
        f"<code>kam · normal · ortiqcha · semizlik</code>\n\n{bmi_category(bmi)}\n"
        f"🎯 Bo'yingiz uchun normal vazn: <b>{lo:.0f}–{hi:.0f} kg</b>{DISCLAIMER}",
    )


# ═════════════════ 🔥 KALORIYA ═════════════════

ACTIVITY = [
    ("🛋 Kam harakat", 1.2), ("🚶 Yengil (haftada 1–3 mashq)", 1.375),
    ("🏃 O'rtacha (3–5 mashq)", 1.55), ("🏋️ Yuqori (6–7 mashq)", 1.725), ("🔥 Juda yuqori", 1.9),
]


@router.message(F.text == BTN_CAL)
async def cal_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(CalState.sex)
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn("👨 Erkak", "cs:m"), btn("👩 Ayol", "cs:f")]])
    await m.answer("🔥 <b>Kunlik kaloriya me'yori</b>\n\nJinsingizni tanlang:", reply_markup=kb)


@router.callback_query(CalState.sex, F.data.startswith("cs:"))
async def cal_sex(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    sex = (call.data or "").split(":")[-1]
    if sex not in ("m", "f") or not isinstance(call.message, Message):
        return
    await state.update_data(sex=sex)
    await state.set_state(CalState.age)
    await safe_edit(call.message, f"{'👨 Erkak' if sex == 'm' else '👩 Ayol'} ✅")
    await call.message.answer("🎂 Yoshingizni yozing (10–100):")


@router.message(CalState.age, F.text)
async def cal_age(m: Message, state: FSMContext) -> None:
    v = parse_num(m.text, 10, 100)
    if v is None:
        await m.answer("❗ 10 dan 100 gacha yosh yozing.")
        return
    await state.update_data(age=int(v))
    await state.set_state(CalState.weight)
    await m.answer("⚖️ Vazningiz (kg):")


@router.message(CalState.weight, F.text)
async def cal_weight(m: Message, state: FSMContext) -> None:
    v = parse_num(m.text, 20, 300)
    if v is None:
        await m.answer("❗ 20 dan 300 gacha son yozing (kg).")
        return
    await state.update_data(weight=v)
    await state.set_state(CalState.height)
    await m.answer("📏 Bo'yingiz (sm):")


@router.message(CalState.height, F.text)
async def cal_height(m: Message, state: FSMContext) -> None:
    v = parse_num(m.text, 100, 250)
    if v is None:
        await m.answer("❗ 100 dan 250 gacha son yozing (sm).")
        return
    await state.update_data(height=v)
    await state.set_state(CalState.activity)
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn(label, f"ca:{i}")] for i, (label, _) in enumerate(ACTIVITY)])
    await m.answer("🏃 Faollik darajangizni tanlang:", reply_markup=kb)


@router.callback_query(CalState.activity, F.data.startswith("ca:"))
async def cal_activity(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    try:
        idx = int((call.data or "").split(":")[-1])
        label, factor = ACTIVITY[idx]
    except (ValueError, IndexError):
        return
    if not isinstance(call.message, Message):
        return
    d = await state.get_data()
    await state.clear()
    bmr = 10 * d["weight"] + 6.25 * d["height"] - 5 * d["age"] + (5 if d["sex"] == "m" else -161)
    tdee = bmr * factor
    await safe_edit(call.message, "🔥 <b>Hisoblanmoqda...</b>")
    for p in (30, 70, 100):
        await asyncio.sleep(0.35)
        await safe_edit(call.message, f"🔥 <b>Hisoblanmoqda...</b>\n<code>{progress_bar(p)}</code>")
    await safe_edit(
        call.message,
        f"🔥 <b>Kunlik kaloriya</b>\n<i>{label}</i>\n\n"
        f"🧬 Bazal almashinuv: <b>{bmr:.0f}</b> kkal\n"
        f"⚖️ Vaznni saqlash: <b>{tdee:.0f}</b> kkal\n"
        f"📉 Ozish uchun: <b>~{tdee * 0.85:.0f}</b> kkal\n"
        f"📈 Vazn olish uchun: <b>~{tdee * 1.10:.0f}</b> kkal{DISCLAIMER}",
    )


# ═════════════════ 💧 SUV ═════════════════

@router.message(F.text == BTN_WATER)
async def water_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(WaterState.weight)
    await m.answer("💧 <b>Suv me'yori</b>\n\nVazningizni kg da yozing:")


@router.message(WaterState.weight, F.text)
async def water_calc(m: Message, state: FSMContext) -> None:
    w = parse_num(m.text, 20, 300)
    if w is None:
        await m.answer("❗ 20 dan 300 gacha son yozing (kg).")
        return
    await state.clear()
    liters = w * 0.033
    glasses = round(liters * 1000 / 250)
    msg = await m.answer("💧 <b>Hisoblanmoqda...</b>")
    for k in range(1, min(glasses, 12) + 1, 3):
        await safe_edit(msg, "💧 <b>Hisoblanmoqda...</b>\n\n" + "🥛" * k)
        await asyncio.sleep(0.3)
    await safe_edit(
        msg,
        f"💧 <b>Kunlik suv me'yori: {liters:.1f} litr</b>\n\n≈ <b>{glasses}</b> stakan (250 ml)\n"
        f"{'🥛' * min(glasses, 16)}\n\n🏃 Mashq yoki issiq kunda +0.5–1 litr qo'shing.{DISCLAIMER}",
    )


# ═════════════════ 😴 UYQU ═════════════════

def parse_time(text: str | None) -> datetime | None:
    mt = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*", text or "")
    if not mt:
        return None
    hh, mm = int(mt.group(1)), int(mt.group(2))
    if hh > 23 or mm > 59:
        return None
    return datetime(2000, 1, 1, hh, mm)


def sleep_times(base: datetime, mode: str) -> list[tuple[int, datetime]]:
    res = []
    for cycles in (6, 5, 4, 3):
        span = timedelta(minutes=cycles * 90)
        if mode == "wake":  # uyg'onish vaqti berilgan -> qachon yotish kerak
            t = base - span - timedelta(minutes=15)
        else:  # yotish vaqti berilgan -> qachon uyg'onish kerak
            t = base + span + timedelta(minutes=15)
        res.append((cycles, t))
    return res


@router.message(F.text == BTN_SLEEP)
async def sleep_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SleepState.mode)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("⏰ Uyg'onish vaqti bo'yicha", "sl:wake")],
        [btn("🛏 Yotish vaqti bo'yicha", "sl:bed")],
    ])
    await m.answer("😴 <b>Uyqu hisoblagich</b>\n\nUyqu 90 daqiqalik sikllardan iborat. Nimani bilmoqchisiz?", reply_markup=kb)


@router.callback_query(SleepState.mode, F.data.startswith("sl:"))
async def sleep_mode(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    mode = (call.data or "").split(":")[-1]
    if mode not in ("wake", "bed") or not isinstance(call.message, Message):
        return
    await state.update_data(mode=mode)
    await state.set_state(SleepState.time)
    ask = "Soat nechada uyg'onishingiz kerak?" if mode == "wake" else "Soat nechada yotmoqchisiz?"
    await safe_edit(call.message, f"😴 {ask}\nVaqtni <code>HH:MM</code> ko'rinishida yozing (masalan: <code>06:30</code>)")


@router.message(SleepState.time, F.text)
async def sleep_calc(m: Message, state: FSMContext) -> None:
    base = parse_time(m.text)
    if base is None:
        await m.answer("❗ Vaqtni <code>HH:MM</code> ko'rinishida yozing. Masalan: <code>06:30</code>")
        return
    mode = (await state.get_data()).get("mode", "wake")
    await state.clear()
    title = "🛏 Yotish uchun eng yaxshi vaqtlar" if mode == "wake" else "⏰ Uyg'onish uchun eng yaxshi vaqtlar"
    lines = [f"😴 <b>{title}</b>\n"]
    for cycles, t in sleep_times(base, mode):
        hours = cycles * 1.5
        star = " ⭐" if cycles in (5, 6) else ""
        lines.append(f"🕐 <b>{t:%H:%M}</b> — {cycles} sikl ({hours:g} soat){star}")
    lines.append("\n<i>Uxlab qolish uchun ~15 daqiqa hisobga olingan. ⭐ — eng maqbul davomiylik.</i>")
    await m.answer("\n".join(lines))


# ═════════════════ 🍅 POMODORO ═════════════════

RUNNING: dict[int, asyncio.Task] = {}


def pomo_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("🍅 25 / 5", "pm:25:5"), btn("🍅 50 / 10", "pm:50:10")],
        [btn("🍅 15 / 3", "pm:15:3"), btn("🍅 5 / 1 (sinov)", "pm:5:1")],
    ])


def stop_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[btn("⏹ To'xtatish", "pm:stop")]])


def fmt_left(minutes_left: float) -> str:
    secs = max(0, int(minutes_left * 60 + 0.999))
    return f"{secs // 60:02d}:{secs % 60:02d}"


async def run_pomodoro(msg: Message, work: int, brk: int) -> None:
    loop = asyncio.get_running_loop()
    try:
        for icon, name, minutes in (("🍅", "Fokus", work), ("☕", "Dam olish", brk)):
            total = minutes * UNIT
            start = loop.time()
            while True:
                elapsed = loop.time() - start
                if elapsed >= total:
                    break
                await safe_edit(
                    msg,
                    f"{icon} <b>{name}</b> — <code>{fmt_left((total - elapsed) / UNIT)}</code>\n"
                    f"<code>{progress_bar(elapsed / total * 100)}</code>",
                    stop_kb(),
                )
                await asyncio.sleep(max(0.01, min(UPDATE_EVERY, total - elapsed)))
            if name == "Fokus":
                await msg.answer(f"🔔 <b>Fokus vaqti tugadi!</b> Endi {brk} daqiqa dam oling ☕")
        await safe_edit(
            msg,
            "🎉 <b>Sikl tugadi!</b>\nAjoyib ish! Yana boshlaymizmi?",
            pomo_menu_kb(),
        )
        await msg.answer("🔔 <b>Dam olish tugadi!</b> Yangi siklga tayyormisiz? 🍅")
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("Pomodoro xatosi")
    finally:
        RUNNING.pop(msg.chat.id, None)


@router.message(F.text == BTN_POMO)
async def pomo_menu(m: Message, state: FSMContext) -> None:
    await state.clear()
    await m.answer("🍅 <b>Pomodoro</b>\n\nFokus / dam olish (daqiqa):", reply_markup=pomo_menu_kb())


@router.callback_query(F.data.startswith("pm:"))
async def pomo_cb(call: CallbackQuery) -> None:
    msg = call.message
    if not isinstance(msg, Message) or not call.data:
        await call.answer()
        return
    parts = call.data.split(":")
    chat_id = msg.chat.id
    if parts[1] == "stop":
        task = RUNNING.pop(chat_id, None)
        if task:
            task.cancel()
        await call.answer("⏹ To'xtatildi")
        await safe_edit(msg, "⏹ <b>Taymer to'xtatildi.</b>", pomo_menu_kb())
        return
    try:
        work, brk = int(parts[1]), int(parts[2])
    except (ValueError, IndexError):
        await call.answer()
        return
    old = RUNNING.pop(chat_id, None)
    if old:
        old.cancel()
    await call.answer("🍅 Boshlandi!")
    task = asyncio.ensure_future(run_pomodoro(msg, work, brk))
    RUNNING[chat_id] = task


# ═════════════════ 💡 MASLAHAT ═════════════════

TIPS = [
    "💧 Ertalab turishingiz bilanoq bir stakan suv iching.",
    "🚶 Har soatda 5 daqiqa turib yurib oling — bel va ko'zlar rahmat aytadi.",
    "😴 Har kuni bir xil vaqtda yotib-turish uyqu sifatini yaxshilaydi.",
    "👀 20-20-20 qoidasi: har 20 daqiqada 20 soniya, 20 fut (~6 m) uzoqqa qarang.",
    "🥗 Har ovqatga bir hovuch sabzavot qo'shishga harakat qiling.",
    "📵 Uxlashdan 1 soat oldin ekranlarni o'chiring.",
    "🧘 Kuniga 5 daqiqa chuqur nafas olish stressni kamaytiradi.",
    "☀️ Kuniga kamida 15–20 daqiqa quyosh nurida bo'ling.",
    "🏃 Haftada kamida 150 daqiqa o'rtacha jismoniy faollik tavsiya etiladi.",
    "🍬 Shirin ichimliklar o'rniga suv yoki ko'k choy tanlang.",
    "📝 Ertasi kun rejasini kechqurun yozib qo'ying — ertalab xotirjam bo'lasiz.",
    "🦷 Tishni kuniga ikki marta yuving va ipdan foydalaning.",
]


@router.message(F.text == BTN_TIP)
async def tip(m: Message, state: FSMContext) -> None:
    await state.clear()
    msg = await m.answer("💡 <b>Maslahat tanlanmoqda...</b>")
    for _ in range(3):
        await safe_edit(msg, f"💡 <b>Maslahat tanlanmoqda...</b>\n\n{random.choice(TIPS)[:2]}")
        await asyncio.sleep(0.35)
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn("🔄 Yana maslahat", "tip:more")]])
    await safe_edit(msg, f"💡 <b>Kun maslahati</b>\n\n{random.choice(TIPS)}", kb)


@router.callback_query(F.data == "tip:more")
async def tip_more(call: CallbackQuery) -> None:
    await call.answer()
    if isinstance(call.message, Message):
        kb = InlineKeyboardMarkup(inline_keyboard=[[btn("🔄 Yana maslahat", "tip:more")]])
        await safe_edit(call.message, f"💡 <b>Kun maslahati</b>\n\n{random.choice(TIPS)}", kb)


if __name__ == "__main__":
    main_entry(router, "salomat", [
        ("start", "Botni ishga tushirish"), ("menu", "Asosiy menyu"),
        ("help", "Yordam"), ("cancel", "Bekor qilish"),
    ])
