"""
Berlin Görevler ve Ödüller Sistemi
- Günlük ve haftalık oyun görevleri
- Kalıcı ilerleme ve tamamlama kontrolü
- Başarıldığında anında ödül puanı tanımlama
"""
import sqlite3
import time

GOREVLER = [
    {
        "id": "gorev_tabu_1",
        "ad": "Tabu Ustası",
        "aciklama": "Tabu oyununda en az 3 kelime doğru bil.",
        "hedef": 3,
        "tur": "tabu",
        "odul": 50
    },
    {
        "id": "gorev_kelime_1",
        "ad": "Kelime Avcısı",
        "aciklama": "Kelimeyi Bul oyununda 2 kelimeyi başarıyla çöz.",
        "hedef": 2,
        "tur": "kelime",
        "odul": 40
    },
    {
        "id": "gorev_xox_1",
        "ad": "Stratejist",
        "aciklama": "XOX oyununda 1 galibiyet elde et.",
        "hedef": 1,
        "tur": "xox",
        "odul": 30
    },
    {
        "id": "gorev_atlas_1",
        "ad": "Dünya Kaşifi",
        "aciklama": "Atlas veya Bayrak oyununda 3 doğru hamle yap.",
        "hedef": 3,
        "tur": "atlas",
        "odul": 35
    }
]

class GorevManager:
    def __init__(self, db_conn_func):
        self.get_db = db_conn_func
        self._init_table()

    def _init_table(self):
        conn = self.get_db()
        c = conn.cursor()
        c.execute("""
        CREATE TABLE IF NOT EXISTS kullanici_gorevler (
            uid INTEGER NOT NULL,
            gorev_id TEXT NOT NULL,
            ilerleme INTEGER DEFAULT 0,
            tamamlandi INTEGER DEFAULT 0,
            tamamlanma_zamani INTEGER,
            PRIMARY KEY (uid, gorev_id)
        )""")
        conn.commit()
        conn.close()

    def ilerleme_kaydet(self, uid, tur, miktar=1):
        conn = self.get_db()
        c = conn.cursor()
        odul_kazanildi = []

        for g in GOREVLER:
            if g["tur"] == tur:
                gid = g["id"]
                c.execute("SELECT ilerleme, tamamlandi FROM kullanici_gorevler WHERE uid=? AND gorev_id=?", (uid, gid))
                row = c.fetchone()
                if not row:
                    c.execute("INSERT INTO kullanici_gorevler (uid, gorev_id, ilerleme, tamamlandi) VALUES (?, ?, ?, 0)", (uid, gid, miktar))
                    curr_prog = miktar
                    is_done = 0
                else:
                    curr_prog = row["ilerleme"] + miktar
                    is_done = row["tamamlandi"]
                    c.execute("UPDATE kullanici_gorevler SET ilerleme=? WHERE uid=? AND gorev_id=?", (curr_prog, uid, gid))

                if not is_done and curr_prog >= g["hedef"]:
                    now = int(time.time())
                    c.execute("UPDATE kullanici_gorevler SET tamamlandi=1, tamamlanma_zamani=? WHERE uid=? AND gorev_id=?", (now, uid, gid))
                    # Ödül puanını extra_istatistik veya puanlar tablosuna ekle
                    c.execute("""
                        INSERT INTO extra_istatistik (uid, tabu_puan)
                        VALUES (?, ?)
                        ON CONFLICT(uid) DO UPDATE SET tabu_puan = COALESCE(tabu_puan, 0) + excluded.tabu_puan
                    """, (uid, g["odul"]))
                    odul_kazanildi.append(g)

        conn.commit()
        conn.close()
        return odul_kazanildi

    def kullanici_gorev_listesi(self, uid):
        conn = self.get_db()
        c = conn.cursor()
        c.execute("SELECT gorev_id, ilerleme, tamamlandi FROM kullanici_gorevler WHERE uid=?", (uid,))
        rows = {r["gorev_id"]: r for r in c.fetchall()}
        conn.close()

        lines = ["📋 <b>BERLİN OYUN GÖREVLERİ & BAŞARIMLAR</b>\n"]
        for g in GOREVLER:
            gid = g["id"]
            user_data = rows.get(gid)
            prog = user_data["ilerleme"] if user_data else 0
            done = user_data["tamamlandi"] if user_data else 0

            status = "✅ <b>TAMAMLANDI</b>" if done else f"⏳ ({prog}/{g['hedef']})"
            lines.append(f"• <b>{g['ad']}</b>: {g['aciklama']}\n  Durum: {status} | Ödül: <b>+{g['odul']} Puan</b>\n")

        return "\n".join(lines)
