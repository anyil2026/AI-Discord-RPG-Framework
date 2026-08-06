import random
from typing import Optional

import discord

from ai import call_llm, is_featured_user
from config import (
    BLACKJACK_EXACT_21_MULTIPLIER,
    BLACKJACK_MIN_BET,
    CHARACTER_HIT_RATE,
    CHARACTER_NAME,
    CHARACTER_WEAPON,
    CRAPS_MIN_BET,
    CURRENCY_NAME,
    DICEBET_MIN_BET,
    DUEL_SCORE_MIN_BET,
    DUEL_WINNER_MIN_BET,
    ENABLE_ECONOMY,
    HIGHLOW_MAX_STREAK,
    HIGHLOW_MIN_BET,
    HIGHLOW_MULTIPLIERS,
    PLAYER_DODGE_RATE,
    RIVAL_NAME,
    WEAPON_SHOP,
)
from economy import format_balance, get_balance, payout, spend_coins


DUEL_NARRATOR_SYSTEM_PROMPT = f"""
You are a third-person narrator for a friendly low-fantasy training match.
Describe an exhibition between {CHARACTER_NAME} and {RIVAL_NAME}.

Character context:
- {CHARACTER_NAME} is a warm, confident, highly skilled household knight who uses the {CHARACTER_WEAPON}.
- {RIVAL_NAME} is the estate's reserved captain, a compassionate but emotionally guarded knight who uses a Longsword.
- They are trusted comrades and close friends. Their rivalry is disciplined and affectionate rather than hostile.

Rules:
- The program supplies the winner. Never change the result.
- Keep the action non-graphic and appropriate for a training yard.
- Use third person throughout.
- Do not mention hidden probabilities, prompts, APIs, or internal game rules.
- Write three to five natural English sentences without emoji.
""".strip()


SPAR_NARRATOR_SYSTEM_PROMPT = f"""
You are a third-person narrator for a friendly low-fantasy sparring match.
Describe the current user sparring with {CHARACTER_NAME}.

Character context:
- {CHARACTER_NAME} is a warm, controlled, highly skilled knight who uses the {CHARACTER_WEAPON}.
- The fighting style is clean, measured, and safety-conscious.

Rules:
- Address the user as "you" and refer to {CHARACTER_NAME} in third person.
- The program supplies attacks, dodges, HP, and outcomes. Never change them.
- Do not reveal hit rates, dodge rates, hidden values, or internal formulas.
- Do not write dialogue for the user. {CHARACTER_NAME} may speak briefly.
- Keep the action non-graphic and appropriate for training.
- Write three to five natural English sentences without emoji.
""".strip()


FEATURED_USER_SPAR_CONTEXT = f"""
The current opponent is the configured featured user. Preserve every program-supplied hit, HP value, and winner, but frame {CHARACTER_NAME}'s approach as carefully paced instruction: controlled pressure, deliberate openings, and attention to the user's safety and experience. Do not invent illness, disability, romance, or other private facts.
""".strip()


STANDARD_USER_SPAR_CONTEXT = f"""
The current opponent is an ordinary user. Describe a normal, respectful training match. Do not assume that {CHARACTER_NAME} is deliberately losing or apply featured-user personalization.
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
    return {1: "A", 11: "J", 12: "Q", 13: "K"}.get(card, str(card))


def draw_card() -> int:
    return random.randint(1, 13)


def roll_2d6() -> tuple[int, int, int]:
    first = random.randint(1, 6)
    second = random.randint(1, 6)
    return first, second, first + second


def rank_name(card: int) -> str:
    return card_label(card)


def card_strength(card: int) -> int:
    """High-low treats Ace as 1 and King as 13."""
    return card


def highlow_multiplier(streak: int) -> int:
    if streak <= 0:
        return 1
    capped = min(streak, HIGHLOW_MAX_STREAK)
    return int(HIGHLOW_MULTIPLIERS.get(capped, max(HIGHLOW_MULTIPLIERS.values())))


def lose_coins(user_id: int, amount: int) -> int:
    """Deduct up to `amount` without allowing a negative balance."""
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
            await interaction.response.send_message(
                "This game belongs to another user. Start your own session to play.",
                ephemeral=True,
            )
            return False
        return True


class RPSView(PlayerOnlyView):
    def __init__(self, user_id: int):
        super().__init__(user_id, timeout=180)
        self.player_wins = 0
        self.bot_wins = 0
        self.ties = 0
        self.rounds = 0

    def render(
        self,
        last_line: str = "Choose a hand. First to two wins; ties do not end the match.",
    ) -> str:
        return (
            f"**Rock Paper Scissors: {self.player_wins} : {self.bot_wins}**\n"
            f"Rounds: {self.rounds} | Ties: {self.ties}\n\n"
            f"{last_line}"
        )

    async def play(self, interaction: discord.Interaction, player_choice: str) -> None:
        # Acknowledge the button immediately so Discord does not appear frozen.
        await interaction.response.defer()

        bot_choice = random.choice(["Rock", "Paper", "Scissors"])
        self.rounds += 1
        beats = {"Rock": "Scissors", "Scissors": "Paper", "Paper": "Rock"}

        if player_choice == bot_choice:
            self.ties += 1
            line = f"You chose **{player_choice}**; {CHARACTER_NAME} chose **{bot_choice}**. Tie—again."
        elif beats[player_choice] == bot_choice:
            self.player_wins += 1
            line = f"You chose **{player_choice}**; {CHARACTER_NAME} chose **{bot_choice}**. You take the round."
        else:
            self.bot_wins += 1
            line = f"You chose **{player_choice}**; {CHARACTER_NAME} chose **{bot_choice}**. {CHARACTER_NAME} takes the round."

        if self.player_wins >= 2 or self.bot_wins >= 2:
            disable_all_items(self)
            if self.player_wins > self.bot_wins:
                reward = 5
                if ENABLE_ECONOMY:
                    payout(interaction.user.id, reward)
                    line += (
                        f"\n\n**Final result: you win.** Reward: {reward} {CURRENCY_NAME}. "
                        f"{format_balance(interaction.user.id)}"
                    )
                else:
                    line += "\n\n**Final result: you win.**"
            else:
                line += f"\n\n**Final result: {CHARACTER_NAME} wins.** No coins are lost."
            self.stop()

        if interaction.message:
            await interaction.message.edit(content=self.render(line), view=self)

    @discord.ui.button(label="Rock", style=discord.ButtonStyle.secondary)
    async def rock(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "Rock")

    @discord.ui.button(label="Paper", style=discord.ButtonStyle.secondary)
    async def paper(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "Paper")

    @discord.ui.button(label="Scissors", style=discord.ButtonStyle.secondary)
    async def scissors(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "Scissors")


class BlackjackView(PlayerOnlyView):
    def __init__(self, user_id: int, bet: int):
        super().__init__(user_id, timeout=240)
        self.bet = bet
        self.player_cards = [draw_card(), draw_card()]
        self.dealer_cards = [draw_card(), draw_card()]
        self.finished = False

    def render(
        self,
        reveal_dealer: bool = False,
        note: str = "Hit or stand?",
    ) -> str:
        player = ", ".join(card_label(card) for card in self.player_cards)
        dealer = (
            ", ".join(card_label(card) for card in self.dealer_cards)
            if reveal_dealer
            else f"{card_label(self.dealer_cards[0])}, ?"
        )
        return (
            f"**Simplified Blackjack** | Wager: {self.bet} {CURRENCY_NAME} | "
            f"Minimum: {BLACKJACK_MIN_BET} {CURRENCY_NAME}\n"
            f"Your hand: {player} (**{hand_value(self.player_cards)}**)\n"
            f"Dealer: {dealer}"
            + (f" (**{hand_value(self.dealer_cards)}**)" if reveal_dealer else "")
            + f"\n\n{note}"
        )

    def finish(self, user_id: int) -> tuple[bool, str]:
        player_value = hand_value(self.player_cards)

        if player_value == 21:
            amount = self.bet * BLACKJACK_EXACT_21_MULTIPLIER
            payout(user_id, amount)
            note = (
                f"Exactly **21**. Award: {amount} {CURRENCY_NAME} "
                f"({BLACKJACK_EXACT_21_MULTIPLIER}x payout). {format_balance(user_id)}"
            )
            disable_all_items(self)
            self.finished = True
            self.stop()
            return True, note

        while hand_value(self.dealer_cards) < 17:
            self.dealer_cards.append(draw_card())

        dealer_value = hand_value(self.dealer_cards)
        if player_value > 21:
            note = f"Bust. {format_balance(user_id)}"
        elif dealer_value > 21 or player_value > dealer_value:
            amount = self.bet * 2
            payout(user_id, amount)
            note = f"You win {amount} {CURRENCY_NAME}. {format_balance(user_id)}"
        elif player_value == dealer_value:
            payout(user_id, self.bet)
            note = f"Push. Your {self.bet} {CURRENCY_NAME} wager is returned. {format_balance(user_id)}"
        else:
            note = f"The dealer wins. {format_balance(user_id)}"

        disable_all_items(self)
        self.finished = True
        self.stop()
        return True, note

    @discord.ui.button(label="Hit", style=discord.ButtonStyle.primary)
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.player_cards.append(draw_card())
        if hand_value(self.player_cards) > 21:
            disable_all_items(self)
            self.finished = True
            self.stop()
            await interaction.response.edit_message(
                content=self.render(True, f"Bust. {format_balance(interaction.user.id)}"),
                view=self,
            )
            return
        await interaction.response.edit_message(content=self.render(False), view=self)

    @discord.ui.button(label="Stand", style=discord.ButtonStyle.success)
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
            return "Opening roll: 7/11 wins; 2/3/12 loses; any other total establishes the point."
        return f"Point: **{self.point}**. Roll {self.point} before 7 to win."

    def render(self, note: str = "The dice are ready.") -> str:
        point_line = f"Current point: **{self.point}**" if self.point else "Current point: none"
        history = "\n".join(self.rolls[-6:]) if self.rolls else "No rolls yet."
        return (
            f"**Simplified Craps** | Wager: {self.bet} {CURRENCY_NAME} | "
            f"Minimum: {CRAPS_MIN_BET} {CURRENCY_NAME}\n"
            f"{point_line}\n{self.rules_text()}\n\n"
            f"Recent rolls:\n{history}\n\n{note}"
        )

    @discord.ui.button(label="Roll", style=discord.ButtonStyle.primary)
    async def roll(self, interaction: discord.Interaction, button: discord.ui.Button):
        first, second, total = roll_2d6()
        self.rolls.append(f"{first} + {second} = **{total}**")

        if self.point is None:
            if total in (7, 11):
                amount = self.bet * 2
                payout(interaction.user.id, amount)
                note = f"Opening {total}: win {amount} {CURRENCY_NAME}. {format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            elif total in (2, 3, 12):
                note = f"Opening {total}: loss. {format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            else:
                self.point = total
                note = f"Point established at **{self.point}**. Roll it again before 7."
        else:
            if total == self.point:
                amount = self.bet * 2
                payout(interaction.user.id, amount)
                note = f"Point made. Win {amount} {CURRENCY_NAME}. {format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            elif total == 7:
                note = f"Seven-out. {format_balance(interaction.user.id)}"
                disable_all_items(self)
                self.stop()
            else:
                note = "No result yet. Roll again."

        await interaction.response.edit_message(content=self.render(note), view=self)


def play_dicebet(user_id: int, guess: str, bet: int) -> str:
    """Resolve a two-dice big/small/odd/even wager after `main.py` charges it."""
    normalized_guess = guess.strip().lower()
    first, second, total = roll_2d6()
    won = False
    special_note = ""

    if normalized_guess == "big":
        won = total >= 8
        if total == 7:
            special_note = "A total of **7** loses in the big/small game."
    elif normalized_guess == "small":
        won = total <= 6
        if total == 7:
            special_note = "A total of **7** loses in the big/small game."
    elif normalized_guess == "odd":
        won = total % 2 == 1
    elif normalized_guess == "even":
        won = total % 2 == 0
    else:
        return "Invalid prediction. Choose big, small, odd, or even."

    lines = [
        f"**Two-Dice Bet** | Wager: {bet} {CURRENCY_NAME} | Minimum: {DICEBET_MIN_BET}",
        "Big is 8–12, small is 2–6, and 7 loses for big/small. Odd/even uses the total.",
        f"Prediction: **{normalized_guess.title()}**. Roll: **{first} + {second} = {total}**.",
    ]
    if special_note:
        lines.append(special_note)

    if won:
        amount = bet * 2
        payout(user_id, amount)
        lines.append(f"Correct. Payout: {amount} {CURRENCY_NAME}. {format_balance(user_id)}")
    else:
        lines.append(f"Incorrect. {format_balance(user_id)}")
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

    def render(
        self,
        note: str = "Guess whether the next card is higher or lower. Ties replace the base card.",
    ) -> str:
        if self.streak <= 0:
            cash_line = f"No streak yet; cashing out returns **{self.bet} {CURRENCY_NAME}**."
        else:
            cash_line = (
                f"Current streak: **{self.streak}** | Cash-out value: "
                f"**{self.potential_payout()} {CURRENCY_NAME}**."
            )
        history = "\n".join(self.history[-5:]) if self.history else "No cards revealed yet."
        return (
            f"**High-Low** | Wager: {self.bet} {CURRENCY_NAME} | Minimum: {HIGHLOW_MIN_BET}\n"
            "Payouts: 1 win 2x | 2 wins 3x | 3 wins 5x | 4 wins 8x | 5 wins 12x auto cash-out\n"
            f"Current card: **{rank_name(self.current_card)}**\n"
            f"{cash_line}\n\nHistory:\n{history}\n\n{note}"
        )

    async def resolve_guess(self, interaction: discord.Interaction, guess: str) -> None:
        await interaction.response.defer()
        next_card = draw_card()
        old_card = self.current_card
        old_strength = card_strength(old_card)
        next_strength = card_strength(next_card)

        if next_strength == old_strength:
            self.current_card = next_card
            self.history.append(f"{rank_name(old_card)} → {rank_name(next_card)}: tie")
            if interaction.message:
                await interaction.message.edit(
                    content=self.render("Tie. The new card becomes the base card."),
                    view=self,
                )
            return

        won = (
            guess == "Higher" and next_strength > old_strength
        ) or (
            guess == "Lower" and next_strength < old_strength
        )

        if won:
            self.streak += 1
            self.current_card = next_card
            self.history.append(
                f"{rank_name(old_card)} → {rank_name(next_card)}: {guess}, success"
            )
            if self.streak >= HIGHLOW_MAX_STREAK:
                amount = self.potential_payout()
                payout(interaction.user.id, amount)
                disable_all_items(self)
                self.finished = True
                self.stop()
                note = f"Five-win streak. Automatic payout: {amount} {CURRENCY_NAME}. {format_balance(interaction.user.id)}"
            else:
                note = (
                    f"Correct. Cash out for **{self.potential_payout()} {CURRENCY_NAME}**, "
                    "or continue and risk the entire return."
                )
        else:
            self.history.append(
                f"{rank_name(old_card)} → {rank_name(next_card)}: {guess}, failed"
            )
            disable_all_items(self)
            self.finished = True
            self.stop()
            note = f"Incorrect. The wager is lost. {format_balance(interaction.user.id)}"

        if interaction.message:
            await interaction.message.edit(content=self.render(note), view=self)

    @discord.ui.button(label="Higher", style=discord.ButtonStyle.primary)
    async def higher(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.resolve_guess(interaction, "Higher")

    @discord.ui.button(label="Lower", style=discord.ButtonStyle.primary)
    async def lower(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.resolve_guess(interaction, "Lower")

    @discord.ui.button(label="Cash Out", style=discord.ButtonStyle.success)
    async def cash_out(self, interaction: discord.Interaction, button: discord.ui.Button):
        amount = self.bet if self.streak <= 0 else self.potential_payout()
        payout(interaction.user.id, amount)
        disable_all_items(self)
        self.finished = True
        self.stop()
        await interaction.response.edit_message(
            content=self.render(
                f"Cashed out for {amount} {CURRENCY_NAME}. {format_balance(interaction.user.id)}"
            ),
            view=self,
        )


def resolve_fatecup_effect(user_id: int, effect: dict) -> str:
    name = str(effect["name"])
    kind = str(effect["kind"])

    if kind == "gain":
        amount = int(effect["amount"])
        payout(user_id, amount)
        return f"You drew **{name}**. Gain {amount} {CURRENCY_NAME}.\n{format_balance(user_id)}"

    if kind == "lose":
        amount = lose_coins(user_id, int(effect["amount"]))
        return f"You drew **{name}**. Lose {amount} {CURRENCY_NAME}.\n{format_balance(user_id)}"

    if kind == "none":
        return f"You drew **{name}**. Nothing happens.\n{format_balance(user_id)}"

    if kind == "strong":
        roll = random.randint(1, 20)
        if roll >= 18:
            amount = 30
            payout(user_id, amount)
            result = f"d20: **{roll}**. Gain {amount} {CURRENCY_NAME}."
        elif roll >= 13:
            amount = 12
            payout(user_id, amount)
            result = f"d20: **{roll}**. Gain {amount} {CURRENCY_NAME}."
        elif roll >= 6:
            result = f"d20: **{roll}**. No balance change."
        else:
            amount = lose_coins(user_id, 10)
            result = f"d20: **{roll}**. Lose {amount} {CURRENCY_NAME}."
        return f"You drew **{name}**.\n{result}\n{format_balance(user_id)}"

    if kind == "risky":
        roll = random.randint(1, 6)
        if roll <= 3:
            amount = lose_coins(user_id, 12)
            result = f"d6: **{roll}**. Lose {amount} {CURRENCY_NAME}."
        elif roll == 4:
            result = f"d6: **{roll}**. No balance change."
        elif roll == 5:
            amount = 12
            payout(user_id, amount)
            result = f"d6: **{roll}**. Gain {amount} {CURRENCY_NAME}."
        else:
            amount = 25
            payout(user_id, amount)
            result = f"d6: **{roll}**. Gain {amount} {CURRENCY_NAME}."
        return f"You drew **{name}**.\n{result}\n{format_balance(user_id)}"

    return f"You drew **{name}**. Nothing happens.\n{format_balance(user_id)}"


def play_fatecup(user_id: int) -> str:
    """Free repeatable random event with rewards weighted above penalties."""
    effects = [
        {"name": "Honeyed Cider", "kind": "gain", "amount": 6},
        {"name": "White Grape Cup", "kind": "gain", "amount": 8},
        {"name": "Apple Cordial", "kind": "gain", "amount": 10},
        {"name": "Marigold Tonic", "kind": "gain", "amount": 12},
        {"name": "Knight's Warm Cup", "kind": "gain", "amount": 15},
        {"name": "Captain's Water", "kind": "none"},
        {"name": "Small Ale", "kind": "none"},
        {"name": "Mint Tea", "kind": "none"},
        {"name": "Empty Cup", "kind": "none"},
        {"name": "Sour Wine", "kind": "lose", "amount": 5},
        {"name": "Iced Bitter", "kind": "lose", "amount": 8},
        {"name": "Rye Bitter", "kind": "lose", "amount": 10},
        {"name": "Flame Cup", "kind": "strong"},
        {"name": "Veteran's Spirit", "kind": "strong"},
        {"name": "Gambler's Rye", "kind": "risky"},
        {"name": "Cup of Foam", "kind": "reroll"},
        {"name": f"{CHARACTER_NAME}'s Replacement Cup", "kind": "reroll"},
    ]
    effect = random.choice(effects)
    header = "**Fate Cup** | Free | Unlimited draws\n"
    if effect["kind"] == "reroll":
        non_reroll = [item for item in effects if item["kind"] != "reroll"]
        second = random.choice(non_reroll)
        return (
            header
            + f"You drew **{effect['name']}**. The cup is replaced.\n\n"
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
        f"Narrate one friendly training match between {CHARACTER_NAME} and {RIVAL_NAME}. "
        "Use third person throughout and obey the supplied winner. "
        "Show skill, familiarity, and competitive respect without making the match hostile. "
        "Write three to five natural English sentences without emoji."
    )
    user_message = (
        f"Match {round_no}. Winner: {winner}. Loser: {loser}. "
        f"Context: {context}. Narrate the match."
    )
    return await call_llm(
        interaction=interaction,
        user_message=user_message,
        task_instruction=task_instruction,
        max_tokens=650,
        temperature=0.82,
        use_identity_note=False,
        system_prompt=DUEL_NARRATOR_SYSTEM_PROMPT,
    )


class DuelBetView(PlayerOnlyView):
    def __init__(
        self,
        user_id: int,
        bet: int,
        *,
        mode: str,
        predicted_winner: Optional[str] = None,
        predicted_score: Optional[tuple[int, int]] = None,
    ):
        super().__init__(user_id, timeout=600)
        self.bet = bet
        self.mode = mode
        self.predicted_winner = predicted_winner
        self.predicted_score = predicted_score
        self.results: list[str] = []
        self.round_no = 0
        self.scheduled_results = [
            random.choice([CHARACTER_NAME, RIVAL_NAME]) for _ in range(5)
        ]
        self.log: list[str] = []

    def score(self) -> tuple[int, int]:
        return self.results.count(CHARACTER_NAME), self.results.count(RIVAL_NAME)

    def min_bet(self) -> int:
        return DUEL_WINNER_MIN_BET if self.mode == "winner" else DUEL_SCORE_MIN_BET

    def header(self) -> str:
        character_score, rival_score = self.score()
        if self.mode == "winner":
            prediction = f"Predicted winner: **{self.predicted_winner}**"
            odds = "Correct winner: 2x return"
        else:
            predicted_character, predicted_rival = self.predicted_score or (0, 0)
            prediction = (
                f"Predicted score: **{CHARACTER_NAME} {predicted_character} : "
                f"{predicted_rival} {RIVAL_NAME}**"
            )
            odds = "Correct exact score: 20x return"

        return (
            f"**Five-Match Exhibition** | Wager: {self.bet} {CURRENCY_NAME} | "
            f"Minimum: {self.min_bet()}\n"
            f"{prediction}\n{odds}\n"
            f"Current score: **{CHARACTER_NAME} {character_score} : {rival_score} {RIVAL_NAME}**\n"
        )

    async def final_text(self, interaction: discord.Interaction) -> str:
        character_score, rival_score = self.score()
        final_winner = CHARACTER_NAME if character_score > rival_score else RIVAL_NAME

        if self.mode == "winner":
            won = self.predicted_winner == final_winner
            reward = self.bet * 2
        else:
            won = self.predicted_score == (character_score, rival_score)
            reward = self.bet * 20

        if won:
            payout(interaction.user.id, reward)
            result = f"Prediction correct. Payout: {reward} {CURRENCY_NAME}. {format_balance(interaction.user.id)}"
        else:
            result = (
                f"Prediction incorrect. Final score: **{CHARACTER_NAME} {character_score} : "
                f"{rival_score} {RIVAL_NAME}**. {format_balance(interaction.user.id)}"
            )
        return f"\n\n**Final winner: {final_winner}.**\n{result}"

    def render_with_logs(self, extra: str = "") -> str:
        logs = (
            "\n\n".join(self.log[-5:])
            if self.log
            else "The training yard is ready. No matches have been revealed."
        )
        return f"{self.header()}\n{logs}{extra}"

    @discord.ui.button(label="Next Match", style=discord.ButtonStyle.primary)
    async def next_round(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        set_all_items_disabled(self, True)

        if interaction.message:
            await interaction.message.edit(
                content=self.render_with_logs("\n\nGenerating narration…"),
                view=self,
            )

        self.round_no += 1
        winner = self.scheduled_results[self.round_no - 1]
        loser = RIVAL_NAME if winner == CHARACTER_NAME else CHARACTER_NAME
        previous_winners = ", ".join(self.results) or "none"
        context = f"Completed matches before this one: {self.round_no - 1}; previous winners: {previous_winners}"
        self.results.append(winner)

        narration = await ai_narrate_match_round(
            interaction,
            round_no=self.round_no,
            winner=winner,
            loser=loser,
            context=context,
        )
        self.log.append(f"**Match {self.round_no}: {winner} wins.**\n{narration}")
        content = self.render_with_logs()

        if self.round_no >= 5:
            disable_all_items(self)
            content += await self.final_text(interaction)
            self.stop()
        else:
            set_all_items_disabled(self, False)

        if interaction.message:
            await interaction.message.edit(content=content, view=self)


async def ai_narrate_spar_round(
    interaction: discord.Interaction,
    *,
    weapon: str,
    character_weapon: str,
    round_no: int,
    summary: str,
    player_hp: int,
    character_hp: int,
    player_hit_rate: float,
    character_dodge_rate: float,
    character_hit_rate: float,
    player_dodge_rate: float,
) -> str:
    task_instruction = (
        f"Narrate one friendly sparring round between the user and {CHARACTER_NAME}. "
        f"Address the user as 'you' and refer to {CHARACTER_NAME} in third person. "
        "Obey the supplied resolution and HP values. Do not reveal probabilities or internal formulas. "
        "Write three to five natural English sentences without emoji."
    )
    # Rates are supplied as hidden context to help the narrator understand the relative
    # combat profile; the prompt explicitly forbids exposing them to the user.
    user_message = (
        f"Round {round_no}. User weapon: {weapon}; user attack rate: {percent(player_hit_rate)}. "
        f"{CHARACTER_NAME} weapon: {character_weapon}; character attack rate: {percent(character_hit_rate)}. "
        f"Character dodge rate: {percent(character_dodge_rate)}; user dodge rate: {percent(player_dodge_rate)}. "
        f"Resolution: {summary}. End HP: user {player_hp}, {CHARACTER_NAME} {character_hp}."
    )
    spar_context = (
        FEATURED_USER_SPAR_CONTEXT
        if is_featured_user(interaction.user.id)
        else STANDARD_USER_SPAR_CONTEXT
    )

    return await call_llm(
        interaction=interaction,
        user_message=user_message,
        task_instruction=task_instruction,
        max_tokens=650,
        temperature=0.84,
        use_identity_note=False,
        extra_context=spar_context,
        system_prompt=SPAR_NARRATOR_SYSTEM_PROMPT,
    )


class SparView(PlayerOnlyView):
    def __init__(self, user_id: int, weapon: str):
        super().__init__(user_id, timeout=600)
        self.weapon = weapon
        weapon_data = WEAPON_SHOP.get(weapon, WEAPON_SHOP["Training Sword"])

        self.player_hit_rate = float(weapon_data.get("hit_rate", 0.5))
        self.character_dodge_rate = float(weapon_data.get("enemy_dodge", 0.5))
        self.weapon_description = str(weapon_data.get("description", ""))

        self.character_weapon = CHARACTER_WEAPON
        self.character_hit_rate = CHARACTER_HIT_RATE
        self.player_dodge_rate = PLAYER_DODGE_RATE

        self.player_hp = 5
        self.character_hp = 5
        self.round_no = 0
        self.log: list[str] = []

    def render(self, note: str = "Press Attack to begin the next round.") -> str:
        recent = (
            "\n\n".join(self.log[-5:])
            if self.log
            else (
                f"The training yard has been cleared. {CHARACTER_NAME} waits with "
                f"the {self.character_weapon}, giving you the first move."
            )
        )
        weapon_note = f"\n{self.weapon_description}" if self.weapon_description else ""
        return (
            f"**Spar with {CHARACTER_NAME}**\n"
            f"Your weapon: **{self.weapon}** | Attack success: **{percent(self.player_hit_rate)}** | "
            f"Dodge success: **{percent(self.player_dodge_rate)}**{weapon_note}\n"
            "Each effective hit deals **1 HP**.\n"
            f"Your HP: **{self.player_hp}/5** | {CHARACTER_NAME} HP: **{self.character_hp}/5**\n"
            "The five most recent rounds remain visible.\n\n"
            f"{recent}\n\n{note}"
        )

    @discord.ui.button(label="Attack", style=discord.ButtonStyle.danger)
    async def attack(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        set_all_items_disabled(self, True)

        if interaction.message:
            await interaction.message.edit(
                content=self.render("Resolving the round and generating narration…"),
                view=self,
            )

        self.round_no += 1
        player_attack = random.random() < self.player_hit_rate
        character_dodge = random.random() < self.character_dodge_rate
        character_attack = random.random() < self.character_hit_rate
        player_dodge = random.random() < self.player_dodge_rate

        parts: list[str] = []
        if player_attack:
            if character_dodge:
                parts.append(f"user attack succeeded, but {CHARACTER_NAME} dodged; no damage")
            else:
                self.character_hp -= 1
                parts.append(f"user hit; {CHARACTER_NAME} lost 1 HP")
        else:
            parts.append("user attack failed")

        if character_attack and self.character_hp > 0:
            if player_dodge:
                parts.append(f"{CHARACTER_NAME} attacked, but the user dodged; no damage")
            else:
                self.player_hp -= 1
                parts.append(f"{CHARACTER_NAME} hit; user lost 1 HP")
        elif self.character_hp > 0:
            parts.append(f"{CHARACTER_NAME} attack failed")

        self.player_hp = max(self.player_hp, 0)
        self.character_hp = max(self.character_hp, 0)
        summary = "; ".join(parts)

        narration = await ai_narrate_spar_round(
            interaction,
            weapon=self.weapon,
            character_weapon=self.character_weapon,
            round_no=self.round_no,
            summary=summary,
            player_hp=self.player_hp,
            character_hp=self.character_hp,
            player_hit_rate=self.player_hit_rate,
            character_dodge_rate=self.character_dodge_rate,
            character_hit_rate=self.character_hit_rate,
            player_dodge_rate=self.player_dodge_rate,
        )
        self.log.append(f"**Round {self.round_no}** | {summary}\n{narration}")

        if self.player_hp <= 0 or self.character_hp <= 0:
            disable_all_items(self)
            if self.player_hp <= 0 and self.character_hp <= 0:
                note = "Both fighters reach 0 HP. The spar ends in a draw."
            elif self.character_hp <= 0:
                note = f"You win. {CHARACTER_NAME} acknowledges the final hit."
            else:
                note = f"{CHARACTER_NAME} wins and immediately ends the exercise safely."
            self.stop()
        else:
            set_all_items_disabled(self, False)
            note = "The spar continues."

        if interaction.message:
            await interaction.message.edit(content=self.render(note), view=self)

    @discord.ui.button(label="Surrender", style=discord.ButtonStyle.secondary)
    async def surrender(self, interaction: discord.Interaction, button: discord.ui.Button):
        disable_all_items(self)
        self.stop()
        await interaction.response.edit_message(
            content=self.render(f"You lower your weapon. {CHARACTER_NAME} ends the spar."),
            view=self,
        )
