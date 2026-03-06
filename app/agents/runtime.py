from __future__ import annotations
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import LLMResponse, get_llm_provider
from app.agents.tools import execute_tool, get_tools, ToolDef
from app.models.audit import AuditLog
from app.models.approval import ApprovalRequest, ApprovalStatus


@dataclass
class AgentConfig:
    name: str
    system_prompt: str
    tools: list[str]
    max_turns: int = 10
    max_tokens: int = 50_000
    requires_approval: list[str] = field(default_factory=list)
    model: str | None = None


@dataclass
class AgentResult:
    output: str
    tool_calls_log: list[dict]
    tokens_used: int
    turns: int
    approval_requested: bool = False
    approval_id: str | None = None


class AgentRuntime:
    def __init__(self, config: AgentConfig, db: AsyncSession) -> None:
        self.config = config
        self.db = db
        self.llm = get_llm_provider()
        self.tool_defs = get_tools(config.tools)

    async def run(self, user_message: str, context: dict[str, Any] | None = None) -> AgentResult:
        messages: list[dict] = [
            {"role": "system", "content": self.config.system_prompt},
            {"role": "user", "content": user_message},
        ]
        if context:
            messages[1]["content"] += f"\n\nContext:\n```json\n{json.dumps(context, default=str)}\n```"

        tool_schemas = [t.to_json_schema() for t in self.tool_defs]
        tool_calls_log: list[dict] = []
        total_tokens = 0
        turn = 0

        while turn < self.config.max_turns and total_tokens < self.config.max_tokens:
            turn += 1
            resp: LLMResponse = await self.llm.chat(messages, tools=tool_schemas or None, model=self.config.model)
            total_tokens += resp.usage.get("prompt", 0) + resp.usage.get("completion", 0)

            if not resp.tool_calls:
                # Done — final text response
                await self._log_audit(user_message, resp.content or "", tool_calls_log, total_tokens)
                return AgentResult(
                    output=resp.content or "",
                    tool_calls_log=tool_calls_log,
                    tokens_used=total_tokens,
                    turns=turn,
                )

            # Process tool calls
            tool_results = []
            for tc in resp.tool_calls:
                # Check if approval required
                if tc.name in self.config.requires_approval:
                    approval = await self._request_approval(tc.name, tc.arguments)
                    await self._log_audit(user_message, f"Approval requested for {tc.name}", tool_calls_log, total_tokens)
                    return AgentResult(
                        output=f"Action '{tc.name}' requires approval. Approval ID: {approval.id}",
                        tool_calls_log=tool_calls_log,
                        tokens_used=total_tokens,
                        turns=turn,
                        approval_requested=True,
                        approval_id=str(approval.id),
                    )

                result = await execute_tool(tc.name, tc.arguments, db=self.db)
                result_str = json.dumps(result, default=str) if not isinstance(result, str) else result
                tool_calls_log.append({"tool": tc.name, "args": tc.arguments, "result_preview": result_str[:500]})
                tool_results.append({"tool_call_id": tc.id, "name": tc.name, "content": result_str})

            # Add assistant message with tool calls + tool results
            assistant_msg: dict[str, Any] = {"role": "assistant", "content": resp.content or ""}
            if resp.tool_calls:
                assistant_msg["tool_calls"] = [
                    {"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)}}
                    for tc in resp.tool_calls
                ]
            messages.append(assistant_msg)

            for tr in tool_results:
                messages.append({"role": "tool", "tool_call_id": tr["tool_call_id"], "content": tr["content"]})

        # Budget exceeded
        output = resp.content or "Agent stopped: budget exceeded."
        await self._log_audit(user_message, output, tool_calls_log, total_tokens)
        return AgentResult(output=output, tool_calls_log=tool_calls_log, tokens_used=total_tokens, turns=turn)

    async def _log_audit(self, input_summary: str, output_summary: str, tool_calls: list, tokens: int) -> None:
        log = AuditLog(
            agent_name=self.config.name,
            action="run",
            input_summary=input_summary[:1000],
            output_summary=output_summary[:2000],
            tool_calls=tool_calls,
            tokens_used=tokens,
        )
        self.db.add(log)
        await self.db.commit()

    async def _request_approval(self, action_type: str, payload: dict) -> ApprovalRequest:
        req = ApprovalRequest(
            agent_name=self.config.name,
            action_type=action_type,
            payload=payload,
            status=ApprovalStatus.pending,
        )
        self.db.add(req)
        await self.db.commit()
        await self.db.refresh(req)
        return req
