"""`shipit serve --rate-limit N` caps agent runs per client per minute.

Each POST can start an agent run with real tools and real LLM spend, so a
client over its limit gets 429 with ``Retry-After`` before any work is done.
Off by default: an unset limit serves exactly as before.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

import pytest

from shipit_agent import Agent
from shipit_agent.cli.commands import serve_cmd
from shipit_agent.cli.serve import AgentServer
from shipit_agent.llms.base import LLMResponse


class _Model:
    model = "m"

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, **_: Any) -> LLMResponse:
        self.calls += 1
        return LLMResponse(content="done")


@pytest.fixture
def served(request: pytest.FixtureRequest) -> Any:
    model = _Model()
    server = AgentServer(Agent(llm=model), **getattr(request, "param", {}))
    port = server.start(port=0)
    yield port, model
    server.stop()


CHAT = {"model": "x", "messages": [{"role": "user", "content": "hi"}], "prompt": "hi"}


def _send(
    port: int, path: str = "/v1/chat/completions", *, method: str = "POST", body: Any = CHAT, **headers: str
) -> tuple[int, Any]:
    data = json.dumps(body).encode() if method == "POST" else None
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data,
        headers={"Content-Type": "application/json", **headers}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
            return response.status, response.headers
    except urllib.error.HTTPError as error:
        error.read()
        return error.code, error.headers


@pytest.mark.parametrize("served", [{"rate_limit": 2}], indirect=True)
def test_a_client_over_its_limit_gets_429_with_retry_after_and_no_run(served: Any) -> None:
    port, model = served
    assert [_send(port)[0] for _ in range(2)] == [200, 200]
    status, headers = _send(port)
    assert status == 429
    assert 1 <= int(headers["Retry-After"]) <= 60
    assert model.calls == 2  # the refused request never reached the agent


@pytest.mark.parametrize("served", [{"rate_limit": 1}], indirect=True)
def test_the_stream_endpoint_shares_the_limit_and_health_is_never_limited(served: Any) -> None:
    port, _ = served
    assert _send(port)[0] == 200
    assert _send(port, "/v1/stream")[0] == 429
    assert [_send(port, "/health", method="GET")[0] for _ in range(3)] == [200, 200, 200]


@pytest.mark.parametrize("served", [{"rate_limit": 2, "api_key": "secret"}], indirect=True)
def test_requests_refused_before_a_run_do_not_use_up_the_limit(served: Any) -> None:
    port, model = served
    key = {"Authorization": "Bearer secret"}
    assert _send(port, Authorization="Bearer wrong")[0] == 401
    assert _send(port, "/v1/stream", Authorization="Bearer wrong")[0] == 401
    assert _send(port, "/v1/nowhere", **key)[0] == 404
    assert _send(port, body={"messages": []}, **key)[0] == 400
    assert _send(port, "/v1/stream", body={}, **key)[0] == 400
    assert model.calls == 0
    # None of those started a run, so the caller still has its whole budget.
    assert [_send(port, **key)[0] for _ in range(2)] == [200, 200]
    assert _send(port, **key)[0] == 429
    assert model.calls == 2


def test_without_a_limit_the_server_serves_as_before(served: Any) -> None:
    port, model = served
    assert [_send(port)[0] for _ in range(5)] == [200] * 5
    assert model.calls == 5


@pytest.mark.parametrize("bad", [0, -1])
def test_a_limit_below_one_is_refused(bad: int) -> None:
    with pytest.raises(ValueError):
        AgentServer(Agent(llm=_Model()), rate_limit=bad)


def test_the_window_slides_and_clients_are_counted_apart() -> None:
    from shipit_agent.cli.serve_guard import RateLimiter

    now = [1000.0]
    limiter = RateLimiter(2, clock=lambda: now[0])
    assert limiter.wait_for("a") is None and limiter.wait_for("a") is None
    assert limiter.wait_for("a") == pytest.approx(60.0)
    assert limiter.wait_for("b") is None  # another client has its own budget
    now[0] += 30
    assert limiter.wait_for("a") == pytest.approx(30.0)
    now[0] += 30
    assert limiter.wait_for("a") is None  # the oldest request left the window


def test_the_cli_flag_and_env_var_set_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    import argparse

    def parse(*argv: str) -> argparse.Namespace:
        parser = argparse.ArgumentParser()
        serve_cmd.register(parser.add_subparsers())
        return parser.parse_args(["serve", *argv])

    monkeypatch.delenv("SHIPIT_RATE_LIMIT", raising=False)
    assert parse().rate_limit is None
    assert parse("--rate-limit", "30").rate_limit == 30
    monkeypatch.setenv("SHIPIT_RATE_LIMIT", "12")
    assert parse().rate_limit == 12


def test_shipit_serve_with_a_zero_limit_exits_with_the_reason(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    import argparse

    monkeypatch.setattr(serve_cmd, "build_agent", lambda args: Agent(llm=_Model()))
    served: list[str] = []
    monkeypatch.setattr(AgentServer, "serve_forever", lambda self, **kw: served.append(kw["host"]))
    args = argparse.Namespace(name="shipit", api_key=None, allow_origin="", host="127.0.0.1", port=8399, rate_limit=0)
    assert serve_cmd.cmd_serve(args) == 2
    assert served == [] and "rate limit" in capsys.readouterr().out
