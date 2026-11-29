"""
Berlin Sahtekâr (İmpostor) Modülü
- Lobi sistemi: oyuncu katılma, lobi başlatma (en az 3 oyuncu)
- Gizli kelime dağıtımı: Normal oyunculara gizli kelime, sahtekâra 'SAHTEKÂR' rolü
- Soru/Cevap turu ve ardından oylama & eleme turu
- Sahtekâr bulunursa masumlar, bulunamazsa sahtekâr kazanır
"""
import random
import threading
from telebot import types

SAHTEKAR_KELIMELER = [
    "KÜTÜPHANE", "HAVAALANI", "RESTORAN", "TELEFON", "DENİZ",
    "YAĞMUR", "GECE", "TATİL", "DÜĞÜN", "FUTBOL",
    "KAHVE", "OKUL", "SİNEMA", "HASTANE", "OTEL",
    "METRO", "ARABA", "ORMAN", "KÖPRÜ", "PARK",
    "MARKET", "BİSİKLET", "GAZETE", "MÜZİK", "FOTOĞRAF"
]

class SahtekarManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> game_state
        self.lock = threading.Lock()

    def create_lobby(self, chat_id, host_user):
        with self.lock:
            if chat_id in self.active_games:
                return False, "Bu grupta zaten aktif bir Sahtekâr oyunu veya lobisi var!"

            state = {
                "chat_id": chat_id,
                "host_id": host_user.id,
                "status": "lobby", # lobby, question_phase, vote_phase, finished
                "players": {host_user.id: {"name": host_user.first_name, "is_impostor": False, "voted_for": None}},
                "impostor_id": None,
                "secret_word": None,
                "votes": {}, # target_id -> count
                "msg_id": None
            }
            self.active_games[chat_id] = state

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✋ Katıl", callback_data=f"sahtekar_join_{chat_id}"),
            types.InlineKeyboardButton("▶️ Başlat", callback_data=f"sahtekar_start_{chat_id}")
        )
        msg = self.bot.send_message(
            chat_id,
            f"🎭 <b>SAHTEKÂR LOBİSİ AÇILDI!</b>\n\n"
            f"👑 Kurucu: <b>{host_user.first_name}</b>\n"
            f"👥 Katılanlar (1):\n• {host_user.first_name}\n\n"
            f"<i>Oyunu başlatmak için en az 3 kişi katılmalıdır.</i>",
            reply_markup=markup,
            parse_mode="HTML"
        )
        state["msg_id"] = msg.message_id
        return True, "Lobi açıldı."

    def join_lobby(self, chat_id, user):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "lobby":
                return False, "Aktif bir Sahtekâr lobisi yok!"
            if user.id in state["players"]:
                return False, "Zaten lobiye katıldınız!"

            state["players"][user.id] = {"name": user.first_name, "is_impostor": False, "voted_for": None}
            p_names = [p["name"] for p in state["players"].values()]

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✋ Katıl", callback_data=f"sahtekar_join_{chat_id}"),
            types.InlineKeyboardButton("▶️ Başlat", callback_data=f"sahtekar_start_{chat_id}")
        )
        self.bot.edit_message_text(
            f"🎭 <b>SAHTEKÂR LOBİSİ AÇILDI!</b>\n\n"
            f"👥 Katılanlar ({len(p_names)}):\n" + "\n".join([f"• {n}" for n in p_names]) + "\n\n"
            f"<i>Oyunu başlatmak için en az 3 kişi katılmalıdır.</i>",
            chat_id,
            state["msg_id"],
            reply_markup=markup,
            parse_mode="HTML"
        )
        return True, "Lobiye katıldınız."

    def start_game(self, chat_id, user_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "lobby":
                return False, "Lobi bulunamadı!"
            if len(state["players"]) < 3:
                return False, "Oyunu başlatmak için en az 3 oyuncu gereklidir!"

            word = random.choice(SAHTEKAR_KELIMELER)
            impostor_id = random.choice(list(state["players"].keys()))
            state["secret_word"] = word
            state["impostor_id"] = impostor_id
            state["status"] = "playing"

            for pid in state["players"]:
                state["players"][pid]["is_impostor"] = (pid == impostor_id)

        # Oyunculara özelden rollerini ve kelimelerini gönder
        for pid, pdata in state["players"].items():
            try:
                if pid == impostor_id:
                    self.bot.send_message(
                        pid,
                        "🎭 <b>SEN SAHTEKÂRSIN (İMPOSİTÖR)!</b>\n\n"
                        "Gizli kelimeyi bilmiyorsun! Gruptaki konuşmaları iyi dinle, "
                        "kendini belli etme ve diğer oyuncuların şüphesini başka yöne çek!",
                        parse_mode="HTML"
                    )
                else:
                    self.bot.send_message(
                        pid,
                        f"👥 <b>SEN MASUM BİR VATANDAŞSIN!</b>\n\n"
                        f"🎯 <b>GİZLİ KELİME:</b> <code>{word}</code>\n\n"
                        f"Grupta kelimeyi açık etmeden ipucu vererek konuşun ve aranızdaki SAHTEKÂRI bulun!",
                        parse_mode="HTML"
                    )
            except Exception:
                pass

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🗳️ Oylamayı Başlat", callback_data=f"sahtekar_vote_start_{chat_id}"))
        self.bot.send_message(
            chat_id,
            f"🎭 <b>SAHTEKÂR OYUNU BAŞLADI!</b>\n\n"
            f"🃏 Roller ve gizli kelime herkese DM ile gönderildi!\n"
            f"🗣️ Herkes sırayla kelimeyle ilgili konuşsun veya ipucu versin.\n"
            f"Tartışma bittiğinde aşağıdaki butona dokunarak oylamaya geçin!",
            reply_markup=markup,
            parse_mode="HTML"
        )
        return True, "Oyun başladı."

    def start_voting(self, chat_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "playing":
                return False, "Oylama başlatılamaz!"
            state["status"] = "vote_phase"
            state["votes"] = {pid: 0 for pid in state["players"]}

        markup = types.InlineKeyboardMarkup(row_width=2)
        buttons = []
        for pid, pdata in state["players"].items():
            buttons.append(types.InlineKeyboardButton(f"🗳️ {pdata['name']}", callback_data=f"sahtekar_cast_{chat_id}_{pid}"))
        markup.add(*buttons)

        self.bot.send_message(
            chat_id,
            "🗳️ <b>OYLAMA BAŞLADI!</b>\n\n"
            "Sizce aranızdaki SAHTEKÂR kim? Aşağıdaki butonlardan şüphelendiğiniz oyuncuya oy verin!",
            reply_markup=markup,
            parse_mode="HTML"
        )
        return True, "Oylama başladı."

    def cast_vote(self, chat_id, voter_id, target_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "vote_phase":
                return False, "Aktif oylama yok!"
            if voter_id not in state["players"]:
                return False, "Bu oyunda değilsiniz!"
            if state["players"][voter_id]["voted_for"] is not None:
                return False, "Zaten oy kullandınız!"

            state["players"][voter_id]["voted_for"] = target_id
            state["votes"][target_id] = state["votes"].get(target_id, 0) + 1

            total_voted = sum(1 for p in state["players"].values() if p["voted_for"] is not None)
            all_voted = (total_voted >= len(state["players"]))

        if all_voted:
            self._conclude_game(chat_id)
            return True, "Oyun sonuçlandı!"
        return True, "Oyunuz kaydedildi."

    def _conclude_game(self, chat_id):
        with self.lock:
            state = self.active_games.pop(chat_id, None)
        if not state:
            return

        votes = state["votes"]
        most_voted_id = max(votes, key=votes.get)
        impostor_id = state["impostor_id"]
        impostor_name = state["players"][impostor_id]["name"]
        word = state["secret_word"]

        if most_voted_id == impostor_id:
            res_text = (
                f"🎉 <b>MASUMLAR KAZANDI!</b>\n\n"
                f"🕵️ En çok oyu alan <b>{impostor_name}</b> gerçekten SAHTEKÂR idi!\n"
                f"🎯 Gizli kelime: <b>{word}</b>\n"
                f"Tebrikler masumlar!"
            )
        else:
            voted_name = state["players"][most_voted_id]["name"]
            res_text = (
                f"😈 <b>SAHTEKÂR KAZANDI!</b>\n\n"
                f"❌ Masum <b>{voted_name}</b> elendi!\n"
                f"🎭 Gerçek SAHTEKÂR <b>{impostor_name}</b> aranızdan sıyrıldı!\n"
                f"🎯 Gizli kelime: <b>{word}</b> idi!"
            )
        self.bot.send_message(chat_id, res_text, parse_mode="HTML")
