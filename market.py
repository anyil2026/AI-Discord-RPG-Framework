import discord

from config import (
    CURRENCY_NAME,
    CHARACTER_NAME,
    FURNITURE_SHOP,
    GROCERY_SHOP,
    HOUSE_TIERS,
    TITLE_SHOP,
    central_date_string,
)
from economy import (
    daily_shop_weapon,
    visible_accessory_items,
    visible_armor_items,
    visible_magic_items,
    visible_shop_items,
)


def market_home_text() -> str:
    return (
        "**宅邸集市**\n"
        "選擇商店查看貨架。商店頁面只負責展示；購買時使用：\n"
        "`/buy category:類別 item:商品名稱`\n\n"
        "武器、護甲與掛件購入後，可用 `/equip` 設為預設裝備。"
        "魔法卷軸購入後會直接永久學會。"
    )


def render_weapon_store() -> str:
    lines = ["**武器商店**"]
    for weapon, data in visible_shop_items():
        price = int(data.get("price", 0))
        hit = int(round(float(data.get("hit_rate", 0.5)) * 100))
        dodge = int(round(float(data.get("enemy_dodge", 0.5)) * 100))
        lines.append(
            f"- **{weapon}**：{price} {CURRENCY_NAME}｜攻擊 {hit}%｜"
            f"{CHARACTER_NAME}閃避 {dodge}%\n"
            f"  {data.get('description', '')}"
        )

    daily_name, daily_data = daily_shop_weapon()
    daily_price = int(daily_data.get("price", 0))
    daily_hit = int(round(float(daily_data.get("hit_rate", 0.5)) * 100))
    daily_dodge = int(round(float(daily_data.get("enemy_dodge", 0.5)) * 100))
    lines.extend(
        [
            "",
            f"**今日特殊武器｜{central_date_string()}（美國中部時間）**",
            f"- **{daily_name}**：{daily_price} {CURRENCY_NAME}｜攻擊 {daily_hit}%｜"
            f"{CHARACTER_NAME}閃避 {daily_dodge}%\n"
            f"  {daily_data.get('description', '')}",
            "",
            "每日特殊武器只在當日出售；買到後可以永久保留與使用。",
        ]
    )
    return "\n".join(lines)


def render_armor_store() -> str:
    lines = ["**護甲商店**"]
    for armor, data in visible_armor_items():
        price = int(data.get("price", 0))
        character_hit = int(round(float(data.get("character_hit_rate", 0.8)) * 100))
        dodge = int(round(float(data.get("player_dodge_rate", 0.2)) * 100))
        lines.append(
            f"- **{armor}**：{price} {CURRENCY_NAME}｜{CHARACTER_NAME}攻擊 {character_hit}%｜"
            f"你的閃避 {dodge}%\n"
            f"  {data.get('description', '')}"
        )
    lines.append("\n護甲在防禦與閃避之間取捨；所有有效命中仍只造成 1 HP。")
    return "\n".join(lines)


def render_magic_store() -> str:
    lines = ["**魔法卷軸商店**"]
    for spell, data in visible_magic_items():
        price = int(data.get("price", 0))
        cost = int(data.get("mp_cost", 0))
        hit = int(round(float(data.get("hit_rate", 0.5)) * 100))
        dodge = int(round(float(data.get("enemy_dodge", 0.5)) * 100))
        lines.append(
            f"- **{spell}**：{price} {CURRENCY_NAME}｜消耗 {cost} MP｜"
            f"攻擊 {hit}%｜{CHARACTER_NAME}閃避 {dodge}%\n"
            f"  {data.get('description', '')}"
        )
    lines.append("\n購買卷軸後會直接永久學會魔法，不會作為一次性道具留在物品袋。")
    return "\n".join(lines)


def render_accessory_store() -> str:
    lines = ["**掛件商店**"]
    for accessory, data in visible_accessory_items():
        lines.append(
            f"- **{accessory}**：{int(data.get('price', 0))} {CURRENCY_NAME}\n"
            f"  {data.get('description', '')}"
        )
    lines.append("\n同一時間只能裝備一件掛件；效果會套用到每場新切磋。")
    return "\n".join(lines)


def render_title_store() -> str:
    lines = ["**稱號商店**"]
    for title, data in TITLE_SHOP.items():
        if data.get("hidden", False):
            continue
        lines.append(
            f"- **{title}**：{int(data['price'])} {CURRENCY_NAME}\n"
            f"  {data.get('description', '')}"
        )
    lines.append("\n購買後可在 `/estate` → **編輯個人信息** 中裝備。")
    return "\n".join(lines)


def render_grocery_store() -> str:
    lines = ["**雜貨店**"]
    for item, data in GROCERY_SHOP.items():
        kind = "禮物" if data.get("kind") == "gift" else "戰鬥消耗品"
        lines.append(
            f"- **{item}**：{int(data['price'])} {CURRENCY_NAME}｜{kind}\n"
            f"  {data.get('description', '')}"
        )
    lines.extend(
        [
            "",
            f"禮物可用 `/gift` 送給{CHARACTER_NAME}；他會回贈一件商店買不到的特殊消耗品。",
            "戰鬥消耗品會放進物品袋，可在 `/spar` 中使用。",
        ]
    )
    return "\n".join(lines)


def render_estate_store() -> str:
    lines = ["**莊園商店｜房屋升級**"]
    for house, data in HOUSE_TIERS.items():
        if int(data["tier"]) == 1:
            continue
        lines.append(
            f"- **{house}**：{int(data['price'])} {CURRENCY_NAME}\n"
            f"  {data.get('description', '')}"
        )

    lines.append("\n**莊園商店｜家具**")
    for furniture, data in FURNITURE_SHOP.items():
        lines.append(
            f"- **{furniture}**：{int(data['price'])} {CURRENCY_NAME}\n"
            f"  {data.get('description', '')}"
        )
    lines.append("\n房屋必須逐級升級。新家具會先送進箱子，再用 `/furniture` 展示。")
    return "\n".join(lines)


class MarketView(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=300)
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "這是別人的集市面板。請使用 `/market` 打開自己的面板。",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="稱號商店", style=discord.ButtonStyle.secondary, row=0)
    async def title_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_title_store(), ephemeral=True)

    @discord.ui.button(label="雜貨店", style=discord.ButtonStyle.secondary, row=0)
    async def grocery_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_grocery_store(), ephemeral=True)

    @discord.ui.button(label="莊園商店", style=discord.ButtonStyle.secondary, row=0)
    async def estate_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_estate_store(), ephemeral=True)

    @discord.ui.button(label="武器商店", style=discord.ButtonStyle.primary, row=0)
    async def weapon_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_weapon_store(), ephemeral=True)

    @discord.ui.button(label="護甲商店", style=discord.ButtonStyle.primary, row=1)
    async def armor_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_armor_store(), ephemeral=True)

    @discord.ui.button(label="魔法卷軸", style=discord.ButtonStyle.primary, row=1)
    async def magic_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_magic_store(), ephemeral=True)

    @discord.ui.button(label="掛件商店", style=discord.ButtonStyle.primary, row=1)
    async def accessory_store(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(render_accessory_store(), ephemeral=True)
