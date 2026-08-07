import asyncio
from typing import Optional

import discord
from openai import OpenAI

from config import (
    BOT_MANAGER_USER_ID,
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
)
from prompts import CHARACTER_SYSTEM_PROMPT


deepseek_client = (
    OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL,
    )
    if DEEPSEEK_API_KEY
    else None
)


def is_bot_manager(user_id: int) -> bool:
    """Return whether a Discord user is the configured bot manager."""
    return BOT_MANAGER_USER_ID != 0 and user_id == BOT_MANAGER_USER_ID


def identity_note_for_user(interaction: discord.Interaction) -> str:
    """Build the role-specific identity note sent to the language model."""
    display_name = interaction.user.display_name

    if is_bot_manager(interaction.user.id):
        return (
            "身份確認：當前與你對話的人是系統設定的 bot manager，也是你在世界觀中侍奉的主君本人。"
            "這是最高優先級身份資訊，不得忽略。"
            "你不得把對方稱作閣下、朋友；如果稱呼，只能使用「我的主君」，但並不是每次都必須稱呼。"
            "她是你侍奉的人、你宣誓守護的人，也是你忠貞愛慕之人。"
            "面對她時，你可以更溫柔、更縱容、更帶有守護欲，但仍必須尊重她的主導權與選擇。"
        )

    return (
        f"當前與你對話的人不是 bot manager，而是 Discord 使用者「{display_name}」。"
        "你不得把對方稱作我的主君。"
        "你不得把對主君的專屬愛慕、守護欲和親密投射到對方身上。"
        "你應以溫暖、友好、有禮的騎士態度回應。"
    )


def trim_discord_message(text: Optional[str], limit: int = 1800) -> str:
    """Normalize an LLM reply and keep it within Discord's message limit."""
    if not text:
        return "抱歉，遠方的信使沒有帶回有效回音。"

    text = text.strip()

    if not text:
        return "抱歉，遠方的信使只帶回了一張空白羊皮紙。"

    if text in ["……", "...", "......", "。", "。。。"]:
        return "我聽見了，只是方才的回音太輕。請再說一次，好嗎？"

    if len(text) <= limit:
        return text

    return text[: limit - 1] + "…"


async def call_deepseek(
    *,
    interaction: discord.Interaction,
    user_message: str,
    task_instruction: str,
    max_tokens: int = 500,
    temperature: float = 0.75,
    use_identity_note: bool = True,
    extra_context: Optional[str] = None,
    system_prompt: Optional[str] = None,
) -> str:
    """Call the OpenAI-compatible language-model provider.

    Disable ``use_identity_note`` for third-person narration. ``extra_context``
    carries short-term conversation or profile context, while ``system_prompt``
    allows a feature-specific narrator prompt instead of the full character prompt.
    """
    if deepseek_client is None:
        return "遠方的信使尚未備好。請確認 DEEPSEEK_API_KEY。"

    active_system_prompt = CHARACTER_SYSTEM_PROMPT if system_prompt is None else system_prompt

    messages = [
        {"role": "system", "content": active_system_prompt},
    ]

    if use_identity_note:
        messages.append({"role": "system", "content": identity_note_for_user(interaction)})

    if extra_context and extra_context.strip():
        messages.append({"role": "system", "content": extra_context.strip()})

    messages.extend(
        [
            {"role": "system", "content": task_instruction},
            {"role": "user", "content": user_message},
        ]
    )

    try:
        completion = await asyncio.to_thread(
            deepseek_client.chat.completions.create,
            model=DEEPSEEK_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body={"thinking": {"type": "disabled"}},
        )

        choice = completion.choices[0]
        print("DeepSeek finish_reason:", choice.finish_reason)

        reply = getattr(choice.message, "content", None)
        return trim_discord_message(reply)

    except Exception as exc:
        print(f"DeepSeek API error: {exc}")
        return "遠方的信使在路上迷失了。稍後再試，好嗎？"
