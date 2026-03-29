# 开发说明

## 运行

在 `Seraphine-App` 目录下：

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

> 如果你用 WeGame（管理员）启动 LoL，为了避免某些 LCU 接口超时/拒绝，建议也用管理员启动 VSCode/终端再运行。

## 项目结构

- `main.py`：程序入口；UI 初始化；后台任务调度
- `core/`
  - `connector.py`：连接探测（port/token）
  - `lcu_api.py`：LCU HTTP 封装（统一超时、日志）
  - `stats_fetcher.py`：段位/战绩/对局详情解析（字段兼容集中地）
  - `cosmetics.py`：装扮读取/应用
- `ui/`
  - `main_window.py`：主窗口/导航
  - `theme.py`：统一主题（阴影、渐变、卡片）
  - `components.py`：卡片组件
  - `pages/`：页面

## 数据抓取的建议写法

LCU 接口在不同地区/版本差异很大，建议遵循：

- 多 endpoint 探测（同一功能尝试多个路径）
- 多字段解析（例如时间字段 gameCreation / gameStartTime / ISO）
- best-effort：宁可某个字段缺失也不要整页崩掉
- 日志限频：高频刷新避免刷屏（参考 `_debug_mh/_debug_rank`）

## UI 风格

- 组件优先复用 `ui/theme.py` 的卡片/阴影
- 页面容器优先复用 `ui/pages/common.py::make_panel()`
- 胜负色：胜利蓝、失败红（与战绩列表一致）

## 调试技巧

- 在 `core/lcu_api.py` 里可以看到失败请求的统一日志：`[lcu] request failed ...`
- `core/stats_fetcher.py` 的 match-history 输出：
  - `[match-history] recent failed ...`
  - `[match-history] page0: ... latest=... oldest=...`

## 打包

- 参考 `docs/release_exe.md`

