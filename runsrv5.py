"""
runsrv5.py — FastAPI streaming server for droidrun iOS agent.

Usage:
    python runsrv5.py

API:
    GET/POST /runios/api/test?text=<goal>
    POST /runios/api/test  body: {"text": "<goal>"}

Response: text/event-stream (SSE)
    data: {"type": "thought",  "content": "..."}
    data: {"type": "action",   "tool": "click", "args": {...}, "result": "...", "success": true}
    data: {"type": "step",     "step": 1}
    data: {"type": "done",     "success": true,  "reason": "...", "steps": 5, "cost": 0.012, "tokens": {...}}
    data: {"type": "error",    "content": "..."}
"""

import asyncio
import json
import logging
import os
import sys

import uvicorn
from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from droidrun import DroidAgent, DroidConfig, DeviceConfig, AgentConfig, FastAgentConfig, LoggingConfig, load_llm
from droidrun.agent.usage import track_usage
from droidrun.agent.fast_agent.events import (
    FastAgentResponseEvent,
    FastAgentOutputEvent,
    FastAgentEndEvent,
)
from droidrun.agent.common.events import ToolExecutionEvent, ScreenshotEvent
from droidrun.agent.droid.events import FinalizeEvent

logging.basicConfig(level=logging.WARNING)

GEMINI_API_KEY = "AIzaSyB-H-OXXmcpzqqRNWEeZWQWThHYdcl0kTQ"
IOS_URL = "http://172.26.133.100:20000"
INPUT_PRICE  = 0.3  / 1_000_000   # $/token  gemini-2.5-flash
OUTPUT_PRICE = 2.5  / 1_000_000

DEFAULT_GOAL = (
    "打开taptap应用，等待页面载入后，点击右上角登录图标，进入登录页面，"
    "选择下方第四个图标，进入邮箱账户登录页面，"
    "输入SGqdwtxmcy.test@taptap.com 点击登录 同意协议后，"
    "在验证码输入窗口 分别点击数字键 9，3，3，0，4，1 , 最后判断登录是否成功"
)

app = FastAPI()


def _sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def run_agent_stream(text: str):
    os.environ["GOOGLE_API_KEY"] = GEMINI_API_KEY

    llm = load_llm("GoogleGenAI", model="gemini-2.5-flash")
    tracker = track_usage(llm)

    config = DroidConfig(
        device=DeviceConfig(platform="ios", serial=IOS_URL),
        agent=AgentConfig(fast_agent=FastAgentConfig(vision=True)),
        logging=LoggingConfig(save_trajectory="action", trajectory_path="screenshots"),
    )

    agent = DroidAgent(goal=text, config=config, llms=llm)

    step = 0
    try:
        handler = agent.run()
        async for ev in handler.stream_events():
            # step counter (每次 LLM 响应 = 新 step)
            if isinstance(ev, FastAgentResponseEvent):
                step += 1
                yield _sse({"type": "step", "step": step})
                if ev.thought:
                    yield _sse({"type": "thought", "content": ev.thought})

            elif isinstance(ev, ToolExecutionEvent):
                yield _sse({
                    "type": "action",
                    "tool": ev.tool_name,
                    "args": ev.tool_args,
                    "result": ev.summary,
                    "success": ev.success,
                })

            elif isinstance(ev, FastAgentOutputEvent):
                # tool results XML — skip, already covered by ToolExecutionEvent
                pass

            elif isinstance(ev, FastAgentEndEvent):
                pass  # FinalizeEvent handles final status

            elif isinstance(ev, FinalizeEvent):
                u = tracker.usage
                cost = u.request_tokens * INPUT_PRICE + u.response_tokens * OUTPUT_PRICE
                yield _sse({
                    "type": "done",
                    "success": ev.success,
                    "reason": ev.reason,
                    "steps": step,
                    "cost": round(cost, 6),
                    "tokens": {
                        "input": u.request_tokens,
                        "output": u.response_tokens,
                        "total": u.total_tokens,
                    },
                })

            elif isinstance(ev, ScreenshotEvent):
                pass  # skip binary

        # ensure result is awaited (drain workflow)
        await handler

    except Exception as e:
        yield _sse({"type": "error", "content": str(e)})


@app.get("/runios/api/test")
@app.post("/runios/api/test")
async def test_endpoint(text: str = Query(default="")):
    goal = text.strip() or DEFAULT_GOAL
    return StreamingResponse(
        run_agent_stream(goal),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8765)
