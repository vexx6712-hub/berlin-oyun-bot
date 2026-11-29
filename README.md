# 🎮 Berlin Oyun Botu

Telegram grupları ve bireysel oyuncular için **11 farklı oyun** ve **Telegram Mini App** entegrasyonunu tek çatıda toplayan açık kaynak oyun botu.

## ✨ Özellikler & Oyunlar
- 🎴 **Berlin Tabu:** 6.020+ Türkçe kart havuzuyla yasaklı kelimeleri kullanmadan anlatma oyunu (`/tabu`)
- 🧩 **Kelimeyi Bul (TDK):** 3.925+ Türkçe kelime havuzu ve `/ipucu` harf açma desteği (`/kelime`, `/kelimeyibul`)
- 🧟 **Son Sığınak / Vampir Köylü:** Çok oyunculu rol ve hayatta kalma oyunu (`/siginak`)
- 🎭 **Sahtekâr:** Sosyal çıkarım ve blöf oyunu (`/sahtekar`)
- ⚔️ **XOX / SOS Düellosu:** Arkadaşa karşı veya bota karşı canlı 3x3 düello (`/xox`, `/sos`)
- 📍 **Nokta Tahmin:** Türkiye ve Dünya şehirleri trivia yarışması (`/nokta`, `/noktabitir`)
- 🌍 **Dünya Atlası & 🏁 Bayrak Yarışması:** Başkent ve bayrak bilgisi (`/atlas`, `/bayrak`)
- 🎲 **Mini App Kısayolları:** Berlin Ludo (`/ludo`), Berlin Snake (`/snake`) ve Neon Blok (`/neonblok`)
- 🏆 **Profil, Günlük Görevler & Top 10 Liderlik:** SQLite tabanlı kalıcı puan sistemi (`/profil`, `/gorevler`, `/liderler`)

## 🚀 Hızlı Kurulum
```bash
git clone https://github.com/vexx6712-hub/berlin-oyun-bot.git
cd berlin-oyun-bot
pip install -r requirements.txt
cp .env.example .env
# .env içine @BotFather BOT_TOKEN ve OWNER_ID bilgilerini girin
python berlin_bot.py
```

> **Önemli Telegram Ayarı:** Normal gruplarda oyuncuların tahmin mesajlarını okuyabilmesi için `@BotFather` → `/setprivacy` → **Disable** seçeneğini aktif edin.

## 📄 Lisans
MIT License — [LICENSE](./LICENSE)
