#!/usr/bin/env python3
"""Idempotent patch script for Xiaomi 17 Ultra (nezha) LineageOS 24 clean GKI 6.12 kernel.

Applies a safe, zero-KMI-risk tweak without modifying any public kernel struct definitions,
static default_qdisc_ops initialization, or net/sched/sch_cake.c:
1. Appends a late_initcall in net/sched/sch_api.c that switches the default qdisc to "cake"
   via qdisc_set_default("cake") after core networking initialization completes.
2. Verifies scripts/setlocalversion exists and reminds the workflow to suppress +/-dirty.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

LATE_CAKE_MARKER = "/* NEZHA_LOS24_LATE_DEFAULT_CAKE */"

LATE_CAKE_SNIPPET = f"""
{LATE_CAKE_MARKER}
#ifdef CONFIG_NET_SCH_CAKE
static int __init nezha_set_default_qdisc_cake(void)
{{
    int err = qdisc_set_default("cake");
    if (err)
        pr_warn("nezha: failed to set default qdisc to cake (%d)\\n", err);
    else
        pr_info("nezha: default qdisc set to cake\\n");
    return 0;
}}
late_initcall(nezha_set_default_qdisc_cake);
#endif
"""

QDISC_SET_DEFAULT_DEF_RE = re.compile(r"\bint\s+qdisc_set_default\s*\(")
PKTSCHED_INITCALL_RE = re.compile(r"^subsys_initcall\s*\(\s*pktsched_init\s*\)\s*;", re.MULTILINE)


def patch_sch_api_late_cake(kernel_src: Path) -> None:
    sch_api_path = kernel_src / "net/sched/sch_api.c"
    if not sch_api_path.is_file():
        print("ERROR: net/sched/sch_api.c not found.", file=sys.stderr)
        sys.exit(1)

    content = sch_api_path.read_text(encoding="utf-8")
    if LATE_CAKE_MARKER in content:
        print("[SKIP] net/sched/sch_api.c: late_initcall CAKE marker already applied.")
        return

    if not QDISC_SET_DEFAULT_DEF_RE.search(content):
        print(
            "ERROR: Function definition `qdisc_set_default` not found in net/sched/sch_api.c.",
            file=sys.stderr,
        )
        sys.exit(1)

    match = PKTSCHED_INITCALL_RE.search(content)
    if match:
        insert_pos = match.end()
        new_content = content[:insert_pos] + "\n" + LATE_CAKE_SNIPPET + content[insert_pos:]
    else:
        print(
            "WARN: `subsys_initcall(pktsched_init);` not found; appending late_initcall at end of file."
        )
        new_content = content.rstrip() + "\n" + LATE_CAKE_SNIPPET

    sch_api_path.write_text(new_content, encoding="utf-8")
    print("[OK] net/sched/sch_api.c: added late_initcall nezha_set_default_qdisc_cake().")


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

    patch_sch_api_late_cake(kernel_src)
    check_setlocalversion(kernel_src)
    print("[DONE] All LOS 24 clean GKI tweaks verified/applied.")


if __name__ == "__main__":
    main()
