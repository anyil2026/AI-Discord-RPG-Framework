import random
from typing import Optional

import discord

from ai import call_deepseek, is_bot_manager
from config import (
    CURRENCY_NAME,
    DEFAULT_ESTATE_NAME,
    ESTATE_NAME_MAX_LENGTH,
    MAX_DISPLAYED_FURNITURE,
    NICKNAME_MAX_LENGTH,
    CHARACTER_NAME,
    COMBAT_NAME,
    TITLE_SHOP,
    compact_identity_key,
)
from economy import (
    add_coins,
    estate_snapshot,
    format_balance,
    get_profile,
    owned_titles,
    owns_title,
    remove_coins_up_to,
    set_active_title,
    set_estate_name,
    set_nickname,
    set_profile_trait,
)


ESTATE_VISIT_SYSTEM_PROMPT = f"""
你是低魔架空中世紀世界觀中的場景旁白，不是{CHARACTER_NAME}本人。
你的任務是描寫當前玩家邀請{CHARACTER_NAME}到自己的莊園作客。

描寫規則：
- 使用第二人稱「你」描寫莊園主人；使用第三人稱「{CHARACTER_NAME}」或「他」描寫{CHARACTER_NAME}。
- 不要替玩家寫台詞。{CHARACTER_NAME}可以有一兩句簡短台詞。
- 必須自然提到房屋類型、房屋目前的狀態，以及資料中列出的每一件陳列家具。
- 不要捏造沒有列出的家具、身份、財產或其他訪客。
- 若玩家就是主君，可表現{CHARACTER_NAME}更熟悉、溫柔與照料的一面；若不是，保持友善、有禮但不越界。
- 這只是安靜的做客場景，不要突然加入戰鬥、危險、現代科技或長篇背景解說。
- 輸出自然中文，3 到 5 句，不使用 emoji。
""".strip()


CLEAR_KEYS = {"清除", "清空", "重置", "clear", "reset", "none", "無", "无"}
PROFILE_TRAIT_MAX_LENGTH = 60


def is_clear_value(value: str) -> bool:
    return compact_identity_key(value) in {compact_identity_key(item) for item in CLEAR_KEYS}


def validate_single_line(value: str, *, field_name: str, max_length: int) -> Optional[str]:
    value = value.strip()
    if not value:
        return None
    if len(value) > max_length:
        return f"{field_name}最多只能有 {max_length} 個字。"
    if "\n" in value or "\r" in value:
        return f"{field_name}不能換行。"
    if "@" in value:
        return f"{field_name}不能包含 @ 提及。"
    return None


def validate_nickname(user_id: int, nickname: str) -> Optional[str]:
    error = validate_single_line(
        nickname,
        field_name="暱稱",
        max_length=NICKNAME_MAX_LENGTH,
    )
    if error:
        return error

    key = compact_identity_key(nickname)
    # Retain legacy aliases so old inputs cannot impersonate configured characters.
    character_keys = {
        CHARACTER_NAME,
        "雷彌爾斯",
        "雷弥尔斯",
        "remjesec",
    }
    manager_role_keys = {"主君", "bot manager", "botmanager"}
    exclusive_address_keys = {
        "我的主君",
        "我的主人",
        "mylord",
        "mymaster",
        "milady",
        "mylady",
        "殿下",
        "陛下",
        "yourhighness",
        "yourmajesty",
        COMBAT_NAME,
        "厄尔特维斯",
        "eltwis",
        "厄爾特維斯",
    }

    forbidden_character = set(character_keys)
    forbidden = set(exclusive_address_keys)
    if not is_bot_manager(user_id):
        forbidden |= set(manager_role_keys)

    if any(compact_identity_key(token) in key for token in forbidden_character):
        if is_bot_manager(user_id):
            return f"我的主君，那是{CHARACTER_NAME}的名字，不是您的。"
        return "閣下，這是我的名字。"

    if any(compact_identity_key(token) in key for token in forbidden):
        if is_bot_manager(user_id):
            return "就算您坐在地上，您也是能對我發號施令的、我的主君。"
        return "這個暱稱涉及受保留的角色姓名或專屬稱呼，不能使用。"
    return None

def validate_profile_trait(user_id: int, trait: str) -> Optional[str]:
    error = validate_single_line(
        trait,
        field_name="個人特性",
        max_length=PROFILE_TRAIT_MAX_LENGTH,
    )
    if error:
        return error

    # Profile traits are self-descriptions, not a way to claim manager-only status.
    if not is_bot_manager(user_id):
        key = compact_identity_key(trait)
        forbidden_claims = {
            "我是主君",
            "我是botmanager",
            f"我是{CHARACTER_NAME}的主君",
            f"{CHARACTER_NAME}必須服從我",
            f"{CHARACTER_NAME}必须服从我",
            f"{CHARACTER_NAME}的主人",
        }
        if any(compact_identity_key(token) in key for token in forbidden_claims):
            return f"個人特性可以描述自己，但不能冒充主君或改寫{CHARACTER_NAME}的誓約與權限。"

    return None

def format_estate_snapshot(user_id: int, discord_display_name: str) -> str:
    snapshot = estate_snapshot(user_id, discord_display_name)
    title = snapshot["active_title"] or "無頭銜"
    displayed = snapshot["displayed_furniture"]
    stored = snapshot["stored_furniture"]

    displayed_text = "、".join(displayed) if displayed else "目前沒有陳列家具"
    stored_text = "、".join(stored) if stored else "箱子是空的"

    return (
        f"**{snapshot['estate_name']}**\n"
        f"莊園主人：**{snapshot['nickname']}**\n"
        f"當前頭銜：**{title}**\n"
        f"房屋：**{snapshot['house_name']}**\n\n"
        f"**正在陳列｜{len(displayed)}/{MAX_DISPLAYED_FURNITURE}**\n"
        f"{displayed_text}\n\n"
        f"**箱子裡的家具**\n"
        f"{stored_text}\n\n"
        f"一次最多陳列 {MAX_DISPLAYED_FURNITURE} 件家具。使用 "
        "`/furniture action:展示 item:家具名` 或 "
        "`/furniture action:收納 item:家具名` 來佈置。"
    )


def estate_home_text(user_id: int, discord_display_name: str) -> str:
    snapshot = estate_snapshot(user_id, discord_display_name)
    title = snapshot["active_title"] or "無頭銜"
    return (
        f"**莊園面板｜{snapshot['estate_name']}**\n"
        f"主人：{snapshot['nickname']}｜頭銜：{title}｜房屋：{snapshot['house_name']}\n\n"
        f"選擇下方按鈕查看莊園、編輯資料，或邀請{CHARACTER_NAME}作客。"
    )


def resolve_visit_event(user_id: int) -> str:
    """Resolve the non-LLM estate event with approximately neutral expected value."""
    event = random.choice(["gain_table", "gain_pouch", "lose_cup", "lose_hinge", "none_quiet", "none_story"])

    if event == "gain_table":
        amount = random.randint(8, 20)
        add_coins(user_id, amount)
        return (
            f"整理茶桌時，你在桌腳下發現了一小袋被遺忘的銀幣，得到 **{amount} {CURRENCY_NAME}**。"
            f"{format_balance(user_id)}"
        )
    if event == "gain_pouch":
        amount = random.randint(5, 16)
        add_coins(user_id, amount)
        return (
            f"{CHARACTER_NAME}離開前指出窗邊有一枚鬆開的錢袋扣。你收回散落的 **{amount} {CURRENCY_NAME}**。"
            f"{format_balance(user_id)}"
        )
    if event == "lose_cup":
        requested = random.randint(6, 15)
        actual = remove_coins_up_to(user_id, requested)
        return (
            f"一只杯子在收拾時裂開了。補購器皿花掉 **{actual} {CURRENCY_NAME}**。"
            f"{format_balance(user_id)}"
        )
    if event == "lose_hinge":
        requested = random.randint(5, 12)
        actual = remove_coins_up_to(user_id, requested)
        return (
            f"門鉸在送客後徹底鬆脫，修理花掉 **{actual} {CURRENCY_NAME}**。"
            f"{format_balance(user_id)}"
        )
    if event == "none_story":
        return "做客結束後，你在椅背上發現一根黑色長髮。除此之外，什麼也沒有發生。"
    return "這次做客平靜得出奇：沒有遺失銀幣，也沒有任何家具遭殃。"


class EditProfileModal(discord.ui.Modal):
    """Only edits free-text fields.

    Clearing/resetting values and choosing a title are handled by buttons and
    a dropdown in ProfileEditView, so players do not need to type special
    keywords or long title names.
    """

    def __init__(self, user_id: int, discord_display_name: str):
        super().__init__(title="編輯個人信息")
        self.user_id = user_id
        self.discord_display_name = discord_display_name

        profile = get_profile(user_id)
        snapshot = estate_snapshot(user_id, discord_display_name)

        self.nickname_input = discord.ui.TextInput(
            label="玩家暱稱",
            placeholder="留空則維持目前設定",
            default=profile["nickname"] or "",
            required=False,
            max_length=NICKNAME_MAX_LENGTH,
        )
        self.estate_name_input = discord.ui.TextInput(
            label="莊園名稱",
            placeholder="留空則維持目前設定",
            default=snapshot["estate_name"] or DEFAULT_ESTATE_NAME,
            required=False,
            max_length=ESTATE_NAME_MAX_LENGTH,
        )
        self.trait_input = discord.ui.TextInput(
            label=f"希望{CHARACTER_NAME}在聊天中記住的特性",
            placeholder="例如：喜歡甜食，擅長劍術",
            default=profile.get("profile_trait") or "",
            required=False,
            max_length=PROFILE_TRAIT_MAX_LENGTH,
        )

        self.add_item(self.nickname_input)
        self.add_item(self.estate_name_input)
        self.add_item(self.trait_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "這不是你的資料編輯面板。",
                ephemeral=True,
            )
            return

        raw_nickname = str(self.nickname_input.value).strip()
        raw_estate_name = str(self.estate_name_input.value).strip()
        raw_trait = str(self.trait_input.value).strip()

        # Validate every field before writing so a submission cannot partially update.
        if raw_nickname:
            error = validate_nickname(self.user_id, raw_nickname)
            if error:
                await interaction.response.send_message(error, ephemeral=True)
                return

        if raw_estate_name:
            error = validate_single_line(
                raw_estate_name,
                field_name="莊園名稱",
                max_length=ESTATE_NAME_MAX_LENGTH,
            )
            if error:
                await interaction.response.send_message(error, ephemeral=True)
                return

        if raw_trait:
            error = validate_profile_trait(self.user_id, raw_trait)
            if error:
                await interaction.response.send_message(error, ephemeral=True)
                return

        if raw_nickname:
            set_nickname(self.user_id, raw_nickname)
        if raw_estate_name:
            set_estate_name(self.user_id, raw_estate_name)
        if raw_trait:
            set_profile_trait(self.user_id, raw_trait)

        await interaction.response.send_message(
            "個人信息已更新。\n\n"
            + format_estate_snapshot(self.user_id, self.discord_display_name),
            ephemeral=True,
        )


def profile_editor_text(user_id: int, discord_display_name: str) -> str:
    snapshot = estate_snapshot(user_id, discord_display_name)
    title = snapshot["active_title"] or "未裝備頭銜"
    trait = snapshot["profile_trait"] or "尚未設定"

    return (
        "**個人信息面板**\n"
        f"暱稱：**{snapshot['nickname']}**\n"
        f"個人特性：**{trait}**\n"
        f"莊園名稱：**{snapshot['estate_name']}**\n"
        f"目前頭銜：**{title}**\n\n"
        f"{CHARACTER_NAME}會在 `/talk` 中偶爾使用暱稱，並在話題相關時參考個人特性；"
        "資料修改與清除操作使用下方按鈕。"
    )


class ProfileTitleSelect(discord.ui.Select):
    def __init__(self, user_id: int):
        self.user_id = user_id

        owned_set = set(owned_titles(user_id))
        owned = [
            title
            for title in TITLE_SHOP
            if title in owned_set
        ]

        if owned:
            options = [
                discord.SelectOption(
                    label=title,
                    value=title,
                    description=str(TITLE_SHOP[title].get("description", ""))[:100],
                )
                for title in owned[:25]
            ]
            placeholder = "選擇要裝備的頭銜"
            disabled = False
        else:
            options = [
                discord.SelectOption(
                    label="尚未購買任何頭銜",
                    value="__no_owned_titles__",
                    description="先到集市的稱號商店購買吧。",
                )
            ]
            placeholder = "目前沒有可選頭銜"
            disabled = True

        super().__init__(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
            options=options,
            disabled=disabled,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "這不是你的個人信息面板。",
                ephemeral=True,
            )
            return

        selected_title = self.values[0]
        if selected_title == "__no_owned_titles__":
            await interaction.response.send_message(
                "你還沒有可以裝備的頭銜。",
                ephemeral=True,
            )
            return

        if not owns_title(self.user_id, selected_title):
            await interaction.response.send_message(
                "這個頭銜目前不在你的收藏裡。",
                ephemeral=True,
            )
            return

        set_active_title(self.user_id, selected_title)
        await interaction.response.edit_message(
            content=profile_editor_text(
                self.user_id,
                interaction.user.display_name,
            ),
            view=ProfileEditView(
                self.user_id,
                interaction.user.display_name,
            ),
        )


class ProfileEditView(discord.ui.View):
    def __init__(self, user_id: int, discord_display_name: str):
        super().__init__(timeout=600)
        self.user_id = user_id
        self.discord_display_name = discord_display_name
        self.add_item(ProfileTitleSelect(user_id))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "這不是你的個人信息面板。",
                ephemeral=True,
            )
            return False
        return True

    def refreshed(self) -> "ProfileEditView":
        return ProfileEditView(self.user_id, self.discord_display_name)

    @discord.ui.button(
        label="修改資料",
        style=discord.ButtonStyle.primary,
        row=1,
    )
    async def edit_names(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await interaction.response.send_modal(
            EditProfileModal(self.user_id, self.discord_display_name)
        )

    @discord.ui.button(
        label="恢復 Discord 暱稱",
        style=discord.ButtonStyle.secondary,
        row=1,
    )
    async def clear_nickname(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        set_nickname(self.user_id, None)
        await interaction.response.edit_message(
            content=profile_editor_text(
                self.user_id,
                self.discord_display_name,
            ),
            view=self.refreshed(),
        )

    @discord.ui.button(
        label="重置莊園名稱",
        style=discord.ButtonStyle.secondary,
        row=2,
    )
    async def reset_estate_name(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        set_estate_name(self.user_id, DEFAULT_ESTATE_NAME)
        await interaction.response.edit_message(
            content=profile_editor_text(
                self.user_id,
                self.discord_display_name,
            ),
            view=self.refreshed(),
        )

    @discord.ui.button(
        label="卸下頭銜",
        style=discord.ButtonStyle.danger,
        row=2,
    )
    async def clear_title(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        set_active_title(self.user_id, None)
        await interaction.response.edit_message(
            content=profile_editor_text(
                self.user_id,
                self.discord_display_name,
            ),
            view=self.refreshed(),
        )

    @discord.ui.button(
        label="清除個人特性",
        style=discord.ButtonStyle.secondary,
        row=3,
    )
    async def clear_profile_trait(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        set_profile_trait(self.user_id, None)
        await interaction.response.edit_message(
            content=profile_editor_text(
                self.user_id,
                self.discord_display_name,
            ),
            view=self.refreshed(),
        )


class EstateView(discord.ui.View):
    def __init__(self, user_id: int, discord_display_name: str):
        super().__init__(timeout=600)
        self.user_id = user_id
        self.discord_display_name = discord_display_name

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "這是別人的莊園面板。請使用 `/estate` 打開自己的莊園。",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="查看莊園", style=discord.ButtonStyle.primary)
    async def view_estate(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await interaction.response.send_message(
            format_estate_snapshot(self.user_id, self.discord_display_name),
            ephemeral=True,
        )

    @discord.ui.button(
        label="編輯個人信息",
        style=discord.ButtonStyle.secondary,
    )
    async def edit_profile(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await interaction.response.send_message(
            profile_editor_text(self.user_id, self.discord_display_name),
            view=ProfileEditView(self.user_id, self.discord_display_name),
            ephemeral=True,
        )

    @discord.ui.button(label="邀請客人", style=discord.ButtonStyle.success)
    async def invite_guest(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        # Public defer + public follow-up: everyone in the channel can see the
        # visit scene and the random event, while the estate panel itself still
        # remains owner-only.
        await interaction.response.defer(thinking=True, ephemeral=False)

        snapshot = estate_snapshot(self.user_id, self.discord_display_name)
        furniture = snapshot["displayed_furniture"]
        furniture_text = "、".join(furniture) if furniture else "沒有陳列家具"
        identity_context = (
            f"當前莊園主人就是系統設定的 bot manager，也是主君本人。{CHARACTER_NAME}對她熟悉、忠誠且格外溫柔，甚至可能做出親密舉動。"
            if is_bot_manager(self.user_id)
            else f"當前莊園主人不是 bot manager，也不是主君。{CHARACTER_NAME}以友善、有禮的騎士態度作客，但不使用專屬親密稱呼，也不得做出親密舉動。"
        )

        user_message = (
            f"莊園主人暱稱：{snapshot['nickname']}。"
            f"當前頭銜：{snapshot['active_title'] or '無頭銜'}。"
            f"莊園名稱：{snapshot['estate_name']}。"
            f"房屋類型：{snapshot['house_name']}。"
            f"房屋狀態：{snapshot['house_description']}。"
            f"正在陳列的家具：{furniture_text}。"
            f"請描寫主人邀請{CHARACTER_NAME}前來作客的短場景。"
        )

        narration = await call_deepseek(
            interaction=interaction,
            user_message=user_message,
            task_instruction=(
                "嚴格使用提供的莊園資料。將所有陳列家具自然寫進場景，"
                f"但不要逐條清點；保持第二人稱玩家、第三人稱{CHARACTER_NAME}。"
            ),
            max_tokens=700,
            temperature=0.82,
            use_identity_note=False,
            extra_context=identity_context,
            system_prompt=ESTATE_VISIT_SYSTEM_PROMPT,
        )
        event_text = resolve_visit_event(self.user_id)

        await interaction.followup.send(
            f"**{snapshot['estate_name']}｜邀請{CHARACTER_NAME}作客**\n\n"
            f"{narration}\n\n"
            f"**做客小插曲**\n{event_text}",
        )
