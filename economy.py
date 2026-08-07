import sqlite3
from datetime import datetime
from typing import Optional

from config import (
    ACCESSORY_SHOP,
    ALL_ITEM_DATA,
    ARMOR_SHOP,
    CENTRAL_TZ,
    CURRENCY_NAME,
    DEFAULT_ARMOR,
    DEFAULT_ESTATE_NAME,
    DEFAULT_FURNITURE,
    DEFAULT_WEAPON,
    ENABLE_ECONOMY,
    FURNITURE_SHOP,
    GROCERY_SHOP,
    HOUSE_TIERS,
    MAGIC_SHOP,
    MINI_CHARACTER_FIGURINE,
    MAX_DISPLAYED_FURNITURE,
    BOT_MANAGER_USER_ID,
    BOT_DB_PATH,
    CHARACTER_BROKEN_SWORD,
    CHARACTER_EASTER_EGG_SEQUENCE,
    CHARACTER_NAME,
    CHARACTER_TRAINING_SWORD,
    SECRET_MANAGER_WEAPON,
    STARTING_COINS,
    TITLE_SHOP,
    WEAPON_SHOP,
    daily_weapon_name,
    is_character_keyword,
    normalize_accessory_name,
    normalize_armor_name,
    normalize_equip_category,
    normalize_furniture_action,
    normalize_furniture_name,
    normalize_grocery_name,
    normalize_house_name,
    normalize_magic_name,
    normalize_market_category,
    normalize_title_name,
    normalize_weapon_name,
)


def db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(BOT_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_game_db() -> None:
    """Initialize persistent game state and apply additive schema migrations."""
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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS armor_inventory (
                user_id INTEGER NOT NULL,
                armor TEXT NOT NULL,
                acquired_at TEXT NOT NULL,
                PRIMARY KEY (user_id, armor)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS accessory_inventory (
                user_id INTEGER NOT NULL,
                accessory TEXT NOT NULL,
                acquired_at TEXT NOT NULL,
                PRIMARY KEY (user_id, accessory)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS spell_inventory (
                user_id INTEGER NOT NULL,
                spell TEXT NOT NULL,
                learned_at TEXT NOT NULL,
                PRIMARY KEY (user_id, spell)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS player_loadouts (
                user_id INTEGER PRIMARY KEY,
                weapon TEXT NOT NULL,
                armor TEXT NOT NULL,
                accessory TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS player_profiles (
                user_id INTEGER PRIMARY KEY,
                nickname TEXT,
                profile_trait TEXT,
                active_title TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS estates (
                user_id INTEGER PRIMARY KEY,
                estate_name TEXT NOT NULL,
                house_tier INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS estate_furniture (
                user_id INTEGER NOT NULL,
                furniture TEXT NOT NULL,
                displayed INTEGER NOT NULL DEFAULT 0,
                acquired_at TEXT NOT NULL,
                PRIMARY KEY (user_id, furniture)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS owned_titles (
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                acquired_at TEXT NOT NULL,
                PRIMARY KEY (user_id, title)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS item_inventory (
                user_id INTEGER NOT NULL,
                item TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0,
                acquired_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, item)
            )
            """
        )

        # Existing tables do not receive new columns from CREATE TABLE IF NOT EXISTS,
        # so add profile_trait explicitly for backward compatibility.
        profile_columns = {
            str(row["name"])
            for row in conn.execute("PRAGMA table_info(player_profiles)").fetchall()
        }
        if "profile_trait" not in profile_columns:
            conn.execute(
                "ALTER TABLE player_profiles ADD COLUMN profile_trait TEXT"
            )

        conn.commit()

def now_iso() -> str:
    return datetime.now(CENTRAL_TZ).isoformat(timespec="seconds")


def is_bot_manager(user_id: int) -> bool:
    return BOT_MANAGER_USER_ID != 0 and user_id == BOT_MANAGER_USER_ID


# =========================
# Players and currency
# =========================


def ensure_player(user_id: int) -> None:
    """Ensure the player has a wallet, default gear, and a loadout row."""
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
            (user_id, DEFAULT_WEAPON, timestamp),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO armor_inventory (user_id, armor, acquired_at)
            VALUES (?, ?, ?)
            """,
            (user_id, DEFAULT_ARMOR, timestamp),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO player_loadouts
                (user_id, weapon, armor, accessory, updated_at)
            VALUES (?, ?, ?, NULL, ?)
            """,
            (user_id, DEFAULT_WEAPON, DEFAULT_ARMOR, timestamp),
        )
        conn.commit()

def ensure_estate(user_id: int) -> None:
    """Create the player profile, starter estate, and default furniture."""
    ensure_player(user_id)
    timestamp = now_iso()
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO player_profiles
                (user_id, nickname, active_title, created_at, updated_at)
            VALUES (?, NULL, NULL, ?, ?)
            """,
            (user_id, timestamp, timestamp),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO estates
                (user_id, estate_name, house_tier, created_at, updated_at)
            VALUES (?, ?, 1, ?, ?)
            """,
            (user_id, DEFAULT_ESTATE_NAME, timestamp, timestamp),
        )
        for furniture in DEFAULT_FURNITURE:
            conn.execute(
                """
                INSERT OR IGNORE INTO estate_furniture
                    (user_id, furniture, displayed, acquired_at)
                VALUES (?, ?, 1, ?)
                """,
                (user_id, furniture, timestamp),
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
    if amount <= 0:
        return get_balance(user_id)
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


def remove_coins_up_to(user_id: int, amount: int) -> int:
    """Deduct up to the available balance and return the amount removed."""
    if amount <= 0 or not ENABLE_ECONOMY:
        return 0
    actual = min(get_balance(user_id), amount)
    if actual > 0:
        spend_coins(user_id, actual)
    return actual


def format_balance(user_id: int) -> str:
    if not ENABLE_ECONOMY:
        return "金錢系統目前關閉。"
    return f"目前餘額：**{get_balance(user_id)} {CURRENCY_NAME}**。"


# =========================
# Weapons
# =========================


def weapon_data(weapon: str) -> Optional[dict]:
    weapon = normalize_weapon_name(weapon)
    return WEAPON_SHOP.get(weapon)


def is_hidden_weapon(weapon: str) -> bool:
    data = weapon_data(weapon)
    return bool(data and data.get("hidden", False))


def is_bot_manager_only_weapon(weapon: str) -> bool:
    data = weapon_data(weapon)
    return bool(data and data.get("bot_manager_only", False))


def can_user_access_weapon(user_id: int, weapon: str) -> bool:
    """Return whether the user is eligible to access the weapon."""
    data = weapon_data(weapon)
    if data is None:
        return False
    if data.get("bot_manager_only", False) and not is_bot_manager(user_id):
        return False
    return True


def can_user_use_weapon(user_id: int, weapon: str) -> bool:
    """Require ownership except for the bot manager's hidden weapon path."""
    weapon = normalize_weapon_name(weapon)
    if not can_user_access_weapon(user_id, weapon):
        return False
    if not ENABLE_ECONOMY:
        return True
    if owns_weapon(user_id, weapon):
        return True
    return is_bot_manager(user_id) and weapon == SECRET_MANAGER_WEAPON


def visible_shop_items() -> list[tuple[str, dict]]:
    """Return standard shop weapons, excluding hidden Easter eggs."""
    return [
        (weapon, data)
        for weapon, data in WEAPON_SHOP.items()
        if not data.get("hidden", False)
    ]


def daily_shop_weapon() -> tuple[str, dict]:
    name = daily_weapon_name()
    return name, WEAPON_SHOP[name]


def owns_weapon(user_id: int, weapon: str) -> bool:
    weapon = normalize_weapon_name(weapon)
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM inventory WHERE user_id = ? AND weapon = ?",
            (user_id, weapon),
        ).fetchone()
        return row is not None


def grant_weapon_to_user(user_id: int, weapon: str) -> None:
    weapon = normalize_weapon_name(weapon)
    ensure_player(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO inventory (user_id, weapon, acquired_at)
            VALUES (?, ?, ?)
            """,
            (user_id, weapon, now_iso()),
        )
        conn.commit()


def owned_weapons(user_id: int) -> list[str]:
    ensure_player(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT weapon FROM inventory WHERE user_id = ? ORDER BY acquired_at ASC, weapon ASC",
            (user_id,),
        ).fetchall()
        return [str(row["weapon"]) for row in rows]


def claim_character_easter_egg(user_id: int) -> tuple[bool, str]:
    """Grant character Easter-egg items in a fixed progression."""
    next_item = next(
        (item for item in CHARACTER_EASTER_EGG_SEQUENCE if not owns_weapon(user_id, item)),
        None,
    )

    if next_item is None:
        if is_bot_manager(user_id):
            return False, (
                "武器架、角落和櫃臺都已經被您翻過一遍了。"
                f"{CHARACTER_NAME}看著您懷裡的 **{MINI_CHARACTER_FIGURINE}**，終於無奈地笑了："
                "『我的主君，再找下去，您只能把真正的我帶走了。』"
            )
        return False, (
            "你已經拿走了訓練重劍、斷劍，連櫃臺上的小雕塑都沒有放過。"
            "店主把空抽屜推到你面前：『再找也只剩灰了。』"
        )

    grant_weapon_to_user(user_id, next_item)

    if next_item == CHARACTER_TRAINING_SWORD:
        if is_bot_manager(user_id):
            return True, (
                f"您從武器架後拖出一柄 **{CHARACTER_TRAINING_SWORD}**。"
                f"{CHARACTER_NAME}看見後只是笑了一聲——他確實有好幾把，大概不會為這一把追究您。"
            )
        return True, (
            f"你在武器架後摸到一柄 **{CHARACTER_TRAINING_SWORD}**。"
            "據說是他落在商店裡的；好在他有很多，暫時沒人來向你討回。"
        )

    if next_item == CHARACTER_BROKEN_SWORD:
        if is_bot_manager(user_id):
            return True, (
                f"您又從櫃臺底下找出一截 **{CHARACTER_BROKEN_SWORD}**。"
                "他看了看斷口，再看了看您，最後決定把『為什麼連這個也要』留到以後再問。"
            )
        return True, (
            f"你孜孜不倦地繼續翻找，竟然又得到一截 **{CHARACTER_BROKEN_SWORD}**。"
            "那是他早就不要的東西；倒是你對從他身上搜集物件的執著，開始令人敬佩了。"
        )

    if is_bot_manager(user_id):
        return True, (
            f"最後，您在小木盒裡發現一尊 **{MINI_CHARACTER_FIGURINE}**。"
            f"雕塑只有手掌高，抱著迷你佩劍，神情卻一本正經；真正的{CHARACTER_NAME}顯然不準備承認它很可愛。"
        )
    return True, (
        f"這次沒有劍。你從櫃臺角落捧出一尊 **{MINI_CHARACTER_FIGURINE}**："
        "只有手掌高，抱著迷你佩劍，表情嚴肅得像在努力維持騎士威嚴。"
    )


def buy_weapon_for_user(user_id: int, weapon: str) -> tuple[bool, str]:
    raw_weapon = weapon
    if is_character_keyword(raw_weapon):
        return claim_character_easter_egg(user_id)

    weapon = normalize_weapon_name(raw_weapon)
    data = weapon_data(weapon)

    if data is None:
        return False, f"店裡暫時沒有 **{weapon}**。可以用 `/market` 查看今天的貨架。"

    if data.get("easter_egg", False):
        return False, "這件東西不接受按名字購買。看來真正的線索比商品全名短得多。"

    if not can_user_access_weapon(user_id, weapon):
        if is_bot_manager_only_weapon(weapon):
            return False, f"**{weapon}** 是{CHARACTER_NAME}自己的佩劍。朋友，這不是誰都能碰的東西。"
        return False, f"店裡暫時沒有 **{weapon}**。可以用 `/market` 看看今天的貨架。"

    if owns_weapon(user_id, weapon):
        return False, f"**{weapon}** 已經在你的武器架上了，不必再花一枚銀幣。"

    if data.get("daily_only", False) and weapon != daily_weapon_name():
        return False, f"**{weapon}** 今天沒有出現在特別貨架上。每日特殊武器會按美國中部時間刷新。"

    price = int(data.get("price", 0))
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{weapon}** 需要 {price} {CURRENCY_NAME}，你目前有 {get_balance(user_id)} {CURRENCY_NAME}。"

    grant_weapon_to_user(user_id, weapon)

    if weapon == SECRET_MANAGER_WEAPON and is_bot_manager(user_id):
        return True, f"您悄悄拿走了 **{weapon}**。{CHARACTER_NAME}大概會裝作沒看見。"

    if data.get("daily_only", False):
        return True, f"今日特別貨架上的 **{weapon}** 歸你了。錯過今天，可未必還能在明日看見它。"

    return True, f"好，**{weapon}** 歸你了！"


# =========================
# Armor, magic, accessories, and loadouts
# =========================


def armor_data(armor: str) -> Optional[dict]:
    armor = normalize_armor_name(armor)
    return ARMOR_SHOP.get(armor)


def spell_data(spell: str) -> Optional[dict]:
    spell = normalize_magic_name(spell)
    return MAGIC_SHOP.get(spell)


def accessory_data(accessory: str) -> Optional[dict]:
    accessory = normalize_accessory_name(accessory)
    return ACCESSORY_SHOP.get(accessory)


def visible_armor_items() -> list[tuple[str, dict]]:
    return [
        (name, data)
        for name, data in ARMOR_SHOP.items()
        if not data.get("hidden", False)
    ]


def visible_magic_items() -> list[tuple[str, dict]]:
    return [
        (name, data)
        for name, data in MAGIC_SHOP.items()
        if not data.get("hidden", False)
    ]


def visible_accessory_items() -> list[tuple[str, dict]]:
    return [
        (name, data)
        for name, data in ACCESSORY_SHOP.items()
        if not data.get("hidden", False)
    ]


def owns_armor(user_id: int, armor: str) -> bool:
    armor = normalize_armor_name(armor)
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM armor_inventory WHERE user_id = ? AND armor = ?",
            (user_id, armor),
        ).fetchone()
    return row is not None


def grant_armor_to_user(user_id: int, armor: str) -> None:
    armor = normalize_armor_name(armor)
    ensure_player(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO armor_inventory (user_id, armor, acquired_at)
            VALUES (?, ?, ?)
            """,
            (user_id, armor, now_iso()),
        )
        conn.commit()


def owned_armors(user_id: int) -> list[str]:
    ensure_player(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT armor FROM armor_inventory WHERE user_id = ? ORDER BY acquired_at ASC, armor ASC",
            (user_id,),
        ).fetchall()
    return [str(row["armor"]) for row in rows]


def buy_armor_for_user(user_id: int, armor: str) -> tuple[bool, str]:
    armor = normalize_armor_name(armor)
    data = armor_data(armor)
    if data is None or data.get("hidden", False):
        return False, f"護甲商店裡沒有 **{armor}**。"
    if owns_armor(user_id, armor):
        return False, f"你已經擁有護甲 **{armor}**。"
    price = int(data.get("price", 0))
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{armor}** 需要 {price} {CURRENCY_NAME}。"
    grant_armor_to_user(user_id, armor)
    return True, f"你買下了護甲 **{armor}**。可以用 `/equip category:護甲` 裝備它。"


def knows_spell(user_id: int, spell: str) -> bool:
    spell = normalize_magic_name(spell)
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM spell_inventory WHERE user_id = ? AND spell = ?",
            (user_id, spell),
        ).fetchone()
    return row is not None


def learn_spell(user_id: int, spell: str) -> None:
    spell = normalize_magic_name(spell)
    ensure_player(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO spell_inventory (user_id, spell, learned_at)
            VALUES (?, ?, ?)
            """,
            (user_id, spell, now_iso()),
        )
        conn.commit()


def owned_spells(user_id: int) -> list[str]:
    ensure_player(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT spell FROM spell_inventory WHERE user_id = ? ORDER BY learned_at ASC, spell ASC",
            (user_id,),
        ).fetchall()
    return [str(row["spell"]) for row in rows]


def buy_spell_for_user(user_id: int, spell: str) -> tuple[bool, str]:
    spell = normalize_magic_name(spell)
    data = spell_data(spell)
    if data is None or data.get("hidden", False):
        return False, f"魔法卷軸商店裡沒有 **{spell}**。"
    if knows_spell(user_id, spell):
        return False, f"你已經學會 **{spell}**，不需要再研讀同一張卷軸。"
    price = int(data.get("price", 0))
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{spell}** 卷軸需要 {price} {CURRENCY_NAME}。"
    learn_spell(user_id, spell)
    return True, f"你研讀了 **{spell}** 卷軸，已永久學會這項魔法。"


def owns_accessory(user_id: int, accessory: str) -> bool:
    accessory = normalize_accessory_name(accessory)
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM accessory_inventory WHERE user_id = ? AND accessory = ?",
            (user_id, accessory),
        ).fetchone()
    return row is not None


def grant_accessory_to_user(user_id: int, accessory: str) -> None:
    accessory = normalize_accessory_name(accessory)
    ensure_player(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO accessory_inventory (user_id, accessory, acquired_at)
            VALUES (?, ?, ?)
            """,
            (user_id, accessory, now_iso()),
        )
        conn.commit()


def owned_accessories(user_id: int) -> list[str]:
    ensure_player(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT accessory FROM accessory_inventory WHERE user_id = ? ORDER BY acquired_at ASC, accessory ASC",
            (user_id,),
        ).fetchall()
    return [str(row["accessory"]) for row in rows]


def buy_accessory_for_user(user_id: int, accessory: str) -> tuple[bool, str]:
    accessory = normalize_accessory_name(accessory)
    data = accessory_data(accessory)
    if data is None or data.get("hidden", False):
        return False, f"掛件商店裡沒有 **{accessory}**。"
    if owns_accessory(user_id, accessory):
        return False, f"你已經擁有掛件 **{accessory}**。"
    price = int(data.get("price", 0))
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{accessory}** 需要 {price} {CURRENCY_NAME}。"
    grant_accessory_to_user(user_id, accessory)
    return True, f"你買下了掛件 **{accessory}**。可以用 `/equip category:掛件` 裝備它。"


def get_loadout(user_id: int) -> dict:
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT weapon, armor, accessory FROM player_loadouts WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return {
        "weapon": str(row["weapon"]) if row and row["weapon"] else DEFAULT_WEAPON,
        "armor": str(row["armor"]) if row and row["armor"] else DEFAULT_ARMOR,
        "accessory": str(row["accessory"]) if row and row["accessory"] else None,
    }


def equip_loadout_item(user_id: int, category: str, item: str) -> tuple[bool, str]:
    category = normalize_equip_category(category)
    ensure_player(user_id)
    timestamp = now_iso()

    if category == "武器":
        item = normalize_weapon_name(item)
        if not can_user_use_weapon(user_id, item):
            return False, f"你還不能使用武器 **{item}**。請先取得它。"
        if not owns_weapon(user_id, item):
            # Preserve the hidden acquisition path when the bot manager equips it directly.
            if is_bot_manager(user_id) and item == SECRET_MANAGER_WEAPON:
                grant_weapon_to_user(user_id, item)
            else:
                return False, f"你還沒有武器 **{item}**。"
        column = "weapon"
        value: Optional[str] = item
    elif category == "護甲":
        item = normalize_armor_name(item)
        if not owns_armor(user_id, item):
            return False, f"你還沒有護甲 **{item}**。"
        column = "armor"
        value = item
    elif category == "掛件":
        normalized_clear = item.strip().casefold()
        if normalized_clear in {"無", "无", "卸下", "none", "clear"}:
            column = "accessory"
            value = None
        else:
            item = normalize_accessory_name(item)
            if not owns_accessory(user_id, item):
                return False, f"你還沒有掛件 **{item}**。"
            column = "accessory"
            value = item
    else:
        return False, "裝備類別只能選擇武器、護甲或掛件。"

    with db_connect() as conn:
        conn.execute(
            f"UPDATE player_loadouts SET {column} = ?, updated_at = ? WHERE user_id = ?",
            (value, timestamp, user_id),
        )
        conn.commit()

    if category == "掛件" and value is None:
        return True, "你卸下了目前的掛件。"
    return True, f"已裝備 **{value}**。"


# =========================
# Profiles, titles, and estates
# =========================


def get_profile(user_id: int) -> dict:
    ensure_estate(user_id)
    with db_connect() as conn:
        row = conn.execute(
            """
            SELECT nickname, profile_trait, active_title
            FROM player_profiles
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
    return {
        "nickname": str(row["nickname"]) if row and row["nickname"] is not None else None,
        "profile_trait": (
            str(row["profile_trait"])
            if row and row["profile_trait"] is not None
            else None
        ),
        "active_title": str(row["active_title"]) if row and row["active_title"] is not None else None,
    }


def set_nickname(user_id: int, nickname: Optional[str]) -> None:
    ensure_estate(user_id)
    with db_connect() as conn:
        conn.execute(
            "UPDATE player_profiles SET nickname = ?, updated_at = ? WHERE user_id = ?",
            (nickname, now_iso(), user_id),
        )
        conn.commit()


def set_profile_trait(user_id: int, trait: Optional[str]) -> None:
    """Store a player-provided trait that may be included in /talk context."""
    ensure_estate(user_id)
    with db_connect() as conn:
        conn.execute(
            "UPDATE player_profiles SET profile_trait = ?, updated_at = ? WHERE user_id = ?",
            (trait, now_iso(), user_id),
        )
        conn.commit()


def set_estate_name(user_id: int, estate_name: str) -> None:
    ensure_estate(user_id)
    with db_connect() as conn:
        conn.execute(
            "UPDATE estates SET estate_name = ?, updated_at = ? WHERE user_id = ?",
            (estate_name, now_iso(), user_id),
        )
        conn.commit()


def get_estate(user_id: int) -> dict:
    ensure_estate(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT estate_name, house_tier FROM estates WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    house_name = house_name_for_tier(int(row["house_tier"]))
    return {
        "estate_name": str(row["estate_name"]),
        "house_tier": int(row["house_tier"]),
        "house_name": house_name,
        "house_description": str(HOUSE_TIERS[house_name].get("description", "")),
    }


def house_name_for_tier(tier: int) -> str:
    for name, data in HOUSE_TIERS.items():
        if int(data["tier"]) == tier:
            return name
    return "小木屋"


def owns_title(user_id: int, title: str) -> bool:
    title = normalize_title_name(title)
    ensure_estate(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM owned_titles WHERE user_id = ? AND title = ?",
            (user_id, title),
        ).fetchone()
        return row is not None


def grant_title_to_user(user_id: int, title: str) -> None:
    title = normalize_title_name(title)
    ensure_estate(user_id)
    with db_connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO owned_titles (user_id, title, acquired_at) VALUES (?, ?, ?)",
            (user_id, title, now_iso()),
        )
        conn.commit()


def owned_titles(user_id: int) -> list[str]:
    ensure_estate(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT title FROM owned_titles WHERE user_id = ? ORDER BY acquired_at ASC, title ASC",
            (user_id,),
        ).fetchall()
    return [str(row["title"]) for row in rows]


def set_active_title(user_id: int, title: Optional[str]) -> tuple[bool, str]:
    ensure_estate(user_id)
    if title is not None:
        title = normalize_title_name(title)
        if not owns_title(user_id, title):
            return False, f"你還沒有頭銜 **{title}**。可以先去稱號商店購買。"
    with db_connect() as conn:
        conn.execute(
            "UPDATE player_profiles SET active_title = ?, updated_at = ? WHERE user_id = ?",
            (title, now_iso(), user_id),
        )
        conn.commit()
    return True, "頭銜已更新。"


def buy_title_for_user(user_id: int, title: str) -> tuple[bool, str]:
    title = normalize_title_name(title)
    data = TITLE_SHOP.get(title)

    if data is None:
        return False, f"稱號商店裡沒有 **{title}**。"

    # Manager-only titles remain hidden from regular players.
    if data.get("bot_manager_only", False) and not is_bot_manager(user_id):
        # Do not disclose that the secret title exists.
        return False, f"稱號商店裡沒有 **{title}**。"

    if owns_title(user_id, title):
        return False, f"頭銜 **{title}** 已經屬於你了。"

    price = int(data.get("price", 0))
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{title}** 需要 {price} {CURRENCY_NAME}。"

    grant_title_to_user(user_id, title)

    if data.get("bot_manager_only", False) and is_bot_manager(user_id):
        return True, (
            f"您獲得了頭銜 **{title}**。\n"
            f"{CHARACTER_NAME}露出心照不宣的溫和笑容，似乎覺得它本來就不需要任何人的批准。"
        )

    return True, (
        f"你獲得了頭銜 **{title}**。"
        "可以在 `/estate` 的「編輯個人信息」中裝備它。"
    )


def owns_furniture(user_id: int, furniture: str) -> bool:
    furniture = normalize_furniture_name(furniture)
    ensure_estate(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM estate_furniture WHERE user_id = ? AND furniture = ?",
            (user_id, furniture),
        ).fetchone()
        return row is not None


def grant_furniture_to_user(user_id: int, furniture: str, *, displayed: bool = False) -> None:
    furniture = normalize_furniture_name(furniture)
    ensure_estate(user_id)
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO estate_furniture
                (user_id, furniture, displayed, acquired_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, furniture, 1 if displayed else 0, now_iso()),
        )
        conn.commit()


def displayed_furniture(user_id: int) -> list[str]:
    ensure_estate(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            """
            SELECT furniture FROM estate_furniture
            WHERE user_id = ? AND displayed = 1
            ORDER BY acquired_at ASC, furniture ASC
            """,
            (user_id,),
        ).fetchall()
    return [str(row["furniture"]) for row in rows]


def stored_furniture(user_id: int) -> list[str]:
    ensure_estate(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            """
            SELECT furniture FROM estate_furniture
            WHERE user_id = ? AND displayed = 0
            ORDER BY acquired_at ASC, furniture ASC
            """,
            (user_id,),
        ).fetchall()
    return [str(row["furniture"]) for row in rows]


def arrange_furniture(user_id: int, action: str, furniture: str) -> tuple[bool, str]:
    action = normalize_furniture_action(action)
    furniture = normalize_furniture_name(furniture)
    ensure_estate(user_id)

    if not owns_furniture(user_id, furniture):
        return False, f"你的莊園裡沒有 **{furniture}**，箱子和房間都找不到它。"

    currently_displayed = furniture in displayed_furniture(user_id)

    if action == "展示":
        if currently_displayed:
            return False, f"**{furniture}** 已經陳列在房間裡了。"
        if len(displayed_furniture(user_id)) >= MAX_DISPLAYED_FURNITURE:
            return False, f"房間一次最多陳列 {MAX_DISPLAYED_FURNITURE} 件家具。請先收納一件。"
        new_value = 1
        message = f"你把 **{furniture}** 從箱子裡取出，陳列在莊園中。"
    elif action == "收納":
        if not currently_displayed:
            return False, f"**{furniture}** 已經收在箱子裡了。"
        new_value = 0
        message = f"你把 **{furniture}** 收進了箱子。"
    else:
        return False, "動作只能選擇「展示」或「收納」。"

    with db_connect() as conn:
        conn.execute(
            "UPDATE estate_furniture SET displayed = ? WHERE user_id = ? AND furniture = ?",
            (new_value, user_id, furniture),
        )
        conn.commit()
    return True, message


def buy_estate_item_for_user(user_id: int, item: str) -> tuple[bool, str]:
    ensure_estate(user_id)
    house = normalize_house_name(item)

    if house in HOUSE_TIERS:
        target = HOUSE_TIERS[house]
        current = get_estate(user_id)
        current_tier = int(current["house_tier"])
        target_tier = int(target["tier"])

        if target_tier <= current_tier:
            return False, f"你的房屋已經是 **{current['house_name']}**，不需要再購買 **{house}**。"
        if target_tier != current_tier + 1:
            next_name = house_name_for_tier(current_tier + 1)
            return False, f"房屋需要逐級升級。你下一步應該購買 **{next_name}**。"

        price = int(target["price"])
        if not spend_coins(user_id, price):
            return False, f"銀幣不夠。升級為 **{house}** 需要 {price} {CURRENCY_NAME}。"

        with db_connect() as conn:
            conn.execute(
                "UPDATE estates SET house_tier = ?, updated_at = ? WHERE user_id = ?",
                (target_tier, now_iso(), user_id),
            )
            conn.commit()
        return True, f"房屋升級完成。你的莊園現在是一座 **{house}**。"

    furniture = normalize_furniture_name(item)
    data = FURNITURE_SHOP.get(furniture)
    if data is None:
        return False, f"莊園商店裡沒有 **{item.strip()}**。"
    if owns_furniture(user_id, furniture):
        return False, f"你已經擁有家具 **{furniture}**。"

    price = int(data["price"])
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{furniture}** 需要 {price} {CURRENCY_NAME}。"

    grant_furniture_to_user(user_id, furniture, displayed=False)
    return True, f"你買下了 **{furniture}**。它已被送進莊園的箱子，可以用 `/furniture` 展示。"


def item_data(item: str) -> Optional[dict]:
    item = normalize_grocery_name(item)
    return ALL_ITEM_DATA.get(item)


def grant_item_to_user(user_id: int, item: str, quantity: int = 1) -> None:
    item = normalize_grocery_name(item)
    if quantity <= 0:
        return
    ensure_player(user_id)
    timestamp = now_iso()
    with db_connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO item_inventory
                (user_id, item, quantity, acquired_at, updated_at)
            VALUES (?, ?, 0, ?, ?)
            """,
            (user_id, item, timestamp, timestamp),
        )
        conn.execute(
            """
            UPDATE item_inventory
            SET quantity = quantity + ?, updated_at = ?
            WHERE user_id = ? AND item = ?
            """,
            (quantity, timestamp, user_id, item),
        )
        conn.commit()


def item_quantity(user_id: int, item: str) -> int:
    item = normalize_grocery_name(item)
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT quantity FROM item_inventory WHERE user_id = ? AND item = ?",
            (user_id, item),
        ).fetchone()
    return int(row["quantity"]) if row else 0


def consume_item_from_user(user_id: int, item: str, quantity: int = 1) -> bool:
    item = normalize_grocery_name(item)
    if quantity <= 0:
        return True
    ensure_player(user_id)
    with db_connect() as conn:
        row = conn.execute(
            "SELECT quantity FROM item_inventory WHERE user_id = ? AND item = ?",
            (user_id, item),
        ).fetchone()
        current = int(row["quantity"]) if row else 0
        if current < quantity:
            return False
        conn.execute(
            """
            UPDATE item_inventory
            SET quantity = quantity - ?, updated_at = ?
            WHERE user_id = ? AND item = ?
            """,
            (quantity, now_iso(), user_id, item),
        )
        conn.commit()
    return True


def owned_items(user_id: int) -> list[tuple[str, int]]:
    ensure_player(user_id)
    with db_connect() as conn:
        rows = conn.execute(
            """
            SELECT item, quantity FROM item_inventory
            WHERE user_id = ? AND quantity > 0
            ORDER BY acquired_at ASC, item ASC
            """,
            (user_id,),
        ).fetchall()
    return [(str(row["item"]), int(row["quantity"])) for row in rows]


def owned_combat_items(user_id: int) -> list[tuple[str, int, dict]]:
    result: list[tuple[str, int, dict]] = []
    for item, quantity in owned_items(user_id):
        data = item_data(item)
        if data and data.get("kind") == "consumable" and data.get("effect"):
            result.append((item, quantity, data))
    return result


def buy_grocery_for_user(user_id: int, item: str) -> tuple[bool, str]:
    item = normalize_grocery_name(item)
    data = GROCERY_SHOP.get(item)
    if data is None or data.get("hidden", False):
        return False, f"雜貨店裡沒有 **{item}**。"
    price = int(data["price"])
    if not spend_coins(user_id, price):
        return False, f"銀幣不夠。**{item}** 需要 {price} {CURRENCY_NAME}。"
    grant_item_to_user(user_id, item, 1)
    if data.get("kind") == "consumable":
        return True, f"你買下了 **{item}**。它已放進物品袋，可在切磋中使用。"
    return True, f"你買下了禮物 **{item}**。可以使用 `/gift item:{item}` 送給{CHARACTER_NAME}。"


def estate_snapshot(user_id: int, discord_display_name: str) -> dict:
    ensure_estate(user_id)
    profile = get_profile(user_id)
    estate = get_estate(user_id)
    return {
        "nickname": profile["nickname"] or discord_display_name,
        "custom_nickname": profile["nickname"],
        "profile_trait": profile["profile_trait"],
        "active_title": profile["active_title"],
        "estate_name": estate["estate_name"],
        "house_tier": estate["house_tier"],
        "house_name": estate["house_name"],
        "house_description": estate["house_description"],
        "displayed_furniture": displayed_furniture(user_id),
        "stored_furniture": stored_furniture(user_id),
        "owned_titles": owned_titles(user_id),
    }


def buy_market_item(user_id: int, category: str, item: str) -> tuple[bool, str]:
    """Dispatch /buy requests to the selected shop category."""
    category = normalize_market_category(category)
    if is_character_keyword(item):
        return claim_character_easter_egg(user_id)
    if category == "武器":
        return buy_weapon_for_user(user_id, item)
    if category == "護甲":
        return buy_armor_for_user(user_id, item)
    if category == "魔法":
        return buy_spell_for_user(user_id, item)
    if category == "掛件":
        return buy_accessory_for_user(user_id, item)
    if category == "稱號":
        return buy_title_for_user(user_id, item)
    if category == "雜貨":
        return buy_grocery_for_user(user_id, item)
    if category == "莊園":
        return buy_estate_item_for_user(user_id, item)
    return False, "未知的商店類別。請選擇稱號、雜貨、莊園、武器、護甲、魔法或掛件。"


# =========================
# Shared betting helpers
# =========================


def normalize_bet(user_id: int, bet: int, *, min_bet: int = 1, max_bet: int = 500) -> tuple[bool, str]:
    if not ENABLE_ECONOMY:
        return True, ""
    if bet < min_bet:
        return False, f"這局最少要押 {min_bet} {CURRENCY_NAME}。少於這個數，骰盅都還沒被叫醒呢。"
    if bet > max_bet:
        return False, f"單次下注上限是 {max_bet} {CURRENCY_NAME}。先別把整座城堡都押上去。"
    balance = get_balance(user_id)
    if balance < bet:
        return False, f"銀幣不夠。你目前有 {balance} {CURRENCY_NAME}。"
    return True, ""


def charge_bet(user_id: int, bet: int) -> bool:
    if not ENABLE_ECONOMY:
        return True
    return spend_coins(user_id, bet)


def payout(user_id: int, amount: int) -> int:
    if not ENABLE_ECONOMY:
        return 0
    return add_coins(user_id, amount)
