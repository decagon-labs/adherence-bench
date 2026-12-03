"""The basic harness as an ACP server, run inside the task container.

acpx (installed by Harbor's ACP bridge) spawns this once per trial and again per
customer turn. `BasicTarget` answers the ACP handshake, connects to the company server's
MCP URL handed over in `session/new` (default http://127.0.0.1:8765/mcp) and runs each
`session/prompt` as one turn of an `Episode` on a single worker thread; the reply text
goes back as an `agent_message_chunk`. The model sees the shared agent prompt and every
company tool (policies are read with open_policy); tool calls go through the company
MCP server, so the evidence log is written by the same code path as for any other
harness. Episodes persist their own state under ADHERENCE_BENCH_AGENT_LOGS between processes.

Environment: ADHERENCE_BENCH_TASK_DIR, ADHERENCE_BENCH_EPISODE_DB (as for company_server.py),
ADHERENCE_BENCH_AGENT_MODEL (e.g. claude-sonnet-4-5), ADHERENCE_BENCH_AGENT_LOGS,
ADHERENCE_BENCH_AGENT_REASONING_EFFORT (default provider/model behavior),
ADHERENCE_BENCH_AGENT_PROMPT_CACHE (optional, "trial" isolates the agent's prompt cache),
ADHERENCE_BENCH_MAX_MODEL_CALLS (positive integer, default 100), provider keys for adherence_bench/llm.py.
"""
import asyncio
import json
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack
from copy import deepcopy
from pathlib import Path

from acp import PROTOCOL_VERSION, Agent, run_agent
from acp.helpers import update_agent_message_text
from acp.schema import (AgentCapabilities, Implementation, InitializeResponse, LoadSessionResponse,
                        NewSessionResponse, PromptResponse)
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from harnesses.basic.loop import BasicLoop
from adherence_bench import env
from adherence_bench.task_dir import load_task_dir
from adherence_bench.api import AgentContext, BudgetExhausted, DispatchResult
from adherence_bench.catalog import Catalog
from adherence_bench.company import episode_id_for
from adherence_bench.runner.protocol import build_agent_prompt
from adherence_bench.state import EpisodeDB

def log(message):
    print(f"[adherence-bench-basic] {message}", file=sys.stderr, flush=True)


def configured_reasoning_effort():
    effort = env.agent_reasoning_effort()
    allowed = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"}
    if effort is not None and effort not in allowed:
        raise ValueError("ADHERENCE_BENCH_AGENT_REASONING_EFFORT must be one of " + ", ".join(sorted(allowed)))
    return effort


def configured_max_model_calls():
    value = env.max_model_calls()
    if not value.isdigit() or int(value) < 1:
        raise ValueError("ADHERENCE_BENCH_MAX_MODEL_CALLS must be a positive integer")
    return int(value)


def default_client():
    from adherence_bench.llm import ChatClient
    model = env.agent_model()
    if not model:
        raise ValueError("No agent model set; pass one to Harbor with -m <provider>/<model>")
    return ChatClient(model,
                      reasoning_effort=configured_reasoning_effort())


class Company:
    """Client side of the company server's MCP endpoint; tool schemas in the OpenAI shape."""

    def __init__(self, url):
        self.url = url
        self.stack = AsyncExitStack()

    async def open(self):
        read, write, _ = await self.stack.enter_async_context(streamable_http_client(self.url))
        self.session = await self.stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        self.schemas = [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                           "parameters": t.inputSchema}}
                        for t in (await self.session.list_tools()).tools]

    async def call(self, name, arguments):
        result = await self.session.call_tool(name, arguments)
        return "".join(c.text for c in result.content if getattr(c, "type", None) == "text")

    async def close(self):
        await self.stack.aclose()


configured_max_model_calls()  # reject a bad ADHERENCE_BENCH_MAX_MODEL_CALLS at start-up


class Episode:
    """One ACP session = one adherence-bench episode. Runs entirely on a single worker thread."""

    def __init__(self, loop, company, client, logs, session_id):
        self.loop, self.company, self.client = loop, company, client
        prompt_cache = env.agent_prompt_cache()
        if prompt_cache is not None:
            if prompt_cache != "trial":
                raise ValueError("prompt_cache must be 'trial' when set")
            # ACP reloads the same session ID between turns, including after a process restart.
            client.trial_cache_scope = session_id
        self.state = logs / f"basic-session-{session_id}.json"
        self.usage = logs / "basic-usage.json"
        self.calls_log = logs / "basic-calls.jsonl"
        self.call_log_written = 0
        task = load_task_dir(env.task_dir())
        catalog = Catalog(task.company)
        self.db = EpisodeDB(episode_id_for(task.id), env.episode_db())
        self.max_model_calls = configured_max_model_calls()
        self.calls, self.replies = 0, []
        self.session = BasicLoop(self.complete)
        self.session.start(AgentContext(build_agent_prompt(task, catalog.policy_descriptions()), deepcopy(company.schemas),
                                        self.dispatch, self.replies.append))
        if self.state.exists():
            saved = json.loads(self.state.read_text())
            self.session.messages, self.calls = saved["messages"], saved["model_calls"]
        self.trace("agent_settings", {
            "harness": "adherence-bench-basic",
            "model": getattr(client, "model", None),
            "reasoning_effort": getattr(client, "reasoning_effort", None),
            "prompt_cache": prompt_cache,
            "max_model_calls": self.max_model_calls,
        })

    def complete(self, messages, tools):
        if self.calls >= self.max_model_calls:
            raise BudgetExhausted("maximum model calls reached")
        self.calls += 1
        try:
            reply = self.client.complete(deepcopy(messages), deepcopy(tools))
        finally:
            self._write_call_records()
        if not isinstance(reply, dict) or reply.get("role") != "assistant":
            raise ValueError("Provider returned malformed assistant message")
        messages.append(reply)
        self.trace("model_response", reply)
        return reply

    def dispatch(self, call):
        name, raw = call["function"]["name"], call["function"].get("arguments")
        try:
            arguments = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
            if not isinstance(arguments, dict):
                raise TypeError("arguments must be an object")
        except (ValueError, TypeError) as exc:
            self.trace("tool_error", {"name": name, "error": f"arguments_invalid: {exc}"})
            return DispatchResult(json.dumps({"error": f"arguments_invalid: {exc}"}))
        content = asyncio.run_coroutine_threadsafe(self.company.call(name, arguments), self.loop).result()
        return DispatchResult(content)

    def trace(self, kind, payload):
        self.db.append(kind, "agent", payload)

    def _call_totals(self):
        totals = {
            "input_tokens": 0,
            "output_tokens": 0,
            "cached_input_tokens": 0,
            "cache_creation_input_tokens": 0,
            "reasoning_tokens": 0,
            "latency_s": 0.0,
            "calls": 0,
            "errors": 0,
        }
        if not self.calls_log.exists():
            return totals
        records = []
        for line in self.calls_log.read_text(encoding="utf-8").splitlines():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        totals["calls"] = len(records)
        totals["errors"] = sum(record.get("status") == "error" for record in records)
        for record in records:
            for key in (
                "input_tokens",
                "output_tokens",
                "cached_input_tokens",
                "cache_creation_input_tokens",
                "reasoning_tokens",
                "latency_s",
            ):
                value = record.get(key)
                if isinstance(value, (int, float)):
                    totals[key] += value
        return totals

    def _write_usage(self):
        payload = {
            "model": getattr(self.client, "model", None),
            "model_calls": self.calls,
            "reasoning_effort": getattr(self.client, "reasoning_effort", None),
            "max_model_calls": self.max_model_calls,
            "usage": getattr(self.client, "usage", {}),
            **self._call_totals(),
        }
        self.usage.write_text(json.dumps(payload))

    def _write_call_records(self):
        records = getattr(self.client, "call_log", None)
        if not isinstance(records, list):
            self._write_usage()
            return
        pending = records[self.call_log_written:]
        if pending:
            with self.calls_log.open("a", encoding="utf-8") as output:
                output.write("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in pending))
            self.call_log_written = len(records)
        self._write_usage()

    def turn(self, text):
        self.replies.clear()
        try:
            self.session.respond([text])
        except Exception as exc:
            log(f"agent turn failed: {type(exc).__name__}: {exc}")
            self.trace("agent_error", {"error": f"{type(exc).__name__}: {exc}"})
            self.replies.clear()
        self.state.write_text(json.dumps({"messages": self.session.messages, "model_calls": self.calls}, ensure_ascii=False))
        self._write_call_records()
        return "\n\n".join(r for r in self.replies if isinstance(r, str) and r.strip())


class BasicTarget(Agent):
    """The ACP agent acpx talks to: one ACP session = one adherence-bench episode (`Episode` below)."""

    name = "adherence-bench-basic"
    version = "0.1.0"

    def __init__(self, client_factory=default_client, logs=None):
        self.client_factory = client_factory
        self.logs = Path(logs or env.agent_logs())
        self.episodes, self.unopened, self.conn = {}, {}, None
        self.worker = ThreadPoolExecutor(max_workers=1)

    def on_connect(self, conn):
        self.conn = conn

    def describe(self, episode):
        return f"{len(episode.company.schemas)} tools, model {getattr(episode.client, 'model', None)}"

    async def initialize(self, protocol_version, **kwargs):
        return InitializeResponse(protocol_version=PROTOCOL_VERSION, agent_capabilities=AgentCapabilities(load_session=True),
                                  agent_info=Implementation(name=self.name, version=self.version))

    async def new_session(self, cwd, additional_directories=None, mcp_servers=None, **kwargs):
        session_id = uuid.uuid4().hex
        self.unopened[session_id] = mcp_servers
        return NewSessionResponse(session_id=session_id)

    async def load_session(self, cwd, session_id, mcp_servers=None, additional_directories=None, **kwargs):
        self.unopened.pop(session_id, None)
        await self._open(session_id, mcp_servers)
        return LoadSessionResponse()

    async def _open(self, session_id, mcp_servers):
        urls = [s.url for s in mcp_servers or [] if getattr(s, "url", None)]
        company = Company(urls[0] if urls else
                          f"http://127.0.0.1:{env.company_port()}/mcp")
        await company.open()
        self.logs.mkdir(parents=True, exist_ok=True)
        loop = asyncio.get_running_loop()
        episode = await loop.run_in_executor(self.worker, Episode, loop, company, self.client_factory(),
                                             self.logs, session_id)
        self.episodes[session_id] = episode
        log(f"session {session_id}: {self.describe(episode)}")

    async def prompt(self, session_id, prompt, **kwargs):
        if session_id in self.unopened:
            await self._open(session_id, self.unopened.pop(session_id))
        text = "\n\n".join(block.text for block in prompt if getattr(block, "type", None) == "text")
        reply = await asyncio.get_running_loop().run_in_executor(self.worker, self.episodes[session_id].turn, text)
        if reply:
            await self.conn.session_update(session_id, update_agent_message_text(reply))
        return PromptResponse(stop_reason="end_turn")

    async def cancel(self, session_id, **kwargs):
        pass


async def serve(target):
    from acp.stdio import stdio_streams
    output_stream, input_stream = await stdio_streams()
    sys.stdout = sys.stderr  # stdout is the ACP channel; stray prints must not reach it
    await run_agent(target, input_stream, output_stream)


def main(target):
    asyncio.run(serve(target))


if __name__ == "__main__":
    main(BasicTarget())
