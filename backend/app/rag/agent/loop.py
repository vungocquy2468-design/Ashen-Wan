"""Vòng lặp agent: OpenAI tự quyết gọi công cụ nào, server chỉ chạy công cụ và giữ ngân sách.

    lượt 1..N-1: OpenAI chọn công cụ bất kỳ (kể cả final_answer để trả lời ngay)
    lượt N     : chỉ cho phép final_answer, nên hết ngân sách vẫn luôn có câu trả lời

Mỗi lượt là một lần gọi transport; retry có thể phát sinh thêm HTTP trong cùng lượt.
Ngân sách (số lượt, số công cụ mỗi lượt) nằm trong code, không
nằm trong prompt. OpenAI cần thấy lại nguyên văn output trước (reasoning, function_call) nên
vòng lặp gửi lại đúng những gì nhận được.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
import json
import logging
from pathlib import Path
from time import perf_counter
from typing import Any

from pydantic import ValidationError
from sqlalchemy.engine import Connection

from app.rag.agent.tools import (FINAL_ANSWER, TOOLS, Citation, Evidence, FinalAnswer,
                                 SourceTranslation, ToolContext, run_tool, tool_catalog)
from app.rag.generator import ModelError, Step, call_agent
from app.telemetry import current_metrics, event, measure

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "agent.md"
DECLARATIONS = [tool.declaration() for tool in TOOLS]
TOOL_NAMES = [tool.name for tool in TOOLS]


@dataclass
class AgentRun:
    final: FinalAnswer
    evidence: Evidence
    requests: int  # Số lượt điều phối; chưa cộng HTTP phát sinh do retry.
    steps: list[str] = field(default_factory=list)  # Trace: công cụ đã gọi, để đọc log/đánh giá.


@cache
def _prompt_template() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def agent_setup(connection: Connection, max_rounds: int) -> tuple[str, list[dict]]:
    available = tool_catalog(connection)
    return _prompt_template().format(max_rounds=max_rounds, catalog=available.prompt), available.declarations


def user_input(question: str, history: Sequence[Mapping[str, str]]) -> Step:
    payload = {"history": list(history), "question": question} if history else {"question": question}
    return {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}


def function_result(call: Step, result: Mapping[str, Any]) -> Step:
    return {"type": "function_call_output", "call_id": call["call_id"],
            "output": json.dumps(result, ensure_ascii=False)}


def _arguments(call: Step) -> dict[str, Any]:
    try:
        value = json.loads(call.get("arguments", "{}"))
        return value if isinstance(value, dict) else {}
    except (ValueError, TypeError):
        return {}


def _trace(call: Step) -> str:
    arguments = ", ".join(f"{key}={value!r}" for key, value in _arguments(call).items())
    return f"{call['name']}({arguments})"[:200]


def run_agent(ctx: ToolContext, question: str, history: Sequence[Mapping[str, str]], *,
              max_rounds: int, max_calls: int) -> AgentRun:
    if not 1 <= max_rounds <= 3:
        raise ValueError("max_rounds must be between 1 and 3")
    if metrics := current_metrics():
        metrics.agent_attempts += 1
    started, steps = perf_counter(), []
    prompt, declarations = agent_setup(ctx.connection, max_rounds)
    if ctx.restart_reason == "no_sources":
        prompt += ("\nFresh attempt after insufficient evidence. Change lookup strategy. For a named target "
                   "start with the name alone and omit uncertain filters. For a description use different "
                   "action or effect terms. Verify each requested part in the new results.")
    elif ctx.restart_reason == "invalid_citation":
        prompt += ("\nFresh attempt after citation validation failed. Retrieve each entity's own passage. "
                   "Copy the exact identifier and a short contiguous quote from that same passage.")
    inputs: list[Step] = [user_input(question, history)]
    # Scope references to this run. A restart has its own history and evidence.
    previous: dict[tuple[str, str], str] = {}
    for round_no in range(1, max_rounds + 1):
        last = round_no == max_rounds
        turn_prompt = prompt
        if round_no == 2 and not last:
            turn_prompt += (f"\nThis is turn 2. You have {len(ctx.evidence.items)} distinct passages and "
                            f"{len(ctx.evidence.stats)} stat records. Check each requested part against the "
                            "actual text, including conditions and both sides of any comparison. Call final_answer "
                            "now if covered. Otherwise look up only missing facts together now. "
                            "The next turn allows only final_answer.")
        if metrics := current_metrics():
            metrics.agent_rounds += 1
        with measure("llm_turn", round=round_no):
            reply = call_agent(turn_prompt, inputs, declarations, [FINAL_ANSWER] if last else TOOL_NAMES)
        inputs.extend(reply)
        calls = [step for step in reply if step.get("type") == "function_call"]
        if final := next((call for call in calls if call.get("name") == FINAL_ANSWER), None):
            steps.append(f"{FINAL_ANSWER}(status={_arguments(final).get('status')!r})")
            logger.info("Agent finished requests=%d ms=%d steps=%s", round_no,
                        (perf_counter() - started) * 1000, steps)
            return AgentRun(_final(final, round_no), ctx.evidence, round_no, steps)
        if not calls:
            _output_error("no_tool_call", round_no)
            raise ModelError("OpenAI returned no tool call")
        if last:
            _output_error("missing_final_answer", round_no)
            raise ModelError("Last turn must call final_answer")
        rounds_left = max_rounds - round_no
        executed = 0
        for call in calls:
            steps.append(_trace(call))
            arguments = _arguments(call)
            key = (call["name"], json.dumps(arguments, sort_keys=True))
            if key in previous:
                result = {"previous_call_id": previous[key], "hint": "Reuse the earlier evidence for this exact call."}
            elif executed < max_calls:
                executed += 1
                if metrics := current_metrics():
                    metrics.tool_calls += 1
                # Log only known tool names, never model-supplied arguments.
                tool_name = call["name"] if call["name"] in TOOL_NAMES else "unknown"
                with measure("tool", tool=tool_name, round=round_no):
                    result = run_tool(ctx, call["name"], arguments)
                ctx.evidence.shorten_ids(result)
                if result.get("evidence") and "error" not in result:
                    previous[key] = call["call_id"]
            else:
                result = {"error": f"Skipped: at most {max_calls} tool calls per turn"}
            inputs.append(function_result(call, {**result, "turns_left": rounds_left}))
    raise AssertionError("unreachable: the last turn only allows final_answer")


def _output_error(reason: str, round_no: int, **details: object) -> None:
    metrics = current_metrics()
    event("agent_output_error", status="error", reason=reason, round=round_no,
          model=metrics.last_model if metrics else None, **details)


def _error_field(location: tuple[str | int, ...]) -> str:
    # Extra keys are model-supplied data, so only schema field names may enter logs.
    if not location:
        return "$"
    field = location[0]
    if field not in FinalAnswer.model_fields:
        return "<extra>"
    path = [str(field)]
    if len(location) > 1:
        if field not in {"citations", "source_translations", "stat_ids"} or not isinstance(location[1], int):
            return f"{field}.<extra>"
        path.append(str(location[1]))
    if len(location) > 2:
        nested = {"citations": Citation, "source_translations": SourceTranslation}
        fields = nested[field].model_fields if field in nested else {}
        path.append(str(location[2]) if location[2] in fields else "<extra>")
    return ".".join(path)


def _final(call: Step, round_no: int) -> FinalAnswer:
    try:
        return FinalAnswer.model_validate_json(call.get("arguments") or "{}")
    except ValidationError as error:
        failures = error.errors(include_url=False, include_context=False, include_input=False)
        _output_error("invalid_final_answer", round_no, error_count=error.error_count(),
                      errors=[{"field": _error_field(item["loc"]), "type": item["type"]}
                              for item in failures[:20]])
        raise ModelError("OpenAI returned an invalid final answer") from None
