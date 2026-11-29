"""
Berlin XOX / SOS Modülü
- 3x3 tahta PvP veya bota karşı mod
- Gerçek zamanlı buton callback kontrolleri
- Kazanma, beraberlik, sıra yönetimi ve puanlama
"""
import random
import threading
from telebot import types

class XOXSOSManager:
    def __init__(self, bot_instance, db_conn_func, register_user_func):
        self.bot = bot_instance
        self.get_db = db_conn_func
        self.register_user = register_user_func
        self.active_games = {} # chat_id -> game_state
        self.lock = threading.Lock()

    def start_game(self, chat_id, player1, vs_bot=False, game_mode="XOX"):
        with self.lock:
            if chat_id in self.active_games:
                return False, "Bu sohbette zaten devam eden bir XOX/SOS maçı var!"

            state = {
                "chat_id": chat_id,
                "mode": game_mode, # "XOX" or "SOS"
                "vs_bot": vs_bot,
                "player1": {"id": player1.id, "name": player1.first_name, "symbol": "X"},
                "player2": {"id": 0, "name": "Berlin Bot", "symbol": "O"} if vs_bot else None,
                "turn": player1.id,
                "board": [" "] * 9,
                "status": "in_game" if vs_bot else "waiting_opponent",
                "message_id": None
            }
            self.active_games[chat_id] = state

        if vs_bot:
            msg = self.bot.send_message(
                chat_id,
                f"⚔️ <b>{game_mode} BOT'A KARŞI MAÇI!</b>\n\n"
                f"👤 <b>{player1.first_name}</b> (X) vs 🤖 <b>Berlin Bot</b> (O)\n"
                f"Sıra: <b>{player1.first_name}</b> hamleni yap!",
                reply_markup=self._render_keyboard(chat_id),
                parse_mode="HTML"
            )
            state["message_id"] = msg.message_id
        else:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("⚔️ Meydan Okumayı Kabul Et!", callback_data=f"xox_join_{chat_id}"))
            msg = self.bot.send_message(
                chat_id,
                f"⚔️ <b>{player1.first_name}</b> bir <b>{game_mode}</b> maçı başlattı!\n"
                f"Rakip olmak için aşağıdaki butona dokunun!",
                reply_markup=markup,
                parse_mode="HTML"
            )
            state["message_id"] = msg.message_id
        return True, "Maç oluşturuldu."

    def join_game(self, chat_id, player2):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "waiting_opponent":
                return False, "Katılınacak maç bulunamadı!"
            if state["player1"]["id"] == player2.id:
                return False, "Kendi maçına karşı oynayamazsın!"

            state["player2"] = {"id": player2.id, "name": player2.first_name, "symbol": "O"}
            state["status"] = "in_game"

        self.bot.edit_message_text(
            f"⚔️ <b>{state['mode']} MAÇI BAŞLADI!</b>\n\n"
            f"❌ <b>{state['player1']['name']}</b> (X) vs ⭕ <b>{player2.first_name}</b> (O)\n"
            f"Hamle sırası: <b>{state['player1']['name']}</b>",
            chat_id,
            state["message_id"],
            reply_markup=self._render_keyboard(chat_id),
            parse_mode="HTML"
        )
        return True, "Maça katıldınız."

    def make_move(self, chat_id, user_id, cell_idx):
        with self.lock:
            state = self.active_games.get(chat_id)
            if not state or state["status"] != "in_game":
                return False, "Aktif bir maç yok!"
            if state["turn"] != user_id:
                return False, "Şu an senin sıran değil!"
            if state["board"][cell_idx] != " ":
                return False, "Bu kare zaten dolu!"

            current_player = state["player1"] if state["player1"]["id"] == user_id else state["player2"]
            state["board"][cell_idx] = current_player["symbol"]

            # Kazanan kontrolü
            winner = self._check_winner(state["board"])
            if winner:
                state["status"] = "finished"
                self.active_games.pop(chat_id, None)
                self._add_win(user_id)
                self.bot.edit_message_text(
                    f"🏆 <b>MAÇ BİTTİ! KAZANAN: {current_player['name']} ({current_player['symbol']})!</b>\n"
                    f"⭐ <b>+20 Galibiyet Puanı</b> eklendi!",
                    chat_id,
                    state["message_id"],
                    reply_markup=self._render_keyboard(chat_id, disabled=True),
                    parse_mode="HTML"
                )
                return True, "Kazandın!"

            # Beraberlik kontrolü
            if " " not in state["board"]:
                state["status"] = "finished"
                self.active_games.pop(chat_id, None)
                self.bot.edit_message_text(
                    "🤝 <b>MAÇ BERABERE BİTTİ!</b>\nHarika bir mücadeleydi!",
                    chat_id,
                    state["message_id"],
                    reply_markup=self._render_keyboard(chat_id, disabled=True),
                    parse_mode="HTML"
                )
                return True, "Berabere!"

            # Sırayı diğer oyuncuya veya bota geçir
            if state["vs_bot"]:
                # Bot hamlesi yap
                empty_cells = [i for i, v in enumerate(state["board"]) if v == " "]
                bot_cell = random.choice(empty_cells)
                state["board"][bot_cell] = "O"

                winner_bot = self._check_winner(state["board"])
                if winner_bot:
                    state["status"] = "finished"
                    self.active_games.pop(chat_id, None)
                    self.bot.edit_message_text(
                        "🤖 <b>MAÇ BİTTİ! Berlin Bot Kazandı!</b>\nBir dahaki sefere daha iyi şanslar!",
                        chat_id,
                        state["message_id"],
                        reply_markup=self._render_keyboard(chat_id, disabled=True),
                        parse_mode="HTML"
                    )
                    return True, "Bot kazandı."

                if " " not in state["board"]:
                    state["status"] = "finished"
                    self.active_games.pop(chat_id, None)
                    self.bot.edit_message_text(
                        "🤝 <b>MAÇ BERABERE BİTTİ!</b>",
                        chat_id,
                        state["message_id"],
                        reply_markup=self._render_keyboard(chat_id, disabled=True),
                        parse_mode="HTML"
                    )
                    return True, "Berabere."

                next_name = state["player1"]["name"]
            else:
                next_player = state["player2"] if current_player == state["player1"] else state["player1"]
                state["turn"] = next_player["id"]
                next_name = next_player["name"]

        self.bot.edit_message_text(
            f"⚔️ <b>{state['mode']} MAÇI DEVAM EDİYOR</b>\n\n"
            f"❌ <b>{state['player1']['name']}</b> vs ⭕ <b>{state['player2']['name']}</b>\n"
            f"Hamle sırası: <b>{next_name}</b>",
            chat_id,
            state["message_id"],
            reply_markup=self._render_keyboard(chat_id),
            parse_mode="HTML"
        )
        return True, "Hamle yapıldı."

    def _render_keyboard(self, chat_id, disabled=False):
        state = self.active_games.get(chat_id, {})
        board = state.get("board", [" "] * 9)
        markup = types.InlineKeyboardMarkup(row_width=3)
        buttons = []
        for i in range(9):
            val = board[i]
            btn_text = "⬜" if val == " " else ("❌" if val == "X" else "⭕")
            cb = "noop" if (disabled or val != " ") else f"xox_move_{chat_id}_{i}"
            buttons.append(types.InlineKeyboardButton(btn_text, callback_data=cb))
        markup.add(*buttons[:3])
        markup.add(*buttons[3:6])
        markup.add(*buttons[6:9])
        return markup

    def _check_winner(self, board):
        wins = [
            (0,1,2), (3,4,5), (6,7,8),
            (0,3,6), (1,4,7), (2,5,8),
            (0,4,8), (2,4,6)
        ]
        for a, b, c in wins:
            if board[a] != " " and board[a] == board[b] == board[c]:
                return board[a]
        return None

    def _add_win(self, uid):
        try:
            conn = self.get_db()
            conn.execute("""
                INSERT INTO extra_istatistik (uid, xox_galibiyet)
                VALUES (?, 1)
                ON CONFLICT(uid) DO UPDATE SET xox_galibiyet = COALESCE(xox_galibiyet, 0) + 1
            """, (uid,))
            conn.commit()
            conn.close()
        except Exception:
            pass
