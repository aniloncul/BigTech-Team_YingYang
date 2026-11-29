from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import Any

from google import genai
from google.genai import types

from app.domain.ports import LLMStreamChunk, LLMStreamProvider, LLMUsageSnapshot


def _build_end_call_tool() -> types.Tool:
    decl = types.FunctionDeclaration(
        name="end_call",
        description=(
            "ONLY call this tool when the user explicitly says goodbye or clearly signals they are "
            "hanging up now. Never call it mid-conversation while the user is asking questions or reacting. "
            "Always speak a short natural in-character goodbye sentence out loud in the same turn."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "reason": types.Schema(
                    type=types.Type.STRING,
                    description="Short reason such as 'goodbye' or 'user_hanging_up'.",
                )
            },
        ),
    )
    return types.Tool(function_declarations=[decl])


class GeminiStreamProvider(LLMStreamProvider):
    """Streaming adapter around google-genai async client with ThinkingConfig & tool support."""

    def __init__(self, api_key: str) -> None:
        self._client = genai.Client(api_key=api_key)

    async def stream_reply(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str,
        thinking_budget: int = 0,
        enable_end_call_tool: bool = True,
    ) -> AsyncIterator[LLMStreamChunk]:
        contents: list[types.Content] = []
        for msg in messages:
            role = "model" if msg.get("role") == "assistant" else "user"
            text = msg.get("content", "")
            if text:
                contents.append(
                    types.Content(role=role, parts=[types.Part.from_text(text=text)])
                )

        config_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": 0.85,
            "max_output_tokens": 128,
        }
        if model.startswith("gemini-4"):
            config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="LOW")
            config_kwargs["max_output_tokens"] = 512
        elif model.startswith("gemini-3"):
            config_kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_level="MINIMAL" if thinking_budget <= 0 else "LOW"
            )
        else:
            config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)
        if enable_end_call_tool:
            config_kwargs["tools"] = [_build_end_call_tool()]

        config = types.GenerateContentConfig(**config_kwargs)

        start_ns = time.monotonic_ns()
        first_output_ns: int | None = None
        last_usage = LLMUsageSnapshot()

        stream = await self._client.aio.models.generate_content_stream(
            model=model,
            contents=contents,
            config=config,
        )

        async for chunk in stream:
            if getattr(chunk, "usage_metadata", None) is not None:
                um = chunk.usage_metadata
                last_usage.input_tokens = int(getattr(um, "prompt_token_count", 0) or 0)
                last_usage.cached_tokens = int(getattr(um, "cached_content_token_count", 0) or 0)
                last_usage.output_tokens = int(getattr(um, "candidates_token_count", 0) or 0)
                last_usage.thoughts_tokens = int(getattr(um, "thoughts_token_count", 0) or 0)

            tool_name: str | None = None
            tool_args: dict[str, Any] = {}
            text_delta = ""

            candidates = getattr(chunk, "candidates", None) or []
            if candidates and getattr(candidates[0], "content", None):
                for part in candidates[0].content.parts or []:
                    if getattr(part, "thought", False):
                        continue
                    if getattr(part, "function_call", None):
                        fc = part.function_call
                        tool_name = getattr(fc, "name", None)
                        tool_args = dict(getattr(fc, "args", {}) or {})
                    elif getattr(part, "text", None):
                        text_delta += str(part.text)
            elif getattr(chunk, "text", None):
                text_delta = str(chunk.text)

            if (text_delta or tool_name) and first_output_ns is None:
                first_output_ns = time.monotonic_ns()
                if thinking_budget > 0 or last_usage.thoughts_tokens > 0:
                    last_usage.thinking_ms = round(
                        (first_output_ns - start_ns) / 1_000_000.0, 3
                    )

            if text_delta or tool_name:
                yield LLMStreamChunk(
                    text_delta=text_delta,
                    tool_call_name=tool_name,
                    tool_call_args=tool_args,
                    is_final=False,
                )

        yield LLMStreamChunk(is_final=True, usage=last_usage)

    async def generate_preview_script(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        """Generate a short persona-tailored preview utterance using Gemini Interactions API."""
        interaction = await self._client.aio.interactions.create(
            model=model,
            input=user_prompt,
            system_instruction=system_prompt,
            store=False,
            generation_config={
                "temperature": 0.9,
                "max_output_tokens": 96,
            },
        )
        return (getattr(interaction, "output_text", None) or "").strip()

    async def generate_motivation_suggestion(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
    ) -> str:
        """Generate a fresh caller motivation/direction using Gemini Interactions API."""
        interaction = await self._client.aio.interactions.create(
            model=model,
            input=user_prompt,
            system_instruction=system_prompt,
            store=False,
            generation_config={
                "temperature": 0.95,
                "max_output_tokens": 220,
            },
        )
        return (getattr(interaction, "output_text", None) or "").strip()
