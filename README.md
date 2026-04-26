# Seraphine-App

当前版本：`v1.1.0`

一个基于 **PyQt6** 的桌面小工具，用于连接英雄联盟客户端（LCU 本地接口）并展示：

- 选人阶段：双方队友信息（段位 / 近两月排位胜率 / 常用英雄）
- “我”页面：当前账号段位、常用英雄、近期对局（含大乱斗）
- 对局详情：战绩点击后查看 10 人面板
- 装扮：读取/应用部分装扮配置（best-effort）

> 注意：本项目依赖本机已启动并登录的英雄联盟客户端（LCU）。未启动或未登录时多数功能会显示“未连接”。

## 文档

更详细文档在 `docs/`：

- `docs/usage.md`：使用说明
- `docs/config.md`：配置说明
- `docs/troubleshooting.md`：排障
- `docs/dev.md`：开发说明
- `docs/architecture.md`：架构
- `docs/release_exe.md`：打包 EXE
- `docs/changelog.md`：版本更新日志

## 环境要求

- Windows 10/11
- Python 3.10+（推荐 3.11/3.12）
- 英雄联盟客户端（国服/国际服均可，接口字段可能略有差异）

## 安装

在 `Seraphine-App` 目录下：

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

## 运行

```powershell
.\.venv\Scripts\python main.py
```

## 打包 EXE（Windows）

在 `Seraphine-App` 目录下：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1 -Clean
```

生成路径：

`dist\Seraphine\Seraphine.exe`

## 常见提醒（很重要）

- 如果你用 **WeGame（管理员权限）** 启动 LoL，建议也用 **管理员权限** 启动 Seraphine，否则部分 LCU 接口可能出现 `status=0`/超时，导致战绩/段位取不到。
- 遇到问题优先看控制台：`[lcu] request failed`、`[match-history]`、`[profile] refresh failed`。

## 项目结构

- `main.py`：程序入口
- `core/`：LCU 连接、数据抓取、装扮逻辑
- `ui/`：PyQt6 UI 与组件
- `utils/`：静态数据/图标缓存等

## 免责声明

本项目仅供学习交流，不保证在所有地区/版本客户端上稳定可用。

