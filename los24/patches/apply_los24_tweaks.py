#!/usr/bin/env python3
"""Idempotent patch script for Xiaomi 17 Ultra (nezha) LineageOS 24 clean GKI 6.12 kernel.

Applies zero-KMI-risk tweaks without modifying any public kernel struct definitions:
1. Sets default_qdisc_ops to cake_qdisc_ops when CONFIG_NET_SCH_CAKE=y
   (checks net/sched/sch_api.c first, then net/sched/sch_generic.c where Linux 6.12 defines it).
2. Exports cake_qdisc_ops symbol visibility in net/sched/sch_cake.c (removes `static` only).
3. Verifies scripts/setlocalversion behavior when CONFIG_LOCALVERSION_AUTO is disabled.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_CAKE_MARKER = "/* NEZHA_LOS24_DEFAULT_CAKE */"
EXPORT_CAKE_MARKER = "/* NEZHA_LOS24_EXPORT_CAKE */"

DEFAULT_QDISC_REPLACEMENT = f"""{DEFAULT_CAKE_MARKER}
#ifdef CONFIG_NET_SCH_CAKE
extern struct Qdisc_ops cake_qdisc_ops;
const struct Qdisc_ops *default_qdisc_ops = &cake_qdisc_ops;
#else
const struct Qdisc_ops *default_qdisc_ops = &pfifo_fast_ops;
#endif"""

DEFAULT_QDISC_PATTERN = re.compile(
    r"^const\s+struct\s+Qdisc_ops\s+\*default_qdisc_ops\s*=\s*&\s*(?:pfifo_fast_ops|fq_codel_ops)\s*;",
    re.MULTILINE,
)

CAKE_OPS_PATTERN = re.compile(
    r"^static\s+(struct\s+Qdisc_ops\s+cake_qdisc_ops(?:\s+__read_mostly)?\s*=)",
    re.MULTILINE,
)


def patch_default_qdisc(kernel_src: Path) -> None:
    candidates = [
        kernel_src / "net/sched/sch_api.c",
        kernel_src / "net/sched/sch_generic.c",
    ]
    existing = [p for p in candidates if p.is_file()]
    if not existing:
        print("ERROR: Neither net/sched/sch_api.c nor net/sched/sch_generic.c found.", file=sys.stderr)
        sys.exit(1)

    for path in existing:
        content = path.read_text(encoding="utf-8")
        if DEFAULT_CAKE_MARKER in content:
            print(f"[SKIP] {path.relative_to(kernel_src)}: default CAKE marker already applied.")
            return

    for path in existing:
        content = path.read_text(encoding="utf-8")
        match = DEFAULT_QDISC_PATTERN.search(content)
        if match:
            new_content = content[: match.start()] + DEFAULT_QDISC_REPLACEMENT + content[match.end() :]
            path.write_text(new_content, encoding="utf-8")
            print(f"[OK] {path.relative_to(kernel_src)}: patched default_qdisc_ops -> cake_qdisc_ops.")
            return

    print(
        "ERROR: Could not locate `const struct Qdisc_ops *default_qdisc_ops = &(pfifo_fast_ops|fq_codel_ops);` "
        "in net/sched/sch_api.c or net/sched/sch_generic.c.",
        file=sys.stderr,
    )
    sys.exit(1)


def patch_cake_visibility(kernel_src: Path) -> None:
    cake_path = kernel_src / "net/sched/sch_cake.c"
    if not cake_path.is_file():
        print("ERROR: net/sched/sch_cake.c not found.", file=sys.stderr)
        sys.exit(1)

    content = cake_path.read_text(encoding="utf-8")
    if EXPORT_CAKE_MARKER in content:
        print("[SKIP] net/sched/sch_cake.c: cake_qdisc_ops export marker already applied.")
        return

    match = CAKE_OPS_PATTERN.search(content)
    if match:
        replacement = f"{EXPORT_CAKE_MARKER}\n{match.group(1)}"
        new_content = content[: match.start()] + replacement + content[match.end() :]
        cake_path.write_text(new_content, encoding="utf-8")
        print("[OK] net/sched/sch_cake.c: removed `static` from cake_qdisc_ops for linker visibility.")
        return

    # Already non-static (e.g., upstream changed it)
    if re.search(r"^struct\s+Qdisc_ops\s+cake_qdisc_ops(?:\s+__read_mostly)?\s*=", content, re.MULTILINE):
        print("[SKIP] net/sched/sch_cake.c: cake_qdisc_ops is already non-static.")
        return

    print("ERROR: Could not locate `cake_qdisc_ops` definition in net/sched/sch_cake.c.", file=sys.stderr)
    sys.exit(1)


def check_setlocalversion(kernel_src: Path) -> None:
    slv_path = kernel_src / "scripts/setlocalversion"
    if not slv_path.is_file():
        print("ERROR: scripts/setlocalversion not found.", file=sys.stderr)
        sys.exit(1)

    content = slv_path.read_text(encoding="utf-8")
    has_dirty = "-dirty" in content
    has_plus = 'echo "+"' in content or "echo '+'" in content
    has_scmversion = ".scmversion" in content
    print(
        f"[CHECK] scripts/setlocalversion: .scmversion={has_scmversion}, "
        f"plus_logic={has_plus}, dirty_logic={has_dirty}. "
        "Workflow should pass LOCALVERSION explicitly and create kernel_src/.scmversion "
        "with CONFIG_LOCALVERSION_AUTO disabled."
    )


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <kernel_src>", file=sys.stderr)
        sys.exit(1)

    kernel_src = Path(sys.argv[1]).resolve()
    if not kernel_src.is_dir():
        print(f"ERROR: kernel_src directory does not exist: {kernel_src}", file=sys.stderr)
        sys.exit(1)

    patch_default_qdisc(kernel_src)
    patch_cake_visibility(kernel_src)
    check_setlocalversion(kernel_src)
    print("[DONE] All LOS 24 clean GKI tweaks verified/applied.")


if __name__ == "__main__":
    main()
