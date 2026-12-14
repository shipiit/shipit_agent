"""Ending recovery for a tool whose arguments keep being rejected.

The argument gate stops an oversized or degenerate call from running and asks
for a retry. A model that answers each rejection with another malformed
variant (a new call id every time) would otherwise be re-prompted, and the
whole prompt rebilled, until the run's step limit. Each tool gets a small
budget of rejected steps in a row; once spent, the tool is withheld and the
model gets one text-only step, which ends the turn.

Counted once per step from the merged tool messages, so calls that ran in
parallel on isolated state cannot race on the counters.

Mixed into :class:`~shipit_agent.core.runtime_core.RuntimeCore`;
the methods run on the runtime instance.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from shipit_agent.core.decisions.call_keys import WITHHELD_TOOLS_KEY
from shipit_agent.core.models import Message

#: The tool-message error the argument gate records on a rejected call.
REJECTED_ERROR = "missing_required_arguments"
#: Set once a tool's budget is spent and consumed by the text-only step that
#: follows, which must not be nudged back toward tools.
EXHAUSTED_KEY = "_argument_recovery_exhausted"
#: Every tool whose budget was spent this turn; none is nudged for again.
EXHAUSTED_TOOLS_KEY = "_argument_exhausted_tools"

_REJECTIONS_KEY = "_argument_rejections"


class ArgumentBudgetMixin:
    """Ending recovery for a tool whose arguments keep being rejected."""

    def settle_argument_rejections(
        self,
        state: Any,
        shared_state: dict[str, Any],
        call_records: Sequence[dict[str, Any]],
        *,
        forced_names: set[str],
        iteration: int,
    ) -> None:
        """Count this step's rejected tools; withhold any that spent the budget.

        A tool counts once per step when every call to it was rejected; any
        accepted call to it, or a step that does not call it, resets its count.
        """
        budget = getattr(self, "max_consecutive_tool_argument_rejections", 0)
        if budget <= 0:
            return
        outcomes = _outcomes(state.messages, call_records)
        counts: dict[str, int] = shared_state.setdefault(_REJECTIONS_KEY, {})
        for name in list(counts):
            if name not in outcomes:
                counts.pop(name)
        exhausted: list[str] = []
        for name, rejected in sorted(outcomes.items()):
            if not all(rejected):
                counts.pop(name, None)
                continue
            counts[name] = counts.get(name, 0) + 1
            if counts[name] >= budget:
                exhausted.append(name)
        if not exhausted:
            return

        withheld = shared_state.setdefault(WITHHELD_TOOLS_KEY, set())
        remaining_forced = set(shared_state.get("forced_tool_names") or ()) - set(
            exhausted
        )
        if remaining_forced:
            shared_state["forced_tool_names"] = remaining_forced
        else:
            shared_state.pop("forced_tool_names", None)
        required = (
            set(forced_names) | set(getattr(self, "required_tools", None) or ())
        ) & set(exhausted)
        if shared_state.pop("force_any_tool", None):
            required.update(exhausted)
        for name in exhausted:
            withheld.add(name)
            self.emit(
                state,
                "tool_argument_recovery_exhausted",
                f"Stopped retrying {name}: its arguments were rejected "
                f"{counts[name]} times in a row",
                tool=name,
                rejections=counts[name],
                required=name in required,
                iteration=iteration,
            )
        if required:
            self.metadata["gave_up"] = True
            self.metadata["give_up_reason"] = (
                "Required tool could not be called: the model's arguments for "
                + ", ".join(sorted(required))
                + " were rejected repeatedly, so it was never run."
            )
            self.metadata["give_up_needs"] = sorted(required)
        names = ", ".join(exhausted)
        state.messages.append(
            Message(
                role="user",
                content=(
                    f"{names} was not run: its arguments were rejected "
                    f"{budget} times in a row, and it is no longer available. "
                    "Do not call any tool. Answer from the results above and "
                    "say plainly what could not be done."
                ),
                metadata={"internal": True, "kind": "argument_recovery_exhausted"},
            )
        )
        shared_state["force_text_after_duplicate"] = True
        shared_state[EXHAUSTED_KEY] = True
        shared_state.setdefault(EXHAUSTED_TOOLS_KEY, set()).update(exhausted)

    def clear_argument_rejections(self, shared_state: dict[str, Any]) -> None:
        """Reset every count: a step that called no tool breaks each run."""
        shared_state.pop(_REJECTIONS_KEY, None)


def _outcomes(
    messages: Sequence[Message], call_records: Sequence[dict[str, Any]]
) -> dict[str, list[bool]]:
    """Per tool in this step: whether each of its calls was rejected."""
    rejected = {
        str(message.tool_call_id or "")
        for message in messages
        if message.role == "tool"
        and (message.metadata or {}).get("error") == REJECTED_ERROR
    }
    outcomes: dict[str, list[bool]] = {}
    for record in call_records:
        name = str(record.get("name") or "")
        if name:
            outcomes.setdefault(name, []).append(str(record.get("id", "")) in rejected)
    return outcomes
