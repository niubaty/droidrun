"""
runsrv5.py — FastAPI streaming server for droidrun iOS agent.

Usage:
    python runsrv5.py

API:
    GET/POST /runios/api/test?text=<goal>

Response: text/event-stream (SSE), 每行是 runios5.py 的一行输出
"""

import asyncio
import os
import sys

import uvicorn
from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runios5.py")
PYTHON = sys.executable

DEFAULT_GOAL = (
    "打开taptap应用，等待页面载入后，点击右上角登录图标，进入登录页面，"
    "选择下方第四个图标，进入邮箱账户登录页面，"
    "输入SGqdwtxmcy.test@taptap.com 点击登录 同意协议后，"
    "在验证码输入窗口 分别点击数字键 9，3，3，0，4，1 , 最后判断登录是否成功"
)

app = FastAPI()


async def stream_subprocess(text: str):
    proc = await asyncio.create_subprocess_exec(
        PYTHON, SCRIPT, text,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,  # 合并 stderr 到 stdout
    )
    try:
        while True:
            line = await proc.stdout.readline()
            if not line:
                break
            yield f"data: {line.decode('utf-8', errors='replace').rstrip()}\n\n"
    finally:
        proc.kill() if proc.returncode is None else None
        await proc.wait()


@app.get("/runios/api/test")
@app.post("/runios/api/test")
async def test_endpoint(text: str = Query(default="")):
    goal = text.strip() or DEFAULT_GOAL
    return StreamingResponse(
        stream_subprocess(goal),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=30000)
