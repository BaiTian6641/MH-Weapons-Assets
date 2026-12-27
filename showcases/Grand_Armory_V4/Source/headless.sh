#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
base="$PWD/../../renders/Grand_Armory_V4/Temp"
mkdir -p "$base"/home "$base"/resources "$base"/extensions "$base"/cache Reviews
export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$base"
if [ "${1:-all}" = all ] || [ "${1:-all}" = build ]; then
    /usr/bin/python3 -B Source/prepare_stage2.py
fi
if [ "${1:-all}" = crystal ]; then
    /usr/bin/python3 -B Source/crystal_stage26.py
fi
export HOME="$base/home"
export BLENDER_USER_RESOURCES="$base/resources" BLENDER_USER_EXTENSIONS="$base/extensions" XDG_CACHE_HOME="$base/cache"
blender=/Applications/Blender.app/Contents/MacOS/Blender
background() {
    "$blender" --background --factory-startup -Y -noaudio --python-exit-code 1 -P "Source/$1.py" -- --prepared
}
case "${1:-all}" in
    thin) background thin_crystal ;;
    crystal) background crystal_stage26 ;;
    polish) background polish_stage25 ;;
    build) background build_blender_master ;;
    verify) background verify_batches && /usr/bin/python3 -B Source/camera_table.py ;;
    all) background build_blender_master && background verify_batches && /usr/bin/python3 -B Source/camera_table.py ;;
    *) exit 2 ;;
esac
