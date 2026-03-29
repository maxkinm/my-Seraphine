# 架构说明

Seraphine-App 是一个 **PyQt6 + asyncio** 的桌面应用，通过 LoL 客户端本地的 LCU 接口抓取数据。

## 模块划分

- `main.py`
  - 启动 UI
  - 启动后台协程任务（连接探测、profile 刷新、选人监听等）

- `core/connector.py`
  - 负责找到 LCU 的 `port` / `auth token`
  - 常见来源：客户端命令行参数或 lockfile

- `core/lcu_api.py`
  - 对 LCU 的 HTTP 请求封装（https://127.0.0.1:<port>/...）
  - 内置超时与失败日志（`[lcu] request failed ...`）

- `core/stats_fetcher.py`
  - “我”页：当前召唤师信息、段位、近期对局、常用英雄等
  - 选人页：队友/对手的段位与最近排位胜率
  - 对局详情：按 `gameId` 拉取 10 人面板并做字段兼容

- `core/cosmetics.py`
  - 装扮读取/应用
  - 对国服可能存在的 404/字段差异做 best-effort 兜底

- `ui/`
  - `ui/main_window.py`：主窗口与导航
  - `ui/components.py`：卡片组件（最近对局、玩家信息等）
  - `ui/pages/*`：具体页面
  - `ui/theme.py`：统一的阴影、圆角、渐变等样式工具

## 数据流（简化）

1. 程序启动后尝试连接 LCU（读取 port/token）
2. 连接成功后：
   - “我”页周期性刷新：`/lol-summoner/v1/current-summoner` + ranked + match-history
   - 选人页监听会话变化（WebSocket/轮询），在选人阶段批量抓取队友数据
3. UI 通过信号/回调更新卡片内容

## 兼容性原则

LCU 在不同地区/版本/启动方式（WeGame）可能存在：

- 接口 404/403
- 字段名不同（`gameCreation` vs `gameStartTime` 等）
- “当前召唤师专用接口”无法用于队友（例如 `current-ranked-stats`）

因此代码通常采用：

- 多路径探测（尝试多个 endpoint）
- 多字段解析 + 兜底
- best-effort：尽量展示可用信息，不因单个字段缺失而整体失败

