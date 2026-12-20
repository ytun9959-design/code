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

user_state = {}          # {user_id: {"step": "...", ...}}
pending_notscam = {}     # {target_id: {...}}
pending_reports = {}     # {report_id: {...}}
report_counter = {"id": 0}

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
    return load_json(SETTINGS_FILE, {"auto_delete_alert": 0, "cooldown_seconds": 10})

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
    if str(sid) in data:
        # Count existing reports
        count = data[str(sid)].get("count", 1) + 1
        data[str(sid)] = {
            "name": name,
            "username": username,
            "count": count,
            "last_update": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
    else:
        data[str(sid)] = {
            "name": name,
            "username": username,
            "count": 1,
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
    report_counter["id"] = len(reports) + 1
    report_data["id"] = report_counter["id"]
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
        "• အကောင့်လိမ်ခံရခြင်း\n"
        "• Hack ခံရခြင်း\n"
        "• အကောင့်ခိုခံရခြင်း\n"
        "• ငွေလိမ်ခံရခြင်း\n\n"
        "Commands:\n"
        "/list - Scam List\n"
        "/search <ID> - ID ရှာဖွေရန်\n"
        "/notscamlist - Not Scam List\n"
        "/stats - စာရင်းအင်း"
    )
    markup = InlineKeyboardMarkup(kb)
    if from_callback:
        await update.callback_query.message.reply_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)

# ---------- /list (with report count + Not-Scam button) ----------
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
        text += (
            f"{i}. 🆔 `{sid}`\n"
            f"   👤 {name}{uname_str}\n"
            f"   📊 တိုင်ကြားချက်: {count} ကြိမ် | 🕐 {last_update}\n\n"
        )
        kb.append([
            InlineKeyboardButton(
                f"❌ {name[:20]} - လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော",
                callback_data=f"notscam_{sid}_{user_id}"
            )
        ])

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
        kb.append([
            InlineKeyboardButton(
                f"❌ {name[:20]} - လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော",
                callback_data=f"notscam_{sid}_{query.from_user.id}"
            )
        ])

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
        name = info.get("name", "Unknown")
        reason = info.get("reason", "")
        date = info.get("date", "-")
        text += f"🆔 `{sid}` | 👤 {name}\n   ↳ {reason} ({date})\n\n"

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
        text = (
            f"🚨 **ဤ ID သည် Scam List ထဲ ရှိပါသည်**\n\n"
            f"🆔 ID: `{target_id}`\n"
            f"👤 အမည်: {info.get('name', 'Unknown')}\n"
            f"🔗 Username: @{info.get('username', 'မရှိ')}\n"
            f"📊 တိုင်ကြားချက် အရေအတွက်: {info.get('count', 1)} ကြိမ်\n"
            f"🕐 နောက်ဆုံးပြင်ဆင်ချိန်: {info.get('last_update', '-')}"
        )
        kb = [[InlineKeyboardButton("❌ လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော",
                                    callback_data=f"notscam_{target_id}_{user_id}")]]
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

    elif target_id in notscams:
        info = notscams[target_id]
        await update.message.reply_text(
            f"✅ **ဤ ID သည် Not Scam List ထဲ ရှိပါသည်**\n\n"
            f"🆔 ID: `{target_id}`\n"
            f"👤 အမည်: {info.get('name', 'Unknown')}\n"
            f"↳ {info.get('reason', '')}\n"
            f"🕐 {info.get('date', '-')}",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            f"🔍 ID `{target_id}` ကို Scam List/Not Scam List ထဲ မတွေ့ရှိပါ။",
            parse_mode="Markdown"
        )

# ---------- /stats ----------
async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို အရင် join ပေးပါ။")
        return

    scammers = load_scammers()
    notscams = load_not_scammers()
    users = load_users()
    reports = load_reports()

    text = (
        "📊 **Bot စာရင်းအင်း**\n\n"
        f"👥 User စုစုပေါင်း: {len(users)}\n"
        f"🚨 Scam List: {len(scammers)} ဦး\n"
        f"✅ Not Scam List: {len(notscams)} ဦး\n"
        f"📝 Report စုစုပေါင်း: {len(reports)}\n"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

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

    info = scammers[target_id]
    scammer_name = info.get("name", "Unknown")

    pending_notscam[target_id] = {
        "reporter_id": reporter.id,
        "reporter_name": reporter.full_name,
        "reporter_username": reporter.username or "မရှိ",
        "scammer_name": scammer_name,
    }

    await query.message.reply_text(
        f"📨 သင့်တိုင်ကြားချက်ကို Admin ဆီ ပို့လိုက်ပါပြီ။\n"
        f"ID: `{target_id}` ({scammer_name})",
        parse_mode="Markdown"
    )

    kb = [[
        InlineKeyboardButton("✅ လိမ်လည်သူမဟုတ်ကြောင်း အတည်ပြု", callback_data=f"confirmnotscam_{target_id}"),
        InlineKeyboardButton("❌ ငြင်းပယ်", callback_data=f"rejectnotscam_{target_id}")
    ]]
    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                f"🔔 **လိမ်လည်သူမဟုတ်ကြောင်း တိုင်ကြားချက်**\n\n"
                f"🆔 ID: `{target_id}`\n"
                f"👤 လိမ်လည်သူဟု သတ်မှတ်ထားသူ: {scammer_name}\n\n"
                f"🙋 တိုင်ကြားသူ:\n"
                f"👤 {reporter.full_name}\n"
                f"🔗 @{reporter.username if reporter.username else 'မရှိ'}\n"
                f"🆔 {reporter.id}"
            ),
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode="Markdown"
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

        await query.message.reply_text(
            f"✅ အတည်ပြုပြီးပါပြီ။\nID `{target_id}` ကို Scam List ထဲကနေ ဖယ်ရှားပြီးပါပြီ။",
            parse_mode="Markdown"
        )

        try:
            await context.bot.send_message(
                chat_id=reporter_id,
                text=f"✅ ID `{target_id}` ကို Scam List ထဲကနေ ဖယ်ရှားပြီးပါပြီ။ ကျေးဇူးတင်ပါတယ်။",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    else:
        pending_notscam.pop(target_id, None)
        await query.message.reply_text(
            f"❌ ငြင်းပယ်ပြီးပါပြီ။ ID `{target_id}` ကို Scam List ထဲမှာ ဆက်ထားပါမယ်။",
            parse_mode="Markdown"
        )

        try:
            await context.bot.send_message(
                chat_id=reporter_id,
                text=f"❌ သင့်တိုင်ကြားချက်ကို ငြင်းပယ်လိုက်ပါသည်။ ID `{target_id}` သည် လိမ်လည်သူအဖြစ် ဆက်လက်သတ်မှတ်ထားပါသည်။",
                parse_mode="Markdown"
            )
        except Exception:
            pass

# ---------- Case Select ----------
async def case_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    save_user(user_id)

    case_map = {
        "case_money": "💰 ငွေလိမ်ခံရခြင်း",
        "case_account": "💳 အကောင့်လိမ်ခံရခြင်း",
        "case_hack": "🔒 Hack ခံရခြင်း",
        "case_stolen": "🕵️ အကောင့်ခိုခံရခြင်း",
    }
    case_name = case_map.get(query.data, "အခြား")

    user_state[user_id] = {"step": "waiting_scammer_id", "case": case_name}

    await query.message.reply_text(
        f"📌 ရွေးချယ်ထားသည့် အမျိုးအစား: {case_name}\n\n"
        "🆔 ကျေးဇူးပြု၍ **လိမ်လည်သူ၏ Telegram ID (နံပါတ်)** ကို ပို့ပေးပါ။\n"
        "ဥပမာ: `123456789`"
    )

# ---------- Report Start ----------
async def report_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    save_user(user_id)

    user_state[user_id] = {"step": "waiting_scammer_id", "case": "📝 အထွေထွေ အကြောင်းကြားချက်"}

    await query.message.reply_text(
        "🆔 ကျေးဇူးပြု၍ **လိမ်လည်သူ၏ Telegram ID (နံပါတ်)** ကို ပို့ပေးပါ။\n"
        "ဥပမာ: `123456789`"
    )

# ---------- Search button ----------
async def search_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_state[user_id] = {"step": "waiting_search_id"}
    await query.message.reply_text(
        "🔍 ရှာဖွေလိုသော **Telegram ID** ကို ပို့ပေးပါ။\nဥပမာ: `123456789`"
    )

# ---------- Receive Message ----------
async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)

    state = user_state.get(user_id)
    if not state:
        return

    if not await is_joined(context, user_id):
        await update.message.reply_text("⚠️ Channel ကို join မလုပ်ရသေးပါ။ join ပြီးမှ ထပ်ပို့ပါ။")
        return

    step = state.get("step")

    # Search flow
    if step == "waiting_search_id":
        text = update.message.text.strip() if update.message.text else ""
        if not text.isdigit():
            await update.message.reply_text("❌ ID သည် နံပါတ်သာ ဖြစ်ရပါမယ်။")
            return
        user_state.pop(user_id, None)

        scammers = load_scammers()
        notscams = load_not_scammers()

        if text in scammers:
            info = scammers[text]
            msg = (
                f"🚨 **ဤ ID သည် Scam List ထဲ ရှိပါသည်**\n\n"
                f"🆔 `{text}`\n"
                f"👤 {info.get('name', 'Unknown')}\n"
                f"📊 တိုင်ကြားချက်: {info.get('count', 1)} ကြိမ်\n"
                f"🕐 {info.get('last_update', '-')}"
            )
            kb = [[InlineKeyboardButton("❌ လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော",
                                        callback_data=f"notscam_{text}_{user_id}")]]
            await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
        elif text in notscams:
            info = notscams[text]
            await update.message.reply_text(
                f"✅ **Not Scam List ထဲ ရှိပါသည်**\n\n"
                f"🆔 `{text}`\n👤 {info.get('name', 'Unknown')}\n↳ {info.get('reason', '')}",
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(f"🔍 ID `{text}` ကို မတွေ့ရှိပါ။", parse_mode="Markdown")
        return

    # Scammer ID
    if step == "waiting_scammer_id":
        text = update.message.text.strip() if update.message.text else ""
        if not text.isdigit():
            await update.message.reply_text("❌ ID သည် နံပါတ်သာ ဖြစ်ရပါမယ်။ ထပ်ပို့ပါ။")
            return
        state["scammer_id"] = text
        state["step"] = "waiting_scammer_name"
        await update.message.reply_text(
            "✅ ID လက်ခံပြီးပါပြီ။\n\n"
          if not await is_joined(context, user_id):
            await update.message.reply_text("⚠️ Channel ကို join မလုပ်ရသေးပါ။ join ပြီးမှ ထပ်ပို့ပါ။")
            return

        step = state.get("step")

        # Search flow
        if step == "waiting_search_id":
            text = update.message.text.strip() if update.message.text else ""
            if not text.isdigit():
                await update.message.reply_text("❌ ID သည် နံပါတ်သာ ဖြစ်ရပါမယ်။")
                return
            user_state.pop(user_id, None)

            scammers = load_scammers()
            notscams = load_not_scammers()

            if text in scammers:
                info = scammers[text]
                msg = (
                    f"🚨 **ဤ ID သည် Scam List ထဲ ရှိပါသည်**\n\n"
                    f"🆔 `{text}`\n"
                    f"👤 {info.get('name', 'Unknown')}\n"
                    f"📊 တိုင်ကြားချက်: {info.get('count', 1)} ကြိမ်\n"
                    f"🕐 {info.get('last_update', '-')}"
                )
                kb = [[InlineKeyboardButton("❌ လိမ်လည်သူမဟုတ်ကြောင်း ပြန်ပြော",
                                            callback_data=f"notscam_{text}_{user_id}")]]
                await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))
            elif text in notscams:
                info = notscams[text]
                await update.message.reply_text(
                    f"✅ **Not Scam List ထဲ ရှိပါသည်**\n\n"
                    f"🆔 `{text}`\n👤 {info.get('name', 'Unknown')}\n↳ {info.get('reason', '')}",
                    parse_mode="Markdown"
                )
            else:
                await update.message.reply_text(f"🔍 ID `{text}` ကို မတွေ့ရှိပါ။", parse_mode="Markdown")
            return

        # Scammer ID
        if step == "waiting_scammer_id":
            text = update.message.text.strip() if update.message.text else ""
            if not text.isdigit():
                await update.message.reply_text("❌ ID သည် နံပါတ်သာ ဖြစ်ရပါမယ်။ ထပ်ပို့ပါ။")
                return
            state["scammer_id"] = text
            state["step"] = "waiting_scammer_name"
            await update.message.reply_text(
                "✅ ID လက်ခံပြီးပါပြီ။\n\n"
                "👤 ယခု **လိမ်လည်သူ၏ အမည် / Username** ကို ပို့ပေးပါ။\n"
                "ဥပမာ: `Ko Aung (@ko_aung)`"
            )
            return

        # Scammer Name
        if step == "waiting_scammer_name":
            text = update.message.text.strip() if update.message.text else ""
            if not text:
                await update.message.reply_text("❌ အမည် ထည့်ပေးပါ။")
                return
            state["scammer_name"] = text
            state["step"] = "waiting_evidence"
            await update.message.reply_text(
                "✅ အမည် လက်ခံပြီးပါပြီ။\n\n"
                "📸 ယခု **အထောက်အထား (Screenshot ပုံ / စာသား / ဗီဒီယို)** ကို ပို့ပေးပါ။\n"
                "လိမ်လည်ခံရသည့် အချက်အလက် အသေးစိတ်ကိုလည်း ထည့်ရေးပေးပါ။"
            )
            return

        # Evidence
        if step == "waiting_evidence":
            user = update.effective_user
            case_name = state.get("case", "အခြား")
            scammer_id = state.get("scammer_id", "မရှိ")
            scammer_name = state.get("scammer_name", "မရှိ")

            # Save report to DB
            report_id = save_report({
                "reporter_id": user.id,
                "reporter_name": user.full_name,
                "case": case_name,
                "scammer_id": scammer_id,
                "scammer_name": scammer_name,
                "evidence": update.message.caption or update.message.text or "ပုံ/ဖိုင်",
            })

            caption = (
                f"🚨 **အကြောင်းကြားချက် အသစ် (#{report_id})**\n\n"
                f"📌 အမျိုးအစား: {case_name}\n\n"
                f"🆔 လိမ်လည်သူ ID: `{scammer_id}`\n"
                f"👤 လိမ်လည်သူ အမည်: {scammer_name}\n\n"
                f"──────────────\n"
                f"🙋 တိုင်ကြားသူ:\n"
                f"👤 {user.full_name}\n"
                f"🔗 @{user.username if user.username else 'မရှိ'}\n"
                f"🆔 {user.id}\n"
            )

            if update.message.caption:
                caption += f"\n📝 အချက်အလက်:\n{update.message.caption}"
            elif update.message.text:
                caption += f"\n📝 အချက်အလက်:\n{update.message.text}"

            try:
                if update.message.photo:
                    await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id,
                                                  caption=caption, parse_mode="Markdown")
                elif update.message.document:
                    await context.bot.send_document(chat_id=ADMIN_ID, document=update.message.document.file_id,
                                                     caption=caption, parse_mode="Markdown")
                elif update.message.video:
                    await context.bot.send_video(chat_id=ADMIN_ID, video=update.message.video.file_id,
                                                  caption=caption, parse_mode="Markdown")
                else:
                    await context.bot.send_message(chat_id=ADMIN_ID, text=caption, parse_mode="Markdown")
            except Exception as e:
                logger.error(f"Admin send error: {e}")
                await update.message.reply_text("❌ ပို့၍ မရပါ။ ခဏနေမှ ထပ်ကြိုးစားပါ။")
                return

            kb = [[
                InlineKeyboardButton("✅ လက်ခံ (Scammer)", callback_data=f"approve_{user_id}_{scammer_id}"),
                InlineKeyboardButton("❌ ငြင်းပယ် (မဟုတ်)", callback_data=f"reject_{user_id}_{scammer_id}")
            ]]
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"Report #{report_id} ကို စစ်ဆေးပြီး အတည်ပြုပါ။",
                reply_markup=InlineKeyboardMarkup(kb)
            )

            user_state.pop(user_id, None)
            await update.message.reply_text(
                f"✅ သင့်အကြောင်းကြားချက် (#{report_id}) ကို ပို့ပြီးပါပြီ။\n"
                "Admin စစ်ဆေးပြီးပါက အကြောင်းကြားပါမယ်။"
            )


# ---------- Admin Approve/Reject Report ----------
async def admin_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return

    parts = query.data.split("_")
    action = parts[0]
    reporter_id = int(parts[1])
    scammer_id = parts[2]

    scammers = load_scammers()
    scammer_name = scammers.get(str(scammer_id), {}).get("name", "Unknown")

    if action == "approve":
        save_scammer(scammer_id, scammer_name)
        remove_not_scammer(scammer_id)

        try:
            await context.bot.send_message(
                chat_id=reporter_id,
                text=f"✅ သင့်အကြောင်းကြားချက်ကို အတည်ပြုပြီးပါပြီ။\n"
                     f"လိမ်လည်သူ ID: `{scammer_id}` ကို Scam List ထဲ ထည့်သွင်းပြီးပါပြီ။",
                parse_mode="Markdown"
            )
        except Exception:
            pass

        await query.message.reply_text(
            f"✅ အတည်ပြုပြီးပါပြီ။ Scam List ထဲ ထည့်လိုက်ပါပြီ: `{scammer_id}`\n"
            "ယခု User အားလုံးထံ Broadcast ပို့နေပါပြီ...",
            parse_mode="Markdown"
        )

        # Broadcast
        users = load_users()
        broadcast_msg = (
            "🚨 **သတိပေးချက် (Scam Alert)** 🚨\n\n"
            f"⚠️ လိမ်လည်သူ: {scammer_name}\n"
            f"🆔 ID: `{scammer_id}`\n\n"
            "အသေးစိတ်ကို /list ဖြင့် စစ်ဆေးနိုင်ပါသည်။"
        )

        success_count = 0
        for uid in users:
            try:
                await context.bot.send_message(chat_id=uid, text=broadcast_msg, parse_mode="Markdown")
                success_count += 1
                await asyncio.sleep(0.05)
            except Exception as e:
                logger.warning(f"Broadcast failed to {uid}: {e}")

        await query.message.reply_text(f"📢 Broadcast ပို့ပြီးပါပြီ။ (အောင်မြင်သူ: {success_count} ဦး)")

    else:
        save_not_scammer(scammer_id, scammer_name, "တိုင်ကြားချက်ကို Admin မှ ငြင်းပယ်ခဲ့သည်")

        try:
            await context.bot.send_message(
                chat_id=reporter_id,
                text=f"❌ သင့်အကြောင်းကြားချက်ကို ငြင်းပယ်လိုက်ပါသည်။\n"
                     f"ID `{scammer_id}` သည် **လိမ်လည်သူမဟုတ်ကြောင်း** စစ်ဆေးတွေ့ရှိရပါသည်။",
                parse_mode="Markdown"
            )
        except Exception:
            pass

        await query.message.reply_text(
            f"❌ ငြင်းပယ်ပြီးပါပြီ။ ID `{scammer_id}` ကို Not Scam List ထဲ ထည့်ထားပါတယ်။",
            parse_mode="Markdown"
        )


# ---------- Group/Channel member check ----------
async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm:
        return

    new_status = cm.new_chat_member.status
    user = cm.new_chat_member.user
    chat = cm.chat

    if new_status not in ("member", "administrator", "creator"):
        return

    scammers = load_scammers()
    uid_str = str(user.id)

    if uid_str in scammers:
        info = scammers[uid_str]
        scammer_name = info.get("name", "Unknown")
        alert = (
            f"🚨 **သတိပေးချက် (Scam Alert)** 🚨\n\n"
            f"⚠️ လိမ်လည်သူဟု သတ်မှတ်ထားသူတစ်ဦး ဤ {chat.title} ထဲသို့ ဝင်လာပါသည်။\n\n"
            f"👤 အမည်: {user.full_name}\n"
            f"🔗 Username: @{user.username if user.username else 'မရှိ'}\n"
            f"🆔 ID: `{user.id}`\n\n"
            f"📌 Scam List မှတ်တမ်း: {scammer_name}\n\n"
            "အကောင့်နှင့် ငွေကြေးအရောင်းအဝယ် မပြုလုပ်ရန် သတိပေးအပ်ပါသည်။"
        )
        try:
            sent = await context.bot.send_message(chat_id=chat.id, text=alert, parse_mode="Markdown")

            settings = load_settings()
            delay = settings.get("auto_delete_alert", 0)
            if delay > 0:
                await asyncio.sleep(delay)
                try:
                    await context.bot.delete_message(chat_id=chat.id, message_id=sent.message_id)
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"Group alert failed: {e}")

        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"🚨 Scammer တစ်ဦး {chat.title} ထဲ ဝင်လာပါသည်။\nID: {user.id} | Name: {user.full_name}"
            )
        except Exception:
            pass


# ---------- Admin Commands ----------
async def add_scam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if len(context.args) < 2:
        await update.message.reply_text("အသုံးပြုနည်း: /addscam <user_id> <name>")
        return
    uid = context.args[0]
    name = " ".join(context.args[1:])
    save_scammer(uid, name)
    remove_not_scammer(uid)
    await update.message.reply_text(f"✅ Scam List ထဲ ထည့်ပြီးပါပြီ: {uid} - {name}")


async def remove_scam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if not context.args:
        await update.message.reply_text("အသုံးပြုနည်း: /removescam <user_id>")
        return
    uid = context.args[0]
    if remove_scammer(uid):
        await update.message.reply_text(f"✅ Scam List ထဲကနေ ဖယ်ရှားပြီးပါပြီ: {uid}")
    else:
        await update.message.reply_text("❌ ဒီ ID က Scam List ထဲ မရှိပါ။")


async def scamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    scammers = load_scammers()
    if not scammers:
        await update.message.reply_text("📋 Scam List ထဲမှာ ဘယ်သူမှ မရှိသေးပါ။")
        return
    text = "📋 **Scam List**\n\n"
    for sid, info in scammers.items():
        text += f"• `{sid}` - {info.get('name', 'Unknown')} ({info.get('count', 1)} ကြိမ်)\n"
    await update.message.reply_text(text, parse_mode="Markdown")


async def notscamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    data = load_not_scammers()
    if not data:
        await update.message.reply_text("✅ Not Scam List ထဲမှာ ဘယ်သူမှ မရှိသေးပါ။")
        return
    text = "✅ **Not Scam List**\n\n"
    for sid, info in data.items():
        text += f"• `{sid}` - {info.get('name', 'Unknown')}\n  ↳ {info.get('reason', '')}\n"
    await update.message.reply_text(text, parse_mode="Markdown")


async def mark_notscam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if len(context.args) < 1:
        await update.message.reply_text("အသုံးပြုနည်း: /notscam <user_id> [reason]")
        return
    uid = context.args[0]
    reason = " ".join(context.args[1:]) if len(context.args) > 1 else "လိမ်လည်သူမဟုတ်ကြောင်း စစ်ဆေးတွေ့ရှိ"
    save_not_scammer(uid, "Unknown", reason)
    await update.message.reply_text(f"✅ ID `{uid}` ကို Not Scam List ထဲ ထည့်ပြီးပါပြီ။", parse_mode="Markdown")


async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if not context.args:
        await update.message.reply_text("အသုံးပြုနည်း: /broadcast <message>")
        return
    msg = "📢 **အကြောင်းကြားချက်**\n\n" + " ".join(context.args)
    users = load_users()
    count = 0
    for uid in users:
        try:
            await context.bot.send_message(chat_id=uid, text=msg, parse_mode="Markdown")
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await update.message.reply_text(f"✅ Broadcast ပို့ပြီးပါပြီ။ ({count} ဦး)")


async def set_autodelete_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("အသုံးပြုနည်း: /autodelete <seconds> (0 = မဖျက်)")
        return
    sec = int(context.args[0])
    settings = load_settings()
    settings["auto_delete_alert"] = sec
    save_settings(settings)
    await update.message.reply_text(
        f"✅ Auto-delete alert setting ပြောင်းပြီးပါပြီ။ ({sec} စက္ကန့်)" if sec > 0
        else "✅ Auto-delete ပိတ်လိုက်ပါပြီ။"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 **Commands များ**\n\n"
        "/start - စတင်ရန်\n"
        "/list - Scam List\n"
        "/search <ID> - ID ရှာဖွေရန်\n"
        "/notscamlist - Not Scam List\n"
        "/stats - စာရင်းအင်း\n"
        "/help - အကူအညီ\n\n"
        "Admin Commands:\n"
        "/addscam <id> <name>\n"
        "/removescam <id>\n"
        "/notscam <id> [reason]\n"
        "/scamlist\n"
        "/broadcast <msg>\n"
        "/autodelete <seconds>",
        parse_mode="Markdown"
    )


# ---------- Main ----------
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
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

    # Callbacks
    app.add_handler(CallbackQueryHandler(check_join, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(report_start, pattern="^report$"))
    app.add_handler(CallbackQueryHandler(case_select, pattern="^case_"))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern="^(approve|reject)_"))
    app.add_handler(CallbackQueryHandler(view_scamlist, pattern="^view_scamlist$"))
    app.add_handler(CallbackQueryHandler(view_notscamlist, pattern="^view_notscamlist$"))
    app.add_handler(CallbackQueryHandler(search_button, pattern="^search_id$"))
    app.add_handler(CallbackQueryHandler(notscam_button, pattern="^notscam_"))
    app.add_handler(CallbackQueryHandler(admin_confirm_notscam, pattern="^(confirmnotscam|rejectnotscam)_"))

    # Chat member
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.CHAT_MEMBER))

    # Messages
    app.add_handler(MessageHandler(
        (filters.PHOTO | filters.Document.ALL | filters.VIDEO | filters.TEXT) & ~filters.COMMAND,
        receive_message
    ))

    print("🤖 Bot စတင်နေပါပြီ...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
