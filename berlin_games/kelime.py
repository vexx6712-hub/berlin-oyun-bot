"""
Berlin Kelimeyi Bul Modülü
- Zengin TDK kelime havuzu (orijinal berlin_oyun_kelime_havuzu_TEMIZ_V4.json ve berlin_bosluk_tdk.json)
- Harf açma ipucu mekanizması
- Puanlama (+25 doğru bilene)
"""
import random
import threading
import json
import os

def normalize_tr(s):
    if not s:
        return ""
    mapping = {'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
               'I': 'i', 'İ': 'i', 'Ğ': 'g', 'Ü': 'u', 'Ş': 's', 'Ö': 'o', 'Ç': 'c'}
    s = s.strip().lower()
    for k, v in mapping.items():
        s = s.replace(k, v)
    return s

DEFAULT_KELIMELER = [
    {"kelime": "BERLİN", "ipucu": "Almanya'nın başkenti veya efsanevi Telegram botu!"},
    {"kelime": "TÜRKİYE", "ipucu": "İki kıtayı birbirine bağlayan cennet vatan."},
    {"kelime": "ANTİGRAVİTY", "ipucu": "Yapay zeka ve kodlama harikası platform."},
    {"kelime": "TELEGRAM", "ipucu": "Mesajlaşma ve bot geliştirme platformu."},
    {"kelime": "İSTANBUL", "ipucu": "Yedi tepeli, boğazı ile ünlü dünya kenti."},
    {"kelime": "ŞAMPİYON", "ipucu": "Yarışmayı veya ligi zirvede bitiren kazanan."},
    {"kelime": "KÜTÜPHANE", "ipucu": "Binlerce kitabın sessiz ve düzenli evi."},
    {"kelime": "GÖKYÜZÜ", "ipucu": "Bulutların ve yıldızların sonsuz maviliği."},
    {"kelime": "DENİZYILDIZI", "ipucu": "Deniz tabanında yaşayan 5 kollu omurgasız canlı."},
    {"kelime": "ASTRONOT", "ipucu": "Uzay araçlarıyla yıldızlara seyahat eden kaşif."}
]

def load_extended_kelimeler():
    pool = list(DEFAULT_KELIMELER)
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # 1. berlin_oyun_kelime_havuzu_TEMIZ_V4.json
    candidates_v4 = [
        os.path.join(base_dir, "berlin_oyun_kelime_havuzu_TEMIZ_V4.json"),
        os.path.join(base_dir, "data", "berlin_oyun_kelime_havuzu_TEMIZ_V4.json"),
        os.path.join(base_dir, "recovered", "berlinbot", "berlinbot-main", "berlin_oyun_kelime_havuzu_TEMIZ_V4.json"),
        "scratch/recovered/berlinbot/berlinbot-main/berlin_oyun_kelime_havuzu_TEMIZ_V4.json",
        "scratch/berlin_engine/berlin_oyun_kelime_havuzu_TEMIZ_V4.json",
        "/root/berlinbot/berlin_oyun_kelime_havuzu_TEMIZ_V4.json"
    ]
    for p in candidates_v4:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                for diff in ["easy", "medium", "hard"]:
                    items = data.get(diff, [])
                    for it in items:
                        w = it.get("kelime")
                        a = it.get("anlam")
                        if w and a:
                            pool.append({
                                "kelime": w.upper(),
                                "ipucu": f"TDK Tanımı: {a[:150]}"
                            })
                break
            except Exception as e:
                print(f"V4 kelime havuzu yükleme hatası: {e}")

    # 2. berlin_bosluk_tdk.json (Eğer varsa ilk 5000 popüler kelimeyi dahil et)
    candidates_tdk = [
        os.path.join(base_dir, "berlin_bosluk_tdk.json"),
        os.path.join(base_dir, "data", "berlin_bosluk_tdk.json"),
        os.path.join(base_dir, "recovered", "berlinbot", "berlinbot-main", "berlin_bosluk_tdk.json"),
        "scratch/recovered/berlinbot/berlinbot-main/berlin_bosluk_tdk.json",
        "scratch/berlin_engine/berlin_bosluk_tdk.json",
        "/root/berlinbot/berlin_bosluk_tdk.json"
    ]
    for pt in candidates_tdk:
        if os.path.exists(pt):
            try:
                with open(pt, "r", encoding="utf-8") as fpt:
                    tdk_data = json.load(fpt)
                count = 0
                for k, v in tdk_data.items():
                    if len(k) >= 4 and isinstance(v, dict):
                        anlam_list = v.get("anlam", [])
                        if anlam_list:
                            clean_anlam = str(anlam_list[0]).replace("►", "").strip()
                            pool.append({
                                "kelime": k.upper(),
                                "ipucu": f"TDK Açıklaması: {clean_anlam[:150]}"
                            })
                            count += 1
                            if count >= 3000:
                                break
                break
            except Exception as e:
                print(f"TDK havuzu yükleme hatası: {e}")

    return pool

KELIME_POOL = load_extended_kelimeler()

class KelimeManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func, pool_path=None):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> state
        self.lock = threading.Lock()
        self.pool = KELIME_POOL

    def start_game(self, chat_id):
        with self.lock:
            if chat_id in self.active_games:
                return False, "⚠️ Bu grupta zaten aktif bir Kelime Bul oyunu devam ediyor!"

            target = random.choice(self.pool)
            word = target["kelime"].upper()
            masked = list("•" * len(word))

            state = {
                "chat_id": chat_id,
                "word": word,
                "hint": target["ipucu"],
                "masked": masked,
                "opened_indices": set(),
                "clues_given": 0,
                "max_clues": min(4, max(1, len(word) // 2)),
                "active": True
            }
            self.active_games[chat_id] = state

        text = (
            f"🧩 <b>KELİMEYİ BUL BAŞLADI!</b>\n\n"
            f"💡 <b>İpucu:</b> {state['hint']}\n"
            f"🎯 <b>Kelime ({len(word)} Harf):</b> <code>{' '.join(masked)}</code>\n"
            f"📚 Havuz: <b>{len(self.pool)} Orijinal TDK Kelimesi</b>\n\n"
            f"Harf açmak için <b>/ipucu</b> yazabilir veya doğrudan tahminde bulunabilirsiniz!"
        )
        self.bot.send_message(chat_id, text, parse_mode="HTML")
        return True, "Oyun başlatıldı."

    def reveal_letter(self, chat_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state["active"]:
                return False, "Aktif kelime oyunu yok!"
            if state["clues_given"] >= state["max_clues"]:
                return False, "Daha fazla harf açılamaz!"

            unopened = [i for i in range(len(state["word"])) if i not in state["opened_indices"]]
            if not unopened:
                return False, "Tüm harfler zaten açık!"

            chosen = random.choice(unopened)
            state["opened_indices"].add(chosen)
            state["masked"][chosen] = state["word"][chosen]
            state["clues_given"] += 1
            masked_str = " ".join(state["masked"])

        self.bot.send_message(
            chat_id,
            f"💡 <b>İPUCU HARF AÇILDI:</b>\n\n🎯 <code>{masked_str}</code>\n"
            f"(Kalan ipucu: {state['max_clues'] - state['clues_given']})",
            parse_mode="HTML"
        )
        return True, "Harf açıldı."

    def stop_game(self, chat_id):
        with self.lock:
            state = self.active_games.pop(chat_id, None)
        if state:
            state["active"] = False
            self.bot.send_message(chat_id, f"🛑 Kelime oyunu durduruldu. Aranan kelime: <b>{state['word']}</b> idi.", parse_mode="HTML")
            return True, "Durduruldu."
        return False, "Aktif oyun yok."

    def check_guess(self, msg):
        chat_id = msg.chat.id
        u = msg.from_user
        text = msg.text or ""

        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state.get("active"):
                return False

        if normalize_tr(text) == normalize_tr(state["word"]):
            with self.lock:
                self.active_games.pop(chat_id, None)
            state["active"] = False

            self.register_user(u)
            self._add_points(u.id, 25)

            self.bot.send_message(
                chat_id,
                f"🎉 <b>TEBRİKLER {u.first_name}!</b>\n\n"
                f"✅ Doğru kelimeyi bildin: <b>{state['word']}</b>\n"
                f"⭐ <b>+25 Kelime Puanı</b> hesabına eklendi!",
                parse_mode="HTML"
            )
            return True
        return False

    def _add_points(self, uid, pts):
        try:
            conn = self.get_db()
            conn.execute("""
                INSERT INTO extra_istatistik (uid, kelime_puan)
                VALUES (?, ?)
                ON CONFLICT(uid) DO UPDATE SET kelime_puan = COALESCE(kelime_puan, 0) + excluded.kelime_puan
            """, (uid, pts))
            conn.commit()
            conn.close()
        except Exception:
            pass
