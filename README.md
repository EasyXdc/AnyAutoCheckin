# 🎫 AnyAutoCheckin

> [AnyRouter](https://anyrouter.top) 每日自动签到脚本

通过 Playwright 无头浏览器模拟真人访问控制台页面完成签到，自动绕过阿里云 WAF 反爬检测，支持 Server酱微信通知推送。

## ✨ 特性

- 🤖 **模拟真人行为**：先访问首页 → 再进入控制台，随机停留，随机 UA，防检测
- 🔒 **自动绕过 WAF**：阿里云 ESA 反爬挑战自动处理，无需手动操作
- 📱 **微信通知**：签到结果推送至微信，含账户额度、请求次数等详细信息
- ⚙️ **配置文件**：Cookie、通知开关等全部外置到 `config.json`，代码无需改动
- 🕐 **随机延迟**：0~120 秒随机等待，避免大量用户同一秒签到

## 📁 项目结构

```
AnyAutoCheckin/
├── auto_checkin.py          # 主脚本
├── config.example.jsonc     # 配置模板（提交到 Git）
├── config.json              # 你的配置（含敏感信息，已 .gitignore）
├── pyproject.toml           # 项目依赖
├── checkin.log              # 运行日志（自动生成）
└── README.md
```

## 🚀 快速开始

### 1. 安装依赖

需要 Python 3.10+ 和 [uv](https://docs.astral.sh/uv/)（或 pip）。

```bash
# 使用 uv（推荐）
uv sync
uv run playwright install chromium

# 或使用 pip
pip install playwright
playwright install chromium
```

### 2. 配置

复制配置模板并填入你的信息：

```bash
cp config.example.jsonc config.json
```

编辑 `config.json`：

```json
{
    "session_cookie": "你的session cookie值",
    "user_id": "",
    "site_url": "https://anyrouter.top",
    "notification": {
        "enabled": true,
        "serverchan_key": "你的Server酱SendKey"
    }
}
```

| 字段 | 说明 | 必填 |
|------|------|------|
| `session_cookie` | 浏览器 session cookie | ✅ |
| `user_id` | 用户 ID，留空则自动获取 | ❌ |
| `site_url` | 站点地址 | ❌ |
| `notification.enabled` | 是否开启微信通知 | ❌ |
| `notification.serverchan_key` | Server酱 SendKey | ❌ |

### 3. 获取 Session Cookie

1. 在浏览器登录 [https://anyrouter.top/console](https://anyrouter.top/console)
2. 按 `F12` 打开开发者工具
3. 切换到 **Console** 标签
4. 输入 `document.cookie` 回车
5. 找到 `session=xxxxx`，复制 `=` 后面的值到 `config.json`

> ⚠️ Cookie 有效期通常几周到几个月，过期后需重新获取并更新配置。

### 4. 运行测试

```bash
# uv
uv run python auto_checkin.py

# pip
python auto_checkin.py
```

运行成功后输出类似：

```
2026-06-15 09:00:42 [INFO] 开始执行签到 2026-06-15 09:00:42
2026-06-15 09:00:42 [INFO] 随机延迟 38 秒...
2026-06-15 09:01:20 [INFO] 访问首页...
2026-06-15 09:01:25 [INFO] 导航到控制台...
2026-06-15 09:01:30 [INFO] 签到接口返回: {'message': '', 'success': True}
2026-06-15 09:01:33 [INFO] 签到结果: {'success': True, 'message': '签到成功', ...}
2026-06-15 09:01:34 [INFO] Server酱通知推送成功
```

## 🕐 定时任务

### Linux 服务器（cron）

```bash
# 编辑 crontab
crontab -e

# 每天早上 9 点执行（请替换为你的实际路径）
0 9 * * * cd /你的路径/AnyAutoCheckin && /你的路径/AnyAutoCheckin/.venv/bin/python auto_checkin.py >> /你的路径/AnyAutoCheckin/checkin.log 2>&1
```

### macOS（launchd 或 crontab）

```bash
# crontab 方式（同上）
crontab -e
# 添加：
0 9 * * * cd /你的路径/AnyAutoCheckin && uv run python auto_checkin.py
```

## 📱 Server酱通知配置

1. 访问 [https://sct.ftqq.com](https://sct.ftqq.com) 用微信扫码登录
2. 在「Key & API」页面复制你的 SendKey
3. 填入 `config.json` 的 `notification.serverchan_key`
4. 设置 `notification.enabled` 为 `true`

签到后会收到微信推送，内容包含：

| 信息 | 示例 |
|------|------|
| 签到状态 | 成功 ✅ / 失败 ❌ |
| 用户名 | EasyXdc |
| 当前额度 | $1118.02 |
| 已用额度 | $107.00 |
| 剩余额度 | $1011.02 |
| 请求次数 | 989 |
| 邀请码 | 8hQJ |

不想用通知？设置 `"enabled": false` 即可。

## 🛡️ 防检测策略

脚本内置了多层防检测措施，确保账号安全：

| 策略 | 说明 |
|------|------|
| 模拟真人浏览路径 | 先访问首页停留 → 再进控制台 |
| 随机延迟 | 每个操作间 2~6 秒随机等待，总延迟 0~120 秒 |
| 随机 UA | 从 5 个真实 Chrome UA 中随机选用 |
| 反自动化检测 | `--disable-blink-features=AutomationControlled` |
| 真实浏览器环境 | 完整 Chromium 渲染，自动解决 WAF 挑战 |

## 🔧 常见问题

### Cookie 过期怎么办？

重新登录网站，按「获取 Session Cookie」步骤重新复制，更新 `config.json` 中的 `session_cookie` 即可。

### 服务器没有图形界面能跑吗？

可以。Playwright 的 headless 模式不需要图形界面，只需安装 Chromium：

```bash
playwright install chromium --with-deps   # 自动安装系统依赖
# 或
playwright install chromium               # 如果系统依赖已满足
```

### 签到失败提示「未登录」？

Cookie 已过期，需要重新获取。

### 不想收到微信通知？

`config.json` 中设置 `"enabled": false`。

### 想改签到时间？

修改 cron 表达式即可。例如改为每天早上 8:30：

```
30 8 * * * cd /你的路径/AnyAutoCheckin && ...
```

## 📄 License

MIT
