"""
Any Router 每日自动签到脚本
通过 Playwright 模拟浏览器访问控制台页面完成签到

配置文件：config.json（参考 config.example.jsonc）
"""

import asyncio
import json
import logging
import random
import re
import sys
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright

# ============================================================
# 常量
# ============================================================

BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "config.json"
LOG_FILE = BASE_DIR / "checkin.log"

# 额度换算：1 美元 = 500000 单位
QUOTA_PER_DOLLAR = 500000

# UA 池，随机选用避免指纹单一
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
]

# ============================================================
# 日志
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


# ============================================================
# 配置加载
# ============================================================


def load_config() -> dict:
    """加载 config.json，缺少字段时使用默认值"""
    if not CONFIG_FILE.exists():
        logger.error(f"配置文件不存在: {CONFIG_FILE}")
        logger.error("请复制 config.example.jsonc 为 config.json 并填入你的信息")
        sys.exit(1)

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        raw = f.read()

    # 去除 // 注释（简易处理，不覆盖引号内的 //）
    lines = []
    for line in raw.splitlines():
        stripped = re.sub(r'(?<!:)//.*$', '', line)
        lines.append(stripped)
    cleaned = "\n".join(lines)

    cfg = json.loads(cleaned)

    # 必填校验
    if not cfg.get("session_cookie"):
        logger.error("config.json 中 session_cookie 不能为空")
        sys.exit(1)

    # 默认值填充
    cfg.setdefault("user_id", "")
    cfg.setdefault("site_url", "https://anyrouter.top")
    cfg.setdefault("notification", {})
    cfg["notification"].setdefault("enabled", False)
    cfg["notification"].setdefault("serverchan_key", "")

    return cfg


# ============================================================
# 签到核心逻辑
# ============================================================


async def do_checkin(cfg: dict) -> dict:
    """
    使用 Playwright 模拟真人访问控制台页面完成签到。
    返回 {"success": bool, "message": str, "quota": str, "user_info": dict|None}
    """
    result = {
        "success": False,
        "message": "",
        "quota": "",
        "user_info": None,
    }

    session_cookie = cfg["session_cookie"]
    user_id = cfg.get("user_id", "")
    site_url = cfg.get("site_url", "https://anyrouter.top")
    ua = random.choice(USER_AGENTS)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=ua,
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
        )

        # 注入 session cookie
        await context.add_cookies([
            {
                "name": "session",
                "value": session_cookie,
                "domain": "anyrouter.top",
                "path": "/",
            }
        ])

        page = await context.new_page()

        try:
            # ---- 第1步：访问首页，模拟真人自然浏览 ----
            logger.info("访问首页...")
            await page.goto(site_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(2, 5))

            # ---- 第2步：导航到控制台，触发自动签到 ----
            logger.info("导航到控制台...")
            await page.goto(
                f"{site_url}/console",
                wait_until="networkidle",
                timeout=60000,
            )
            await asyncio.sleep(random.uniform(3, 6))

            # ---- 第3步：签到接口 ----
            # 先尝试获取 user_id（如果配置中没有的话）
            if not user_id:
                logger.info("配置中无 user_id，尝试自动获取...")
                user_resp = await page.evaluate("""
                    async () => {
                        const res = await fetch('/api/user/self');
                        return await res.json();
                    }
                """)
                if user_resp.get("success") and user_resp.get("data"):
                    user_id = str(user_resp["data"].get("id", ""))
                    logger.info(f"自动获取到 user_id: {user_id}")

            # 调用签到 API
            sign_resp = await page.evaluate("""
                async () => {
                    const res = await fetch('/api/user/sign_in', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'new-api-user': '""" + user_id + """'
                        }
                    });
                    return await res.json();
                }
            """)
            logger.info(f"签到接口返回: {sign_resp}")

            if sign_resp.get("success"):
                result["success"] = True
                result["message"] = sign_resp.get("message") or "签到成功"
            else:
                msg = sign_resp.get("message", "")
                if "已" in msg or "already" in msg.lower():
                    result["success"] = True
                    result["message"] = msg or "今日已签到，无需重复签到"
                else:
                    result["message"] = msg or "签到失败"

            # ---- 第4步：查询用户完整信息 ----
            user_resp = await page.evaluate("""
                async () => {
                    const res = await fetch('/api/user/self', {
                        headers: {'new-api-user': '""" + user_id + """'}
                    });
                    return await res.json();
                }
            """)
            if user_resp.get("success") and user_resp.get("data"):
                d = user_resp["data"]
                result["user_info"] = d
                quota_usd = d.get("quota", 0) / QUOTA_PER_DOLLAR
                used_usd = d.get("used_quota", 0) / QUOTA_PER_DOLLAR
                result["quota"] = f"${quota_usd:.2f}（已用 ${used_usd:.2f}）"

        except Exception as e:
            result["message"] = f"签到异常: {e}"
            logger.error(f"签到异常: {e}", exc_info=True)

        finally:
            await asyncio.sleep(random.uniform(1, 3))
            await browser.close()

    return result


# ============================================================
# 通知
# ============================================================


def notify_serverchan(cfg: dict, title: str, content: str) -> bool:
    """通过 Server酱推送通知到微信"""
    noti = cfg.get("notification", {})

    if not noti.get("enabled"):
        logger.info("通知未启用，跳过推送")
        return False

    key = noti.get("serverchan_key", "")
    if not key:
        logger.info("Server酱 Key 为空，跳过推送")
        return False

    try:
        import urllib.parse
        import urllib.request

        url = f"https://sctapi.ftqq.com/{key}.send"
        data = urllib.parse.urlencode({"title": title, "desp": content}).encode()
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")

        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())
            if result.get("code") == 0:
                logger.info("Server酱通知推送成功")
                return True
            else:
                logger.warning(f"Server酱推送失败: {result}")
                return False
    except Exception as e:
        logger.warning(f"Server酱推送异常: {e}")
        return False


# ============================================================
# 主流程
# ============================================================


async def main():
    logger.info("=" * 50)
    logger.info(f"开始执行签到 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    cfg = load_config()

    # 随机延迟 0~120 秒，避免所有用户同一秒签到
    jitter = random.uniform(0, 120)
    logger.info(f"随机延迟 {jitter:.0f} 秒...")
    await asyncio.sleep(jitter)

    result = await do_checkin(cfg)

    # 构建通知内容
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title = "✅ AnyRouter 签到成功" if result["success"] else "❌ AnyRouter 签到失败"

    u = result.get("user_info") or {}
    quota_val = u.get("quota", 0) / QUOTA_PER_DOLLAR if u else 0
    used_val = u.get("used_quota", 0) / QUOTA_PER_DOLLAR if u else 0
    remain_val = quota_val - used_val

    content = f"""
## 签到结果

- **时间**: {now}
- **状态**: {"成功 ✅" if result["success"] else "失败 ❌"}
- **消息**: {result["message"]}

## 账户信息

| 项目 | 详情 |
|------|------|
| 用户名 | {u.get("display_name", "未知")} |
| 账号 | {u.get("username", "未知")} |
| 用户ID | {u.get("id", "未知")} |
| 当前额度 | ${quota_val:.2f} |
| 已用额度 | ${used_val:.2f} |
| 剩余额度 | ${remain_val:.2f} |
| 请求次数 | {u.get("request_count", 0)} |
| 用户组 | {u.get("group", "未知")} |
| 邀请码 | {u.get("aff_code", "未知")} |
| 邀请人数 | {u.get("aff_count", 0)} |
"""

    logger.info(f"签到结果: {result}")
    notify_serverchan(cfg, title, content)
    logger.info("签到流程结束")


if __name__ == "__main__":
    asyncio.run(main())
