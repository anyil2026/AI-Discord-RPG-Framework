import sqlite3
from datetime import datetime
from typing import Optional

from config import (
    BOT_DB_PATH,
    BOT_TIMEZONE,
    CURRENCY_NAME,
    ENABLE_ECONOMY,
    FEATURED_USER_ID,
    SECRET_FEATURED_WEAPON,
    STARTING_COINS,
    WEAPON_SHOP,
    normalize_weapon_name,
)


def db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(BOT_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_game_db() -> None:
    """Create persistent wallet and inventory tables when they do not exist."""
    with db_connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wallets (
                user_id INTEGER PRIMARY KEY,
                balance INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory (
                user_id INTEGER NOT NULL,
                weapon TEXT NOT NULL,
                acquired_at TEXT NOT NULL,
                PRIMARY KEY (user_id, weapon)
            )
            """
        )
        conn.commit()


def now_iso() -> str:
    return datetime.now(BOT_TIMEZONE).isoformat(timespec="seconds")


def is_featured_user(user_id: int) -> bool:
    return FEATURED_USER_ID != 0 and user_id == FEATURED_USER_ID


def weapon_data(weapon: str) -> Optional[dict]:
    return WEAPON_SHOP.get(normalize_weapon_name(weapon))


def is_hidden_weapon(weapon: str) -> bool:
    data = weapon_data(weapon)
    return bool(data and data.get("hidden", False))


def is_featured_only_weapon(weapon: str) -> bool:
    data = weapon_data(weapon)
    return bool(data and data.get("featured_only", False))


def can_user_access_weapon(user_id: int, weapon: str) -> bool:
    """Check whether a user may view, purchase, or equip a weapon."""
    data = weapon_data(weapon)
    if data is None:
        return False
    if data.get("featured_only", False) and not is_featured_user(user_id):
        return False
    return True


def can_user_use_weapon(user_id: int, weapon: str) -> bool:
    """Check ownership and optional role-gated access for `/spar`."""
    canonical_weapon = normalize_weapon_name(weapon)
    if not can_user_access_weapon(user_id, canonical_weapon):
        return False
    if not ENABLE_ECONOMY:
        return True
    if owns_weapon(user_id, canonical_weapon):
        return True
    return is_featured_user(user_id) and canonical_weapon == SECRET_FEATURED_WEAPON


def visible_shop_items() -> list[tuple[str, dict]]:
    return [
        (weapon, data)
        for weapon, data in WEAPON_SHOP.items()
        if not data.get("hidden", False)
    ]


def ensure_player(user_id: int) -> None:
    """Create a wallet and grant the default training weapon."""
    timestamp = now_iso()
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO wallets (user_id, balance, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, STARTING_COINS, timestamp, timestamp),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO inventory (user_id, weapon, acquired_at)
            VALUES (?, ?, ?)
            """,
            (user_id, "Training Sword", timestamp),
        )
        conn.commit()


def get_balance(user_id: int) -> int:
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return int(row["balance"]) if row else 0


def add_coins(user_id: int, amount: int) -> int:
    ensure_player(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            UPDATE wallets
            SET balance = balance + ?, updated_at = ?
            WHERE user_id = ?
            """,
            (amount, now_iso(), user_id),
        )
        conn.commit()
    return get_balance(user_id)


def spend_coins(user_id: int, amount: int) -> bool:
    if amount <= 0:
        return True

    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT balance FROM wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        balance = int(row["balance"]) if row else 0
        if balance < amount:
            return False

        conn.execute(
            """
            UPDATE wallets
            SET balance = balance - ?, updated_at = ?
            WHERE user_id = ?
            """,
            (amount, now_iso(), user_id),
        )
        conn.commit()
    return True


def owns_weapon(user_id: int, weapon: str) -> bool:
    canonical_weapon = normalize_weapon_name(weapon)
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM inventory WHERE user_id = ? AND weapon = ?",
            (user_id, canonical_weapon),
        ).fetchone()
        return row is not None


def grant_weapon_to_user(user_id: int, weapon: str) -> None:
    canonical_weapon = normalize_weapon_name(weapon)
    ensure_player(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO inventory (user_id, weapon, acquired_at)
            VALUES (?, ?, ?)
            """,
            (user_id, canonical_weapon, now_iso()),
        )
        conn.commit()


def buy_weapon_for_user(user_id: int, weapon: str) -> tuple[bool, str]:
    canonical_weapon = normalize_weapon_name(weapon)
    data = weapon_data(canonical_weapon)

    if data is None:
        return False, f"The shop does not carry **{canonical_weapon}**. Use `/shop` to view available weapons."

    if not can_user_access_weapon(user_id, canonical_weapon):
        if is_featured_only_weapon(canonical_weapon):
            return False, f"**{canonical_weapon}** is a restricted signature weapon."
        return False, f"The shop does not carry **{canonical_weapon}**. Use `/shop` to view available weapons."

    if owns_weapon(user_id, canonical_weapon):
        return False, f"**{canonical_weapon}** is already in your inventory."

    price = int(data.get("price", 0))
    if not spend_coins(user_id, price):
        return (
            False,
            f"Insufficient funds. **{canonical_weapon}** costs {price} {CURRENCY_NAME}; "
            f"you currently have {get_balance(user_id)}.",
        )

    grant_weapon_to_user(user_id, canonical_weapon)

    if canonical_weapon == SECRET_FEATURED_WEAPON and is_featured_user(user_id):
        return True, f"The hidden weapon **{canonical_weapon}** has been added to your inventory."

    return True, f"Purchased **{canonical_weapon}**."


def owned_weapons(user_id: int) -> list[str]:
    ensure_player(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT weapon FROM inventory WHERE user_id = ? ORDER BY acquired_at ASC, weapon ASC",
            (user_id,),
        ).fetchall()
        return [str(row["weapon"]) for row in rows]


def normalize_bet(
    user_id: int,
    bet: int,
    *,
    min_bet: int = 1,
    max_bet: int = 500,
) -> tuple[bool, str]:
    if not ENABLE_ECONOMY:
        return True, ""
    if bet < min_bet:
        return False, f"The minimum wager is {min_bet} {CURRENCY_NAME}."
    if bet > max_bet:
        return False, f"The maximum wager is {max_bet} {CURRENCY_NAME}."

    balance = get_balance(user_id)
    if balance < bet:
        return False, f"Insufficient funds. Current balance: {balance} {CURRENCY_NAME}."
    return True, ""


def charge_bet(user_id: int, bet: int) -> bool:
    if not ENABLE_ECONOMY:
        return True
    return spend_coins(user_id, bet)


def payout(user_id: int, amount: int) -> int:
    if not ENABLE_ECONOMY:
        return 0
    return add_coins(user_id, amount)


def format_balance(user_id: int) -> str:
    if not ENABLE_ECONOMY:
        return "The economy system is disabled."
    return f"Current balance: **{get_balance(user_id)} {CURRENCY_NAME}**."
