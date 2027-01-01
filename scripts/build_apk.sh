#!/usr/bin/env bash
# Build the Android APK: scripts/build_apk.sh [debug|release]
set -euo pipefail
cd "$(dirname "$0")/.."

# Buildozer picks the newest build-tools release, which can be a preview that
# sdkmanager cannot install.
SDK="$HOME/.buildozer/android/platform/android-sdk"
if [ ! -d "$SDK/build-tools" ]; then
  mkdir -p "$SDK"
  curl -sSLo /tmp/cmdtools.zip https://dl.google.com/android/repository/commandlinetools-linux-6514223_latest.zip
  unzip -qo /tmp/cmdtools.zip -d "$SDK"
  (yes || true) | "$SDK/tools/bin/sdkmanager" --sdk_root="$SDK" "build-tools;34.0.0" > /dev/null
fi

# python-for-android reuses one virtualenv for every architecture, and
# reinstalling pip over it mixes two pip versions. Give each one a clean env.
P4A=.buildozer/android/platform/python-for-android
if [ ! -d "$P4A" ]; then
  git clone -b master --single-branch https://github.com/kivy/python-for-android.git "$P4A"
fi
sed -i "s/'-m', 'venv', 'venv')/'-m', 'venv', '--clear', 'venv')/" "$P4A/pythonforandroid/build.py"
# Its dependency resolver can pick Android wheels that the host pip then
# refuses to install, so resolve only pure-Python wheels.
sed -i "s/tags = PyProjectRecipe.get_wheel_platform_tags(arch.arch, ctx)/tags = ['any']/" "$P4A/pythonforandroid/build.py"

buildozer -v android "${1:-debug}"
