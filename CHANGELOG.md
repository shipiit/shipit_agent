# Changelog

All notable changes to **shipit-agent** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- **A model that keeps sending malformed arguments for one tool no longer runs
  the turn to its step limit.** The argument gate already kept an oversized or
  degenerate call from running, but every rejection was followed by another
  full-price completion, so a model producing a new malformed variant each
  time was re-prompted until `max_iterations`. Each tool now has a budget of
  rejected steps in a row, `max_consecutive_tool_argument_rejections`
  (default `2`, `0` turns it off), counted by tool name rather than call id.
  Once it is spent the tool is withheld, a `tool_argument_recovery_exhausted`
  event is emitted, and the model gets one text-only step that ends the turn.
  If that tool was required, the run reports `gave_up` and names it in
  `give_up_needs`. The run summary counts `tool_argument_rejections` and
  `tool_argument_recovery_exhausted` separately from `tool_calls`.

---

## [4.0.0] — 2026-11-26

### Security

- **A web page can no longer drive `shipit serve`.** The server ran its agent,
  bash included, for any request that reached it: with no key (the default) a
  page open in the developer's browser could start a run with a `text/plain`
  POST, which needs no CORS preflight, and a DNS-rebinding page could read the
  reply. Now a POST must be `application/json`, a browser `Origin` must be one
  passed with `--allow-origin` (`AgentServer(allowed_origins=...)`), and on a
  loopback address the `Host` must be a localhost name. Bound anywhere else
  the server needs a key and refuses to start without `--api-key` or
  `SHIPIT_API_KEY`; it never invents one, since a generated key would have to
  be printed and would end up in service logs. Keys are compared in constant
  time.

- **`download_file` stays in its folder.** The model's `path` could be
  absolute, contain `..` or start with `~`, so a prompt-injected agent could
  write a downloaded file to `~/.bashrc` or `~/.ssh/authorized_keys`, and
  `Edit(...)` rules did not apply to the tool. The destination is now held to
  the downloads folder (and folders added with `add_dirs`), and `Edit(...)`
  and `Write(...)` rules cover it.
- **A redaction hook now redacts what the model is sent.** When a tool gave
  the model a separate view of its result (`ToolOutput.model_text`, as
  `ToolOutput.from_records` and the browser workspace do), an after-tool hook
  or an SDK `PostToolUse` hook that replaced the output changed only the shown
  text; the model still received the original. Replacing the output now
  replaces the model's view too and drops any image the result carried, and
  added context reaches the model as well.
- **Before-tool hooks see each other's rewrites.** Every hook was given the
  call's original arguments, so a checking hook could approve values an
  earlier hook had already rewritten, and a later plain "allow" dropped an
  earlier rewrite, running the original arguments. Each hook now sees the
  arguments as the hooks before it left them, and the call runs with every
  rewrite applied.
- **Session ids no longer share files.** `FileSessionStore` named a file by
  the id with `/` turned into `_`, so `team/chat` and `team_chat` (and `Chat`
  and `chat` on macOS and Windows disks) read and overwrote one conversation.
  Files are now named by a hash of the exact id. Sessions saved by an older
  version are still found under their own id and move to the new name on
  their next save; `list_all` returns each session's exact id.
- **A closed MCP server stays closed to the resource tools.** A deny rule for
  a whole server (`mcp__secrets__*`, `mcp__*`) did not stop
  `list_mcp_resources` and `read_mcp_resource`, which take the server as an
  argument. Servers such a rule closes are now left out of what they can see;
  a rule naming one tool of a server leaves its resources open.
- **`shipit sdk`'s approval prompt shows the whole call, safely.** It
  printed a model-written command raw, so carriage returns and escape codes
  could redraw the prompt and disguise `curl … | sh` as something harmless,
  and for most tools it showed only the tool's name. It now shows every
  argument as JSON, with control characters as escapes and long values cut
  with a note; the live view shows control characters in model text and tool
  output as escapes too.
- **URL tools cannot reach this machine or its network.** `fetch_url`
  checked only the scheme, the PDF tool and `research_brief` fetched any
  address, and `open_url` and `download_file` checked only the first URL, so
  a redirect or a DNS-rebinding name reached internal services and cloud
  metadata. All five now go through one fetcher that refuses private,
  loopback, link-local and reserved addresses on every redirect hop, connects
  to the address it checked, and handles only http and https; in the browser,
  every request a page makes is checked. `allow_private_hosts=True` turns it
  off.
- **The browser tools cannot be pointed at this machine or its files.**
  `playwright_browse` opened any URL the model gave it, `file:///…` and
  internal addresses included, and returned the page; the computer-use
  browser's `navigate` did the same. Both now open public http(s) pages only
  and check every request the page makes. `allow_private_hosts=True`
  (`PlaywrightBrowserTool(...)`, `PlaywrightBrowserSession.launch(...)`) turns
  it off, which is needed to drive an app on `localhost`.
- **The PDF tool reads local files only inside the project.** It opened any
  path; local PDFs are now held to `root_dir` (the project root in an agent)
  and added folders, and `Read(...)` rules apply to its `source`.
- **Dependency minimums skip known-vulnerable releases.** The `pdf`,
  `files`, `browser` and `rag-pdf` extras now need `pypdf>=6.21.4` (the PDF
  tool parses PDFs from the web) and the LiteLLM-based extras
  `litellm>=1.96.2`.
- **An MCP server cannot mark a tool read-only by accident or by trick.**
  `readOnlyHint` lets a tool through plan mode and lockdown, and any truthy
  value counted, the string `"false"` included. Only JSON `true` counts now.
- **An MCP call reports what actually happened.** A tool's static `metadata`
  was applied last and could overwrite `ok`, `is_error` and `server`, so a
  failed call could read as a success. The call's own outcome now wins, and a
  result carrying only `structuredContent` is shown to the model instead of
  "returned no content".
- **An `async` hook is refused, not silently skipped.** An `AgentHooks`
  callback written as `async def` returned an un-awaited coroutine, read as
  "no decision", so an async deny hook let every call through. It now raises
  `TypeError`; async callbacks belong in the Agent SDK's hooks.
- **`Workspace.resolve` no longer lets a sibling folder in.** It compared
  paths as strings, so `project-backup/` passed as inside `project/`.
- **MCP over HTTP takes only the reply to the request it sent.** A reply with
  another JSON-RPC `id` (including `true` or `"1"` for `1`), a body that is not
  JSON, or a reply without a `result` object was accepted or crashed with a raw
  error; each is now an `MCPError`. In streamed replies only the event with the
  request's id counts, and the session id moves only on a reply that answers.
- **MCP listings are bounded and checked.** A server sending endless new cursors
  kept discovery looping; `RemoteMCPServer(max_discovery_pages=100)` now caps
  it. A malformed `tools/list`, `resources/list` or `prompts/list` page fails
  discovery instead of being half-read, and cursors go back exactly as sent.
- **A session id longer than a file name saves again.** Looking for an
  older version's file under that id crashed with "File name too long"; such
  a file cannot exist, so it is now treated as absent.
- **A fork from an earlier message knows nothing said after it.**
  `SessionManager.fork(from_message=…)` and `fork_session(up_to_message_id=…)`
  copied the original's verified facts, compaction summary and tool discovery,
  all built from the later conversation. A cut fork now drops them; a whole
  fork keeps them. Forks are deep copies, so changing one no longer changes
  the original in an in-memory store.
- **`SessionManager` runs chats on its own store.** Its chats were saved to the
  agent's store instead. `Agent.chat_session()` takes `session_store=`, and the
  manager passes its own.

- **Breaking: SDK agents ask before running a tool no rule allows.** As in the
  Claude Agent SDK, `query`, `AgentClient` and `shipit sdk` now run reads and
  searches freely, and any other call needs `allowed_tools`, a mode that
  approves it (`acceptEdits`, `bypassPermissions`), a PreToolUse hook's
  `allow` or a yes from `can_use_tool`; with none, the model is told it needs
  approval. Before, every unlisted call ran, so content the model read could
  steer it into any tool. To keep the old behaviour, pass
  `permission_mode="bypassPermissions"`. An unknown `permission_mode` is now
  an error. The core `Agent` is unchanged.
- **CI runs `shipiit/forge` at a fixed commit.** The two workflows used it
  by the `v2` tag, which can be moved; they now pin the commit `v2` names
  today, like every other action here.

### Added

- **`SessionStart` and `SessionEnd` hooks in the SDK layer.** They fire once
  per `query()` and once per `AgentClient`. `SessionStart` reports `source`
  (`startup` or `resume`) and can add context to the first prompt;
  `SessionEnd` reports `reason`. All twelve SDK hook events now work.
- **A chat session works from async code.** `chat.asend()`, `chat.astream()`
  and `chat.astream_packets()` are the async forms of `send`, `stream` and
  `stream_packets`, with the same history, callbacks and budgets.
- **`recall_tool_result` can search.** `query="..."` returns the excerpt
  around the first case-insensitive match in a large earlier result, so one
  fact costs one small excerpt instead of paging through the whole result.
  `matched` and `match_offset` are in the metadata; a miss returns no text.
- **The SDK warns when an option does nothing on the chosen model.**
  `effort`, `thinking`, `max_thinking_tokens`, `betas` and `cache_ttl` only
  apply to adapters that support them (Anthropic). Set for any other provider,
  each is now logged as a warning naming the adapter and model, instead of
  being dropped silently.
- **`RedactingTraceStore` scrubs events before an exporter sends them.**
  Langfuse, LangSmith, OpenTelemetry and Watcher exporters shipped prompts,
  tool arguments and tool output as they were. Wrap any of them to replace
  secrets, values under credential keys and, with `pii=True`, personal data;
  `redact=` adds your own rule. The run's own records are unchanged. Run, session
  and trace ids are kept intact, so traces still join up.
- **A one-hour prompt cache.** `AnthropicChatLLM(cache_ttl="1h")` and
  `AgentOptions(cache_ttl="1h")` keep the cached prefix for an hour, for runs
  that pause longer than five minutes between steps. Usage reports
  `cache_creation_1h_input_tokens`, and cost estimates and budgets price those
  writes at twice the input price.
- **SDK tools can return images and resources.** An `image` block from an
  `@tool` handler is shown to the model; `resource` and `resource_link` blocks
  reach it as text; `structuredContent` is kept in the result's metadata.
- **SDK tool schemas from `TypedDict` and `Annotated`.** `NotRequired` keys are
  optional and `Annotated[type, "..."]` sets a field's description.
  `ToolAnnotations` is exported for `annotations=`.
- **MCP servers can be managed on a live session.** `AgentClient` gains
  `toggle_mcp_server`, `reconnect_mcp_server` and `get_server_info`, and
  `get_mcp_status` reports `disabled`. `AgentOptions(strict_mcp_config=True)`
  leaves out the servers plugins declare.
- **More on the SDK's messages.** `ResultMessage` has `model_usage` (tokens
  and estimated cost per model), `terminal_reason` and `uuid`;
  `AssistantMessage` has `message_id`.
- **`shipit sdk "prompt"`** runs a prompt through the SDK layer from the
  terminal: text and tool arguments stream live, calls that need approval
  are asked about on the terminal (refused without one), and the run ends
  with turns, tokens, cache reads and cost. `--json` prints one message per
  line. `examples/25_agent_sdk_live.py` does the same in code.
- **`monitor` tool**, the SDK's `Monitor`: watch a command's output in the
  background until it ends or its deadline (default five minutes, at most
  30). It runs under the bash tool's checks, environment, sandbox and job
  table, and bash's permission rules cover it. Command sources only. Opt-in.
- **Task-list tools.** `task_create`, `task_update`, `task_get` and
  `task_list` (the SDK's `TaskCreate`, `TaskUpdate`, `TaskGet`, `TaskList`)
  keep a task list with owners and dependencies. Opt-in by name.
- **MCP resource tools.** `list_mcp_resources` and `read_mcp_resource` (the
  SDK's `ListMcpResources` and `ReadMcpResource`, under either spelling) list
  and read the resources of the MCP servers switched on for the run.
- **`include_hook_events`** reports each SDK hook callback as `hook_started`
  and `hook_response` system messages, with its output and whether it failed.
- **Sub-agent messages in the SDK stream.** A sub-agent's tool calls and
  results arrive as messages with `parent_tool_use_id` naming the `sub_agent`
  call that started it, followed by `task_progress` reports.
  `forward_subagent_text=True` adds its text and thinking. Tool code can read
  the running call's id from `shipit_agent.core.tool_runner.CURRENT_TOOL_CALL_ID`,
  and `sub_agent_event` payloads now carry `parent_tool_use_id`.
- **`AgentOptions(skills=[...])`** limits the main agent to the named skills
  (`"all"` or `None` keeps every one, `[]` none). Wildcards, malformed names
  and names no skill has raise `ValueError`.
- **`RateLimitEvent` in the SDK stream.** A call refused for its rate limit
  (429) is followed by a `RateLimitEvent` with `status="rejected"` and the
  time the retry is due. Overloaded, server and network errors are not rate
  limits and stay plain `api_retry` notices.
- **`ToolSearch` and `ExitPlanMode`** in allow and deny rules name
  `tool_search` and `present_plan`.
- **Raw tool-argument events.** `Agent(stream_tool_input_json=True)` emits a
  `tool_input_json_delta` event for each fragment of a tool call's JSON as the
  model writes it. Off by default; the SDK turns it on with
  `include_partial_messages`.
- **`AgentOptions(task_budget={"total": n})`** stops a run once it has used n
  tokens, and **`resume_session_at`** continues a saved session from one of
  its messages, in a copy.

### Changed

- **`include_partial_messages` frames each response like the API stream.**
  `shipit_agent.sdk` used to yield bare text deltas. A response is now
  `message_start`, its blocks as `content_block_start` / `content_block_delta`
  / `content_block_stop` with an `index`, then `message_delta` (stop reason and
  usage) and `message_stop`, so streaming code written for the Claude Agent SDK
  reads it the same way. Tool calls arrive as `tool_use` blocks before the
  tool runs, with their arguments as `input_json_delta` pieces while the model
  writes them (Anthropic, OpenAI and the LiteLLM-based adapters). Reasoning
  arrives as a `thinking` block in one delta. A consumer slower than the
  stream can lose some pieces; the `AssistantMessage` always carries the
  complete input. A response cut mid-stream still ends with `message_stop`.

### Fixed

- **A browser chat is free again as soon as it has answered.** The browser
  bridge sent a refusal (a bad model, a failed workspace action) before it
  released the chat, so a client that replied at once could be told "This
  chat is still running". The chat is now released first.
- **Closing `agent.astream()` early closes the run.** The run underneath was
  left for the garbage collector, so its cleanup ran late or at loop shutdown.
  It is now closed as the stream closes.
- **A token budget is not bypassed when a provider leaves out a count.** The
  OpenAI, Anthropic and LiteLLM adapters recorded a missing or malformed
  `prompt_tokens` / `completion_tokens` as `0`, so that work counted as free
  and `max_task_tokens` / `max_session_tokens` never stopped the run. A count
  the provider did not report is now left out, and a budgeted run stops with
  `…_budget_usage_unavailable` as it was meant to. An explicit `0` is kept.
- **A repeated call with a new view of the same result is sent.** The
  repeat check compared only a tool's raw output, so a tool that returned the
  same raw result with a different `model_text` had its new view replaced by
  "No new data". A call is now a repeat only when the raw result and the
  model's view are both unchanged.
- **`recall_tool_result` clamps an offset past the end** and reports the real
  position, instead of echoing the offset it was given.
- **An edit with nothing to match no longer rewrites the file.** `edit_file`
  and `multi_edit` with an empty `old_text` and `replace_all` inserted the new
  text between every character of the file, and reported success. An empty
  `old_text` is now refused with nothing written.
- **A streamed tool call keeps one id.** OpenAI-compatible and LiteLLM
  streams reported a call's argument fragments under a placeholder id when the
  provider sent the real one late or not at all, and the finished call got a
  different id, so a live view showed the call twice. The first id a call gets
  is now its id to the end.
- **Forking or resuming a session at a tool call keeps that call's results.**
  `fork_session(up_to_message_id=...)` and `resume_session_at` cut the
  conversation straight after the message, leaving a tool call with no result,
  which providers refuse; the resumed run failed. The cut now includes the
  call's results.
- **A server error with no status is retried.** Bedrock's OpenAI-compatible
  (Mantle) endpoint can fail inside a stream that opened with 200; the OpenAI
  SDK then raises a bare `APIError` with no status, only the server's verdict
  ("The server had an error while processing your request"). That was treated
  as permanent, so a one-off failure ended a Gemma run. An SDK API error whose
  body type is a server error (`server_error`, `api_error`, `overloaded_error`)
  or whose message says so is now retried; a refused request is not, and a bug
  that merely mentions a server error never is.

---

## [3.1.1] — 2026-11-10

### Fixed

- **The vision tool sends the image.** `VisionTool` put the image in message
  metadata that no adapter reads and sent only a shortened text placeholder, so
  the model never saw the picture. The image is now an image block in the
  message content, which every provider receives.
- **Web search reports DuckDuckGo's bot check.** DuckDuckGo's keyless results
  page answers automated requests with a bot check; the provider read that as
  "no results", so searches silently found nothing. It now raises an error that
  names the providers that work with a key (Brave, Serper, Tavily).
- **`workspace_files` lists a workspace reached through a symlink**, such as
  macOS's temp folder, instead of raising `ValueError`.
- **The LiteLLM extras install `mcp`.** LiteLLM 1.106 and later import `mcp`
  on every call that passes tools, but install it only with their own `[mcp]`
  extra, so an agent on `[litellm]`, `[google]`, `[groq]`, `[together]` or
  `[ollama]` failed on its first call with `No module named 'mcp'`. Those extras,
  and `[all]`, now install it.
- **A held tool call is not retried.** After a call that waited for permission,
  was denied, was queued for approval or was missing an argument, the next step
  still told the model it had not called any tool yet. Models obeyed that over
  the tool message saying the call must not be retried, so a gated action such
  as an invite was attempted again every step, one approval card each time. A
  call the model made now counts whether or not it ran.

---

## [3.1.0] — 2026-11-09

### Added

- Local Chrome Workspace companion with a docked, height-aware chat panel,
  compact composer, streamed replies, page snapshots, screenshots and bounded
  image/document uploads. Default model selection includes Gemma 4 31B and
  26B-A4B on Bedrock; model changes preserve backend chat history.
- Optional Google Docs, Sheets and Slides API tool with per-chat change
  proposals, explicit Apply controls, revision checks for Docs/Slides and
  best-effort conflict detection for Sheets. Added the `browser` install extra
  and local setup documentation.
- Browser bridge validation and session-isolation tests, Workspace proposal
  tests, attachment tests, streaming decoder tests and an opt-in five-turn
  real Bedrock HTTP/SSE smoke test.
- **`sandbox`**, the Claude Agent SDK option: bash and `run_code` run under
  Seatbelt on macOS or bubblewrap on Linux, writing only in the project, the
  `add_dirs` folders, temp and `filesystem.allowWrite`, with the network off
  unless `network.allowedDomains` is set. `excludedCommands`,
  `allowUnsandboxedCommands` (`dangerouslyDisableSandbox`, approved like a
  risky command), `autoAllowBashIfSandboxed`, `failIfUnavailable`,
  `filesystem.denyWrite`/`denyRead`, `allowLocalBinding` and Unix sockets are
  enforced. Domains are not filtered one by one. Also usable directly as
  `BashTool(sandbox_policy=...)`.

### Changed

- **Every module is under 300 lines** except the package `__init__`, which
  is only the public import list. 38 modules split by job into sibling
  modules and mixins; public names import from the same paths as before.
  `shipit_agent.apps` is now a package, and `create_deep_agent` lives in
  `deep/deep_agent/create.py` (still importable from `factory`).
- **The license is declared as an SPDX expression** (`license = "MIT"`), as
  setuptools requires from 2027; building now needs setuptools 77 or newer.

### Fixed

- **Relative sandbox paths point at the project.** `filesystem.denyWrite`,
  `denyRead` and `allowWrite` entries such as `".env"` were resolved against
  the Python process's working directory, so `denyWrite: [".env"]` protected
  nothing when the process ran from another folder (a server, a notebook).
  They now resolve against the project root.
- **System messages reach Anthropic models.** `AnthropicChatLLM.complete()`
  dropped system-role messages unless `system_prompt=` was also passed, so
  callers that send their instructions as a system message lost them: the
  verifier's pre-tool and progress checks (vetoes never fired), memory
  summaries and the autopilot critic. They now become the system prompt.
- **The verifier's stats count checks made inside a run.** Tools wrapped by
  `VerifierNetwork` called the checker directly, bypassing the counters, so
  `verifier.stats` read zero however many calls it vetoed.
- **`verify_before_stop` uses the agent's project.** The verify gate looked
  for the test command in the process's working directory unless
  `persist_large_tool_outputs` was on, so it was silently off for agents
  whose `project_root` was elsewhere.
- **Autopilot counts tokens and dollars.** `GoalResult` carried no usage, so
  Autopilot's token and dollar meters read zero and `max_tokens` /
  `max_dollars` could never stop a run. `GoalResult.metadata` now has the
  summed usage, the model and the tool-call count of its steps.
- **A caller's system messages in `history=` are kept.** System context passed
  in the history, such as a `ConversationMemory` summary, was dropped with the
  stored session prompts; it is now added to the turn's system prompt.
- The cost alert log line shows the budget to four decimals, like the spend.
- **Memory search finds facts by their words.** `InMemoryMemoryStore` and
  `FileMemoryStore` matched only facts containing the exact query text, so the
  `memory` tool's natural searches ("deploy region") found nothing. Facts now
  rank by the query words they contain, the exact phrase first.
- **RAG sources are reported again.** `result.rag_sources` and the streamed
  `rag_sources` event were always empty in an agent run: the source tracker
  was thread-local and the agent loop runs on a worker thread. It is now a
  context variable, which the worker inherits; concurrent runs still keep
  their own sources.
- **RAG citation numbers match the sources.** `rag_search` numbered each
  search's results from `[1]`, so after a second search the model's `[1]`
  and `rag_sources[0]` were different chunks. Inside a run, every hit is now
  labelled with its run-wide number, a chunk found again keeps its first
  number, and `rag_fetch_chunk` includes the chunk's `citation`.

- Browser connection failures remain visible inside the settings dialog and
  failed token changes preserve the displayed conversation. Unfinished runs
  are no longer presented as complete; malformed model selections return a
  client error without losing the chat.
- Chat-session streaming forwards images and files and closes its underlying
  stream when the consumer disconnects.
- **A call that needs approval no one can give** now says it was not run and
  what to do instead: finish the task and name what still needs approval.
  Told only "requires human approval", Gemma retried `rm` and then asked for
  confirmation in text until it ran out of turns.
- **Renames across many files**: the bash guidance names one portable
  `perl -pi -e` call, then a `grep_files` check, instead of a read and an edit
  per file, and puts throwaway scripts in a temp folder. Gemma's rename across
  eight modules passed 5 of 5 runs in 7-12 turns (before: 3 of 6, up to 40
  turns and 863k input tokens). All 18 benchmark tasks pass on Gemma 4 and
  Claude Sonnet 5.5; Claude's input tokens fell 11%.
- **The benchmark paired tool results with calls by position**, so one call
  without a result shifted every later one in the trace; it pairs by id.

## [3.0.0] - 2026-11-07

Feature and default parity with the Claude Agent SDK and Claude Code, under
the same API names, on every provider. Several defaults changed: see
docs/guides/upgrading.md, and docs/releases/3.0.0.md for the full notes.

### Added

- `shipit_agent.sdk`: `query()`, `AgentOptions`, typed messages, `AgentClient`
  (multi-turn, interrupt, file rewind), saved sessions (resume, fork),
  in-process MCP tools (`@tool`, `create_sdk_mcp_server`), `AskUserQuestion`.
- `shipit_agent.harness`: Claude Code plugins, settings files (opt-in) and
  shell command hooks.
- Permission rules in the SDK's syntax, checked in its order;
  `allowed_tools`, `disallowed_tools`, `max_turns`, `dontAsk` mode.
- All ten SDK hook events; hooks may defer a call to resume it later.
- User-defined sub-agents; background tasks with notifications and
  `task_stop`; `fallback_model`.
- `clear_tool_results` (off by default) for very long runs.
- MCP servers over SSE (`{"type": "sse"}`), `continue_conversation`,
  `add_dirs`, `env`, `betas` and `max_thinking_tokens` on `AgentOptions`.
- A run's usage, and `ResultMessage.usage`, carries the SDK's shape
  (`input_tokens` uncached, the cache counters, `output_tokens`) for every
  provider.
- `scripts/bench`: 18 real tasks checked by outcome, with traces,
  `--repeat` and run comparison.

### Changed

- No step limit by default (`max_iterations`, `max_budget_usd` are opt-in).
- Read-only tool calls run in parallel by default.
- Claude Code's working set of tools stays resident; skills load on demand.
- The automatic planner is opt-in.
- Bash: full shell under permissions, two-minute default timeout, long
  commands continue in the background.
- The fixed per-turn prompt is about 42% smaller.
- `shipit chat` prints a compact transcript by default.

### Fixed

- Without the `anthropic` package, Anthropic requests raised nothing and
  went to gpt-oss on Bedrock; they now raise with the install command.
- The native Anthropic adapter sent shipit's tools in OpenAI's shape, so the
  API rejected every request that had a tool; they are now converted.
- Streamed text could arrive after `run_completed`, and the transcript then
  showed the answer twice.
- Dropped connections are retried instead of ending the run.
- A background sub-agent's whole work shows in the live display.
- Current Claude models, gpt-oss and Gemma 4 on Bedrock are priced at their
  own rates.
- The docs build (`mkdocs --strict`) failed on a link outside the docs folder.
- The installed package now includes the packaged skills catalog and agents
  (`skills/skills.json`, `agents/agents.json`); the wheel had left them out.

## [2.2.1] - 2026-10-07

### Security

- `bash` (including background jobs read via `bash_job`) and `run_code`
  spawned model-written commands with the full host environment, so any
  secret in the process env (`SECRET_KEY`, DB passwords, API keys loaded by
  dotenv) was readable with `printenv` / `os.environ`. Their child processes
  now get a scrubbed environment: `PATH`, `HOME`, `USER`, `LOGNAME`, `SHELL`,
  `LANG`, `LANGUAGE`, `LC_*`, `TERM`, `TZ`, `TMPDIR`/`TMP`/`TEMP`,
  `PYTHONIOENCODING` and the Windows basics. `SSH_AUTH_SOCK` is not kept.

### Changed

- Behaviour change: commands run by `BashTool` and `CodeExecutionTool` no
  longer see host environment variables outside that list. Opt in with the
  new keyword arguments on both tools: `env_allowlist=["NAME", ...]` passes
  named host variables through, `extra_env={...}` sets explicit values (e.g.
  `{"HOME": workspace}`), and `inherit_env=True` restores the previous
  full-environment behaviour. `run_code` with `sandbox=true` also passes
  `DOCKER_*` to the `docker` CLI. `bash` still runs a login shell (`bash
  -lc`), so profile files can re-export variables; override `HOME` via
  `extra_env` if that matters.
### Fixed

- A text tool call such as `{"path": …, "content": …}` fit several file tools
  (each declares `path`) and was dropped as ambiguous, so the file was never
  written. When several tools accept a nameless object, the one tool that
  declares every key it carries is chosen; a genuine tie is still left alone.

## [2.2.0] - 2026-10-02

### Fixed

- A model that kept calling a tool after the runtime switched to a text-only
  step looped to `max_iterations` (16 model calls, ~70k tokens, seen live with
  a small model). Calls on a text-only step are now ignored and the text is
  the answer; emits `tool_calls_ignored`.
- The "you have not called any tool yet" reminder was sent as its own trailing
  user message, and small models answered it ("I am ready for your request")
  instead of the question, or called a document tool for facts already in the
  chat. It now rides on the request as a labelled note; after a tool result it
  still follows, marked internal.
- Text-call healing promoted any JSON object to a call of a no-argument tool
  (its empty schema skipped the key check). A model's JSON *answer* became a
  phantom `list_documents` call and vanished from the reply, structured-output
  answers were re-run as tool calls, and genuine nameless calls became
  ambiguous and were dropped. A nameless object with keys never matches a tool
  that takes no arguments.
- `on_user_prompt` hooks were documented but never called; both runtimes now
  run them before anything else sees the prompt (rewrite, or deny with
  `prompt_blocked`).

### Added

- Stop hooks: `AgentHooks.on_stop` sees the answer the agent is about to give
  and can send it back to work with a reason (Claude Code-style `Stop`
  hooks), in sync and async runs. Bounded by `MAX_STOP_CONTINUATIONS` (3);
  emits `stop_blocked`, `stop_unresolved` and `stop_hook_error`.
- `StepRouter` (`shipit_agent.routing`): a drop-in LLM that picks the model
  per step of a run. Routine steps (reading successful tool results) and
  summaries run on `fast`; planning a turn, recovering from a failed tool,
  side calls and the final answer run on `strong`. A fast step's text is
  buffered: if it calls tools the narration is released, and if it starts
  answering the step is re-run on `strong`, so the user never reads the small
  model's answer or sees text twice. Works for sync, async and streaming runs.
- `max_session_tokens`: a soft token budget across every run of an agent or
  one chat session, checked between steps; an exhausted session stops before
  spending. `agent.session_token_usage` and `agent.reset_session_usage()`.
- Diagnostics report `discarded_tokens`, `session_token_limit` and
  `session_tokens_used`.

### Changed

- The user's real prompt is tagged `metadata["turn_start"]`, so tools can tell
  it apart from runtime-injected user messages (reminders, retry nudges).
- A routed step's discarded call counts toward usage, cost and budgets but not
  toward context calibration, which is now keyed on the model that ran the step.

### Limitations

- Early abort of a fast step needs an adapter that stops streaming when the
  text callback returns `False` (OpenAI-compatible and LiteLLM do). The native
  Anthropic adapter ignores that return value, so there the fast call runs to
  completion before escalating.
- Savings depend on the price ratio between the two models and on how often
  fast steps escalate; they have not yet been measured against live models.

## [2.1.0] - 2026-09-29

### Added

- Schema-budgeted automatic tool discovery for ordinary `Agent`, streaming and
  async runs. Large catalogs start with a small resident set plus discovery;
  authorized tool schemas load on demand. `DiscoveryPolicy` controls the
  initial count, schema budget and reuse. Discovery does not grant permission.
- Bounded, schema-fingerprinted discovery checkpoints for reuse across turns,
  revalidated against the current authorized catalog. Corpus-weighted lexical
  search supports authored `discovery_terms`, exact names and MCP metadata.
- Opt-in `progressive_skills=True`: advertise enabled skill metadata and load
  instructions on demand with fresh per-run state. Explicit/default skills
  retain their existing behavior; loading a skill grants no new tools.
- Optional `max_task_tokens` soft per-run budget. Budget stops retain completed
  tool evidence and mark work incomplete. Missing/partial input-output usage
  stops budgeted continuation; the iteration-cap summary also respects the
  budget. In-flight calls/retries can overshoot; this is not a spending cap.
- Usage diagnostics separate estimated request content from reported main and
  compaction usage, track prefix changes, and distinguish partial accounting
  and missing cache counters from complete reports. Cache hits are not assumed.
- `ToolOutput.from_records` provides bounded, field-selected model views while
  retaining canonical evidence for the host.
- Reproducible live fixture evaluations, 100–500-tool discovery benchmarks,
  loopback HTTP/SSE MCP failure-isolation tests, and a custom harness guide.

### Fixed

- Preserve native assistant tool calls and matching tool-result IDs when
  accepting wire-style chat history. Preserve provider finish reasons and
  expose incomplete output rather than treating every stop as success.
- Honor separate system prompts in OpenAI/LiteLLM calls, including compaction
  instructions. Improve summary chronology, exclude summaries from user-turn
  counts, and retain the newest user turn under tight compaction budgets.
- Normalize inclusive versus exclusive cache accounting without changing raw
  provider counters, including compaction usage and cost calculations.
- Prevent plugin tool/hook reactivation during chat cloning, isolate hook
  lists, and preserve host-supplied tools when skills contribute capabilities.
- Deduplicate shared tool guidance; bound skill descriptions; validate skill
  reference containment; avoid constructing unused builtin tool catalogs.
- Propagate nested tool failures through code-mode results and preserve
  streaming alongside tools. Extend MCP reconnect/session-affinity coverage.

### Validation and limitations

- Latest full Shipit regression: **4,514 passed, 31 skipped**; one collection
  warning. Targeted DRK integration after the final budget fixes: **87 passed**.
- Real Gemma 31B/Bedrock with controlled MCP data: 40-message session passed
  40/40 evidence checks with three compactions; a fresh 20-message stream passed
  20/20 with 537 text deltas, six completed tool calls and one compaction.
- Budget-enabled live fixture run: 10/10 scenarios, 42,040 input / 391 output
  tokens, including 2,368 reported cached input tokens. No universal cache
  savings, all-provider live coverage or production-connector reliability claim.
- The offline 500-tool benchmark reduced serialized request characters 89.1%
  while adding one request. This is not a billed-token or intelligence score.
- Existing plugin/hook composition is supported; executing Claude Code/Codex
  as a backend is not implemented. Progressive cross-turn skill-body deduplication
  and session-wide budgets remain future work.

See [controls and detailed validation](docs/progressive-agent-controls.md),
[efficiency measurements](docs/agent-efficiency-validation.md),
[discovery review](docs/tool-discovery-review.md) and
[custom harness composition](docs/guides/custom-agent-harness.md).

## [1.9.9] — 2026-08-19

Live-trace-driven fixes for Gemma 4 on Bedrock Mantle (and every model): fewer tokens, real cost, tools that actually work.

### Changed

- **`CORE_TOOLS` 25 → 13.** The deferred-tools resident set held twelve synonyms
  of the same capability (`run_code`/`execute_code`/`bash`, four "write
  structure" tools, `ask_user`/`ask_user_async`/`human_review`, …). A model
  choosing between them guesses right about a third of the time. Trimmed to one
  tool per capability; everything dropped stays reachable through `tool_search`.
  The deferred first turn drops from ~7.4k to ~3.7k Gemma tokens. `execute_code`
  and `describe_binding` are kept — code mode depends on them.
- **Gemma 4 real context window** in `get_model_limits`: 256K (31B / 26B-A4B),
  128K (E2B). Previously a low default made compaction fire at a fraction of the
  model's capacity ("it forgets things").

### Added

- **Gemma pricing rows** (26b / 31b / e2b) so a run's cost is not silently
  reported as `$0.00`. An unknown model still resolves to `None`, not a
  zero-rate default — unknown and free are different answers.
- **"Look before you ask"** in `DEFAULT_AGENT_PROMPT`: the agent searches for a
  referenced file/document/error with the tools it has before asking the user to
  provide it.

### Fixed

- **`$ref` / `$defs` inlining on tool schemas** (`llms/schema_prep.py`, wired
  into the LiteLLM adapter). Pydantic / FastMCP MCP servers emit `$defs` +
  `$ref` for nested argument models; OpenAI tolerates it but a strict
  OpenAI-*compatible* validator like Bedrock Mantle often does not — simple
  tools keep working, nested ones fail quietly, and the model reads as stupid
  rather than blocked. Each tool's parameter schema is now inlined and
  dialect-sanitized (cached, never-raising) before it goes on the wire. **Host
  params** (`max_context_tokens`, `file_token_limit`, …) are stripped off the
  wire — forwarding one is a 400 on a field never aimed at the model.

## [1.9.8] — 2026-08-19

Tool calling engages reliably on OpenAI-compatible endpoints that need it spelled out.

### Fixed

- **Send `tool_choice: "auto"` when tools are offered.** The LiteLLM adapter passed
  `tools` but never `tool_choice`. Most providers assume `auto`, but some
  OpenAI-compatible endpoints — notably AWS Bedrock's Gemma (`bedrock-mantle`)
  route, per AWS's own examples — only engage function calling when
  `tool_choice` is sent explicitly; without it the model narrates the call as
  prose and loops instead of emitting a structured call. A caller can still
  override (`"required"`/`"none"`) via `completion_kwargs`. Applies to both the
  streaming and non-streaming paths.

## [1.9.7] — 2026-08-18

Context accounting is real from the first turn, not an estimate.

### Added

- **Real per-model token counting** (`count_tokens`, `count_message_tokens`). Real
  counts via LiteLLM's tokenizer (already a dependency), memoised, with a safe
  fall-back to the `chars/4` estimate — never raises. For models LiteLLM only
  approximates (some Bedrock ids), the `TokenCalibrator` still refines against the
  provider's *actually reported* `prompt_tokens`, the true ground truth.
- **`Agent(fixed_prefix_tokens=…)`** — forwarded through both runtimes to the
  `Compactor`, so a host can pass a real system-prompt + tool-schema prefix count
  and compaction is accurate from turn one; the calibrator seeds and refines the
  rest. The accurate-from-turn-one path is: real count → calibrator refines.

## [1.9.6] — 2026-08-18

One flaky MCP connector no longer taxes the whole agent.

### Added

- **MCP resilience — circuit breaker + bounded retry** (`ResilientMCPTransport`,
  `CircuitBreaker`). An MCP connector is a live dependency; when one goes down,
  gets slow, or starts rate-limiting, it was re-dialled on every step and each
  attempt waited out the full transport timeout. Now a per-server breaker marks a
  server *open* after a few consecutive failures and fails fast (no network wait)
  until an exponentially-growing cooldown elapses; one success resets it. A
  rate-limit (HTTP 429 / JSON-RPC `-32029`) trips it immediately with a long,
  fixed cooldown — never hammer a server that asked us to slow down. The wrapper
  is transparent (`request`/`close` + attribute passthrough) and wired into
  `connectors.registry`, so every hosted (HTTP) and stdio connector is resilient
  by default. Failures still surface as the readable tool result the model
  already handles — this just stops the stall.

## [1.9.5] — 2026-08-18

Compaction fires at the *right* time, so long tool-heavy runs stay lean and stop overflowing the model.

### Added

- **Calibrated, prefix-aware context accounting** (`TokenCalibrator`). The
  compaction trigger ran on two systematic under-counts: it ignored the fixed
  prompt prefix (system prompt + tool schemas, ~16k tokens on a tool-heavy agent)
  because those live outside `messages`, and it estimated tokens as `chars/4`,
  which under-counts dense JSON tool output (~2.5–3 chars/token) — the shape that
  most needs compacting. Together they fired the trigger late enough to overflow
  the provider. Now a per-model EMA learns the gap between the estimate and the
  provider's real `prompt_tokens` (prompt-cache counters included, so a cache hit
  can't drag it down), and the `Compactor` counts the fixed prefix. The trigger
  and the retention target derive from one calibrated estimate; `estimate_tokens`
  stays a pure function. Clamped asymmetrically (floors at 1.0 — it can only ever
  compact *earlier*), model-keyed, warm-up gated. Fed from the exact view sent at
  each main completion, never the summary pass. Backwards compatible: no prefix +
  no calibrator reproduces the old messages-only estimate.

## [1.9.4] — 2026-08-16

### Added

- **Text-to-speech: bring-your-own-key.** `TextToSpeechTool(provider_keys={...})`
  lets a host pass an org's own OpenAI/Gemini/ElevenLabs key **at synthesis time**
  — the backend uses it directly and never reads the shared process env, so a
  multi-tenant server keeps `os.environ` clean per tenant. The tool's
  availability gate now also counts a host-supplied key (so a keyed provider is
  offered even when nothing is in the env), and each backend prefers an explicit
  `api_key` over its env var. Edge stays free with no key.

## [1.9.3] — 2026-08-16

The agent can't declare a coding task done on failing tests.

### Added

- **Verify-on-stop — evidence-gated coding** (opt-in `Agent(verify_before_stop=True)`).
  Wires the shipped verification ledger into the loop so the agent **cannot finish
  a turn that edited code without fresh passing tests**. As tools run, a
  `VerifyGate` records edits (a non-read-only tool that touched a verifiable file
  — a README/LICENSE edit never counts, and a *failed* edit never counts) and
  verify runs (a shell command matching the project's detected test command,
  by real exit code). When the model tries to finish, an edited-but-unverified
  turn is sent back with a "run the tests, read the failure, fix it" nudge
  (bounded, emits `verify_required`); once a matching command exits 0, it
  finishes. If it runs out of steps first, `verify_skipped` is emitted rather
  than a silent unverified "done". Off by default; **sync loop** (which the
  streaming path runs on) — async parity is a follow-up.

## [1.9.2] — 2026-08-16

More deliverables and more voices.

### Added

- **Text-to-speech: a Gemini backend + a pinnable default provider.** The `tts`
  registry now includes **Gemini** (`gemini-2.5-flash-preview-tts`, wraps the
  API's raw PCM into a playable WAV) alongside Edge (free) / OpenAI / ElevenLabs,
  and `TextToSpeechTool` takes a `default_provider` / `default_voice` (or reads
  `SHIPIT_TTS_PROVIDER` / `SHIPIT_TTS_VOICE`). A multi-tenant host can now pin an
  org's chosen voice provider while the model omits it — and with nothing set,
  selection stays free-first (Edge). An explicit per-call `provider=` still wins.
- **`present_file` — hand a finished file to the user as a deliverable.** After
  the agent generates or saves a file (an image, a spoken clip, a rendered PDF, a
  CSV), it *presents* it: the user gets a **downloadable, previewable card** the
  way ChatGPT/Codex surface an artifact, instead of a path buried in prose. Plugs
  into the runtime's existing artifact tracker (it declares the file's `path`),
  previews images inline via the vision bridge, and emits the `MEDIA:<path>` tag a
  send pipeline turns into an inline attachment. Sandbox-guarded (an optional
  `root_dir`); a builtin, so local and hosted agents both get it.

## [1.9.1] — 2026-08-16

Closes the ADK-vs-shipit token gap: the loop no longer restates its plan.

### Fixed

- **Re-announcement damping — the model stops restating the same plan**
  (`runtime_core.py` `step_request`, `prompts/reminders.py`). The last piece of
  the dithering story: a weak model kept announcing *"I will check the evidence
  and classify the urgency…"* across steps instead of acting, each restatement
  another model call (one benchmark: 3× the tokens for the same answer). When a
  step's narration is near-identical to one the model already gave this turn,
  a terse *"you already stated this plan — issue the next tool call or answer,
  don't restate"* line is appended to the end-of-context reminder. Reads only the
  assistant's own narration (no tool payloads), fires **only after** repetition
  is observed (a first honest plan is never discouraged), and never on the last
  step (which already forces the answer). Both loops, via the shared
  `step_request`. With duplicate-call suppression (1.9.0) and blind-call repair
  (1.9.0), this closes the three diagnosed causes of the ADK-vs-shipit token gap.

## [1.9.0] — 2026-08-16

Media generation, a leaner loop, agent rules, and the groundwork for
evidence-gated coding. Nine features, each its own tested change.

### Added

- **Media generation — the agent can make images, speak, and film.** Three new
  tools on one pluggable, availability-gated registry pattern (each backend
  declares a cheap `is_available()`; a tool is hidden unless a backend can run):
  - **`image_generate`** — OpenAI (`gpt-image-1`/`dall-e-3`) + LiteLLM long-tail;
    returned inline through the vision bridge. Extra: `[openai]`/`[litellm]`.
  - **`text_to_speech`** — Edge (free, no key) / OpenAI / ElevenLabs; returns a
    saved path + a `MEDIA:<path>` tag. Extra: `[tts]`.
  - **`video_generate`** — Fal / Replicate; blocks (submit→poll→download) and
    returns an MP4 path + `MEDIA:` tag. Extra: `[video]`.
  - **Model validation** on image + video: a permissive denylist rejects a
    clearly-wrong chat/text model (`gpt-4o`, `claude-*`) before the API call,
    while any plausible generation model (incl. new ones) passes.

- **Advanced file reading** (`shipit_agent/tools/file_extract/`). `read_file`
  now extracts office/web documents to clean Markdown — DOCX, XLSX (one table
  per sheet), PPTX (one section per slide), HTML, CSV/TSV, PDF — instead of
  returning binary soup. Availability-gated per format; `[files]` extra.

- **Agent rules** (`shipit_agent/rules/`). Durable policy at the agent *and*
  tool level — `Agent(rules=[...])`, `.shipit/rules/*.md`, and a tool's own
  `rules` attribute — scoped by path (`paths=["tests/**"]`) or tool
  (`tools=["bash"]`), priority-ordered. The house-style layer that complements
  skills' capability.

- **MCP schema cache + lazy register** (`connect(..., cache=True)`). A warm
  start rebuilds a connector's tools from an on-disk cache **without spawning
  the process**; the subprocess launches only when a tool is first called, so an
  unused connector costs nothing. Config-fingerprinted, atomic writes, TTL, and
  a first-call `ensure_ready` handshake seam.

- **Verification ledger** (`shipit_agent/verify/`) — the groundwork for
  evidence-gated coding. A tiny SQLite ledger where an edit marks the workspace
  dirty and only a matching test/build (exit 0) marks it clean
  (`passed`/`unverified`/`not_applicable`), `detect_verify_commands()` project
  sniffing, and the gate helpers. Ships the standalone library; the verify-on-
  stop loop guard follows as its own PR.

### Fixed

- **The loop stops dithering — duplicate read-only calls are suppressed, not
  re-executed** (`runtime.py`, `async_runtime.py`). A weak model that re-issues
  a read it already ran this turn now gets a terse "reuse the result" note
  instead of a re-run (one benchmark: 10 tool calls where 3 sufficed). Scoped to
  read-only by contract; different arguments always run; both loops.

- **Blind-call repair — a rejected call gets the tool's full signature back**
  (`runtime_core.py`). Under `deferred_tools`, a model that never saw a tool's
  schema and guessed a wrong argument name now gets the compact callable
  signature in the rejection, turning a dead bounce into a self-correcting retry.

## [1.8.1] — 2026-08-16

Human-in-the-loop, made first-class.

### Added

- **`@requires_confirmation` — first-class tool confirmation**
  (`shipit_agent/tools/confirmation.py`). A tool declares for itself that it
  needs a human "yes", with one decorator, wired into the existing permission
  gate and approval queue:

  ```python
  @requires_confirmation("Deletes files permanently.", impact="irreversible")
  class DeleteTool: ...

  @requires_confirmation("Large transfer needs sign-off.",
                         when=lambda a: a["amount"] >= 10_000)
  def wire_transfer(amount, to): ...
  ```

  It goes past a plain yes/no: a **`when(arguments)` predicate** makes it
  conditional (a cheap call runs free, only the dangerous one pauses); **impact
  levels** (`default` / `destructive` / `irreversible`) let a UI colour the
  approval card; it is a **per-tool floor** — `PermissionEngine.check` asks even
  under a bypass/allow mode, and only a hard deny outranks it; and because the
  answer flows through the existing approval machinery, a human can
  **approve-with-edit**. A broken predicate fails safe (asks, never skips).

### Fixed

- **A denied tool is final — the model no longer retries it.** After a human
  declined a tool, the result said only "was NOT run", which the model read as a
  transient failure and retried — re-prompting the human on every loop. The
  denied result now states the decision is final ("do NOT retry, rephrase, or
  pursue the goal another way; silence is not consent"), so the run stops after
  one denial. Applied to both the sync and async runtimes.

---

## [1.8.0] — 2026-08-15

The theme is a first-class, extensible platform: connections, providers,
plugins, and tools each become a clean drop-in directory — one unit per folder —
so adding one is a data edit, not a code change.

### Added

- **Connector catalog — connections as data** (`shipit_agent/connectors/`).
  Every integration is an MCP server described by one declarative
  `catalog/<name>/manifest.yaml`; the registry scans, validates, and
  **skips-invalid-with-a-diagnostic** (a typo never breaks the catalog).
  Ships **28 connectors** across developer, communication, productivity, data,
  business, and automation — GitHub, GitLab, Linear, Jira, Confluence, Sentry,
  Slack, Discord, Intercom, Notion, Asana, ClickUp, Todoist, Google Drive,
  Postgres, SQLite, Brave Search, Fetch, Google Maps, Airtable, Stripe, PayPal,
  Square, Filesystem, Playwright, Puppeteer, Memory, Cloudflare. `connect(name)`
  turns a manifest into a live MCP server, choosing the hosted (HTTP/SSE) or
  stdio transport and wiring the per-user bearer token.
- **Self-refreshing per-user OAuth** (`connectors/oauth_manager.py`).
  `OAuthCredentialManager` resolves the right user's token at call time and
  refreshes it transparently near expiry, recovers from a live 401 with one
  refresh, dedupes concurrent refreshes, and reports
  `connected`/`expired`/`disconnected` per connection for a dashboard.
  **38 provider presets** carry the authorize/token/refresh endpoints, so a
  connector's OAuth is one `register_preset(...)`. `TokenStore` is a small
  pluggable protocol with in-memory and `0600` file-backed implementations.
- **Provider catalog — every model, one profile-per-dir**
  (`shipit_agent/providers/`). Each provider is a `catalog/<name>/profile.yaml`
  (display name, auth env, adapter class, default model, capabilities) plus an
  optional `provider.py` for imperative setup. Ten ship: **openai, anthropic,
  bedrock, gemini, vertex, litellm, groq, together, ollama, shipit/echo**.
  `build_llm_from_settings` now resolves through the catalog first and falls
  back to the inline chain when PyYAML is absent — behaviour is identical, and
  a new provider is a dropped-in directory rather than a code edit. Profiles
  carry `fallback_models` for a coming failover layer.
- **Plugin system — extend the agent without editing it**
  (`shipit_agent/plugins/`). A plugin is a clean `catalog/<name>/` directory: a
  declarative `plugin.yaml` plus a `plugin.py` exporting `register(reg)`, where
  `reg` is a small `PluginRegistrar` the plugin uses to contribute **tools** and
  **lifecycle hooks**. Discovery draws from three sources in increasing
  precedence — **bundled**, a **user directory** (`$SHIPIT_PLUGINS_DIR` or
  `$SHIPIT_HOME/plugins`), and **pip entry points** (`shipit_agent.plugins`,
  opt-in via `SHIPIT_PLUGIN_ENTRY_POINTS=1` since they run installed-package
  code) — user plugins override bundled ones, and each source
  **skips-invalid-with-a-diagnostic**. Hook points map one-to-one onto the
  agent's `AgentHooks` surface, so a plugin hook is a real wired callback.
  `Agent(plugins=[...])` folds each plugin's tools and hooks in at construction.
  Ships two examples: `audit-log` and `word-count`.
- **`check_fn` tool availability gating** (`shipit_agent/tools/availability.py`).
  A tool declaring `requires_command` / `requires_env` / `check_fn` is stripped
  from the advertised set when its dependency is missing — its schema never
  costs tokens and the model never wastes a turn calling it. On by default;
  probes are TTL-cached (30s) with a 60s transient-failure grace.

### Changed

- **MCP servers connect in parallel** at registry build — 20 connectors no
  longer cost 20× the handshake latency. Registration stays ordered (collision
  handling unchanged) and a failing server re-raises exactly as before.

- **`build_llm_from_settings` is catalog-backed** but keeps its exact
  signature, `SUPPORTED_PROVIDERS`, the `bedrock` default, every `SHIPIT_*_MODEL`
  default, and all aliases (`vertex_ai`/`vertexai`, `echo`, `proxy`). Verified
  against a captured baseline: every provider returns the same adapter class and
  default model as before.
- **`s3://` image URLs** are recognised for Bedrock; base64 stays the default
  for every other provider, and images are ordered before text for Gemma.

### Validated live

- End-to-end agent runs (tools + `deferred_tools` + MCP) against **Bedrock
  (gpt-oss-120b), Vertex AI (Gemini 2.5 Flash & Pro), and LiteLLM→Bedrock** —
  reasoning events streaming, prompt caching active, and `deferred_tools`
  cutting turn-1 prompt tokens by **60–70%** with 61 tools held.
- computer_use gains **app control** (`list_apps` / `focus_app`) and a runnable
  Vertex-Gemini notebook example.

---

## [1.7.1] — 2026-08-12

### Added

- **Attachments on `stream()`** — `agent.stream(prompt, images=[...], files=[...])`
  now accepts the same image and file attachments as `agent.run()`, so a
  streaming caller can attach pictures, PDFs, and code/markdown files and
  consume events as they arrive.


---

## [1.7.0] — 2026-08-12

The theme is the working set: schemas for the tools a step can actually use,
cache hits for everything the step repeats, and recovery that waits out the
window instead of burning through it.

### Added

- **`Agent(deferred_tools=...)` — the tool catalogue on demand**
  (`shipit_agent/deferral/`). Tool paging, provider-agnostic:
  core tools keep their full schema in every request; every other tool is
  listed by *name only* in the system prompt until it is loaded. `tool_search`
  now finds **and loads** deferred tools — matches become directly callable
  from the next step, and the search result carries a one-line signature per
  loaded tool so the model can plan the call immediately. Calling a deferred
  tool directly also works (and loads it). `True` defers everything outside
  the core set; a list of names defers exactly those. The selection lives on
  `RuntimeCore`, so the sync and async loops share one behaviour and the
  parity test enrols it automatically. Code mode wins when both are enabled.
- **Backoff between LLM retries** — `RetryPolicy` gains
  `llm_retry_base_delay` / `llm_retry_max_delay` / `llm_retry_jitter`.
  Exponential with up to +25% jitter, in both loops; a 429 retried after half
  a second is a recovery, retried immediately it is two more 429s. The
  `llm_retry` event now reports the chosen delay. Set the base delay to 0 to
  keep the old immediate-retry behaviour.
- **`RetryPolicy(request_timeout=...)`** — per-request LLM timeout, forwarded
  to adapters whose `complete()` accepts a `timeout` kwarg (OpenAI, Anthropic
  and LiteLLM adapters now do; older custom adapters are detected and skipped,
  never broken). Without one, a hung connection hangs the run — `cancel()`
  only takes effect between steps.

### Changed

- **Prompt caching now covers the conversation prefix** on Anthropic-family
  models (native adapter and the LiteLLM path used by Bedrock/Vertex Claude):
  a third `cache_control` breakpoint on the last message means each step's
  request extends the previous one from cache, instead of re-billing the
  growing history as uncached input on every iteration.
- **Failed streaming attempts reset their tool-input parsers** before the
  retry, so a retried completion starts from clean state instead of appending
  fragments onto a dead parse.
- **`decision_llm` narration tokens are now tracked** — narration is a real
  model call; its usage lands in the run totals and `usage_tick` events
  instead of escaping cost accounting.

### Changed (second wave — validated live on Gemma / Bedrock Mantle)

- **Async loop parity, for real**: the async runtime now actually invokes
  compaction and the argument gate (both existed on `RuntimeCore` but were
  never called on the async path — an async run past the window just sent an
  oversized request; an empty structured call just ran). The sync loop's
  nudge-on-stall now uses the shared `RuntimeCore` decision too, retiring a
  stale pre-fix copy.
- **Compaction reuses its checkpoint** instead of writing a brand-new summary
  on every step past the threshold, and the summarizer's own tokens are
  counted in run usage.
- **Narration economy**: `agent_observation` is now always composed from tool
  metadata — free — so narration spends its one completion per step on the
  `agent_decision` line only. (Previously a configured `decision_llm` was
  called twice per iteration.)
- **Two new healed tool-call formats**, both observed live from Gemma 4 on
  Bedrock Mantle: a declared tool name glued to a pseudo-JSON object
  (`tool_search{query: "…"}`, unquoted keys, non-ASCII verb prefixes) and
  Python keyword-call syntax (`weather_lookup(city="Paris")`). Identity is
  the model's own literal tool name; junk-key wreckage still fails the bar.
- **Native `bedrock_mantle/` routing**: `BedrockChatLLM` prefers LiteLLM's
  native Bedrock Mantle provider when a Bedrock API key is present
  (`BEDROCK_MANTLE_API_KEY` — the provider authenticates by Bearer token,
  not SigV4; routing there without a key 401s, verified live). SigV4-only
  environments keep the OpenAI-compatible shim. Accepts
  `bedrock_mantle/<id>`, `bedrock/<id>`, or a bare id.
- **Stream classification**: `final_answer`, `agent_decision`,
  `agent_observation`, `tool_group_*`, `tool_arguments_rejected`,
  `artifact_created` and `skills_selected` are now canonical — a reconnecting
  client no longer silently drops the answer or the record that a call was
  refused. `tool_arguments_rejected` joined the public `EventType`.
- Bedrock-Anthropic pricing entries carry `cache_read`/`cache_write` rates
  (0.1×/1.25× of input), so cached tokens no longer price at $0 there.

### Added (third wave — media, MCP robustness)

- **Attachments**: `agent.run(prompt, images=[...], files=[...])` — images by
  URL/path/base64 (vision models); text/markdown/code files inlined as
  fenced blocks (every provider); PDFs as native document blocks where the
  provider reads PDF. `Agent(media_parser=...)` now actually works (the
  documented example used to raise `TypeError`).
- **`read_file` can see** — PNG/JPG/GIF/WebP return the image itself to the
  model instead of UTF-8 replacement soup; PDFs attach as documents.
- **The vision bridge** — any tool result carrying `image_base64` metadata
  (computer_use screenshots, MCP image results, `read_file`) becomes a
  user-turn image block on the next step, in both loops. Only the newest 3
  images ride each request; older ones become a one-line stub.
- **`Message.content` may be a block list**; `Message.text` extracts prose.
  Eviction, truncation, compaction and context tracking all handle blocks
  (images estimate at a flat ~1,500 tokens).
- **MCP robustness**: exposed tool names are sanitized unconditionally
  (`deepwiki**ask_question` → `deepwiki_ask_question`; the raw name still
  goes on the wire); two servers exposing the same name no longer crash the
  run (the later one is re-exposed as `{server}__{name}`); both subprocess
  transports enforce a per-request timeout (60s default) so a wedged server
  can't hang the run; a crashed-and-respawned server is re-handshaken before
  its next call; the server's `initialize.instructions` now reach the system
  prompt as one `## MCP server:` block, and the boilerplate per-tool MCP
  guidance line is no longer repeated under every tool.

### Added (fourth wave — connections, sub-agents, orchestration)

- **Connection cards** — a connector called with no credential now files a
  connection request and returns an actionable result ("Connect Slack — it
  needs a token"), so the runtime emits its `connection_requested` card and
  the run continues, instead of a dead-end "not connected" string. The
  `/login` parity. All 17 connectors.
- **`orchestrator` role** — a lead agent that plans, delegates independent
  pieces to specialist sub-agents (`sub_agent` + `plan_task` + synthesis
  tools), and combines their reports. `Agent.for_role("orchestrator", ...)`.

### Added (seventh wave — tool depth & plan workflow)

- **bash tool depth** — 600s timeout ceiling (was 120s); an opt-in
  `unrestricted=True` mode that allows redirects, heredocs, pipes-to-file and
  command/process substitution (the safe conservative filter stays the
  default); and a companion `bash_job` tool to poll or kill background jobs
  by id. A rejected command now returns
  an error result instead of raising (a raised tool exception could crash the
  run).
- **`multi_edit`** — a batch of exact-string edits applied to ONE file
  atomically: edits apply in order to an in-memory
  copy and write once; if any fails, nothing is written. Same read-gate,
  mtime staleness, and UTF-8 refusal as `edit_file`.
- **git worktree isolation** — `git_ops` gains `worktree_add` /
  `worktree_remove` / `worktree_list` so an agent can work on an isolated
  branch or worktree, in isolation from the user's working tree.
- **Readability web extraction** — `open_url` now returns structured markdown
  (headings, lists, paragraphs) with nav/header/footer/aside/script dropped,
  instead of flat tag-stripped soup that buried the signal.
- **Compaction re-grounding** — after a fresh compaction the most-recently-read
  files are re-read from disk and injected as current contents, so the model
  works from the code, not a prose summary of it. Restores the read-gate for those files.
- **Plan mode as a workflow** — a `present_plan` tool: in plan mode the agent researches read-only, then submits a
  structured plan (title + ordered steps) that is captured and surfaced for
  approval via the interactive-request channel, instead of plan mode being a
  bare deny-gate.

### Added (sixth wave — long-run trust & polish)

- **Read-before-edit gate is reset at compaction** — fixes a silent
  correctness bug: after a file's contents were summarized out of context,
  `read_files`/`read_file_mtimes` still claimed it was read, so `edit_file`
  allowed a write against contents the model could no longer see. Compaction
  now clears the gate, forcing a cheap re-read before the next edit.
- **Higher default iteration budget** — `Agent.max_iterations` 4 → 12 (16
  with skills). A real multi-step task (read several files, edit, test, fix)
  no longer gets cut to a summary before the context window is the real constraint.
- **Larger `read_file` window** — 250 → 2000 lines, 12K → 80K chars. Less paging, fewer edits against unseen regions.
- **End-of-run summary** — a `run_summary` event (and `run_completed.summary`)
  closes every run with iterations, tool calls, compactions, token usage, and
  an estimated cost. Canonical
  for reconnecting clients. `FunctionTool(read_only=...)` also gained a
  three-state default (`None` = use the name heuristic).

### Added (fifth wave — parallel reads, native structured output)

- **Read-parallelization from tool contracts** — a tool group where every
  call is read-only (grep, glob, file reads, lookups) fans out concurrently;
  any group containing a write/send/mutate stays serial and ordered. This
  both fixes a latent race (two `edit_file`s to one path racing across
  isolated state copies) and delivers fast batched-read execution.
  Shared decision on `RuntimeCore.read_only_calls`, so both loops agree.
  `FunctionTool(read_only=True)` lets a caller declare a pure function
  parallel-safe.
- **Native `response_format` structured output** — when `output_schema` is
  set, the tool-less final/synthesis turn now sends the provider's native
  `response_format` (guarded by `accepts_kwarg`), guaranteeing parseable
  JSON where the provider supports it. Never applied mid-loop (JSON-mode
  would suppress tool calls); the prompt-instruction + validate-with-retry
  path remains the fallback.

### Fixed (sub-agents)

- **The sub-agent's system prompt was the delegator's text.** Every
  general-purpose sub-agent was told *how to delegate* instead of that its
  final message is the whole deliverable. Split into a child-facing
  `SUB_AGENT_SYSTEM_PROMPT` (final-report contract: your final message is all
  the parent sees; don't ask the human; lead with the answer then the
  evidence) and the parent-facing `SUB_AGENT_PROMPT` (now the tool's
  `prompt_instructions`).
- **`agent_type` re-granted tools the parent didn't have.** `for_role`
  re-added the role's full builtin set on top of the inherited subset — a
  read-only child regained `write_file`/`bash`, and 7 roles even regained
  `ask_user_async` (a background child could block on a human nobody was
  watching). The role agent's toolset is now intersected back to the
  inherited set minus the never-inherited human-interaction tools.
- **Sub-agents could hang the parent forever.** `SubAgentTool(timeout=...)`
  bounds every collect; on expiry the future is cancelled and a failed
  result is reported. Added `close()` / `__del__` so the thread pool is
  released (was leaking non-daemon threads that also wedged interpreter
  exit).

### Fixed

- **Eviction no longer corrupts persisted sessions.** With
  `evict_prior_tool_outputs=True` (the default), the evicted stubs were being
  written back to the session store — turn 3 permanently destroyed what turn 1
  retrieved, for replay, audit and every future turn. Eviction is now strictly
  a per-request view: the store always keeps the original transcript. Both
  loops.

---

## [1.6.3] — 2026-08-10

The theme is spending: what a turn is charged for, and what it gets back.

### Added

- **`Agent(reminder=...)` and built-in end-of-context reminders** — a short
  instruction placed after the whole conversation, where a model attends most
  reliably. Three built in, one per phase of a turn, so exactly one applies at
  a time and none of them is boilerplate: before anything has been retrieved
  the risk is invention, once something has it is answering from too little of
  it, and on the last step it is spending that step on a call that cannot run.
  Appended to a per-call copy of the message list, so it is rebuilt each step,
  never stacks, and never enters the saved session.
- **`Agent(evict_prior_tool_outputs=True)`** — earlier turns' tool payloads are
  replaced with a short notice. A message list is cumulative across turns as
  well as within one, so a search that returned fifteen thousand characters in
  turn one was billed again on every request of turn two and three, long after
  the model had written whatever mattered into its answer. The call, its name
  and its arguments stay — those are what stop the model searching for the same
  thing twice, and they are a few tokens against the thousands they replace. No
  message is dropped: a tool result removed while its assistant tool-call
  message remains is a malformed conversation some providers reject outright.
- **`decision_llm` writes the progress narration** — opt-in, and only when the
  primary model produced no prose of its own. A small model spends its whole
  completion on the tool call (14 to 16 tokens, measured on Gemma), so there is
  nothing to prefer and a label built from the tool name is all that was
  honestly available: `agent_decision` read "Asking question
  openai/openai-python." and `agent_observation` read "Asked question
  openai/openai-python." Decision prompts carry the request, the previous
  observation and the pending call — never the conversation, never a tool
  payload. Observations get a 500-character head of each result, because an
  observation that cannot see what came back can only restate the tool's name.
  Roughly 500 tokens for a two-tool turn. Omit `decision_llm` and nothing extra
  is called at all.

### Changed

- **Tool rules moved into the tool section.** The same instruction is followed
  far more reliably next to the tools it governs than a few paragraphs earlier
  under a general heading. The depth rule was the proof: given fifteen search
  hits and a request for detail, the model opened one and answered from it.
  Rules now sit under `# Tools` directly above the listing, with families as
  `##` subheadings, and are emitted only when tools are attached.
- **Tool descriptions are no longer repeated in the prompt.** Every description
  is already in the JSON schema the provider requires, and that copy is the one
  the model selects on. Measured on a 43-tool agent, the second copy was 15,286
  characters — about 3,800 tokens — re-sent on every step of every turn. What
  stays is what the schema has no room for: family, read-only status, origin.
- **The final step is sent without tool schemas.** A tool call emitted there
  has no iteration left to run in, so the run ends with the model having
  announced work instead of doing it. Withholding them forces the answer and
  drops the largest fixed cost in the request from the longest prompt of the
  run. A single-step agent keeps its tools.
- **Both loops share one step-request decision.** The async runtime builds its
  own request and had received none of the above; `RuntimeCore.step_request`
  now returns the messages and schemas for a step and both loops call it. A
  test asserts neither defines its own.

### Fixed

- **A call that asks for everything is not run.** Healing only inspected calls
  written as text; a call arriving through the provider's tool-call field
  skipped it entirely, and a weak model produces wreckage there too — observed
  live as `search_echo({",'query'": ""})`. Keys that clean up to a declared
  parameter are repaired; a call supplying no usable argument to a tool that
  declares it needs one is refused, with a sentence naming what to pass.
  Deliberately not a per-parameter `required` check: a schema's required list
  does not hold for every valid invocation.
- **Tool calls are validated against their own schema.** A name check asks
  "could this be a parameter?"; a schema check asks "is this *the* parameter?"
  — which is what matters when a filter is optional and a missing one means
  "return everything". Nameless argument objects are matched to the tool whose
  schema they satisfy, and list-valued parameters arriving as JSON strings are
  coerced.
- **Invented data is no longer presented as retrieved.** Asked for the latest
  cases, an agent called nothing and returned a table of case IDs, names and
  dates, describing them as retrieved. Every row was invented and both search
  tools were attached. An answer that is merely wrong can be argued with; one
  that claims a retrieval it never performed cannot.
- **A greeting is no longer read as a stall.** "…just let me know" matched the
  "let me" intent marker, so the runtime nudged and the model's apology was
  concatenated into the answer. Fixed structurally rather than by excluding the
  phrase: a stall is a *bare* announcement, so a reply ending in a question or
  saying more than one thing is not one.
- **`FunctionTool` no longer advertises `**kwargs` as a required parameter.**
  It has no default, so it landed in `required` — telling the model to invent a
  value for `**_ignored` and making the declaration useless for validation.
- **The reasoning channel is searched for tool calls** when the model produced
  thinking but no answer and no calls — the shape that means the call was
  written into the thinking, where nothing previously looked.

---

## [1.6.2] — 2026-08-10

### Added

- **`Agent(observability="auto")`** — runs report themselves through
  shipit-watcher with no wiring: traces, the agent graph, scores, datasets
  and the local ledger. Attaching it used to mean building a
  `WatcherExporter`, passing it as `trace_store` and remembering to flush,
  which is the kind of friction that ends with tracing on in one service
  and forgotten in the rest. `"auto"` is safe as the default because
  watcher answers "am I configured?" itself — no credentials means nothing
  is emitted rather than an error, and a missing package falls through. Set
  `True` to force it, `False` to refuse it; an explicit `trace_store` still
  wins.
- **`WatcherExporter`** — the `TraceStore` behind it. Watcher's API is
  context managers and an agent reports events after they finish, so open
  scopes are held per trace and closed on the matching end event. A run
  that dies with a tool still open has its scopes closed anyway.
- **`max_tool_output_group_chars`** (default 48,000) — bounds a whole turn,
  not just one result. The per-result cap let four tools return 100,000
  characters each and pass 64,000 through, every one of them individually
  "under" the limit.

### Changed

- **Progress narration prefers the model's own words.** A model that calls a
  tool usually says why in the same response, and that sentence is better
  than any label composed for it, was already paid for, and improves as the
  model does. Composition is now the fallback for when it says nothing.
- **Observations report what the tool said about itself** — from
  `metadata["summary"]`, and nothing when the tool said nothing. An earlier
  draft read the payload instead, pattern-matching keys like `total` out of
  JSON; only the tool knows whether its total counts results, pages or
  bytes, so that was the runtime inventing a fact and stating it with
  confidence.

### Fixed

- **The narrator no longer conjugates namespaces.** It made a verb of
  whatever came first in a tool name — right for `get_echo`, wrong for
  every `<namespace>_<thing>` an MCP server exposes. `rl_search` narrated
  as "Rling search" and `slack_post_message` as "Slacking post message".
  Leading words are conjugated only when they are verbs; anything else
  reads as "Running rl search", which is honest about not knowing the tool.
- **A repeated tool call is answered once.** Same tool, same arguments,
  byte-identical output — the model is told it already has that result and
  to change the arguments, instead of being handed the same 138,000
  characters a fourth time. The tool still runs and its output is still
  compared, so a changed answer is returned in full.
- **A truncated result says what it dropped.** The extract now reports how
  many characters went and how to ask for them, rather than only that it
  was "shortened".
- The default prompt now says independent tool calls belong in one
  response. Every tool group in a reported run held exactly one call — not
  a runtime limit, the runtime takes a list; the prompt had never mentioned
  it. Turns are what cost, not calls.

---

## [1.6.0] — 2026-08-10

### Changed

- **Progress narration no longer calls a model.** `progress_summaries=True`
  spent one extra LLM call per iteration, and with no `decision_llm`
  configured it spent them on the run's own model — so watching a run
  roughly doubled its model calls and its bill, on the expensive model, to
  produce a paraphrase of data the runtime was already holding. The
  summaries are now composed from the tool calls and their results:
  `Reading guests.csv.` before, `Read guests.csv.` after, and a failure
  named as a failure rather than folded into the sentence. Same events,
  same payloads, no second model, no added latency.
- `decision_llm` is still accepted so existing callers keep working, and is
  no longer used for anything. The dead prompt-building helpers it needed
  (`_call_progress_model`, `_recent_public_context`, `_bounded_text`) are
  gone.

### Fixed

- **`shipit chat` was two model generations behind the rest of the CLI.**
  It kept its own provider→model table, so `--provider anthropic` gave
  `claude-3-5-sonnet-latest` in the REPL and `claude-sonnet-5` everywhere
  else — same CLI, same flag, different model, with nothing on screen to
  say which you had. OpenAI was still on `gpt-4o-mini`. The curated catalog
  is now the single source of truth wherever it has an opinion, and a test
  pins the two together. Providers the catalog does not cover keep their
  own defaults rather than being blanked.
- **`shipit doctor` prints a report instead of a dataclass.** It printed
  `DoctorReport(checks=[DoctorCheck(name=…` — one 2,000-character line you
  had to read like a stack trace, for a command whose entire purpose is to
  be scanned. Failures and warnings now come first and carry their details;
  passing checks are one line. `--json` for the full structure, and a
  failing check is a non-zero exit in both — so `shipit doctor && deploy`
  stops at a broken agent, and a script piping `--json` to `jq` cannot see
  success where the terminal showed a failure.
- **A wrong API key says so.** Any uncaught error from a command printed a
  traceback, so the usual first-run failure — bad or missing credentials —
  arrived as thirty frames of the provider SDK with a 401 at the bottom.
  The message is now summarised, credential failures name
  `shipit doctor --provider <name>` as the way to find the variable, and
  `SHIPIT_DEBUG=1` still prints the traceback in full. Ctrl-C exits 130
  rather than reporting itself as a crash.

---

## [1.5.1] — 2026-08-08

### Added

- **Guides for three features that shipped without them.** Triggers,
  delegation, and agents as tools each had public API and no page
  explaining when to reach for it.
- **`SqliteTriggerQueue`, `InMemoryTriggerQueue`, `fire_all`,
  `DelegationPolicy` and `DelegationAdvice` are exported from the package
  root.** Found by checking that every import in the new guides resolves:
  `TriggerRegistry` was exported without the queue you configure it with,
  so the durable setup — the default anybody running this in production
  wants — could not be written from the top-level import at all. A test
  now pins the surface the documentation uses.

---

## [1.5.0] — 2026-08-08

### Added

- **`AgentTool` — an agent as a tool.** Wrap any agent and hand it to
  another as one focused callable, so a researcher, a reviewer and a
  writer become tools a coordinating agent picks between by description.
  Unlike `sub_agent`, which builds a child from the parent, this delegates
  to an agent you configured yourself — its own model, its own tools, its
  own session if you give it one. Nested events surface through the
  parent's stream, so a delegated run is visible rather than a silence.

### Fixed

- **A failing child no longer ends the parent's turn.** `AgentTool` let a
  child's exception propagate, so one provider being down took the whole
  run with it. Every other tool reports failure as a result the model can
  act on; this one does now too, and the parent can say so, try something
  else, or answer without it.
- **Delegation cannot recurse forever.** An agent holding a tool that
  wraps an agent holding the same tool would recurse until something ran
  out. `sub_agent` already capped this; `AgentTool` is the same hazard by
  another name, so it shares the counter rather than keeping its own — and
  the refusal says to do the task directly, because a cap that does not
  name the alternative just gets retried.
- **A child that returns nothing is no longer reported as success.**

---

## [1.4.0] — 2026-08-08

Scheduled jobs stop sharing one agent, skills come from the project, and
tool output streams while it is produced.

### Added

- **Per-job agent configuration.** Every scheduled job carried the same
  process-wide agent, so "summarise the inbox hourly on a cheap model" and
  "audit the repo nightly on a good one" could not coexist. A job now
  persists its own provider, model, role, project root, runtime mode,
  permission mode, guardrails, MCPs, connections, skills and iteration cap
  — `ScheduledAgentConfig`, resolved per job by `ScheduledAgentFactory`.
  The SQLite store migrates itself: existing databases gain the new
  columns on open, and a job written by an older version still runs.
- **Project skills.** `discover_project_skills` and `load_markdown_skill`
  read skills from the repository the agent is working in, so a team's
  conventions live beside the code they describe rather than in a
  configuration screen.
- **Streaming tool output.** `ToolOutputChunk` and `ToolRunOutput` let a
  long-running tool report as it goes instead of arriving whole at the
  end.
- **Concurrent web search.** `web_search` accepts `queries` as well as
  `query` and runs them in parallel. Either, never both — an empty call
  answers with which of the two to pass.

### Fixed

- **A permanently broken scheduled job now pauses.** Failures were counted
  and nothing acted on the count, so a job whose provider was gone ran
  every interval for as long as the daemon lived, burning quota and
  filling the log with one repeated line. Paused after five consecutive
  failures — paused rather than deleted, because the configuration is
  intact and `jobs resume` is one command. Resuming clears the count, so a
  job somebody fixed is not paused again by the history that paused it.
  `max_consecutive_failures=0` switches the behaviour off.

---

## [1.3.3] — 2026-08-07

### Added

- **Breadth as a structural signal.** "Go through every document attached"
  names no number and no filename, so counting lists, targets and quantities
  missed it — and 1.3.2's corroboration floor would then have declined it.
  A distributive determiner over a noun ("every document", "each of our
  repos", "all the open PRs") now counts. It is grammar rather than
  vocabulary, so it holds for wording nobody anticipated, and it reports no
  count: breadth says "more than one", not how many, and inventing a number
  would feed a fake quantity to the `min_items` filter. An adverbial "all"
  — "is it all good", "tell me all about it" — is not breadth.

---

## [1.3.2] — 2026-08-07

### Fixed

- **A model may no longer invent a decomposition.** Asked "Can you look for
  the latest AI news?", Gemma 4 answered `decompose: true, items: 3, "news
  can be split by topic or source"` — three sub-agents for one web search,
  and not one of those topics appears in the request. The assessor was
  asking "could this be split?", and almost anything could. It now counts
  only the pieces the task itself names, is told plainly that a single
  search or a single read is one call, and a model's yes must be
  corroborated by something actually in the text. The structural floor
  already raised a model that undercounted; it now also declines one that
  overcounted. The count it saw is still reported — overruled, not erased.

---

## [1.3.1] — 2026-08-07

### Fixed

- **`delegation=` no longer attaches `sub_agent` on every turn.** Asked
  "look for the latest AI news", an agent with automatic delegation on
  spawned three research sub-agents instead of running one web search. The
  tool was attached unconditionally on the reasoning that a model deciding
  mid-run to delegate must find it there; measured against a smaller model,
  that reasoning fails — a tool on the table gets used, and given a choice
  between a search and a research crew it takes the crew. The policy already
  judges each task for the directive, and the toolbox now follows the same
  judgement. An explicitly passed `SubAgentTool` is untouched.
- **`sub_agent` refuses a task with no substance in it.** Observed:
  `sub_agent(task=",")`, which the tool accepted, spending a model call to
  return an error. A child sees nothing of the parent's conversation, so the
  task is its entire brief. The refusal names the alternative, because one
  that does not just gets retried.
- **Background delegation says there is no "later".** The tool and the
  directive now state that anything started with `background=true` must be
  collected in the same turn — a run ends with its answer, and an
  uncollected task is discarded. Without this, models announced background
  work and promised to report back on results that were never coming.
- A dashboard blueprint f-string that only parsed on Python 3.12+.

---

## [1.3.0] — 2026-08-06

An agent you have to ask is a tool. An agent that reacts is a colleague.
This release is the second half: **triggers** — something happens, and the
agent runs.

### Added

- **`shipit_agent.triggers`** — a trigger registry, a durable queue, and a
  worker loop.
  - `registry.on("gmail")` decorates a function that turns an event into a
    prompt. A trigger builds a *prompt*, not an agent: the run stays on the
    agent you already configured, with your credentials, permissions and
    budget, rather than a second agent nobody is watching.
  - `registry.fire(source, data)` **records and returns**. It runs nothing.
    A webhook must answer in milliseconds and an agent takes seconds; a
    sender that times out delivers the same email again.
  - `registry.drain(agent)` runs what is queued and reports each run.
  - `registry.run_forever(agent, stop=…)` is the worker, stoppable.
- **`SqliteTriggerQueue`** — the default, and durable on purpose. An event
  that arrives while nothing is running must still be there afterwards, or
  "runs on every email" is a claim that fails quietly at 3am. Claiming takes
  the row, so two workers can drain one queue; an abandoned claim expires
  rather than stranding the event.
- **Poison-event handling** — an event that fails `max_attempts` times stops,
  instead of hiding everything queued behind it.
- **`fire_all()`** for batches, and `registry.summary()` for "what is wired,
  what is waiting" — the data behind a Live badge.

### Notes

A handler returning `None` is how a trigger filters: only RSVPs, only
failures. That is a skip, not an error, and it still consumes the event.

`InMemoryTriggerQueue` is named the way it is to be hard to reach for by
accident — it is for tests.

---

## [1.2.0] — 2026-08-06

One question, asked of every surface: **can you see what the agent did?**
A run now reports itself well enough to draw a product from — and, where the
agent used to answer and forget, it can leave something behind.

### Added

#### Watching a run

- **The tree view** — the *shape* of a run instead of its prose: every call
  named with its status, the opening intent labelled "Understanding request",
  each later paragraph a "Decision", the last one the "Final answer". On a
  terminal it redraws in place while the run proceeds, keeping the trunk open
  (`├─ working…`) until it ends, then erases the draft and writes one clean
  tree. `agent.run_live(style="tree")`, `render_tree(events, detail=True)`.
- **The live panel** — an HTML chat card that redraws in a Jupyter cell as the
  agent works: tokens land with a caret, tool rows appear in flight and
  settle, real output folds away behind each call, cards interrupt the flow,
  and the footer counts tokens. `watch(agent, prompt)`, `shape="tree"` for the
  tree, `render_chat_html(events)` for a finished run. Every selector is
  scoped so the styles cannot leak into the page around it, and redraws are
  throttled — a full re-render per token is O(n²) DOM churn that stutters
  exactly when the answer gets long.
- **The UI timeline** — the runtime's events translated into what a frontend
  draws: `reasoning_summary`, `tool_group_started`, `tool_call_started`,
  `tool_call_completed`, `agent_decision`, `artifact_created`,
  `final_response`. Plain JSON, and causal — a group's settled title arrives
  in its `completed` step, so a client never has to undraw a row.
  `stream_timeline(agent, prompt)`; `render_markdown(events)` prints the same
  run as a report.
- **Progress narration** — `Agent(progress_summaries=True, decision_llm=…)`.
  A second, cheap model says what the agent is doing while it does it. It
  never reads the system prompt or `reasoning_content` and is called with
  `tools=[]`, so what it reports is what an observer could have watched
  happen; a failure emits `progress_summary_failed` and the run continues.
  Off by default: it adds a real LLM call per step.
- **Tool groups** — one per iteration, carried on `tool_called` /
  `tool_completed` as `group_id`, so a UI can draw one expandable box per turn
  (`2 tools · 13.0ms`) however much narration lands between the calls.
- **`final_answer`** — the answer as its own event, just before
  `run_completed`, so a client does not have to infer which event carries it.

#### Leaving something behind

- **Apps** — `list_blueprints`, `create_app`, `set_app_binding`, `use_app`,
  shipped as builtins under `<project>/.shipit/apps`. The agent writes a
  program into the workspace, wires resources into it, and runs it — today,
  and next week, with no model in the loop. An app is a directory with
  `app.py` exporting `run(input, env)`; it runs in a subprocess with no
  credentials, and its `env` crosses the same capability bridge code mode
  uses, so every resource call is gated exactly as the equivalent tool call
  would be. An app sees only the bindings its manifest names.
- **Six blueprints** — `report`, `csv_summary`, `page`, and three that produce
  something worth looking at: `dashboard` (headline cards and a bar chart),
  `sheet` (column letters, row numbers, flagged cells) and `workflow` (a
  pipeline as boxes and connectors). All self-contained — no CDN, no fonts, no
  script tags — because an artifact that needs the network is not one you can
  send anyone.
- **Artifact cards** — a file a run produced is a card, not a path in a log:
  `Q2 Kickoff Brief · Doc · Click to open`, in the panel, the tree and the
  timeline. Any tool that declares a path in its result metadata gets one.

#### Reaching further

- **Automatic delegation** — `Agent(delegation=True)`. The `sub_agent` tool is
  guaranteed to exist, built from the agent's own LLM and its read-only tools;
  the task is sized by a model (`ModelAssessor`, one cheap cached call) with a
  structural count as the fallback and the floor; and the directive is
  appended to the *task*, not the system prompt — measured against Gemma 4,
  that difference is 0 delegations versus 6. It never delegates behind the
  model's back.
- **Connection requests** — the registry knew what was connected; nothing
  turned "I need Slack" into something a user could answer. The agent's
  request now emits `connection_requested` from both loops, the panel draws a
  card with the reason, and `registry.resolve(id, accepted=…, credential=…)`
  closes the loop — on accept the credential is stored, so the next state
  check reads CONNECTED rather than asking again.

### Fixed

- The async runtime's `tool_completed` was missing `tool` and `call_id`, so
  its transcript could only guess which outcome belonged to which call.
- `read_file` produced artifact cards for files it merely read.
- An artifact card split the tool group that made it.
- `run_live()` raises on an unknown `style` instead of silently rendering the
  default view.
- `write_transcript()` accepted `title` and `model` but dropped `prompt`.
- `use_app` wrote a file and never declared it, so the run produced a page and
  the transcript showed a JSON blob.
- Apps ran in their own install directory, so an app given
  `path="guests.csv"` found nothing. `AppStore.run()` runs them where the
  agent works.
- `deny=["*"]` denying allow-listed tools is now documented where you meet it,
  with the correct pattern (`allow=[…], default_decision=DENY`) beside it.

### Notes

- `progress_summaries` and `delegation` are both **off by default**. Each adds
  real LLM calls, and a runtime that doubles your bill on upgrade is not one
  you can trust.
- Two live notebooks ship with their outputs committed, run against
  `bedrock-mantle/google.gemma-4-26b-a4b`:
  `74_live_streaming_gemma.ipynb`, `75_live_ui_and_subagents.ipynb` and
  `76_apps_and_analysis.ipynb`.
- Still open, and named rather than hidden: the async runtime has no progress
  narration and no tool groups, and `Agent.decision_llm` sits second in the
  field order, so `Agent(llm, "prompt")` positionally assigns the prompt to
  it. Both are tracked in `docs/design/cloudflare-os-gap.md`.

---

## [1.1.0] — 2026-08-06

A single release focused on one question: what does an agent *look like* while
it works, and what should it be allowed to do while you are not watching?
Studied against Cloudflare OS (open source) and adapted rather than copied —
the design notes, including what was deliberately not ported and why, are in
`docs/design/modern-agent-upgrade.md`.

### Added

- **The Narrator** — a transcript instead of a log. Every tool call renders as
  a human verb and target (`Read app.py`, `Ran code const risk = scoreAcc…`),
  consecutive calls with no prose between them collapse into one row, and the
  run closes with tokens and cost. Present tense in flight, past tense once it
  lands; in-place on a TTY, byte-stable when piped. `agent.run_live(style=
  "modern")`, `shipit code --style`, `/style` in the REPL. The 50-tool verb
  table is a set of defaults — `register_verb()` overrides any of it, and
  unknown MCP tools narrate through real English morphology rather than
  crashing on an exhaustive match.
- **Tool contracts** — every one of the 51 built-ins now declares what it *is*
  (`read_only`, `action_kind`, `implements_revert`, `await_decision`,
  `auto_approvable`, `destructive`) instead of being guessed from its name.
  Before this, exactly one tool declared `read_only`.
- **Deferred approvals** — a side-effecting call the policy marks `ask` is
  queued rather than blocked on, so the agent finishes and you review the
  batch. Auto-approval rules key on a stable `action_kind` tag, applied in
  order, never past a manual gate, and requiring both the contract's verdict
  and your enabled rule. `shipit code --defer-approvals`.
- **Lockdown** — once a tool reports it returned sensitive data, the run may
  only make observations; every action is denied for the rest of it. Closes a
  real hole: nothing previously stopped an agent reading your customer list
  and posting it to Slack in the same turn.
- **Code mode** — `Agent(code_mode=True)` collapses connectors into an `env`
  of bindings reachable from one `execute_code` call, with `describe_binding`
  for on-demand discovery. Measured on the real catalogue: 25,932 → 11,174
  tokens per model call, **57% smaller**. `env` reaches the parent over a
  capability bridge — the code runs in a subprocess holding a socket, not
  credentials, and every binding call is gated exactly as the direct tool call
  would be.
- **Connections** — `connections` lists what is connected, what needs
  authenticating and what is missing, with per-auth-kind guidance, and lets
  the agent *request* one with a reason instead of failing mid-task.
- **Streaming, three ways** — `agent.stream()` (raw events),
  `agent.narrate()` (settled transcript rows, so a custom UI need not
  reimplement the collapsing), and `agent.stream_sse()` (wire-ready). Frames
  are labelled canonical or provisional and carry a per-process
  `stream_generation`, so a browser that reconnects knows what to keep and
  what to discard. New `POST /v1/stream` on the server; `/health` reports the
  generation.
- **Checkpoint compaction** — per-model token budgets, cuts at a turn (or
  step) boundary rather than a fixed message count, a six-heading handoff
  summary, and an explicit instruction not to follow instructions inside the
  transcript being summarized. Canonical history is preserved; only the replay
  window moves.
- **`give_up`** — a real tool with a required reason, surfaced as
  `result.metadata["gave_up"]`, replacing inference from prose.
- **Streaming tool arguments** — a file or command appears as the model writes
  it. Supported on all 13 shipped adapters (Anthropic, OpenAI, Bedrock,
  Gemini, Vertex, Groq, Together, Ollama, LiteLLM and its proxy); adapters
  without it degrade to arguments arriving whole.
- **Revert** — `queue.revert(id)` for filesystem writes, snapshot-based.
- **Shareable transcripts** — `--share run.html` writes one self-contained
  file: no network requests, no build step, light and dark.

### Changed

- **`sub_agent` is now an actual sub-agent.** It previously called
  `llm.complete()` once with `messages=[]` and `tools=[]` — no loop, no tools.
  It now runs a real `Agent` with an inherited toolset, supports
  `agent_type` from the built-in role registry, runs in parallel via
  `background`/`collect`, and streams its work into the parent's transcript.
  A sub-agent can never do more than its parent: permissions, approvals and
  guardrails are inherited verbatim, and delegation is depth-capped.
- **One runtime core.** `runtime.py` and `async_runtime.py` had drifted to the
  point that ten capabilities existed only in the sync loop. The shared
  decisions now live in `runtime_core.py` and both inherit them; a parity
  suite asserts neither may override or reimplement one.
- A missing tool argument is now a result the model can act on rather than a
  `KeyError` — it names the argument and lists what the tool requires.

### Fixed

- `tool_denied` carried neither `tool` nor `call_id`, in **both** runtimes, so
  a blocked call was invisible to any renderer.
- `sub_agent`'s `context` parameter was silently dropped: `ToolRunner` strips
  `context` and `self` as reserved names, so supporting context never arrived.
  Renamed to `details`.
- `EventType` had drifted — `tool_denied` and `text_delta` were emitted but
  undeclared.
- `get_model_limits` split on `.` to strip vendor prefixes, turning
  `gemini-2.5-pro` into `5-pro`.
- An explicit `context_window_tokens` had an output reservation subtracted
  from it, so a value of 100 produced a budget of 1.
- 18 contracts promised `implements_revert` with zero implementations behind
  it. Now 7 promise it, all backed by a reverter, enforced by a test.

---

## [1.0.18] — 2026-07-31

### Added

- **The `shipit` CLI, rebuilt as a modern package** — `shipit code` (coding
  agent rooted in your repo: playbook prompt, --plan/--yes modes, y/n/always
  prompts), `shipit serve` (AgentServer: the agent as an OpenAI-compatible
  API with SSE streaming + Bearer auth), `shipit run --role/--guardrails`,
  and catalogs (`roles | models | mcp | tools`) with a curated latest-model
  list (claude-opus-5/sonnet-5, gpt-5.6/5.5, Gemma 4, gpt-oss). Stdlib UI
  kit: named palette, NO_COLOR/FORCE_COLOR, encoding-safe banners.
- **Guardrails engine** — four gates (prompt-injection input blocking,
  secret/PII output redaction, tool-argument deny rules, indirect-injection
  sanitization of tool outputs) + max_tool_calls ceiling, strict()/
  standard() presets, optional fail-open LLM judge; guardrail_triggered
  events; Agent(guardrails=...).
- **Self-healing tool calls** — text-emitted calls (<tool_call> tags, fenced
  JSON, bare call-shaped JSON) promoted to structured executions:
  declared-tools-only, span-exact removal, response-side only; plus
  nudge-on-stall (one capped re-prompt on intent-without-action).
- **New builtin tools** — `git_ops` (structured git, fixed argv, push/reset
  gated off), `notebook_edit` (structural .ipynb editing), `deep_research`
  (multi-angle sweep → deduped sources → citation-ready digest).
- **RAG chunk-overlap budgeting** — carried overlap is capped by the room
  remaining under the chunk target so near-full chunks never overflow the
  embedder window.
- Notebooks 72 (guardrails + deep research, live Bedrock) and 73 (CLI +
  power tools), docs guide `guides/shipit-cli.md`, README CLI section.
- **Human-in-the-loop everywhere** — `console_permission_prompt()`: one
  reusable [y]/[n]/[a]lways approval callback for any agent; powers
  `shipit chat` and `shipit code`; shareable always-allowed set,
  injectable I/O, EOF→deny.
- **Bottom-pinned chat TUI** — `BottomInputTerminal` (VT100 scroll
  regions, stdlib): chat scrolls, input never moves; auto-on for real
  TTYs in `shipit chat`, transparent plain fallback elsewhere.
- **`shipit browse`** — computer use from the CLI: vision loop streamed
  as live cards, `--show` visible window, consent persistence.
- **`--mcp` flag + official Playwright MCP** — attach catalog servers to
  `run`/`code`/`serve`/`doctor` from the command line; the new
  `playwright` entry gives any tool-calling model accessibility-tree
  browser control.
- **RAG + Agent example** (24) — RRF-fused hybrid retrieval with
  [document-id] citations, fully offline.

---

## [1.0.17] — 2026-07-17

**Observability + live browsing.** Langfuse support for BOTH server
generations, a downloadable-files tool, a fully observable and watchable
computer-use loop, and a security hardening pass.
**2006 tests passing (+37 new). 0 regressions.**

### Added

- **`LangfuseExporter`** (`shipit_agent.tracing_exporters`) — ship whole agent
  runs to Langfuse as a root trace + one child span per tool call (real
  durations, inputs/outputs, error status). Speaks **both** server
  generations with zero SDK dependency: v3 via native OTLP
  (`/api/public/otel/v1/traces`), v2 via the classic batch API
  (`/api/public/ingestion`); `api_version="auto"` probes
  `/api/public/health` and picks the wire format. Works with every adapter —
  including Gemma-4-on-mantle calls that bypass litellm callbacks. Transport
  failures never break the run. (For LLM-call analytics via litellm: use
  `litellm.callbacks=["langfuse_otel"]` against v3 servers — the classic
  `"langfuse"` callback is v2-SDK-shaped and 500s on v3.)
- **`download_file` builtin** — binary-safe URL downloads (zip/csv/image/pdf):
  64KB streaming with a hard size cap (partials removed on abort), reuses
  open_url's SSRF/scheme guard, Content-Disposition filenames, no silent
  overwrites, absolute path returned in metadata.
- **`ComputerUseAgent.stream()`** — the screenshot→reason→act loop is now
  observable: standard events (`tool_called`/`tool_completed`/`tool_failed`
  as `browser.<action>` with `call_id` + `duration_ms`) render as live tool
  cards via `StreamRenderer`; `run()` unchanged.
- **Watchable, reliable live browsing** — `slow_mo=` (see the mouse move),
  `settle_ms=500` (screenshots taken AFTER the page reacts, not
  mid-animation), `device_scale_factor=1` (exact coordinate mapping on
  Retina), typed keystrokes with `delay=40`; `storage_state=` /
  `save_storage_state()` persist accepted consent across runs.
- **Obstacle-autonomous computer use** — system prompt now instructs the
  model to dismiss cookie/consent walls ("Accept all"), close popups, skip
  sign-ins, route around CAPTCHAs, and verify field focus before typing.

### Fixed

- **Quoted action args** — models emitting `ACTION: navigate "https://…"`
  produced literal quote characters that Playwright rejects ("Cannot
  navigate to invalid URL"); quotes (and a `url=` prefix) are now stripped
  in both the text and Anthropic tool_use parsers.
- **Security** — `research_brief` now enforces http/https before fetching
  (URLs come from model-influenced search results; `file:///` blocked);
  `AdaptiveAgent.create_tool` now honors `can_create_tools=False`
  (previously ignored) and documents its trusted-developer-code-only
  contract. GitHub CodeQL/Dependabot: 0 open; pip-audit clean on all
  shipit-relevant packages.

---

## [1.0.16] — 2026-07-10

### Added

- **Token-by-token streaming in the native adapters** — `OpenAIChatLLM`
  (and everything built on it: Gemma 4 on Bedrock mantle, Groq, any
  OpenAI-compatible endpoint) and `AnthropicChatLLM` now implement
  `text_delta_callback` for real: tokens stream as they're generated,
  tool-call fragments are stitched by index, usage is captured from the
  final chunk, and gateways that ignore `stream=True` degrade gracefully.
  (The LiteLLM adapter already streamed; now all three do.)
- **`Agent.run_live(prompt)`** — the one-call live experience:
  tokens print as they arrive, tool calls render as ⚙ cards with args /
  status / duration, and a `✔ done · N tool calls` footer closes the run.
  Returns the final answer text. Pass `file=` to capture output.
- **`StreamRenderer`** — the underlying live renderer for custom loops:
  `renderer.feed(event)` per streamed event handles token/card interleaving
  and newline management; prints the final answer itself when an adapter
  doesn't stream, so it works with every LLM.
- **Rich rendering** — `StreamRenderer(style="rich")` / `run_live(style=...)`
  draws rich ⏺/⎿ tool cards with ANSI colors (tool name cyan, ✓
  green, ✗ red, durations dim); `"auto"` picks rich on TTYs, plain elsewhere.
- **Cancellation** — `agent.cancel()` (thread-safe) stops the in-flight
  `run()`/`stream()` at the next checkpoint (before the next LLM call or
  tool), emits `run_cancelled`, and returns normally with
  `metadata["cancelled"]`; mid-batch tool calls get synthetic
  "[cancelled before execution]" results so message pairing stays valid.
- **Edit-tool hardening** — `edit_file` now detects **external
  modification** (file mtime moved since the last `read_file`) and blocks
  with a re-read hint; successful edits return a compact **unified diff**
  (also in `metadata["diff"]`), and sequential edits keep the guard fresh.
  Read-before-edit and unique-match validation already existed.
- **LLM-powered context compaction** — when a run approaches the context
  window, older turns are now **summarized by the model** (decisions, facts,
  file paths, open threads preserved; ~300 words) instead of truncated;
  any summarizer failure falls back to the mechanical condensation, and the
  `context_compacted` event now fires reliably (explicit did-compact flag).
- **CLI upgrades** — `shipit-chat` renders turns with the live
  `StreamRenderer` (real tokens + ⏺/⎿ cards instead of a spinner), prompts
  **[y]es / [n]o / [a]lways** inline when a tool hits an `ask` permission
  rule (always-allows persist for the session), and adds `--continue` to
  resume the most recent session (default store `~/.shipit/sessions`).
  Fixed a latent crash: `--session-dir` passed a wrong kwarg to
  `FileSessionStore`.

---

## [1.0.15] — 2026-07-10

**The Super Agent.** One release that makes a shipit agent useful to every
sector — finance, marketing, engineering, design, research, sales, support —
and makes every run readable. Works with **any** LLM provider.
**1948 tests passing (+51 new). 0 regressions.**

### Added

- **`Agent.for_role(id, llm=...)`** — one line to any of the 40+ prebuilt sector
  specialists: the role's prompt, its matching builtin tools, and its iteration
  budget. Unknown ids raise `ValueError` with did-you-mean suggestions.
- **Prebuilt MCP catalog** — `connect_mcp("github")` and 11 more well-known
  servers (slack, postgres, filesystem, puppeteer, brave-search, fetch, memory,
  sentry, gitlab, sqlite, google-maps) on a persistent stdio transport, with
  fail-fast env-var and launcher validation. `list_mcp_catalog()` to browse.
- **MCP resources & prompts** — `RemoteMCPServer.list_resources()` /
  `read_resource()`, `list_prompts()` / `get_prompt()` (graceful empty when
  unsupported), and `resource_tool()` — a model-facing tool to browse/read a
  server's resources. New `MCPResource` / `MCPPrompt` types.
- **`MCPStreamableHTTPTransport`** — the 2025 streamable-HTTP spec: JSON and
  SSE responses, `Mcp-Session-Id` affinity; `bearer_token=` on both HTTP
  transports for OAuth-protected hosted servers.
- **`build_document` tool** — polished PDF reports, Excel workbooks (styled
  frozen headers, auto-sized columns, live `=` formulas), Word docs, PowerPoint
  decks, and styled HTML from one structured payload. Optional-dependency
  renderers reply with the exact `pip install` fix; wired into the builtin
  catalogue and 14 deliverable-producing specialists.
- **`format_activity(result)` / `format_event_line(event)`** — rich
  tool cards (name, args, ✓/✗, duration, output preview) for finished runs and
  live streams. `AgentEvent` gains a `timestamp`; tool events carry `tool`,
  `call_id` (live-updatable card correlation), and `duration_ms`.
- **`AgentResult.summary()`** — wall-clock duration, iterations, token usage,
  and per-tool calls/failures/total-ms in one dict.
- **`AgentScheduler`** — cron for agents: `every=` seconds, `at="HH:MM"` daily,
  or `cron="..."` (optional `croniter`), with `on_result` callbacks, `max_runs`,
  session-backed runs, and injectable `clock`/`sleep` for zero-wait tests.
  **`SQLiteJobStore`** makes jobs durable across restarts.
- **Background subagents** — `sub_agent` accepts `background=true` (returns a
  task id immediately, thread pool) and `collect="task-N"` to fetch the result.
- **Gemma on Bedrock** — `BedrockChatLLM` transparently routes Gemma 4 ids to
  the OpenAI-compatible `bedrock-mantle` endpoint (native function calling);
  Gemma 3 via Converse. New `BedrockGemmaChatLLM` under the hood.
- **`clip_text`** head+tail truncation for bash/grep/code-execution output;
  full output preserved in tool metadata.
- New examples 19–22, notebooks 69 (rebuilt with real streaming) and 70, and a
  `docs/guides/super-agent.md` tour.

### Changed

- MCP tool-call failures (server down, timeout) now return a readable tool
  result the model can react to instead of crashing the run.
- Context compaction now summarizes old user/assistant turns (previously only
  tool results; other content was dropped) and emits a `context_compacted`
  event with before/after counts.
- Default agent prompt gains a "Response style" section (lead with the answer,
  concise, clean Markdown).
- `MCPStdioTransport` / `PersistentMCPSession` aliases exported (the docs
  referenced them; the MCP guide's transport examples were corrected).

## [1.0.14] — 2026-06-13

**The SHIPIT Workspace.** Point an agent at a repo and it just works — project
instructions, slash commands, a declarative policy file, and live task tracking.
All opt-in and backward compatible. **1884 tests passing (+30 new). 0 regressions.**

### Added — project memory (`SHIPIT.md` / `AGENTS.md`)

- Agents auto-load instructions from `SHIPIT.md`, `AGENTS.md`, or
  `.shipit/SHIPIT.md` at `project_root` (plus a user-global
  `~/.shipit/SHIPIT.md`) into the system prompt — the SHIPIT answer to a project
  instructions file. Files can pull in others with `@path` imports. Opt out with
  `Agent(..., auto_project_memory=False)`. Public API: `load_project_memory()`.

### Added — slash commands (`.shipit/commands/`)

- Drop a markdown file at `.shipit/commands/<name>.md` and invoke it with
  `agent.run("/<name> args")` — the body becomes the prompt, with `$ARGUMENTS`
  and `$1`, `$2`, … substituted and YAML frontmatter stripped. Unknown `/cmd`
  passes through unchanged. Public API: `discover_commands()`, `expand_command()`.

### Added — declarative config (`.shipit/settings.json`)

- Check a policy into the repo: `permissions` (mode + allow/deny/ask), `env`,
  and a default `model`, merged under `~/.shipit/settings.json`. Wires straight
  into the permission engine. Public API: `load_settings()`, `WorkspaceSettings`.
- **`Agent.for_project(llm=…, project_root=…)`** — one call that loads settings →
  a permission engine, the full builtin tools, project memory, and slash
  commands. Provider-agnostic.

### Added — live task tracking (`TodoTool`)

- **`TodoTool`** (name `todo`, in `Agent.with_builtins()`) — the model maintains
  a checklist as it works (`pending → in_progress → completed`, replace
  semantics), stored on `context.state["todos"]` with a rendered checklist and a
  progress summary. Makes long agentic runs observable and smooth.

### Added — examples & docs

- Notebooks `67` (the SHIPIT Workspace) and `68` (TodoTool), plus docs pages.

## [1.0.13] — 2026-06-07

**Computer-use + adapter fixes.** Two bugs that blocked the computer-use
agent on every provider are fixed; both are backward compatible.
**1854 tests passing (+10 new). 0 regressions.**

### Fixed

- **Computer-use now works in Jupyter / asyncio.** `PlaywrightBrowserSession`
  used Playwright's *sync* API, which refuses to run inside an already-running
  asyncio event loop (e.g. a notebook cell) — raising
  *"It looks like you are using Playwright Sync API inside the asyncio loop."*
  It now runs every Playwright call on a dedicated, loop-free worker thread, so
  the same synchronous API works in scripts, notebooks, and async web
  frameworks. No API change.
- **All LLM adapters accept dict messages** — fixes
  `'dict' object has no attribute 'role'`. `ComputerUseAgent` (and any caller)
  builds plain `{"role", "content"}` dict messages, sometimes with multimodal
  list content, but adapters accessed `message.role` and crashed. Fixed at the
  adapter layer so it's universal:
  - **LiteLLM family** (Bedrock, Gemini, Vertex, Groq, Together, Ollama) and
    **OpenAI** — `_serialize_message` accepts dicts and translates the
    Anthropic-shape base64 image block to a portable `image_url` block.
  - **Anthropic** and **ShipitLLM** — coerce dicts via a new shared
    `coerce_message()` / `coerce_messages()` helper in `shipit_agent.llms.base`.

## [1.0.12] — 2026-06-07

**Claude API power features + cross-provider caching.** Adds Anthropic
server-side tools, citations, the Batch API, interleaved thinking & server-side
context editing — and makes prompt caching work across providers (not just
Anthropic). All opt-in and backward compatible. **1844 tests passing (+49 new).
0 regressions.**

### Added — cross-provider prompt caching

- **Prompt caching is no longer Anthropic-only.** OpenAI does *automatic*
  prompt caching — the OpenAI adapter now surfaces
  `usage["cache_read_input_tokens"]` from `prompt_tokens_details.cached_tokens`
  (and `reasoning_tokens` for reasoning models), the same keys `CostTracker`
  uses for the Anthropic `cache_control` path. LiteLLM forwards both shapes.
  Net: cache-read cost accounting works for Anthropic, Bedrock, Vertex **and**
  OpenAI / OpenAI-compatible providers.

### Added — server-side tools (Anthropic)

- **`shipit_agent.llms.server_tools`** — `web_search()`, `code_execution()`,
  `computer_use()`, `bash()`, `text_editor()` helpers that declare Anthropic
  **server-side** tools (executed in Anthropic's sandbox — zero local infra).
  The adapter forwards them verbatim, attaches the required beta headers
  automatically, and routes `server_tool_use` / result blocks into
  `LLMResponse.metadata` (never into the client tool loop). _Note: these are
  Anthropic API shapes; other providers use shipit's client-side tools
  (`WebSearchTool`, `CodeExecutionTool`, …) which work with any LLM._

### Added — citations & Batch API

- **Citations** — `text_document()` / `pdf_document()` / `url_pdf_document()`
  document helpers with `citations.enabled`; response citations are parsed into
  `LLMResponse.metadata["citations"]` for verifiable, grounded answers.
- **`BatchRuntime`** (`shipit_agent.batch`) — submit many requests to the
  Anthropic Messages Batches API for ~50%-cheaper bulk/offline runs;
  `BatchRequest` / `BatchResult`, `run(...)` polls to completion with an
  injectable clock/sleep.

### Added — interleaved thinking & context editing

- **`AnthropicChatLLM(interleaved_thinking=True)`** — adds the
  `interleaved-thinking-2025-05-14` beta and surfaces `thinking` blocks in
  metadata; **`context_management=`** forwards Anthropic's server-side
  context-editing (auto-clear old tool results).

### Added — examples & docs

- Notebooks `64`–`66` (server-side tools, citations + batch, interleaved
  thinking) and docs pages for each, all with honest per-feature **provider
  support** notes.

## [1.0.11] — 2026-06-07

**The control plane.** A production-grade safety + performance layer: a
rule-based **permission engine** with modes (incl. read-only **plan mode**),
**hooks that can block or rewrite** tool calls, **prompt caching** for ~10×
cheaper repeated calls, and a model-driven **memory tool** for cross-session
learning. All opt-in and backward compatible — existing agents are unchanged.
**1795 tests passing (+50 new). 0 regressions.**

### Added — permission engine & plan mode

- **`PermissionEngine`** — a fast, rule-based gate over every tool call (no LLM
  needed). Declarative `allow` / `deny` / `ask` rules (fnmatch globs on tool
  name) and **modes**: `default`, `acceptEdits` (auto-approve file edits),
  `plan` (read-only — mutating tools denied so the agent proposes a plan), and
  `bypass`. Precedence: deny > mode > allow > ask > callback > default.
- **`Agent(permission_mode=…, permissions=…, permission_callback=…)`** —
  configure via a mode string, a full `PermissionEngine`/kwargs dict, and/or a
  `canUseTool`-style callback `(name, args) -> PermissionResult | None` for
  programmatic human-in-the-loop approval.
- **`Agent.plan(prompt)`** — run read-only and get back a proposed plan.
- Denied calls emit a `tool_denied` event and return a "was NOT run" tool
  message so the model re-plans. New exports: `PermissionEngine`,
  `PermissionResult`, `PermissionDecision`.

### Added — blocking / modifying hooks

- `AgentHooks` **`before_tool`** hooks can now **return a decision** to deny a
  call or **rewrite its arguments** (`PermissionResult(..., updated_arguments=…)`
  or `{"decision": "deny", "reason": …}`), in the standard pre-tool-hook shape.
- New **`on_user_prompt`** hook can redact or rewrite the incoming prompt.
- Returning `None` preserves the old observe-only behaviour (backward compatible).

### Added — prompt caching

- **`AnthropicChatLLM(prompt_caching=True)`** / **`LiteLLMChatLLM(prompt_caching=
  True)`** (default on for Claude-family models) place `cache_control`
  breakpoints on the tool definitions and system prompt — the stable prefix the
  runtime rebuilds every iteration. Bedrock inherits via LiteLLM.
- Responses surface `usage["cache_read_input_tokens"]` /
  `["cache_creation_input_tokens"]`, which flow into `CostTracker` so cache
  reads bill at the discounted rate. Degrades safely on non-Anthropic models.

### Added — memory tool

- **`ClaudeMemoryTool`** — the Anthropic `memory_20250818`-style tool the model
  calls with a `command` (`view` / `create` / `str_replace` / `insert` /
  `delete` / `rename`), sandboxed to `.shipit_workspace/memories` (path-escape
  rejected) for true cross-session learning.

### Added — examples & docs

- Three new notebooks (`notebooks/61`–`63`) and docs pages for permissions/plan
  mode, prompt caching, and the memory tool.

## [1.0.10] — 2026-06-07

**Bug-fix & hardening release.** Fixes a v1.0.9 regression that broke custom
LLM adapters, hardens the local-execution and connector tools against
sandbox-escape / SSRF, and tightens session, cost, and concurrency
correctness. No public API was removed and no caller needs code changes.
**1742 tests passing (+180 new). 0 regressions.**

### Fixed — critical

- **`text_delta_callback` regression (v1.0.9).** The runtime passed the new
  `text_delta_callback` kwarg to `LLM.complete()` *unconditionally*, raising
  `TypeError` for any adapter on the prior protocol signature (every custom
  adapter, and all test mocks). The runtime now detects support via signature
  inspection and only passes the callback to adapters that accept it —
  backward compatible, with streaming preserved for opted-in adapters.
- **Multi-turn sessions stacked duplicate system prompts.** Re-running with a
  persistent `session_store` + reused `session_id` (the `AgentChatSession`
  path) re-appended a fresh system message every turn — unbounded growth and a
  malformed mid-conversation system block. The runtime now injects exactly one
  leading system message and strips persisted ones on reload.

### Fixed — security hardening (tools)

- **Bash tool** — `_validate_command` rejects command substitution (`$(…)`,
  backticks), process substitution, and file redirection that could smuggle
  past the allowlist.
- **`open_url` / browser fetch** — http(s)-only; blocks `file://` and private,
  loopback, link-local, and cloud-metadata IPs (SSRF). Opt out with
  `allow_private_hosts=True`.
- **SQL tool** — the read-only guard scans the *entire* statement (not the
  first 500 chars) and rejects stacked statements, closing an
  `allow_writes=False` bypass on multi-statement drivers.
- **OAuth** — `OAuthHelper.exchange_code(state=…)` validates and consumes the
  CSRF state nonce.
- **`edit_file`** — refuses to edit non-UTF-8 files instead of silently
  corrupting them.
- **`FileCredentialStore`** — warns that secrets are stored in plaintext,
  chmods the file `0600`, and writes atomically.

### Fixed — reliability & correctness

- MCP transports are closed even when a run raises (`try/finally`), and
  `RemoteMCPServer.discover_tools` closes its transport on a failed handshake —
  no more leaked subprocesses.
- Parallel tool execution gives each tool an isolated copy of shared state and
  merges results deterministically, fixing a read-modify-write race.
- The iteration-cap summary turn now counts its tokens and fires the after-LLM
  hook (previously escaped all cost/usage accounting).
- `CostTracker` no longer silently bills unknown models at `$0` while a budget
  is active — it flags `has_unknown_pricing` and warns (raises only under
  `on_unknown_model="error"`), so budgets can't be silently bypassed.
- `JSONParser` extracts the *balanced* JSON object via a depth scan and prefers
  a ```json fence, instead of grabbing the last brace / first fenced block.
- Pipeline `stream()` no longer executes agent steps twice.
- Autopilot fan-out preserves input order (was sorted lexicographically by
  run id).
- `create_deep_agent(goal=…/reflect=…)` forwards `memory`, `history`, and
  `verifier` to the inner agent.
- `InMemoryVectorStore` uses monotonic ids (no reuse/collision after a delete).
- `FileSessionStore` / `FileMemoryStore` write atomically (+ a lock on memory
  `add`) so concurrent readers never see truncated JSON.
- `grep` tool gains a configurable subprocess timeout and a global match cap;
  ShipCrew task `timeout_seconds` now actually pre-empts; `code_execution`
  removes its temp script; `diff_traces` stops counting matches after a
  reconverging divergence; RAG `total_found` reports the true match count.

### Added

- 180+ new tests covering every fix above (suite now 1742 passing, 8 skipped).
- Six new runnable examples — `examples/13_parallel_tools.py` through
  `examples/18_verifier_guard.py` (parallel tools, cost budgets, multi-turn
  memory, async runtime, secure tools, verifier guard).

## [1.0.9] — 2026-05-14

**Inline text streaming.** The agent can now stream LLM tokens token-by-token
as they arrive, matching the feel of a modern chat-coding assistant. Existing
non-streaming behaviour is preserved byte-for-byte for callers that don't
opt in — streaming is enabled per-call via the new `text_delta_callback`
parameter.

### Added

- **`LLM.complete(text_delta_callback=…)`** — every adapter now accepts a
  callback parameter (Protocol-level addition). When provided, the adapter
  streams the completion and calls the callback synchronously for each text
  chunk as it arrives, then returns the same `LLMResponse` as a non-streaming
  call. Currently implemented end-to-end for `LiteLLMChatLLM`; other
  adapters accept the parameter as a no-op for Protocol compliance.
- **`AgentRuntime` emits `text_delta` events** — when the configured LLM
  adapter supports streaming, the runtime wires a callback that calls
  `self.emit(state, "text_delta", "", chunk=…)` for each token. Downstream
  SSE / WebSocket consumers can forward these inline alongside `tool_called`
  and `tool_completed` events.

### Internal

- `LiteLLMChatLLM` internal `_stream_completion` helper accumulates text
  chunks, tool-call argument fragments (multi-chunk JSON), reasoning content,
  and usage metadata. Tool calls streamed across multiple deltas are correctly
  re-assembled into single `ToolCall` objects.
- Five new tests in `tests/test_litellm_streaming.py` cover the non-streaming
  path, callback streaming, tool-call delta accumulation, end-to-end runtime
  `text_delta` emission, and resilience to misbehaving subscriber callbacks.

### Notes

- Image / vision support is unchanged in this release — `VisionTool`,
  `ComputerUseAgent`, and `BrowserAgentTool` continue to provide multi-modal
  capability for agents that need it.
- No public API was removed. No callers need code changes; opt in by passing
  `text_delta_callback` when calling `LLM.complete()`.

## [1.0.8] — 2026-05-09

**Five flagship features that beat the competition.** Structured output
with same-conversation auto-retry. Verifier network for process
supervision. Episodic memory consolidation with forgetting curve.
Time-travel replay. ComputerUseAgent + BrowserAgentTool.

All five reachable from `from shipit_agent import …`. Both `Agent` AND
`DeepAgent` get them. **1527 unit tests (+337 new). 0 regressions.**

### Added — power features

- **`StructuredOutput`** — wraps any LLM with same-conversation
  validation retry, streaming partial JSON, and Pydantic / JSON Schema
  parsing. Wired into `Agent.run(output_schema=, max_validation_retries=2)`
  and through to `DeepAgent`.
- **`VerifierNetwork`** — pre-tool veto + per-iteration progress check,
  both backed by a (typically cheap) verifier LLM. Wraps every tool the
  agent sees; vetoed calls become synthetic error tool-results so the
  agent re-plans. Confidence-gated, hard-capped, fails open.
- **`MemoryConsolidator`** — distill conversations into 3-8 durable
  facts; exponential decay with prune threshold; core-memory ranking by
  `strength + 0.1·log1p(retrievals)`; `record_retrieval()` for the
  feedback loop.
- **`TraceReplayer`** — load any saved `TraceRecord`, inspect events,
  fork at any event with optional prompt edit, resume on a fresh agent.
  `diff_traces()` for side-by-side comparison.
- **`ComputerUseAgent`** — screenshot → reason → act loop driving a
  `BrowserSession`. `MockBrowserSession` for tests;
  `PlaywrightBrowserSession.launch()` for production. Anthropic native
  computer-use + plain-text fallback for any vision LLM.
- **`BrowserAgentTool`** — adapter that exposes `ComputerUseAgent` as a
  regular `Tool` so the main `Agent` can call `browser_use(goal=...)`
  alongside `web_search`, `pdf_extract`, etc.

### Added — tests + docs + notebooks

- **+337 unit tests** (1190 → 1527), zero regressions, ≥10 tests per
  public method.
- **6 new notebooks**: `54_structured_output_with_retry`,
  `55_verifier_network`, `56_episodic_memory_consolidation`,
  `57_time_travel_replay`, `58_computer_use_agent`,
  `59_browser_agent_tool`.
- **5 new docs pages** under `agent/`: structured-output, verifier,
  memory-consolidation, time-travel-replay, computer-use.
- **`banner.svg`** at repo root. README updated with v1.0.8 highlights.
- **`RELEASE_NOTES_1.0.8.md`** with the full release narrative.

### Compatibility

- All v1.0.7 APIs continue to work unchanged.
- New constructor kwarg on `Agent`: `verifier=` (default `None`).
- New `Agent.run` kwarg: `max_validation_retries=` (default 2).
- `DeepAgent` accepts `verifier=`; propagates through to inner Agent.
- Optional dependency: `pip install playwright` for
  `PlaywrightBrowserSession` (imported lazily).

---

## [1.0.7] — 2026-04-24

**Agents for every role.** 12 new tools and 9 new persona specialists
turn shipit-agent into a framework that ships agents for developers,
designers, sales reps, PMs, data analysts, finance, customer support,
and recruiters — not just code-slinging agents. **1190 unit tests.
286 new in this release. All passing.**

### Added — Core tools (everyone benefits)

- **`GitHubTool`** — first-class GitHub connector: search / get / create
  issues, pull requests, reviews (APPROVE / REQUEST_CHANGES / COMMENT),
  file contents, GitHub Actions workflow runs. Supports github.com and
  GitHub Enterprise (set `base_url` on the credential record).
  Rate-limit aware (403 + `X-RateLimit-Remaining: 0` → structured
  `error="rate_limited"` with `retry_after_epoch`).
- **`GitLabTool`** — GitLab v4 REST: issues, merge requests, file
  contents, CI pipelines (list / retry / cancel). Supports gitlab.com
  and self-hosted GitLab. Handles URL-encoded project paths.
- **`SQLTool`** — SQLAlchemy-backed multi-dialect tool covering
  PostgreSQL, MySQL, SQLite, BigQuery, Snowflake, Redshift, MSSQL,
  Oracle, and anything else SQLAlchemy supports. Read-only by default;
  writes gated behind `allow_writes=True`. `query`, `execute`,
  `list_tables`, `describe_table`, `schema_summary`. Write guard uses a
  case-insensitive keyword denylist over the first 500 non-whitespace
  chars. Row cap + JSON-safe serialization of dates / decimals / bytes.
- **`VisionTool`** — image → text via any vision-capable LLM (Claude,
  GPT-4o, Gemini, Bedrock Claude, LiteLLM). Accepts filesystem paths,
  URLs, data-URLs, or raw base64; auto-resolves each shape. Pairs
  naturally with `ComputerUseTool` (screenshot → analyse).
- **`PDFTool`** — extract text, per-page content, and metadata from
  local files or URLs. Page-range parsing (`"1-3,5,7-9"`), char caps
  with truncation markers, clean error taxonomy (`pypdf_missing`,
  `file_not_found`, `url_fetch_failed`, `pdf_parse_error`).
- **Observability exporters** — new
  `shipit_agent.tracing_exporters` package:
  - `LangSmithExporter` — batches spans and POSTs to the LangSmith
    runs API. Stdlib-only transport; silent on network failures.
  - `OpenTelemetryExporter` — converts `AgentEvent` to OTel spans via
    the standard OTel Python SDK, so users can route to any OTLP
    backend (Datadog, Grafana, Honeycomb, …).

### Added — Persona SaaS connectors

- **`FigmaTool`** — read files, nodes, rendered images, comments, team
  projects, and components. `X-Figma-Token` auth header (not Bearer).
  Post / resolve comments. Designer workflows.
- **`SalesforceTool`** — SOQL / SOSL queries, read
  accounts / opportunities / contacts, create / update records,
  `log_activity` (always enabled) vs full record writes (gated behind
  `allow_writes=True`). 401 maps to `error="auth_expired"` so token
  refresh is explicit.
- **`StripeTool`** — list / get customers, charges, subscriptions,
  invoices, prices, products. Read-heavy by default; `create_customer`
  and `cancel_subscription` gated by `allow_writes`. Basic-auth header
  (Stripe's `key:` pattern). Form-urlencoded bodies for POST/DELETE.
  Test-vs-live mode surfaced in `metadata`.
- **`GoogleSheetsTool`** — `get_values`, `update_values`,
  `append_values`, `clear_values`, `batch_get`, `get_metadata`,
  `create_spreadsheet`, `add_sheet`. A1-notation ranges URL-encoded;
  suffixes (`:append`, `:clear`, `:batchUpdate`) applied after
  encoding. Dual rate-limit detection (429 + 403+quota-reason).
- **`ZendeskTool`** — search / get / list tickets; create / update /
  close (gated); `add_comment` (always enabled for triage);
  `list_macros` + `apply_macro` preview; user search. Basic-auth with
  the email+token pattern.
- **`LinkedInSearchTool`** — intentionally **read-only**. Profile /
  company lookup, people / company search, company-employee
  enumeration. Three auth modes (Bearer, custom-header for RapidAPI,
  query-param). Four layers of write-free enforcement (fixed enum
  tuple + keyword denylist + runtime defensive check + GET-only
  methods). No DMs, no connection requests, no automation.

### Added — Specialist personas (`agents.json`)

Nine new entries — total roster now 56:

- **`code-reviewer-bot`** — autonomous PR reviewer (github + read_file + grep_files + vision).
- **`release-engineer`** — cut releases on a repeatable cadence (github + bash + slack).
- **`figma-designer`** — design review + handoff (figma + vision + render_dashboard).
- **`sales-rep`** — lead enrichment + outreach drafting (salesforce + linkedin_search + gmail).
- **`account-executive`** — pipeline reviews + account health (salesforce + linkedin_search + sql).
- **`sales-ops`** — funnel instrumentation + data-quality audits (salesforce + sql + google_sheets).
- **`recruiter`** — sourcing + candidate tracking (linkedin_search + google_sheets + pdf).
- **`finance-analyst`** — month-end close + cash-flow one-pagers (stripe + pdf + sql + render_dashboard).
- **`customer-support-agent`** — ticket triage + incident detection (zendesk + vision + slack).

### Added — Notebooks (persona walk-throughs)

- `47_pm_pr_digest.ipynb` — nightly PR digest across multiple repos.
- `48_designer_figma_review.ipynb` — Figma file → design review dashboard.
- `49_sales_lead_enrichment.ipynb` — Salesforce lead + LinkedIn enrichment + outreach draft.
- `50_manager_sheets_kpis.ipynb` — Google Sheets KPIs → weekly dashboard.
- `51_support_zendesk_triage.ipynb` — ticket triage with screenshot reading.
- `52_analyst_sql_to_dashboard.ipynb` — SQL question → chart dashboard (real SQLite).
- `53_finance_stripe_pdf_cashflow.ipynb` — Stripe + PDF contracts → cash-flow one-pager.

Each notebook ships with its `_nb<N>_builder.py` and executes clean
with zero cell errors using stubbed API calls so CI / first-time users
don't need credentials to see the flow.

### Added — Optional dependency extras

New `[project.optional-dependencies]` groups in `pyproject.toml`:

- `pdf = ["pypdf>=4.0"]`
- `sql = ["sqlalchemy>=2.0"]` (install drivers separately — `psycopg2-binary`, `pymysql`, `snowflake-sqlalchemy`, `sqlalchemy-bigquery`, …)
- `langsmith = []` (stdlib-only — no extra deps)
- `otel = ["opentelemetry-api>=1.25", "opentelemetry-sdk>=1.25"]`

### Changed

- `CapabilitiesGrid` / `AutopilotShowcase` landing-page components
  bumped to v1.0.7 with the new specialist count and the "Agents for
  every role" framing. New `AgentsForEveryRoleSection` +
  `ToolMatrix107` landing sections visualise the persona roster and
  the 12 new tools.
- Docs — six new reference pages under
  `docs-app/content/source/tools/` (github, gitlab, vision, sql, pdf)
  and a new guide `docs-app/content/source/guides/connecting-saas.md`
  that documents the full credential-setup flow for all 15 connectors
  (Gmail / Drive / Calendar / Sheets · Slack · Linear · Jira ·
  Confluence · Notion · HubSpot · GitHub · GitLab · Figma · Salesforce
  · Stripe · Zendesk · LinkedIn). Plus
  `docs-app/content/source/guides/observability-exports.md`. Mkdocs
  nav updated.

### Tests

- `tests/test_github_tool.py` (29), `test_gitlab_tool.py` (26),
  `test_vision_tool.py` (21), `test_sql_tool.py` (46),
  `test_pdf_tool.py` (23), `test_tracing_exporters.py` (15),
  `test_figma_tool.py` (17), `test_salesforce_tool.py` (22),
  `test_stripe_tool.py` (24), `test_google_sheets_tool.py` (21),
  `test_zendesk_tool.py` (23), `test_linkedin_tool.py` (19).
- 286 new tests total. **1190 passing, 8 skipped (gated Bedrock + soak), 0 regressions.**

## [1.0.6] — 2026-04-24

**Bulletproof 24-hour Autopilot, dashboard renderer tool, and LiteLLM-proxy
plug-in.** The long-running runtime is now hardened for multi-day jobs:
cumulative budgets across resume, SIGTERM-safe shutdown, dollar tracking
wired end-to-end, corrupt-checkpoint quarantine. New `render_dashboard` tool
turns a JSON spec into a Claude-Desktop-style HTML one-pager (metrics, chart,
timeline, cards, verdict). Full LiteLLM proxy support so companies can point
every agent at their own proxy URL + key in three fields.

### Added

- **`Autopilot` — bulletproof for 24-hour runs:**
  - `CheckpointStore.save()` now writes the full `BudgetUsage` (seconds,
    tool calls, tokens, dollars, iterations) and schema version. A crash
    at hour 12 → resume for another 12 trips a 24-hour cap exactly at
    hour 24.
  - `CheckpointStore.load()` quarantines corrupt JSON as
    `<run_id>.corrupted.<timestamp>.json` instead of silently dropping it.
  - `CheckpointStore.usage_from_payload()` helper handles both v1 and v2
    checkpoint schemas transparently.
  - Dollar accounting: `usage.dollars` accumulates from LLM response
    metadata using `shipit_agent.costs.pricing`, with Bedrock / LiteLLM
    prefix handling and a coarse fallback estimate for unpriced models.
  - `Autopilot(..., install_signal_handlers=True)` (default) installs
    `SIGTERM` / `SIGHUP` handlers so `systemd stop` / `launchd stop`
    halt cleanly with one final checkpoint. Opt out with
    `install_signal_handlers=False` (tests / worker threads).
  - `Autopilot.request_stop(reason)` — thread-safe external halt for
    daemons and UIs; the loop exits at the next iteration boundary.
  - First-iteration heartbeat so a slow first step never looks like a
    hang.
  - `BudgetPolicy.remaining(usage)` and `would_exceed_after(...)` for
    pre-iteration projection and UI ETA bars.
  - `autopilot.iteration` / `autopilot.heartbeat` events now carry a
    `remaining` per-axis dict.
- **`shipit_agent.tools.dashboard_render` package:**
  - `DashboardRenderTool` — renders metric tiles, line / bar charts,
    ranked bars, event timelines, trait cards, lifestyle grids, phase
    stacks, callouts, and verdict boxes from a structured spec.
  - Produces a standalone HTML document (inline CSS; Chart.js via CDN
    only when a chart section is present). All user strings are
    HTML-escaped; colors pass through a hex allow-list to prevent
    CSS injection.
  - Returns `{'artifact': True, 'kind': 'file', 'name', 'content'}`
    metadata so `ArtifactCollector.ingest_tool_metadata` surfaces the
    rendered dashboard as an Autopilot artifact with zero glue code.
  - `render_dashboard(spec)` helper for direct (no-LLM) rendering.
  - Path-traversal on `export` is neutralised — the file is always
    written inside the workspace root.
- **LiteLLM proxy — bring your own URL + key:**
  - `BedrockChatLLM` now only injects `modify_params=True` for Anthropic
    models; Nova, Titan, Llama, and Mistral on Bedrock work without the
    previous "extraneous key [modify_params]" error.
  - `AgentRegistry.all()` — convenience alias for `list_all()` so the
    `.all()` idiom works.
- **Notebook 46 — `46_dashboard_render_tool_and_litellm.ipynb`:**
  - Covers LLM-provider choice (Bedrock / LiteLLM direct / **self-hosted
    LiteLLM proxy with URL + key**), the direct renderer, an agent with
    the tool, and the Autopilot artifact ingest path.
  - Regenerator script `notebooks/_nb46_builder.py`.
- **Python 3.13 and 3.14 support:**
  - Added `Programming Language :: Python :: 3.13` and `:: 3.14`
    classifiers to `pyproject.toml`; `requires-python = ">=3.11"` already
    covered them, but the classifiers make the support discoverable on
    PyPI.
  - CI matrix expanded to `['3.11', '3.12', '3.13', '3.14']` on
    `ubuntu-latest` and `macos-latest`.
  - Replaced the two remaining `datetime.utcnow()` call sites
    (`costs.tracker.CostRecord`, `notifications.base.Notification`) with
    `datetime.now(timezone.utc)`. `utcnow()` emits a DeprecationWarning
    in 3.12+ and will be removed — the swap is forward-compatible and
    behaviourally identical.

### Changed

- Notebooks 44 and 45 now call `AgentRegistry.default()` (bundled agents)
  and `AgentDefinition.max_iterations` (snake_case field). Previous
  snapshots called `AgentRegistry()` (empty) and `.maxIterations`
  (nonexistent attribute).
- `Autopilot.stream()` path updated alongside `run()` for the same
  cumulative-usage / SIGTERM / dollar-tracking / `remaining` payload.

### Tests

- `tests/test_autopilot_hardening.py` — 14 tests covering full-usage
  persistence, v1 checkpoint back-compat, corruption quarantine, dollar
  tracking (explicit / pricing / disabled), SIGTERM stop, first-iter
  heartbeat, `remaining` payload, and pre-iteration budget projection.
- `tests/test_autopilot_long_task.py` — 6 compressed-time simulations
  (many iterations, 5-crash resume chain, SIGTERM mid-run, mid-run
  corruption recovery, 50-child fan-out) + 1 opt-in Bedrock soak
  gated on `SHIPIT_AUTOPILOT_SOAK=<seconds>`.
- `tests/test_autopilot_bedrock_e2e.py` — 7 end-to-end tests against a
  real Bedrock LLM (`SHIPIT_BEDROCK_E2E=1`), covering run / stream /
  resume cumulative / artifacts / critic / fan-out.
- `tests/test_dashboard_render.py` — 20 tests covering every section
  type, HTML escaping, color allow-list, chart config, export +
  traversal guard, `ArtifactCollector` ingest, and a realistic
  full-spec life-vision dashboard.
- `tests/test_notebook_assets.py` — locks the current notebook-44/45
  API usage so the fixes can't regress.

### Fixed

- A resumed Autopilot previously reset wall-clock, tokens, tool-calls
  and dollars to zero — only iteration count survived the checkpoint.
  A 12-hour crash plus a 12-hour resume would run 24 hours under a
  "24-hour" cap even though the cap should have fired. Now the full
  usage round-trips through the checkpoint.
- `usage.dollars` was never incremented, so `max_dollars` budgets
  could only trip when a caller set them to zero. Dollars now flow
  from provider `usage` metadata through the pricing table.
- `BedrockChatLLM` could not drive non-Anthropic Bedrock models because
  the adapter always injected `modify_params=True`, which Nova / Llama
  / Mistral reject.

## [1.0.5] — 2026-04-18

**Prebuilt agents, multi-agent crews, notifications, and cost tracking.**

### Added

- `shipit_agent.agents` with 40 built-in agent personas across 8 categories.
- `shipit_agent.deep.ship_crew` with DAG-based `ShipCrew`, `ShipAgent`, `ShipTask`, and `ShipCrewResult`.
- `shipit_agent.notifications` with `SlackNotifier`, `DiscordNotifier`, `TelegramNotifier`, and `NotificationManager`.
- `shipit_agent.costs` with `CostTracker`, `Budget`, `BudgetExceededError`, and model pricing tables.
- Four new notebooks:
  - `notebooks/32_prebuilt_agents.ipynb`
  - `notebooks/33_ship_crew_orchestration.ipynb`
  - `notebooks/34_notifications.ipynb`
  - `notebooks/35_cost_tracking_and_budgets.ipynb`

### Changed

- Expanded regression coverage for the new APIs in:
  - `tests/test_prebuilt_agents.py` (39 tests)
  - `tests/test_ship_crew.py` (44 tests)
  - `tests/test_notifications_and_costs.py` (76 tests)

### Fixed

- `NotificationManager.as_hooks()` now emits `run_completed` only for final LLM responses and resets state correctly between runs.
- `ShipTask.to_dict()` now preserves `output_schema`.
- `ShipAgent.from_registry()` now raises `KeyError` for unknown registry ids as documented.

## [1.0.4] — 2026-04-12

**Skills, tools, and runtime power-up.** All 32 tool prompts rewritten with
decision trees and anti-patterns. Full skill-to-tool linking for all 37
packaged skills. Automatic iteration boost for skill-driven workflows.
Expanded bash allowlist (50+ commands). Streaming, chat, and project-building
examples across 3 notebooks. Comprehensive docstrings across every key module.
**32 skill tests. All passing.**

### Skills — Full Tool Linking

- **37 skill tool bundles** (up from 10) — every packaged skill now declares
  the built-in tools it needs. When a skill is selected, the agent auto-
  attaches the right tools without the caller having to wire them manually.
- **Shared tool groups** — `_FILE_CORE`, `_CODE_CORE`, `_WEB_CORE` reduce
  duplication across bundles and make it easy to add new skills.
- **`validate_tool_bundles()`** — new helper that checks every tool name in
  `SKILL_TOOL_BUNDLES` against the real builtin map. Catches typos and stale
  refs at test time.
- **Category-organised bundles** — web/scraping, code/development, devops,
  security, writing, research, lead gen, marketing, productivity, media,
  multi-agent.

### Agent — Iteration Boost & Efficiency

- **`_effective_max_iterations()`** — when skills inject extra tools and
  `max_iterations` is at the default (4), the runtime auto-boosts to 8 so
  skill-driven workflows can complete without cutting off early. An explicit
  override is always respected.
- **Single skill computation** — `run()` and `stream()` now compute
  `_selected_skills()` once and pass the result to `_effective_tools()`,
  `_skill_tool_names()`, and `_effective_max_iterations()`. Previously skills
  were recomputed up to 3 times per call.
- **`_effective_tools(selected_skills=)`** — accepts pre-computed skills to
  avoid redundant registry lookups.

### Tool Prompts — All 32 Upgraded

Every tool's `prompt.py` rewritten with:

- **Decision trees** — "Need to search? → `grep_files`. Need to find a file? → `glob_files`."
- **Anti-patterns** — "Don't use `cat` when `read_file` is available."
- **Workflow guidance** — "glob → read → edit → verify"
- **Cross-tool coordination** — each tool references the others it pairs with.

Upgraded tools: `read_file`, `write_file`, `edit_file`, `grep_files`,
`glob_files`, `bash`, `run_code`, `web_search`, `open_url`,
`playwright_browse`, `memory`, `plan_task`, `verify_output`, `sub_agent`,
`tool_search`, `decompose_problem`, `synthesize_evidence`, `decision_matrix`,
`build_prompt`, `gmail_search`, `google_calendar`, `google_drive`, `slack`,
`linear`, `jira`, `notion`, `confluence`, `custom_api`, `ask_user`,
`human_review`, `workspace_files`, `build_artifact`.

### Documentation

- **Comprehensive docstrings** added to all key modules:
  `agent.py` (module + class + every method), `builtins.py` (tool catalogue
  by category), `skills/loader.py` (execution flow diagram),
  `skills/registry.py` (search scoring weights), `skills/tool_bundles.py`
  (mapping guide), `deep/deep_agent/factory.py` (skill forwarding).
- **6 tool doc pages updated** in both `docs/` and `docs-app/` with enhanced
  prompts: bash, read-file, edit-file, write-file, glob-files, grep-files.
- **Skills guide updated** — new sections on iteration boost and tool bundle
  validation.
- **Notebook 27 rewritten** — 38 cells covering: catalog browse, search, tool
  bundles, validation, Agent streaming, DeepAgent streaming with verify,
  multi-turn chat, chat streaming, full project build, web scraping,
  DeepAgent chat streaming, runtime skill management, coverage check.
- **Notebook 29** (new) — DeepAgent with skills + memory + verification +
  reflection + multi-turn chat + sub-agent delegation + streaming.
- **Notebook 30** (new) — real-world full project build: scaffold FastAPI app,
  add DevOps config, security audit, web research, iterative chat build.
- **Skills guide** expanded with 7 real-world examples (full project build,
  web scraping, portfolio website, security audit, DevOps pipeline, DeepAgent
  streaming, multi-turn iterative building) plus streaming and chat sections
  with event type reference table.

### Bash Allowlist Expansion

- **50+ safe commands** added to `BashTool.allowed_command_prefixes`:
  `mkdir`, `touch`, `cp`, `mv`, `chmod`, `echo`, `grep`, `curl`, `docker`,
  `docker-compose`, `kubectl`, `terraform`, `aws`, `go`, `cargo`, `npx`,
  `tsc`, `eslint`, `black`, `isort`, `tree`, `du`, `awk`, `cut`, `tr`,
  `diff`, `xargs`, `tee`, `printf`, and more.
- Organised into categories: filesystem, text processing, git, Python,
  Node/JS, build/run, containers, network, other languages.

### Tests

- **15 new tests** (17 → 32 total in `test_skills_runtime.py`):
  - `test_agent_boosts_max_iterations_when_skills_are_active`
  - `test_agent_respects_explicit_max_iterations_override`
  - `test_agent_no_boost_without_skills`
  - `test_tool_bundle_names_all_exist_in_builtins`
  - `test_effective_tools_accepts_precomputed_skills`
  - `test_all_packaged_skills_have_tool_bundles`
  - `test_deep_agent_boosts_iterations_via_inner_agent`
  - `test_agent_chat_session_retains_skills`
  - `test_agent_chat_session_multi_turn_history`
  - `test_agent_stream_with_skills_yields_events`
  - `test_agent_stream_metadata_includes_skills`
  - `test_deep_agent_chat_retains_skills`
  - `test_deep_agent_stream_with_skills`
  - `test_chat_stream_yields_events`
  - `test_agent_with_memory_store_and_skills`

---

## [1.0.3] — 2026-04-11

Major feature release. **Super RAG subsystem**, **DeepAgent factory** with
verification / reflection / goal / sub-agent modes, **live multi-agent chat
REPL** (`shipit chat`), **Agent memory cookbook**, and deep docs + notebook
coverage across every new surface. **521 unit tests. 19 Bedrock end-to-end
smoke tests. All passing.**

### Super RAG (new)

- **`shipit_agent.rag` subsystem** — a self-contained, pluggable
  retrieval-augmented-generation stack:
  - `RAG.default(embedder=...)` one-liner facade
  - `DocumentChunker` with Onyx-style title prefix + metadata suffix +
    sentence boundaries + overlap
  - `Embedder` protocol with `HashingEmbedder` (stdlib-only deterministic)
    and `CallableEmbedder` (wrap any function)
  - `VectorStore` protocol + `InMemoryVectorStore` (pure-Python cosine)
  - `KeywordStore` protocol + `InMemoryBM25Store` (pure-Python BM25)
  - `HybridSearchPipeline` — vector + keyword in parallel, Reciprocal Rank
    Fusion, recency bias, reranker, context expansion (chunks above/below)
  - `LLMReranker` — zero-setup LLM-as-judge reranker
  - `TextExtractor` for TXT/MD/HTML (stdlib) plus lazy PDF/DOCX
  - `RAG.begin_run()` / `end_run()` per-run source tracker with thread-local
    isolation

- **`rag=` parameter on every agent type** — auto-wires three tools
  (`rag_search`, `rag_fetch_chunk`, `rag_list_sources`), augments the system
  prompt with citation instructions, and attaches `RAGSource[]` to
  `AgentResult.rag_sources` with stable `[1]`, `[2]`, … indices.

- **Adapters** — `DrkCacheVectorStore` (pgvector over psycopg2, read existing
  indexes), plus lazy Chroma / Qdrant / pgvector adapters.

### DeepAgent (new)

- **`shipit_agent.deep.DeepAgent`** — power-user factory for long, multi-step
  tasks. Bundles seven deep tools out of the box: `plan_task`,
  `decompose_problem`, `workspace_files`, `sub_agent`, `synthesize_evidence`,
  `decision_matrix`, `verify_output`.

- **One-flag power features**:
  - `verify=True` — runs `verify_output` against success criteria after every
    answer, verdict attached to `result.metadata["verification"]`
  - `reflect=True` — wraps in `ReflectiveAgent` for generate → critique →
    revise loop
  - `goal=Goal(...)` — switches to `GoalAgent` mode for decomposition +
    self-evaluation
  - `rag=RAG(...)` — grounded answers with auto-cited sources
  - `memory=AgentMemory(...)` — seeds inner `Agent.history` from conversation
    summary

- **`agents=` sub-agent delegation** — plug any mix of `Agent`, `DeepAgent`,
  `GoalAgent`, `ReflectiveAgent`, `AdaptiveAgent`, `Supervisor`,
  `PersistentAgent` as named delegates. The deep agent gains a
  `delegate_to_agent` tool it can call to hand off well-scoped sub-tasks
  while still using its own toolset to plan, take notes, and verify.

- **`create_deep_agent()` functional helper** — drop-in factory with
  auto-wrapping of plain Python callables as `FunctionTool` instances.

- **Nested event streaming** — when the parent calls `delegate_to_agent`, the
  tool captures the inner agent's `stream()` events into
  `tool_completed.metadata['events']` so UIs render sub-agent activity live.

- **Clean subpackage layout** — `shipit_agent/deep/deep_agent/{prompt,
toolset, verification, delegation, factory}.py`.

### Live chat REPL (new)

- **`shipit chat`** — modern interactive terminal REPL that talks to every
  agent type. Switch live with `/agent <type>`, index files mid-session with
  `/index <path>`, set goals with `/goal`, toggle `reflect`/`verify`, save
  and reload conversations, inspect tools and sources.

- **Rich slash commands**: `/help`, `/agent`, `/agents`, `/tools`, `/sources`,
  `/index`, `/rag`, `/goal`, `/reflect`, `/verify`, `/history`, `/clear`,
  `/save`, `/load`, `/reset`, `/quiet`, `/info`, `/exit`.

- **Pluggable LLM provider** via `--provider` (or `$SHIPIT_LLM_PROVIDER`),
  persistent sessions with `--session-dir`, pre-index files with
  `--rag-file`.

### Streaming across every agent type

- **`PersistentAgent.stream()`** added — yields events per step with
  checkpointing between.
- **`DeepAgent.stream()`** covers every execution mode: direct, verified
  (emits extra `run_completed` with verification verdict), reflective,
  goal-driven, and sub-agent delegation (nested events in tool metadata).
- **`rag_sources` event type** added to the runtime, emitted after every
  RAG-backed run with the consolidated citation list.
- **`create_deep_agent()` returns a streamable object** — `.stream()` works
  identically to `.run()`.

### Memory cookbook

- **Dedicated `docs/agent/memory.md` page** — explains the two complementary
  memory systems (`memory_store=` for the LLM's `memory` tool,
  `AgentMemory` for application-curated profiles), the OpenAI-style
  "remember things across sessions" pattern, and how to persist
  `SemanticMemory` across processes.

- **`DeepAgent` memory auto-hydration** — `memory=AgentMemory(...)` seeds the
  inner `Agent.history` from `memory.get_conversation_messages()`
  automatically.

- **`notebooks/26_agent_memory.ipynb`** — runnable end-to-end tour of every
  memory pattern.

### Docs

- **New Agent section** with 6 pages: Overview, Examples, Streaming, With
  RAG, With Tools, Memory, Sessions.
- **New Super RAG section** with 6 pages: Overview, Standalone, Files &
  Chunks, With Agent, With Deep Agents, Adapters, API.
- **New DeepAgent page** — full factory reference.
- **Modernised Architecture + Model Adapters** reference pages.
- **Parameters reference** — every constructor parameter for every agent
  type and key class, with types, defaults, and "use it when" notes.
- **Updated quickstart** — six sections covering Agent, deep agent, and
  Agent + RAG.
- **Updated FAQ** — new "Agent types — which one should I use?" section.
- **5 new notebooks** (22–26): RAG basics, RAG + Agent, RAG + Deep Agents,
  Deep Agent chat, Agent memory.
- **Full-width docs layout + collapsible TOC** with floating toggle,
  persistence via localStorage.

### Build + extras

- **`shipit-chat` script entry point** added in `pyproject.toml`.
- **`[project.optional-dependencies]`** expanded with granular extras: `rag`,
  `rag-openai`, `rag-cohere`, `rag-sentence-transformers`, `rag-chroma`,
  `rag-qdrant`, `rag-pgvector`, `rag-drk-cache`, `rag-pdf`, `rag-docx`,
  `rag-rerank-cohere`, `rag-rerank-cross-encoder`, plus `bedrock`, `google`,
  `groq`, `together`, `ollama`. The `all` extra bundles everything.

### Fixed

- **Tool schema format bug** — `RAGSearchTool`, `RAGFetchChunkTool`,
  `RAGListSourcesTool`, and `WebhookPayloadTool` were returning flat
  `{"name": ..., "description": ..., "parameters": ...}` dicts instead of
  the LiteLLM/OpenAI `{"type": "function", "function": {...}}` wrapper,
  causing Bedrock's Converse API to reject them with
  `validation errors detected: Value '' at 'toolConfig.tools.N.toolSpec.name'`.
  All four tool schemas are now properly wrapped. Regression test in
  `tests/test_tool_schemas_bedrock_compat.py` scans every built-in tool for
  the wrapped shape + non-empty `name`/`description` + Bedrock's regex
  constraint `[a-zA-Z0-9_-]+`.

- **`memory=AgentMemory` coercion bug** — `DeepAgent._resolve_memory` and
  `GoalAgent._build_agent` were auto-assigning `AgentMemory.knowledge` (a
  `SemanticMemory`) into `memory_store=` (which expects a `MemoryStore` with
  a different interface). The runtime later tried to call
  `memory_store.add(MemoryFact(...))` and crashed on the type mismatch. Fix:
  `memory=` now only seeds `history`; users pass `memory_store=` separately
  if they want the runtime's `memory` tool wired up.

- **`Agent.with_builtins(tools=[...])` keyword collision** — passing
  `tools=` alongside `with_builtins` raised
  `TypeError: got multiple values for keyword argument 'tools'` because the
  method built its own tool list and forwarded both. Fix:
  `with_builtins(tools=...)` now merges user tools with the builtin catalogue
  (last-write-wins on name collision).

- **`AgentDelegationTool` events in streaming** — the tool now uses the
  inner agent's `stream()` (when available) and packs events into
  `tool_completed.metadata['events']` so parent streams surface sub-agent
  activity.

### Test coverage

- **521 unit tests** (up from 285) — fully green.
- **19 end-to-end Bedrock smoke tests** in
  `scripts/smoke_bedrock_e2e.py` cover every public surface: plain Agent,
  custom `FunctionTool`, Agent + RAG with citation capture, `Agent.stream()`,
  `Agent.chat_session()`, DeepAgent with seven deep tools, DeepAgent + RAG,
  `DeepAgent.stream()`, `verify=True`, `goal=Goal(...)`,
  `DeepAgent.chat()`, `agents=[...]` sub-agent delegation, `GoalAgent`,
  `ReflectiveAgent`, `AdaptiveAgent`, `Supervisor`, `PersistentAgent`, the
  memory system, and the full-stack composition (`DeepAgent(rag, memory,
agents, verify)`). All 19 pass against real Bedrock with
  `bedrock/openai.gpt-oss-120b-1:0`.

### Changed

- **`DeepAgent.run()` auto-routes** to `GoalAgent` when `goal=` is set, to
  `ReflectiveAgent` when `reflect=True`, and runs the inner `Agent`
  otherwise. Verification mode is additive on top of all three.

---

## [1.0.2] — 2026-04-10

Major feature release. Adds deep agents, structured output, pipelines, agent
teams, advanced memory, output parsers, and nine runtime power features.
**285 tests. 12 runnable examples. 8 notebooks. 13 new doc pages.**

### Deep Agents — Beyond LangChain

- **`GoalAgent`** — Autonomous goal decomposition with success criteria
  tracking, self-evaluation, and streaming. Supports `.with_builtins()` for
  full tool access and `.stream()` for real-time events with output content.

- **`ReflectiveAgent`** — Self-evaluation and revision loop. Produces output,
  reflects critically (with quality score 0-1), and revises until threshold
  met. Streaming shows each reflection's quality and feedback.

- **`Supervisor` / `Worker`** — Hierarchical agent management. Supervisor
  plans, delegates to workers, reviews quality, sends work back for revision.
  `Supervisor.with_builtins()` creates workers with all tools automatically.

- **`AdaptiveAgent`** — Creates new tools at runtime from Python code.
  Auto-dedents code strings so notebook indentation works. Created tools are
  immediately available for agent runs.

- **`PersistentAgent`** — Checkpoint and resume across sessions. Saves
  progress periodically so long-running tasks survive interruptions.

- **`Channel` / `AgentMessage`** — Typed agent-to-agent communication with
  FIFO queues, acknowledgment, and history tracking.

- **`AgentBenchmark` / `TestCase`** — Systematic agent testing framework.
  Define expected output content, tool usage, and negative checks. Generates
  pass/fail reports with detailed failure reasons.

- **Memory for deep agents** — All deep agents accept `memory` parameter
  for conversation history across runs.

### Structured Output & Parsers

- **`output_schema` on `Agent.run()`** — Pass a Pydantic model or JSON schema
  dict. Returns typed, validated `result.parsed` instance. Schema instructions
  appended to user prompt (not system prompt) for Bedrock compatibility.

- **`JSONParser`** — Handles code fences, surrounding prose, schema validation.

- **`PydanticParser`** — Parse LLM output into Pydantic model instances.

- **`RegexParser`** — Extract structured data with named regex groups.

- **`MarkdownParser`** — Extract code blocks, headings, and lists.

### Composition

- **`Pipeline`** — Deterministic composition with `Pipeline.sequential()`,
  `parallel()`, conditional routing, function steps, and `{key}` template
  references. Supports `.stream()` for real-time step events.

- **`AgentTeam`** — Dynamic LLM-routed multi-agent coordination with
  `TeamAgent.with_builtins()`. Coordinator decides who works. Supports
  `.stream()` with full output content and worker tagging.

### Runtime Power Features

- **Parallel tool execution** — `parallel_tool_execution=True` runs concurrent
  tool calls via `ThreadPoolExecutor`.

- **Graceful tool failure** — Tool exceptions produce error messages instead
  of crashing. LLM can recover and try different approaches.

- **Context window management** — Token usage tracking across iterations.
  `context_window_tokens` enables automatic message compaction.

- **Hooks / middleware** — `AgentHooks` with `@on_before_llm`, `@on_after_llm`,
  `@on_before_tool`, `@on_after_tool` callbacks.

- **Mid-run re-planning** — `replan_interval=N` re-runs planner every N
  iterations.

- **Async runtime** — `AsyncAgentRuntime` with `async run()` and
  `async stream()` for FastAPI/Starlette.

- **Transient error auto-retry** — LLM adapters catch 429/500/502/503
  errors and re-raise as `ConnectionError` for automatic retry.

- **Advanced memory** — `ConversationMemory` (buffer/window/summary/token),
  `SemanticMemory` (embedding-based vector search), `EntityMemory` (track
  people/projects/concepts), `AgentMemory` (unified interface).

### Changed

- **Selective memory storage** (**breaking**) — Only tool results with
  `metadata={"persist": True}` are stored in memory.

- **Safer retry defaults** — `RetryPolicy.retry_on_exceptions` defaults to
  `(ConnectionError, TimeoutError, OSError)` instead of `(Exception,)`.

---

## [1.0.1] — 2026-04-09

Maintenance release. Bug fix in the tool runner plus repo hygiene,
contributor experience, and CI hardening. **Strongly recommended upgrade**
from 1.0.0 if you use Bedrock `gpt-oss-120b` or any model that occasionally
hallucinates `context` as a tool-call argument.

### Fixed

- **`ToolRunner.run_tool_call` argument collision** — Some LLMs (notably
  `bedrock/openai.gpt-oss-120b-1:0`) occasionally emit a `context` key in
  tool-call arguments, which would collide with the positional `context`
  parameter the runner passes to `tool.run()` and raise
  `TypeError: got multiple values for argument 'context'`. The runner now
  strips a reserved set of argument names (`context`, `self`) from tool-call
  arguments before forwarding them. Affects every built-in tool. Regression
  test added in `tests/test_construction_and_runner.py`.

### Added

- **`CHANGELOG.md`** at repo root in [Keep a Changelog](https://keepachangelog.com/) format. Mirrors `docs/changelog.md` but lives where GitHub Releases expects it.
- **`CONTRIBUTING.md`** at repo root with complete development setup, commit conventions, PR checklist, and step-by-step instructions for adding new LLM adapters and built-in tools.
- **GitHub issue templates** (`.github/ISSUE_TEMPLATE/`):
  - `bug_report.yml` — structured bug form with version, OS, provider, repro, traceback fields
  - `feature_request.yml` — structured feature proposal form with problem-first framing
  - `config.yml` — disables blank issues, adds contact links to docs, discussions, and security advisories
- **GitHub pull request template** (`.github/PULL_REQUEST_TEMPLATE.md`) with 12-item verification checklist.
- **Test CI workflow** (`.github/workflows/test.yml`) — runs `pytest -q` on Python 3.11 + 3.12 × Ubuntu + macOS (4 matrix cells). Smoke-tests all 11 LLM adapter imports including `LiteLLMProxyChatLLM` and `VertexAIChatLLM`. Cancels older runs on the same branch via concurrency group.
- **Gitleaks CI workflow** (`.github/workflows/gitleaks.yml`) — secret scanning on every push and PR via the licensed `gitleaks-action@v2`. Full git history scanned (`fetch-depth: 0`). Uploads SARIF findings to the GitHub Security tab, posts inline comments on PRs, and shows findings in the Actions summary panel.
- **Pre-commit config** (`.pre-commit-config.yaml`) — local hooks for trailing whitespace, EOF fixer, YAML/TOML validation, merge-conflict detection, private-key detection, `gitleaks v8.21.2`, and `ruff` lint + format. Install with `pre-commit install` after cloning.
- **Gitleaks allowlist** (`.gitleaks.toml`) — 14 path patterns and 12 regex patterns. Allowlists:
  - `.env.example`, docs, notebooks, tests (placeholder credentials)
  - `.shipit_notebooks/`, `.shipit_workspace/`, `sessions/`, `traces/`, `memory.json` (runtime tool outputs that contain scraped HTML like Pushly domainKeys)
  - Common scraped client-side ID patterns: `pushly(...)`, `UA-xxx`, `G-xxx`, `GTM-xxx`

### Changed

- **`.gitignore`** — rewritten to deduplicate entries and add `site/` (MkDocs build output), `.eggs/`, `pip-wheel-metadata/`. All runtime directories (`.shipit_workspace/`, `.shipit_notebooks/`, `.shipit_notebook_workspace/`) now properly ignored.
- Runtime tool outputs (`sessions/`, `traces/`, `memory.json`, `.shipit_notebooks/**`) untracked from git via `git rm --cached`. They were committed in 1.0.0 because `.gitignore` didn't cover them — gitleaks flagged scraped HTML content as false-positive "leaks" which is how the gap was discovered.

### Security

- **Added secret scanning to CI.** Every push and PR is scanned for leaked API keys, tokens, `.env` contents, and private keys before merge. False positives are managed via `.gitleaks.toml` allowlist.
- **Pre-commit secret scanning.** Contributors who install `pre-commit` hooks get gitleaks scanning on every local `git commit` — catches leaks before they reach GitHub.

### Docs

- **Contributing guide** with sections for "how to add a new LLM adapter" and "how to add a new built-in tool" — documents the patterns used for `VertexAIChatLLM` and `LiteLLMProxyChatLLM` in 1.0.0.
- **Release process** documented for maintainers (version bump → CHANGELOG move → commit → tag → push → CI publishes).

### Internal

- No runtime code changed. `shipit_agent/` module is byte-identical to 1.0.0.
- All 91 tests pass unchanged.
- PyPI package contents identical to 1.0.0 except for bumped version metadata and updated README.

---

## [1.0.0] — 2026-04-09

First stable release. Focused on making the agent loop **observable, interchangeable, and out of the way**.

### 🧠 Live reasoning / thinking events

- `LLMResponse.reasoning_content` field added to carry thinking/reasoning blocks from any provider
- New `_extract_reasoning()` helper handles three provider shapes:
  - Flat `reasoning_content` on the response message (OpenAI o-series, `gpt-oss`, DeepSeek R1, Anthropic via LiteLLM)
  - Anthropic `thinking_blocks[*].thinking` (Claude extended thinking)
  - `model_dump()` fallback for pydantic dumps
- Runtime emits `reasoning_started` + `reasoning_completed` events whenever reasoning content is non-empty
- **All three LLM adapters** — `OpenAIChatLLM`, `AnthropicChatLLM`, `LiteLLMChatLLM` / `BedrockChatLLM` — share the extraction helper
- `OpenAIChatLLM` auto-passes `reasoning_effort="medium"` for reasoning-capable models (`o1*`, `o3*`, `o4*`, `gpt-5*`, `deepseek-r1*`)
- `AnthropicChatLLM` supports `thinking_budget_tokens=N` to enable Claude extended thinking

### ⚡ Truly incremental streaming

- `agent.stream()` now runs the agent on a background daemon thread
- Events are pushed through a thread-safe `queue.Queue` as they're emitted
- Consumer loop yields events **the instant they happen** — no buffering, no batched delivery
- Worker exceptions are captured and re-raised on the consumer thread
- Works in Jupyter, VS Code, JupyterLab, WebSocket/SSE transports, and plain terminals

### 🛡️ Bulletproof Bedrock tool pairing

- Planner output is now injected as a `user`-role context message rather than an orphan `role="tool"` message — fixes Bedrock's _"number of toolResult blocks exceeds number of toolUse blocks"_ error
- Every `response.tool_calls` entry gets a tool-result message unconditionally:
  - Success → real tool-result
  - Retry → retries first, then final result or error
  - Unknown tool → synthetic `"Error: tool X is not registered"` tool-result
- Stable `call_{iteration}_{index}` tool_call_ids round-trip through message metadata
- Multi-iteration tool loops on Bedrock Claude, gpt-oss, and Anthropic native now work without `modify_params` band-aids

### 🔑 Zero-friction provider switching

- `build_llm_from_env()` walks upward from CWD to discover `.env`, so notebooks and scripts work regardless of where they're launched from
- **Nine providers** supported: `openai`, `anthropic`, `bedrock`, `gemini`, `vertex`, `groq`, `together`, `ollama`, and a generic `litellm` / `litellm_proxy` / `proxy` mode
- Per-provider credential validation with clear error messages
- `SHIPIT_OPENAI_TOOL_CHOICE=required` env var to force tool use on lazy models like `gpt-4o-mini`

### 🆕 Vertex AI support

- `VertexAIChatLLM` rewritten with proper Vertex AI credential handling:
  - `service_account_file="/path/to/sa.json"` — sets `GOOGLE_APPLICATION_CREDENTIALS` so `google-auth` picks it up
  - `project_id="my-gcp-project"` — injected as `vertex_project` completion kwarg
  - `location="us-central1"` — injected as `vertex_location` completion kwarg
- `build_llm_from_env('vertex')` reads `SHIPIT_VERTEX_CREDENTIALS_FILE` or `GOOGLE_APPLICATION_CREDENTIALS`, `VERTEXAI_PROJECT` or `GOOGLE_CLOUD_PROJECT`, and `VERTEXAI_LOCATION` or `VERTEX_LOCATION` or `GOOGLE_CLOUD_LOCATION`
- Clear error messages point at the exact env var you need to set

### 🆕 LiteLLM proxy server support

- New `LiteLLMProxyChatLLM` adapter for self-hosted LiteLLM proxy servers
- Accepts `api_base`, `api_key`, and `custom_llm_provider` (defaults to `"openai"` since the proxy always exposes an OpenAI-compatible HTTP API regardless of the upstream provider)
- `build_llm_from_env('litellm')` (or `'proxy'` or `'litellm_proxy'`) auto-detects proxy mode when `SHIPIT_LITELLM_API_BASE` is set, otherwise falls back to direct LiteLLM SDK mode
- Enables centralized proxy patterns: multi-team gateway, rate limiting, credential isolation, cost tracking

### 🌐 In-process Playwright for `open_url`

- `OpenURLTool` now uses Playwright's sync Chromium directly (headless, realistic desktop Chrome UA, 1280×800 viewport)
- Handles JS-rendered pages, anti-bot 503s, modern TLS/ALPN
- Stdlib `urllib` fallback when Playwright is not installed — **zero third-party HTTP dependencies** in the core fallback path
- Errors never raise out of the tool: they return as `ToolOutput` with a `warnings` list in metadata
- Rich metadata: `fetch_method`, `status_code`, `final_url`, `title`

### 🔍 Upgraded `ToolSearchTool`

- Replaced binary substring match with drk_cache-style fuzzy scoring: `SequenceMatcher.ratio() + 0.12 × token_hits`
- Configurable `limit` parameter, clamped to `[1, max_limit]`
- New init kwargs: `max_limit`, `default_limit`, `token_bonus`
- Structured error output for empty queries
- Ranked output with scores and "when to use" hints from `prompt_instructions`
- Noise filter: results below `score=0.05` dropped

### 🪵 Full event taxonomy

14 distinct event types with documented payloads:

`run_started`, `mcp_attached`, `planning_started`, `planning_completed`, `step_started`, `reasoning_started`, `reasoning_completed`, `tool_called`, `tool_completed`, `tool_retry`, `tool_failed`, `llm_retry`, `interactive_request`, `run_completed`

### 🔁 Iteration-cap summarization fallback

- If the model is still calling tools when `max_iterations` is reached, the runtime gives it one more turn with `tools=[]` to force a natural-language summary
- `run_completed` is never empty for normal runs
- Guarded with try/except so summarization failures can't mask the rest of the run

### Docs & packaging

- **Full MkDocs Material documentation site** at [docs.shipiit.com](https://docs.shipiit.com/)
- 16-page docs covering Getting Started, Guides, and Reference
- `.github/workflows/docs.yml` — auto-deploys docs on every push to `main`
- `.github/workflows/release.yml` — auto-publishes to PyPI on tag push
- `pyproject.toml`: `[project.urls]` points to correct GitHub org, adds `Documentation` and `Changelog` links
- `.env.example`: expanded with all new env vars documented
- `notebooks/04_agent_streaming_packets.ipynb`: full rewrite with .env loading, credential visibility printer, and live Markdown updates
- `README.md`: new v1.0 release section with 8 headline features, PyPI badges, docs site links

### Breaking changes

None — first stable release. Subsequent 1.x releases will maintain backward compatibility within the 1.x line.

---

[Unreleased]: https://github.com/shipiit/shipit_agent/compare/v4.0.0...HEAD
[4.0.0]: https://github.com/shipiit/shipit_agent/compare/v3.1.1...v4.0.0
[3.1.1]: https://github.com/shipiit/shipit_agent/compare/v3.1.0...v3.1.1
[3.1.0]: https://github.com/shipiit/shipit_agent/compare/v3.0.0...v3.1.0
[1.0.18]: https://github.com/shipiit/shipit_agent/compare/v1.0.17...v1.0.18
[1.0.17]: https://github.com/shipiit/shipit_agent/compare/v1.0.16...v1.0.17
[1.0.16]: https://github.com/shipiit/shipit_agent/compare/v1.0.15...v1.0.16
[1.0.15]: https://github.com/shipiit/shipit_agent/compare/v1.0.14...v1.0.15
[1.0.14]: https://github.com/shipiit/shipit_agent/compare/v1.0.13...v1.0.14
[1.0.13]: https://github.com/shipiit/shipit_agent/compare/v1.0.12...v1.0.13
[1.0.12]: https://github.com/shipiit/shipit_agent/compare/v1.0.11...v1.0.12
[1.0.11]: https://github.com/shipiit/shipit_agent/compare/v1.0.10...v1.0.11
[1.0.10]: https://github.com/shipiit/shipit_agent/compare/v1.0.9...v1.0.10
[1.0.1]: https://github.com/shipiit/shipit_agent/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/shipiit/shipit_agent/releases/tag/v1.0.0
