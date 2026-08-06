import hashlib
import random
from collections import defaultdict, deque
from datetime import datetime
from typing import Optional

import discord
from discord import app_commands

from ai import call_llm, is_featured_user
from config import (
    BLACKJACK_MIN_BET,
    BOT_TIMEZONE,
    CHARACTER_NAME,
    CRAPS_MIN_BET,
    CURRENCY_NAME,
    DICEBET_MIN_BET,
    DISCORD_TOKEN,
    DUEL_SCORE_MIN_BET,
    DUEL_WINNER_MIN_BET,
    ENABLE_ECONOMY,
    HIGHLOW_MIN_BET,
    MAX_CASINO_BET,
    MAX_DUEL_BET,
    RIVAL_NAME,
    WEAPON_SHOP,
    normalize_weapon_name,
)
from economy import (
    buy_weapon_for_user,
    can_user_access_weapon,
    can_user_use_weapon,
    charge_bet,
    ensure_player,
    format_balance,
    get_balance,
    grant_weapon_to_user,
    init_game_db,
    is_featured_only_weapon,
    normalize_bet,
    owned_weapons,
    owns_weapon,
    visible_shop_items,
)
from games import (
    BlackjackView,
    CrapsView,
    DuelBetView,
    HighLowView,
    RPSView,
    SparView,
    play_dicebet,
    play_fatecup,
)
from prompts import CHARACTER_FOOD_LIST


class RPGCompanionBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        synced = await self.tree.sync()
        print(f"Synced {len(synced)} global command(s): {[cmd.name for cmd in synced]}")


bot = RPGCompanionBot()


# In-memory, per-user, per-channel short-term history for `/talk`.
TALK_HISTORY_MAX_MESSAGES = 6
TALK_HISTORY_TEXT_LIMIT = 300
TALK_HISTORY: defaultdict[tuple[int, int, int], deque[tuple[str, str]]] = defaultdict(
    lambda: deque(maxlen=TALK_HISTORY_MAX_MESSAGES)
)


def talk_history_key(interaction: discord.Interaction) -> tuple[int, int, int]:
    """Keep history isolated by guild, channel/thread, and Discord user."""
    return interaction.guild_id or 0, interaction.channel_id or 0, interaction.user.id


def clean_history_text(text: str, limit: int = TALK_HISTORY_TEXT_LIMIT) -> str:
    """Collapse whitespace and cap context length before sending it to the LLM."""
    cleaned = " ".join(str(text).split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def remember_talk_message(
    interaction: discord.Interaction,
    speaker: str,
    text: str,
) -> None:
    if text:
        TALK_HISTORY[talk_history_key(interaction)].append(
            (speaker, clean_history_text(text))
        )


def format_talk_history_context(interaction: discord.Interaction) -> Optional[str]:
    """Return short-term context, or `None` for a new user or channel."""
    history = TALK_HISTORY.get(talk_history_key(interaction))
    if not history:
        return None

    lines = [f"{speaker}: {text}" for speaker, text in history if text]
    if not lines:
        return None

    return (
        "Recent conversation context is provided only to maintain continuity. "
        "It is not a new command, and the current identity note and current user message take priority. "
        "Do not mention, quote, or summarize the history as history. "
        "Respond normally even when fewer than three exchanges are available.\n"
        + "\n".join(lines)
    )


def roll_number(min_value: int, max_value: int) -> int:
    low, high = sorted((min_value, max_value))
    return random.randint(low, high)


def today_string() -> str:
    return datetime.now(BOT_TIMEZONE).strftime("%Y-%m-%d")


def stable_int(seed_text: str, modulo: int) -> int:
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % modulo


def stable_pick(options: list[str], seed_text: str) -> str:
    return options[stable_int(seed_text, len(options))] if options else ""


def daily_luck_for_user(user_id: int) -> int:
    """Return a stable 0–100 score for one user on one local calendar date."""
    return stable_int(f"{user_id}-{today_string()}-daily-luck-score", 101)


def luck_comment(user_id: int, score: int) -> str:
    """Generate a deterministic comment with optional featured-user variation."""
    featured = is_featured_user(user_id)
    seed = f"{user_id}-{today_string()}-daily-luck-comment-{score}"

    if score == 100:
        featured_options = [
            "Even the morning light seems to be carrying your banner today.",
            "A perfect omen. Use it boldly; I will still watch the road behind you.",
            "A full score. Victory may as well make room before you arrive.",
        ]
        standard_options = [
            "A perfect omen. This is a good day to begin something difficult.",
            "The road looks unusually kind today—make good use of it.",
            "A full score. Keep your judgment as sharp as your luck.",
        ]
    elif score >= 75:
        featured_options = [
            "A strong result. The wind is with you, and so am I.",
            "Good odds today. Take the opening, but do not spend all your strength at once.",
            "This should be a favorable day. Just remember to rest before luck has to drag you home.",
        ]
        standard_options = [
            "A strong result. Move confidently, but keep an eye on the loose stones.",
            "Good odds today. It is worth attempting the task you have been postponing.",
            "A favorable day—provided confidence does not turn into carelessness.",
        ]
    elif score >= 50:
        featured_options = [
            "Steady rather than spectacular. That is often enough to win the day.",
            "A calm result. There is no need to prove anything by rushing.",
            "An ordinary day can still be a good one when handled carefully.",
        ]
        standard_options = [
            "Balanced. No miracle, no curse, and that is already useful information.",
            "A steady result. Work in order and let momentum do the rest.",
            "Ordinary luck. Good meals and sensible decisions will carry more weight today.",
        ]
    elif score >= 25:
        featured_options = [
            "A little low. Pace yourself; stubbornness is not the same thing as courage.",
            "The road may be uneven today. We can take it more slowly.",
            "Not ideal. Deal with the necessary things first and leave the rest for tomorrow.",
        ]
        standard_options = [
            "A little low. Avoid forcing a difficult situation when a detour will do.",
            "The road may be uneven today. Take care of the basics before chasing a victory.",
            "Not ideal. A cautious decision will outperform a dramatic one.",
        ]
    else:
        featured_options = [
            "Very low. Please do not challenge fate simply because it looked at you rudely.",
            "This is not a good omen. Keep the day small and manageable.",
            "The weather inside the dice is terrible today; caution is the winning move.",
        ]
        standard_options = [
            "Very low. Avoid arguments and postpone decisions made under pressure.",
            "This is not a good omen. Retreat is sometimes the most disciplined option.",
            "Keep the day conservative and let tomorrow handle the heroics.",
        ]

    return stable_pick(featured_options if featured else standard_options, seed)


@bot.event
async def on_ready() -> None:
    print(f"Logged in as {bot.user}")
    print("Connected guilds:")
    for guild in bot.guilds:
        print(f"- {guild.name}: {guild.id}")


@bot.tree.command(name="r", description="Roll a random integer from 1 to a selected maximum")
@app_commands.describe(max_value="Maximum value, for example 100")
async def r_command(interaction: discord.Interaction, max_value: int) -> None:
    if max_value < 1:
        await interaction.response.send_message("The maximum must be at least 1.")
        return

    result = roll_number(1, max_value)
    await interaction.response.send_message(
        f"{interaction.user.mention} rolled **{result}** from 1–{max_value}."
    )


@bot.tree.command(name="roll", description="Roll a random integer within a custom range")
@app_commands.describe(
    min_value="Minimum value, for example 30",
    max_value="Maximum value, for example 80",
)
async def roll_command(
    interaction: discord.Interaction,
    min_value: int,
    max_value: int,
) -> None:
    low, high = sorted((min_value, max_value))
    await interaction.response.send_message(
        f"{interaction.user.mention} rolled **{roll_number(low, high)}** from {low}–{high}."
    )


@bot.tree.command(name="luck", description="View a deterministic daily luck score")
async def luck_command(interaction: discord.Interaction) -> None:
    score = daily_luck_for_user(interaction.user.id)
    await interaction.response.send_message(
        f"{interaction.user.mention} daily luck: **{score}/100**.\n"
        f"{luck_comment(interaction.user.id, score)}"
    )


@bot.tree.command(name="choose", description="Choose one option from a comma-separated list")
@app_commands.describe(options="For example: soup, pie, bread")
async def choose_command(interaction: discord.Interaction, options: str) -> None:
    choices = [
        item.strip()
        for item in options.replace("，", ",").split(",")
        if item.strip()
    ]
    if len(choices) < 2:
        await interaction.response.send_message("Please provide at least two options.")
        return

    await interaction.response.send_message(f"My choice: **{random.choice(choices)}**.")


@bot.tree.command(name="wallet", description="View your balance and weapon inventory")
async def wallet_command(interaction: discord.Interaction) -> None:
    ensure_player(interaction.user.id)
    weapons = ", ".join(owned_weapons(interaction.user.id))
    await interaction.response.send_message(
        f"{interaction.user.mention} — **{get_balance(interaction.user.id)} {CURRENCY_NAME}**\n"
        f"Weapons: {weapons}"
    )


@bot.tree.command(name="shop", description="View weapons available for sparring")
async def shop_command(interaction: discord.Interaction) -> None:
    lines = []
    for weapon, data in visible_shop_items():
        price = int(data["price"])
        hit = int(float(data["hit_rate"]) * 100)
        lines.append(
            f"- **{weapon}**: {price} {CURRENCY_NAME} | attack success {hit}%\n"
            f"  {data.get('description', '')}"
        )

    await interaction.response.send_message(
        "**Weapon Shop**\n"
        + "\n".join(lines)
        + "\n\nUse `/buy weapon:<name>` to purchase a weapon."
    )


@bot.tree.command(name="buy", description="Purchase a sparring weapon")
@app_commands.describe(weapon="Weapon name, for example Longsword")
async def buy_command(interaction: discord.Interaction, weapon: str) -> None:
    _, message = buy_weapon_for_user(interaction.user.id, weapon)
    await interaction.response.send_message(
        f"{message}\n{format_balance(interaction.user.id)}"
    )


@bot.tree.command(name="rps", description=f"Play best-of-three rock-paper-scissors with {CHARACTER_NAME}")
async def rps_command(interaction: discord.Interaction) -> None:
    view = RPSView(interaction.user.id)
    await interaction.response.send_message(view.render(), view=view)


@bot.tree.command(name="blackjack", description=f"Play simplified blackjack with {CHARACTER_NAME}")
@app_commands.describe(bet=f"Wager amount; default 10, minimum {BLACKJACK_MIN_BET}")
async def blackjack_command(interaction: discord.Interaction, bet: int = 10) -> None:
    ok, message = normalize_bet(
        interaction.user.id,
        bet,
        min_bet=BLACKJACK_MIN_BET,
        max_bet=MAX_CASINO_BET,
    )
    if not ok:
        await interaction.response.send_message(message, ephemeral=True)
        return
    if not charge_bet(interaction.user.id, bet):
        await interaction.response.send_message("The wager could not be processed.", ephemeral=True)
        return

    view = BlackjackView(interaction.user.id, bet)
    await interaction.response.send_message(
        view.render(False, f"Wager accepted: {bet} {CURRENCY_NAME}. Hit or stand?"),
        view=view,
    )


@bot.tree.command(name="craps", description=f"Play simplified craps with {CHARACTER_NAME}")
@app_commands.describe(bet=f"Wager amount; default 10, minimum {CRAPS_MIN_BET}")
async def craps_command(interaction: discord.Interaction, bet: int = 10) -> None:
    ok, message = normalize_bet(
        interaction.user.id,
        bet,
        min_bet=CRAPS_MIN_BET,
        max_bet=MAX_CASINO_BET,
    )
    if not ok:
        await interaction.response.send_message(message, ephemeral=True)
        return
    if not charge_bet(interaction.user.id, bet):
        await interaction.response.send_message("The wager could not be processed.", ephemeral=True)
        return

    view = CrapsView(interaction.user.id, bet)
    await interaction.response.send_message(
        view.render(
            f"Wager accepted: {bet} {CURRENCY_NAME}. Opening roll: 7/11 wins; 2/3/12 loses."
        ),
        view=view,
    )


@bot.tree.command(name="dicebet", description="Bet on big, small, odd, or even using two dice")
@app_commands.describe(
    guess="Prediction",
    bet=f"Wager amount; default 10, minimum {DICEBET_MIN_BET}",
)
@app_commands.choices(
    guess=[
        app_commands.Choice(name="Big (8–12; 7 loses)", value="big"),
        app_commands.Choice(name="Small (2–6; 7 loses)", value="small"),
        app_commands.Choice(name="Odd", value="odd"),
        app_commands.Choice(name="Even", value="even"),
    ]
)
async def dicebet_command(
    interaction: discord.Interaction,
    guess: str,
    bet: int = 10,
) -> None:
    ok, message = normalize_bet(
        interaction.user.id,
        bet,
        min_bet=DICEBET_MIN_BET,
        max_bet=MAX_CASINO_BET,
    )
    if not ok:
        await interaction.response.send_message(message, ephemeral=True)
        return
    if not charge_bet(interaction.user.id, bet):
        await interaction.response.send_message("The wager could not be processed.", ephemeral=True)
        return

    await interaction.response.send_message(
        play_dicebet(interaction.user.id, guess, bet)
    )


@bot.tree.command(name="highlow", description="Guess whether the next card will be higher or lower")
@app_commands.describe(bet=f"Wager amount; default 10, minimum {HIGHLOW_MIN_BET}")
async def highlow_command(interaction: discord.Interaction, bet: int = 10) -> None:
    ok, message = normalize_bet(
        interaction.user.id,
        bet,
        min_bet=HIGHLOW_MIN_BET,
        max_bet=MAX_CASINO_BET,
    )
    if not ok:
        await interaction.response.send_message(message, ephemeral=True)
        return
    if not charge_bet(interaction.user.id, bet):
        await interaction.response.send_message("The wager could not be processed.", ephemeral=True)
        return

    view = HighLowView(interaction.user.id, bet)
    await interaction.response.send_message(
        view.render(f"Wager accepted: {bet} {CURRENCY_NAME}. Higher or lower?"),
        view=view,
    )


@bot.tree.command(name="fatecup", description="Draw a free random-event cup")
async def fatecup_command(interaction: discord.Interaction) -> None:
    ensure_player(interaction.user.id)
    await interaction.response.send_message(play_fatecup(interaction.user.id))


@bot.tree.command(name="duelwinner", description="Bet on the winner of a five-match exhibition")
@app_commands.describe(
    pick="Predicted winner",
    bet=f"Wager amount; minimum {DUEL_WINNER_MIN_BET}",
)
@app_commands.choices(
    pick=[
        app_commands.Choice(name=CHARACTER_NAME, value="character"),
        app_commands.Choice(name=RIVAL_NAME, value="rival"),
    ]
)
async def duelwinner_command(
    interaction: discord.Interaction,
    pick: str,
    bet: int = 30,
) -> None:
    ok, message = normalize_bet(
        interaction.user.id,
        bet,
        min_bet=DUEL_WINNER_MIN_BET,
        max_bet=MAX_DUEL_BET,
    )
    if not ok:
        await interaction.response.send_message(message, ephemeral=True)
        return
    if not charge_bet(interaction.user.id, bet):
        await interaction.response.send_message("The wager could not be processed.", ephemeral=True)
        return

    predicted = CHARACTER_NAME if pick == "character" else RIVAL_NAME
    view = DuelBetView(
        interaction.user.id,
        bet,
        mode="winner",
        predicted_winner=predicted,
    )
    await interaction.response.send_message(
        view.render_with_logs(
            "\n\nPress **Next Match** to reveal each result. Python decides outcomes; the LLM writes narration only."
        ),
        view=view,
    )


@bot.tree.command(name="duelscore", description="Bet on the exact score of a five-match exhibition")
@app_commands.describe(
    character_wins=f"Number of wins for {CHARACTER_NAME}",
    rival_wins=f"Number of wins for {RIVAL_NAME}",
    bet=f"Wager amount; minimum {DUEL_SCORE_MIN_BET}",
)
async def duelscore_command(
    interaction: discord.Interaction,
    character_wins: int,
    rival_wins: int,
    bet: int = 30,
) -> None:
    if character_wins < 0 or rival_wins < 0 or character_wins + rival_wins != 5:
        await interaction.response.send_message(
            "The two scores must add up to 5, such as 3:2, 4:1, or 5:0.",
            ephemeral=True,
        )
        return

    ok, message = normalize_bet(
        interaction.user.id,
        bet,
        min_bet=DUEL_SCORE_MIN_BET,
        max_bet=MAX_DUEL_BET,
    )
    if not ok:
        await interaction.response.send_message(message, ephemeral=True)
        return
    if not charge_bet(interaction.user.id, bet):
        await interaction.response.send_message("The wager could not be processed.", ephemeral=True)
        return

    view = DuelBetView(
        interaction.user.id,
        bet,
        mode="score",
        predicted_score=(character_wins, rival_wins),
    )
    await interaction.response.send_message(
        view.render_with_logs(
            "\n\nPress **Next Match** to reveal the exhibition. Exact-score predictions receive the larger payout."
        ),
        view=view,
    )


@bot.tree.command(name="spar", description=f"Spar with {CHARACTER_NAME}")
@app_commands.describe(weapon="Owned weapon name; defaults to Training Sword")
async def spar_command(
    interaction: discord.Interaction,
    weapon: Optional[str] = "Training Sword",
) -> None:
    canonical_weapon = normalize_weapon_name(weapon or "Training Sword")

    if canonical_weapon not in WEAPON_SHOP:
        await interaction.response.send_message(
            f"The armory does not contain **{canonical_weapon}**. Use `/shop` to view available weapons.",
            ephemeral=True,
        )
        return

    if ENABLE_ECONOMY and not can_user_use_weapon(interaction.user.id, canonical_weapon):
        if is_featured_only_weapon(canonical_weapon):
            await interaction.response.send_message(
                f"**{canonical_weapon}** is a restricted signature weapon.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"You do not own **{canonical_weapon}**. Owned weapons: "
            f"{', '.join(owned_weapons(interaction.user.id))}\n"
            "Use `/shop` and `/buy` to expand your inventory.",
            ephemeral=True,
        )
        return

    # The optional featured user may automatically claim the hidden demo item.
    if (
        ENABLE_ECONOMY
        and can_user_access_weapon(interaction.user.id, canonical_weapon)
        and not owns_weapon(interaction.user.id, canonical_weapon)
    ):
        grant_weapon_to_user(interaction.user.id, canonical_weapon)

    view = SparView(interaction.user.id, canonical_weapon)
    await interaction.response.send_message(view.render(), view=view)


@bot.tree.command(name="eat", description=f"Ask {CHARACTER_NAME} to choose a meal")
@app_commands.describe(request="Optional constraints, such as warm, light, or vegetarian")
async def eat_command(
    interaction: discord.Interaction,
    request: Optional[str] = None,
) -> None:
    await interaction.response.defer()

    user_request = request.strip() if request else "No additional constraints."
    food_pool = ", ".join(CHARACTER_FOOD_LIST)
    task_instruction = (
        "Choose one specific, plausible meal for the user. "
        f"Sample menu: {food_pool}. "
        "Stay within a low-fantasy or broadly premodern food setting. "
        "Do not recommend modern delivery services, branded chains, or obviously contemporary fast food. "
        "Answer in one to three sentences: name the meal first, then give one brief in-character reason. "
        "Do not use emoji."
    )

    reply = await call_llm(
        interaction=interaction,
        user_message=f"Choose today's meal. Constraints: {user_request}",
        task_instruction=task_instruction,
        max_tokens=500,
        temperature=0.82,
        use_identity_note=True,
    )
    await interaction.followup.send(f"> Constraints: {user_request}\n\n{reply}")


@bot.tree.command(name="talk", description=f"Talk to {CHARACTER_NAME}")
@app_commands.describe(message=f"Message for {CHARACTER_NAME}")
async def talk_command(interaction: discord.Interaction, message: str) -> None:
    await interaction.response.defer()

    task_instruction = (
        f"Respond naturally as {CHARACTER_NAME}. "
        "Unless the user requests detail, answer in one to three sentences. "
        "Output spoken dialogue only—no stage directions, internal monologue, or bracketed actions. "
        "Use the identity note to distinguish the featured user from ordinary users. "
        "Conversation history is background only; the current message always takes priority. "
        "Do not mention or quote the history, and do not inherit repeated food, drink, metaphor, or honorific patterns from it. "
        "Vary sentence openings and avoid repeatedly beginning with Friend, My liege, Ah, or similar fillers. "
        "Maintain boundaries with disrespectful ordinary users. "
        "Stay inside the low-fantasy worldview rather than giving encyclopedia-style modern explanations. "
        "Do not use emoji."
    )

    reply = await call_llm(
        interaction=interaction,
        user_message=message,
        task_instruction=task_instruction,
        max_tokens=500,
        temperature=0.75,
        use_identity_note=True,
        extra_context=format_talk_history_context(interaction),
    )

    remember_talk_message(interaction, "User", message)
    remember_talk_message(interaction, CHARACTER_NAME, reply)
    await interaction.followup.send(f"> {message}\n\n{reply}")


if __name__ == "__main__":
    init_game_db()
    if not DISCORD_TOKEN:
        raise RuntimeError("DISCORD_TOKEN is not configured. Check your .env file.")
    bot.run(DISCORD_TOKEN)
