from __future__ import annotations
import json
from typing import Any, Protocol
from dataclasses import dataclass, field
from app.config import settings


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    finish_reason: str = "stop"


class LLMProvider(Protocol):
    async def chat(
        self, messages: list[dict], tools: list[dict] | None = None, model: str | None = None
    ) -> LLMResponse: ...


class OpenAIProvider:
    def __init__(self) -> None:
        import openai
        self.client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.default_model = "gpt-4o"

    async def chat(
        self, messages: list[dict], tools: list[dict] | None = None, model: str | None = None
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {"model": model or self.default_model, "messages": messages}
        if tools:
            kwargs["tools"] = [{"type": "function", "function": t} for t in tools]
        resp = await self.client.chat.completions.create(**kwargs)
        choice = resp.choices[0]
        tc: list[ToolCall] = []
        if choice.message.tool_calls:
            for c in choice.message.tool_calls:
                tc.append(ToolCall(
                    id=c.id,
                    name=c.function.name,
                    arguments=json.loads(c.function.arguments),
                ))
        return LLMResponse(
            content=choice.message.content,
            tool_calls=tc,
            usage={"prompt": resp.usage.prompt_tokens, "completion": resp.usage.completion_tokens},
            finish_reason=choice.finish_reason or "stop",
        )


class AnthropicProvider:
    def __init__(self) -> None:
        import anthropic
        self.client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.default_model = "claude-sonnet-4-20250514"

    async def chat(
        self, messages: list[dict], tools: list[dict] | None = None, model: str | None = None
    ) -> LLMResponse:
        system = None
        chat_msgs = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            else:
                chat_msgs.append(m)

        kwargs: dict[str, Any] = {"model": model or self.default_model, "messages": chat_msgs, "max_tokens": 4096}
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = [
                {"name": t["name"], "description": t.get("description", ""), "input_schema": t["parameters"]}
                for t in tools
            ]

        resp = await self.client.messages.create(**kwargs)

        content_text = ""
        tc: list[ToolCall] = []
        for block in resp.content:
            if block.type == "text":
                content_text += block.text
            elif block.type == "tool_use":
                tc.append(ToolCall(id=block.id, name=block.name, arguments=block.input))

        return LLMResponse(
            content=content_text or None,
            tool_calls=tc,
            usage={"prompt": resp.usage.input_tokens, "completion": resp.usage.output_tokens},
            finish_reason=resp.stop_reason or "stop",
        )


def get_llm_provider() -> LLMProvider:
    if settings.LLM_PROVIDER == "anthropic":
        return AnthropicProvider()
    return OpenAIProvider()
