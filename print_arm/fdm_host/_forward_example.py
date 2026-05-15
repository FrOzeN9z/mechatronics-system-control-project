"""内部：从 fdm_host 根目录转发运行 arm_motion/examples 下的课程脚本。"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path


def run(example_name: str) -> None:
    root = Path(__file__).resolve().parents[1]
    target = root / "arm_motion" / "examples" / example_name
    if not target.is_file():
        print(f"未找到示例脚本: {target}")
        sys.exit(1)
    sys.argv = [str(target)] + sys.argv[1:]
    runpy.run_path(str(target), run_name="__main__")
