import logging
import json
import os
import asyncio
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ChatMemberHandler, filters, ContextTypes
)

# ================== SETTINGS ==================
BOT_TOKEN = "9270464168:AAHWhyH-_6PIsWCUPPdMEl-nehONyaH3Oac"
CHANNEL_ID = "@Skyblue021"
ADMIN_ID = 5617375002
USERS_FILE = "users.json"
SCAM_FILE = "scamlist.json"
NOTSCAM_FILE = "notscamlist.json"
REPORTS_FILE = "reports.json"
SETTINGS_FILE = "settings.json"
# ==============================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

user_state = {}
pending_notscam = {}

# ---------- JSON helpers ----------
def load_json(file, default):
    if os.path.exists(file):
        try:
            with open(file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_settings():
    return load_json(SETTINGS_FILE, {"auto_delete_alert": 0})

def save_settings(data):
    save_json(SETTINGS_FILE, data)

def load_users():
    data = load_json(USERS_FILE, [])
    return set(data) if isinstance(data, list) else set()

def save_user(user_id):
    users = load_users()
    if user_id not in users:
        users.add(user_id)
        save_json(USERS_FILE, list(users))

def load_scammers():
    return load_json(SCAM_FILE, {})

def save_scammer(sid, name, username=""):
    data = load_scammers()
    count = data[str(sid)].get("count", 1) + 1 if str(sid) in data else 1
    data[str(sid)] = {
        "name": name,
        "username": username,
        "count": count,
        "last_update": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    save_json(SCAM_FILE, data)

def remove_scammer(sid):
    data = load_scammers()
    if str(sid) in data:
        del data[str(sid)]
        save_json(SCAM_FILE, data)
        return True
    return False

def load_not_scammers():
    return load_json(NOTSCAM_FILE, {})

def save_not_scammer(sid, name, reason="လိမ်လည်သူမဟုတ်ကြောင်း စစ်ဆေးတွေ့ရှိ"):
    data = load_not_scammers()
    data[str(sid)] = {"name": name, "reason": reason, "date": datetime.now().strftime("%Y-%m-%d %H:%M")}
    save_json(NOTSCAM_FILE, data)
    remove_scammer(sid)

def remove_not_scammer(sid):
    data = load_not_scammers()
    if str(sid) in data:
        del data[str(sid)]
        save_json(NOTSCAM_FILE, data)
        return True
    return False

def load_reports():
    return load_json(REPORTS_FILE, [])

def save_report(report_data):
    reports = load_reports()
    report_data["id"] = len(reports) + 1
    report_data["date"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    reports.append(report_data)
    save_json(REPORTS_FILE, reports)
    return report_data["id"]

def search_reports_by_field(field, value):
    reports = load_reports()
    return [r for r in reports if str(r.get(field, "")).strip().lower() == str(value).strip().lower()]

def search_reports_by_phone(phone):
    reports = load_reports()
    phone = phone.strip()
    return [r for r in reports if phone in str(r.get("phone", "")) or phone in str(r.get("evidence", ""))]

# ---------- Channel join စစ်ဆေး (ပြင်ဆင်ပြီး) ----------
async def is_joined(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> bool:
    try:
        member = await context.bot.get_chat_member(CHANNEL_ID, user_id)
        # creator, administrator, member ဆိုရင် join ပြီးသား
        return member.status in ("creator", "administrator", "member", "restricted")
    except Exception as e:
        logger.warning(f"Join check error: {e}")
        return False

# ---------- Join မဝင်ရင် ပြမယ့် စာ + ခလုတ် ----------
async def show_join_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE, from_callback=False):
    kb = [
        [InlineKeyboardButton("📢 Channel Join လုပ်ရန်", url="https://t.me/Skyblue021")],
        [InlineKeyboardButton("✅ Join ပြီးပါပြီ", callback_data="check_join")]
    ]
    text = (
        "⚠️ Bot ကို အသုံးပြုရန် အောက်ပါ Channel ကို အရင် Join ပေးပါ။\n\n"
        "1️⃣ အောက်က '📢 Channel Join လုပ်ရန်' ကို နှိပ်ပါ\n"
        "2️⃣ Channel ထဲ ဝင်ပြီးရင် '✅ Join ပြီးပါပြီ' ကို နှိပ်ပါ"
    )
    if from_callback:
        await update.callback_query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb))
    else:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb))

# ---------- /start ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)
    if not await is_joined(context, user_id):
        await show_join_prompt(update, context)
        return
    await show_main_menu(update, context)

# ---------- Join စစ်ဆေး (button) ----------
async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    save_user(user_id)
    if not await is_joined(context, user_id):
        await query.message.reply_text(
            "❌ Channel ကို Join မလုပ်ရသေးပါ။\n"
            "Join လုပ်ပြီးမှ '✅ Join ပြီးပါပြီ' ကို ထပ်နှိပ်ပါ။"
        )
        return
    await query.message.reply_text("✅ Join ပြီးပါပြီ။")
    await show_main_menu(update, context, from_callback=True)

# ---------- Main Menu ----------
async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, from_callback=False):
    kb = [
        [InlineKeyboardButton("💰 ငွေကြေးလိမ်လည်မှု", callback_data="type_money")],
        [InlineKeyboardButton("🎮 MLBB / PUBG အကောင့်လိမ်လည်မှု", callback_data="type_game")],
        [InlineKeyboardButton("📞 KPay / Wave ဖုန်းနံပါတ်ရှာရန်", callback_data="search_phone")],
        [InlineKeyboardButton("🆔 Telegram ID ရှာရန်", callback_data="search_tg")],
        [InlineKeyboardButton("📋 လိမ်လည်သူများကို ကြည့်ရန်", callback_data="view_scamlist")],
    ]
    text = "👋 မင်္ဂလာပါ။\n\nအောက်ပါ ဝန်ဆောင်မှုများကို ရွေးချယ်နိုင်ပါသည် —"
    markup = InlineKeyboardMarkup(kb)
    if from_callback:
        await update.callback_query.message.reply_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)

# ---------- Type Select: Money ----------
async def type_money(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_state[query.from_user.id] = {"step": "waiting_scammer_username", "case": "💰 ငွေကြေးလိမ်လည်မှု"}
    await query.message.reply_text(
        "💰 **ငွေကြေးလိမ်လည်မှု တိုင်ကြားခြင်း**\n\n"
        "👤 1️⃣ **လိမ်လည်သူ၏ Telegram Username နှင့် ID** ကို အတူတကွ ပို့ပေးပါ။\n\n"
        "📌 ဥပမာ: `@knllkk21 1283773`\n"
        "_(ID ကို @userinfobot ကနေ ယူပါ)_",
        parse_mode="Markdown"
    )

# ---------- Type Select: Game ----------
async def type_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_state[query.from_user.id] = {"step": "waiting_scammer_username", "case": "🎮 MLBB/PUBG အကောင့်လိမ်လည်မှု"}
    await query.message.reply_text(
        "🎮 **MLBB / PUBG အကောင့်လိမ်လည်မှု တိုင်ကြားခြင်း**\n\n"
        "👤 1️⃣ **လိမ်လည်သူ၏ Telegram Username နှင့် ID** ကို အတူတကွ ပို့ပေးပါ။\n\n"
        "📌 ဥပမာ: `@knllkk21 1283773`\n"
        "_(ID ကို @userinfobot ကနေ ယူပါ)_",
        parse_mode="Markdown"
    )

# ---------- View Scam List ----------
async def view_scamlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    scammers = load_scammers()
    if not scammers:
        await query.message.reply_text("📋 လိမ်လည်သူ စာရင်း မရှိသေးပါဘူး။")
        return
    text = "📋 **လိမ်လည်သူများ စာရင်း**\n\n"
    kb = []
    for sid, info in scammers.items():
        name = info.get("name", "Unknown")
        count = info.get("count", 1)
        text += f"🆔 `{sid}` | 👤 {name} | 📊 {count} ကြိမ်\n"
        kb.append([InlineKeyboardButton(f"👤 {name}", callback_data=f"scam_detail_{sid}")])
    await query.message.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

# ---------- Scammer Detail ----------
async def scam_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    sid = query.data.replace("scam_detail_", "")
    reports = search_reports_by_field("scammer_id", sid)
    if not reports:
        await query.message.reply_text("❌ ဒီလိမ်လည်သူအတွက် အသေးစိတ် မတွေ့ရှိပါ။")
        return
    text = f"🚨 **လိမ်လည်သူ ID `{sid}` အသေးစိတ်**\n\n"
    for r in reports:
        text += (
            f"📅 ရက်စွဲ: {r.get('date', '-')}\n"
            f"📌 အမျိုးအစား: {r.get('case', '-')}\n"
            f"👤 လိမ်လည်သူ: {r.get('scammer_name', '-')}\n"
            f"🆔 Telegram ID: `{r.get('scammer_id', '-')}`\n"
            f"📞 ဖုန်း: {r.get('phone', '-')}\n"
            f"🎮 Game ID: {r.get('game_id', '-')}\n"
            f"📝 အထောက်အထား: {r.get('evidence', '-')}\n"
            f"🙋 တိုင်ကြားသူ: {r.get('reporter_name', '-')} ({r.get('reporter_id', '-')})\n"
            f"──────────────\n"
        )
    await query.message.reply_text(text, parse_mode="Markdown")

# ---------- Search Phone ----------
async def search_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_state[query.from_user.id] = {"step": "waiting_search_phone"}
    await query.message.reply_text("📞 ရှာဖွေလိုသော **KPay / Wave ဖုန်းနံပါတ်** ကို ပို့ပေးပါ။\nဥပမာ: `09123456789`")

# ---------- Search Telegram ID ----------
async def search_tg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_state[query.from_user.id] = {"step": "waiting_search_tg"}
    await query.message.reply_text("🆔 ရှာဖွေလိုသော **Telegram ID** ကို ပို့ပေးပါ။\nဥပမာ: `123456789`")
# ---------- Not Scam button (user) ----------
async def notscam_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split("_")
    if len(parts) < 3:
        return
    target_id = parts[1]
    reporter_id = int(parts[2])
    reporter = query.from_user
    if reporter.id != reporter_id:
        await query.message.reply_text("⛔ သင်က ဒီ button ကို နှိပ်လို့ မရပါ။")
        return
    scammers = load_scammers()
    if target_id not in scammers:
        await query.message.reply_text("❌ ဒီ ID က Scam List ထဲ မရှိတော့ပါ။")
        return
    scammer_name = scammers[target_id].get("name", "Unknown")
    pending_notscam[target_id] = {
        "reporter_id": reporter.id,
        "reporter_name": reporter.full_name,
        "reporter_username": reporter.username or "မရှိ",
        "scammer_name": scammer_name,
    }
    await query.message.reply_text(f"📨 သင့်တိုင်ကြားချက်ကို Admin ဆီ ပို့လိုက်ပါပြီ။\nID: `{target_id}` ({scammer_name})", parse_mode="Markdown")
    kb = [[InlineKeyboardButton("✅ လိမ်လည်သူမဟုတ်ကြောင်း အတည်ပြု", callback_data=f"confirmnotscam_{target_id}"),
           InlineKeyboardButton("❌ ငြင်းပယ်", callback_data=f"rejectnotscam_{target_id}")]]
    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"🔔 **လိမ်လည်သူမဟုတ်ကြောင်း တိုင်ကြားချက်**\n\n🆔 `{target_id}`\n👤 {scammer_name}\n\n🙋 တိုင်ကြားသူ:\n👤 {reporter.full_name}\n🔗 @{reporter.username if reporter.username else 'မရှိ'}\n🆔 {reporter.id}",
            reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown"
        )
    except Exception as e:
        logger.warning(f"Admin notify error: {e}")

# ---------- Admin Confirm/Reject Not Scam ----------
async def admin_confirm_notscam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    parts = query.data.split("_")
    action = parts[0]
    target_id = parts[1]
    info = pending_notscam.get(target_id)
    if not info:
        await query.message.reply_text("❌ ဒီတောင်းဆိုချက် မရှိတော့ပါ။")
        return
    reporter_id = info["reporter_id"]
    scammer_name = info["scammer_name"]
    if action == "confirmnotscam":
        save_not_scammer(target_id, scammer_name, "အသုံးပြုသူ တိုင်ကြားချက်အရ လိမ်လည်သူမဟုတ်ကြောင်း အတည်ပြု")
        pending_notscam.pop(target_id, None)
        await query.message.reply_text(f"✅ ID `{target_id}` ကို Scam List ထဲကနေ ဖယ်ရှားပြီးပါပြီ။", parse_mode="Markdown")
        try:
            await context.bot.send_message(chat_id=reporter_id, text=f"✅ ID `{target_id}` ကို Scam List ထဲကနေ ဖယ်ရှားပြီးပါပြီ။ ကျေးဇူးတင်ပါတယ်။", parse_mode="Markdown")
        except Exception:
            pass
    else:
        pending_notscam.pop(target_id, None)
        await query.message.reply_text(f"❌ ငြင်းပယ်ပြီးပါပြီ။ ID `{target_id}` ကို Scam List ထဲမှာ ဆက်ထားပါမယ်။", parse_mode="Markdown")
        try:
            await context.bot.send_message(chat_id=reporter_id, text=f"❌ ငြင်းပယ်လိုက်ပါသည်။ ID `{target_id}` သည် လိမ်လည်သူအဖြစ် ဆက်လက်သတ်မှတ်ထားပါသည်။", parse_mode="Markdown")
        except Exception:
            pass

# ---------- Receive Message ----------
async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)
    state = user_state.get(user_id)
    if not state:
        return
    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို Join မလုပ်ရသေးပါ။ Join ပြီးမှ ထပ်ပို့ပါ။")
        return
    step = state.get("step")

    # --- Search TG ID ---
    if step == "waiting_search_tg":
        text = update.message.text.strip() if update.message.text else ""
        if not text.isdigit():
            await update.message.reply_text("❌ ID နံပါတ်သာ ဖြစ်ရပါမယ်။")
            return
        user_state.pop(user_id, None)
        reports = search_reports_by_field("scammer_id", text)
        if not reports:
            await update.message.reply_text(f"🔍 ID `{text}` ကို လိမ်လည်သူ စာရင်းထဲ မတွေ့ရှိပါ။", parse_mode="Markdown")
            return
        text_out = f"🚨 **Telegram ID `{text}` ၏ အချက်အလက်များ**\n\n"
        for r in reports:
            text_out += (
                f"📅 ရက်စွဲ: {r.get('date', '-')}\n"
                f"📌 အမျိုးအစား: {r.get('case', '-')}\n"
                f"👤 လိမ်လည်သူ: {r.get('scammer_name', '-')}\n"
                f"🆔 Telegram ID: `{r.get('scammer_id', '-')}`\n"
                f"📞 ဖုန်း: {r.get('phone', '-')}\n"
                f"🎮 Game ID: {r.get('game_id', '-')}\n"
                f"📝 အထောက်အထား: {r.get('evidence', '-')}\n"
                f"──────────────\n"
            )
        await update.message.reply_text(text_out, parse_mode="Markdown")
        return

    # --- Search Phone ---
    if step == "waiting_search_phone":
        text = update.message.text.strip() if update.message.text else ""
        if not text:
            return
        user_state.pop(user_id, None)
        reports = search_reports_by_phone(text)
        if not reports:
            await update.message.reply_text(f"🔍 ဖုန်းနံပါတ် `{text}` ကို လိမ်လည်သူ စာရင်းထဲ မတွေ့ရှိပါ။", parse_mode="Markdown")
            return
        text_out = f"📞 **ဖုန်းနံပါတ် `{text}` ၏ အချက်အလက်များ**\n\n"
        for r in reports:
            text_out += (
                f"📅 ရက်စွဲ: {r.get('date', '-')}\n"
                f"📌 အမျိုးအစား: {r.get('case', '-')}\n"
                f"👤 လိမ်လည်သူ: {r.get('scammer_name', '-')}\n"
                f"🆔 Telegram ID: `{r.get('scammer_id', '-')}`\n"
                f"📞 ဖုန်း: {r.get('phone', '-')}\n"
                f"📝 အထောက်အထား: {r.get('evidence', '-')}\n"
                f"──────────────\n"
            )
        await update.message.reply_text(text_out, parse_mode="Markdown")
        return

    # --- Scammer Username + ID ---
    if step == "waiting_scammer_username":
        raw = update.message.text.strip() if update.message.text else ""
        if not raw:
            await update.message.reply_text("❌ Username နှင့် ID ထည့်ပေးပါ။")
            return

        tokens = raw.split()
        username = ""
        tg_id = ""
        for t in tokens:
            if t.startswith("@"):
                username = t.lstrip("@")
            elif not t.isdigit() and len(t) > 2:
                username = t
            elif t.isdigit():
                tg_id = t

        if not username or not tg_id:
            await update.message.reply_text(
                "❌ ပုံစံမမှန်ပါ။\n"
                "Username နှင့် ID ကို အတူတကွ ပို့ပါ။\n"
                "ဥပမာ: `@knllkk21 1283773`"
            )
            return

        state["scammer_username"] = username
        state["scammer_id"] = tg_id
        state["scammer_name"] = f"@{username}"
        state["step"] = "waiting_evidence"
        await update.message.reply_text(
            f"✅ လက်ခံပြီးပါပြီ။\n👤 `@{username}`\n🆔 `{tg_id}`\n\n"
            "📸 2️⃣ **သက်သေအဖြစ် ပြောထားတဲ့စာ သို့မဟုတ် ငွေလွှဲထားတဲ့ ပြေစာ** ပို့ပါ။",
            parse_mode="Markdown"
        )
        return

    # --- Evidence ---
    if step == "waiting_evidence":
        state["evidence"] = update.message.caption or update.message.text or "ပုံ/ဖိုင်"
        state["step"] = "waiting_phone"
        await update.message.reply_text(
            "✅ 3️⃣ **လိမ်လည်သူ၏ KPay / Wave Pay Name နှင့် ဖုန်းနံပါတ်** ပို့ပေးပါ။"
        )
        return

    # --- Phone + KPay Name ---
    if step == "waiting_phone":
        state["phone"] = update.message.text.strip() if update.message.text else ""
        if state.get("case", "").startswith("🎮"):
            state["step"] = "waiting_game_id"
            await update.message.reply_text(
                "✅ 4️⃣ **အလိမ်ခံရသော PUBG / Mobile Legends ID နှင့် နာမည်** ပို့ပေးပါ။"
            )
        else:
            await finalize_report(update, context, user_id, state)
        return

    # --- Game ID ---
    if step == "waiting_game_id":
        state["game_id"] = update.message.text.strip() if update.message.text else ""
        await finalize_report(update, context, user_id, state)
        return

# ---------- Finalize Report ----------
async def finalize_report(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id, state):
    user = update.effective_user
    report_id = save_report({
        "reporter_id": user.id,
        "reporter_name": user.full_name,
        "case": state.get("case"),
        "scammer_username": state.get("scammer_username", ""),
        "scammer_name": state.get("scammer_name", state.get("scammer_username", "")),
        "scammer_id": state.get("scammer_id", ""),
        "evidence": state.get("evidence"),
        "phone": state.get("phone"),
        "game_id": state.get("game_id", ""),
    })
    await update.message.reply_text(f"✅ တိုင်ကြားချက် (#{report_id}) ကို သိမ်းဆည်းပြီးပါပြီ။ Admin စစ်ဆေးပြီးပါက အကြောင်းကြားပါမယ်။")

    admin_text = (
        f"🚨 **တိုင်ကြားချက် အသစ် #{report_id}**\n\n"
        f"📌 အမျိုးအစား: {state.get('case')}\n"
        f"👤 လိမ်လည်သူ Username: `@{state.get('scammer_username', '-')}`\n"
        f"🆔 လိမ်လည်သူ Telegram ID: `{state.get('scammer_id', '-')}`\n"
        f"📞 ဖုန်း: {state.get('phone', '-')}\n"
        f"🎮 Game ID: {state.get('game_id', '-')}\n"
        f"📝 အထောက်အထား: {state.get('evidence')}\n"
        f"🙋 တိုင်ကြားသူ: {user.full_name} ({user.id})"
    )
    kb = [[
        InlineKeyboardButton("✅ လက်ခံ (Scammer)", callback_data=f"approve_{user_id}_{state.get('scammer_id')}"),
        InlineKeyboardButton("❌ ငြင်းပယ်", callback_data=f"reject_{user_id}_{state.get('scammer_id')}")
    ]]
    await context.bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
    user_state.pop(user_id, None)

# ---------- Admin Approve/Reject (Broadcast) ----------
async def admin_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID:
        return
    parts = query.data.split("_")
    action, reporter_id, scammer_id = parts[0], int(parts[1]), parts[2]
    scammer_name = load_scammers().get(str(scammer_id), {}).get("name", "Unknown")

    if action == "approve":
        save_scammer(scammer_id, scammer_name)
        remove_not_scammer(scammer_id)
        await query.message.reply_text("✅ အတည်ပြုပြီး။ User အားလုံးထံ Broadcast ပို့နေပါပြီ...")

        broadcast_msg = (
            "🚨 **သတိပေးချက် (Scam Alert)** 🚨\n\n"
            f"⚠️ လိမ်လည်သူ: {scammer_name}\n"
            f"🆔 Telegram ID: `{scammer_id}`\n\n"
            "အသေးစိတ်ကို Bot Menu မှ 'လိမ်လည်သူများကို ကြည့်ရန်' ကို နှိပ်ပြီး စစ်ဆေးနိုင်ပါသည်။"
        )
        success = 0
        for uid in load_users():
            try:
                await context.bot.send_message(uid, broadcast_msg, parse_mode="Markdown")
                success += 1
                await asyncio.sleep(0.05)
            except Exception:
                pass
        await query.message.reply_text(f"📢 Broadcast ပို့ပြီးပါပြီ။ (အောင်မြင်သူ: {success} ဦး)")
        try:
            await context.bot.send_message(
                reporter_id,
                f"✅ သင့်တိုင်ကြားချက်ကို အတည်ပြုပြီးပါပြီ။\n🆔 `{scammer_id}` ကို Scam List ထဲ ထည့်ပြီးပါပြီ။",
                parse_mode="Markdown"
            )
        except Exception:
            pass
    else:
        save_not_scammer(scammer_id, scammer_name, "Admin မှ ငြင်းပယ်ခဲ့သည်")
        await query.message.reply_text("❌ ငြင်းပယ်ပြီးပါပြီ။")
        try:
            await context.bot.send_message(
                reporter_id,
                f"❌ သင့်တိုင်ကြားချက်ကို ငြင်းပယ်လိုက်ပါသည်။\n🆔 `{scammer_id}` သည် လိမ်လည်သူမဟုတ်ကြောင်း စစ်ဆေးတွေ့ရှိရပါသည်။",
                parse_mode="Markdown"
            )
        except Exception:
            pass

# ---------- Chat member check ----------
async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm or cm.new_chat_member.status not in ("member", "administrator", "creator"):
        return
    user, chat = cm.new_chat_member.user, cm.chat
    scammers = load_scammers()
    if str(user.id) in scammers:
        alert = f"🚨 **Scam Alert** 🚨\n\n⚠️ လိမ်လည်သူ {user.full_name} (@{user.username or 'မရှိ'})\n🆔 `{user.id}` ဝင်လာပါသည်။"
        try:
            sent = await context.bot.send_message(chat.id, alert, parse_mode="Markdown")
            delay = load_settings().get("auto_delete_alert", 0)
            if delay > 0:
                await asyncio.sleep(delay)
                await context.bot.delete_message(chat.id, sent.message_id)
        except Exception:
            pass

# ---------- Admin Commands ----------
async def add_scam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if len(context.args) < 2:
        return await update.message.reply_text("⚠️ အသုံးပြုနည်း: /addscam <id> <name>")
    save_scammer(context.args[0], " ".join(context.args[1:]))
    await update.message.reply_text("✅ ထည့်ပြီးပါပြီ။")

async def remove_scam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if not context.args:
        return
    await update.message.reply_text("✅ ဖယ်ရှားပြီးပါပြီ။" if remove_scammer(context.args[0]) else "❌ မရှိပါ။")

async def scamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    await update.message.reply_text(str(load_scammers()))

async def notscamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    await update.message.reply_text(str(load_not_scammers()))

async def mark_notscam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if not context.args:
        return
    save_not_scammer(context.args[0], "Unknown", " ".join(context.args[1:]) or "စစ်ဆေးတွေ့ရှိ")
    await update.message.reply_text("✅ Not Scam List ထည့်ပြီးပါပြီ။")

async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if not context.args:
        return
    msg = "📢 " + " ".join(context.args)
    for uid in load_users():
        try:
            await context.bot.send_message(uid, msg)
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await update.message.reply_text("✅ ပို့ပြီးပါပြီ။")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    await update.message.reply_text(
        "📖 **Admin Commands**\n\n"
        "🔹 /addscam <id> <name>\n"
        "🔹 /removescam <id>\n"
        "🔹 /notscam <id> [reason]\n"
        "🔹 /broadcast <msg>\n"
        "🔹 /stats\n"
        "🔹 /list\n"
        "🔹 /search <ID>"
    )

async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    await update.message.reply_text(
        f"📊 **Bot စာရင်းအင်း**\n\n"
        f"👥 User: {len(load_users())}\n"
        f"🚨 Scam List: {len(load_scammers())} ဦး\n"
        f"✅ Not Scam List: {len(load_not_scammers())} ဦး\n"
        f"📝 Report: {len(load_reports())}"
    )

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    reports = load_reports()
    await update.message.reply_text(f"📝 စုစုပေါင်း Report: {len(reports)}")

# ---------- Main ----------
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("addscam", add_scam_cmd))
    app.add_handler(CommandHandler("removescam", remove_scam_cmd))
    app.add_handler(CommandHandler("scamlist", scamlist_cmd))
    app.add_handler(CommandHandler("notscamlist", notscamlist_cmd))
    app.add_handler(CommandHandler("notscam", mark_notscam_cmd))
    app.add_handler(CommandHandler("broadcast", broadcast_cmd))

    app.add_handler(CallbackQueryHandler(check_join, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(type_money, pattern="^type_money$"))
    app.add_handler(CallbackQueryHandler(type_game, pattern="^type_game$"))
    app.add_handler(CallbackQueryHandler(search_phone, pattern="^search_phone$"))
    app.add_handler(CallbackQueryHandler(search_tg, pattern="^search_tg$"))
    app.add_handler(CallbackQueryHandler(view_scamlist, pattern="^view_scamlist$"))
    app.add_handler(CallbackQueryHandler(scam_detail, pattern="^scam_detail_"))
    app.add_handler(CallbackQueryHandler(notscam_button, pattern="^notscam_"))
    app.add_handler(CallbackQueryHandler(admin_confirm_notscam, pattern="^(confirmnotscam|rejectnotscam)_"))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern="^(approve|reject)_"))

    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler(
        (filters.PHOTO | filters.Document.ALL | filters.VIDEO | filters.TEXT) & ~filters.COMMAND,
        receive_message
    ))

    print("🤖 Bot စတင်နေပါပြီ...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
