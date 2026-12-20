import logging
import json
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ChatMemberHandler, filters, ContextTypes
)

# ================== SETTINGS ==================
BOT_TOKEN = "9270464168:AAHWhyH-_6PIsWCUPPdMEl-nehONyaH3Oac"
CHANNEL_ID = "@Skyblue021"
ADMIN_ID = 5617375002
DB_FILE = "users.json"
SCAM_FILE = "scamlist.json"
# ==============================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

user_state = {}   # {user_id: {"step": "...", "case": "..."}}

# ---------- Database ----------
def load_users():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_user(user_id):
    users = load_users()
    if user_id not in users:
        users.add(user_id)
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump(list(users), f)

# Scammer List
def load_scammers():
    if os.path.exists(SCAM_FILE):
        try:
            with open(SCAM_FILE, "r", encoding="utf-8") as f:
                return json.load(f)   # { "id": "name" }
        except Exception:
            return {}
    return {}

def save_scammer(user_id, name):
    scammers = load_scammers()
    scammers[str(user_id)] = name
    with open(SCAM_FILE, "w", encoding="utf-8") as f:
        json.dump(scammers, f, ensure_ascii=False, indent=2)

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
        await query.message.reply_text(
            "❌ Channel ကို join မလုပ်ရသေးပါ။ join ပြီးမှ ထပ်နှိပ်ပါ။"
        )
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
        [InlineKeyboardButton("📋 Scam List ကြည့်ရန်", callback_data="view_scamlist")],
    ]
    text = (
        "👋 မင်္ဂလာပါ။ အောက်ပါ အမှုအခင်းများအတွက် အကြောင်းကြားနိုင်ပါတယ်:\n\n"
        "• အကောင့်လိမ်ခံရခြင်း\n"
        "• Hack ခံရခြင်း\n"
        "• အကောင့်ခိုခံရခြင်း\n"
        "• ငွေလိမ်ခံရခြင်း\n\n"
        "အကြောင်းကြားရန် သို့မဟုတ် Scam List ကြည့်ရန် အောက်ပါ button ကို နှိပ်ပါ။"
    )
    markup = InlineKeyboardMarkup(kb)
    if from_callback:
        await update.callback_query.message.reply_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)

# ---------- Scam List ကြည့်ရန် ----------
async def view_scamlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    scammers = load_scammers()
    if not scammers:
        await query.message.reply_text("📋 Scam List ထဲမှာ ဘယ်သူမှ မရှိသေးပါဘူး။")
        return

    text = "📋 **Scam List (လိမ်လည်သူများ)**\n\n"
    for uid, name in scammers.items():
        text += f"• ID: `{uid}` | Name: {name}\n"

    await query.message.reply_text(text, parse_mode="Markdown")

# ---------- အမှုအခင်း အမျိုးအစား ရွေး ----------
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

    user_state[user_id] = {"step": "waiting_evidence", "case": case_name}

    await query.message.reply_text(
        f"📌 ရွေးချယ်ထားသည့် အမျိုးအစား: {case_name}\n\n"
        "📸 ကျေးဇူးပြု၍ အောက်ပါအချက်အလက်များကို ပို့ပေးပါ:\n\n"
        "1️⃣ လိမ်လည်သူ၏ အကောင့် screenshot\n"
        "2️⃣ လိမ်လည်သူ၏ username / အကောင့်အမည်\n"
        "3️⃣ လိမ်လည်ခံရသည့် အချက်အလက် အသေးစိတ်\n"
        "4️⃣ ဖြစ်ပွားသည့် ရက်စွဲ (ရှိပါက)\n\n"
        "ပုံနှင့် စာသားကို အတူတကွ ပို့နိုင်ပါသည်။"
    )

# ---------- Report စတင် ----------
async def report_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    save_user(user_id)

    user_state[user_id] = {"step": "waiting_evidence", "case": "📝 အထွေထွေ အကြောင်းကြားချက်"}

    await query.message.reply_text(
        "📸 ကျေးဇူးပြု၍ လိမ်လည်သူ၏ အကောင့် screenshot နှင့် "
        "လိမ်လည်ခံရသည့် အချက်အလက်များကို ပို့ပေးပါ။\n\n"
        "(Screenshot ပုံ သို့မဟုတ် စာသား ပို့နိုင်ပါတယ်)"
    )

# ---------- User ဆီက evidence လက်ခံ ----------
async def receive_evidence(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)

    state = user_state.get(user_id)
    if not state or state.get("step") != "waiting_evidence":
        return

    if not await is_joined(context, user_id):
        await update.message.reply_text(
            "⚠️ Channel ကို join မလုပ်ရသေးပါ။ join ပြီးမှ ထပ်ပို့ပါ။"
        )
        return

    user = update.effective_user
    case_name = state.get("case", "အခြား")

    caption = (
        f"🚨 အကြောင်းကြားချက် အသစ်\n\n"
        f"📌 အမျိုးအစား: {case_name}\n"
        f"👤 User: {user.full_name}\n"
        f"🔗 Username: @{user.username if user.username else 'မရှိ'}\n"
        f"🆔 ID: {user.id}\n"
    )

    if update.message.caption:
        caption += f"\n📝 အချက်အလက်:\n{update.message.caption}"
    elif update.message.text:
        caption += f"\n📝 အချက်အလက်:\n{update.message.text}"

    # Admin ဆီ ပို့
    try:
        if update.message.photo:
            await context.bot.send_photo(
                chat_id=ADMIN_ID,
                photo=update.message.photo[-1].file_id,
                caption=caption
            )
        elif update.message.document:
            await context.bot.send_document(
                chat_id=ADMIN_ID,
                document=update.message.document.file_id,
                caption=caption
            )
        elif update.message.video:
            await context.bot.send_video(
                chat_id=ADMIN_ID,
                video=update.message.video.file_id,
                caption=caption
            )
        else:
            await context.bot.send_message(chat_id=ADMIN_ID, text=caption)
    except Exception as e:
        logger.error(f"Admin send error: {e}")
        await update.message.reply_text("❌ ပို့၍ မရပါ။ ခဏနေမှ ထပ်ကြိုးစားပါ။")
        return

    # Admin အတွက် Approve/Reject
    kb = [[
        InlineKeyboardButton("✅ လက်ခံ", callback_data=f"approve_{user_id}"),
        InlineKeyboardButton("❌ ငြင်းပယ်", callback_data=f"reject_{user_id}")
    ]]
    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=f"အထက်ပါ အကြောင်းကြားချက်ကို စစ်ဆေးပြီး အတည်ပြုပါ။\n(ပို့သူ ID: {user_id})",
        reply_markup=InlineKeyboardMarkup(kb)
    )

    user_state.pop(user_id, None)
    await update.message.reply_text(
        "✅ သင့်အကြောင်းကြားချက်ကို ပို့ပြီးပါပြီ။\n"
        "Admin စစ်ဆေးပြီးပါက အကြောင်းကြားပါမယ်။"
    )

# ---------- Admin Approve/Reject + Scam List + Broadcast ----------
async def admin_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("⛔ သင်သည် admin မဟုတ်ပါ။")
        return

    action, target_id = query.data.split("_")
    target_id = int(target_id)

    if action == "approve":
        # ၁။ ပို့သူဆီ ပြန်အကြောင်းကြား
        msg_to_reporter = (
            "✅ သင့်အကြောင်းကြားချက်ကို အတည်ပြုပြီးပါပြီ။\n"
            "လိမ်လည်မှု ဖြစ်ကြောင်း အတည်ပြုပြီးဖြစ်ပါသည်။ ကျေးဇူးတင်ပါတယ်။"
        )
        try:
            await context.bot.send_message(chat_id=target_id, text=msg_to_reporter)
        except Exception:
            pass

        # ၂။ Scammer ကို Scam List ထဲ ထည့်
        try:
            member = await context.bot.get_chat(target_id)
            scammer_name = member.full_name or "Unknown"
        except Exception:
            scammer_name = "Unknown"
        save_scammer(target_id, scammer_name)

        await query.message.reply_text(
            f"✅ အတည်ပြုပြီးပါပြီ။\n"
            f"Scam List ထဲသို့ ထည့်လိုက်ပါပြီ: {scammer_name} (ID: {target_id})\n"
            "ယခု User အားလုံးထံ Broadcast ပို့နေပါပြီ..."
        )

        # ၃။ User အားလုံးဆီ Broadcast
        users = load_users()
        broadcast_msg = (
            "🚨 **သတိပေးချက် (Scam Alert)** 🚨\n\n"
            "Admin မှ အတည်ပြုပြီးသော လိမ်လည်မှု အသစ်တစ်ခု ရှိပါသည်။\n"
            "အောက်ပါသူ၏ အကောင့်နှင့် ငွေကြေးအရောင်းအဝယ် မပြုလုပ်ရန် သတိပေးအပ်ပါသည်။\n\n"
            f"⚠️ လိမ်လည်သူ: {scammer_name}\n"
            f"🆔 ID: `{target_id}`\n\n"
            "အသေးစိတ် အချက်အလက်များကို ဤ Bot တွင် စစ်ဆေးနိုင်ပါသည်။"
        )

        success_count = 0
        for uid in users:
            try:
                await context.bot.send_message(chat_id=uid, text=broadcast_msg, parse_mode="Markdown")
                success_count += 1
            except Exception as e:
                logger.warning(f"Broadcast failed to {uid}: {e}")

        await query.message.reply_text(f"📢 Broadcast ပို့ပြီးပါပြီ။ (အောင်မြင်သူ: {success_count} ဦး)")

    else:
        msg = (
            "❌ သင့်အကြောင်းကြားချက်ကို ငြင်းပယ်လိုက်ပါသည်။\n"
            "အချက်အလက် မလုံလောက်ခြင်း သို့မဟုတ် အတည်ပြုနိုင်ခြင်း မရှိပါ။"
        )
        try:
            await context.bot.send_message(chat_id=target_id, text=msg)
        except Exception:
            pass
        await query.message.reply_text(f"❌ Done: reject (user {target_id})")

# ---------- Group/Channel ထဲ ဝင်လာသူကို စစ်ဆေး ----------
async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm:
        return

    new_status = cm.new_chat_member.status
    user = cm.new_chat_member.user
    chat = cm.chat

    # Group/Channel ထဲ ဝင်လာတာ (member/admin) ဖြစ်မှ စစ်မယ်
    if new_status not in ("member", "administrator", "creator"):
        return

    scammers = load_scammers()
    uid_str = str(user.id)

    if uid_str in scammers:
        scammer_name = scammers[uid_str]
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
            await context.bot.send_message(chat_id=chat.id, text=alert, parse_mode="Markdown")
        except Exception as e:
            logger.warning(f"Group alert failed: {e}")

        # Admin ဆီလည်း အသိပေး
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"🚨 Scammer တစ်ဦး {chat.title} ထဲ ဝင်လာပါသည်။\n"
                     f"ID: {user.id} | Name: {user.full_name}"
            )
        except Exception:
            pass

# ---------- /addscam (Admin သာ) ----------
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
    await update.message.reply_text(f"✅ Scam List ထဲ ထည့်ပြီးပါပြီ: {uid} - {name}")

# ---------- /removescam (Admin သာ) ----------
async def remove_scam_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return

    if not context.args:
        await update.message.reply_text("အသုံးပြုနည်း: /removescam <user_id>")
        return

    uid = context.args[0]
    scammers = load_scammers()
    if uid in scammers:
        del scammers[uid]
        with open(SCAM_FILE, "w", encoding="utf-8") as f:
            json.dump(scammers, f, ensure_ascii=False, indent=2)
        await update.message.reply_text(f"✅ ဖယ်ရှားပြီးပါပြီ: {uid}")
    else:
        await update.message.reply_text("❌ ဒီ ID က Scam List ထဲ မရှိပါ။")

# ---------- /scamlist (Admin သာ) ----------
async def scamlist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Admin သာ သုံးနိုင်ပါသည်။")
        return

    scammers = load_scammers()
    if not scammers:
        await update.message.reply_text("📋 Scam List ထဲမှာ ဘယ်သူမှ မရှိသေးပါ။")
        return

    text = "📋 **Scam List**\n\n"
    for uid, name in scammers.items():
        text += f"• `{uid}` - {name}\n"
    await update.message.reply_text(text, parse_mode="Markdown")

# ---------- Main ----------
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addscam", add_scam_cmd))
    app.add_handler(CommandHandler("removescam", remove_scam_cmd))
    app.add_handler(CommandHandler("scamlist", scamlist_cmd))

    # Callback Queries
    app.add_handler(CallbackQueryHandler(check_join, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(report_start, pattern="^report$"))
    app.add_handler(CallbackQueryHandler(case_select, pattern="^case_"))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern="^(approve|reject)_"))
    app.add_handler(CallbackQueryHandler(view_scamlist, pattern="^view_scamlist$"))

    # Group/Channel member updates
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.CHAT_MEMBER))

    # Messages
    app.add_handler(MessageHandler(
        (filters.PHOTO | filters.Document.ALL | filters.VIDEO | filters.TEXT) & ~filters.COMMAND,
        receive_evidence
    ))

    print("🤖 Bot စတင်နေပါပြီ...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
