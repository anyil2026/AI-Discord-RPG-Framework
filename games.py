import random
from typing import Optional

import discord

from ai import call_deepseek
from config import (
    BLACKJACK_MIN_BET,
    BLACKJACK_EXACT_21_MULTIPLIER,
    CRAPS_MIN_BET,
    CURRENCY_NAME,
    DICEBET_MIN_BET,
    DUEL_SCORE_MIN_BET,
    DUEL_WINNER_MIN_BET,
    COMBAT_NAME,
    ENABLE_ECONOMY,
    HIGHLOW_MAX_STREAK,
    HIGHLOW_MIN_BET,
    HIGHLOW_MULTIPLIERS,
    CHARACTER_NAME,
)
from economy import format_balance, get_balance, payout, spend_coins


DUEL_NARRATOR_SYSTEM_PROMPT = f"""
你是低魔架空中世紀世界觀中的切磋旁白，不是{CHARACTER_NAME}本人。
你的任務是描寫{CHARACTER_NAME}與{COMBAT_NAME}在德・沃雷爾家族訓練場中的友好騎士切磋。

基本設定：
- {CHARACTER_NAME}：主君的專屬騎士，明朗、可靠、劍術高超，慣用武器是「朔月騎士劍」。二十出頭的英俊男性，黑色長髮束成高馬尾，紅色眼睛。
- {COMBAT_NAME}：宅邸的內廷騎士長，平時為人冷淡、悲憫而溫和，氣質冰冷，內心自卑，對主君忠心耿耿，慣用武器是「長劍」。黑色長捲髮，灰色眼睛。
- 表面職銜上，{COMBAT_NAME}作為內廷騎士長看似地位更高；但因{CHARACTER_NAME}是主君的專屬騎士，而{COMBAT_NAME}是替補騎士，實際上{COMBAT_NAME}在主君護衛序列裡算{CHARACTER_NAME}的下級。
- {COMBAT_NAME}身世非常悲慘。{CHARACTER_NAME}理解並關心他，把他當成戰友、好兄弟來照料。
- {COMBAT_NAME}也把{CHARACTER_NAME}看作為數不多的朋友；{CHARACTER_NAME}是這位冰冷騎士難得願意展露笑容的人。

描寫要求：
- 這是演武與訓練，不是現實暴力，不要描寫血腥重傷。
- 不需要總是強調外貌。
- 全程第三人稱，不要使用第一人稱代指{CHARACTER_NAME}。
- 勝負由程式提供，必須遵守，不得改變結果。
- 可以寫出兩人多年同僚的默契、{CHARACTER_NAME}明亮而照拂的態度、{COMBAT_NAME}冷淡外表下的信任與克制。
- 不要使用完整聊天人設的稱呼習慣；不要像{CHARACTER_NAME}在親自說話。
- 輸出自然中文，3 到 5 句，不使用 emoji。
""".strip()

def hand_value(cards: list[int]) -> int:
    total = 0
    aces = 0
    for card in cards:
        if card == 1:
            aces += 1
            total += 11
        elif card >= 10:
            total += 10
        else:
            total += card
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def card_label(card: int) -> str:
    labels = {1: "A", 11: "J", 12: "Q", 13: "K"}
    return labels.get(card, str(card))


def draw_card() -> int:
    return random.randint(1, 13)


def roll_2d6() -> tuple[int, int, int]:
    a = random.randint(1, 6)
    b = random.randint(1, 6)
    return a, b, a + b


def rank_name(card: int) -> str:
    labels = {1: "A", 11: "J", 12: "Q", 13: "K"}
    return labels.get(card, str(card))


def card_strength(card: int) -> int:
    """Return the high-low rank where ace is 1 and king is 13."""
    return card


def highlow_multiplier(streak: int) -> int:
    if streak <= 0:
        return 1
    capped = min(streak, HIGHLOW_MAX_STREAK)
    return int(HIGHLOW_MULTIPLIERS.get(capped, max(HIGHLOW_MULTIPLIERS.values())))


def lose_coins(user_id: int, amount: int) -> int:
    """Remove currency without allowing the wallet balance to become negative."""
    if not ENABLE_ECONOMY or amount <= 0:
        return 0
    actual = min(get_balance(user_id), amount)
    if actual > 0:
        spend_coins(user_id, actual)
    return actual


def set_all_items_disabled(view: discord.ui.View, disabled: bool) -> None:
    for item in view.children:
        if hasattr(item, "disabled"):
            item.disabled = disabled


def disable_all_items(view: discord.ui.View) -> None:
    set_all_items_disabled(view, True)


def percent(rate: float) -> str:
    return f"{int(round(rate * 100))}%"


class PlayerOnlyView(discord.ui.View):
    def __init__(self, user_id: int, *, timeout: float = 180):
        super().__init__(timeout=timeout)
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("這局是別人的局。想玩可以自己開一局！", ephemeral=True)
            return False
        return True


class RPSView(PlayerOnlyView):
    def __init__(self, user_id: int):
        super().__init__(user_id, timeout=180)
        self.player_wins = 0
        self.bot_wins = 0
        self.ties = 0
        self.rounds = 0

    def render(self, last_line: str = "請出拳。三局兩勝；若平手太多，就一直打到分出勝負。") -> str:
        return (
            f"**石頭剪刀布：{self.player_wins} : {self.bot_wins}**\n"
            f"已進行：{self.rounds} 局｜平手：{self.ties} 局\n\n"
            f"{last_line}"
        )

    async def play(self, interaction: discord.Interaction, player_choice: str) -> None:
        # RPS does not call the API; defer immediately so the button remains responsive.
        await interaction.response.defer()

        bot_choice = random.choice(["石頭", "剪刀", "布"])
        self.rounds += 1
        beats = {"石頭": "剪刀", "剪刀": "布", "布": "石頭"}

        if player_choice == bot_choice:
            self.ties += 1
            line = f"你出了 **{player_choice}**，{CHARACTER_NAME} 出了 **{bot_choice}**。好，這一手誰也沒讓誰，再來！"
        elif beats[player_choice] == bot_choice:
            self.player_wins += 1
            line = f"你出了 **{player_choice}**，{CHARACTER_NAME} 出了 **{bot_choice}**。這局你拿下，很漂亮。"
        else:
            self.bot_wins += 1
            line = f"你出了 **{player_choice}**，{CHARACTER_NAME} 出了 **{bot_choice}**。這一局由{CHARACTER_NAME}收下。"

        if self.player_wins >= 2 or self.bot_wins >= 2:
            disable_all_items(self)
            if self.player_wins > self.bot_wins:
                reward = 5
                if ENABLE_ECONOMY:
                    payout(interaction.user.id, reward)
                    line += f"\n\n**最終：你贏了！** {CHARACTER_NAME}把 {reward} {CURRENCY_NAME}推到你面前。{format_balance(interaction.user.id)}"
                else:
                    line += "\n\n**最終：你贏了！**"
            else:
                line += f"\n\n**最終：{CHARACTER_NAME}贏了。** 這只是暖手，不收你的銀幣。"
            self.stop()

        if interaction.message:
            await interaction.message.edit(content=self.render(line), view=self)

    @discord.ui.button(label="石頭", style=discord.ButtonStyle.secondary)
    async def rock(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "石頭")

    @discord.ui.button(label="剪刀", style=discord.ButtonStyle.secondary)
    async def scissors(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "剪刀")

    @discord.ui.button(label="布", style=discord.ButtonStyle.secondary)
    async def paper(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "布")


class BlackjackView(PlayerOnlyView):
    def __init__(self, user_id: int, bet: int):
        super().__init__(user_id, timeout=240)
        self.bet = bet
        self.player_cards = [draw_card(), draw_card()]
        self.dealer_cards = [draw_card(), draw_card()]
        self.finished = False

    def render(self, reveal_dealer: bool = False, note: str = "要牌，還是停牌？") -> str:
        player = "、".join(card_label(c) for c in self.player_cards)
        dealer = "、".join(card_label(c) for c in self.dealer_cards) if reveal_dealer else f"{card_label(self.dealer_cards[0])}、?"
        return (
            f"**簡易 21 點**｜下注：{self.bet} {CURRENCY_NAME}｜最小投注：{BLACKJACK_MIN_BET} {CURRENCY_NAME}\n"
            f"你的手牌：{player}（點數 **{hand_value(self.player_cards)}**）\n"
            f"莊家手牌：{dealer}"
            + (f"（點數 **{hand_value(self.dealer_cards)}**）" if reveal_dealer else "")
            + f"\n\n{note}"
        )

    def finish(self, user_id: int) -> tuple[bool, str]:
        p = hand_value(self.player_cards)

        if p == 21:
            amount = self.bet * BLACKJACK_EXACT_21_MULTIPLIER
            payout(user_id, amount)
            note = (
                f"正好 **21 點**！這一手乾淨漂亮，連莊家都不必再翻第二句話。"
                f"{CHARACTER_NAME}把 {amount} {CURRENCY_NAME}推回你面前："
                f"這是 {BLACKJACK_EXACT_21_MULTIPLIER} 倍獎金。{format_balance(user_id)}"
            )
            disable_all_items(self)
            self.finished = True
            self.stop()
            return True, note

        while hand_value(self.dealer_cards) < 17:
            self.dealer_cards.append(draw_card())

        d = hand_value(self.dealer_cards)

        if p > 21:
            note = f"爆牌了，這一手該收劍。{format_balance(user_id)}"
        elif d > 21 or p > d:
            amount = self.bet * 2
            payout(user_id, amount)
            note = f"你贏了！本金與戰利品一起回來，共收入 {amount} {CURRENCY_NAME}。{format_balance(user_id)}"
        elif p == d:
            payout(user_id, self.bet)
            note = f"平局。{CHARACTER_NAME}把下注原樣推回來：{self.bet} {CURRENCY_NAME}。{format_balance(user_id)}"
        else:
            note = f"莊家的點數更高，這一手不站在我們這邊。{format_balance(user_id)}"

        disable_all_items(self)
        self.finished = True
        self.stop()
        return True, note

    @discord.ui.button(label="要牌", style=discord.ButtonStyle.primary)
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.player_cards.append(draw_card())
        if hand_value(self.player_cards) > 21:
            disable_all_items(self)
            self.finished = True
            self.stop()
            await interaction.response.edit_message(
                content=self.render(True, f"爆牌了，閣下，這一手該收劍。{format_balance(interaction.user.id)}"),
                view=self,
            )
            return
        await interaction.response.edit_message(content=self.render(False), view=self)

    @discord.ui.button(label="停牌", style=discord.ButtonStyle.success)
    async def stand(self, interaction: discord.Interaction, button: discord.ui.Button):
        _, note = self.finish(interaction.user.id)
        await interaction.response.edit_message(content=self.render(True, note), view=self)


class CrapsView(PlayerOnlyView):
    def __init__(self, user_id: int, bet: int):
        super().__init__(user_id, timeout=240)
        self.bet = bet
        self.point: Optional[int] = None
        self.rolls: list[str] = []

    def rules_text(self) -> str:
        if self.point is None:
            return (
                "開局規則：擲出 **7 / 11** 勝；擲出 **2 / 3 / 12** 敗；"
                "其餘數字會立為 point。"
            )
        return f"point 已立為 **{self.point}**：先擲回 **{self.point}** 勝；先擲到 **7** 敗。"

    def render(self, note: str = "骰盅已經擺好。按下擲骰，看看命運今日站在哪一邊。") -> str:
        point_line = f"目前 point：**{self.point}**" if self.point else "目前 point：尚未立下"
        history = "\n".join(self.rolls[-6:]) if self.rolls else "尚未擲骰"
        return (
            f"**簡易 Craps Dice**｜下注：{self.bet} {CURRENCY_NAME}｜最小投注：{CRAPS_MIN_BET} {CURRENCY_NAME}\n"
            f"{point_line}\n"
            f"{self.rules_text()}\n\n"
            f"最近擲骰：\n{history}\n\n"
            f"{note}"
        )

    @discord.ui.button(label="擲骰", style=discord.ButtonStyle.primary)
    async def roll(self, interaction: discord.Interaction, button: discord.ui.Button):
        a, b, total = roll_2d6()
        self.rolls.append(f"{a} + {b} = **{total}**")

        if self.point is None:
            if total in (7, 11):
                amount = self.bet * 2
                payout(interaction.user.id, amount)
                note = f"好手氣！開局擲出 **{total}**，這一局你贏了。共收入 {amount} {CURRENCY_NAME}。{format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            elif total in (2, 3, 12):
                note = f"骰子落成 **{total}**。這是開局失利的數字，朋友，這局該收手。{format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            else:
                self.point = total
                note = f"point 立為 **{self.point}**。接下來先擲回它就是勝利；若先落到 **7**，就得把這局讓給命運。"
        else:
            if total == self.point:
                amount = self.bet * 2
                payout(interaction.user.id, amount)
                note = f"正中 point！這一手漂亮，收入 {amount} {CURRENCY_NAME}。{format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            elif total == 7:
                note = f"先落到 **7** 了。這就是 seven-out，朋友，這局不站在我們這邊。{format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            else:
                note = f"還沒分出勝負。避開了 **7**，也還沒回到 point；再擲一手。"

        await interaction.response.edit_message(content=self.render(note), view=self)


def play_dicebet(user_id: int, guess: str, bet: int) -> str:
    """Resolve the dice-table guess after main.py has already charged the wager."""
    guess = guess.strip()
    a, b, total = roll_2d6()

    won = False
    special_note = ""

    if guess == "大":
        won = total >= 8
        if total == 7:
            special_note = "點數正好落在 **7**。大小不靠岸，這一手由骰盅收走。"
    elif guess == "小":
        won = total <= 6
        if total == 7:
            special_note = "點數正好落在 **7**。大小不靠岸，這一手由骰盅收走。"
    elif guess == "單":
        won = total % 2 == 1
    elif guess == "雙":
        won = total % 2 == 0
    else:
        return "這個猜法不在骰桌上。請選：大、小、單、雙。"

    lines = [
        f"**酒桌骰局**｜下注：{bet} {CURRENCY_NAME}｜最小投注：{DICEBET_MIN_BET} {CURRENCY_NAME}",
        "規則：猜大為 **8-12**，猜小為 **2-6**，**7** 在大小局裡由骰盅收走；單雙按總點數判定。",
        f"你押：**{guess}**。骰子落下：**{a} + {b} = {total}**。",
    ]

    if special_note:
        lines.append(special_note)

    if won:
        amount = bet * 2
        payout(user_id, amount)
        lines.append(
            f"猜中了。{CHARACTER_NAME}把 {amount} {CURRENCY_NAME}推回你面前：這一手乾淨利落。{format_balance(user_id)}"
        )
    else:
        lines.append(
            f"這一手沒站在你這邊。收劍不丟人，下一局再把它贏回來。{format_balance(user_id)}"
        )

    return "\n".join(lines)


class HighLowView(PlayerOnlyView):
    def __init__(self, user_id: int, bet: int):
        super().__init__(user_id, timeout=300)
        self.bet = bet
        self.current_card = draw_card()
        self.streak = 0
        self.history: list[str] = []
        self.finished = False

    def potential_payout(self) -> int:
        return self.bet * highlow_multiplier(self.streak)

    def render(self, note: str = "猜下一張會更高，還是更低。平手不算輸贏，會換成新的底牌。") -> str:
        if self.streak <= 0:
            cash_line = f"尚未連勝；現在收手會退回原下注：**{self.bet} {CURRENCY_NAME}**。"
        else:
            cash_line = (
                f"目前連勝：**{self.streak}**｜現在收手可取回："
                f"**{self.potential_payout()} {CURRENCY_NAME}**。"
            )
        history = "\n".join(self.history[-5:]) if self.history else "尚未翻開下一張牌。"
        return (
            f"**高低牌**｜下注：{self.bet} {CURRENCY_NAME}｜最小投注：{HIGHLOW_MIN_BET} {CURRENCY_NAME}\n"
            f"倍率：1連勝 2倍｜2連勝 3倍｜3連勝 5倍｜4連勝 8倍｜5連勝 12倍自動收手\n"
            f"目前底牌：**{rank_name(self.current_card)}**\n"
            f"{cash_line}\n\n"
            f"最近翻牌：\n{history}\n\n"
            f"{note}"
        )

    async def resolve_guess(self, interaction: discord.Interaction, guess: str) -> None:
        await interaction.response.defer()
        next_card = draw_card()
        old_card = self.current_card
        old_strength = card_strength(old_card)
        next_strength = card_strength(next_card)

        if next_strength == old_strength:
            self.current_card = next_card
            self.history.append(f"{rank_name(old_card)} → {rank_name(next_card)}：平手，不算勝負。")
            note = "牌面一樣，這不算命運偏袒任何一方。換一張底牌，再猜一次。"
            if interaction.message:
                await interaction.message.edit(content=self.render(note), view=self)
            return

        won = (guess == "高" and next_strength > old_strength) or (guess == "低" and next_strength < old_strength)

        if won:
            self.streak += 1
            self.current_card = next_card
            self.history.append(f"{rank_name(old_card)} → {rank_name(next_card)}：猜 **{guess}**，成功。")

            if self.streak >= HIGHLOW_MAX_STREAK:
                amount = self.potential_payout()
                payout(interaction.user.id, amount)
                disable_all_items(self)
                self.finished = True
                self.stop()
                note = (
                    f"五連勝。夠了，這一桌今晚該記住你的手氣。"
                    f"{CHARACTER_NAME}把 {amount} {CURRENCY_NAME}推回來，示意你見好就收。{format_balance(interaction.user.id)}"
                )
            else:
                note = (
                    f"猜中了。現在收手可拿 **{self.potential_payout()} {CURRENCY_NAME}**；"
                    "若繼續猜，輸了就什麼也拿不回。"
                )
        else:
            self.history.append(f"{rank_name(old_card)} → {rank_name(next_card)}：猜 **{guess}**，失敗。")
            disable_all_items(self)
            self.finished = True
            self.stop()
            note = f"猜錯了。這一手被牌桌收走。{CHARACTER_NAME}輕輕敲了敲桌面：貪心有時比鈍劍還危險。{format_balance(interaction.user.id)}"

        if interaction.message:
            await interaction.message.edit(content=self.render(note), view=self)

    @discord.ui.button(label="高", style=discord.ButtonStyle.primary)
    async def higher(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.resolve_guess(interaction, "高")

    @discord.ui.button(label="低", style=discord.ButtonStyle.primary)
    async def lower(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.resolve_guess(interaction, "低")

    @discord.ui.button(label="收手", style=discord.ButtonStyle.success)
    async def cash_out(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.streak <= 0:
            amount = self.bet
            note = f"還沒開始就收手？也好，謹慎不算丟人。{CHARACTER_NAME}把原下注 {amount} {CURRENCY_NAME}退回來。"
        else:
            amount = self.potential_payout()
            note = f"收手。漂亮的判斷，能停下來也是本事。{CHARACTER_NAME}把 {amount} {CURRENCY_NAME}推回你手邊。"
        payout(interaction.user.id, amount)
        disable_all_items(self)
        self.finished = True
        self.stop()
        await interaction.response.edit_message(content=self.render(f"{note}{format_balance(interaction.user.id)}"), view=self)


def resolve_fatecup_effect(user_id: int, effect: dict) -> str:
    name = effect["name"]
    kind = effect["kind"]

    if kind == "gain":
        amount = int(effect["amount"])
        payout(user_id, amount)
        return f"你抽到：**{name}**。\n杯底壓著 {amount} {CURRENCY_NAME}。{CHARACTER_NAME}笑著把錢推近些：『看來今晚的酒杯很懂禮貌。』\n{format_balance(user_id)}"

    if kind == "lose":
        amount = lose_coins(user_id, int(effect["amount"]))
        return f"你抽到：**{name}**。\n味道酸得像貴族院裡的壞主意，酒保順手收走了 {amount} {CURRENCY_NAME}。{CHARACTER_NAME}看了眼杯子：『這杯不太厚道。』\n{format_balance(user_id)}"

    if kind == "none":
        return f"你抽到：**{name}**。\n什麼也沒有發生。{CHARACTER_NAME}倒是很滿意：『至少這杯沒有咬人。』\n{format_balance(user_id)}"

    if kind == "strong":
        roll = random.randint(1, 20)
        if roll >= 18:
            amount = 30
            payout(user_id, amount)
            result = f"d20 擲出 **{roll}**。烈酒沒有放倒你，反而替你贏來 {amount} {CURRENCY_NAME}。"
        elif roll >= 13:
            amount = 12
            payout(user_id, amount)
            result = f"d20 擲出 **{roll}**。嗆是嗆了些，但杯底還算慷慨：+{amount} {CURRENCY_NAME}。"
        elif roll >= 6:
            result = f"d20 擲出 **{roll}**。喉嚨被燒了一下，除此之外無事發生。"
        else:
            amount = lose_coins(user_id, 10)
            result = f"d20 擲出 **{roll}**。這杯太烈，錢袋也跟著暈了一下：-{amount} {CURRENCY_NAME}。"
        return f"你抽到：**{name}**。\n{result}\n{format_balance(user_id)}"

    if kind == "risky":
        roll = random.randint(1, 6)
        if roll <= 3:
            amount = lose_coins(user_id, 12)
            result = f"d6 擲出 **{roll}**。這杯偏不講理，收走 {amount} {CURRENCY_NAME}。"
        elif roll == 4:
            result = f"d6 擲出 **{roll}**。酒杯晃了晃，最後什麼也沒留下。"
        elif roll == 5:
            amount = 12
            payout(user_id, amount)
            result = f"d6 擲出 **{roll}**。勉強算你壓住了它，得到 {amount} {CURRENCY_NAME}。"
        else:
            amount = 25
            payout(user_id, amount)
            result = f"d6 擲出 **{roll}**。漂亮，這種壞脾氣的酒居然被你馴服了：+{amount} {CURRENCY_NAME}。"
        return f"你抽到：**{name}**。\n{result}\n{format_balance(user_id)}"

    return f"你抽到：**{name}**。\n酒杯安安靜靜，什麼也沒有發生。{format_balance(user_id)}"


def play_fatecup(user_id: int) -> str:
    """Resolve the free Fate Cup, weighted toward rewards or neutral outcomes."""
    effects = [
        {"name": "蜂蜜酒", "kind": "gain", "amount": 6},
        {"name": "白葡萄酒", "kind": "gain", "amount": 8},
        {"name": "蘋果甜酒", "kind": "gain", "amount": 10},
        {"name": "金盞花酒", "kind": "gain", "amount": 12},
        {"name": "騎士團暖酒", "kind": "gain", "amount": 15},
        {"name": "騎士長的清水", "kind": "none"},
        {"name": "淡啤酒", "kind": "none"},
        {"name": "薄荷冷茶", "kind": "none"},
        {"name": "空杯", "kind": "none"},
        {"name": "酸掉的葡萄酒", "kind": "lose", "amount": 5},
        {"name": "碎冰苦酒", "kind": "lose", "amount": 8},
        {"name": "黑麥苦酒", "kind": "lose", "amount": 10},
        {"name": "烈焰蜂蜜酒", "kind": "strong"},
        {"name": "老兵烈酒", "kind": "strong"},
        {"name": "賭徒黑麥酒", "kind": "risky"},
        {"name": "滿杯泡沫", "kind": "reroll"},
        {"name": f"{CHARACTER_NAME}的換杯", "kind": "reroll"},
    ]
    effect = random.choice(effects)
    header = "**命運杯**｜免費｜不限次數\n"
    if effect["kind"] == "reroll":
        non_reroll = [item for item in effects if item["kind"] != "reroll"]
        second = random.choice(non_reroll)
        return (
            header
            + f"你抽到：**{effect['name']}**。\n"
            + f"泡沫多得不像話，{CHARACTER_NAME}直接把杯子拿開：『這杯不算，我給你換一杯。』\n\n"
            + resolve_fatecup_effect(user_id, second)
        )
    return header + resolve_fatecup_effect(user_id, effect)



async def ai_narrate_match_round(
    interaction: discord.Interaction,
    *,
    round_no: int,
    winner: str,
    loser: str,
    context: str,
) -> str:
    task_instruction = (
        f"任務：根據給定勝負，描寫{CHARACTER_NAME}與{COMBAT_NAME}的一場友好騎士切磋。"
        f"必須全程第三人稱。{CHARACTER_NAME}稱為『{CHARACTER_NAME}』或『他』，{COMBAT_NAME}稱為『{COMBAT_NAME}』或『他』。"
        "必須遵守給定結果，不得改變勝負。"
        "語氣像旁白和解說，不要過度華麗，不要像系統播報。"
        "可以寫出兩人的默契、照拂與競爭感，但不要寫成敵意廝殺。"
        "輸出 3 到 5 句。不要使用 emoji。"
    )
    user_message = (
        f"第 {round_no} 場切磋。勝者：{winner}。敗者：{loser}。"
        f"已知局勢：{context}。請描寫這一場的過程。"
    )
    return await call_deepseek(
        interaction=interaction,
        user_message=user_message,
        task_instruction=task_instruction,
        max_tokens=650,
        temperature=0.82,
        use_identity_note=False,
        system_prompt=DUEL_NARRATOR_SYSTEM_PROMPT,
    )


class DuelBetView(PlayerOnlyView):
    def __init__(self, user_id: int, bet: int, *, mode: str, predicted_winner: Optional[str] = None, predicted_score: Optional[tuple[int, int]] = None):
        super().__init__(user_id, timeout=600)
        self.bet = bet
        self.mode = mode
        self.predicted_winner = predicted_winner
        self.predicted_score = predicted_score
        self.results: list[str] = []
        self.round_no = 0
        self.scheduled_results = [random.choice([CHARACTER_NAME, COMBAT_NAME]) for _ in range(5)]
        self.log: list[str] = []

    def score(self) -> tuple[int, int]:
        return self.results.count(CHARACTER_NAME), self.results.count(COMBAT_NAME)

    def min_bet(self) -> int:
        return DUEL_WINNER_MIN_BET if self.mode == "winner" else DUEL_SCORE_MIN_BET

    def header(self) -> str:
        r, e = self.score()
        if self.mode == "winner":
            pred = f"預判勝者：**{self.predicted_winner}**"
            odds = "猜中勝者：返還 2 倍下注"
        else:
            pr, pe = self.predicted_score or (0, 0)
            pred = f"預判比分：**{CHARACTER_NAME} {pr} : {pe} {COMBAT_NAME}**"
            odds = "猜中比分：返還 20 倍下注"
        return (
            f"**五場切磋下注**｜下注：{self.bet} {CURRENCY_NAME}｜最小投注：{self.min_bet()} {CURRENCY_NAME}\n"
            f"{pred}\n"
            f"{odds}\n"
            f"目前比分：**{CHARACTER_NAME} {r} : {e} {COMBAT_NAME}**\n"
        )

    async def final_text(self, interaction: discord.Interaction) -> str:
        r, e = self.score()
        final_winner = CHARACTER_NAME if r > e else COMBAT_NAME

        if self.mode == "winner":
            won = self.predicted_winner == final_winner
            reward = self.bet * 2
        else:
            won = self.predicted_score == (r, e)
            reward = self.bet * 20

        if won:
            payout(interaction.user.id, reward)
            result = f"下注成功！{CHARACTER_NAME}把錢袋推回你手邊：收入 {reward} {CURRENCY_NAME}。{format_balance(interaction.user.id)}"
        else:
            result = f"下注失敗。最終比分是 **{CHARACTER_NAME} {r} : {e} {COMBAT_NAME}**。{format_balance(interaction.user.id)}"
        return f"\n\n**最終勝者：{final_winner}。**\n{result}"

    def render_with_logs(self, extra: str = "") -> str:
        logs = "\n\n".join(self.log[-5:]) if self.log else "演武場邊的旗幟已經掛起，五場切磋尚未開始。"
        return f"{self.header()}\n{logs}{extra}"

    @discord.ui.button(label="下一場", style=discord.ButtonStyle.primary)
    async def next_round(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()

        set_all_items_disabled(self, True)
        if interaction.message:
            await interaction.message.edit(
                content=self.render_with_logs(f"\n\n{CHARACTER_NAME}正在整理下一場的戰況，請稍等片刻。"),
                view=self,
            )

        self.round_no += 1
        winner = self.scheduled_results[self.round_no - 1]
        loser = COMBAT_NAME if winner == CHARACTER_NAME else CHARACTER_NAME
        self.results.append(winner)
        context = f"目前已完成 {self.round_no - 1} 場；此前勝者依序為：{', '.join(self.results[:-1]) or '尚無'}"
        narration = await ai_narrate_match_round(
            interaction,
            round_no=self.round_no,
            winner=winner,
            loser=loser,
            context=context,
        )
        self.log.append(f"**第 {self.round_no} 場：{winner} 勝。**\n{narration}")
        content = self.render_with_logs()

        if self.round_no >= 5:
            disable_all_items(self)
            content += await self.final_text(interaction)
            self.stop()
        else:
            set_all_items_disabled(self, False)

        if interaction.message:
            await interaction.message.edit(content=content, view=self)
