#!/usr/bin/env python3
"""Automated LOS 24 framework.jar & services.jar smali patcher (zero-LSPosed).

Uses baksmali/smali 3.0.9 to disassemble only the DEX files containing target
classes, applies deterministic smali patches for:
  1. Core Patch (signature bypass & downgrade)
  2. Allow Screenshots (WindowState.isSecureLocked -> false)
  3. Google Photos Pixel XL Spoof (scoped strictly to com.google.android.apps.photos)
  4. Freeform Multi-Window Unlock (ActivityRecord & Task)

All classes*.dex written back to output JARs use ZIP_STORED (uncompressed),
and untouched DEX files retain their exact original bytes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Callable

DEX_MAX_METHOD_IDS = 65535
PHOTOS_SPOOF_MIN_FREE_SLOTS = 500
ALLOWED_DEX_MAGICS = (b"dex\n039\x00", b"dex\n040\x00", b"dex\n041\x00")
DEX_SORT_RE = re.compile(r"^classes(\d*)\.dex$")

PHOTOS_SPOOF_SMALI = """\
.class public Llos24/patch/PhotosSpoof;
.super Ljava/lang/Object;

.field private static volatile sIsPhotos:Z

.method static constructor <clinit>()V
    .locals 1

    const/4 v0, 0x0

    sput-boolean v0, Llos24/patch/PhotosSpoof;->sIsPhotos:Z

    return-void
.end method

.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Ljava/lang/Object;-><init>()V

    return-void
.end method

.method private static setBuildField(Ljava/lang/String;Ljava/lang/String;)V
    .locals 2

    const-class v0, Landroid/os/Build;

    invoke-virtual {v0, p0}, Ljava/lang/Class;->getDeclaredField(Ljava/lang/String;)Ljava/lang/reflect/Field;

    move-result-object v0

    const/4 v1, 0x1

    invoke-virtual {v0, v1}, Ljava/lang/reflect/Field;->setAccessible(Z)V

    const/4 v1, 0x0

    invoke-virtual {v0, v1, p1}, Ljava/lang/reflect/Field;->set(Ljava/lang/Object;Ljava/lang/Object;)V

    return-void
.end method

.method public static onNewApplication(Landroid/app/Application;)V
    .locals 2

    if-nez p0, :cond_0

    return-void

    :cond_0
    :try_start_0
    invoke-virtual {p0}, Landroid/app/Application;->getPackageName()Ljava/lang/String;

    move-result-object v0

    const-string v1, "com.google.android.apps.photos"

    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-nez v0, :cond_1

    return-void

    :cond_1
    const/4 v0, 0x1

    sput-boolean v0, Llos24/patch/PhotosSpoof;->sIsPhotos:Z

    const-string v0, "BRAND"

    const-string v1, "google"

    invoke-static {v0, v1}, Llos24/patch/PhotosSpoof;->setBuildField(Ljava/lang/String;Ljava/lang/String;)V

    const-string v0, "MANUFACTURER"

    const-string v1, "Google"

    invoke-static {v0, v1}, Llos24/patch/PhotosSpoof;->setBuildField(Ljava/lang/String;Ljava/lang/String;)V

    const-string v0, "DEVICE"

    const-string v1, "marlin"

    invoke-static {v0, v1}, Llos24/patch/PhotosSpoof;->setBuildField(Ljava/lang/String;Ljava/lang/String;)V

    const-string v0, "PRODUCT"

    const-string v1, "marlin"

    invoke-static {v0, v1}, Llos24/patch/PhotosSpoof;->setBuildField(Ljava/lang/String;Ljava/lang/String;)V

    const-string v0, "MODEL"

    const-string v1, "Pixel XL"

    invoke-static {v0, v1}, Llos24/patch/PhotosSpoof;->setBuildField(Ljava/lang/String;Ljava/lang/String;)V

    const-string v0, "FINGERPRINT"

    const-string v1, "google/marlin/marlin:10/QP1A.191005.007.A3/5972272:user/release-keys"

    invoke-static {v0, v1}, Llos24/patch/PhotosSpoof;->setBuildField(Ljava/lang/String;Ljava/lang/String;)V
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0

    :catch_0
    return-void
.end method

.method public static overrideHasSystemFeature(Ljava/lang/String;Z)Z
    .locals 2

    sget-boolean v0, Llos24/patch/PhotosSpoof;->sIsPhotos:Z

    if-eqz v0, :cond_ret_orig

    if-nez p0, :cond_check

    goto :cond_ret_orig

    :cond_check
    const-string v0, "com.google.android.apps.photos.NEXUS_PRELOAD"

    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-nez v0, :cond_ret_true

    const-string v0, "com.google.android.apps.photos.nexus_preload"

    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-eqz v0, :cond_check_false

    :cond_ret_true
    const/4 v0, 0x1

    return v0

    :cond_check_false
    const-string v0, "PIXEL_20"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_EXPERIENCE"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2017"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2018"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2019"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2020"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2021"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2022"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2023"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2024"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-nez v0, :cond_ret_false

    const-string v0, "PIXEL_2025"

    invoke-virtual {p0, v0}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v0

    if-eqz v0, :cond_ret_orig

    :cond_ret_false
    const/4 v0, 0x0

    return v0

    :cond_ret_orig
    return p1
.end method
"""


def dex_sort_key(name: str) -> int:
    m = DEX_SORT_RE.match(name)
    if not m:
        return 999999
    return 1 if m.group(1) == "" else int(m.group(1))


def read_dex_method_ids_size(dex_bytes: bytes) -> int:
    if len(dex_bytes) < 92:
        raise ValueError(f"DEX data too short: {len(dex_bytes)} bytes")
    return struct.unpack_from("<I", dex_bytes, 88)[0]


def find_method_block(smali_text: str, method_sig: str) -> tuple[int, int, str] | None:
    """Return (start_idx, end_idx, header_line) for the matching .method block."""
    pattern = re.compile(
        rf"^(?P<header>\.method[^\n]*\s{re.escape(method_sig)})[ \t]*\r?$",
        re.MULTILINE,
    )
    match = pattern.search(smali_text)
    if not match:
        return None
    start_idx = match.start()
    end_match = re.search(r"^\.end method[ \t]*\r?$", smali_text[match.end() :], re.MULTILINE)
    if not end_match:
        raise RuntimeError(f"Unclosed .method block for {method_sig}")
    end_idx = match.end() + end_match.end()
    return start_idx, end_idx, match.group("header")


def replace_method_body(
    smali_text: str,
    method_sig_regex: str,
    new_body_lines: list[str],
) -> tuple[str, int]:
    """Replace the body of matching .method ... <sig> blocks while preserving headers."""
    pattern = re.compile(
        rf"^(?P<header>\.method[^\n]*\s{method_sig_regex})[ \t]*\r?\n(?P<body>.*?)^(?P<footer>\.end method[ \t]*\r?$)",
        re.MULTILINE | re.DOTALL,
    )
    body_text = "\n".join(new_body_lines) + "\n"
    hits = 0

    def _repl(m: re.Match[str]) -> str:
        nonlocal hits
        hits += 1
        header = m.group("header")
        footer = m.group("footer").rstrip("\r")
        return f"{header}\n{body_text}{footer}"

    new_text = pattern.sub(_repl, smali_text)
    return new_text, hits


def _return_void_body() -> list[str]:
    return [
        "    .locals 0",
        "",
        "    return-void",
    ]


def _return_const_body(val_hex: str) -> list[str]:
    return [
        "    .locals 1",
        "",
        f"    const/4 v0, {val_hex}",
        "",
        "    return v0",
    ]


def _check_4bit_reg(reg: str, context: str) -> None:
    """Validate that a smali register index fits in 4-bit invoke-static encoding (<16)."""
    if reg.startswith("v"):
        num = int(reg[1:])
        if num >= 16:
            raise RuntimeError(
                f"Register {reg} (>=16) in {context} cannot be used with 4-bit invoke-static"
            )
    elif reg.startswith("p"):
        num = int(reg[1:])
        if num >= 16:
            raise RuntimeError(
                f"Parameter register {reg} (>=16) in {context} cannot be used with 4-bit invoke-static"
            )
    else:
        raise RuntimeError(f"Unrecognized register '{reg}' in {context}")


def _hook_new_application_body(smali_text: str, method_sig: str) -> tuple[str, int]:
    found = find_method_block(smali_text, method_sig)
    if not found:
        return smali_text, 0
    start, end, header = found
    block = smali_text[start:end]
    insert_count = 0

    ret_pattern = re.compile(r"^([ \t]*)return-object\s+(v\d+|p\d+)[ \t]*\r?$", re.MULTILINE)

    def _repl(m: re.Match[str]) -> str:
        nonlocal insert_count
        indent, reg = m.group(1), m.group(2)
        _check_4bit_reg(reg, f"Instrumentation.{method_sig}")
        insert_count += 1
        return (
            f"{indent}invoke-static {{{reg}}}, "
            f"Llos24/patch/PhotosSpoof;->onNewApplication(Landroid/app/Application;)V\n\n"
            f"{indent}return-object {reg}"
        )

    new_block = ret_pattern.sub(_repl, block)
    if insert_count == 0:
        raise RuntimeError(f"No return-object found in Instrumentation.{method_sig}")
    return smali_text[:start] + new_block + smali_text[end:], 1


def _hook_has_system_feature_body(smali_text: str, method_sig: str) -> tuple[str, int]:
    found = find_method_block(smali_text, method_sig)
    if not found:
        return smali_text, 0
    start, end, _header = found
    block = smali_text[start:end]
    insert_count = 0

    # Ensure .locals is large enough to inspect p1 safely if needed (static/instance check).
    locals_match = re.search(r"^[ \t]*\.locals\s+(\d+)[ \t]*\r?$", block, re.MULTILINE)
    regs_match = re.search(r"^[ \t]*\.registers\s+(\d+)[ \t]*\r?$", block, re.MULTILINE)
    if locals_match:
        locals_cnt = int(locals_match.group(1))
        # Instance method has p0=this, p1=String featureName; verify total reg slot of p1 < 16
        if locals_cnt + 1 >= 16:
            raise RuntimeError(
                f"p1 maps to register >=16 (.locals {locals_cnt}) in "
                f"ApplicationPackageManager.{method_sig}; cannot use 4-bit invoke-static"
            )
    elif regs_match:
        total_regs = int(regs_match.group(1))
        # Determine parameter word count roughly from signature
        param_count = 2 if method_sig.endswith("(Ljava/lang/String;)Z") else 3
        p1_idx = total_regs - param_count + 1
        if p1_idx >= 16:
            raise RuntimeError(
                f"p1 maps to v{p1_idx} (>=16) in "
                f"ApplicationPackageManager.{method_sig}; cannot use 4-bit invoke-static"
            )

    ret_pattern = re.compile(r"^([ \t]*)return\s+(v\d+|p\d+)[ \t]*\r?$", re.MULTILINE)

    def _repl(m: re.Match[str]) -> str:
        nonlocal insert_count
        indent, reg = m.group(1), m.group(2)
        _check_4bit_reg(reg, f"ApplicationPackageManager.{method_sig}")
        insert_count += 1
        return (
            f"{indent}invoke-static {{p1, {reg}}}, "
            f"Llos24/patch/PhotosSpoof;->overrideHasSystemFeature(Ljava/lang/String;Z)Z\n\n"
            f"{indent}move-result {reg}\n\n"
            f"{indent}return {reg}"
        )

    new_block = ret_pattern.sub(_repl, block)
    if insert_count == 0:
        raise RuntimeError(f"No return found in ApplicationPackageManager.{method_sig}")
    return smali_text[:start] + new_block + smali_text[end:], 1


PatchFn = Callable[[str], tuple[str, int]]


def make_replace_patch(method_sig: str, body_lines: list[str]) -> PatchFn:
    sig_re = re.escape(method_sig)

    def _apply(text: str) -> tuple[str, int]:
        return replace_method_body(text, sig_re, body_lines)

    return _apply


def build_patch_specs() -> dict[str, dict[str, list[tuple[str, PatchFn]]]]:
    """Return target specs: jar_key -> smali_rel_path -> [(label, patch_fn), ...]."""
    return {
        "framework": {
            "android/content/pm/SigningDetails.smali": [
                (
                    "checkCapability(Landroid/content/pm/SigningDetails;I)Z",
                    make_replace_patch(
                        "checkCapability(Landroid/content/pm/SigningDetails;I)Z",
                        _return_const_body("0x1"),
                    ),
                ),
                (
                    "hasAncestorOrSelf(Landroid/content/pm/SigningDetails;)Z",
                    make_replace_patch(
                        "hasAncestorOrSelf(Landroid/content/pm/SigningDetails;)Z",
                        _return_const_body("0x1"),
                    ),
                ),
                (
                    "signaturesMatchExactly(Landroid/content/pm/SigningDetails;)Z",
                    make_replace_patch(
                        "signaturesMatchExactly(Landroid/content/pm/SigningDetails;)Z",
                        _return_const_body("0x1"),
                    ),
                ),
            ],
            "android/util/apk/ApkSignatureVerifier.smali": [
                (
                    "getMinimumSignatureSchemeVersionForTargetSdk(I)I",
                    make_replace_patch(
                        "getMinimumSignatureSchemeVersionForTargetSdk(I)I",
                        _return_const_body("0x1"),
                    ),
                ),
            ],
            "android/app/Instrumentation.smali": [
                (
                    "newApplication(Ljava/lang/Class;Landroid/content/Context;)Landroid/app/Application;",
                    lambda t: _hook_new_application_body(
                        t,
                        "newApplication(Ljava/lang/Class;Landroid/content/Context;)Landroid/app/Application;",
                    ),
                ),
                (
                    "newApplication(Ljava/lang/ClassLoader;Ljava/lang/String;Landroid/content/Context;)Landroid/app/Application;",
                    lambda t: _hook_new_application_body(
                        t,
                        "newApplication(Ljava/lang/ClassLoader;Ljava/lang/String;Landroid/content/Context;)Landroid/app/Application;",
                    ),
                ),
            ],
            "android/app/ApplicationPackageManager.smali": [
                (
                    "hasSystemFeature(Ljava/lang/String;)Z",
                    lambda t: _hook_has_system_feature_body(
                        t,
                        "hasSystemFeature(Ljava/lang/String;)Z",
                    ),
                ),
                (
                    "hasSystemFeature(Ljava/lang/String;I)Z",
                    lambda t: _hook_has_system_feature_body(
                        t,
                        "hasSystemFeature(Ljava/lang/String;I)Z",
                    ),
                ),
            ],
        },
        "services": {
            "com/android/server/pm/PackageManagerServiceUtils.smali": [
                (
                    "checkDowngrade(JI[Ljava/lang/String;[ILandroid/content/pm/PackageInfoLite;)V",
                    make_replace_patch(
                        "checkDowngrade(JI[Ljava/lang/String;[ILandroid/content/pm/PackageInfoLite;)V",
                        _return_void_body(),
                    ),
                ),
                (
                    "checkDowngrade(Lcom/android/server/pm/PackageSetting;Landroid/content/pm/PackageInfoLite;)V",
                    make_replace_patch(
                        "checkDowngrade(Lcom/android/server/pm/PackageSetting;Landroid/content/pm/PackageInfoLite;)V",
                        _return_void_body(),
                    ),
                ),
                (
                    "checkDowngrade(Lcom/android/server/pm/pkg/AndroidPackage;Landroid/content/pm/PackageInfoLite;)V",
                    make_replace_patch(
                        "checkDowngrade(Lcom/android/server/pm/pkg/AndroidPackage;Landroid/content/pm/PackageInfoLite;)V",
                        _return_void_body(),
                    ),
                ),
                (
                    "isDowngradePermitted(IZ)Z",
                    make_replace_patch(
                        "isDowngradePermitted(IZ)Z",
                        _return_const_body("0x1"),
                    ),
                ),
                (
                    "compareSignatures(Landroid/content/pm/SigningDetails;Landroid/content/pm/SigningDetails;)I",
                    make_replace_patch(
                        "compareSignatures(Landroid/content/pm/SigningDetails;Landroid/content/pm/SigningDetails;)I",
                        _return_const_body("0x0"),
                    ),
                ),
                (
                    "compareSignatureArrays([Landroid/content/pm/Signature;[Landroid/content/pm/Signature;)I",
                    make_replace_patch(
                        "compareSignatureArrays([Landroid/content/pm/Signature;[Landroid/content/pm/Signature;)I",
                        _return_const_body("0x0"),
                    ),
                ),
                (
                    "verifySignatures(Lcom/android/server/pm/PackageSetting;Lcom/android/server/pm/SharedUserSetting;Lcom/android/server/pm/PackageSetting;Landroid/content/pm/SigningDetails;ZZZ)Z",
                    make_replace_patch(
                        "verifySignatures(Lcom/android/server/pm/PackageSetting;Lcom/android/server/pm/SharedUserSetting;Lcom/android/server/pm/PackageSetting;Landroid/content/pm/SigningDetails;ZZZ)Z",
                        _return_const_body("0x0"),
                    ),
                ),
                (
                    "matchSignaturesCompat(Ljava/lang/String;Lcom/android/server/pm/PackageSignatures;Landroid/content/pm/SigningDetails;)Z",
                    make_replace_patch(
                        "matchSignaturesCompat(Ljava/lang/String;Lcom/android/server/pm/PackageSignatures;Landroid/content/pm/SigningDetails;)Z",
                        _return_const_body("0x1"),
                    ),
                ),
            ],
            "com/android/server/wm/WindowState.smali": [
                (
                    "isSecureLocked()Z",
                    make_replace_patch(
                        "isSecureLocked()Z",
                        _return_const_body("0x0"),
                    ),
                ),
            ],
            "com/android/server/wm/ActivityRecord.smali": [
                (
                    "isResizeable()Z",
                    make_replace_patch("isResizeable()Z", _return_const_body("0x1")),
                ),
                (
                    "supportsFreeform()Z",
                    make_replace_patch("supportsFreeform()Z", _return_const_body("0x1")),
                ),
                (
                    "supportsMultiWindow()Z",
                    make_replace_patch("supportsMultiWindow()Z", _return_const_body("0x1")),
                ),
            ],
            "com/android/server/wm/Task.smali": [
                (
                    "isResizeable()Z",
                    make_replace_patch("isResizeable()Z", _return_const_body("0x1")),
                ),
                (
                    "isResizeable(Z)Z",
                    make_replace_patch("isResizeable(Z)Z", _return_const_body("0x1")),
                ),
                (
                    "supportsFreeformInDisplayArea(Lcom/android/server/wm/TaskDisplayArea;)Z",
                    make_replace_patch(
                        "supportsFreeformInDisplayArea(Lcom/android/server/wm/TaskDisplayArea;)Z",
                        _return_const_body("0x1"),
                    ),
                ),
            ],
        },
    }


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"ERROR command failed ({proc.returncode}): {' '.join(cmd)}", file=sys.stderr)
        if proc.stdout:
            print(proc.stdout, file=sys.stderr)
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        sys.exit(1)


def smali_rel_to_descriptor(rel_path: str) -> bytes:
    if not rel_path.endswith(".smali"):
        raise ValueError(f"Expected .smali path: {rel_path}")
    return f"L{rel_path[:-6]};".encode("utf-8")


def process_jar(
    jar_key: str,
    input_jar: Path,
    output_jar: Path,
    baksmali: Path,
    smali: Path,
    api: int,
    class_specs: dict[str, list[tuple[str, PatchFn]]],
    inject_photos_spoof: bool,
    work_root: Path,
) -> dict:
    print(f"\n=== Processing {jar_key}: {input_jar} ===")
    jar_work = work_root / jar_key
    jar_work.mkdir(parents=True, exist_ok=True)

    dex_entries: dict[str, bytes] = {}
    orig_dex_stats: dict[str, dict] = {}
    other_entries: list[tuple[zipfile.ZipInfo, bytes]] = []

    with zipfile.ZipFile(input_jar, "r") as zf:
        for info in zf.infolist():
            data = zf.read(info.filename)
            if DEX_SORT_RE.match(info.filename):
                dex_entries[info.filename] = data
                orig_dex_stats[info.filename] = {
                    "size_before": len(data),
                    "method_ids_before": read_dex_method_ids_size(data),
                }
            else:
                other_entries.append((info, data))

    dex_names = sorted(dex_entries.keys(), key=dex_sort_key)
    print(f"Found {len(dex_names)} DEX files in {input_jar.name}:")
    for name in dex_names:
        st = orig_dex_stats[name]
        free = DEX_MAX_METHOD_IDS - st["method_ids_before"]
        print(
            f"  {name}: size={st['size_before']} bytes, "
            f"method_ids={st['method_ids_before']}/{DEX_MAX_METHOD_IDS} (free={free})"
        )

    # Decide which DEX receives Llos24/patch/PhotosSpoof;
    photos_target_dex: str | None = None
    if inject_photos_spoof:
        candidates = [
            (orig_dex_stats[name]["method_ids_before"], name)
            for name in dex_names
            if (DEX_MAX_METHOD_IDS - orig_dex_stats[name]["method_ids_before"])
            >= PHOTOS_SPOOF_MIN_FREE_SLOTS
        ]
        if not candidates:
            print(
                f"ERROR: No DEX in {input_jar.name} has >= {PHOTOS_SPOOF_MIN_FREE_SLOTS} free method slots",
                file=sys.stderr,
            )
            sys.exit(1)
        candidates.sort(key=lambda x: (x[0], dex_sort_key(x[1])))
        photos_target_dex = candidates[0][1]
        print(
            f"Selected {photos_target_dex} for Llos24/patch/PhotosSpoof; "
            f"(method_ids={candidates[0][0]}, free={DEX_MAX_METHOD_IDS - candidates[0][0]})"
        )

    # Identify candidate DEX files containing target class descriptors.
    target_descriptors = {
        rel_path: smali_rel_to_descriptor(rel_path) for rel_path in class_specs.keys()
    }
    dex_to_disasm: set[str] = set()
    if photos_target_dex:
        dex_to_disasm.add(photos_target_dex)
    for dex_name in dex_names:
        data = dex_entries[dex_name]
        for rel_path, desc in target_descriptors.items():
            if desc in data:
                dex_to_disasm.add(dex_name)
                break

    # Track hit counts for every target method.
    method_hits: dict[str, dict[str, int]] = {
        rel_path: {label: 0 for label, _ in funcs}
        for rel_path, funcs in class_specs.items()
    }
    method_dex_map: dict[str, dict[str, str]] = {
        rel_path: {} for rel_path in class_specs.keys()
    }

    patched_dex_bytes: dict[str, bytes] = dict(dex_entries)
    photos_spoof_written = False

    for dex_name in sorted(dex_to_disasm, key=dex_sort_key):
        dex_in_path = jar_work / dex_name
        dex_in_path.write_bytes(dex_entries[dex_name])
        smali_dir = jar_work / f"smali_{dex_name[:-4]}"
        print(f"Disassembling {dex_name} with baksmali (api={api})...")
        run_cmd(
            [
                "java",
                "-jar",
                str(baksmali),
                "d",
                "-a",
                str(api),
                "-o",
                str(smali_dir),
                str(dex_in_path),
            ]
        )

        modified = False
        for rel_path, funcs in class_specs.items():
            target_file = smali_dir / rel_path
            if not target_file.exists():
                continue
            text = target_file.read_text(encoding="utf-8")
            file_changed = False
            for label, patch_fn in funcs:
                new_text, hits = patch_fn(text)
                if hits > 0:
                    method_hits[rel_path][label] += hits
                    method_dex_map[rel_path][label] = dex_name
                    text = new_text
                    file_changed = True
                    print(f"  [PATCHED] {dex_name} :: {rel_path} -> {label} (hits={hits})")
            if file_changed:
                target_file.write_text(text, encoding="utf-8")
                modified = True

        if inject_photos_spoof and dex_name == photos_target_dex:
            spoof_file = smali_dir / "los24" / "patch" / "PhotosSpoof.smali"
            spoof_file.parent.mkdir(parents=True, exist_ok=True)
            spoof_file.write_text(PHOTOS_SPOOF_SMALI, encoding="utf-8")
            photos_spoof_written = True
            modified = True
            print(f"  [ADDED]   {dex_name} :: los24/patch/PhotosSpoof.smali")

        if modified:
            dex_out_path = jar_work / f"out_{dex_name}"
            print(f"Reassembling {dex_name} with smali (api={api})...")
            run_cmd(
                [
                    "java",
                    "-jar",
                    str(smali),
                    "a",
                    "-a",
                    str(api),
                    "-o",
                    str(dex_out_path),
                    str(smali_dir),
                ]
            )
            patched_dex_bytes[dex_name] = dex_out_path.read_bytes()
        else:
            print(f"  [SKIP]    {dex_name} had no target class definitions; keeping original bytes")

    # Enforce strict zero-miss check.
    missing_methods: list[str] = []
    for rel_path, labels in method_hits.items():
        for label, hits in labels.items():
            if hits == 0:
                missing_methods.append(f"{jar_key} :: {rel_path} -> {label}")
    if missing_methods:
        print("ERROR: The following target methods were NOT matched (hit count = 0):", file=sys.stderr)
        for m in missing_methods:
            print(f"  - {m}", file=sys.stderr)
        sys.exit(1)

    if inject_photos_spoof and not photos_spoof_written:
        print("ERROR: Llos24/patch/PhotosSpoof; was not written!", file=sys.stderr)
        sys.exit(1)

    # Write output JAR: all classes*.dex MUST be ZIP_STORED (compress_type=0).
    output_jar.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_jar, "w") as out_zf:
        written_dex = set()
        with zipfile.ZipFile(input_jar, "r") as in_zf:
            for info in in_zf.infolist():
                new_info = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                new_info.external_attr = info.external_attr
                if DEX_SORT_RE.match(info.filename):
                    new_info.compress_type = zipfile.ZIP_STORED
                    out_zf.writestr(new_info, patched_dex_bytes[info.filename])
                    written_dex.add(info.filename)
                else:
                    new_info.compress_type = info.compress_type
                    out_zf.writestr(new_info, in_zf.read(info.filename))
        for dex_name in dex_names:
            if dex_name not in written_dex:
                new_info = zipfile.ZipInfo(dex_name)
                new_info.compress_type = zipfile.ZIP_STORED
                out_zf.writestr(new_info, patched_dex_bytes[dex_name])

    # Automated post-packaging verification.
    print(f"Verifying output {output_jar}...")
    dex_report: dict[str, dict] = {}
    with zipfile.ZipFile(output_jar, "r") as zf:
        bad_entry = zf.testzip()
        if bad_entry is not None:
            print(f"ERROR: ZIP integrity check failed on {output_jar}: {bad_entry}", file=sys.stderr)
            sys.exit(1)
        for info in zf.infolist():
            if not DEX_SORT_RE.match(info.filename):
                continue
            if info.compress_type != zipfile.ZIP_STORED:
                print(
                    f"ERROR: {output_jar}:{info.filename} is compressed (compress_type={info.compress_type}), expected 0",
                    file=sys.stderr,
                )
                sys.exit(1)
            data = zf.read(info.filename)
            magic = data[:8]
            if magic not in ALLOWED_DEX_MAGICS:
                print(
                    f"ERROR: {output_jar}:{info.filename} magic={magic!r}, allowed={ALLOWED_DEX_MAGICS!r}",
                    file=sys.stderr,
                )
                sys.exit(1)
            method_ids_after = read_dex_method_ids_size(data)
            if method_ids_after > DEX_MAX_METHOD_IDS:
                print(
                    f"ERROR: {output_jar}:{info.filename} method_ids_size={method_ids_after} > {DEX_MAX_METHOD_IDS}",
                    file=sys.stderr,
                )
                sys.exit(1)
            before = orig_dex_stats[info.filename]
            magic_ver = magic[4:7].decode("latin1")
            dex_report[info.filename] = {
                "size_before": before["size_before"],
                "size_after": len(data),
                "method_ids_before": before["method_ids_before"],
                "method_ids_after": method_ids_after,
                "compress_type": info.compress_type,
                "magic": magic.decode("latin1"),
            }
            print(
                f"  [OK] {info.filename}: size {before['size_before']} -> {len(data)}, "
                f"method_ids {before['method_ids_before']} -> {method_ids_after}, stored=True, magic={magic_ver}"
            )

    methods_report = []
    for rel_path, labels in method_hits.items():
        for label, hits in labels.items():
            methods_report.append(
                {
                    "class": rel_path,
                    "method": label,
                    "dex": method_dex_map[rel_path].get(label),
                    "hits": hits,
                }
            )

    return {
        "input_jar": str(input_jar),
        "output_jar": str(output_jar),
        "dex_stats": dex_report,
        "photos_spoof": {
            "injected": photos_spoof_written,
            "dex": photos_target_dex,
        }
        if inject_photos_spoof
        else None,
        "patched_methods": methods_report,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Patch LOS 24 framework.jar & services.jar")
    parser.add_argument("--framework", required=True, type=Path, help="Input framework.jar path")
    parser.add_argument("--services", required=True, type=Path, help="Input services.jar path")
    parser.add_argument("--baksmali", required=True, type=Path, help="baksmali-3.0.9-fat-release.jar path")
    parser.add_argument("--smali", required=True, type=Path, help="smali-3.0.9-fat-release.jar path")
    parser.add_argument("--out-dir", required=True, type=Path, help="Output directory")
    parser.add_argument("--api", type=int, default=35, help="Android API level (default: 35 / DEX 039)")
    args = parser.parse_args()

    for label, path in [
        ("framework", args.framework),
        ("services", args.services),
        ("baksmali", args.baksmali),
        ("smali", args.smali),
    ]:
        if not path.is_file():
            print(f"ERROR: Missing --{label} file: {path}", file=sys.stderr)
            sys.exit(1)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    specs = build_patch_specs()

    with tempfile.TemporaryDirectory(prefix="los24_patch_") as tmp:
        work_root = Path(tmp)
        fw_report = process_jar(
            jar_key="framework",
            input_jar=args.framework,
            output_jar=args.out_dir / "framework.jar",
            baksmali=args.baksmali,
            smali=args.smali,
            api=args.api,
            class_specs=specs["framework"],
            inject_photos_spoof=True,
            work_root=work_root,
        )
        svc_report = process_jar(
            jar_key="services",
            input_jar=args.services,
            output_jar=args.out_dir / "services.jar",
            baksmali=args.baksmali,
            smali=args.smali,
            api=args.api,
            class_specs=specs["services"],
            inject_photos_spoof=False,
            work_root=work_root,
        )

    total_methods = len(fw_report["patched_methods"]) + len(svc_report["patched_methods"])
    report = {
        "api": args.api,
        "total_methods_patched": total_methods,
        "framework": fw_report,
        "services": svc_report,
    }
    report_path = args.out_dir / "patch_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nALL PATCHES SUCCEEDED ({total_methods} methods + PhotosSpoof). Report: {report_path}")


if __name__ == "__main__":
    main()
