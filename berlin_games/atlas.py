"""
Berlin Atlas ve Bayrak Tahmin Oyunu Modülü
- Ülke bayrakları ve görsel URL'leri (flagcdn.com)
- 81 il + Dünya ülkeleri son harf zincir oyunu
- Puanlama (+15 puan)
"""
import random
import threading
from telebot import types

# Orijinal COUNTRY_POOL
BAYRAKLAR = [
    ("Türkiye", "tr"), ("Almanya", "de"), ("Fransa", "fr"), ("İtalya", "it"),
    ("İspanya", "es"), ("Portekiz", "pt"), ("Hollanda", "nl"), ("Belçika", "be"),
    ("İsviçre", "ch"), ("Avusturya", "at"), ("İngiltere", "gb"), ("İrlanda", "ie"),
    ("Norveç", "no"), ("İsveç", "se"), ("Danimarka", "dk"), ("Finlandiya", "fi"),
    ("İzlanda", "is"), ("Polonya", "pl"), ("Çekya", "cz"), ("Macaristan", "hu"),
    ("Romanya", "ro"), ("Bulgaristan", "bg"), ("Yunanistan", "gr"), ("Arnavutluk", "al"),
    ("Hırvatistan", "hr"), ("Bosna Hersek", "ba"), ("Ukrayna", "ua"), ("Gürcistan", "ge"),
    ("Azerbaycan", "az"), ("Japonya", "jp"), ("Güney Kore", "kr"), ("Çin", "cn"),
    ("Hindistan", "in"), ("Brezilya", "br"), ("Arjantin", "ar"), ("Kanada", "ca"),
    ("Meksika", "mx"), ("Amerika", "us"), ("Mısır", "eg"), ("Fas", "ma")
]

TURKIYE_ILLERI = [
    "ADANA", "ADIYAMAN", "AFYONKARAHİSAR", "AĞRI", "AMASYA", "ANKARA", "ANTALYA", "ARTVİN", "AYDIN", "BALIKESİR",
    "BİLECİK", "BİNGÖL", "BİTLİS", "BOLU", "BURDUR", "BURSA", "ÇANAKKALE", "ÇANKIRI", "ÇORUM", "DENİZLİ",
    "DİYARBAKIR", "EDİRNE", "ELAZIĞ", "ERZİNCAN", "ERZURUM", "ESKİŞEHİR", "GAZİANTEP", "GİRESUN", "GÜMÜŞHANE", "HAKKARİ",
    "HATAY", "ISPARTA", "MERSİN", "İSTANBUL", "İZMİR", "KARS", "KASTAMONU", "KAYSERİ", "KIRKLARELİ", "KIRŞEHİR",
    "KOCAELİ", "KONYA", "KÜTAHYA", "MALATYA", "MANİSA", "KAHRAMANMARAŞ", "MARDİN", "MUĞLA", "MUŞ", "NEVŞEHİR",
    "NİĞDE", "ORDU", "RİZE", "SAKARYA", "SAMSUN", "SİİRT", "SİNOP", "SİVAS", "TEKİRDAĞ", "TOKAT",
    "TRABZON", "TUNCELİ", "ŞANLIURFA", "UŞAK", "VAN", "YOZGAT", "ZONGULDAK", "AKSARAY", "BAYBURT", "KARAMAN",
    "KIRIKKALE", "BATMAN", "ŞIRNAK", "BARTIN", "ARDAHAN", "IĞDIR", "YALOVA", "KARABÜK", "KİLİS", "OSMANİYE", "DÜZCE"
]

DUNYA_ULKELERI = [b[0].upper() for b in BAYRAKLAR]
ALL_PLACES = set(TURKIYE_ILLERI + DUNYA_ULKELERI)

def normalize_tr(s):
    if not s:
        return ""
    mapping = {'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
               'I': 'i', 'İ': 'i', 'Ğ': 'g', 'Ü': 'u', 'Ş': 's', 'Ö': 'o', 'Ç': 'c'}
    s = s.strip().lower()
    for k, v in mapping.items():
        s = s.replace(k, v)
    return s

class AtlasManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> game_state
        self.lock = threading.Lock()

    def start_game(self, chat_id, initial_place="ANKARA"):
        with self.lock:
            if chat_id in self.active_games:
                return False, "Bu grupta zaten aktif bir Atlas oyunu var!"

            last_char = initial_place[-1].upper()
            state = {
                "chat_id": chat_id,
                "mode": "zincir", # zincir or bayrak
                "current_place": initial_place,
                "required_char": last_char,
                "used_places": {initial_place.upper()},
                "turn_count": 0,
                "active": True
            }
            self.active_games[chat_id] = state

        self.bot.send_message(
            chat_id,
            f"🌍 <b>BERLİN ATLAS (ŞEHİR / ÜLKE ZİNCİRİ) BAŞLADI!</b>\n\n"
            f"📍 Başlangıç: <b>{initial_place}</b>\n"
            f"🎯 Sıradaki oyuncu <b>'{last_char}'</b> harfi ile başlayan bir Şehir veya Ülke yazmalıdır!\n\n"
            f"Örnek: Antalya, Almanya, Arjantin vb.",
            parse_mode="HTML"
        )
        return True, "Atlas zinciri başlatıldı."

    def start_flag_game(self, chat_id):
        with self.lock:
            if chat_id in self.active_games:
                return False, "Bu grupta zaten devam eden bir oyun var!"

            country, iso = random.choice(BAYRAKLAR)
            img_url = f"https://flagcdn.com/w640/{iso}.png"

            state = {
                "chat_id": chat_id,
                "mode": "bayrak",
                "country": country,
                "norm_answer": normalize_tr(country),
                "iso": iso,
                "img_url": img_url,
                "active": True
            }
            self.active_games[chat_id] = state

        caption = (
            f"🚩 <b>BAYRAK TAHMİN OYUNU!</b>\n\n"
            f"Bu bayrak hangi ülkeye aittir?\n"
            f"Doğru cevabı gruba yazın! (+20 Puan)"
        )
        try:
            self.bot.send_photo(chat_id, img_url, caption=caption, parse_mode="HTML")
        except Exception:
            self.bot.send_message(chat_id, f"{caption}\n\n🖼️ Bayrak Görseli: {img_url}", parse_mode="HTML")
        return True, "Bayrak oyunu başlatıldı."

    def stop_game(self, chat_id):
        with self.lock:
            state = self.active_games.pop(chat_id, None)
        if state:
            state["active"] = False
            self.bot.send_message(chat_id, "🛑 Atlas oyunu sonlandırıldı.", parse_mode="HTML")
            return True, "Durduruldu."
        return False, "Aktif oyun yok."

    def process_message(self, msg):
        chat_id = msg.chat.id
        u = msg.from_user
        raw_text = (msg.text or "").strip()

        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state.get("active"):
                return False

            mode = state.get("mode", "zincir")

            # 1. Bayrak Tahmin Modu
            if mode == "bayrak":
                if normalize_tr(raw_text) == state["norm_answer"]:
                    country_name = state["country"]
                    self.active_games.pop(chat_id, None)
                    state["active"] = False

                    self.register_user(u)
                    self._add_points(u.id, 20)

                    self.bot.send_message(
                        chat_id,
                        f"🎉 <b>TEBRİKLER {u.first_name}!</b>\n\n"
                        f"✅ Doğru Cevap: <b>{country_name}</b>\n"
                        f"⭐ <b>+20 Puan</b> kazandın!",
                        parse_mode="HTML"
                    )
                    return True
                return False

            # 2. Zincir Modu
            req = state["required_char"]
            upper_text = raw_text.upper()
            if not upper_text.startswith(req):
                return False

            matched = None
            for p in ALL_PLACES:
                if p == upper_text:
                    matched = p
                    break

            if not matched:
                return False

            if matched in state["used_places"]:
                self.bot.send_message(chat_id, f"⚠️ <b>{matched}</b> daha önce söylendi! Başka bir yer bulun.", parse_mode="HTML")
                return True

            state["used_places"].add(matched)
            state["current_place"] = matched
            next_char = matched[-1]
            if next_char in ("Ğ",):
                next_char = "G"
            state["required_char"] = next_char
            state["turn_count"] += 1

        self.register_user(u)
        self._add_points(u.id, 10)
        self.bot.send_message(
            chat_id,
            f"✅ <b>{u.first_name}:</b> {matched}! (+10 Puan)\n"
            f"🎯 Yeni harf: <b>'{next_char}'</b> (Şimdi '{next_char}' ile başlayan bir yer yazın)",
            parse_mode="HTML"
        )
        return True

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
