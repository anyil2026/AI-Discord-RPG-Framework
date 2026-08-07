import hashlib
import os
import unicodedata
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

CENTRAL_TZ = ZoneInfo(os.getenv("BOT_TIMEZONE", "America/Chicago"))


def parse_env_int(name: str, default: int = 0) -> int:
    """Read an integer environment variable without failing on usernames or blanks."""
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    raw = raw.strip()
    try:
        return int(raw)
    except ValueError:
        print(f"Warning: {name} must be a numeric Discord ID, got {raw!r}. Using {default}.")
        return default


# Use the numeric Discord user ID, not a username. A value of 0 disables manager-only behavior.
BOT_MANAGER_USER_ID = parse_env_int("BOT_MANAGER_USER_ID", 0)

# =========================
# Mini-game and economy settings
# =========================

BOT_DB_PATH = os.getenv("BOT_DB_PATH", "discord_character_bot.db")
STARTING_COINS = parse_env_int("STARTING_COINS", 100)
ENABLE_ECONOMY = os.getenv("ENABLE_ECONOMY", "1").strip().lower() not in {"0", "false", "no", "off"}

# Public defaults are pseudonyms. Runtime prompts and Chinese UI text use these values.
CHARACTER_NAME = os.getenv("CHARACTER_NAME", "Aldric").strip() or "Aldric"
COMBAT_NAME = os.getenv("COMBAT_NAME", "Seren").strip() or "Seren"
CURRENCY_NAME = os.getenv("CURRENCY_NAME", "銀幣").strip() or "銀幣"

CHARACTER_TRAINING_SWORD = f"{CHARACTER_NAME}的訓練重劍"
CHARACTER_BROKEN_SWORD = f"{CHARACTER_NAME}的斷劍"
MINI_CHARACTER_FIGURINE = f"嬌小{CHARACTER_NAME}"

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

# =========================
# Estate and player-profile settings
# =========================

NICKNAME_MAX_LENGTH = 20
ESTATE_NAME_MAX_LENGTH = 30
MAX_DISPLAYED_FURNITURE = 8
DEFAULT_ESTATE_NAME = "未命名小木屋"
DEFAULT_FURNITURE = ["簡陋木床", "木桌", "木椅"]

HOUSE_TIERS = {
    "小木屋": {
        "tier": 1,
        "price": 0,
        "description": "所有人的起點。地方不大，但屋頂至少不漏雨。",
    },
    "林間木屋": {
        "tier": 2,
        "price": 1500,
        "description": "更寬敞的木屋，帶有獨立起居空間。",
    },
    "石砌住宅": {
        "tier": 3,
        "price": 4000,
        "description": "牆體結實、冬日保暖，也終於有了正式待客的門廳。",
    },
    "小型宅邸": {
        "tier": 4,
        "price": 10000,
        "description": "足以舉辦小型宴席的體面宅邸。",
    },
    "騎士莊園": {
        "tier": 5,
        "price": 25000,
        "description": "帶庭院與演武空間的完整莊園。",
    },
}

FURNITURE_SHOP = {
    "木製書架": {"price": 180, "description": "能放下一小排常讀的書。"},
    "羊毛地毯": {"price": 220, "description": "讓木地板不再那麼冰冷。"},
    "銀製燭臺": {"price": 260, "description": "不算奢華，但在夜裡很好看。"},
    "雕花衣櫃": {"price": 350, "description": "足以收好斗篷、禮服與換季衣物。"},
    "茶桌": {"price": 400, "description": "適合待客，也適合一個人慢慢喝茶。"},
    "壁爐": {"price": 600, "description": "冬夜最可靠的一件家具。"},
    "天鵝絨長椅": {"price": 700, "description": "足夠體面，也足夠舒服。"},
    "四柱床": {"price": 950, "description": "厚重帷幔能擋住夜裡的冷風。"},
    "古董書櫃": {"price": 1200, "description": "木紋深沉，像是見過很多故事。"},
    "月紋屏風": {"price": 1800, "description": "屏面繪著淡銀色月紋，安靜而醒目。"},
    "小型鋼琴": {"price": 2500, "description": "昂貴、占地方，而且很難讓人不去碰它。"},
}

SECRET_MANAGER_TITLE = "朔月公主"
TITLE_SHOP = {
    "星之騎士": {
        "price": 500,
        "description": "新興的騎士，尚未建立功勳，卻已決意追隨群星。",
    },
    "隕星獵手": {
        "price": 800,
        "description": "給真正有覺悟追逐墜星、直面毀滅的人。",
    },
    "逐月之刃": {
        "price": 1100,
        "description": "刀鋒追隨月影，直到黑夜的盡頭。",
    },
    "星河渡客": {
        "price": 1400,
        "description": "穿越漫長星河，卻從不詢問歸途。",
    },
    "黑夜行者": {
        "price": 1800,
        "description": "不需要燈火指路，也不畏懼長夜凝視。",
    },
    "星骸拾荒者": {
        "price": 2300,
        "description": "在破碎星辰的遺骸間，尋找仍有價值之物。",
    },
    "星海放逐者": {
        "price": 2900,
        "description": "被故土與群星共同遺棄，仍拒絕低頭。",
    },
    "永夜觀星者": {
        "price": 3600,
        "description": "在永不破曉的長夜裡，記錄每一顆星的隕落。",
    },
    "星蝕審判者": {
        "price": 4400,
        "description": "當星光熄滅，審判者將宣告最後的裁決。",
    },
    "天幕撕裂者": {
        "price": 5500,
        "description": "連天空也無法阻擋其鋒芒與野心。",
    },
    SECRET_MANAGER_TITLE: {
        "price": 0,
        "hidden": True,
        "bot_manager_only": True,
        "description": "這不是可以購買的榮譽，而是一份早已存在的誓約。",
    },
}

GROCERY_SHOP = {
    # Gifts that can be given to the companion
    "蜂蜜蛋糕": {
        "price": 80,
        "kind": "gift",
        "description": "一份體面的甜味禮物。",
    },
    "銀製酒杯": {
        "price": 160,
        "kind": "gift",
        "description": "不張揚，但很適合放進禮盒。",
    },
    "披風別針": {
        "price": 220,
        "kind": "gift",
        "description": "小巧、實用，也不會顯得太親密。",
    },
    "騎士詩集": {
        "price": 300,
        "kind": "gift",
        "description": "適合送給真的會把書讀完的人。",
    },

    # Combat consumables; using one consumes the player action for that round
    "繃帶": {
        "price": 120,
        "kind": "consumable",
        "effect": {"heal_hp": 1},
        "description": "戰鬥中恢復 1 HP。",
    },
    "治療藥劑": {
        "price": 300,
        "kind": "consumable",
        "effect": {"heal_hp": 2},
        "description": "戰鬥中恢復 2 HP。",
    },
    "魔力藥劑": {
        "price": 260,
        "kind": "consumable",
        "effect": {"restore_mp": 2},
        "description": "戰鬥中恢復 2 MP。",
    },
    "生命秘藥": {
        "price": 480,
        "kind": "consumable",
        "effect": {"max_hp_bonus": 1, "heal_hp": 1},
        "description": "本場切磋最大 HP +1，並恢復 1 HP。",
    },
    "星泉秘藥": {
        "price": 480,
        "kind": "consumable",
        "effect": {"max_mp_bonus": 1, "restore_mp": 1},
        "description": "本場切磋最大 MP +1，並恢復 1 MP。",
    },
}

# Return gifts cannot be purchased and are only awarded through /gift.
RETURN_GIFT_POOL = {
    "月露藥劑": {
        "kind": "consumable",
        "hidden": True,
        "effect": {"heal_hp": 3},
        "description": "戰鬥中恢復 3 HP。比普通治療藥劑更有效。",
    },
    "星泉藥劑": {
        "kind": "consumable",
        "hidden": True,
        "effect": {"restore_mp": 3},
        "description": "戰鬥中恢復 3 MP。比普通魔力藥劑更有效。",
    },
    "朔月秘釀": {
        "kind": "consumable",
        "hidden": True,
        "effect": {"max_hp_bonus": 2, "heal_hp": 2},
        "description": "本場切磋最大 HP +2，並恢復 2 HP。",
    },
    "星塵濃縮液": {
        "kind": "consumable",
        "hidden": True,
        "effect": {"max_mp_bonus": 2, "restore_mp": 2},
        "description": "本場切磋最大 MP +2，並恢復 2 MP。",
    },
    "日輪戰酊": {
        "kind": "consumable",
        "hidden": True,
        "effect": {"attack_bonus": 0.12},
        "description": "本場切磋物理與魔法攻擊成功率 +12%。",
    },
    "銀羽煙露": {
        "kind": "consumable",
        "hidden": True,
        "effect": {"dodge_bonus": 0.12},
        "description": "本場切磋閃避成功率 +12%。",
    },
}

ALL_ITEM_DATA = {**GROCERY_SHOP, **RETURN_GIFT_POOL}

# =========================
# Core combat settings
# =========================

BASE_PLAYER_HP = 5
BASE_PLAYER_MP = 4
CHARACTER_BASE_HP = 5
TEMP_STAT_BONUS_CAP = 4
TEMP_RATE_BONUS_CAP = 0.24

DEFAULT_WEAPON = "木劍"
DEFAULT_ARMOR = "練習護具"
CHARACTER_WEAPON = "朔月騎士劍"

# Legacy compatibility constants; current sparring reads rates from armor data.
CHARACTER_HIT_RATE = 0.80
PLAYER_DODGE_RATE = 0.20

# Hidden weapon: omitted from shops and restricted to the configured bot manager.
SECRET_MANAGER_WEAPON = "朔月騎士劍"

# Weapons:
# hit_rate: probability that the player completes the attack action.
# enemy_dodge: companion dodge probability against this weapon; lower values indicate faster or more suppressive weapons.
# Every successful damaging hit removes exactly 1 HP, regardless of weapon.
WEAPON_SHOP = {
    "木劍": {
        "price": 0,
        "hit_rate": 0.60,
        "enemy_dodge": 0.33,
        "description": f"練習用木劍，動作簡單，但很難真正逼近{CHARACTER_NAME}。",
    },
    "短劍": {
        "price": 40,
        "hit_rate": 0.68,
        "enemy_dodge": 0.34,
        "description": "輕巧迅捷，容易把攻勢送到正確位置。",
    },
    "長劍": {
        "price": 90,
        "hit_rate": 0.62,
        "enemy_dodge": 0.28,
        "description": "攻勢均衡，速度與穩定性都很可靠。",
    },
    "戰斧": {
        "price": 150,
        "hit_rate": 0.52,
        "enemy_dodge": 0.18,
        "description": f"揮動較慢，但壓迫感強，逼得{CHARACTER_NAME}更難從容閃避。",
    },
    "細劍": {
        "price": 220,
        "hit_rate": 0.75,
        "enemy_dodge": 0.34,
        "description": "刺擊精準、出手乾淨，適合穩定搶先。",
    },
    "符文長槍": {
        "price": 360,
        "hit_rate": 0.70,
        "enemy_dodge": 0.22,
        "description": "距離優勢明顯，能封住部分閃避空間。",
    },
    "銀刃大劍": {
        "price": 520,
        "hit_rate": 0.64,
        "enemy_dodge": 0.14,
        "description": "沉重而有壓制力；破綻不小，一旦成勢卻很難避開。",
    },
    "朔月騎士劍": {
        "price": 0,
        "hit_rate": 0.92,
        "enemy_dodge": 0.05,
        "hidden": True,
        "bot_manager_only": True,
        "description": f"{CHARACTER_NAME}自己的佩劍。只有他的主君能悄悄把它從武器架上拿走。",
    },

    # Daily rotating weapon pool
    "晨星細刃": {
        "price": 120,
        "hit_rate": 0.72,
        "enemy_dodge": 0.32,
        "hidden": True,
        "daily_only": True,
        "description": "劍身細亮，速度與準確性都比普通武器更漂亮。",
    },
    "鴉羽長劍": {
        "price": 160,
        "hit_rate": 0.70,
        "enemy_dodge": 0.26,
        "hidden": True,
        "daily_only": True,
        "description": "深色劍脊像收攏的羽翼，出手俐落而安靜。",
    },
    "燼火戰斧": {
        "price": 220,
        "hit_rate": 0.60,
        "enemy_dodge": 0.16,
        "hidden": True,
        "daily_only": True,
        "description": "斧面帶著暗紅紋路，壓制力遠超它的標價。",
    },
    "月桂銀槍": {
        "price": 300,
        "hit_rate": 0.76,
        "enemy_dodge": 0.20,
        "hidden": True,
        "daily_only": True,
        "description": "槍尖纖長，攻擊距離與精準度都很漂亮。",
    },
    "霜紋雙手劍": {
        "price": 420,
        "hit_rate": 0.70,
        "enemy_dodge": 0.10,
        "hidden": True,
        "daily_only": True,
        "description": "劍身沉重，霜色紋路像沒有融化的薄冰。",
    },
    "琥珀護手劍": {
        "price": 250,
        "hit_rate": 0.78,
        "enemy_dodge": 0.28,
        "hidden": True,
        "daily_only": True,
        "description": "護手嵌著琥珀，平衡性卻比裝飾更值得稱讚。",
    },
    "黑曜石彎刀": {
        "price": 340,
        "hit_rate": 0.80,
        "enemy_dodge": 0.24,
        "hidden": True,
        "daily_only": True,
        "description": "弧形刀刃黑得近乎無光，出手快得令人不安。",
    },
    "星落騎槍": {
        "price": 480,
        "hit_rate": 0.74,
        "enemy_dodge": 0.08,
        "hidden": True,
        "daily_only": True,
        "description": "像把整段衝鋒壓進槍尖，幾乎不給對手完整退路。",
    },

    # Companion-name keyword Easter eggs
    CHARACTER_TRAINING_SWORD: {
        "price": 0,
        "hit_rate": 0.0,
        "enemy_dodge": 0.25,
        "hidden": True,
        "easter_egg": True,
        "description": f"{CHARACTER_NAME}落在商店裡的訓練重劍。重得非常誠實，也完全不打算配合你命中。",
    },
    CHARACTER_BROKEN_SWORD: {
        "price": 0,
        "hit_rate": 0.0,
        "enemy_dodge": 0.10,
        "hidden": True,
        "easter_egg": True,
        "description": "一截已經退役的斷劍。它唯一鋒利的部分，大概是被撿走這件事本身。",
    },
    MINI_CHARACTER_FIGURINE: {
        "price": 0,
        "hit_rate": 0.0,
        "enemy_dodge": 0.95,
        "hidden": True,
        "easter_egg": True,
        "description": f"一尊只有手掌高的{CHARACTER_NAME}雕塑，抱著迷你佩劍，表情嚴肅得有點可愛。",
    },
}

# Armor:
# character_hit_rate: companion attack success rate; lower values indicate stronger defense.
# player_dodge_rate: player dodge probability; heavy armor favors defense while light armor favors mobility.
ARMOR_SHOP = {
    "練習護具": {
        "price": 0,
        "character_hit_rate": 0.76,
        "player_dodge_rate": 0.25,
        "description": "最基礎的訓練護具，沒有明顯優勢。",
    },
    "遊俠皮甲": {
        "price": 180,
        "character_hit_rate": 0.74,
        "player_dodge_rate": 0.28,
        "description": "輕便靈活，以閃避彌補有限的防護。",
    },
    "銀環鏈甲": {
        "price": 360,
        "character_hit_rate": 0.65,
        "player_dodge_rate": 0.18,
        "description": "防護與機動折衷，適合穩定承受壓力。",
    },
    "星鐵板甲": {
        "price": 600,
        "character_hit_rate": 0.55,
        "player_dodge_rate": 0.05,
        "description": f"厚重堅固，能壓低{CHARACTER_NAME}的進攻成功率，但幾乎放棄閃避。",
    },
    "月影輕甲": {
        "price": 750,
        "character_hit_rate": 0.70,
        "player_dodge_rate": 0.38,
        "description": "昂貴的高機動護甲，防護有限，卻能讓腳步像月影一樣滑開。",
    },
}

# Spell scrolls are learned permanently on purchase; every successful spell deals 1 HP.
MAGIC_SHOP = {
    "星火術": {
        "price": 180,
        "mp_cost": 1,
        "hit_rate": 0.78,
        "enemy_dodge": 0.24,
        "description": "低消耗的星火，穩定且適合試探。",
    },
    "月刃術": {
        "price": 320,
        "mp_cost": 2,
        "hit_rate": 0.84,
        "enemy_dodge": 0.18,
        "description": "將月光收束成刃，比多數物理攻擊更難避開。",
    },
    "霜縛術": {
        "price": 450,
        "mp_cost": 2,
        "hit_rate": 0.78,
        "enemy_dodge": 0.08,
        "description": "冰霜限制對手步伐；施法不算最穩，成形後卻難以脫身。",
    },
    "星墜術": {
        "price": 700,
        "mp_cost": 3,
        "hit_rate": 0.90,
        "enemy_dodge": 0.05,
        "description": "高消耗的壓制術式，成功率極高，但一場切磋難以反覆使用。",
    },
}

# Accessories are permanent collectibles, but only one can be equipped at a time.
ACCESSORY_SHOP = {
    "星露吊墜": {
        "price": 450,
        "max_hp_delta": -1,
        "max_mp_delta": 2,
        "description": "最大 MP +2、最大 HP -1。把生命力換成更長的施法餘裕。",
    },
    "鐵心徽記": {
        "price": 450,
        "max_hp_delta": 1,
        "max_mp_delta": -1,
        "description": "最大 HP +1、最大 MP -1。樸素而可靠。",
    },
    "鷹眼護符": {
        "price": 650,
        "physical_hit_bonus": 0.08,
        "player_dodge_bonus": -0.04,
        "description": "物理攻擊成功率 +8%、閃避成功率 -4%。",
    },
    "風行羽飾": {
        "price": 650,
        "physical_hit_bonus": -0.04,
        "player_dodge_bonus": 0.08,
        "description": "閃避成功率 +8%、物理攻擊成功率 -4%。",
    },
    "月蝕戒指": {
        "price": 800,
        "magic_hit_bonus": 0.08,
        "max_hp_delta": -1,
        "description": "魔法攻擊成功率 +8%、最大 HP -1。",
    },
    "星盾胸針": {
        "price": 850,
        "character_hit_bonus": -0.06,
        "player_hit_bonus": -0.04,
        "description": f"{CHARACTER_NAME}攻擊成功率 -6%，但你的物理與魔法攻擊成功率也 -4%。",
    },
}

DAILY_WEAPON_POOL = [
    "晨星細刃",
    "鴉羽長劍",
    "燼火戰斧",
    "月桂銀槍",
    "霜紋雙手劍",
    "琥珀護手劍",
    "黑曜石彎刀",
    "星落騎槍",
]

CHARACTER_EASTER_EGG_SEQUENCE = [
    CHARACTER_TRAINING_SWORD,
    CHARACTER_BROKEN_SWORD,
    MINI_CHARACTER_FIGURINE,
]

# =========================
# Traditional/Simplified Chinese aliases and input normalization
# =========================

WEAPON_ALIASES = {
    "木剑": "木劍",
    "短剑": "短劍",
    "长剑": "長劍",
    "战斧": "戰斧",
    "细剑": "細劍",
    "符文长枪": "符文長槍",
    "银刃大剑": "銀刃大劍",
    "朔月骑士剑": "朔月騎士劍",
    "晨星细刃": "晨星細刃",
    "鸦羽长剑": "鴉羽長劍",
    "烬火战斧": "燼火戰斧",
    "月桂银枪": "月桂銀槍",
    "霜纹双手剑": "霜紋雙手劍",
    "琥珀护手剑": "琥珀護手劍",
    "黑曜石弯刀": "黑曜石彎刀",
    "星落骑枪": "星落騎槍",
    "雷弥尔斯的训练重剑": CHARACTER_TRAINING_SWORD,
    "雷弥尔斯的断剑": CHARACTER_BROKEN_SWORD,
    "娇小雷弥尔斯": MINI_CHARACTER_FIGURINE,
    "雷彌爾斯的訓練重劍": CHARACTER_TRAINING_SWORD,
    "雷彌爾斯的斷劍": CHARACTER_BROKEN_SWORD,
    "嬌小雷彌爾斯": MINI_CHARACTER_FIGURINE,
}
for _weapon_name in WEAPON_SHOP:
    WEAPON_ALIASES.setdefault(_weapon_name, _weapon_name)

TITLE_ALIASES = {
    "星之骑士": "星之騎士",
    "陨星猎手": "隕星獵手",
    "逐月之刃": "逐月之刃",
    "星河渡客": "星河渡客",
    "黑夜行者": "黑夜行者",
    "星骸拾荒者": "星骸拾荒者",
    "星海放逐者": "星海放逐者",
    "永夜观星者": "永夜觀星者",
    "星蚀审判者": "星蝕審判者",
    "天幕撕裂者": "天幕撕裂者",
}
for _title_name in TITLE_SHOP:
    TITLE_ALIASES.setdefault(_title_name, _title_name)

GROCERY_ALIASES = {
    "银制酒杯": "銀製酒杯",
    "披风别针": "披風別針",
    "骑士诗集": "騎士詩集",
    "绷带": "繃帶",
    "治疗药剂": "治療藥劑",
    "魔力药剂": "魔力藥劑",
    "生命秘药": "生命秘藥",
    "星泉秘药": "星泉秘藥",
    "月露药剂": "月露藥劑",
    "星泉药剂": "星泉藥劑",
    "朔月秘酿": "朔月秘釀",
    "星尘浓缩液": "星塵濃縮液",
    "日轮战酊": "日輪戰酊",
    "银羽烟露": "銀羽煙露",
}
for _item_name in ALL_ITEM_DATA:
    GROCERY_ALIASES.setdefault(_item_name, _item_name)

ARMOR_ALIASES = {
    "练习护具": "練習護具",
    "游侠皮甲": "遊俠皮甲",
    "银环链甲": "銀環鏈甲",
    "星铁板甲": "星鐵板甲",
    "月影轻甲": "月影輕甲",
}
for _armor_name in ARMOR_SHOP:
    ARMOR_ALIASES.setdefault(_armor_name, _armor_name)

MAGIC_ALIASES = {
    "星火术": "星火術",
    "月刃术": "月刃術",
    "霜缚术": "霜縛術",
    "星坠术": "星墜術",
}
for _spell_name in MAGIC_SHOP:
    MAGIC_ALIASES.setdefault(_spell_name, _spell_name)

ACCESSORY_ALIASES = {
    "星露吊坠": "星露吊墜",
    "铁心徽记": "鐵心徽記",
    "鹰眼护符": "鷹眼護符",
    "风行羽饰": "風行羽飾",
    "月蚀戒指": "月蝕戒指",
    "星盾胸针": "星盾胸針",
}
for _accessory_name in ACCESSORY_SHOP:
    ACCESSORY_ALIASES.setdefault(_accessory_name, _accessory_name)

FURNITURE_ALIASES = {
    "简陋木床": "簡陋木床",
    "木制书架": "木製書架",
    "银制烛台": "銀製燭臺",
    "雕花衣柜": "雕花衣櫃",
    "壁炉": "壁爐",
    "天鹅绒长椅": "天鵝絨長椅",
    "古董书柜": "古董書櫃",
    "月纹屏风": "月紋屏風",
    "小型钢琴": "小型鋼琴",
}
for _furniture_name in [*DEFAULT_FURNITURE, *FURNITURE_SHOP.keys()]:
    FURNITURE_ALIASES.setdefault(_furniture_name, _furniture_name)

HOUSE_ALIASES = {
    "林间木屋": "林間木屋",
    "石砌住宅": "石砌住宅",
    "小型宅邸": "小型宅邸",
    "骑士庄园": "騎士莊園",
}
for _house_name in HOUSE_TIERS:
    HOUSE_ALIASES.setdefault(_house_name, _house_name)

MARKET_CATEGORY_ALIASES = {
    "称号": "稱號",
    "稱號": "稱號",
    "头衔": "稱號",
    "頭銜": "稱號",
    "杂货": "雜貨",
    "雜貨": "雜貨",
    "庄园": "莊園",
    "莊園": "莊園",
    "武器": "武器",
    "护甲": "護甲",
    "護甲": "護甲",
    "防具": "護甲",
    "魔法": "魔法",
    "卷轴": "魔法",
    "卷軸": "魔法",
    "挂件": "掛件",
    "掛件": "掛件",
    "饰品": "掛件",
    "飾品": "掛件",
}

EQUIP_CATEGORY_ALIASES = {
    "武器": "武器",
    "护甲": "護甲",
    "護甲": "護甲",
    "防具": "護甲",
    "挂件": "掛件",
    "掛件": "掛件",
    "饰品": "掛件",
    "飾品": "掛件",
}

FURNITURE_ACTION_ALIASES = {
    "展示": "展示",
    "陈列": "展示",
    "陳列": "展示",
    "收纳": "收納",
    "收納": "收納",
}


def normalize_alias(value: str, aliases: dict[str, str]) -> str:
    value = unicodedata.normalize("NFKC", (value or "")).strip()
    return aliases.get(value, value)


def normalize_weapon_name(weapon: str) -> str:
    return normalize_alias(weapon, WEAPON_ALIASES)


def normalize_title_name(title: str) -> str:
    return normalize_alias(title, TITLE_ALIASES)


def normalize_grocery_name(item: str) -> str:
    return normalize_alias(item, GROCERY_ALIASES)


def normalize_armor_name(armor: str) -> str:
    return normalize_alias(armor, ARMOR_ALIASES)


def normalize_magic_name(spell: str) -> str:
    return normalize_alias(spell, MAGIC_ALIASES)


def normalize_accessory_name(accessory: str) -> str:
    return normalize_alias(accessory, ACCESSORY_ALIASES)


def normalize_furniture_name(item: str) -> str:
    return normalize_alias(item, FURNITURE_ALIASES)


def normalize_house_name(item: str) -> str:
    return normalize_alias(item, HOUSE_ALIASES)


def normalize_market_category(category: str) -> str:
    return normalize_alias(category, MARKET_CATEGORY_ALIASES)


def normalize_equip_category(category: str) -> str:
    return normalize_alias(category, EQUIP_CATEGORY_ALIASES)


def normalize_furniture_action(action: str) -> str:
    return normalize_alias(action, FURNITURE_ACTION_ALIASES)


def compact_identity_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", (value or "")).casefold()
    return "".join(ch for ch in normalized if ch.isalnum())


def is_character_keyword(value: str) -> bool:
    key = compact_identity_key(value)
    configured_name = compact_identity_key(CHARACTER_NAME)
    return key in {configured_name, "雷彌爾斯", "雷弥尔斯", "remjesec"}


def central_date_string() -> str:
    return datetime.now(CENTRAL_TZ).strftime("%Y-%m-%d")


def daily_weapon_name(date_key: Optional[str] = None) -> str:
    """Select the daily weapon deterministically from the configured bot timezone."""
    date_key = date_key or central_date_string()
    try:
        ordinal = datetime.strptime(date_key, "%Y-%m-%d").date().toordinal()
    except ValueError:
        digest = hashlib.sha256(date_key.encode("utf-8")).hexdigest()
        ordinal = int(digest[:8], 16)
    return DAILY_WEAPON_POOL[ordinal % len(DAILY_WEAPON_POOL)]


def daily_weapon_data(date_key: Optional[str] = None) -> tuple[str, dict]:
    name = daily_weapon_name(date_key)
    return name, WEAPON_SHOP[name]
