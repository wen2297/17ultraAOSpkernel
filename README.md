# Xiaomi 17 Ultra (`nezha` / SM8850) — AOSP / LineageOS 24 Clean Rootless GKI Kernel

Build overlay and GitHub Actions workflow aligned to [`JohnTheFarm3r/android_kernel_xiaomi_nezha`](https://github.com/JohnTheFarm3r/android_kernel_xiaomi_nezha) (`main`, Linux `6.12.92`, Android 16 GKI KMI 6) for producing a **clean, rootless** `boot`-only AnyKernel3 zip compatible with **Horizon Kernel Flasher**.

## Upstream Summary
- **Repository**: `https://github.com/JohnTheFarm3r/android_kernel_xiaomi_nezha`
- **Default branch**: `main`
- **Kernel version (`Makefile`)**: `6.12.92` (`android16-6.12`, `KMI_GENERATION=6`, `CLANG_VERSION=r536225`)
- **Base GKI defconfig**: `arch/arm64/configs/gki_defconfig` (never mutated directly)
- **Upstream full module build**: Bazel/Kleaf (`tools/bazel run --config=stamp //common/techpack:nezha_dist`) for `system_dlkm` / `vendor_dlkm` / `vendor_boot` modules (including `techpack/soc/configs/nezha_perf.bzl` and Xiaomi/Qualcomm drivers).
- **Standalone AOSP `boot` GKI `Image` build**: Standard LLVM/Clang `make` (`LLVM=1 LLVM_IAS=1`) merging `arch/arm64/configs/gki_defconfig` + `arch/arm64/configs/vendor/nezha_aosp.fragment`, preserving KMI 6 compatibility with existing `system_dlkm` and `vendor_dlkm` modules.

## Repository Contents
- `arch/arm64/configs/vendor/nezha_aosp.fragment`: Standalone Kconfig fragment locking GKI 2.0 red lines, disabling `CONFIG_KSU` / `CONFIG_KSU_SUSFS`, preserving EROFS/F2FS inline encryption/OverlayFS/SELinux & Xiaomi Secure VM (Gunyah / KVM / pKVM), and enabling ThinLTO + BBR + FQ without touching ZRAM/ZSMALLOC.
- `AnyKernel3/anykernel.sh`: Strictly locked to `BLOCK=boot;`, `IS_SLOT_DEVICE=1;`, `do.modules=0`, `do.systemless=0`, `device.name1=nezha`, using only `split_boot;` and `flash_boot;` for Boot v4 ramdisk-less architecture.
- `.github/workflows/build_aosp_nezha.yml`: `ubuntu-24.04` workflow with pre-build `.config` fail-safe checks and AnyKernel3 packaging.
