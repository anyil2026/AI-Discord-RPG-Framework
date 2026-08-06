import asyncio
from typing import Optional

import discord
from openai import OpenAI

from config import FEATURED_USER_ID, LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from prompts import CHARACTER_SYSTEM_PROMPT


llm_client = (
    OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
    if LLM_API_KEY
    else None
)


def is_featured_user(user_id: int) -> bool:
    """Return whether a Discord user matches the optional featured-user ID."""
    return FEATURED_USER_ID != 0 and user_id == FEATURED_USER_ID


def identity_note_for_user(interaction: discord.Interaction) -> str:
    """Provide role-scoped identity context without exposing private profile data."""
    display_name = interaction.user.display_name

    if is_featured_user(interaction.user.id):
        return (
            "Identity context: the current Discord user is the configured featured user. "
            "You may respond with greater familiarity, warmth, and protective concern, "
            "but do not invent personal facts or repeat an honorific in every reply."
        )

    return (
        f"Identity context: the current Discord user is {display_name!r}, an ordinary user. "
        "Be warm and courteous, but do not give them exclusive loyalty, romantic attention, "
        "or featured-user treatment."
    )


def trim_discord_message(text: Optional[str], limit: int = 1800) -> str:
    """Keep model output within a conservative Discord message limit."""
    if not text:
        return "The messenger returned without a usable reply."

    cleaned = text.strip()
    if not cleaned:
        return "The messenger returned with a blank page."

    if cleaned in {"...", "......", "."}:
        return "I heard you, but the reply came back too faint. Please try once more."

    if len(cleaned) <= limit:
        return cleaned

    return cleaned[: limit - 1] + "…"


async def call_llm(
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
    """Call an OpenAI-compatible chat-completions endpoint.

    `use_identity_note=False` is useful for third-person narration.
    `extra_context` can carry short-term conversation history.
    `system_prompt` allows feature-specific prompt routing.
    """
    if llm_client is None:
        return "The language-model client is not configured. Check LLM_API_KEY."

    active_system_prompt = CHARACTER_SYSTEM_PROMPT if system_prompt is None else system_prompt
    messages = [{"role": "system", "content": active_system_prompt}]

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
            llm_client.chat.completions.create,
            model=LLM_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body={"thinking": {"type": "disabled"}},
        )

        choice = completion.choices[0]
        print("LLM finish_reason:", choice.finish_reason)
        reply = getattr(choice.message, "content", None)
        return trim_discord_message(reply)

    except Exception as exc:
        print(f"LLM API error: {exc}")
        return "The messenger lost the road. Please try again in a moment."
