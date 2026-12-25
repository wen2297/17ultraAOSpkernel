### AnyKernel3 Ramdisk Mod Script
## osm0sis @ xda-developers
## Configured strictly for Xiaomi 17 Ultra (nezha / SM8850)
## Boot v4 (ramdisk-less) - Clean Rootless AOSP / LineageOS 24 GKI Kernel
## Compatible with Horizon Kernel Flasher

### AnyKernel setup
# global properties
properties() { '
kernel.string=Xiaomi 17 Ultra (nezha) AOSP Clean Rootless GKI 6.12.92
do.devicecheck=1
do.modules=0
do.systemless=0
do.cleanup=1
do.cleanuponabort=0
device.name1=nezha
supported.versions=
supported.patchlevels=
supported.vendorpatchlevels=
'; } # end properties

### AnyKernel install
## boot partition ONLY (Boot v4 ramdisk-less architecture)
## NEVER touches init_boot, vendor_boot, dtbo, or Qualcomm low-level partitions.
BLOCK=boot;
IS_SLOT_DEVICE=1;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=auto;

# import functions/variables and setup patching - see for reference (DO NOT REMOVE)
. tools/ak3-core.sh;

# boot install (split_boot + flash_boot only; no ramdisk unpack/repack)
split_boot;
flash_boot;
## end boot install
