"""
Berlin Reklam ve Duyuru Planlama Sistemi
- /reklam ve /duyuru komutları
- SADECE doğrulanmış OWNER_ID çalıştırabilir
- Hedef gruplara toplu duyuru gönderme ve kayıt yönetimi
"""
import os
import json
import threading

BASE_SCRATCH_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_RUN_DIR = os.path.join(BASE_SCRATCH_DIR, "local_run")
DEFAULT_REKLAM_DOSYA = (
    os.path.join(LOCAL_RUN_DIR, "reklam_gruplari.json")
    if (os.name == "nt" or os.path.isdir(LOCAL_RUN_DIR))
    else "/root/berlinbot/reklam_gruplari.json"
)
REKLAM_DOSYA = os.path.abspath(os.getenv("REKLAM_FILE") or DEFAULT_REKLAM_DOSYA)
REKLAM_LOCK = threading.Lock()

def _gruplari_yukle(dosya_yolu=None):
    hedef = dosya_yolu or REKLAM_DOSYA
    if os.path.exists(hedef):
        try:
            with open(hedef, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {str(x) for x in data}
        except Exception:
            return set()
    return set()

def _gruplari_kaydet(gruplar, dosya_yolu=None):
    hedef = dosya_yolu or REKLAM_DOSYA
    with REKLAM_LOCK:
        parent = os.path.dirname(hedef)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(hedef, "w", encoding="utf-8") as f:
            json.dump(sorted(list(gruplar)), f, ensure_ascii=False, indent=2)

class ReklamManager:
    def __init__(self, bot_instance, owner_id, reklam_file=None):
        self.bot = bot_instance
        self.owner_id = int(owner_id)
        self.reklam_dosya = os.path.abspath(reklam_file) if reklam_file else REKLAM_DOSYA
        self.gruplar = _gruplari_yukle(self.reklam_dosya)

    def is_owner(self, user_id):
        return int(user_id) == self.owner_id

    def grup_kaydet(self, chat_id):
        cid = str(chat_id)
        if cid.startswith("-"):
            self.gruplar.add(cid)
            _gruplari_kaydet(self.gruplar, self.reklam_dosya)

    def handle_reklam(self, msg):
        if not self.is_owner(msg.from_user.id):
            return False, "Yetkisiz erişim!"

        args = (msg.text or "").split(maxsplit=1)
        if len(args) < 2:
            return False, "Kullanım: <code>/reklam [reklam mesajınız]</code>"

        reklam_metni = args[1].strip()
        gonderilen = 0
        hatali = 0

        for gid in list(self.gruplar):
            try:
                self.bot.send_message(int(gid), f"📢 <b>BERLİN DUYURU / REKLAM</b>\n\n{reklam_metni}", parse_mode="HTML")
                gonderilen += 1
            except Exception:
                hatali += 1

        rapor = (
            f"📊 <b>REKLAM GÖNDERİM RAPORU</b>\n\n"
            f"✅ Başarılı Gönderilen: <b>{gonderilen}</b> grup\n"
            f"❌ Ulaşılamayan: <b>{hatali}</b> grup\n"
            f"👥 Toplam Kayıtlı Grup: <b>{len(self.gruplar)}</b>"
        )
        self.bot.send_message(msg.chat.id, rapor, parse_mode="HTML")
        return True, "Tamamlandı"

    def handle_duyuru(self, msg):
        return self.handle_reklam(msg)
