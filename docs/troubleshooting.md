# 排障

这份文档更偏“遇到问题怎么定位”。

## 0. 先看控制台日志

常见关键字：

- `[lcu] request failed: ... err_type=... err=...`
  - 代表请求 LCU 失败（超时、权限、连接断开）
- `[match-history] recent failed: ... status=...`
  - 代表拉取战绩列表失败
- `[match-history] page0: games=... latest=... oldest=...`
  - 代表 LCU 返回的“第一页战绩”范围（能直接判断 LCU 是否只给了旧数据）
- `[profile] refresh failed: ...`
  - “我”页刷新逻辑异常（通常是代码异常或字段兼容问题）

反馈问题时，把这些行粘出来最有效。

## 1) 首页显示已连接，但“我”页显示未连接 / 一直不出数据

可能原因：

- “我”页刷新遇到异常（控制台会刷 `[profile] refresh failed`）
- LCU 某些接口被拒绝/超时，导致刷新链路中断

建议：

- 先看控制台有没有 `[profile] refresh failed`，有就把错误内容发出来
- 如果你用 WeGame（管理员）启动 LoL：也用管理员启动 Seraphine

## 2) `[lcu] request failed ... status=0` 或者 `err_type=TimeoutError`

原因通常是：

- 权限不一致（LoL 以管理员启动，而 Seraphine 不是）
- 客户端刚启动，LCU 尚未完全就绪
- HTTPS 本地回环偶发超时

解决：

- 用管理员启动 Seraphine（与客户端保持同级权限）
- 等待 10~30 秒再观察
- 关闭并重开客户端/Seraphine

## 3) 近期对局“只到 2 月”，但你明明 3 月有打

先看控制台：

- 如果 `[match-history] page0 ... latest=02-xx ...`：说明 **LCU 只返回了旧数据**
  - 可以尝试在 LoL 客户端里手动打开一次“战绩/对局历史”，有时会触发刷新
  - 或重启客户端

- 如果 `latest` 已经是 03-xx，但界面还是旧的：
  - 通常是 UI 刷新链路中断（看 `[profile] refresh failed`）

## 4) 对局详情页：点击左侧对局无反应/获取失败，或 gameId 变成负数

原因：

- Qt `pyqtSignal(int)` 在某些环境会出现 32 位溢出，大 gameId 会变成负数

解决：

- 用 `pyqtSignal(object)` / 字符串传递 gameId

## 5) 队友段位都一样 / 都是未知

- “都一样”：常见原因是误用 `current-ranked-stats`（只对当前账号有效）
- “都未知”：常见原因是 ranked 接口在某些版本/阶段受限或超时

建议：

- 确认控制台是否存在 `[ranked] unresolved` 或 `[lcu] request failed`
- 选人阶段敌方/非好友数据可能天然拿不到（LCU 限制）

## 6) 队列名称显示成“队列 2400”等编号

- 本质是 queueId 没有映射到中文名
- 解决方式：优先用 `/lol-game-queues/v1/queues` 获取映射并缓存；再兜底显示“未知模式/自定义/大乱斗”等

## 7) 代码报错（IndentationError / NameError 等）

- 这类是 Python 语法/变量问题，通常会直接阻断页面刷新
- 把报错整段（从 Traceback 开始）发出来即可定位

