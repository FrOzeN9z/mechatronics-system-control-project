# fdm_host（兼容入口）

**主代码已迁至 `../arm_motion/`**：包名 `arm_motion`，含 `planning` / `io` / `pipeline` 与 `examples/` 课程脚本。

本目录保留是为了：

- 旧文档链接、习惯路径 `cd fdm_host`
- 下列脚本会 **转发** 到 `arm_motion/examples/`（请在仓库根 `print_arm` 下使用，保证能解析 `arm_motion` 包）

## 推荐用法

```powershell
cd D:\GUNDAM\print_arm\arm_motion
python examples\lesson_01_connect.py COM5
```

若仍从本目录运行：

```powershell
cd D:\GUNDAM\print_arm\fdm_host
python lesson_01_connect.py COM5
```

（脚本内部会把 `print_arm` 加入 `sys.path`。）

## 依赖

与 `../arm_motion/requirements.txt` 相同（`pyserial`）。可在 `arm_motion` 下建虚拟环境，或在本目录 `pip install -r requirements.txt`。
