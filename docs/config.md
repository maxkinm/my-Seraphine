# 配置说明（config.yaml）

配置文件路径：`Seraphine-App/config.yaml`

> 修改后通常无需重启客户端；如界面没有变化，重启 Seraphine 即可。

## settings

- `auto_accept`：是否自动接受对局（true/false）
- `auto_accept_delay`：自动接受延迟（秒）
- `minimize_to_tray`：最小化到托盘

## stats_analysis

- `max_matches`：用于统计分析的最大对局数（影响速度）
- `top_champions`：常用英雄展示数量
- `show_overlay`：是否显示一些提示/覆盖层（按项目实现）
- `min_winrate_warning`：胜率低于该阈值时提示
- `weights`：综合评分权重
  - `kda`
  - `win_rate`

## client

- `paths`：可选客户端路径列表（首页下拉）
- `selected`：当前选择的客户端路径（字符串，通常带引号）

## auto_helper

- `enabled`：是否启用自动辅助逻辑
- `priority_champions`：优先英雄（championId 列表）
- `ban_champions`：禁用英雄（championId 列表）
- `avoid_teammate_pick`：尽量避免与队友重复选择（按项目实现）

## connection

- `retry_interval`：重连间隔（秒）
- `use_websocket`：是否启用 WebSocket（用于更快的状态推送/监听）

## championId 从哪里来？

- 项目内部通过 Data Dragon/静态数据做解析与图标缓存
- 你也可以在对局详情/日志里看到部分英雄 id（取决于输出）

