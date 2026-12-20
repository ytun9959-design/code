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
    data[str(sid)] = {
        "name": name,
        "reason": reason,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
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

# ---------- Channel join စစ်ဆေး ----------
async def is_joined(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> bool:
    try:
        member = await context.bot.get_chat_member(CHANNEL_ID, user_id)
        return member.status not in ("left", "kicked")
    except Exception as e:
        logger.warning(f"Join check error: {e}")
        return False

# ---------- /start ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)
    if not await is_joined(context, user_id):
        kb = [
            [InlineKeyboardButton("📢 Channel Join လုပ်ရန်", url="https://t.me/Skyblue021")],
            [InlineKeyboardButton("✅ Join ပြီးပါပြီ", callback_data="check_join")]
        ]
        await update.message.reply_text(
            "⚠️ Bot ကို အသုံးပြုရန် အောက်ပါ channel ကို အရင် join ပေးပါ။",
            reply_markup=InlineKeyboardMarkup(kb)
        )
        return
    await show_main_menu(update, context)

# ---------- Join စစ်ဆေး ----------
async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    save_user(user_id)
    if not await is_joined(context, user_id):
        await query.message.reply_text("❌ Channel ကို join မလုပ်ရသေးပါ။ join ပြီးမှ ထပ်နှိပ်ပါ။")
        return
    await query.message.reply_text("✅ Join ပြီးပါပြီ။")
    await show_main_menu(update, context, from_callback=True)

# ---------- Main Menu ----------
async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, from_callback=False):
    kb = [
        [InlineKeyboardButton("💰 ငွေလိမ်ခံရခြင်း", callback_data="case_money")],
        [InlineKeyboardButton("💳 အကောင့်လိမ်ခံရခြင်း", callback_data="case_account")],
        [InlineKeyboardButton("🔒 Hack ခံရခြင်း", callback_data="case_hack")],
        [InlineKeyboardButton("🕵️ အကောင့်ခိုခံရခြင်း", callback_data="case_stolen")],
        [InlineKeyboardButton("📝 အကြောင်းကြားရန်", callback_data="report")],
        [InlineKeyboardButton("📋 Scam List (/list)", callback_data="view_scamlist")],
        [InlineKeyboardButton("✅ Not Scam List", callback_data="view_notscamlist")],
        [InlineKeyboardButton("🔍 ID ရှာဖွေရန်", callback_data="search_id")],
    ]
    text = (
        "👋 မင်္ဂလာပါ။ အောက်ပါ အမှုအခင်းများအတွက် အကြောင်းကြားနိုင်ပါတယ်:\n\n"
        "• အကောင့်လိမ်ခံရခြင်း\n• Hack ခံရခြင်း\n• အကောင့်ခိုခံရခြင်း\n• ငွေလိမ်ခံရခြင်း\n\n"
        "Commands:\n/list - Scam List\n/search <ID> - ID ရှာဖွေရန်\n/notscamlist - Not Scam List\n/stats - စာရင်းအင်း\n/help - အကူအညီ"
    )
    markup = InlineKeyboardMarkup(kb)
    if from_callback:
        await update.callback_query.message.reply_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)

# ---------- /list ----------
async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)
    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို အရင် join ပေးပါ။")
        return
    scammers = load_scammers()
    if not scammers:
        await update.message.reply_text("📋 Scam List ထဲမှာ လိမ်လည်သူ မရှိသေးပါဘူး။")
        return
    text = "📋 **Scam List (လိမ်လည်သူများ)**\n\n"
    kb = []
    for i, (sid, info) in enumerate(scammers.items(), 1):
        name = info.get("name", "Unknown")
        username = info.get("username", "")
        count = info.get("count", 1)
        last_update = info.get("last_update", "-")
        uname_str = f" (@{username})" if username else ""
        text += f"{i}. 🆔 `{sid}`\n   👤 {name}{uname_str}\n   📊 တိုင်ကြားချက်: {count} ကြိမ် | 🕐 {last_update}\n\n"
        kb.append([InlineKeyboardButton(f"❌ {name[:20]} - လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော", callback_data=f"notscam_{sid}_{user_id}")])
    text += "\n👉 လိမ်လည်သူမဟုတ်ကြောင်း ပြင်လိုသူကို အောက်က button နှိပ်ပါ။"
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

# ---------- Scam List button ----------
async def view_scamlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    scammers = load_scammers()
    if not scammers:
        await query.message.reply_text("📋 Scam List ထဲမှာ လိမ်လည်သူ မရှိသေးပါဘူး။")
        return
    text = "📋 **Scam List (လိမ်လည်သူများ)**\n\n"
    kb = []
    for i, (sid, info) in enumerate(scammers.items(), 1):
        name = info.get("name", "Unknown")
        username = info.get("username", "")
        count = info.get("count", 1)
        uname_str = f" (@{username})" if username else ""
        text += f"{i}. 🆔 `{sid}` | 👤 {name}{uname_str} | 📊 {count} ကြိမ်\n"
        kb.append([InlineKeyboardButton(f"❌ {name[:20]} - လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော", callback_data=f"notscam_{sid}_{query.from_user.id}")])
    text += "\n👉 လိမ်လည်သူမဟုတ်ကြောင်း ပြင်လိုသူကို အောက်က button နှိပ်ပါ။"
    await query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

# ---------- Not Scam List ----------
async def view_notscamlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = load_not_scammers()
    if not data:
        await query.message.reply_text("✅ Not Scam List ထဲမှာ ဘယ်သူမှ မရှိသေးပါဘူး။")
        return
    text = "✅ **လိမ်လည်သူမဟုတ်သူများ (Not Scam List)**\n\n"
    for sid, info in data.items():
        text += f"🆔 `{sid}` | 👤 {info.get('name', 'Unknown')}\n   ↳ {info.get('reason', '')} ({info.get('date', '-')})\n\n"
    await query.message.reply_text(text, parse_mode="Markdown")

# ---------- /search <ID> ----------
async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို အရင် join ပေးပါ။")
        return
    if not context.args:
        await update.message.reply_text("အသုံးပြုနည်း: /search <Telegram ID>")
        return
    target_id = context.args[0]
    scammers = load_scammers()
    notscams = load_not_scammers()
    if target_id in scammers:
        info = scammers[target_id]
        text = f"🚨 **ဤ ID သည် Scam List ထဲ ရှိပါသည်**\n\n🆔 `{target_id}`\n👤 {info.get('name', 'Unknown')}\n🔗 @{info.get('username', 'မရှိ')}\n📊 {info.get('count', 1)} ကြိမ်\n🕐 {info.get('last_update', '-')}"
        kb = [[InlineKeyboardButton("❌ လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော", callback_data=f"notscam_{target_id}_{user_id}")]]
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
    elif target_id in notscams:
        info = notscams[target_id]
        await update.message.reply_text(f"✅ **Not Scam List ထဲ ရှိပါသည်**\n\n🆔 `{target_id}`\n👤 {info.get('name', 'Unknown')}\n↳ {info.get('reason', '')}", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"🔍 ID `{target_id}` ကို မတွေ့ရှိပါ။", parse_mode="Markdown")

# ---------- /stats ----------
async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို အရင် join ပေးပါ။")
        return
    text = f"📊 **Bot စာရင်းအင်း**\n\n👥 User: {len(load_users())}\n🚨 Scam List: {len(load_scammers())} ဦး\n✅ Not Scam List: {len(load_not_scammers())} ဦး\n📝 Report: {len(load_reports())}"
    await update.message.reply_text(text, parse_mode="Markdown")

# ---------- Search button ----------
async def search_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_state[query.from_user.id] = {"step": "waiting_search_id"}
    await query.message.reply_text("🔍 ရှာဖွေလိုသော **Telegram ID** ကို ပို့ပေးပါ။\nဥပမာ: `123456789`", parse_mode="Markdown")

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

# ---------- Case Select ----------
async def case_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    save_user(user_id)
    case_map = {"case_money": "💰 ငွေလိမ်ခံရခြင်း", "case_account": "💳 အကောင့်လိမ်ခံရခြင်း", "case_hack": "🔒 Hack ခံရခြင်း", "case_stolen": "🕵️ အကောင့်ခိုခံရခြင်း"}
    user_state[user_id] = {"step": "waiting_scammer_id", "case": case_map.get(query.data, "အခြား")}
    await query.message.reply_text(f"📌 အမျိုးအစား: {user_state[user_id]['case']}\n\n🆔 **လိမ်လည်သူ၏ Telegram ID** ပို့ပါ။")

# ---------- Report Start ----------
async def report_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_state[query.from_user.id] = {"step": "waiting_scammer_id", "case": "📝 အထွေထွေ အကြောင်းကြားချက်"}
    await query.message.reply_text("🆔 **လိမ်လည်သူ၏ Telegram ID** ကို ပို့ပေးပါ။")

# ---------- Receive Message ----------
async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)
    state = user_state.get(user_id)
    if not state:
        return
    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို join မလုပ်ရသေးပါ။")
        return
    step = state.get("step")
    if step == "waiting_search_id":
        text = update.message.text.strip() if update.message.text else ""
        if not text.isdigit():
            await update.message.reply_text("❌ နံပါတ်သာ ဖြစ်ရပါမယ်။")
            return
        user_state.pop(user_id, None)
        scammers, notscams = load_scammers(), load_not_scammers()
        if text in scammers:
            info = scammers[text]
            msg = f"🚨 **Scam List ထဲ ရှိပါသည်**\n\n🆔 `{text}`\n👤 {info.get('name', 'Unknown')}\n📊 {info.get('count', 1)} ကြိမ်"
            kb = [[InlineKeyboardButton("❌ လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော", callback_data=f"notscam_{text}_{user_id}")]]
            await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
        elif text in notscams:
            await update.message.reply_text(f"✅ Not Scam List ထဲ ရှိပါသည်: {notscams[text].get('name')}")
        else:
            await update.message.reply_text(f"🔍 ID `{text}` ကို မတွေ့ရှိပါ။")
        return
    if step == "waiting_scammer_id":
        text = update.message.text.strip() if update.message.text else ""
        if not text.isdigit():
            await update.message.reply_text("❌ ID နံပါတ်သာ ဖြစ်ရပါမယ်။")
            return
        state["scammer_id"] = text
        state["step"] = "waiting_scammer_name"
        await update.message.reply_text("✅ 👤 **လိမ်လည်သူ၏ အမည် / Username** ပို့ပါ။")
        return
    if step == "waiting_scammer_name":
        text = update.message.text.strip() if update.message.text else ""
        state["scammer_name"] = text
        state["step"] = "waiting_evidence"
        await update.message.reply_text("✅ 📸 **အထောက်အထား (ပုံ/စာသား/ဗီဒီယို)** ပို့ပါ။")
        return
    if step == "waiting_evidence":
        user = update.effective_user
        scammer_id, scammer_name = state.get("scammer_id", "မရှိ"), state.get("scammer_name", "မရှိ")
        report_id = save_report({"reporter_id": user.id, "reporter_name": user.full_name, "case": state.get("case"), "scammer_id": scammer_id, "scammer_name": scammer_name, "evidence": update.message.caption or update.message.text or "ပုံ"})
        caption = f"🚨 **အကြောင်းကြားချက် #{report_id}**\n\n📌 {state.get('case')}\n🆔 `{scammer_id}`\n👤 {scammer_name}\n\n🙋 တိုင်ကြားသူ: {user.full_name} (@{user.username if user.username else 'မရှိ'})\n🆔 {user.id}\n"
        if update.message.caption or update.message.text:
            caption += f"\n📝 {update.message.caption or update.message.text}"
        if update.message.photo:
            await context.bot.send_photo(ADMIN_ID, update.message.photo[-1].file_id, caption=caption, parse_mode="Markdown")
        elif update.message.video:
            await context.bot.send_video(ADMIN_ID, update.message.video.file_id, caption=caption, parse_mode="Markdown")
        elif update.message.document:
            await context.bot.send_document(ADMIN_ID, update.message.document.file_id, caption=caption, parse_mode="Markdown")
        else:
            await context.bot.send_message(ADMIN_ID, caption, parse_mode="Markdown")
        kb = [[InlineKeyboardButton("✅ လက်ခံ", callback_data=f"approve_{user_id}_{scammer_id}"), InlineKeyboardButton("❌ ငြင်းပယ်", callback_data=f"reject_{user_id}_{scammer_id}")]]
        await context.bot.send_message(ADMIN_ID, f"Report #{report_id} အတည်ပြုပါ။", reply_markup=InlineKeyboardMarkup(kb))
        user_state.pop(user_id, None)
        await update.message.reply_text(f"✅ Report #{report_id} ပို့ပြီးပါပြီ။")

# ---------- Admin Approve/Reject Report ----------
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
        await query.message.reply_text(f"✅ အတည်ပြုပြီး။ Broadcast ပို့နေပါပြီ...")
        broadcast_msg = f"🚨 **သတိပေးချက်** 🚨\n\n⚠️ {scammer_name}\n🆔 `{scammer_id}`\n\n/list ဖြင့် စစ်ဆေးပါ။"
        for uid in load_users():
            try:
                await context.bot.send_message(uid, broadcast_msg, parse_mode="Markdown")
                await asyncio.sleep(0.05)
            except Exception:
                pass
        try:
            await context.bot.send_message(reporter_id, f"✅ ID `{scammer_id}` ကို အတည်ပြုပြီးပါပြီ။")
        except Exception:
            pass
    else:
        save_not_scammer(scammer_id, scammer_name, "Admin မှ ငြင်းပယ်ခဲ့သည်")
        await query.message.reply_text(f"❌ ငြင်းပယ်ပြီး။")
        try:
            await context.bot.send_message(reporter_id, f"❌ ID `{scammer_id}` သည် လိမ်လည်သူမဟုတ်ကြောင်း စစ်ဆေးတွေ့ရှိရပါသည်။")
        except Exception:
            pass

# ---------- Group/Channel member check ----------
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
        return
    if len(context.args) < 2:
        return await update.message.reply_text("用法: /addscam <id> <name>")
    save_scammer(context.args[0], " ".join(context.args[1:]))
    await update.message.reply_text("✅ ထည့်ပြီးပါပြီ။")

async def remove_scam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or not context.args:
        return
    await update.message.reply_text("✅ ဖယ်ရှားပြီးပါပြီ။" if remove_scammer(context.args[0]) else "❌ မရှိပါ။")

async def scamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.message.reply_text(str(load_scammers()))

async def notscamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.message.reply_text(str(load_not_scammers()))

async def mark_notscam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or not context.args:
        return
    save_not_scammer(context.args[0], "Unknown", " ".join(context.args[1:]) or "စစ်ဆေးတွေ့ရှိ")
    await update.message.reply_text("✅ Not Scam List ထည့်ပြီးပါပြီ။")

async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or not context.args:
        return
    msg = "📢 " + " ".join(context.args)
    for uid in load_users():
        try:
            await context.bot.send_message(uid, msg)
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await update.message.reply_text("✅ ပို့ပြီးပါပြီ။")

async def set_autodelete_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or not context.args:
        return
    sec = int(context.args[0])
    s = load_settings()
    s["auto_delete_alert"] = sec
    save_settings(s)
    await update.message.reply_text(f"✅ Auto-delete: {sec}s")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📖 Commands:\n/start\n/list\n/search <ID>\n/notscamlist\n/stats\n/help")

# ---------- Main ----------
def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("search", search_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("addscam", add_scam_cmd))
    app.add_handler(CommandHandler("removescam", remove_scam_cmd))
    app.add_handler(CommandHandler("scamlist", scamlist_cmd))
    app.add_handler(CommandHandler("notscamlist", notscamlist_cmd))
    app.add_handler(CommandHandler("notscam", mark_notscam_cmd))
    app.add_handler(CommandHandler("broadcast", broadcast_cmd))
    app.add_handler(CommandHandler("autodelete", set_autodelete_cmd))
    app.add_handler(CallbackQueryHandler(check_join, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(report_start, pattern="^report$"))
    app.add_handler(CallbackQueryHandler(case_select, pattern="^case_"))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern="^(approve|reject)_"))
    app.add_handler(CallbackQueryHandler(view_scamlist, pattern="^view_scamlist$"))
    app.add_handler(CallbackQueryHandler(view_notscamlist, pattern="^view_notscamlist$"))
    app.add_handler(CallbackQueryHandler(search_button, pattern="^search_id$"))
    app.add_handler(CallbackQueryHandler(notscam_button, pattern="^notscam_"))
    app.add_handler(CallbackQueryHandler(admin_confirm_notscam, pattern="^(confirmnotscam|rejectnotscam)_"))
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler((filters.PHOTO | filters.Document.ALL | filters.VIDEO | filters.TEXT) & ~filters.COMMAND, receive_message))
    print("🤖 Bot စတင်နေပါပြီ...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
