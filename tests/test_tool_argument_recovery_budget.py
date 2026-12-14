"""Rejected tool arguments have their own small recovery budget.

The argument gate keeps an oversized or degenerate call from running, but a
model that answers each rejection with another malformed variant would
otherwise be re-prompted (and re-billed for the whole prompt) until the
run-wide step limit. After ``max_consecutive_tool_argument_rejections``
rejected steps in a row for one tool, that tool is withheld and the model gets
exactly one text-only completion.
"""

from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from typing import Any

from shipit_agent import Agent
from shipit_agent.core.models import ToolCall
from shipit_agent.llms.base import LLMResponse
from shipit_agent.tools.base import ToolOutput

EXHAUSTED = "tool_argument_recovery_exhausted"


class RecordingTool:
    description = "Search a corpus"
    prompt_instructions = ""

    def __init__(self, name: str = "search") -> None:
        self.name = name
        self.calls: list[dict] = []

    def schema(self):
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        }

    def run(self, context, **kwargs):
        self.calls.append(kwargs)
        return ToolOutput(text="result")


def _degenerate(variant: int) -> str:
    """A different pathologically repetitive argument on every attempt."""
    return " ".join([f"expand search plan variant {variant} again"] * 40)


class ScriptedLLM:
    """Plays ``script`` one step at a time; answers in text when offered no tools.

    Each script entry is a list of ``(tool, arguments)`` calls. Every call
    gets a fresh provider id, as real providers do on each retry.
    """

    model = "test-model"

    def __init__(self, script, *, answer: str = "I could not run the search.") -> None:
        self.script = script
        self.answer = answer
        self.calls = 0
        self.tool_steps = 0

    def complete(self, *, tools=None, **_: Any) -> LLMResponse:
        self.calls += 1
        if not tools:
            return LLMResponse(content=self.answer)
        if callable(self.script):
            step = self.script(self.tool_steps)
        else:
            step = (
                self.script[self.tool_steps]
                if self.tool_steps < len(self.script)
                else None
            )
        self.tool_steps += 1
        if step is None:
            return LLMResponse(content=self.answer)
        return LLMResponse(
            tool_calls=[
                ToolCall(id=f"provider_{self.calls}_{i}", name=name, arguments=args)
                for i, (name, args) in enumerate(step)
            ]
        )


def _endless(tool: str = "search"):
    return lambda n: [(tool, {"query": _degenerate(n)})]


def _agent(llm, tools, **kwargs) -> Agent:
    kwargs.setdefault("max_iterations", 10)
    return Agent(llm=llm, tools=tools, auto_use_skills=False, **kwargs)


def _types(result) -> list[str]:
    return [event.type for event in result.events]


def test_endless_malformed_variants_stop_within_the_budget() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(_endless())

    result = _agent(llm, [tool]).run("search for Akira")

    assert tool.calls == []
    # Two rejected steps, then exactly one text-only completion.
    assert llm.calls == 3
    exhausted = [e for e in result.events if e.type == EXHAUSTED]
    assert len(exhausted) == 1
    assert exhausted[0].payload["tool"] == "search"
    assert exhausted[0].payload["rejections"] == 2
    assert result.output == "I could not run the search."
    assert not result.metadata.get("gave_up")
    summary = result.metadata["run_summary"]
    assert summary["tool_argument_rejections"] == 2
    assert summary["tool_argument_recovery_exhausted"] == 1
    assert summary["tool_calls"] == 0


def test_history_stays_structurally_valid_after_exhaustion() -> None:
    llm = ScriptedLLM(_endless())

    result = _agent(llm, [RecordingTool()]).run("search for Akira")

    call_ids = [
        call.id for message in result.messages for call in (message.tool_calls or [])
    ]
    answered = {
        message.tool_call_id for message in result.messages if message.role == "tool"
    }
    assert call_ids and set(call_ids) <= answered


def test_a_model_that_keeps_calling_on_the_text_step_still_stops() -> None:
    class AlwaysCalls(ScriptedLLM):
        def complete(self, *, tools=None, **kwargs: Any) -> LLMResponse:
            self.calls += 1
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id=f"provider_{self.calls}",
                        name="search",
                        arguments={"query": _degenerate(self.calls)},
                    )
                ]
            )

    tool = RecordingTool()
    llm = AlwaysCalls(None)

    result = _agent(llm, [tool]).run("search for Akira")

    assert tool.calls == []
    assert llm.calls == 3
    assert _types(result).count(EXHAUSTED) == 1


def test_one_bad_attempt_then_a_valid_call_recovers() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(
        [
            [("search", {"query": _degenerate(0)})],
            [("search", {"query": "Akira ransomware"})],
        ],
        answer="Found it.",
    )

    result = _agent(llm, [tool]).run("search for Akira")

    assert tool.calls == [{"query": "Akira ransomware"}]
    assert result.output == "Found it."
    assert EXHAUSTED not in _types(result)


def test_a_valid_call_resets_the_consecutive_count() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(
        [
            [("search", {"query": _degenerate(0)})],
            [("search", {"query": "Akira ransomware"})],
            [("search", {"query": _degenerate(1)})],
            [("search", {"query": "Akira victims"})],
        ],
        answer="Found it.",
    )

    result = _agent(llm, [tool]).run("search for Akira")

    assert tool.calls == [{"query": "Akira ransomware"}, {"query": "Akira victims"}]
    assert EXHAUSTED not in _types(result)


def test_a_step_that_skips_the_tool_breaks_the_run_of_rejections() -> None:
    search, lookup = RecordingTool("search"), RecordingTool("lookup")
    llm = ScriptedLLM(
        [
            [("search", {"query": _degenerate(0)})],
            [("lookup", {"query": "Akira"})],
            [("search", {"query": _degenerate(1)})],
            [("search", {"query": "Akira ransomware"})],
        ],
        answer="Found it.",
    )

    result = _agent(llm, [search, lookup]).run("search for Akira")

    # The two search rejections were not in a row, so search stays available.
    assert EXHAUSTED not in _types(result)
    assert search.calls == [{"query": "Akira ransomware"}]
    assert result.output == "Found it."


def test_a_text_only_step_breaks_the_run_of_rejections() -> None:
    tool = RecordingTool()
    replies = iter(
        [
            LLMResponse(tool_calls=[ToolCall(id="c1", name="search", arguments={"query": _degenerate(0)})]),
            LLMResponse(content="I found `search` and now I will call"),  # a stall
            LLMResponse(tool_calls=[ToolCall(id="c3", name="search", arguments={"query": _degenerate(1)})]),
            LLMResponse(tool_calls=[ToolCall(id="c4", name="search", arguments={"query": "Akira"})]),
            LLMResponse(content="Found it."),
        ]
    )

    class Sequenced:
        model = "test-model"

        def complete(self, **_: Any) -> LLMResponse:
            return next(replies, LLMResponse(content="Done."))

    result = _agent(Sequenced(), [tool]).run("search for Akira")

    # The nudged text step called no tool, so the rejections were not in a row.
    assert EXHAUSTED not in _types(result)
    assert tool.calls == [{"query": "Akira"}]
    assert result.output == "Found it."


def test_different_tools_have_independent_budgets() -> None:
    search, lookup = RecordingTool("search"), RecordingTool("lookup")
    llm = ScriptedLLM(
        [
            [("search", {"query": _degenerate(0)})],
            [("lookup", {"query": _degenerate(1)})],
            [("lookup", {"query": "Akira"})],
        ],
        answer="Found it.",
    )

    result = _agent(llm, [search, lookup]).run("search for Akira")

    assert lookup.calls == [{"query": "Akira"}]
    assert EXHAUSTED not in _types(result)
    assert result.output == "Found it."


def test_parallel_rejections_count_once_per_tool_per_step() -> None:
    search, lookup = RecordingTool("search"), RecordingTool("lookup")
    llm = ScriptedLLM(
        lambda n: [
            ("search", {"query": _degenerate(n)}),
            ("search", {"query": _degenerate(n + 100)}),
            ("lookup", {"query": _degenerate(n + 200)}),
        ]
    )

    result = _agent(llm, [search, lookup], parallel_tool_execution=True).run("go")

    assert search.calls == [] and lookup.calls == []
    assert llm.calls == 3
    exhausted = [e for e in result.events if e.type == EXHAUSTED]
    assert sorted(e.payload["tool"] for e in exhausted) == ["lookup", "search"]
    assert all(e.payload["rejections"] == 2 for e in exhausted)


def test_an_accepted_call_in_the_same_step_is_not_a_failure() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(
        lambda n: [
            ("search", {"query": _degenerate(n)}),
            ("search", {"query": f"Akira {n}"}),
        ]
        if n < 3
        else None,
        answer="Found it.",
    )

    result = _agent(llm, [tool], parallel_tool_execution=True).run("go")

    assert len(tool.calls) == 3
    assert EXHAUSTED not in _types(result)


def test_required_tool_exhaustion_gives_up_truthfully() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(_endless())

    result = _agent(llm, [tool], required_tools=["search"]).run("search for Akira")

    assert tool.calls == []
    assert llm.calls == 3
    assert result.metadata["gave_up"] is True
    assert result.metadata["give_up_needs"] == ["search"]
    assert "search" in result.metadata["give_up_reason"]
    summary = result.metadata["run_summary"]
    assert summary["gave_up"] is True
    assert summary["completion_status"] == "incomplete"
    assert summary["tool_calls"] == 0


def test_the_budget_is_configurable() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(_endless())

    result = _agent(
        llm, [tool], max_consecutive_tool_argument_rejections=3
    ).run("search")

    assert tool.calls == []
    assert llm.calls == 4
    assert [e.payload["rejections"] for e in result.events if e.type == EXHAUSTED] == [3]


def test_zero_disables_the_budget() -> None:
    tool = RecordingTool()
    llm = ScriptedLLM(_endless())

    result = _agent(
        llm, [tool], max_consecutive_tool_argument_rejections=0, max_iterations=5
    ).run("search")

    assert tool.calls == []
    assert EXHAUSTED not in _types(result)
    assert llm.calls > 3


class _EditTool:
    """Writes the file it reports editing, so the verify gate counts the edit."""

    name = "edit_file"
    description = "Edit a file"
    prompt_instructions = ""

    def schema(self):
        return {"type": "function", "function": {"name": self.name, "parameters": {
            "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}

    def run(self, context, **kwargs):
        from pathlib import Path

        Path(kwargs["path"]).write_text("print('hi')\n", encoding="utf-8")
        return ToolOutput(text="edited", metadata={"path": kwargs["path"]})


class _ShellTool(RecordingTool):
    def __init__(self) -> None:
        super().__init__("bash")

    def schema(self):
        return {"type": "function", "function": {"name": self.name, "parameters": {
            "type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}}


def test_exhaustion_still_lets_the_verify_gate_check_edited_code(tmp_path) -> None:
    from shipit_agent.core.runtime import AgentRuntime

    (tmp_path / "tests").mkdir()  # pytest becomes the project's verify command
    shell = _ShellTool()
    llm = ScriptedLLM(
        [
            [("edit_file", {"path": str(tmp_path / "app.py")})],
            [("bash", {"command": _degenerate(0)})],
            [("bash", {"command": _degenerate(1)})],
        ],
        answer="Edited app.py; tests not run.",
    )
    state, _ = AgentRuntime(
        llm=llm,
        prompt="You are a coding agent.",
        tools=[_EditTool(), shell],
        max_iterations=10,
        tool_output_dir=str(tmp_path / ".shipit" / "tool-results"),
        verify_before_stop=True,
    ).run("fix the bug")

    types = [event.type for event in state.events]
    assert types.count(EXHAUSTED) == 1
    assert shell.calls == []
    # The broken shell arguments have nothing to do with the edit: the turn
    # must still be sent back to verify it instead of ending silently.
    assert "verify_required" in types


def test_exhaustion_still_asks_the_stop_hooks() -> None:
    from shipit_agent.safety.hooks import AgentHooks

    asked: list[str] = []
    hooks = AgentHooks()

    @hooks.on_stop
    def _stop(answer: str):
        asked.append(answer)

    _agent(ScriptedLLM(_endless()), [RecordingTool()], hooks=hooks).run("search")

    assert asked == ["I could not run the search."]


def test_a_later_stall_is_still_nudged_after_one_tool_is_exhausted() -> None:
    from shipit_agent.safety.hooks import AgentHooks

    search, lookup = RecordingTool("search"), RecordingTool("lookup")
    replies = iter(
        [
            LLMResponse(tool_calls=[ToolCall(id="c1", name="search", arguments={"query": _degenerate(0)})]),
            LLMResponse(tool_calls=[ToolCall(id="c2", name="search", arguments={"query": _degenerate(1)})]),
            LLMResponse(content="I could not run the search."),  # the text-only step
            LLMResponse(content="I found `lookup` and now I will call"),  # a stall
            LLMResponse(tool_calls=[ToolCall(id="c5", name="lookup", arguments={"query": "Akira"})]),
            LLMResponse(content="Found it with lookup."),
        ]
    )

    class Sequenced:
        model = "test-model"

        def complete(self, **_: Any) -> LLMResponse:
            return next(replies, LLMResponse(content="Done."))

    hooks = AgentHooks()
    objections = iter(["Try the lookup tool before finishing."])
    hooks.on_stop(lambda answer: next(objections, None))

    result = _agent(Sequenced(), [search, lookup], hooks=hooks).run("go")

    assert _types(result).count(EXHAUSTED) == 1
    # Exhausting search must not switch off nudge-on-stall for the rest of
    # the turn: the stall on the healthy tool is re-prompted and recovers.
    assert lookup.calls == [{"query": "Akira"}]
    assert result.output == "Found it with lookup."


def test_exhausting_one_tool_does_not_cancel_another_required_tool() -> None:
    search, other = RecordingTool("search"), RecordingTool("other_tool")
    llm = ScriptedLLM(
        [
            [("search", {"query": _degenerate(0)})],
            [("search", {"query": _degenerate(1)})],
            [("other_tool", {"query": "Akira"})],
        ],
        answer="Done.",
    )

    result = _agent(llm, [search, other], required_tools=["other_tool"]).run("go")

    assert search.calls == []
    assert _types(result).count(EXHAUSTED) == 1
    # other_tool was never tried, so its required-tool nudge still applies.
    assert other.calls == [{"query": "Akira"}]
    assert not result.metadata.get("gave_up")


def test_sync_async_and_stream_reach_the_same_outcome() -> None:
    sync_llm, async_llm, stream_llm = (ScriptedLLM(_endless()) for _ in range(3))
    sync_tool, async_tool, stream_tool = RecordingTool(), RecordingTool(), RecordingTool()

    sync_result = _agent(sync_llm, [sync_tool]).run("search for Akira")
    async_result = asyncio.run(_agent(async_llm, [async_tool]).arun("search for Akira"))
    streamed = list(_agent(stream_llm, [stream_tool]).stream("search for Akira"))

    assert sync_llm.calls == async_llm.calls == stream_llm.calls == 3
    assert sync_tool.calls == async_tool.calls == stream_tool.calls == []
    assert _types(sync_result) == _types(async_result)
    assert [e.type for e in streamed].count(EXHAUSTED) == 1
    assert async_result.output == sync_result.output


# ── Provider adapters: the stream guard stops the call, the budget ends recovery ──


class _Fn:
    def __init__(self, name=None, arguments=None):
        self.name, self.arguments = name, arguments


class _Frag:
    def __init__(self, index, fn, call_id=None):
        self.index, self.function, self.id = index, fn, call_id


class _Delta:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.reasoning_content = None
        self.tool_calls = tool_calls


class _Choice:
    def __init__(self, delta, finish_reason=None):
        self.delta = delta
        self.finish_reason = finish_reason


class _Chunk:
    def __init__(self, delta, finish_reason=None):
        self.choices = [_Choice(delta, finish_reason)]
        self.usage = None


class _Stream:
    """A provider stream that records whether it was closed before it ended."""

    def __init__(self, chunks, owner):
        self._chunks = iter(chunks)
        self._owner = owner
        self._done = False

    def __iter__(self):
        return self

    def __next__(self):
        try:
            return next(self._chunks)
        except StopIteration:
            self._done = True
            raise

    def close(self):
        if not self._done:
            self._done = True
            self._owner.closed += 1


class _FakeProvider:
    """Streams a new id and a new runaway argument on every tool-enabled call."""

    def __init__(self):
        self.calls = 0
        self.closed = 0

    def __call__(self, **kwargs):
        assert kwargs.get("stream") is True
        self.calls += 1
        if not kwargs.get("tools"):
            return _Stream(
                [_Chunk(_Delta(content="Search failed; no result."), "stop")], self
            )
        fragment = f'{{"query": "{_degenerate(self.calls)}'
        chunks = [
            _Chunk(_Delta(tool_calls=[_Frag(0, _Fn(name="search"), f"id_{self.calls}")]))
        ]
        chunks += [
            _Chunk(_Delta(tool_calls=[_Frag(0, _Fn(arguments=fragment[i : i + 16]))]))
            for i in range(0, len(fragment), 16)
        ]
        chunks += [_Chunk(_Delta(), "tool_calls")]
        return _Stream(chunks, self)


def _assert_adapter_run_is_bounded(llm, provider) -> None:
    tool = RecordingTool()
    result = _agent(llm, [tool]).run("search for Akira")

    assert tool.calls == []
    assert provider.calls == 3
    assert provider.closed == 2
    stopped = [
        e.payload
        for e in result.events
        if e.type == "assistant_message" and e.payload.get("tool_calls")
    ]
    assert len(stopped) == 2
    assert _types(result).count(EXHAUSTED) == 1
    assert result.output == "Search failed; no result."


def test_openai_compatible_stream_is_bounded(monkeypatch) -> None:
    from shipit_agent.llms.openai_adapter import OpenAIChatLLM

    provider = _FakeProvider()

    class FakeOpenAI:
        def __init__(self, **_: Any) -> None:
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=provider)
            )

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    _assert_adapter_run_is_bounded(OpenAIChatLLM(model="gpt-4o", api_key="k"), provider)


def test_litellm_bedrock_style_stream_is_bounded(monkeypatch) -> None:
    from shipit_agent.llms.litellm_adapter import LiteLLMChatLLM

    provider = _FakeProvider()
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=provider))
    _assert_adapter_run_is_bounded(
        LiteLLMChatLLM(model="bedrock/google.gemma-test"), provider
    )
