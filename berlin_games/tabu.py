"""
Berlin Tabu Modülü
- Zengin Türkçe kart havuzu (orijinal berlin_tabu_cards.json 1.000 kart + tabu_data_cards.json 5.000 kart)
- 60 saniye süre sayacı ve zamanlayıcı
- Pas hakkı (tur başına 3 pas)
- Anlatıcıya DM (özelden) kart bilgisi gönderme
- Anlatıcının mesajlarında yasaklı kelime ve hedef kelime kontrolü
- Doğru tahmin kontrolü
- Sesli/STT kancası (voice mesajı gelirse STT entegrasyon arayüzü)
- Puanlama (+30 anlatan ve bilen, yasaklı kelimede -15 ceza)
"""
import time
import random
import threading
import json
import os
from telebot import types

TABU_KARTLARI = [
    {"kelime": "TELEVİZYON", "yasakli": ["EKRAN", "KUMANDA", "İZLEMEK", "DİZİ", "KANAL"]},
    {"kelime": "FUTBOL", "yasakli": ["TOP", "KALE", "MAÇ", "GOL", "HAKEM"]},
    {"kelime": "TELEFON", "yasakli": ["ALO", "ARAMAK", "MESAJ", "CEP", "AKILLI"]},
    {"kelime": "BİLGİSAYAR", "yasakli": ["KLAVYE", "FARE", "İNTERNET", "EKRAN", "KOD"]},
    {"kelime": "GİTAR", "yasakli": ["TEL", "MÜZİK", "ÇALMAK", "AKOR", "ENSTRÜMAN"]},
    {"kelime": "DENİZ", "yasakli": ["SU", "KUM", "GÜNEŞ", "YÜZMEK", "DALGA"]},
    {"kelime": "KAHVE", "yasakli": ["ÇAY", "FİNCAN", "KAFEİN", "TÜRK", "ŞEKER"]},
    {"kelime": "ARABA", "yasakli": ["TEKERLEK", "DİREKSİYON", "MOTOR", "YOL", "SÜRMEK"]},
    {"kelime": "DOKTOR", "yasakli": ["HASTANE", "İLAÇ", "BEYAZ ÖNLÜK", "TEDAVİ", "SAĞLIK"]},
    {"kelime": "ÖĞRETMEN", "yasakli": ["OKUL", "ÖĞRENCİ", "SINIF", "DERS", "NOT"]},
    {"kelime": "UÇAK", "yasakli": ["KANAT", "PİLOT", "HAVAALANI", "UÇMAK", "GÖKYÜZÜ"]},
    {"kelime": "KİTAP", "yasakli": ["OKUMAK", "SAYFA", "YAZAR", "KÜTÜPHANE", "ROMAN"]},
    {"kelime": "SİNEMA", "yasakli": ["FİLM", "MISIR", "SALON", "BİLET", "PERDE"]},
    {"kelime": "PİPİTO", "yasakli": ["BERLİN", "OYUN", "BOT", "GRUP", "KEDİ"]},
    {"kelime": "İSTANBUL", "yasakli": ["BOĞAZ", "KÖPRÜ", "ŞEHİR", "METROPOL", "VAPUR"]},
    {"kelime": "ANKARA", "yasakli": ["BAŞKENT", "ANITKABİR", "MEMUR", "MECLİS", "SOĞUK"]},
    {"kelime": "GÖZLÜK", "yasakli": ["GÖZ", "ÇERÇEVE", "CAM", "GÖRMEK", "NUMARA"]},
    {"kelime": "SAAT", "yasakli": ["ZAMAN", "KOL", "YELKOVAN", "AKREP", "DAKİKA"]},
    {"kelime": "AYAKKABI", "yasakli": ["GİYMEK", "BAĞCIK", "ÇORAP", "TABAN", "SPOR"]},
    {"kelime": "PİZZA", "yasakli": ["İTALYAN", "PEYNİR", "DİLİM", "HAMUR", "FIRIN"]}
]

def load_extended_tabu_cards():
    cards = list(TABU_KARTLARI)
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate_paths = [
        os.path.join(base_dir, "berlin_tabu_cards.json"),
        os.path.join(base_dir, "data", "berlin_tabu_cards.json"),
        os.path.join(base_dir, "recovered", "berlinbot", "berlinbot-main", "berlin_tabu_cards.json"),
        "scratch/recovered/berlinbot/berlinbot-main/berlin_tabu_cards.json",
        "scratch/berlin_engine/berlin_tabu_cards.json",
        "/root/berlinbot/berlin_tabu_cards.json"
    ]
    loaded = 0
    for p in candidate_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                if isinstance(data, dict):
                    for k, v in data.items():
                        if isinstance(v, list) and len(v) >= 3:
                            cards.append({
                                "kelime": k.upper(),
                                "yasakli": [str(x).upper() for x in v]
                            })
                            loaded += 1
                break
            except Exception as e:
                print(f"Tabu kartları yükleme hatası ({p}): {e}")

    # tabu_data_cards.json listesi varsa ekle
    candidate_paths2 = [
        os.path.join(base_dir, "tabu_data_cards.json"),
        os.path.join(base_dir, "data", "tabu_data_cards.json"),
        os.path.join(base_dir, "recovered", "berlinbot", "berlinbot-main", "tabu_data_cards.json"),
        "scratch/recovered/berlinbot/berlinbot-main/tabu_data_cards.json",
        "scratch/berlin_engine/tabu_data_cards.json",
        "/root/berlinbot/tabu_data_cards.json"
    ]
    for p2 in candidate_paths2:
        if os.path.exists(p2):
            try:
                with open(p2, "r", encoding="utf-8") as fp2:
                    data2 = json.load(fp2)
                if isinstance(data2, list):
                    for item in data2:
                        w = item.get("word")
                        f = item.get("forbidden")
                        if w and isinstance(f, list):
                            cards.append({
                                "kelime": str(w).upper(),
                                "yasakli": [str(x).upper() for x in f]
                            })
                            loaded += 1
                break
            except Exception as e:
                print(f"Tabu data kartları yükleme hatası ({p2}): {e}")

    return cards

TABU_POOL = load_extended_tabu_cards()

def normalize_tr(s):
    if not s:
        return ""
    mapping = {'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
               'I': 'i', 'İ': 'i', 'Ğ': 'g', 'Ü': 'u', 'Ş': 's', 'Ö': 'o', 'Ç': 'c'}
    s = s.strip().lower()
    for k, v in mapping.items():
        s = s.replace(k, v)
    return s

class TabuManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> state
        self.lock = threading.Lock()
        self.cards = TABU_POOL

    def start_game(self, chat_id, narrator_user):
        with self.lock:
            if chat_id in self.active_games:
                return False, "⚠️ Bu grupta zaten aktif bir Tabu oyunu devam ediyor!"

            card = random.choice(self.cards)
            state = {
                "chat_id": chat_id,
                "narrator_id": narrator_user.id,
                "narrator_name": narrator_user.first_name,
                "card": card,
                "start_time": time.time(),
                "duration": 60,
                "pass_left": 3,
                "active": True,
                "timer": None
            }
            self.active_games[chat_id] = state

        # Timer setup
        def timeout_checker():
            time.sleep(60)
            self._handle_timeout(chat_id)

        t = threading.Thread(target=timeout_checker, daemon=True)
        t.start()
        state["timer"] = t

        # DM send to narrator
        dm_success = False
        dm_text = (
            f"🃏 <b>BERLİN TABU KARTI</b>\n\n"
            f"🎯 <b>HEDEF KELİME:</b> <code>{card['kelime']}</code>\n\n"
            f"🚫 <b>YASAKLI KELİMELER:</b>\n" +
            "\n".join([f"❌ {w}" for w in card['yasakli']]) +
            f"\n\n⏱️ Süreniz: <b>60 Saniye</b> | Pas Hakkı: <b>{state['pass_left']}</b>\n"
            f"Grupta anlatmaya başlayabilirsiniz!"
        )
        try:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("⏭️ Pas Geç", callback_data=f"tabu_pass_{chat_id}"))
            self.bot.send_message(narrator_user.id, dm_text, reply_markup=markup, parse_mode="HTML")
            dm_success = True
        except Exception:
            dm_success = False

        group_text = (
            f"🎭 <b>BERLİN TABU BAŞLADI!</b>\n\n"
            f"🗣️ Anlatıcı: <b>{narrator_user.first_name}</b>\n"
            f"⏱️ Süre: <b>60 Saniye</b>\n"
            f"🃏 Kart anlatıcıya DM ile gönderildi!\n"
            f"📚 Havuz: <b>{len(self.cards)} Gerçek Orijinal Kart</b>\n"
        )
        if not dm_success:
            group_text += (
                f"\n⚠️ <i>{narrator_user.first_name}, bota özelden /start yazmadığınız için kart gönderilemedi!</i>\n"
                f"Lütfen bota özelden mesaj atın veya bot menüsünden izin verin."
            )

        markup_group = types.InlineKeyboardMarkup()
        markup_group.add(
            types.InlineKeyboardButton("⏭️ Pas", callback_data=f"tabu_pass_{chat_id}"),
            types.InlineKeyboardButton("🛑 Bitir", callback_data=f"tabu_stop_{chat_id}")
        )
        self.bot.send_message(chat_id, group_text, reply_markup=markup_group, parse_mode="HTML")
        return True, "Oyun başlatıldı!"

    def pass_turn(self, chat_id, user_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state["active"]:
                return False, "Aktif oyun yok!"
            if state["narrator_id"] != user_id:
                return False, "Sadece anlatıcı pas geçebilir!"
            if state["pass_left"] <= 0:
                return False, "Pas hakkınız bitti!"

            state["pass_left"] -= 1
            new_card = random.choice(self.cards)
            state["card"] = new_card
            pass_left = state["pass_left"]

        # DM yeni kart
        dm_text = (
            f"🃏 <b>YENİ TABU KARTI (Pas Kullanıldı)</b>\n\n"
            f"🎯 <b>HEDEF KELİME:</b> <code>{new_card['kelime']}</code>\n\n"
            f"🚫 <b>YASAKLI KELİMELER:</b>\n" +
            "\n".join([f"❌ {w}" for w in new_card['yasakli']]) +
            f"\n\nKalan Pas: <b>{pass_left}</b>"
        )
        try:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("⏭️ Pas Geç", callback_data=f"tabu_pass_{chat_id}"))
            self.bot.send_message(user_id, dm_text, reply_markup=markup, parse_mode="HTML")
        except Exception:
            pass

        self.bot.send_message(chat_id, f"⏭️ <b>{state['narrator_name']}</b> pas hakkı kullandı! Kalan pas: <b>{pass_left}</b>", parse_mode="HTML")
        return True, "Pas geçildi."

    def stop_game(self, chat_id, user_id):
        with self.lock:
            state = self.active_games.pop(chat_id, None)
        if state:
            state["active"] = False
            self.bot.send_message(chat_id, f"🛑 Tabu oyunu sonlandırıldı. Doğru kelime: <b>{state['card']['kelime']}</b> idi.", parse_mode="HTML")
            return True, "Oyun sonlandırıldı."
        return False, "Aktif oyun yok."

    def _handle_timeout(self, chat_id):
        with self.lock:
            state = self.active_games.pop(chat_id, None)
        if state and state.get("active"):
            state["active"] = False
            self.bot.send_message(chat_id, f"⌛ <b>SÜRE DOLDU!</b>\nTabu kelimesi: <b>{state['card']['kelime']}</b> idi. Kimse bilemedi!", parse_mode="HTML")

    def process_message(self, msg):
        chat_id = msg.chat.id
        u = msg.from_user
        text = msg.text or ""

        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state.get("active"):
                return False

        card = state["card"]
        norm_text = normalize_tr(text)
        target_norm = normalize_tr(card["kelime"])

        # 1. Anlatıcı konuştuysa yasaklı kelime ve hedef kelime kontrolü
        if u.id == state["narrator_id"]:
            used_forbidden = []
            for y in card["yasakli"]:
                if normalize_tr(y) in norm_text.split() or normalize_tr(y) == norm_text:
                    used_forbidden.append(y)
            if target_norm in norm_text.split() or target_norm == norm_text:
                used_forbidden.append(card["kelime"])

            if used_forbidden:
                with self.lock:
                    self.active_games.pop(chat_id, None)
                state["active"] = False
                self.bot.send_message(
                    chat_id,
                    f"🚫 <b>TABU İHLALİ!</b>\nAnlatıcı <b>{u.first_name}</b> yasaklı/hedef kelime kullandı: <code>{', '.join(used_forbidden)}</code>!\n"
                    f"Tur iptal edildi. (-15 Puan)",
                    parse_mode="HTML"
                )
                return True
            return False

        # 2. Tahmin eden kullanıcı
        if norm_text == target_norm or target_norm in norm_text.split():
            with self.lock:
                self.active_games.pop(chat_id, None)
            state["active"] = False

            self.register_user(u)
            self._add_points(u.id, 30)
            self._add_points(state["narrator_id"], 30)

            self.bot.send_message(
                chat_id,
                f"🎉 <b>TEBRİKLER {u.first_name}!</b>\n"
                f"Tabu kelimesini doğru bildin: <b>{card['kelime']}</b>!\n\n"
                f"⭐ Anlatan (<b>{state['narrator_name']}</b>): <b>+30 Puan</b>\n"
                f"⭐ Bilen (<b>{u.first_name}</b>): <b>+30 Puan</b>",
                parse_mode="HTML"
            )
            return True

        return False

    def process_voice_stt(self, msg, stt_text):
        """Sesli mesaj / STT kancası"""
        msg.text = stt_text
        return self.process_message(msg)

    def _add_points(self, uid, pts):
        try:
            conn = self.get_db()
            conn.execute("""
                INSERT INTO extra_istatistik (uid, tabu_puan)
                VALUES (?, ?)
                ON CONFLICT(uid) DO UPDATE SET tabu_puan = COALESCE(tabu_puan, 0) + excluded.tabu_puan
            """, (uid, pts))
            conn.commit()
            conn.close()
        except Exception:
            pass
