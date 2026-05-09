import telebot
import pyotp
import time
import random
from datetime import datetime
from telebot import types
from flask import Flask
from threading import Thread

# --- কনফিগারেশন ও টোকেন ---
BOT_TOKEN = '8783194900:AAH__MsqIgqwKn_-Pzg2NdxQsIJ1OjvAVY8'
ADMIN_ID = 8783194900  # আপনার আইডি
bot = telebot.TeleBot(BOT_TOKEN)
app = Flask('')

# --- ডাইনামিক ডাটাবেজ (অ্যাডমিন প্যানেল থেকে পরিবর্তনযোগ্য) ---
config = {
    "rates": {"ig_2fa": 0.025, "ig_2fa_email": 0.024, "ig_cookies": 0.034, "fb_hotmail": 0.030},
    "ref_bonus": 0.020,
    "status": {"fb": True, "ig_2fa": True, "ig_cookies": True, "ig_old": True},
    "sheets": {"source": "SOURCE_SHEET_URL", "save": "SAVE_SHEET_URL"},
    "submit_link": "https://submitwork.org",
    "prizes": [4.0, 2.0, 1.0, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]
}

users = {} # {user_id: {'balance': 0, 'ref_by': None, 'done': 0}}
daily_logs = [] # সারাদিনের কাজের ডাটা

# --- পাসওয়ার্ড লজিক (৭ অক্ষর + তারিখ) ---
def get_dynamic_pass():
    names = ["Tanjimz", "Saidurz", "Rifatxx", "Siampro", "Mimlove", "Rohanzx", "Anikpro"]
    day = datetime.now().strftime("%d")
    return f"{random.choice(names)}{day}"

# --- মেইন মেনু ---
@bot.message_handler(commands=['start'])
def start(message):
    uid = message.from_user.id
    if uid not in users:
        ref_id = message.text.split()[1] if len(message.text.split()) > 1 else None
        users[uid] = {'balance': 0.0, 'ref_by': int(ref_id) if ref_id else None, 'done': 0}
    
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add('📋 কাজ', '👥 রেফার', '💰 ব্যালেন্স', '🏆 লিডারবোর্ড', '👤 প্রোফাইল')
    bot.send_message(message.chat.id, f"👋 স্বাগতম Tanjim!\nআজকের পাসওয়ার্ড কোড: **{get_dynamic_pass()}**", parse_mode="Markdown", reply_markup=markup)

# --- কাজ মেনু (আলাদা ৪টি টাস্ক) ---
@bot.message_handler(func=lambda m: m.text == '📋 কাজ')
def work_menu(message):
    markup = types.InlineKeyboardMarkup(row_width=1)
    if config["status"]["ig_2fa"]:
        markup.add(types.InlineKeyboardButton(f"📸 Instagram 2FA (${config['rates']['ig_2fa']})", callback_data="task_ig_2fa"))
    if config["status"]["ig_cookies"]:
        markup.add(types.InlineKeyboardButton(f"🍪 Instagram Cookies (${config['rates']['ig_cookies']})", callback_data="task_ig_cookies"))
    if config["status"]["fb"]:
        markup.add(types.InlineKeyboardButton(f"📘 Facebook Hotmail (${config['rates']['fb_hotmail']})", callback_data="task_fb"))
    
    bot.send_message(message.chat.id, "👇 আপনার টাস্ক বেছে নিন:", reply_markup=markup)

# --- অ্যাডমিন প্যানেল (ক্যাটাগরি অনুযায়ী সাজানো) ---
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id == ADMIN_ID:
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("🚫 Task Control", callback_data="adm_task"),
            types.InlineKeyboardButton("✅ Approve Report", callback_data="adm_approve"),
            types.InlineKeyboardButton("❌ Reject Report", callback_data="adm_reject"),
            types.InlineKeyboardButton("📊 Daily Logs", callback_data="adm_logs"),
            types.InlineKeyboardButton("⚙️ Settings & URL", callback_data="adm_settings")
        )
        bot.send_message(message.chat.id, "👑 **Admin Control Center**\nআপনার প্রয়োজনীয় বিভাগটি বেছে নিন।", parse_mode="Markdown", reply_markup=markup)

# --- শিট ইউআরএল এডিট লজিক ---
@bot.callback_query_handler(func=lambda call: call.data == "adm_settings")
def adm_settings(call):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔗 Edit Source Sheet", callback_data="edit_source"))
    markup.add(types.InlineKeyboardButton("📂 Edit Save Sheet", callback_data="edit_save"))
    markup.add(types.InlineKeyboardButton("💰 Edit Rates", callback_data="edit_rates"))
    bot.edit_message_text("⚙️ **Settings & URL Control**", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "edit_save")
def edit_save_url(call):
    msg = bot.send_message(call.message.chat.id, "📩 নতুন Save Sheet URL টি পাঠান:")
    bot.register_next_step_handler(msg, update_save_url)

def update_save_url(message):
    config["sheets"]["save"] = message.text
    bot.send_message(message.chat.id, "✅ Save Sheet URL সফলভাবে আপডেট হয়েছে!")

# --- সাকসেস রিপোর্ট পাঠানোর লজিক ---
@bot.callback_query_handler(func=lambda call: call.data == "adm_approve")
def approve_step1(call):
    bot.send_message(call.message.chat.id, "📝 সাকসেস হওয়া Usernames এর লিস্ট দিন (একটি লাইনে একটি):")
    bot.register_next_step_handler(call.message, approve_final)

def approve_final(message):
    user_list = message.text.split('\n')
    for username in user_list:
        # এখানে ডামি হিসেবে প্রথম ইউজারকে পাঠানো হচ্ছে, বাস্তবে ডাটাবেজ থেকে ম্যাচ হবে
        target_uid = message.from_user.id 
        rate = config["rates"]["ig_cookies"]
        
        # ইউজারের কাছে মেসেজ
        bot.send_message(target_uid, f"✅ **Report approved, +${rate}**\n🆔 **Username:** `{username}`\n✉ **Comment:** আপনার কাজ সফলভাবে গ্রহণ করা হয়েছে।", parse_mode="Markdown")
        
        # রেফার বোনাস লজিক
        ref_id = users[target_uid]['ref_by']
        if ref_id in users:
            users[ref_id]['balance'] += config["ref_bonus"]
            bot.send_message(ref_id, f"👥 **Referral Bonus!**\nআপনার রেফার করা মেম্বার কাজ করায় আপনি **${config['ref_bonus']}** পেয়েছেন।")

# --- রেফার সিস্টেম বাটন ---
@bot.message_handler(func=lambda m: m.text == '👥 রেফার')
def refer_info(message):
    uid = message.from_user.id
    ref_link = f"https://t.me/your_bot_username?start={uid}"
    bot.send_message(message.chat.id, f"📢 **আপনার রেফারাল লিঙ্ক:**\n`{ref_link}`\n\nপ্রতিটি অ্যাপ্রুভড কাজের জন্য আপনি পাবেন **${config['ref_bonus']}**", parse_mode="Markdown")

# --- Flask Keep-Alive ---
@app.route('/')
def home(): return "Bot is Running!"
def run(): app.run(host='0.0.0.0', port=8080)

if __name__ == "__main__":
    t = Thread(target=run)
    t.start()
    bot.polling(none_stop=True)

