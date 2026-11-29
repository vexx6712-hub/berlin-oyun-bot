import os
import sys
import time
import json
import sqlite3
import random
import threading
from urllib.parse import urlparse
import telebot
from telebot import types

# Modüler Berlin Oyun Motorları
from berlin_games.tabu import TabuManager, TABU_KARTLARI
from berlin_games.kelime import KelimeManager
from berlin_games.xox_sos import XOXSOSManager
from berlin_games.sahtekar import SahtekarManager
from berlin_games.son_siginak import SonSiginakManager
from berlin_games.nokta_tahmin import NoktaTahminManager
from berlin_games.atlas import AtlasManager
from berlin_games.yonetim import YonetimManager
from berlin_games.gorevler import GorevManager
from berlin_games.reklam import ReklamManager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def _load_dotenv_if_present(env_path):
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ and v:
                    os.environ[k] = v
    except Exception:
        pass

_load_dotenv_if_present(os.path.join(BASE_DIR, ".env"))

LOCAL_RUN_DIR = os.path.join(BASE_DIR, "local_run")
_USE_LOCAL_RUN = (os.name == "nt" or os.path.isdir(LOCAL_RUN_DIR))

TOKEN = os.getenv("BOT_TOKEN", "").strip()
_DEFAULT_DB_PATH = os.path.join(LOCAL_RUN_DIR, "nokta_veri.sqlite") if _USE_LOCAL_RUN else os.path.join(BASE_DIR, "data", "berlin_oyun.sqlite")
_DEFAULT_QUESTIONS_FILE = os.path.join(LOCAL_RUN_DIR, "sorular.json") if _USE_LOCAL_RUN else os.path.join(BASE_DIR, "sorular.json")
_DEFAULT_REKLAM_FILE = os.path.join(LOCAL_RUN_DIR, "reklam_gruplari.json") if _USE_LOCAL_RUN else os.path.join(BASE_DIR, "data", "reklam_gruplari.json")

DB_PATH = os.path.abspath(os.getenv("DATABASE_PATH") or _DEFAULT_DB_PATH)
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
QUESTIONS_FILE = os.path.abspath(os.getenv("QUESTIONS_FILE") or _DEFAULT_QUESTIONS_FILE)
REKLAM_FILE = os.path.abspath(os.getenv("REKLAM_FILE") or _DEFAULT_REKLAM_FILE)

# Mini App URL'leri (Ortam değişkeni -> VPS canlı tünel dosyası -> varsayılan)
LUDO_URL = os.getenv("LUDO_APP_URL", "https://berlin-ludo.onrender.com")
SNAKE_URL = os.getenv("SNAKE_APP_URL", "https://berlin-snake.onrender.com")
NEON_BLOK_URL = os.getenv("NEON_BLOK_URL", "https://berlin-neon.onrender.com")
OYUN_GECESI_URL = os.getenv("OYUN_GECESI_URL", "https://t.me/your_quiz_bot")

def _read_tunnel_url(path_list):
    for p in path_list:
        if os.path.exists(p):
            try:
                u = open(p, "r", encoding="utf-8").read().strip()
                if u.startswith("https://"):
                    return u.rstrip("/")
            except Exception:
                pass
    return ""

def _get_ludo_url():
    if os.getenv("LUDO_APP_URL"):
        return os.getenv("LUDO_APP_URL").strip()
    if os.name != "nt":
        live = _read_tunnel_url([os.path.join(BASE_DIR, "ludo_url.txt")])
        if live:
            return live + "/"
    return LUDO_URL

def _get_snake_url():
    if os.getenv("SNAKE_APP_URL"):
        return os.getenv("SNAKE_APP_URL").strip()
    if os.name != "nt":
        live = _read_tunnel_url([os.path.join(BASE_DIR, "ludo_url.txt")])
        if live:
            return live + "/snake.html"
    return SNAKE_URL

def _get_neon_url():
    if os.getenv("NEON_BLOK_URL"):
        return os.getenv("NEON_BLOK_URL").strip()
    if os.name != "nt":
        live = _read_tunnel_url([os.path.join(BASE_DIR, "neonblok_url.txt")])
        if live:
            return live + "/"
    return NEON_BLOK_URL

bot = telebot.TeleBot(TOKEN or "0:TEST_DUMMY_TOKEN", parse_mode="HTML")

# ==================== VERİTABANI ====================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    parent = os.path.dirname(DB_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS kullanicilar (
        uid INTEGER PRIMARY KEY,
        ad TEXT,
        kullanici TEXT,
        guncel INTEGER NOT NULL
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS oturumlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER NOT NULL,
        mod TEXT NOT NULL,
        durum TEXT NOT NULL CHECK (durum IN ('active','finished','stopped','interrupted')),
        baslatan INTEGER,
        baslangic INTEGER NOT NULL,
        bitis INTEGER
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS puanlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        oturum_id INTEGER NOT NULL REFERENCES oturumlar(id),
        tur_no INTEGER NOT NULL,
        chat_id INTEGER NOT NULL,
        uid INTEGER NOT NULL,
        soru_id TEXT NOT NULL,
        ipucu INTEGER NOT NULL,
        puan INTEGER NOT NULL,
        zaman INTEGER NOT NULL,
        UNIQUE (oturum_id, tur_no)
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS extra_istatistik (
        uid INTEGER PRIMARY KEY,
        tabu_puan INTEGER DEFAULT 0,
        kelime_puan INTEGER DEFAULT 0,
        xox_galibiyet INTEGER DEFAULT 0,
        siginak_puan INTEGER DEFAULT 0
    )""")
    conn.commit()
    conn.close()

init_db()

def register_user(u):
    if not u:
        return
    try:
        conn = get_db()
        name = u.first_name + (f" {u.last_name}" if u.last_name else "")
        username = u.username or ""
        now = int(time.time())
        conn.execute("""
            INSERT INTO kullanicilar (uid, ad, kullanici, guncel)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(uid) DO UPDATE SET ad=excluded.ad, kullanici=excluded.kullanici, guncel=excluded.guncel
        """, (u.id, name, username, now))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error registering user: {e}")

# ==================== MODÜLER YÖNETİCİLER ====================
tabu_mgr = TabuManager(bot, get_db, register_user)
kelime_mgr = KelimeManager(bot, get_db, register_user)
xox_mgr = XOXSOSManager(bot, get_db, register_user)
sahtekar_mgr = SahtekarManager(bot, get_db, register_user)
siginak_mgr = SonSiginakManager(bot, get_db, register_user)
nokta_mgr = NoktaTahminManager(bot, get_db, register_user, questions_file=QUESTIONS_FILE)
atlas_mgr = AtlasManager(bot, get_db, register_user)
yonetim_mgr = YonetimManager(bot, owner_id=OWNER_ID)
gorev_mgr = GorevManager(get_db)
reklam_mgr = ReklamManager(bot, owner_id=OWNER_ID, reklam_file=REKLAM_FILE)

# ==================== MENÜLER ====================
def main_menu(is_private=False):
    kb = types.InlineKeyboardMarkup(row_width=2)
    # 1. Son Sığınak
    kb.row(types.InlineKeyboardButton("🧟 SON SIĞINAK: KIYAMET", callback_data="btn_siginak_lobby"))

    # 2. Mini App Butonları (Özelde WebAppInfo, grupta Telegram 400 önlemek için güvenli HTTPS url)
    ludo_u = _get_ludo_url()
    snake_u = _get_snake_url()
    neon_u = _get_neon_url()
    if is_private:
        kb.row(
            types.InlineKeyboardButton("🎲 BERLİN LUDO", web_app=types.WebAppInfo(url=ludo_u)),
            types.InlineKeyboardButton("🐍 SNAKE", web_app=types.WebAppInfo(url=snake_u))
        )
        kb.row(
            types.InlineKeyboardButton("🧱 NEON BLOK", web_app=types.WebAppInfo(url=neon_u)),
            types.InlineKeyboardButton("🎉 OYUN GECESİ", url=OYUN_GECESI_URL)
        )
    else:
        kb.row(
            types.InlineKeyboardButton("🎲 BERLİN LUDO", url=ludo_u),
            types.InlineKeyboardButton("🐍 SNAKE", url=snake_u)
        )
        kb.row(
            types.InlineKeyboardButton("🧱 NEON BLOK", url=neon_u),
            types.InlineKeyboardButton("🎉 OYUN GECESİ", url=OYUN_GECESI_URL)
        )

    # 3. Oyun Modları
    kb.row(
        types.InlineKeyboardButton("🎭 SAHTEKÂR", callback_data="btn_sahtekar_lobby"),
        types.InlineKeyboardButton("⚔️ XOX / SOS", callback_data="btn_xox_menu")
    )
    kb.row(
        types.InlineKeyboardButton("🎴 TABU", callback_data="btn_tabu_start"),
        types.InlineKeyboardButton("🧩 KELİME BUL", callback_data="btn_kelime_start")
    )
    kb.row(
        types.InlineKeyboardButton("📍 NOKTA TAHMİN", callback_data="btn_nokta_start"),
        types.InlineKeyboardButton("🌍 ATLAS / BAYRAK", callback_data="btn_atlas_start")
    )

    # 4. Profil, Görevler ve Top 10
    kb.row(
        types.InlineKeyboardButton("👤 PROFİL", callback_data="btn_profil"),
        types.InlineKeyboardButton("📋 GÖREVLER", callback_data="btn_gorevler")
    )
    kb.row(types.InlineKeyboardButton("🏆 TOP 10", callback_data="btn_top10"))
    return kb

# ==================== KOMUTLAR ====================
@bot.message_handler(commands=['start', 'menu', 'baslat', 'oyun', 'help', 'yardim', 'yardım', 'kurallar'])
def cmd_start(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    text = (
        "💎 <b>BERLİN OYUN SALONU</b> 💎\n\n"
        "🏆 <b>Zekâ</b> • ⚡ <b>Hız</b> • 🎯 <b>Strateji</b>\n\n"
        "Aşağıdaki menüden dilediğiniz oyunu başlatabilir, arkadaşlarınızla oynayabilir veya mini app'leri açabilirsiniz!"
    )
    bot.send_message(msg.chat.id, text, reply_markup=main_menu(msg.chat.type == "private"))

@bot.message_handler(commands=['tabu'])
def cmd_tabu(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    tabu_mgr.start_game(msg.chat.id, msg.from_user)

@bot.message_handler(commands=['kelime', 'bosluk', 'kelimeyibul'])
def cmd_kelime(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    kelime_mgr.start_game(msg.chat.id)

@bot.message_handler(commands=['ipucu'])
def cmd_ipucu(msg):
    kelime_mgr.reveal_letter(msg.chat.id)

@bot.message_handler(commands=['xox', 'sos'])
def cmd_xox(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    args = (msg.text or "").split()
    vs_bot = "bot" in args
    mode = "SOS" if "sos" in msg.text.lower() else "XOX"
    xox_mgr.start_game(msg.chat.id, msg.from_user, vs_bot=vs_bot, game_mode=mode)

@bot.message_handler(commands=['sahtekar'])
def cmd_sahtekar(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    sahtekar_mgr.create_lobby(msg.chat.id, msg.from_user)

@bot.message_handler(commands=['sonsiginak', 'siginak', 'vampir', 'vampirkoylu'])
def cmd_siginak(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    siginak_mgr.create_lobby(msg.chat.id, msg.from_user)

@bot.message_handler(commands=['nokta', 'tahmin'])
def cmd_nokta(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    nokta_mgr.start_game(msg.chat.id, msg.from_user)

@bot.message_handler(commands=['atlas'])
def cmd_atlas(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    atlas_mgr.start_game(msg.chat.id)

@bot.message_handler(commands=['bayrak'])
def cmd_bayrak(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    atlas_mgr.start_flag_game(msg.chat.id)

@bot.message_handler(commands=['gorevler', 'gorev'])
def cmd_gorevler(msg):
    u = msg.from_user
    register_user(u)
    text = gorev_mgr.kullanici_gorev_listesi(u.id)
    bot.send_message(msg.chat.id, text, parse_mode="HTML")

@bot.message_handler(commands=['bitir', 'dur'])
def cmd_bitir(msg):
    cid = msg.chat.id
    t_res = tabu_mgr.stop_game(cid, msg.from_user.id)[0]
    k_res = kelime_mgr.stop_game(cid)[0]
    n_res = nokta_mgr.stop_game(cid)[0]
    a_res = atlas_mgr.stop_game(cid)[0]
    if not (t_res or k_res or n_res or a_res):
        bot.send_message(cid, "Aktif bir oyun bulunamadı.")

@bot.message_handler(commands=['noktabitir'])
def cmd_noktabitir(msg):
    cid = msg.chat.id
    n_res = nokta_mgr.stop_game(cid)[0]
    if not n_res:
        bot.send_message(cid, "Aktif bir Nokta Tahmin oyunu bulunamadı.")

@bot.message_handler(commands=['profil'])
def cmd_profil(msg):
    u = msg.from_user
    register_user(u)
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COALESCE(SUM(puan), 0) FROM puanlar WHERE uid=?", (u.id,))
    trivia_pts = c.fetchone()[0]
    c.execute("SELECT tabu_puan, kelime_puan, xox_galibiyet, siginak_puan FROM extra_istatistik WHERE uid=?", (u.id,))
    row = c.fetchone()
    conn.close()

    tabu_p = row["tabu_puan"] if row else 0
    kelime_p = row["kelime_puan"] if row else 0
    xox_g = row["xox_galibiyet"] if row else 0
    siginak_p = row["siginak_puan"] if row else 0

    text = (
        f"👤 <b>OYUNCU PROFİLİ: {u.first_name}</b>\n\n"
        f"📍 Nokta Tahmin Puanı: <b>{trivia_pts}</b>\n"
        f"🎴 Tabu Puanı: <b>{tabu_p}</b>\n"
        f"🧩 Kelime Puanı: <b>{kelime_p}</b>\n"
        f"⚔️ XOX Galibiyetleri: <b>{xox_g}</b>\n"
        f"🧟 Son Sığınak Puanı: <b>{siginak_p}</b>\n\n"
        f"🌟 <b>Toplam Puan: {trivia_pts + tabu_p + kelime_p + siginak_p}</b>"
    )
    bot.send_message(msg.chat.id, text, parse_mode="HTML")

@bot.message_handler(commands=['top', 'siralama', 'liderler'])
def cmd_top(msg):
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT k.ad, COALESCE(SUM(p.puan), 0) as toplam
        FROM kullanicilar k
        LEFT JOIN puanlar p ON k.uid = p.uid
        GROUP BY k.uid
        ORDER BY toplam DESC
        LIMIT 10
    """)
    rows = c.fetchall()
    conn.close()

    lines = ["🏆 <b>BERLİN OYUN — TOP 10 SIRALAMASI</b>\n"]
    for i, r in enumerate(rows, 1):
        lines.append(f"{i}. <b>{r['ad']}</b> — {r['toplam']} Puan")

    bot.send_message(msg.chat.id, "\n".join(lines), parse_mode="HTML")


@bot.message_handler(commands=['ping'])
def cmd_ping(msg):
    bot.send_message(msg.chat.id, "🏓 <b>PONG!</b> Berlin Bot aktif ve çalışıyor.", parse_mode="HTML")

@bot.message_handler(commands=['destek', 'support'])
def cmd_destek(msg):
    bot.send_message(msg.chat.id, "👑 <b>BERLİN DESTEK</b>\n\nSorun veya önerileriniz için sahibe ulaşabilirsiniz: @your_support_handle", parse_mode="HTML")

@bot.message_handler(commands=['ludo'])
def cmd_ludo(msg):
    ludo_u = _get_ludo_url()
    markup = types.InlineKeyboardMarkup()
    if getattr(msg.chat, "type", "private") == "private":
        markup.add(types.InlineKeyboardButton("🎲 BERLİN LUDO OYNA", web_app=types.WebAppInfo(url=ludo_u)))
    else:
        markup.add(types.InlineKeyboardButton("🎲 BERLİN LUDO AÇ", url=ludo_u))
    bot.send_message(msg.chat.id, "🎲 <b>BERLİN LUDO</b>\n\nAşağıdaki butona dokunarak Ludo Mini App'ini başlatabilirsiniz!", reply_markup=markup, parse_mode="HTML")

@bot.message_handler(commands=['snake', 'yilan'])
def cmd_snake(msg):
    snake_u = _get_snake_url()
    markup = types.InlineKeyboardMarkup()
    if getattr(msg.chat, "type", "private") == "private":
        markup.add(types.InlineKeyboardButton("🐍 SNAKE OYNA", web_app=types.WebAppInfo(url=snake_u)))
    else:
        markup.add(types.InlineKeyboardButton("🐍 SNAKE AÇ", url=snake_u))
    bot.send_message(msg.chat.id, "🐍 <b>BERLİN SNAKE</b>\n\nAşağıdaki butona dokunarak Snake Mini App'ini başlatabilirsiniz!", reply_markup=markup, parse_mode="HTML")

def _is_safe_webapp_url(url):
    try:
        cleaned = (url or "").strip()
        parsed = urlparse(cleaned)
        return parsed.scheme == "https" and bool(parsed.netloc) and not any(ch.isspace() for ch in cleaned)
    except Exception:
        return False

@bot.message_handler(commands=['neonblok'])
def cmd_neonblok(msg):
    register_user(msg.from_user)
    reklam_mgr.grup_kaydet(msg.chat.id)
    clean_url = (_get_neon_url() or "").strip()
    if not _is_safe_webapp_url(clean_url):
        bot.send_message(
            msg.chat.id,
            "⚠️ <b>NEON BLOK</b> Mini App adresi geçersiz veya güvenli (HTTPS) değil.",
            parse_mode="HTML"
        )
        return
    markup = types.InlineKeyboardMarkup()
    chat_type = getattr(msg.chat, "type", "private")
    if chat_type == "private":
        markup.add(types.InlineKeyboardButton("🧱 NEON BLOK OYNA", web_app=types.WebAppInfo(url=clean_url)))
        text = "🧱 <b>NEON BLOK</b>\n\nAşağıdaki butona dokunarak Neon Blok Mini App'ini güvenli şekilde başlatabilirsiniz!"
    else:
        markup.add(types.InlineKeyboardButton("🧱 NEON BLOK AÇ", url=clean_url))
        text = "🧱 <b>NEON BLOK</b>\n\nGrup sohbetlerinde Mini App doğrudan açılamadığı için aşağıdaki güvenli HTTPS bağlantısını kullanabilir veya bota özelden <code>/neonblok</code> yazabilirsiniz."
    bot.send_message(msg.chat.id, text, reply_markup=markup, parse_mode="HTML")

# ==================== YÖNETİCİ & REKLAM KOMUTLARI ====================
@bot.message_handler(commands=['panel'])
def cmd_panel(msg):
    if not yonetim_mgr.handle_panel(msg):
        bot.send_message(msg.chat.id, "⚠️ Bu komut yalnızca bot sahibine özeldir.")

@bot.message_handler(commands=['bakim'])
def cmd_bakim(msg):
    if not yonetim_mgr.handle_bakim(msg):
        bot.send_message(msg.chat.id, "⚠️ Bu komut yalnızca bot sahibine özeldir.")

@bot.message_handler(commands=['reload'])
def cmd_reload(msg):
    if not yonetim_mgr.handle_reload(msg):
        bot.send_message(msg.chat.id, "⚠️ Bu komut yalnızca bot sahibine özeldir.")

@bot.message_handler(commands=['reklam'])
def cmd_reklam(msg):
    ok, text = reklam_mgr.handle_reklam(msg)
    if not ok:
        bot.send_message(msg.chat.id, f"⚠️ {text}")

@bot.message_handler(commands=['duyuru'])
def cmd_duyuru(msg):
    ok, text = reklam_mgr.handle_duyuru(msg)
    if not ok:
        bot.send_message(msg.chat.id, f"⚠️ {text}")

# ==================== CALLBACK QUERY DİNLEYİCİ ====================
@bot.callback_query_handler(func=lambda call: True)
def on_callback(call):
    data = call.data
    cid = call.message.chat.id
    u = call.from_user

    # Yönetim butonları
    if data.startswith("yonetim_"):
        yonetim_mgr.handle_callback(call)
        return

    # Ana Menü Butonları
    if data == "btn_tabu_start":
        bot.answer_callback_query(call.id)
        tabu_mgr.start_game(cid, u)
    elif data == "btn_kelime_start":
        bot.answer_callback_query(call.id)
        kelime_mgr.start_game(cid)
    elif data == "btn_xox_menu":
        bot.answer_callback_query(call.id)
        xox_mgr.start_game(cid, u, vs_bot=False, game_mode="XOX")
    elif data == "btn_sahtekar_lobby":
        bot.answer_callback_query(call.id)
        sahtekar_mgr.create_lobby(cid, u)
    elif data == "btn_siginak_lobby":
        bot.answer_callback_query(call.id)
        siginak_mgr.create_lobby(cid, u)
    elif data == "btn_nokta_start":
        bot.answer_callback_query(call.id)
        nokta_mgr.start_game(cid, u)
    elif data == "btn_atlas_start":
        bot.answer_callback_query(call.id)
        atlas_mgr.start_game(cid)
    elif data == "btn_profil":
        bot.answer_callback_query(call.id)
        cmd_profil(call.message)
    elif data == "btn_gorevler":
        bot.answer_callback_query(call.id)
        text = gorev_mgr.kullanici_gorev_listesi(u.id)
        bot.send_message(cid, text, parse_mode="HTML")
    elif data == "btn_top10":
        bot.answer_callback_query(call.id)
        cmd_top(call.message)

    # Tabu Callbackleri
    elif data.startswith("tabu_pass_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = tabu_mgr.pass_turn(chat_id_target, u.id)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("tabu_stop_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = tabu_mgr.stop_game(chat_id_target, u.id)
        bot.answer_callback_query(call.id, msg_text)

    # XOX Callbackleri
    elif data.startswith("xox_join_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = xox_mgr.join_game(chat_id_target, u)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("xox_move_"):
        parts = data.split("_")
        chat_id_target = int(parts[2])
        cell_idx = int(parts[3])
        ok, msg_text = xox_mgr.make_move(chat_id_target, u.id, cell_idx)
        bot.answer_callback_query(call.id, msg_text)

    # Sahtekar Callbackleri
    elif data.startswith("sahtekar_join_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = sahtekar_mgr.join_lobby(chat_id_target, u)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("sahtekar_start_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = sahtekar_mgr.start_game(chat_id_target, u.id)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("sahtekar_vote_start_"):
        chat_id_target = int(data.split("_")[3])
        ok, msg_text = sahtekar_mgr.start_voting(chat_id_target)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("sahtekar_cast_"):
        parts = data.split("_")
        chat_id_target = int(parts[2])
        target_uid = int(parts[3])
        ok, msg_text = sahtekar_mgr.cast_vote(chat_id_target, u.id, target_uid)
        bot.answer_callback_query(call.id, msg_text)

    # Son Sığınak Callbackleri
    elif data.startswith("siginak_join_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = siginak_mgr.join_lobby(chat_id_target, u)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("siginak_start_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = siginak_mgr.start_game(chat_id_target)
        bot.answer_callback_query(call.id, msg_text)
    elif data.startswith("siginak_morning_"):
        chat_id_target = int(data.split("_")[2])
        ok, msg_text = siginak_mgr.trigger_morning(chat_id_target)
        bot.answer_callback_query(call.id, msg_text)

# ==================== MESAJ DİNLEYİCİLERİ ====================
@bot.message_handler(content_types=['voice'])
def on_voice_message(msg):
    # Sesli/STT Kancası: Voice mesajı gelirse STT kancasına gönderilir
    stt_text = "[STT_VOICE_SAMPLE]"
    if tabu_mgr.process_voice_stt(msg, stt_text):
        gorev_mgr.ilerleme_kaydet(msg.from_user.id, "tabu", 1)

@bot.message_handler(func=lambda m: True, content_types=['text'])
def on_text_message(msg):
    reklam_mgr.grup_kaydet(msg.chat.id)

    # 1. Kelime Bul Tahmini
    if kelime_mgr.check_guess(msg):
        gorev_mgr.ilerleme_kaydet(msg.from_user.id, "kelime", 1)
        return

    # 2. Tabu Tahmini veya Yasaklı Kelime Kontrolü
    if tabu_mgr.process_message(msg):
        gorev_mgr.ilerleme_kaydet(msg.from_user.id, "tabu", 1)
        return

    # 3. Nokta Tahmin Cevabı
    if nokta_mgr.check_guess(msg):
        return

    # 4. Atlas / Bayrak Zincir Hamlesi
    if atlas_mgr.process_message(msg):
        gorev_mgr.ilerleme_kaydet(msg.from_user.id, "atlas", 1)
        return

if __name__ == '__main__':
    print("💎 Berlin Oyun Botu (Multi-Game Ultimate Engine) baslatildi...")
    bot.infinity_polling(timeout=20, long_polling_timeout=20)
