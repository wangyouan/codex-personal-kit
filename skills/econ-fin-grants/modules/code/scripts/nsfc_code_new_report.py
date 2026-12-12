#!/usr/bin/env python3
"""
Create a new NSFC code recommendation report skeleton with the required filename:
  NSFC-CODE-vYYYYMMDDHHmm.md

This is a deterministic helper to reduce human/LLM mistakes on timestamp formatting
and document structure. It does NOT read or modify any proposal files.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence


TEMPLATE = """# NSFC 申请代码推荐

- 生成时间：{generated_at}
- 输入来源：{input_hint}
- 粗排使用的候选库、参考年度和覆盖范围待填写。
- 申请年度、项目类别、官方代码表网址或页码与核查状态待填写。

## 标书内容要点（只读提炼）

- 研究对象：
- 核心科学问题：
- 主要方法/技术路线：
- 关键应用场景/系统：
- 关键词（10-20 个）：

## 5 组代码推荐（主/次）

### 推荐 1
- 申请代码1（主）：
- 申请代码2（次）：
- 两个代码的层级、学科名称与年度核验状态待填写。
- 说明原文依据、适用范围及与相近代码的区别。

### 推荐 2
- 申请代码1（主）：
- 申请代码2（次）：
- 两个代码的层级、学科名称与年度核验状态待填写。
- 说明原文依据、适用范围及与相近代码的区别。

### 推荐 3
- 申请代码1（主）：
- 申请代码2（次）：
- 两个代码的层级、学科名称与年度核验状态待填写。
- 说明原文依据、适用范围及与相近代码的区别。

### 推荐 4
- 申请代码1（主）：
- 申请代码2（次）：
- 两个代码的层级、学科名称与年度核验状态待填写。
- 说明原文依据、适用范围及与相近代码的区别。

### 推荐 5
- 申请代码1（主）：
- 申请代码2（次）：
- 两个代码的层级、学科名称与年度核验状态待填写。
- 说明原文依据、适用范围及与相近代码的区别。
"""


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", default=".", help="Directory to write the report (default: .)")
    ap.add_argument(
        "--ts",
        default="",
        help="Explicit timestamp in YYYYMMDDHHmm (optional; default is now)",
    )
    ap.add_argument("--input-hint", default="（待填写：标书路径/文件列表）", help="Text to fill into 输入来源")
    args = ap.parse_args(list(argv) if argv is not None else None)

    ts = args.ts.strip()
    if not ts:
        ts = datetime.now().strftime("%Y%m%d%H%M")
    if len(ts) != 12 or not ts.isdigit():
        raise SystemExit("FAIL: --ts must be YYYYMMDDHHmm (12 digits)")

    out_dir = Path(args.output_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"NSFC-CODE-v{ts}.md"

    if out_path.exists():
        raise SystemExit(f"FAIL: choose a new timestamp or directory: {out_path}")

    generated_at = datetime.strptime(ts, "%Y%m%d%H%M").strftime("%Y-%m-%d %H:%M")
    with out_path.open("x", encoding="utf-8") as stream:
        stream.write(TEMPLATE.format(generated_at=generated_at, input_hint=args.input_hint))
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
