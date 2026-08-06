import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")


def parse_env_int(name: str, default: int = 0) -> int:
    """Read an integer environment variable without crashing on invalid input."""
    raw = os.getenv(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError:
        print(f"Warning: {name} must be an integer, got {raw!r}. Using {default}.")
        return default


def parse_env_bool(name: str, default: bool = True) -> bool:
    """Read a Boolean environment variable using common true/false spellings."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def load_timezone() -> ZoneInfo:
    timezone_name = os.getenv("BOT_TIMEZONE", "America/Chicago")
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        print(f"Warning: unknown BOT_TIMEZONE {timezone_name!r}; using UTC.")
        return ZoneInfo("UTC")


BOT_TIMEZONE = load_timezone()

# Optional identity-based personalization. Leave at 0 to disable it.
FEATURED_USER_ID = parse_env_int("FEATURED_USER_ID", 0)

# Persistent game data.
BOT_DB_PATH = os.getenv("BOT_DB_PATH", "discord_rpg_bot.db")
STARTING_COINS = parse_env_int("STARTING_COINS", 100)
ENABLE_ECONOMY = parse_env_bool("ENABLE_ECONOMY", True)

# Public sample characters. These can be overridden without editing source files.
CHARACTER_NAME = os.getenv("CHARACTER_NAME", "Aldric")
RIVAL_NAME = os.getenv("RIVAL_NAME", "Seren")
CURRENCY_NAME = os.getenv("CURRENCY_NAME", "coins")

# Game limits and payouts.
BLACKJACK_MIN_BET = 1
BLACKJACK_EXACT_21_MULTIPLIER = 4
CRAPS_MIN_BET = 1
DICEBET_MIN_BET = 1
HIGHLOW_MIN_BET = 1
HIGHLOW_MAX_STREAK = 5
HIGHLOW_MULTIPLIERS = {1: 2, 2: 3, 3: 5, 4: 8, 5: 12}
DUEL_WINNER_MIN_BET = 5
DUEL_SCORE_MIN_BET = 5
MAX_CASINO_BET = 500
MAX_DUEL_BET = 1000

# Character combat profile. Internal rates are used by Python game logic.
CHARACTER_WEAPON = "Dawnblade"
CHARACTER_HIT_RATE = 0.80
PLAYER_DODGE_RATE = 0.20

# Hidden role-gated item used to demonstrate permission checks.
SECRET_FEATURED_WEAPON = "Dawnblade"

# Weapon definitions use canonical English names for public readability.
WEAPON_SHOP = {
    "Training Sword": {
        "price": 0,
        "hit_rate": 0.55,
        "enemy_dodge": 0.45,
        "description": "A dependable practice weapon with forgiving handling.",
    },
    "Short Sword": {
        "price": 40,
        "hit_rate": 0.68,
        "enemy_dodge": 0.42,
        "description": "Fast and light, making openings easier to exploit.",
    },
    "Longsword": {
        "price": 90,
        "hit_rate": 0.62,
        "enemy_dodge": 0.35,
        "description": "A balanced weapon with reliable reach and control.",
    },
    "Battle Axe": {
        "price": 150,
        "hit_rate": 0.52,
        "enemy_dodge": 0.25,
        "description": "Slower to swing, but difficult to ignore once committed.",
    },
    "Rapier": {
        "price": 220,
        "hit_rate": 0.75,
        "enemy_dodge": 0.36,
        "description": "Precise thrusts reward speed and timing.",
    },
    "Runed Spear": {
        "price": 360,
        "hit_rate": 0.70,
        "enemy_dodge": 0.22,
        "description": "Strong reach forces the opponent to respect every approach.",
    },
    "Silver Greatsword": {
        "price": 520,
        "hit_rate": 0.64,
        "enemy_dodge": 0.18,
        "description": "Heavy and risky, but exceptionally difficult to contest.",
    },
    "Dawnblade": {
        "price": 0,
        "hit_rate": 0.92,
        "enemy_dodge": 0.05,
        "hidden": True,
        "featured_only": True,
        "description": "A hidden signature weapon reserved for the configured featured user.",
    },
}

# Input aliases demonstrate multilingual normalization while preserving one
# canonical database representation.
WEAPON_ALIASES = {
    # English variants
    "training sword": "Training Sword",
    "wooden sword": "Training Sword",
    "short sword": "Short Sword",
    "long sword": "Longsword",
    "longsword": "Longsword",
    "battle axe": "Battle Axe",
    "rapier": "Rapier",
    "runed spear": "Runed Spear",
    "silver greatsword": "Silver Greatsword",
    "dawnblade": "Dawnblade",
    # Simplified Chinese
    "木剑": "Training Sword",
    "短剑": "Short Sword",
    "长剑": "Longsword",
    "战斧": "Battle Axe",
    "细剑": "Rapier",
    "符文长枪": "Runed Spear",
    "银刃大剑": "Silver Greatsword",
    # Traditional Chinese
    "木劍": "Training Sword",
    "短劍": "Short Sword",
    "長劍": "Longsword",
    "戰斧": "Battle Axe",
    "細劍": "Rapier",
    "符文長槍": "Runed Spear",
    "銀刃大劍": "Silver Greatsword",
}


def normalize_weapon_name(weapon: str) -> str:
    """Normalize user-entered weapon names to a canonical public name."""
    cleaned = " ".join((weapon or "").split())
    if not cleaned:
        return cleaned
    return WEAPON_ALIASES.get(cleaned.casefold(), WEAPON_ALIASES.get(cleaned, cleaned))
