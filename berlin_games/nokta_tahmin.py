"""
Berlin Nokta Tahmin (Trivia) Modülü
- Türkiye & Dünya trivia ve coğrafya tahminleri
- nokta_veri.sqlite veritabanı şemasıyla tam uyumlu
- Her tur ipucu aşamaları (ipucu 1 -> 100p, ipucu 2 -> 80p, ipucu 3 -> 60p ...)
"""
import random
import threading
import time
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

DEFAULT_QUESTIONS = [
    {
        "id": "tr_ist_01",
        "kategori": "turkiye",
        "cevap": "İstanbul",
        "alternatifler": ["istanbul", "ist"],
        "ipucu1": "İki kıtayı birbirine bağlayan dünya kenti.",
        "ipucu2": "Galata Kulesi, Ayasofya ve Boğaziçi Köprüsü buradadır.",
        "ipucu3": "Plaka kodu 34 olan metropolümüz."
    },
    {
        "id": "tr_ank_02",
        "kategori": "turkiye",
        "cevap": "Ankara",
        "alternatifler": ["ankara", "ank"],
        "ipucu1": "İç Anadolu Bölgesi'nde yer alan resmi yönetim merkezimiz.",
        "ipucu2": "Anıtkabir ve TBMM bu şehrimizdedir.",
        "ipucu3": "Türkiye Cumhuriyeti'nin başkenti, plaka kodu 06."
    },
    {
        "id": "tr_izm_03",
        "kategori": "turkiye",
        "cevap": "İzmir",
        "alternatifler": ["izmir", "izm"],
        "ipucu1": "Ege'nin incisi olarak bilinen sahil şehri.",
        "ipucu2": "Tarihi Saat Kulesi ve Kordon boyu meşhurdur.",
        "ipucu3": "Plaka kodu 35 olan güzel şehrimiz."
    },
    {
        "id": "dunya_fra_01",
        "kategori": "dunya",
        "cevap": "Fransa",
        "alternatifler": ["fransa", "france"],
        "ipucu1": "Batı Avrupa'da yer alan moda ve gastronomi ülkesi.",
        "ipucu2": "Eyfel Kulesi ve Louvre Müzesi bu ülkededir.",
        "ipucu3": "Başkenti Paris olan Avrupa Birliği üyesi ülke."
    },
    {
        "id": "dunya_jap_02",
        "kategori": "dunya",
        "cevap": "Japonya",
        "alternatifler": ["japonya", "japan"],
        "ipucu1": "Doğu Asya'da Pasifik Okyanusu kıyısında bir ada ülkesi.",
        "ipucu2": "Fuji Dağı, samuray kültürü ve suşisi meşhurdur.",
        "ipucu3": "Başkenti Tokyo olan Doğan Güneşin Ülkesi."
    }
]

class NoktaTahminManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func, questions_file=None):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> game_state
        self.lock = threading.Lock()
        self.questions = list(DEFAULT_QUESTIONS)

        if questions_file and os.path.exists(questions_file):
            try:
                with open(questions_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list) and len(data) > 0:
                        self.questions = data
            except Exception as e:
                print(f"Sorular yüklenirken hata: {e}")

    def start_game(self, chat_id, user, mode="karisik"):
        with self.lock:
            if chat_id in self.active_games:
                return False, "Bu grupta zaten aktif bir Nokta Tahmin oyunu var!"

            # SQLite oturumlar tablosuna kaydet
            session_id = 0
            try:
                conn = self.get_db()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO oturumlar (chat_id, mod, durum, baslatan, baslangic)
                    VALUES (?, ?, 'active', ?, ?)
                """, (chat_id, mode, user.id, int(time.time())))
                session_id = cur.lastrowid
                conn.commit()
                conn.close()
            except Exception as e:
                print(f"Oturum açma hatası: {e}")

            state = {
                "chat_id": chat_id,
                "session_id": session_id,
                "mode": mode,
                "round_no": 0,
                "question": None,
                "current_clue": 1,
                "points": 100,
                "active": True
            }
            self.active_games[chat_id] = state

        self.next_round(chat_id)
        return True, "Nokta tahmin oyunu başlatıldı."

    def next_round(self, chat_id):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state["active"]:
                return

            state["round_no"] += 1
            q = random.choice(self.questions)
            state["question"] = q
            state["current_clue"] = 1
            state["points"] = 100

        ipuclari = q.get("ipuclari")
        if isinstance(ipuclari, list) and len(ipuclari) > 0:
            first_clue = str(ipuclari[0])
        else:
            first_clue = str(q.get("ipucu1") or q.get("ipucu") or "İpucu hazırlanıyor...")

        text = (
            f"📍 <b>NOKTA TAHMİN — TUR {state['round_no']}</b>\n\n"
            f"💡 <b>1. İpucu (100 Puan):</b>\n{first_clue}\n\n"
            f"Tahmininizi doğrudan gruba yazın!"
        )
        self.bot.send_message(chat_id, text, parse_mode="HTML")

    def stop_game(self, chat_id):
        with self.lock:
            state = self.active_games.pop(chat_id, None)
        if state:
            state["active"] = False
            try:
                conn = self.get_db()
                conn.execute("UPDATE oturumlar SET durum='stopped', bitis=? WHERE id=?", (int(time.time()), state["session_id"]))
                conn.commit()
                conn.close()
            except Exception:
                pass
            self.bot.send_message(chat_id, "🛑 Nokta Tahmin oyunu durduruldu.", parse_mode="HTML")
            return True, "Durduruldu."
        return False, "Aktif oyun yok."

    def check_guess(self, msg):
        chat_id = msg.chat.id
        u = msg.from_user
        text = msg.text or ""

        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or not state.get("active") or not state.get("question"):
                return False

            q = state["question"]
            correct = q["cevap"]
            alts = q.get("alternatifler", [])
            norm_guess = normalize_tr(text)

            is_correct = (norm_guess == normalize_tr(correct) or any(norm_guess == normalize_tr(a) for a in alts))
            if not is_correct:
                return False

            pts = state["points"]
            clue_num = state["current_clue"]
            sess_id = state["session_id"]
            round_num = state["round_no"]
            qid = str(q.get("id", "q"))

            # Turu sonlandır
            state["question"] = None

        self.register_user(u)

        # SQLite puanlar tablosuna yaz
        try:
            conn = self.get_db()
            conn.execute("""
                INSERT INTO puanlar (oturum_id, tur_no, chat_id, uid, soru_id, ipucu, puan, zaman)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (sess_id, round_num, chat_id, u.id, qid, clue_num, pts, int(time.time())))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Puan kayıt hatası: {e}")

        self.bot.send_message(
            chat_id,
            f"🎉 <b>TEBRİKLER {u.first_name}!</b>\n\n"
            f"✅ Doğru Cevap: <b>{correct}</b>\n"
            f"⭐ <b>+{pts} Puan</b> kazandın! ({clue_num}. ipucunda bildi)\n\n"
            f"<i>Yeni tur 3 saniye sonra geliyor...</i>",
            parse_mode="HTML"
        )
        time.sleep(3)
        self.next_round(chat_id)
        return True
