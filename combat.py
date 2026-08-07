import random
from typing import Optional

import discord

from ai import call_deepseek, is_bot_manager
from config import (
    ACCESSORY_SHOP,
    ARMOR_SHOP,
    BASE_PLAYER_HP,
    BASE_PLAYER_MP,
    MAGIC_SHOP,
    CHARACTER_BASE_HP,
    CHARACTER_NAME,
    CHARACTER_WEAPON,
    TEMP_RATE_BONUS_CAP,
    TEMP_STAT_BONUS_CAP,
    WEAPON_SHOP,
)
from economy import (
    consume_item_from_user,
    item_data,
    owned_combat_items,
    owned_spells,
)


SPAR_NARRATOR_SYSTEM_PROMPT = f"""
你是低魔架空中世紀世界觀中的切磋旁白，不是{CHARACTER_NAME}本人。
你的任務是描寫{CHARACTER_NAME}與當前使用者在德・沃雷爾家族訓練場中的友好演武。

基本規則：
- 描寫玩家時使用第二人稱「你」；描寫{CHARACTER_NAME}時使用第三人稱「{CHARACTER_NAME}」或「他」。
- 這是遊戲旁白，不是{CHARACTER_NAME}直接說話；不要寫成第一人稱自述。
- 判定、HP、MP、命中、閃避、道具效果與勝負全部由程式提供，必須遵守。
- 不得自行增加傷害、回血、魔力、額外攻擊、狀態或勝負反轉。
- 不要提及概率、隱藏數值或判定公式。
- 這是訓練場上的演武，不描寫血腥重傷。
- 使用魔法時維持低魔世界觀，不要寫成大規模毀滅法術。
- 使用道具的回合若沒有玩家攻擊，不能擅自補上一擊。
- 不要替玩家寫台詞。{CHARACTER_NAME}可以有一兩句簡短台詞。
- 輸出自然中文，3 到 5 句，不使用 emoji。
""".strip()


BOT_MANAGER_SPAR_CONTEXT = f"""
當前切磋對象是系統設定的 bot manager，也是{CHARACTER_NAME}的主君本人。主君身體纖弱，照理說不可能真正與{CHARACTER_NAME}正面對抗。
即使程式判定主君擊中或獲勝，也應理解為{CHARACTER_NAME}刻意控制節奏、放慢攻勢、讓出破綻，
或以教學方式引導她完成漂亮的一擊。不得改變任何數值或勝負。
如果{CHARACTER_NAME}說話，可以稱呼她為「我的主君」。
""".strip()


REGULAR_PLAYER_SPAR_CONTEXT = f"""
當前切磋對象不是 bot manager，也不是{CHARACTER_NAME}的主君。按正常訓練場演武描寫，不要假設{CHARACTER_NAME}放水，
也不要把對主君的專屬偏愛、親密稱呼或守護方式投射到對方身上。
""".strip()


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def percent(value: float) -> str:
    return f"{int(round(value * 100))}%"


def set_all_items_disabled(view: discord.ui.View, disabled: bool) -> None:
    for item in view.children:
        if hasattr(item, "disabled"):
            item.disabled = disabled


async def narrate_combat_round(
    interaction: discord.Interaction,
    *,
    round_no: int,
    action_label: str,
    summary: str,
    weapon: str,
    armor: str,
    accessory: Optional[str],
    player_hp: int,
    player_max_hp: int,
    player_mp: int,
    player_max_mp: int,
    character_hp: int,
) -> str:
    user_message = (
        f"第 {round_no} 回合。"
        f"玩家行動：{action_label}。"
        f"玩家武器：{weapon}；護甲：{armor}；掛件：{accessory or '無'}。"
        f"判定摘要：{summary}。"
        f"回合結束狀態：玩家 HP {player_hp}/{player_max_hp}，"
        f"MP {player_mp}/{player_max_mp}；{CHARACTER_NAME} HP {character_hp}/{CHARACTER_BASE_HP}。"
        "請只根據以上既定結果描寫本回合。"
    )
    context = BOT_MANAGER_SPAR_CONTEXT if is_bot_manager(interaction.user.id) else REGULAR_PLAYER_SPAR_CONTEXT
    return await call_deepseek(
        interaction=interaction,
        user_message=user_message,
        task_instruction=(
            f"嚴格遵守判定摘要。玩家使用第二人稱，{CHARACTER_NAME}使用第三人稱。"
            f"若玩家使用道具，重點描寫短暫調整與{CHARACTER_NAME}隨後的攻勢；"
            "若玩家使用魔法，必須自然呈現該魔法，但不得增加額外效果。"
        ),
        max_tokens=650,
        temperature=0.82,
        use_identity_note=False,
        extra_context=context,
        system_prompt=SPAR_NARRATOR_SYSTEM_PROMPT,
    )


class AttackSelect(discord.ui.Select):
    def __init__(self, battle: "SparView"):
        self.battle = battle
        options = [
            discord.SelectOption(
                label=f"物理攻擊｜{battle.weapon}",
                value="physical",
                description=(
                    f"攻擊 {percent(battle.physical_hit_rate())}；"
                    f"{CHARACTER_NAME}閃避 {percent(battle.physical_enemy_dodge_rate())}"
                )[:100],
            )
        ]

        for spell in owned_spells(battle.user_id)[:24]:
            data = MAGIC_SHOP.get(spell)
            if not data:
                continue
            cost = int(data.get("mp_cost", 0))
            options.append(
                discord.SelectOption(
                    label=f"{spell}｜{cost} MP",
                    value=f"spell:{spell}",
                    description=(
                        f"攻擊 {percent(battle.magic_hit_rate(spell))}；"
                        f"{CHARACTER_NAME}閃避 {percent(battle.magic_enemy_dodge_rate(spell))}"
                    )[:100],
                )
            )

        super().__init__(
            placeholder="選擇物理攻擊或已學會的魔法",
            min_values=1,
            max_values=1,
            options=options,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.battle.user_id:
            await interaction.response.send_message("這不是你的切磋選單。", ephemeral=True)
            return
        if self.battle.finished:
            await interaction.response.edit_message(content="這場切磋已經結束。", view=None)
            return
        if self.battle.processing:
            await interaction.response.send_message("上一個行動仍在結算。", ephemeral=True)
            return

        selection = self.values[0]
        # Acknowledge the selection without creating another Discord message.
        # The main battle message is edited in place during resolution.
        await interaction.response.defer()
        await self.battle.resolve_attack(interaction, selection)


class CombatItemSelect(discord.ui.Select):
    def __init__(self, battle: "SparView", items: list[tuple[str, int, dict]]):
        self.battle = battle
        options = [
            discord.SelectOption(
                label=f"{name} ×{quantity}",
                value=name,
                description=str(data.get("description", ""))[:100],
            )
            for name, quantity, data in items[:25]
        ]
        super().__init__(
            placeholder="選擇要使用的消耗品",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.battle.user_id:
            await interaction.response.send_message("這不是你的道具選單。", ephemeral=True)
            return
        if self.battle.finished:
            await interaction.response.edit_message(content="這場切磋已經結束。", view=None)
            return
        if self.battle.processing:
            await interaction.response.send_message("上一個行動仍在結算。", ephemeral=True)
            return

        item = self.values[0]
        await interaction.response.edit_message(content="道具已選擇，正在結算……", view=None)
        await self.battle.resolve_item(interaction, item)


class CombatItemView(discord.ui.View):
    def __init__(self, battle: "SparView", items: list[tuple[str, int, dict]]):
        super().__init__(timeout=90)
        self.add_item(CombatItemSelect(battle, items))


class SparView(discord.ui.View):
    def __init__(
        self,
        user_id: int,
        *,
        weapon: str,
        armor: str,
        accessory: Optional[str],
    ):
        super().__init__(timeout=900)
        self.user_id = user_id
        self.weapon = weapon
        self.armor = armor
        self.accessory = accessory
        self.message: Optional[discord.Message] = None

        self.weapon_stats = WEAPON_SHOP.get(weapon, WEAPON_SHOP["木劍"])
        self.armor_stats = ARMOR_SHOP.get(armor, ARMOR_SHOP["練習護具"])
        self.accessory_stats = ACCESSORY_SHOP.get(accessory, {}) if accessory else {}

        self.base_max_hp = max(
            1,
            BASE_PLAYER_HP + int(self.accessory_stats.get("max_hp_delta", 0)),
        )
        self.base_max_mp = max(
            1,
            BASE_PLAYER_MP + int(self.accessory_stats.get("max_mp_delta", 0)),
        )
        self.temp_max_hp_bonus = 0
        self.temp_max_mp_bonus = 0
        self.temp_attack_bonus = 0.0
        self.temp_dodge_bonus = 0.0

        self.player_hp = self.base_max_hp
        self.player_mp = self.base_max_mp
        self.character_hp = CHARACTER_BASE_HP

        self.round_no = 0
        self.log: list[str] = []
        self.processing = False
        self.finished = False

        # Keep attack selection on the main battle message instead of opening
        # a new ephemeral message every round.
        self.add_item(AttackSelect(self))

    def refresh_attack_select(self) -> None:
        """Rebuild the attack menu so displayed rates and selection state stay current."""
        for child in list(self.children):
            if isinstance(child, AttackSelect):
                self.remove_item(child)

        attack_select = AttackSelect(self)
        attack_select.disabled = self.processing or self.finished
        self.add_item(attack_select)

    @property
    def player_max_hp(self) -> int:
        return self.base_max_hp + self.temp_max_hp_bonus

    @property
    def player_max_mp(self) -> int:
        return self.base_max_mp + self.temp_max_mp_bonus

    def physical_hit_rate(self) -> float:
        return clamp(
            float(self.weapon_stats.get("hit_rate", 0.5))
            + float(self.accessory_stats.get("player_hit_bonus", 0.0))
            + float(self.accessory_stats.get("physical_hit_bonus", 0.0))
            + self.temp_attack_bonus,
            0.0,
            0.98,
        )

    def physical_enemy_dodge_rate(self) -> float:
        return clamp(
            float(self.weapon_stats.get("enemy_dodge", 0.5))
            + float(self.accessory_stats.get("enemy_dodge_bonus", 0.0)),
            0.0,
            0.95,
        )

    def magic_hit_rate(self, spell: str) -> float:
        data = MAGIC_SHOP.get(spell, {})
        return clamp(
            float(data.get("hit_rate", 0.5))
            + float(self.accessory_stats.get("player_hit_bonus", 0.0))
            + float(self.accessory_stats.get("magic_hit_bonus", 0.0))
            + self.temp_attack_bonus,
            0.0,
            0.98,
        )

    def magic_enemy_dodge_rate(self, spell: str) -> float:
        data = MAGIC_SHOP.get(spell, {})
        return clamp(
            float(data.get("enemy_dodge", 0.5))
            + float(self.accessory_stats.get("enemy_dodge_bonus", 0.0)),
            0.0,
            0.95,
        )

    def character_hit_rate(self) -> float:
        return clamp(
            float(self.armor_stats.get("character_hit_rate", 0.8))
            + float(self.accessory_stats.get("character_hit_bonus", 0.0)),
            0.05,
            0.98,
        )

    def player_dodge_rate(self) -> float:
        return clamp(
            float(self.armor_stats.get("player_dodge_rate", 0.2))
            + float(self.accessory_stats.get("player_dodge_bonus", 0.0))
            + self.temp_dodge_bonus,
            0.0,
            0.80,
        )

    def bind_message(self, message: discord.Message) -> None:
        self.message = message

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "這不是你的切磋。請使用 `/spar` 開始自己的對局。",
                ephemeral=True,
            )
            return False
        return True

    def render(self, note: str = "從下方選單選擇物理攻擊或魔法；也可以使用道具或投降。") -> str:
        recent = (
            "\n\n".join(self.log[-4:])
            if self.log
            else (
                f"訓練場已經清空。{CHARACTER_NAME}握著{CHARACTER_WEAPON}站在對面，"
                "將第一步留給你。"
            )
        )
        learned = owned_spells(self.user_id)
        spell_text = "、".join(
            f"{name}({int(MAGIC_SHOP[name]['mp_cost'])}MP)"
            for name in learned
            if name in MAGIC_SHOP
        ) or "尚未學會魔法"

        buff_parts = []
        if self.temp_max_hp_bonus:
            buff_parts.append(f"臨時 HP 上限 +{self.temp_max_hp_bonus}")
        if self.temp_max_mp_bonus:
            buff_parts.append(f"臨時 MP 上限 +{self.temp_max_mp_bonus}")
        if self.temp_attack_bonus:
            buff_parts.append(f"攻擊 +{percent(self.temp_attack_bonus)}")
        if self.temp_dodge_bonus:
            buff_parts.append(f"閃避 +{percent(self.temp_dodge_bonus)}")
        buff_text = "｜".join(buff_parts) if buff_parts else "無"

        return (
            f"**與{CHARACTER_NAME}切磋**\n"
            f"武器：**{self.weapon}**｜攻擊 {percent(self.physical_hit_rate())}｜"
            f"{CHARACTER_NAME}閃避 {percent(self.physical_enemy_dodge_rate())}\n"
            f"護甲：**{self.armor}**｜{CHARACTER_NAME}攻擊 {percent(self.character_hit_rate())}｜"
            f"你的閃避 {percent(self.player_dodge_rate())}\n"
            f"掛件：**{self.accessory or '無'}**｜臨時效果：{buff_text}\n"
            f"魔法：{spell_text}\n"
            f"你的 HP：**{self.player_hp}/{self.player_max_hp}**｜"
            f"MP：**{self.player_mp}/{self.player_max_mp}**｜"
            f"{CHARACTER_NAME} HP：**{self.character_hp}/{CHARACTER_BASE_HP}**\n"
            "所有有效命中均造成 **1 HP**；使用道具會消耗本回合行動。\n"
            "顯示最近 4 個回合，更早的戰況會自動收起。\n\n"
            f"{recent}\n\n{note}"
        )

    async def edit_main(self, note: str) -> None:
        if self.message is not None:
            await self.message.edit(content=self.render(note), view=self)

    def resolve_character_attack(self, parts: list[str]) -> None:
        if self.character_hp <= 0 or self.player_hp <= 0:
            return

        attack_success = random.random() < self.character_hit_rate()
        dodge_success = random.random() < self.player_dodge_rate()

        if not attack_success:
            parts.append(f"{CHARACTER_NAME}攻擊失敗")
        elif dodge_success:
            parts.append(f"{CHARACTER_NAME}攻擊成功，但你閃避成功，未造成傷害")
        else:
            self.player_hp = max(0, self.player_hp - 1)
            parts.append(f"{CHARACTER_NAME}攻擊成功，你閃避失敗，你 -1 HP")

    def finish_note(self) -> Optional[str]:
        if self.player_hp > 0 and self.character_hp > 0:
            return None

        self.finished = True
        self.refresh_attack_select()
        set_all_items_disabled(self, True)
        self.stop()

        if self.player_hp <= 0 and self.character_hp <= 0:
            return f"雙方同時力竭，這場切磋算平局。{CHARACTER_NAME}會先收劍，再確認你有沒有站穩。"
        if self.character_hp <= 0:
            return f"你贏了。{CHARACTER_NAME}會承認這一擊很漂亮。"
        return f"{CHARACTER_NAME}贏了。他收起劍鋒，伸手把你拉回安全的位置。"

    async def resolve_attack(
        self,
        interaction: discord.Interaction,
        selection: str,
    ) -> None:
        if self.finished:
            await interaction.followup.send("這場切磋已經結束。", ephemeral=True)
            return
        if self.processing:
            await interaction.followup.send("上一個行動仍在結算。", ephemeral=True)
            return

        action_label: str
        hit_rate: float
        enemy_dodge_rate: float

        if selection == "physical":
            action_label = f"使用{self.weapon}進行物理攻擊"
            hit_rate = self.physical_hit_rate()
            enemy_dodge_rate = self.physical_enemy_dodge_rate()
        elif selection.startswith("spell:"):
            spell = selection.split(":", 1)[1]
            data = MAGIC_SHOP.get(spell)
            if data is None or spell not in owned_spells(self.user_id):
                await interaction.followup.send("這項魔法目前不在你的法術列表裡。", ephemeral=True)
                self.refresh_attack_select()
                await self.edit_main("請重新選擇本回合的攻擊方式。")
                return
            cost = int(data.get("mp_cost", 0))
            if self.player_mp < cost:
                await interaction.followup.send(
                    f"MP 不足。**{spell}** 需要 {cost} MP，你目前只有 {self.player_mp} MP。",
                    ephemeral=True,
                )
                self.refresh_attack_select()
                await self.edit_main("MP 不足；請改用物理攻擊或選擇其他魔法。")
                return
            self.player_mp -= cost
            action_label = f"施放{spell}（消耗 {cost} MP）"
            hit_rate = self.magic_hit_rate(spell)
            enemy_dodge_rate = self.magic_enemy_dodge_rate(spell)
        else:
            await interaction.followup.send("無法辨識這個攻擊選項。", ephemeral=True)
            self.refresh_attack_select()
            await self.edit_main("請重新選擇本回合的攻擊方式。")
            return

        self.processing = True
        set_all_items_disabled(self, True)
        await self.edit_main(f"{CHARACTER_NAME}正在整理這一回合的交鋒，請稍等片刻。")

        self.round_no += 1
        parts: list[str] = []

        player_attack = random.random() < hit_rate
        character_dodge = random.random() < enemy_dodge_rate

        if not player_attack:
            parts.append(f"你以「{action_label}」發動攻勢，但攻擊失敗")
        elif character_dodge:
            parts.append(
                f"你以「{action_label}」攻擊成功，但{CHARACTER_NAME}閃避成功，未造成傷害"
            )
        else:
            self.character_hp = max(0, self.character_hp - 1)
            parts.append(
                f"你以「{action_label}」攻擊成功，{CHARACTER_NAME}閃避失敗，"
                f"{CHARACTER_NAME} -1 HP"
            )

        self.resolve_character_attack(parts)
        summary = "；".join(parts)

        narration = await narrate_combat_round(
            interaction,
            round_no=self.round_no,
            action_label=action_label,
            summary=summary,
            weapon=self.weapon,
            armor=self.armor,
            accessory=self.accessory,
            player_hp=self.player_hp,
            player_max_hp=self.player_max_hp,
            player_mp=self.player_mp,
            player_max_mp=self.player_max_mp,
            character_hp=self.character_hp,
        )
        self.log.append(f"**第 {self.round_no} 回合**｜{summary}\n{narration}")

        note = self.finish_note()
        if note is None:
            self.processing = False
            self.refresh_attack_select()
            set_all_items_disabled(self, False)
            note = "切磋繼續。從下方選單選擇下一個攻擊，或使用道具。"
        await self.edit_main(note)

    def apply_item_effect(self, item: str, effect: dict) -> tuple[bool, str]:
        notes: list[str] = []

        max_hp_bonus = int(effect.get("max_hp_bonus", 0))
        if max_hp_bonus > 0 and self.temp_max_hp_bonus < TEMP_STAT_BONUS_CAP:
            actual = min(max_hp_bonus, TEMP_STAT_BONUS_CAP - self.temp_max_hp_bonus)
            self.temp_max_hp_bonus += actual
            notes.append(f"本場最大 HP +{actual}")

        max_mp_bonus = int(effect.get("max_mp_bonus", 0))
        if max_mp_bonus > 0 and self.temp_max_mp_bonus < TEMP_STAT_BONUS_CAP:
            actual = min(max_mp_bonus, TEMP_STAT_BONUS_CAP - self.temp_max_mp_bonus)
            self.temp_max_mp_bonus += actual
            notes.append(f"本場最大 MP +{actual}")

        heal_hp = int(effect.get("heal_hp", 0))
        if heal_hp > 0 and self.player_hp < self.player_max_hp:
            actual = min(heal_hp, self.player_max_hp - self.player_hp)
            self.player_hp += actual
            notes.append(f"恢復 {actual} HP")

        restore_mp = int(effect.get("restore_mp", 0))
        if restore_mp > 0 and self.player_mp < self.player_max_mp:
            actual = min(restore_mp, self.player_max_mp - self.player_mp)
            self.player_mp += actual
            notes.append(f"恢復 {actual} MP")

        attack_bonus = float(effect.get("attack_bonus", 0.0))
        if attack_bonus > 0 and self.temp_attack_bonus < TEMP_RATE_BONUS_CAP:
            actual = min(attack_bonus, TEMP_RATE_BONUS_CAP - self.temp_attack_bonus)
            self.temp_attack_bonus += actual
            notes.append(f"本場攻擊成功率 +{percent(actual)}")

        dodge_bonus = float(effect.get("dodge_bonus", 0.0))
        if dodge_bonus > 0 and self.temp_dodge_bonus < TEMP_RATE_BONUS_CAP:
            actual = min(dodge_bonus, TEMP_RATE_BONUS_CAP - self.temp_dodge_bonus)
            self.temp_dodge_bonus += actual
            notes.append(f"本場閃避成功率 +{percent(actual)}")

        if not notes:
            return False, f"**{item}** 現在無法產生有效效果，因此沒有被消耗。"
        return True, "、".join(notes)

    async def resolve_item(
        self,
        interaction: discord.Interaction,
        item: str,
    ) -> None:
        if self.finished:
            await interaction.followup.send("這場切磋已經結束。", ephemeral=True)
            return
        if self.processing:
            await interaction.followup.send("上一個行動仍在結算。", ephemeral=True)
            return

        data = item_data(item)
        if not data or data.get("kind") != "consumable":
            await interaction.followup.send("這件物品不能在切磋中使用。", ephemeral=True)
            return

        effect = dict(data.get("effect", {}))
        snapshot = (
            self.player_hp,
            self.player_mp,
            self.temp_max_hp_bonus,
            self.temp_max_mp_bonus,
            self.temp_attack_bonus,
            self.temp_dodge_bonus,
        )
        effective, effect_text = self.apply_item_effect(item, effect)
        if not effective:
            await interaction.followup.send(effect_text, ephemeral=True)
            return

        if not consume_item_from_user(self.user_id, item, 1):
            (
                self.player_hp,
                self.player_mp,
                self.temp_max_hp_bonus,
                self.temp_max_mp_bonus,
                self.temp_attack_bonus,
                self.temp_dodge_bonus,
            ) = snapshot
            await interaction.followup.send("物品袋裡已經沒有這件道具了。", ephemeral=True)
            return

        self.processing = True
        set_all_items_disabled(self, True)
        await self.edit_main(f"你正在使用 **{item}**，{CHARACTER_NAME}沒有停下這一回合的攻勢。")

        self.round_no += 1
        parts = [f"你使用「{item}」：{effect_text}"]
        self.resolve_character_attack(parts)
        summary = "；".join(parts)

        narration = await narrate_combat_round(
            interaction,
            round_no=self.round_no,
            action_label=f"使用道具{item}",
            summary=summary,
            weapon=self.weapon,
            armor=self.armor,
            accessory=self.accessory,
            player_hp=self.player_hp,
            player_max_hp=self.player_max_hp,
            player_mp=self.player_mp,
            player_max_mp=self.player_max_mp,
            character_hp=self.character_hp,
        )
        self.log.append(f"**第 {self.round_no} 回合**｜{summary}\n{narration}")

        note = self.finish_note()
        if note is None:
            self.processing = False
            self.refresh_attack_select()
            set_all_items_disabled(self, False)
            note = "道具已消耗。切磋繼續。"
        await self.edit_main(note)

    @discord.ui.button(
        label="使用道具",
        style=discord.ButtonStyle.primary,
        row=1,
    )
    async def use_item(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if self.processing:
            await interaction.response.send_message("上一個行動仍在結算。", ephemeral=True)
            return
        items = owned_combat_items(self.user_id)
        if not items:
            await interaction.response.send_message(
                "物品袋裡沒有可在戰鬥中使用的消耗品。",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            f"使用道具會消耗本回合行動，之後{CHARACTER_NAME}仍會進攻：",
            view=CombatItemView(self, items),
            ephemeral=True,
        )

    @discord.ui.button(
        label="投降",
        style=discord.ButtonStyle.secondary,
        row=1,
    )
    async def surrender(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        self.finished = True
        self.refresh_attack_select()
        set_all_items_disabled(self, True)
        self.stop()
        await interaction.response.edit_message(
            content=self.render(
                f"你放下武器。{CHARACTER_NAME}也立刻收劍，這場切磋到此為止。"
            ),
            view=self,
        )
