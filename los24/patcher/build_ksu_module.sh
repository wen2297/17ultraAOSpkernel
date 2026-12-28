#!/usr/bin/env bash
set -euo pipefail

FRAMEWORK=""
SERVICES=""
VERSION="v1.0"
OUTPUT=""

usage() {
  echo "Usage: $0 --framework <path> --services <path> --version <str> --output <zip_path>" >&2
  exit 1
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --framework)
      FRAMEWORK="${2:-}"
      shift 2
      ;;
    --services)
      SERVICES="${2:-}"
      shift 2
      ;;
    --version)
      VERSION="${2:-}"
      shift 2
      ;;
    --output)
      OUTPUT="${2:-}"
      shift 2
      ;;
    -h|--help)
      usage
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage
      ;;
  esac
done

if [[ -z "$FRAMEWORK" || -z "$SERVICES" || -z "$OUTPUT" ]]; then
  usage
fi

if [[ ! -f "$FRAMEWORK" ]]; then
  echo "ERROR: framework.jar not found: $FRAMEWORK" >&2
  exit 1
fi

if [[ ! -f "$SERVICES" ]]; then
  echo "ERROR: services.jar not found: $SERVICES" >&2
  exit 1
fi

VERSION_CODE="$(date +%Y%m%d)"
WORK_DIR="$(mktemp -d -t los24_ksu_mod_XXXXXX)"
trap 'rm -rf "$WORK_DIR"' EXIT

MOD_DIR="$WORK_DIR/module"
mkdir -p \
  "$MOD_DIR/system/framework" \
  "$MOD_DIR/META-INF/com/google/android"

cp "$FRAMEWORK" "$MOD_DIR/system/framework/framework.jar"
cp "$SERVICES" "$MOD_DIR/system/framework/services.jar"

cat > "$MOD_DIR/module.prop" <<EOF
id=los24_nezha_framework_patch
name=LOS 24 Framework & Services Patch (nezha)
version=${VERSION}
versionCode=${VERSION_CODE}
author=wen2297
description=Zero-LSPosed LOS 24 patch: Core Patch, Allow Screenshots, Google Photos Pixel XL Spoof, Freeform Multi-Window Unlock, Taiwan 4G/Gaming Network Tuning.
EOF

cat > "$MOD_DIR/META-INF/com/google/android/update-binary" <<'EOF'
#!/sbin/sh

#################
# Initialization
#################

umask 022

# echo before loading util_functions
ui_print() { echo "$1"; }

require_new_magisk() {
  ui_print "*******************************"
  ui_print " Please install Magisk v20.4+! "
  ui_print "*******************************"
  exit 1
}

#########################
# Load util_functions.sh
#########################

OUTFD=$2
ZIPFILE=$3

mount /data 2>/dev/null

[ -f /data/adb/magisk/util_functions.sh ] || require_new_magisk
. /data/adb/magisk/util_functions.sh
[ $MAGISK_VER_CODE -lt 20400 ] && require_new_magisk

install_module
exit 0
EOF

cat > "$MOD_DIR/META-INF/com/google/android/updater-script" <<'EOF'
#MAGISK
EOF

cat > "$MOD_DIR/customize.sh" <<'EOF'
# shellcheck shell=sh

ui_print "- Setting permissions for patched framework.jar and services.jar"
set_perm "$MODPATH/system/framework/framework.jar" 0 0 0644 u:object_r:system_file:s0
set_perm "$MODPATH/system/framework/services.jar" 0 0 0644 u:object_r:system_file:s0

# Create KernelSU overlayfs whiteouts (char device 0:0) for precompiled ART artifacts
# only when the corresponding file actually exists on /system/framework/.
make_whiteout_if_exists() {
  TARGET="$1"
  if [ -e "$TARGET" ] || [ -L "$TARGET" ]; then
    REL="${TARGET#/system/}"
    DEST="$MODPATH/system/$REL"
    mkdir -p "$(dirname "$DEST")"
    rm -f "$DEST"
    mknod "$DEST" c 0 0 2>/dev/null && ui_print "  [whiteout] $TARGET" || ui_print "  [warn] failed whiteout: $TARGET"
  fi
}

ui_print "- Creating ART precompiled cache whiteouts"
for f in \
  /system/framework/oat/arm64/services.odex \
  /system/framework/oat/arm64/services.vdex \
  /system/framework/oat/arm64/services.art \
  /system/framework/oat/arm/services.odex \
  /system/framework/oat/arm/services.vdex \
  /system/framework/oat/arm/services.art \
  /system/framework/arm64/boot-framework.art \
  /system/framework/arm64/boot-framework.oat \
  /system/framework/arm64/boot-framework.vdex \
  /system/framework/arm/boot-framework.art \
  /system/framework/arm/boot-framework.oat \
  /system/framework/arm/boot-framework.vdex; do
  make_whiteout_if_exists "$f"
done

ui_print "- Clearing dalvik-cache and package_cache"
rm -rf /data/dalvik-cache/arm64/system@framework@*
rm -rf /data/dalvik-cache/arm/system@framework@*
rm -rf /data/system/package_cache/*

ui_print "- Done. Reboot to recompile ART cache with patched JARs."
EOF

cat > "$MOD_DIR/post-fs-data.sh" <<'EOF'
#!/system/bin/sh

MODDIR="${0%/*}"

if [ ! -f "$MODDIR/.cache_cleared" ]; then
  rm -rf /data/dalvik-cache/*/system@framework@*
  rm -rf /data/system/package_cache/*
  touch "$MODDIR/.cache_cleared"
fi
EOF

cat > "$MOD_DIR/service.sh" <<'EOF'
#!/system/bin/sh
# One-shot Taiwan 4G + low-latency network tuning (exits immediately after applying).

apply_sysctl() {
  PATH_NODE="/proc/sys/$(echo "$1" | tr '.' '/')"
  VAL="$2"
  if [ -f "$PATH_NODE" ]; then
    printf '%s\n' "$VAL" > "$PATH_NODE" 2>/dev/null || true
  fi
}

# Wait for sys.boot_completed=1 (up to 60 seconds).
WAIT=0
while [ "$(getprop sys.boot_completed 2>/dev/null)" != "1" ] && [ "$WAIT" -lt 60 ]; do
  sleep 1
  WAIT=$((WAIT + 1))
done

# Queue discipline & TCP congestion control (if supported by kernel).
if [ -f /proc/sys/net/core/default_qdisc ]; then
  printf 'cake\n' > /proc/sys/net/core/default_qdisc 2>/dev/null || true
fi
if [ -f /proc/sys/net/ipv4/tcp_available_congestion_control ] && \
   grep -qw 'bbr' /proc/sys/net/ipv4/tcp_available_congestion_control 2>/dev/null; then
  apply_sysctl net.ipv4.tcp_congestion_control bbr
fi

# Taiwan 4G CGNAT keepalive (prevents idle disconnects).
apply_sysctl net.ipv4.tcp_keepalive_time 60
apply_sysctl net.ipv4.tcp_keepalive_intvl 10
apply_sysctl net.ipv4.tcp_keepalive_probes 6

# Mobile MTU probing, passive ECN, Fast Open, and low-latency tuning.
apply_sysctl net.ipv4.tcp_mtu_probing 1
apply_sysctl net.ipv4.tcp_ecn 2
apply_sysctl net.ipv4.tcp_fastopen 3
apply_sysctl net.ipv4.tcp_notsent_lowat 16384
apply_sysctl net.ipv4.tcp_slow_start_after_idle 0

exit 0
EOF

chmod 0755 "$MOD_DIR/META-INF/com/google/android/update-binary" "$MOD_DIR/post-fs-data.sh" "$MOD_DIR/service.sh"
chmod 0644 "$MOD_DIR/customize.sh" "$MOD_DIR/module.prop" "$MOD_DIR/META-INF/com/google/android/updater-script"

mkdir -p "$(dirname "$OUTPUT")"
OUTPUT_ABS="$(cd "$(dirname "$OUTPUT")" && pwd)/$(basename "$OUTPUT")"
rm -f "$OUTPUT_ABS"

(
  cd "$MOD_DIR"
  zip -r9 "$OUTPUT_ABS" .
)

echo "Built KSU/Magisk module: $OUTPUT_ABS"
