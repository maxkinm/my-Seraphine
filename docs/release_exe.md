# EXE 打包说明

## 1) 准备

在项目根目录 `Seraphine-App`：

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

## 2) 一键打包

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1 -Clean
```

产物默认在：

`dist\Seraphine\Seraphine.exe`

## 3) 调试版（带控制台）

需要看日志时可打带控制台版本：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1 -Clean -Console
```

## 4) 运行建议

- 建议把 LoL（含 WeGame）和 Seraphine 统一为“同级权限”（都管理员或都非管理员）。
- 首次运行若被安全软件拦截，请加入信任后重试。

## 5) 本项目打包细节

- 已把 `assets/icons` 和英雄/召唤师技能静态数据打进 EXE。
- 配置文件改为用户目录：`%LOCALAPPDATA%\Seraphine\config.yaml`
- 图标缓存改为用户目录：`%LOCALAPPDATA%\Seraphine\cache\icons\`
