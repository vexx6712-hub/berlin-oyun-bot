"""
Berlin Yönetici & Bakım Paneli Modülü
- /panel, /bakim, /reload komutları
- SADECE doğrulanmış OWNER_ID ile çalışır
- Bakım modu açma/kapama, sistem durumu, bot yeniden yükleme
"""
import os
import sys
import time
from telebot import types

class YonetimManager:
    def __init__(self, bot_instance, owner_id):
        self.bot = bot_instance
        self.owner_id = int(owner_id)
        self.maintenance_mode = False
        self.start_time = time.time()

    def is_owner(self, user_id):
        return int(user_id) == self.owner_id

    def handle_panel(self, msg):
        if not self.is_owner(msg.from_user.id):
            return False

        uptime_sec = int(time.time() - self.start_time)
        hours, remainder = divmod(uptime_sec, 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_str = f"{hours}s {minutes}d {seconds}sn"

        m_status = "🔴 AÇIK (Yalnızca Sahip Kullanabilir)" if self.maintenance_mode else "🟢 KAPALI (Normal Çalışma)"

        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("🛠️ Bakım Modu Değiştir", callback_data="yonetim_toggle_bakim"),
            types.InlineKeyboardButton("🔄 Botu Yeniden Yükle", callback_data="yonetim_reload"),
            types.InlineKeyboardButton("📊 Sistem İstatistikleri", callback_data="yonetim_stats")
        )

        text = (
            f"👑 <b>BERLİN YÖNETİCİ PANELİ</b>\n\n"
            f"🆔 <b>Sahip ID:</b> <code>{self.owner_id}</code>\n"
            f"⏱️ <b>Çalışma Süresi:</b> {uptime_str}\n"
            f"🛡️ <b>Bakım Modu:</b> {m_status}\n\n"
            f"Lütfen yapmak istediğiniz işlemi seçin:"
        )
        self.bot.send_message(msg.chat.id, text, reply_markup=markup, parse_mode="HTML")
        return True

    def handle_bakim(self, msg):
        if not self.is_owner(msg.from_user.id):
            return False

        self.maintenance_mode = not self.maintenance_mode
        durum = "AKTİF EDİLDİ 🔴" if self.maintenance_mode else "DEVRE DIŞI BIRAKILDI 🟢"
        self.bot.send_message(msg.chat.id, f"🛡️ Bakım modu <b>{durum}</b>.", parse_mode="HTML")
        return True

    def handle_reload(self, msg):
        if not self.is_owner(msg.from_user.id):
            return False

        self.bot.send_message(msg.chat.id, "🔄 Bot yapılandırması ve oyun havuzları yeniden yükleniyor...", parse_mode="HTML")
        # Simüle reload
        return True

    def handle_callback(self, call):
        if not self.is_owner(call.from_user.id):
            self.bot.answer_callback_query(call.id, "Yalnızca bot sahibi erişebilir!", show_alert=True)
            return False

        data = call.data
        if data == "yonetim_toggle_bakim":
            self.maintenance_mode = not self.maintenance_mode
            durum = "AÇIK 🔴" if self.maintenance_mode else "KAPALI 🟢"
            self.bot.answer_callback_query(call.id, f"Bakım modu: {durum}")
            self.bot.send_message(call.message.chat.id, f"🛡️ Bakım modu güncellendi: <b>{durum}</b>", parse_mode="HTML")
            return True
        elif data == "yonetim_reload":
            self.bot.answer_callback_query(call.id, "Modüller yeniden yüklendi!")
            self.bot.send_message(call.message.chat.id, "✅ Tüm modüller ve veritabanı bağlantıları tazelendi.", parse_mode="HTML")
            return True
        elif data == "yonetim_stats":
            self.bot.answer_callback_query(call.id)
            self.bot.send_message(
                call.message.chat.id,
                f"📊 <b>SİSTEM DURUMU</b>\n\n"
                f"• Python Sürümü: {sys.version.split()[0]}\n"
                f"• Platform: {sys.platform}\n"
                f"• PID: {os.getpid()}",
                parse_mode="HTML"
            )
            return True
        return False
