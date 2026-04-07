import asyncio, sys, logging, os, json
from typing import List, Dict, Any, Tuple
from droidrun import DroidAgent, DroidConfig, DeviceConfig, AgentConfig, FastAgentConfig, LoggingConfig
from droidrun.agent.usage import track_usage

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
# ios runtest --bundle-id=ai.droidrun.droidrun-ios-portalUITests.xctrunner --test-runner-bundle-id=ai.droidrun.droidrun-ios-portalUITests.xctrunner --xctest-config=Droidrun.xctest
# ios forward 6643 6643

async def main(text='', serial=''):
    from droidrun import load_llm
    import os

    if text == '':
        text = "打开taptap应用，等待页面载入后，点击右上角登录图标，进入登录页面，选择下方第四个图标，进入邮箱账户登录页面， 输入SGqdwtxmcy.test@taptap.com 点击登录 同意协议后，在验证码输入窗口 分别点击数字键 9，3，3，0，4，1 , 最后判断登录是否成功 "
    if serial == '':
        serial = 'http://172.26.133.100:20000'

    GEMINI_API_KEY = "AIzaSyB-H-OXXmcpzqqRNWEeZWQWThHYdcl0kTQ"
    os.environ["GOOGLE_API_KEY"] = GEMINI_API_KEY

    llm = load_llm("GoogleGenAI", model="gemini-2.5-flash")
    tracker = track_usage(llm)
    config = DroidConfig(
        device=DeviceConfig(platform='ios', serial=serial),
        agent=AgentConfig(fast_agent=FastAgentConfig(vision=True)),
        logging=LoggingConfig(save_trajectory="action", trajectory_path="screenshots")
    )
    # ag = config.agent
    # print(ag)
    # exit(1)
    agent = DroidAgent(
        # goal='点击排行榜后，找到第三个游戏，点击浏览进入该游戏页面',
        # goal='打开TapTap应用',
        # goal = '等待页面载入后，点击右上角登录图标，进入登录页面',
        # goal = '点击登录按钮下方的第四个图标，进入邮箱账户登录页面，',
        # goal = '输入SGqdwtxmcy.test@taptap.com 点击登录',
        # goal = '在验证码输入窗口 分别点击数字键 9，3，3，0，4，1',
        goal=text,
        # goal = '截图',
        config=config,
        llms=llm,  # Provide LLM instance
    )

    result = await agent.run()
    print(f"Result: {result}")

    u = tracker.usage
    # gemini-2.5-flash 价格（仅供参考）
    input_price  = 0.3 / 1_000_000   # $/token
    output_price = 2.5 / 1_000_000
    cost = u.request_tokens * input_price + u.response_tokens * output_price

    print(f"tokens: {u.request_tokens} in / {u.response_tokens} out / {u.total_tokens} total")
    print(f"cost:   ${cost:.4f}")

if __name__ == "__main__":
    text = ''
    user_info = os.getenv("USER_INFO")
    device = os.getenv("DEVICE_ID") or ''
    if user_info:
        text = json.loads(user_info).get('text', '')

    if len(sys.argv)>1:
        text = sys.argv[1]
    if len(sys.argv)>2:
        device = sys.argv[2]
    
    asyncio.run(main(text, device))