"""
Berlin Son Sığınak (Zombi / Kıyamet Rol Oyunu) Modülü
- Gece / Gündüz döngüsü
- Roller: Doktor, Gözcü, Hain (Enfekte), Hayatta Kalan
- Kaynak, cephane ve koruma mekaniği
- DM gece eylemleri (Hain saldırısı, Doktor iyileştirmesi, Gözcü teftişi)
- Sabah olay bülteni ve oylama / eleme turu
"""
import random
import threading
from telebot import types

class SonSiginakManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> game_state
        self.lock = threading.Lock()

    def create_lobby(self, chat_id, host_user):
        with self.lock:
            if chat_id in self.active_games:
                return False, "Sığınakta zaten devam eden bir oyun veya lobi var!"

            state = {
                "chat_id": chat_id,
                "host_id": host_user.id,
                "status": "lobby",
                "day": 1,
                "players": {
                    host_user.id: {
                        "name": host_user.first_name,
                        "role": "Hayatta Kalan",
                        "alive": True,
                        "ammo": 2,
                        "resources": 3,
                        "protected": False,
                        "night_target": None,
                        "vote_target": None
                    }
                },
                "night_actions": {},
                "msg_id": None
            }
            self.active_games[chat_id] = state

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("🧟 Sığınağa Katıl", callback_data=f"siginak_join_{chat_id}"),
            types.InlineKeyboardButton("🚪 Kapıları Kilitle & Başlat", callback_data=f"siginak_start_{chat_id}")
        )
        msg = self.bot.send_message(
            chat_id,
            f"🧟 <b>SON SIĞINAK: KIYAMET LOBİSİ</b>\n\n"
            f"Zombi salgını şehri yok etti. Sığınak kapısı henüz açık!\n"
            f"👑 Lider: <b>{host_user.first_name}</b>\n"
            f"👥 Sığınaktakiler (1):\n• {host_user.first_name}\n\n"
            f"<i>En az 3 hayatta kalan gereklidir.</i>",
            reply_markup=markup,
            parse_mode="HTML"
        )
        state["msg_id"] = msg.message_id
        return True, "Lobi kuruldu."

    def join_lobby(self, chat_id, user):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "lobby":
                return False, "Lobi açık değil!"
            if user.id in state["players"]:
                return False, "Zaten sığınaktasınız!"

            state["players"][user.id] = {
                "name": user.first_name,
                "role": "Hayatta Kalan",
                "alive": True,
                "ammo": 2,
                "resources": 3,
                "protected": False,
                "night_target": None,
                "vote_target": None
            }
            p_names = [p["name"] for p in state["players"].values()]

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("🧟 Sığınağa Katıl", callback_data=f"siginak_join_{chat_id}"),
            types.InlineKeyboardButton("🚪 Kapıları Kilitle & Başlat", callback_data=f"siginak_start_{chat_id}")
        )
        self.bot.edit_message_text(
            f"🧟 <b>SON SIĞINAK: KIYAMET LOBİSİ</b>\n\n"
            f"👥 Sığınaktakiler ({len(p_names)}):\n" + "\n".join([f"• {n}" for n in p_names]) + "\n\n"
            f"<i>En az 3 hayatta kalan gereklidir.</i>",
            chat_id,
            state["msg_id"],
            reply_markup=markup,
            parse_mode="HTML"
        )
        return True, "Sığınağa katıldınız."

    def start_game(self, chat_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "lobby":
                return False, "Lobi bulunamadı!"
            pids = list(state["players"].keys())
            if len(pids) < 3:
                return False, "En az 3 kişi olmalı!"

            # Rol dağıtımı
            random.shuffle(pids)
            hain_id = pids[0]
            doktor_id = pids[1]
            gozcu_id = pids[2] if len(pids) >= 4 else None

            state["players"][hain_id]["role"] = "Hain (Enfekte)"
            state["players"][doktor_id]["role"] = "Doktor"
            if gozcu_id:
                state["players"][gozcu_id]["role"] = "Gözcü"

            state["status"] = "night"

        # Rolleri DM ile gönder
        for pid, pdata in state["players"].items():
            role_desc = {
                "Hain (Enfekte)": "🩸 <b>SEN ENFEKTE BİR HAİNSİN!</b>\nGece birini ısırarak zombiye dönüştür veya saf dışı bırak!",
                "Doktor": "💉 <b>SEN DOKTORSUN!</b>\nGece bir kişiyi tedavi ederek enfeksiyondan koruyabilirsin.",
                "Gözcü": "🔭 <b>SEN GÖZCÜSÜN!</b>\nGece bir kişiyi gizlice gözetleyip hain olup olmadığını anlayabilirsin.",
                "Hayatta Kalan": "🛡️ <b>SEN HAYATTA KALANSIN!</b>\nKaynaklarını ve cephaneni akıllıca kullanarak sabah oylamasında hayatta kal!"
            }.get(pdata["role"])
            try:
                self.bot.send_message(pid, f"🌑 <b>SIĞINAK ROLÜNÜZ</b>\n\n{role_desc}", parse_mode="HTML")
            except Exception:
                pass

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🌙 Gece Eylemini Tamamla", callback_data=f"siginak_morning_{chat_id}"))
        self.bot.send_message(
            chat_id,
            f"🌑 <b>GECE 1 ÇÖKTÜ!</b>\n\n"
            f"Sığınak kapıları kilitlendi, jeneratör sustu.\n"
            f"Karanlıkta fısıltılar duyuluyor... Roller DM ile dağıtıldı.\n"
            f"Doktor, Gözcü ve Enfekte Hain eylemlerini yaptıktan sonra sabah olacak!",
            reply_markup=markup,
            parse_mode="HTML"
        )
        return True, "Oyun başladı."

    def trigger_morning(self, chat_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "night":
                return False, "Gece aşamasında değil!"
            state["status"] = "day"
            state["day"] += 1

            # Rastgele bir olay / sabah bülteni
            alive_players = [p for p in state["players"].values() if p["alive"]]

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🗳️ Haini Oyla", callback_data=f"siginak_dayvote_{chat_id}"))
        self.bot.send_message(
            chat_id,
            f"☀️ <b>SABAH OLDU! GÜN {state['day']}</b>\n\n"
            f"Güneş sığınağın pencerelerine vurdu. Herkes derin bir nefes aldı.\n"
            f"👥 Hayatta Kalanlar ({len(alive_players)}):\n" +
            "\n".join([f"• <b>{p['name']}</b> (Cephane: {p['ammo']}, Kaynak: {p['resources']})" for p in alive_players]) +
            f"\n\nAranızdaki Haini bulmak için şüphelileri tartışın ve oylamaya geçin!",
            reply_markup=markup,
            parse_mode="HTML"
        )
        return True, "Sabah oldu."
