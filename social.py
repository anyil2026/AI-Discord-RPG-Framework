import random

import discord

from ai import call_deepseek, is_bot_manager
from config import GROCERY_SHOP, CHARACTER_NAME, RETURN_GIFT_POOL, normalize_grocery_name
from economy import (
    consume_item_from_user,
    grant_item_to_user,
    item_quantity,
)


GIFT_SCENE_SYSTEM_PROMPT = f"""
你是低魔架空中世紀世界觀中的場景旁白，不是{CHARACTER_NAME}本人。
你的任務是描寫玩家把一件禮物交給{CHARACTER_NAME}，以及{CHARACTER_NAME}送出一件回禮。

規則：
- 玩家使用第二人稱「你」；{CHARACTER_NAME}使用第三人稱「{CHARACTER_NAME}」或「他」。
- 不要替玩家寫台詞。{CHARACTER_NAME}可以有一兩句簡短台詞。
- 必須準確提到玩家贈送的禮物，以及{CHARACTER_NAME}交出的回禮名稱。
- 不要捏造額外金錢、道具、戰鬥效果或第二份回禮。
- 若玩家是主君，可以更熟悉、溫柔、帶有私人偏愛；若不是，保持友善有禮但不越界。
- 輸出自然中文，3 到 5 句，不使用 emoji。
""".strip()


async def give_gift_to_character(
    interaction: discord.Interaction,
    raw_item: str,
) -> tuple[bool, str]:
    item = normalize_grocery_name(raw_item)
    data = GROCERY_SHOP.get(item)

    if data is None or data.get("kind") != "gift":
        return False, f"**{item}** 不是可以送給{CHARACTER_NAME}的禮物。"
    if item_quantity(interaction.user.id, item) <= 0:
        return False, f"物品袋裡沒有 **{item}**。可以先到雜貨店購買。"

    return_item = random.choice(list(RETURN_GIFT_POOL))
    return_data = RETURN_GIFT_POOL[return_item]

    # Persist the item exchange before narration so API failure cannot duplicate items.
    if not consume_item_from_user(interaction.user.id, item, 1):
        return False, f"物品袋裡已經沒有 **{item}**。"
    grant_item_to_user(interaction.user.id, return_item, 1)

    identity_context = (
        f"當前送禮者就是系統設定的 bot manager，也是主君本人。{CHARACTER_NAME}可以表現明顯的熟悉、縱容與愛意，"
        "若使用稱呼，只能稱她為「我的主君」。"
        if is_bot_manager(interaction.user.id)
        else
        f"當前送禮者不是 bot manager，也不是主君。{CHARACTER_NAME}友善、爽朗而有禮，但不使用專屬親密稱呼。"
    )

    narration = await call_deepseek(
        interaction=interaction,
        user_message=(
            f"玩家送給{CHARACTER_NAME}的禮物：{item}。"
            f"{CHARACTER_NAME}送出的回禮：{return_item}。"
            "請依照名稱自然描寫回禮的外觀或包裝，但不要提及 HP、MP、概率或遊戲數值。"
            "請描寫這次簡短的送禮與回禮場景。"
        ),
        task_instruction=(
            "嚴格保留禮物與回禮名稱。不要解釋遊戲機制，"
            "不要增加銀幣或額外物品。"
        ),
        max_tokens=600,
        temperature=0.82,
        use_identity_note=False,
        extra_context=identity_context,
        system_prompt=GIFT_SCENE_SYSTEM_PROMPT,
    )

    return True, (
        f"**送給{CHARACTER_NAME}｜{item}**\n\n"
        f"{narration}\n\n"
        f"**回禮**\n"
        f"獲得 **{return_item} ×1**：{return_data.get('description', '')}"
    )
