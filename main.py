import telebot
from telebot import types
import random
import json
import os
import threading
import time
from math import ceil



TOKEN = '8364127265:AAHYXNsE3posdkOOgXndxCIuulgFszHMLXU'
bot = telebot.TeleBot(TOKEN)
admin_wallets = {}  # BEP20, TON, TRC20 manzillar shu yerda saqlanadi
ads_buffer = {}         # Tasdiqlanmagan elonlar vaqtincha shu yerda saqlanadi
confirmed_ads = {}      # Tasdiqlangan elonlar
ads_per_page = 5  # Har sahifada nechta e’lon ko‘rsatiladi

FIXED_COMMISSION_USDT = 1
confirmed_ads = {}
pending_ads = {}
user_states = {}
ADMIN_ID = 1718021553
admin_wallet = None
USERS_FILE = "users.json"

# Fayl mavjud bo'lmasa, bo'sh dict yaratamiz
if not os.path.exists(USERS_FILE):
    with open(USERS_FILE, "w") as f:
        json.dump({}, f)
        

# Fayl mavjud bo'lmasa, bo'sh dict yaratamiz
try:
    with open(USERS_FILE, "r") as f:
        users = json.load(f)
except FileNotFoundError:
    users = {}

# Fayldan foydalanuvchilarni yuklab olamiz
with open(USERS_FILE, "r") as f:
    users = json.load(f)

with open("ads.json", "w") as f:
    json.dump({}, f, indent=4)

with open("ads.json", "r") as f:
    confirmed_ads = json.load(f)

def generate_ad_id():
    return str(random.randint(10000, 99999))
    
def save_ad_to_json(ad):
    file_path = "elonlar.json"
    
    # Agar fayl mavjud bo'lmasa, bo'sh ro'yxat bilan yaratamiz
    if not os.path.exists(file_path):
        with open(file_path, "w") as f:
            json.dump([], f)

    # Eski e'lonlarni o'qish
    with open(file_path, "r") as f:
        data = json.load(f)

    # Yangi e'londan nusxa olib, umumiy ma'lumotlar bilan qo'shamiz
    new_ad = {
        "id": ad.get("id"),
        "seller_id": ad.get("seller_id"),
        "original_amount": ad.get("original_amount"),
        "final_amount": ad.get("final_amount"),
        "price": ad.get("price"),
        "total": ad.get("total"),
        "status": ad.get("status", "active")
    }

    data.append(new_ad)

    # Yangi ro'yxatni faylga yozamiz
    with open(file_path, "w") as f:
        json.dump(data, f, indent=2)
        
    

@bot.message_handler(commands=['setwallet'])
def set_wallet_command(msg):
    global admin_wallet
    if msg.chat.id != ADMIN_ID:
        return bot.send_message(msg.chat.id, "❌ Bu komanda faqat admin uchun.")
    parts = msg.text.strip().split(maxsplit=1)
    if len(parts) < 2:
        return bot.send_message(msg.chat.id, "⚠️ USDT manzilini shunday kiriting:\n/setwallet YOUR_WALLET")
    admin_wallet = parts[1]
    bot.send_message(msg.chat.id, f"✅ USDT manzili saqlandi:\n`{admin_wallet}`", parse_mode="Markdown")
    
    #admin xabar berishi hammaga
@bot.message_handler(commands=['xabar'])
def broadcast_command(msg):
    if msg.from_user.id != ADMIN_ID:
        return

    user_states[msg.chat.id] = {"step": "broadcast"}
    bot.send_message(msg.chat.id, "📨 Qanday xabar yuborishni xohlaysiz? (matn, rasm, video yoki fayl)")
    
    #elon admin tomondan bekor qilish!
@bot.message_handler(commands=['cancel_ad'])
def cancel_ad_command(msg):
    if msg.chat.id != ADMIN_ID:
        return

    try:
        ad_id = msg.text.split()[1]
    except IndexError:
        return bot.send_message(msg.chat.id, "❗ Foydalanish: /cancel_ad <elon_id>")

    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.send_message(msg.chat.id, f"❌ E'lon topilmadi: {ad_id}")

    # E'lonni bekor qilamiz va qayta faol qilamiz
    ad["in_progress"] = False
    ad["locked"] = False
    ad["confirmed_by_seller"] = False
    buyer_id = ad.get("buyer_id")
    ad["buyer_id"] = None  # Xaridorni olib tashlaymiz

    seller_id = ad.get("seller_id")

    bot.send_message(msg.chat.id, f"✅ #{ad_id} raqamli e'lon bekor qilindi va yana faol qilindi.")
    
    if seller_id:
        bot.send_message(seller_id, f"📢 Admin tomonidan sizning #{ad_id} raqamli e’loningiz bekor qilindi va qayta faol qilindi.")

    if buyer_id:
        bot.send_message(buyer_id, f"📢 Diqqat! Siz tanlagan #{ad_id} raqamli e’lon admin tomonidan bekor qilindi. Boshqa e’londan foydalaning.")

    # JSON faylga saqlash
    with open("ads.json", "w") as f:
        json.dump(confirmed_ads, f, indent=4)
        
        #faol davdolar haqida bilish
@bot.message_handler(commands=["activ_order"])
def active_order_command(msg):
    user_id = msg.chat.id
    found = False

    for ad in confirmed_ads.values():
        # Agar sotuvchi sifatida faol savdoda bo‘lsa
        if ad.get("seller_id") == user_id and ad.get("in_progress") and not ad.get("completed"):
            found = True
            bot.send_message(user_id,
                f"📌 Siz sotuvchi sifatida faol savdodasiz:\n\n"
                f"🆔 E'lon ID: {ad['id']}\n"
                f"💸 USDT: {ad['original_amount']}\n"
                f"💰 Narx: {ad['price']} so‘m\n"
                f"📊 Jami: {ad['total']} so‘m\n"
                f"👤 Xaridor ID: {ad.get('buyer_id', 'Noma’lum')} \n\n ❌ Savdoni bekor qilmoqchi bo'lsangiz /admin ga yozing!"
            )
            break

        # Agar xaridor sifatida faol savdoda bo‘lsa
        elif ad.get("buyer_id") == user_id and ad.get("in_progress") and not ad.get("completed"):
            found = True
            bot.send_message(user_id,
                f"📌 Siz xaridor sifatida faol savdodasiz:\n\n"
                f"🆔 E'lon ID: {ad['id']}\n"
                f"💸 USDT: {ad['original_amount']}\n"
                f"💰 Narx: {ad['price']} so‘m\n"
                f"📊 Jami: {ad['total']} so‘m\n"
                f"👤 Sotuvchi ID: {ad.get('seller_id', 'Noma’lum')} \n\n ❌ Savdoni bekor qilmoqchi bo'lsangiz /admin ga yozing!"
            )
            break

    if not found:
        bot.send_message(user_id, "❌ Faol savdo topilmadi.")
        
       #Foydalanuvchi haqida malumot! 
@bot.message_handler(commands=['userinfo'])
def admin_user_info(msg):
    if msg.from_user.id != ADMIN_ID:
        return

    args = msg.text.split()
    if len(args) != 2:
        return bot.reply_to(msg, "❗ Foydalanuvchi ID ni quyidagicha kiriting:\n/userinfo 123456789")

    user_id = args[1]
    if user_id not in users:
        return bot.reply_to(msg, "❌ Bunday foydalanuvchi topilmadi.")

    user = users[user_id]
    referrals = user.get("referrals", [])
    balance = user.get("balance", 0)
    withdraws = user.get("withdraw_history", [])

    text = f"📄 Foydalanuvchi ID: {user_id}\n"
    text += f"💰 Balans: {balance} so'm\n"
    text += f"🧑‍🤝‍🧑 Referallar soni: {len(referrals)}\n"

    if referrals:
        text += f"🔗 Referallar: {', '.join(referrals)}\n"

    if withdraws:
        text += "\n💸 Pul yechish tarixi:\n"
        for w in withdraws:
            text += f"• {w['amount']} so'm - {w['date']}\n"
    else:
        text += "\n💸 Pul yechishlar mavjud emas."

    bot.send_message(msg.chat.id, text)


@bot.message_handler(commands=['stats'])
def stats_handler(msg):
    try:
        # Umumiy foydalanuvchilar
        with open("users.json", "r") as f:
            users = json.load(f)
        total_users = len(users)

        # E’lonlar
        total_ads = len(confirmed_ads)
        active_ads = sum(1 for ad in confirmed_ads.values() if not ad.get("in_progress") and not ad.get("completed") and not ad.get("locked"))
        active_trades = sum(1 for ad in confirmed_ads.values() if ad.get("in_progress") and not ad.get("completed"))
        completed_trades = sum(1 for ad in confirmed_ads.values() if ad.get("completed"))
        cancelled_trades = sum(1 for ad in confirmed_ads.values() if ad.get("status") == "❌ Savdo bekor qilindi")

        text = (
            f"📊 <b>Bot Statistikasi</b>:\n\n"
            f"👥 Foydalanuvchilar soni: <b>{total_users}</b>\n"
            f"📌 E’lonlar soni: <b>{total_ads}</b>\n"
            f"🟢 Faol e’lonlar: <b>{active_ads}</b>\n"
            f"🔄 Faol savdolar: <b>{active_trades}</b>\n"
            f"✅ Tugagan savdolar: <b>{completed_trades}</b>\n"
            f"❌ Bekor qilinganlar: <b>{cancelled_trades}</b>"
        )
        bot.send_message(msg.chat.id, text, parse_mode="HTML")

    except Exception as e:
        bot.send_message(msg.chat.id, f"⚠️ Xatolik: {e}")


@bot.message_handler(commands=['start'])
def start(msg):
    user_id = str(msg.from_user.id)
    user_states.pop(msg.from_user.id, None)

    # Referal ID bor-yo‘qligini tekshiramiz (startdan keyingi argument sifatida)
    args = msg.text.strip().split()
    referrer_id = None
    if len(args) == 2 and args[1].isdigit():
        referrer_id = args[1]

    # users.json ga foydalanuvchini qo‘shamiz (agar yo‘q bo‘lsa)
    if user_id not in users:
        users[user_id] = {
            "id": msg.from_user.id,
            "ref": referrer_id if referrer_id and referrer_id != user_id else None,
            "stars": 0,
            "referals": [],
            "bonus": 0
        }

        # Referal orqali kirgan bo‘lsa va o‘zini o‘zi chaqirmagan bo‘lsa
        if referrer_id and referrer_id != user_id and referrer_id in users:
            users[referrer_id]["bonus"] += 500
            users[referrer_id]["referals"].append(user_id)

        # Faylga yozamiz
        with open(USERS_FILE, "w") as f:
            json.dump(users, f, indent=4)

    # 🎛️ Menu
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("📤 USDT sotish", "📥 USDT sotib olish", "👥 Referal", "🆘 Yordam")

    # 💬 Xabar
    bot.send_message(msg.chat.id, "Quyidagilardan birini tanlang:", reply_markup=markup)
    
    #Admin hammaga xabar yuborishi
@bot.message_handler(func=lambda msg: user_states.get(msg.chat.id, {}).get("step") == "broadcast",
                     content_types=['text', 'photo', 'video', 'document'])
def handle_broadcast(msg):
    if msg.from_user.id != ADMIN_ID:
        return

    count = 0
    for user_id in users:
        try:
            if msg.content_type == "text":
                bot.send_message(user_id, msg.text)
            elif msg.content_type == "photo":
                bot.send_photo(user_id, msg.photo[-1].file_id, caption=msg.caption or "")
            elif msg.content_type == "video":
                bot.send_video(user_id, msg.video.file_id, caption=msg.caption or "")
            elif msg.content_type == "document":
                bot.send_document(user_id, msg.document.file_id, caption=msg.caption or "")
            count += 1
        except Exception as e:
            print(f"❌ Xatolik foydalanuvchi {user_id} ga yuborishda: {e}")

    bot.send_message(msg.chat.id, f"✅ Xabar {count} ta foydalanuvchiga yuborildi.")
    user_states.pop(msg.chat.id, None)
    
    #yordam tugmasi
@bot.message_handler(func=lambda message: message.text == "🆘 Yordam")
def help_handler(message):
    bot.send_message(
        message.chat.id,
        "<b>📘 Botdan foydalanish yo‘riqnomasi:</b>\n\n"
        "✅ /start - Botni qayta ishga tushirish!\n"
        "✅ /order - O'zingizga tegishli e'lonlarni ko'rish!\n"
        "✅ /activ_order - Faol savdolar haqida ma'lumot olish!\n"
        "✅ /stats - Bot statistikasi!\n\n"
        "❓ Savollaringiz bo'lsa /admin komandasini bosib yozing",
        parse_mode="HTML"
    )
    
#Balans bilish tugmasi
@bot.message_handler(func=lambda msg: msg.text == "👥 Referal")
def balance_handler(msg):
    user_id = str(msg.from_user.id)

    if user_id not in users:
        return bot.send_message(msg.chat.id, "❌ Siz ro'yxatdan o'tmagansiz. /start buyrug'ini bosing.")

    bonus = users[user_id].get("bonus", 0)
    referrals = sum(1 for u in users.values() if u.get("ref") == user_id)
    referral_link = f"https://t.me/{bot.get_me().username}?start={user_id}"

    # Inline "Pul yechish" tugmasi
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💸 Pul yechish", callback_data="withdraw_request"))

    bot.send_message(
        msg.chat.id,
        f"💰 <b>Balansingiz:</b> {bonus} so‘m\n"
        f"👥 <b>Referallaringiz:</b> {referrals} ta\n\n"
        f"🔗 <b>Referal havolangiz:</b>\n<code>{referral_link}</code>\n\n"
        f"🎁 Har bir taklif uchun 500 so'm bonus tushadi.",
        parse_mode="HTML",
        reply_markup=markup
    )
    
  #adminga pul yechish tugmasini yuborish  
@bot.message_handler(func=lambda m: user_states.get(m.chat.id, {}).get("step") == "withdraw_card")
def process_card(msg):
    user_id = str(msg.from_user.id)
    card = msg.text.strip()
    amount = users[user_id]["bonus"]

    # 💳 Adminga tugma bilan xabar
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Pul to‘landi", callback_data=f"paid_done_{user_id}"))

    bot.send_message(ADMIN_ID,
        f"🆕 <b>Yangi pul yechish so‘rovi</b>\n"
        f"👤 Foydalanuvchi ID: <code>{user_id}</code>\n"
        f"💰 Miqdor: {amount} so‘m\n"
        f"💳 Karta: <code>{card}</code>",
        parse_mode="HTML",
        reply_markup=markup
    )

    # Foydalanuvchiga xabar
    bot.send_message(msg.chat.id, "✅ So‘rovingiz qabul qilindi. Admin tez orada sizga pul yuboradi.")

    user_states.pop(msg.chat.id, None)
    
    #admin pul tolashi referalga
@bot.callback_query_handler(func=lambda call: call.data.startswith("paid_done_"))
def confirm_payment_done(call):
    user_id = call.data.split("_")[2]

    # 👤 Foydalanuvchiga xabar
    bot.send_message(int(user_id), "✅ Admin sizga pul yuborganini tasdiqladi. Muvaffaqiyatli!")

    # 📥 Bonusni 0 ga tushiramiz
    users[user_id]["bonus"] = 0
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=4)

    # 🧑‍💻 Adminga tasdiq
    bot.send_message(call.from_user.id,
        f"📬 {user_id} foydalanuvchiga pul yuborildi va uning bonusi 0 ga tushirildi.")

    bot.answer_callback_query(call.id, "✅ Pul to‘lovi tasdiqlandi.")

@bot.message_handler(func=lambda m: m.text == "📤 USDT sotish")
def sell_start(msg):
    user_states[msg.chat.id] = {"step": "amount"}
    bot.send_message(msg.chat.id, "❗️Qancha USDT sotmoqchisiz? (Kamida 10):")

@bot.message_handler(func=lambda m: user_states.get(m.chat.id, {}).get("step") == "card_info")
def seller_sends_card(msg):
    seller_id = msg.chat.id
    state = user_states.get(seller_id)
    ad_id = state["ad_id"]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.send_message(seller_id, "❌ E'lon topilmadi.")

    card_info = msg.text
    buyer_id = ad.get("buyer_id")
    if not buyer_id:
        return bot.send_message(seller_id, "❌ Xaridor aniqlanmagan.")

    # Xaridorga so'mni yuborish haqida xabar
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ So'mni yubordim", callback_data=f"summani_tasdiqlash_{ad_id}"))

    bot.send_message(buyer_id,
        f"💳 *To‘lov ma'lumotlari:*\n{card_info}\n\n"
        f"📊 *Jami to‘lanadigan summa:* {ad['total']} so‘m\n\n"
        f"📝 Iltimos, yuqoridagi karta raqamiga so'mni yuboring va skrinshot bilan tasdiqlang.\n 🔻Avval pastdagi tugmani bosib so'ng skrinshot yuboring!",
        parse_mode="Markdown",
        reply_markup=markup
    )

    bot.send_message(buyer_id, "⏳ Iltimos, kuting...")
    bot.send_message(seller_id, "✅ Karta ma'lumoti xaridorga yuborildi. \n ⏳ Iltimos, kuting..")
    user_states.pop(seller_id, None)

@bot.message_handler(func=lambda m: user_states.get(m.chat.id, {}).get("step") == "amount")
def enter_amount(msg):
    try:
        amount = float(msg.text)
        if amount < 10:
            return bot.send_message(msg.chat.id, "🚫 Kamida 10 USDT bo'lishi kerak.")
        user_states[msg.chat.id]["amount"] = amount
        user_states[msg.chat.id]["step"] = "price"
        bot.send_message(msg.chat.id, "❗️1 USDT uchun narxni so‘mda kiriting:")
    except:
        bot.send_message(msg.chat.id, "Iltimos, raqam kiriting.")

@bot.message_handler(func=lambda m: user_states.get(m.chat.id, {}).get("step") == "price")
def enter_price(msg):
    try:
        price = float(msg.text)
        seller_id = msg.chat.id
        amount = user_states[seller_id]["amount"]
        final_amount = round(amount - FIXED_COMMISSION_USDT, 2)
        total_sum = round(final_amount * price, 2)
        ad_id = generate_ad_id()

        ad = {
            "id": ad_id,
            "seller_id": seller_id,
            "original_amount": amount,
            "commission": FIXED_COMMISSION_USDT,
            "final_amount": final_amount,
            "price": price,
            "total": total_sum
        }

        ### ✅ SHU YERNI QO‘SHING:
        ads_buffer[ad_id] = ad  # E'lonni vaqtinchalik saqlaymiz

        user_states[seller_id]["step"] = None

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"confirm_{ad_id}"),
            types.InlineKeyboardButton("❌ Bekor qilish", callback_data=f"cancel_{ad_id}")
        )

        bot.send_message(seller_id,
            f"📝 Elon ID: {ad_id}\n"
            f"Kiritilgan USDT: {amount}\n"
            f"Komissiya: {FIXED_COMMISSION_USDT} USDT\n"
            f"Sotuv: {final_amount} USDT\n"
            f"Narx: {price} so‘m\n"
            f"Jami: {total_sum} so‘m",
            reply_markup=markup
        )
    except:
        bot.send_message(msg.chat.id, "❗ Raqam noto‘g‘ri")
        
#Pul yechish tugmasi
@bot.callback_query_handler(func=lambda call: call.data == "withdraw_request")
def withdraw_request_handler(call):
    user_id = str(call.from_user.id)

    bonus = users[user_id].get("bonus", 0)
    if bonus < 10000:
        return bot.answer_callback_query(call.id, "❌ Pul yechish uchun kamida 10000 so‘m kerak.")

    user_states[call.from_user.id] = {"step": "withdraw_card"}
    bot.send_message(call.from_user.id, "💳 Pul yechish uchun kartangiz raqamini yuboring (9860... yoki Uzcard):")

@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_"))
def confirm_ad(call):
    ad_id = call.data.split("_")[1]
    
    # E'lonni ads_buffer dan olish
    ad = ads_buffer.get(ad_id)

    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    # Sotuvchining ID ni to‘g‘ridan-to‘g‘ri saqlash
    ad["seller_id"] = call.from_user.id
    ad["status"] = "active"
    ad["buyer_id"] = None
    ad["total"] = round(ad["final_amount"] * ad["price"])

    confirmed_ads[ad_id] = ad

    # JSON faylga yozamiz
    save_ad_to_json(ad)

    # Vaqtincha e'londan olib tashlaymiz
    del ads_buffer[ad_id]

    bot.edit_message_text(
        f"✅ E'lon tasdiqlandi!\n🆔 ID: `{ad_id}` \n🧾O'z e'lonlaringizni /order komandasini bosib ko'rishingiz mumkin! ",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="Markdown"
    )
    
    

def save_ad_to_json(ad):
    file_path = "elonlar.json"

    if not os.path.exists(file_path):
        with open(file_path, "w") as f:
            json.dump([], f)

    with open(file_path, "r") as f:
        data = json.load(f)

    new_ad = {
        "id": ad.get("id"),
        "seller_id": ad.get("seller_id"),
        "original_amount": ad.get("original_amount"),
        "final_amount": ad.get("final_amount"),
        "price": ad.get("price"),
        "total": ad.get("total"),
        "status": ad.get("status", "active")
    }

    data.append(new_ad)

    with open(file_path, "w") as f:
        json.dump(data, f, indent=2)
    


@bot.message_handler(func=lambda m: m.text == "📥 USDT sotib olish")
def buy_section(msg):
    show_ads_page(msg.chat.id, 1)  # 1-sahifani ko‘rsatish

def show_ads_page(chat_id, page):
    if not confirmed_ads:
        return bot.send_message(chat_id, "📭 E'lon mavjud emas.")

    # E'lonlarni arzon narxdan qimmatga saralash
    sorted_ads = sorted(confirmed_ads.values(), key=lambda x: float(x['price']))
    visible_ads = [ad for ad in sorted_ads if not ad.get("in_progress") and not ad.get("locked")]

    total_pages = ceil(len(visible_ads) / ads_per_page)
    if total_pages == 0:
        return bot.send_message(chat_id, "⛔ Barcha e’lonlar hozirda band.")

    # Sahifa raqamini chegaralash
    page = max(1, min(page, total_pages))
    start = (page - 1) * ads_per_page
    end = start + ads_per_page

    # Avvalgi elonlar tozalansin (faqat sahifa xabari ko‘rinib tursin)
    bot.send_message(chat_id, f"📄 Sahifa {page}/{total_pages}")

    for ad in visible_ads[start:end]:
        if ad["seller_id"] == chat_id:
            bot.send_message(chat_id,
                f"📌 <b>[⚠️ Sizning e'loningiz]</b>\n"
                f"🆔 Elon ID: {ad['id']}\n"
                f"💵 USDT: {ad['final_amount']}\n"
                f"💰 Narx: {ad['price']} so‘m\n"
                f"💳 Jami: {ad['total']} so‘m",
                parse_mode="HTML"
            )
        else:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🛒 Sotib olish", callback_data=f"buy_{ad['id']}"))
            bot.send_message(chat_id,
                f"📌 Elon ID: {ad['id']}\n"
                f"💵 USDT: {ad['final_amount']}\n"
                f"💰 Narx: {ad['price']} so‘m\n"
                f"💳 Jami: {ad['total']} so‘m",
                reply_markup=markup
            )

    # Sahifalash tugmalari
    nav_markup = types.InlineKeyboardMarkup()
    buttons = []
    if page > 1:
        buttons.append(types.InlineKeyboardButton("⏮️ Oldingi", callback_data=f"page_{page-1}"))
    if page < total_pages:
        buttons.append(types.InlineKeyboardButton("⏭️ Keyingi", callback_data=f"page_{page+1}"))
    if buttons:
        nav_markup.row(*buttons)
        bot.send_message(chat_id, "⬇️ Sahifalarni boshqarish:", reply_markup=nav_markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("page_"))
def handle_page_nav(call):
    page = int(call.data.split("_")[1])
    bot.delete_message(call.message.chat.id, call.message.message_id)
    show_ads_page(call.message.chat.id, page)


@bot.callback_query_handler(func=lambda c: c.data.startswith("buy_"))
def buyer_selects_ad(call):
    ad_id = call.data.split("_")[1]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    buyer_id = call.from_user.id

    # ❗ Xaridor o‘z e’lonini xarid qilmoqchi bo‘lsa
    if ad["seller_id"] == buyer_id:
        return bot.answer_callback_query(call.id, "❗ Siz o‘z e’loningizni xarid qila olmaysiz.")

    # 🔐 Xaridorda faol savdo borligini tekshirish
    for other_ad in confirmed_ads.values():
        if other_ad.get("buyer_id") == buyer_id and other_ad.get("in_progress") and not other_ad.get("completed"):
            return bot.answer_callback_query(
                call.id,
                "❗ Sizda faol savdo mavjud. Iltimos, uni yakunlang yoki bekor qiling!"
            )

    # 🔐 Sotuvchi (ya'ni bu foydalanuvchi boshqa elonni tanlayotgan bo‘lsa) faol savdoda bo‘lsa
    for other_ad in confirmed_ads.values():
        if other_ad.get("seller_id") == buyer_id and other_ad.get("in_progress") and not other_ad.get("completed"):
            return bot.answer_callback_query(
                call.id,
                "❗ Siz sotuvchi sifatida faol savdodasz. Xarid qilishdan oldin uni yakunlang yoki bekor qiling!"
            )

    confirmed_ads[ad_id]["buyer_id"] = buyer_id
    seller_id = ad["seller_id"]

    # ❌ Xaridor uchun Bekor qilish tugmasi
    cancel_markup = types.InlineKeyboardMarkup()
    cancel_markup.add(types.InlineKeyboardButton("❌ Bekor qilish", callback_data=f"cancel_trade_{ad_id}"))
    bot.send_message(buyer_id, "🕐 Iltimos, kuting. Sotuvchiga xabar yuborildi.", reply_markup=cancel_markup)

    # ✅ Sotuvchi uchun tasdiqlash yoki bekor qilish
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"accept_trade_{ad_id}"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data=f"reject_trade_{ad_id}")
    )

    bot.send_message(
        seller_id,
        f"🛒 Xaridor e'loningizni tanladi!\n\n🆔 E'lon ID: {ad_id}\n"
        f"💸 Miqdor: {ad['original_amount']} USDT\n"
        f"💰 Narx: {ad['price']} so‘m\n"
        f"📊 Jami: {ad['total']} so‘m\n\n"
        f"⏳ 10 daqiqa ichida savdoni tasdiqlang yoki bekor qiling.",
        reply_markup=markup
    )

    # 10 daqiqa timeout
    def timeout_trade_check():
        time.sleep(600)
        ad_data = confirmed_ads.get(ad_id)
        if ad_data and ad_data.get("buyer_id") == buyer_id and not ad_data.get("confirmed_by_seller"):
            confirmed_ads[ad_id]["buyer_id"] = None
            bot.send_message(seller_id, f"❌ 10 daqiqa ichida javob berilmadi. Savdo bekor qilindi.")
            bot.send_message(buyer_id, f"❌ Sotuvchi savdoni 10 daqiqada tasdiqlamadi. Qaytadan urinib ko‘ring.")

    threading.Thread(target=timeout_trade_check).start()
    
@bot.callback_query_handler(func=lambda c: c.data.startswith("accept_trade_"))
def seller_accepts_trade(call):
    ad_id = call.data.split("_")[2]
    seller_id = call.from_user.id
    ad = confirmed_ads.get(ad_id)

    if not ad or ad.get("seller_id") != seller_id:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi yoki sizga tegishli emas.")

    confirmed_ads[ad_id]["confirmed_by_seller"] = True
    confirmed_ads[ad_id]["in_progress"] = True  # <<< Aktiv savdo sifatida belgilaymiz

    buyer_id = ad.get("buyer_id")
    if not buyer_id:
        return bot.send_message(seller_id, "❌ Xaridor topilmadi.")

    # 💬 Sotuvchiga USDT yuborish uchun manzil va tugma
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("📤 USDT yubordim", callback_data=f"sent_{ad_id}"))

    bot.send_message(
        seller_id,
        f"✅ Savdo tasdiqlandi. Endi quyidagi manzilga USDT yuboring:\n"
        f"🚫 *E'tiborli bo'ling kerakli tarmoq va manzilni tanlang!\n"
        f"‼️ Iltimos ADASHMANG! Noto'g'ri yuborilgan pullarni qaytarib olib bo'lmaydi!*\n"
        f"*To'g'ri va aniq qilib yuboring!*\n\n"
        f"⚠️ Savdoni bekor qilmoqchi bo‘lsangiz \n/admin ga yozing!\n\n"
        f"`{admin_wallet}`\n\n"
        f"*❗️ Diqqat 15 daqiqada USDT yubormasangiz savdo avtomatik tarzda bekor bo'ladi!*",
        parse_mode="Markdown",
        reply_markup=markup
    )

    bot.send_message(
        buyer_id,
        "*✅ Sotuvchi savdoni tasdiqladi.*\n"
        "*USDT ni olish uchun avval to'lovni amalga oshirishingiz kerak!*\n"
        "*⏳ Iltimos, kuting... Sizga to‘lov rekvizitlari beriladi! \n⚠️ Agar 15 daqiqada to'lov rekvizitlari sizga kelmasa savdo avtomatik tarzda bekor bo'ladi!*", parse_mode="Markdown"
    )

    bot.answer_callback_query(call.id, "✅ Tasdiqlandi.")

    # ⏱ 15 daqiqalik timeout: sotuvchi USDT yubormasa savdo bekor qilinadi
    def seller_timeout_checker(ad_id, seller_id, buyer_id):
        time.sleep(900)  # 15 daqiqa
        ad = confirmed_ads.get(ad_id)
        if ad and ad.get("confirmed_by_seller") and not ad.get("usdt_sent_by_seller"):
            confirmed_ads[ad_id]["in_progress"] = False
            confirmed_ads[ad_id]["buyer_id"] = None
            confirmed_ads[ad_id]["confirmed_by_seller"] = False

            bot.send_message(seller_id, f"❌ Siz 15 daqiqa ichida USDT yubormadingiz. Savdo avtomatik bekor qilindi.")
            bot.send_message(buyer_id, f"❌ Sotuvchi 15 daqiqa ichida USDT yubormadi. Savdo bekor qilindi. Qayta urinib ko‘rishingiz mumkin.")

    threading.Thread(target=seller_timeout_checker, args=(ad_id, seller_id, buyer_id)).start()

@bot.callback_query_handler(func=lambda c: c.data.startswith("reject_trade_"))
def seller_rejects_trade(call):
    ad_id = call.data.split("_")[2]
    seller_id = call.from_user.id
    ad = confirmed_ads.get(ad_id)

    if not ad or ad.get("seller_id") != seller_id:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi yoki sizga tegishli emas.")

    if ad.get("confirmed_by_seller"):
        return bot.answer_callback_query(call.id, "⚠️ Siz allaqachon savdoni tasdiqlagansiz. Endi bekor qilib bo‘lmaydi. Bekor qilish uchun adminga yozing!")

    buyer_id = ad.get("buyer_id")  # Avval olamiz!

    confirmed_ads[ad_id]["buyer_id"] = None
    confirmed_ads[ad_id]["in_progress"] = False
    confirmed_ads[ad_id]["locked"] = False

    bot.send_message(seller_id, "❌ Savdoni bekor qildingiz. E'loningiz yana faol holatga qaytdi.")
    if buyer_id:
        bot.send_message(buyer_id, "❌ Sotuvchi savdoni tasdiqlamadi. E'lon bekor qilindi. Boshqa elonni tanlang.")

    bot.answer_callback_query(call.id, "Savdo bekor qilindi.")
    
    
@bot.callback_query_handler(func=lambda c: c.data.startswith("cancel_trade_"))
def cancel_trade_by_buyer(call):
    ad_id = call.data.split("_")[2]
    buyer_id = call.from_user.id
    ad = confirmed_ads.get(ad_id)

    if not ad or ad.get("buyer_id") != buyer_id:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi yoki sizga tegishli emas.")
    
    # ⚠️ Agar sotuvchi allaqachon tasdiqlagan bo‘lsa, xaridor bekor qila olmaydi
    if ad.get("confirmed_by_seller"):
        return bot.answer_callback_query(call.id, "⚠️ Sotuvchi savdoni tasdiqlagan. Endi siz bekor qila olmaysiz. Bekor qilish uchun adminga yozing!")

    confirmed_ads[ad_id]["buyer_id"] = None
    confirmed_ads[ad_id]["in_progress"] = False
    confirmed_ads[ad_id]["locked"] = False

    seller_id = ad.get("seller_id")
    bot.send_message(buyer_id, "❌ Siz savdoni bekor qildingiz. E'lon yana faollashtirildi.")
    bot.send_message(seller_id, "❌ Xaridor savdoni bekor qildi. E'loningiz yana faol.")

    bot.answer_callback_query(call.id, "Savdo bekor qilindi.")

@bot.callback_query_handler(func=lambda c: c.data.startswith("sent_"))
def seller_usdt_sent(call):
    ad_id = call.data.split("_")[1]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return
    seller_id = call.from_user.id
    user_states[seller_id] = {"step": "upload_screenshot", "ad_id": ad_id}
    bot.send_message(seller_id, "📸 USDT yuborganingiz skrinshotini yuboring.")
    bot.answer_callback_query(call.id, "Skrinshot kutilyapti...")

@bot.message_handler(content_types=['photo'])
def handle_photo(msg):
    state = user_states.get(msg.chat.id)
    
    if not state:
        bot.send_message(msg.chat.id, "⚠️ Bosqich aniqlanmadi. Qaytadan urinib ko‘ring.")
        return

    ad_id = state.get("ad_id")
    ad = confirmed_ads.get(ad_id)
    
    if not ad:
        bot.send_message(msg.chat.id, "❌ E'lon topilmadi.")
        return

    if state["step"] == "upload_screenshot":
        caption = (
            f"📤 Sotuvchi USDT yuborganini tasdiqladi!\n\n"
            f"🆔 Sotuvchi ID: <code>/user {ad['seller_id']}</code>\n"
            f"🆔 Xaridor ID: <code>/user {ad['buyer_id']}</code>\n"
            f"🆔 Elon ID: {ad['id']}\n"
            f"💸 <b>USDT miqdori: {ad['original_amount']} Oldizmi??</b>\n"
            f"💵 Narx: {ad['price']} so‘m\n"
            f"📊 Jami: {ad['total']} so‘m\n"
        )
        admin_markup = types.InlineKeyboardMarkup()
        admin_markup.add(types.InlineKeyboardButton("✅ USDTni oldim", callback_data=f"usdt_olindi_{ad['id']}"))
        
        bot.send_photo(ADMIN_ID, msg.photo[-1].file_id, caption=caption, reply_markup=admin_markup, parse_mode= "HTML")
        bot.send_message(msg.chat.id, "✅ Skrinshot yuborildi. Admin tekshiruvni amalga oshiradi. \n⏳ Iltimos, kuting..")
        user_states.pop(msg.chat.id, None)

    elif state["step"] == "upload_screenshot_sum":
        seller_id = ad["seller_id"]
        caption = (
            f"💵 Xaridor to‘lovni amalga oshirganini tasdiqladi.\n\n"
            f"🆔 Elon ID: {ad['id']}\n"
            f"📊 Jami: {ad['total']} so‘m \n\n ‼️<b>Iltimos pulni qabul qilganingizni aniq tekshirib oling!</b>\n 🚫 <b>Chek qalbaki bo'lishi mumkin! yoki pul miqdorida o'zgarish bo'lishi mumkin!</b> \n 🔴 <b>Siz aniq pulni qabul qildingizmi? Pulni olmagan bo'lsangiz /admin komandasini bosing! Admin bilan bog'laning!</b>\n 🔻Agar pulni olgan bo'lsangiz pastdagi tugmani bosing"
        )
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("✅ So‘mni qabul qildim", callback_data=f"som_qabul_{ad['id']}"))
        
        bot.send_photo(seller_id, msg.photo[-1].file_id, caption=caption, reply_markup=markup, parse_mode="HTML")
        bot.send_message(msg.chat.id, "✅ Skrinshot yuborildi. Sotuvchi tekshiradi. \n⏳ Iltimos, kuting..")
        user_states.pop(msg.chat.id, None)
    
    else:
        bot.send_message(msg.chat.id, "⚠️ Bu bosqichda skrinshot kutilmaydi.")
        
@bot.message_handler(func=lambda m: user_states.get(m.chat.id, {}).get("step") == "enter_wallet")
def handle_wallet_address(msg):
    wallet = msg.text.strip()
    state = user_states.get(msg.chat.id)
    ad_id = state["ad_id"]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.send_message(msg.chat.id, "❌ E'lon topilmadi.")

    # 📤 USDT yubordim tugmasi
    admin_markup = types.InlineKeyboardMarkup()
    admin_markup.add(types.InlineKeyboardButton("📤 USDT yubordim", callback_data=f"admin_sent_{ad_id}"))

    caption = (
        f"📥 Xaridor USDT manzilini yubordi:\n\n"
        f"🆔 Xaridor ID: <code>/user {ad['buyer_id']}</code>\n"
        f"🆔 Elon ID: {ad['id']}\n"
        f"💸 Miqdor: <b>{ad['final_amount']} USDT o'tkazing</b>\n"
        f"💳 To‘lov: {ad['total']} so‘m\n\n"
        f"📬 <b>USDT manzili:</b> <code>{wallet}</code>"
    )

    bot.send_message(ADMIN_ID, caption, parse_mode="HTML", reply_markup=admin_markup)
    bot.send_message(msg.chat.id, "✅ Manzil adminga yuborildi. Tez orada USDT sizga yuboriladi. \n⏳ Iltimos, kuting..")
    user_states.pop(msg.chat.id, None)

@bot.callback_query_handler(func=lambda c: c.data.startswith("admin_confirm_"))
def admin_confirms(call):
    ad_id = call.data.split("_")[2]
    ad = confirmed_ads.pop(ad_id, None)
    if ad:
        seller_id = ad["seller_id"]
        buyer_id = ad.get("buyer_id")
        if seller_id:
            bot.send_message(seller_id, "✅ Admin USDT olganini tasdiqladi.")
        if buyer_id:
            bot.send_message(buyer_id, "✅ Savdo yakunlandi. Rahmat!")
            
@bot.callback_query_handler(func=lambda call: call.data.startswith("usdt_olindi_"))
def admin_confirms_usdt(call):
    ad_id = call.data.split("_")[-1]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    seller_id = ad["seller_id"]
    user_states[seller_id] = {"step": "card_info", "ad_id": ad_id}
    
    # ✅ Kuting degan xabar adminga
    bot.send_message(ADMIN_ID, "⏳ Iltimos, kuting...")

    bot.send_message(seller_id, "✅ Admin USDTni oldi.\n\n💳 Endi karta raqamingizni va egasining ism-familiyasini quyidagi formatda yuboring:\n\n`9860xxxx.... - Ism Familiya`\n\n ‼️ Uzcard, Humo karta kiriting! \n💳 Iltimos karta raqamlarni aniq kiriting! Xatolik uchun admin javob bermaydi!")
    bot.answer_callback_query(call.id, "🟢 Sotuvchidan karta ma'lumoti so‘raldi.")
    
@bot.callback_query_handler(func=lambda call: call.data.startswith("summani_tasdiqlash_"))
def buyer_confirm_sum(call):
    ad_id = call.data.split("_")[-1]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    buyer_id = call.from_user.id
    user_states[buyer_id] = {"step": "upload_screenshot_sum", "ad_id": ad_id}

    bot.send_message(buyer_id, "📸 Iltimos, to‘lovga oid skrinshotni yuboring.")
    bot.answer_callback_query(call.id, "✅ Skrinshot yuborishingiz kerak.")
    
@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_fiat_'))
def confirm_fiat_received(call):
    ad_id = call.data.split('_')[-1]
    seller_id = call.from_user.id

    if ad_id in confirmed_ads:
        ad = confirmed_ads[ad_id]
        if ad.get("seller_id") != seller_id:
            bot.answer_callback_query(call.id, "Bu sizning eloningiz emas.")
            return

        buyer_id = ad.get("buyer_id")
        if not buyer_id:
            bot.answer_callback_query(call.id, "Xaridor topilmadi.")
            return

        bot.send_message(buyer_id, "✅ Sotuvchi so‘mni qabul qildi.\n\n🔁 Endi iltimos, *USDT yuborish uchun manzilingizni yuboring (faqat BEP20 yoki TON)*.", parse_mode="Markdown")
        user_states[buyer_id] = f"awaiting_wallet_{ad_id}"
        bot.answer_callback_query(call.id, "Xaridorga manzil so‘rovi yuborildi.")
        
        


        # ✅ Sotuvchiga ham "kuting" xabari
        seller_id = ad.get("seller_id")
        if seller_id:
            bot.send_message(seller_id, "⏳ Iltimos, kuting...")

        del user_states[buyer_id]
    else:
        bot.send_message(buyer_id, "❌ Xatolik: e'lon topilmadi.")
    

        
    # ✅ Sotuvchiga ham "kuting" xabari
    bot.send_message(seller_id, "⏳ Iltimos, kuting...")

    # Xaridorga USDT manzil yuborishni so'raymiz
    user_states[buyer_id] = {"step": "enter_wallet", "ad_id": ad_id}
    bot.send_message(
        buyer_id,
        "✅ Sotuvchi so‘mni qabul qildi!\n\n"
        "📩 Endi USDTni olish uchun USDT manzilingizni yuboring.\n"
        "⚠️ *Faqat* BEP20 yoki TON blokcheynidagi manzillarni yuboring.\n"
        "🚫 *TRC20 manzil yubormang!*",
        parse_mode="Markdown"
    )
    bot.answer_callback_query(call.id, "📩 Xaridordan USDT manzili so‘raldi.")
#oxirgi fayl

@bot.callback_query_handler(func=lambda call: call.data.startswith("som_qabul_"))
def handle_seller_confirms_sum(call):
    ad_id = call.data.split("_")[-1]
    seller_id = call.from_user.id

    if ad_id not in confirmed_ads:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    ad = confirmed_ads[ad_id]
    buyer_id = ad.get("buyer_id")

    if not buyer_id:
        return bot.answer_callback_query(call.id, "❌ Xaridor topilmadi.")

    # Xaridordan USDT manzil so‘rash
    user_states[buyer_id] = {"step": "enter_wallet", "ad_id": ad_id}
    bot.send_message(
        buyer_id,
        "✅ Sotuvchi so‘mni qabul qildi!\n\n"
        "📩 Endi USDTni olish uchun USDT manzilingizni yuboring.\n"
        "⚠️ *Faqat* BEP20, TRC20 va TON blokcheynidagi manzillarni yuboring.\n"
        "🚫 *Agar birjalarga olmoqchi bo'lsangiz USDT adres, MEMO va birja nomini yozib yuboring*\n ⚠️ Iltimos manzillarni aniq yozing! Noto'g'ri yozilgan manzilga admin javob bermaydi!\n 👨‍💻Savollaringiz bo'lsa /admin komandasi orqali yozing! ",
        parse_mode="Markdown"
    )
    bot.send_message(seller_id, "✅ Siz so‘mni qabul qilganingiz tasdiqlandi.")
    bot.answer_callback_query(call.id, "📩 Xaridordan manzil so‘raldi.")
    
@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_sent_"))
def admin_sent_usdt(call):
    ad_id = call.data.split("_")[-1]
    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    buyer_id = ad.get("buyer_id")
    seller_id = ad.get("seller_id")

    # Xaridorga "USDT oldingizmi?" tugmasi bilan
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ USDT oldim", callback_data=f"buyer_got_{ad_id}"))
    bot.send_message(buyer_id,
        "📩 Admin sizga USDT yuborganini tasdiqladi.\n\n"
        "❓ Iltimos, USDT olgan bo‘lsangiz tasdiqlang!\n 👮‍♂ Agar olmagan bo'lsangiz /admin ga yozing!",
        reply_markup=markup
    )

    # ✅ Adminga o'ziga xabar yuborish
    bot.send_message(call.from_user.id, "✅ USDT yuborganingizni tasdiqladingiz. Iltimos, xaridor javobini kuting...")

    # Sotuvchiga ham xabar
    if seller_id:
        bot.send_message(seller_id, "📤 Admin USDT yuborganini xaridorga bildirdi.\nEndi Xaridor USDT ni olganini tasdiqlash kerak!")
    
    bot.answer_callback_query(call.id, "📩 Xaridorga xabar yuborildi.")
    
       
@bot.callback_query_handler(func=lambda call: call.data.startswith("buyer_got_"))
def buyer_got_usdt(call):
    ad_id = call.data.split("_")[-1]
    ad = confirmed_ads.pop(ad_id, None)
    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    seller_id = ad.get("seller_id")
    buyer_id = call.from_user.id

    # Admin uchun xabar
    bot.send_message(ADMIN_ID, f"✅ Xaridor {buyer_id} USDT olganini tasdiqladi.\n🆔 E'lon ID: {ad_id}")

    # Xaridorga xabar
    bot.send_message(buyer_id, f"✅ Tanlangan 🆔 E'lon ID: *{ad_id}* raqamli e'lon yakunlandi. Rahmat!", parse_mode="Markdown")

    # Sotuvchiga xabar
    bot.send_message(seller_id, f"✅ Xaridor USDT ni oldi!\nSavdo yakunlandi.\nSizning 🆔 E'lon ID: *{ad_id}* raqamli e'loningiz o‘chirildi.", parse_mode="Markdown")

    bot.answer_callback_query(call.id, "Tasdiqlangan!")   
    
    
    
@bot.message_handler(commands=['order'])
def handle_order(msg):
    user_id = msg.chat.id
    args = msg.text.strip().split()

    if len(args) == 2 and args[1].isdigit():
        ad_id = args[1]
        ad = confirmed_ads.get(ad_id)

        if not ad:
            return bot.send_message(user_id, "❌ Bunday ID bilan e'lon topilmadi.")

        if ad.get("seller_id") != user_id:
            return bot.send_message(user_id, "❌ Bu e'lon sizga tegishli emas.")

        return bot.send_message(user_id,
            f"📋 E'lon tafsilotlari:\n"
            f"🆔 ID: {ad['id']}\n"
            f"💸 USDT: {ad['final_amount']}\n"
            f"💰 Narx: {ad['price']} so‘m\n"
            f"📊 Jami: {ad['total']} so‘m"
        )

    else:
        own_ads = [ad for ad in confirmed_ads.values() if ad.get("seller_id") == user_id]

        if not own_ads:
            return bot.send_message(user_id, "📭 Sizda hozircha e'lon yo'q.")

        for ad in own_ads:
            text = (
                f"📌 E'lon ID: {ad['id']}\n"
                f"💸 USDT: {ad['final_amount']}\n"
                f"💰 Narx: {ad['price']} so‘m\n"
                f"📊 Jami: {ad['total']} so‘m"
            )

            # ❌ Agar savdo davomida bo‘lsa — o‘chirish tugmasini chiqarmaymiz
            if ad.get("in_progress"):
                text += "\n⚠️ Ushbu e’lon hozirda faol savdoda. O‘chirib bo‘lmaydi."
                bot.send_message(user_id, text)
            else:
                markup = types.InlineKeyboardMarkup()
                markup.add(types.InlineKeyboardButton("🗑 O‘chirish", callback_data=f"delete_ad_{ad['id']}"))
                bot.send_message(user_id, text, reply_markup=markup)
  
            
            
@bot.message_handler(commands=['admin'])
def user_start_chat(msg):
    user_id = msg.chat.id
    user_states[user_id] = {"step": "chat_with_admin"}
    bot.send_message(user_id, "✉️ Admin uchun xabar, rasm, video yoki fayl yuboring.")
    
    
@bot.message_handler(commands=['user'])
def admin_start_chat(msg):
    if msg.chat.id != ADMIN_ID:
        return bot.send_message(msg.chat.id, "❌ Siz admin emassiz.")
    
    args = msg.text.strip().split()
    if len(args) != 2 or not args[1].isdigit():
        return bot.send_message(msg.chat.id, "⚠️ Foydalanuvchi ID ni kiriting: /user 123456789")
    
    target_id = int(args[1])
    user_states[msg.chat.id] = {"step": "chat_with_user", "target_id": target_id}
    bot.send_message(msg.chat.id, f"✉️ Endi foydalanuvchi {target_id} ga xabar, rasm, video yoki fayl yuboring.")
    
    
@bot.message_handler(content_types=['text', 'photo', 'video', 'document'])
def chat_handler(msg):
    state = user_states.get(msg.chat.id)
    if not state:
        return

    # === Foydalanuvchi → Admin
    if state["step"] == "chat_with_admin":
        user_id = msg.chat.id
        caption = f"📨 Yangi xabar:\n👤 Foydalanuvchi ID: <code>/user {user_id}</code>"
        
        if msg.content_type == 'text':
            bot.send_message(ADMIN_ID, f"{caption}\n\n{msg.text}", parse_mode="HTML")
        elif msg.content_type == 'photo':
            bot.send_photo(ADMIN_ID, msg.photo[-1].file_id, caption=caption, parse_mode="HTML")
        elif msg.content_type == 'video':
            bot.send_video(ADMIN_ID, msg.video.file_id, caption=caption, parse_mode="HTML")
        elif msg.content_type == 'document':
            bot.send_document(ADMIN_ID, msg.document.file_id, caption=caption, parse_mode="HTML")

        bot.send_message(msg.chat.id, "✅ Xabaringiz adminga yuborildi.")

    # === Admin → Foydalanuvchi
    elif state["step"] == "chat_with_user":
        target_id = state["target_id"]
        try:
            if msg.content_type == 'text':
                bot.send_message(target_id, f"👮‍♂️ Admin: Adminga xabar uchun /admin bosing!\n{msg.text}")
            elif msg.content_type == 'photo':
                bot.send_photo(target_id, msg.photo[-1].file_id, caption="👮‍♂️ Admin rasm yubordi")
            elif msg.content_type == 'video':
                bot.send_video(target_id, msg.video.file_id, caption="👮‍♂️ Admin video yubordi")
            elif msg.content_type == 'document':
                bot.send_document(target_id, msg.document.file_id, caption="👮‍♂️ Admin fayl yubordi")
            bot.send_message(msg.chat.id, "✅ Yuborildi.")
        except Exception as e:
            bot.send_message(msg.chat.id, f"❌ Xatolik: {e}")
    
    

@bot.message_handler(commands=['order'])
def handle_order(msg):
    user_id = msg.chat.id
    parts = msg.text.strip().split()

    # ID ko‘rsatilgan bo‘lsa: /order 12345678
    if len(parts) == 2 and parts[1].isdigit():
        ad_id = parts[1]
        ad = confirmed_ads.get(ad_id)

        if not ad:
            return bot.send_message(user_id, "❌ Bunday ID bilan e'lon topilmadi.")

        if ad.get("seller_id") != user_id:
            return bot.send_message(user_id, "❌ Bu e'lon sizga tegishli emas.")

        bot.send_message(user_id,
            f"📋 E'lon tafsilotlari:\n"
            f"🆔 ID: {ad['id']}\n"
            f"💸 USDT: {ad['final_amount']}\n"
            f"💰 Narx: {ad['price']} so‘m\n"
            f"📊 Jami: {ad['total']} so‘m"
        )
    
    # Hech narsa yozilmasa: /order
    else:
        user_ads = [ad for ad in confirmed_ads.values() if ad.get("seller_id") == user_id]
        if not user_ads:
            return bot.send_message(user_id, "📭 Sizda hali e'lonlar yo'q.")
        
        for ad in user_ads:
            bot.send_message(user_id,
                f"📌 ID: {ad['id']}\n"
                f"💸 USDT: {ad['final_amount']}\n"
                f"💰 Narx: {ad['price']} so‘m\n"
                f"📊 Jami: {ad['total']} so‘m"
            )

#order ochirish
@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_ad_"))
def delete_own_ad(call):
    ad_id = call.data.split("_")[-1]
    seller_id = call.from_user.id

    ad = confirmed_ads.get(ad_id)
    if not ad:
        return bot.answer_callback_query(call.id, "❌ E'lon topilmadi.")

    if ad.get("seller_id") != seller_id:
        return bot.answer_callback_query(call.id, "❌ Bu sizning e'loningiz emas.")

    # E'londan butunlay o‘chiramiz
    del confirmed_ads[ad_id]

    bot.edit_message_text("🗑 E'lon muvaffaqiyatli o‘chirildi.", call.message.chat.id, call.message.message_id)
    bot.answer_callback_query(call.id, "✅ O‘chirildi.")
    


    

    
print("🚀 Bot ishga tushdi...")
bot.infinity_polling()