# Developer getting started guide

This project is an effort to run the One UI 8 SM-S911B user area on a POCO F7
Global, codename onyx, on top of the Infinity X 3.12 Android 16 base. Its aim
is to adapt the Samsung services to their Xiaomi/Qualcomm counterparts.

By cloning the repository you can start source review, build the support
tools, and run specific patcher experiments. A complete pipeline that
automatically downloads all donor files and produces the same ROM from scratch
does not exist yet. The reason for this separation is not only that firmware
files are not in Git. Some prepared binary files still lack all of their
production steps. The [file inventory](INPUTS.md) and the
[missing generators](REPRODUCIBILITY_GAPS.md) explain where the work
currently stands.

To continue with AI, first read the [AI_HANDOVER.md](AI_HANDOVER.md) document
and the [firmware-lock.json](firmware-lock.json) file.

## 1. Working computer

The recommended environment is Ubuntu 24.04 or a similar Linux distribution.
WSL2 can be used on Windows. The file tree must be kept on a Linux filesystem.
Ownership, Unix permissions, SELinux labels and security.capability values
must be preserved. Packaging an image from a Windows folder that loses these
is not a supported production path.

This workflow is not a full AOSP build. It performs donor image extraction,
smali and ELF patch operations. Plan at least 100 GB of free space for
multiple donors and intermediate trees, and use 16 GB of RAM as a practical
starting recommendation. Smali scripts can allocate a 6 GB heap to a single
Java process. Space and memory requirements vary with the chosen firmware.

## 2. Cloning and Linux tools

```sh
git clone https://github.com/furkan-karapinar/OneUI-for-onyx.git
cd OneUI-for-onyx
git rev-parse HEAD

sudo apt-get update
sudo apt-get install git python3 python3-venv python3-pip openjdk-21-jdk erofs-utils attr lz4 unzip zip p7zip-full binutils llvm build-essential pkg-config

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p local/downloads local/inputs local/stage local/work out
```

The repository targets Python 3.10 or higher. requirements.txt pins the lz4
and pyelftools versions observed in the development environment.

If you use WSL, create the clone under, for example, the Linux home. Do not
keep the ONEUI_WORK variable under /mnt/c or /mnt/d. The scripts reject that
layout. The output package can later be copied to a Windows disk.

## 3. Android SDK and NDK

Obtain Android Studio or the official command-line tools package from
[Android Developers](https://developer.android.com/studio). The tested package
family is API 36, Build Tools 36.0.0 and NDK 28.2.13676358. For Platform
Tools, 37.0.0 was used in the development environment. If your current
version differs, add the version output to your own report.

On a setup with the SDK Manager

```sh
export ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/build-tools/36.0.0:$PATH"
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install "platform-tools" "platforms;android-36" "build-tools;36.0.0" "ndk;28.2.13676358"
```

Read and accept the licenses yourself. If Google's new Android CLI
distribution lacks sdkmanager, select the same packages from Android Studio's
SDK Manager screen or follow the official CLI documentation. The command
above is for existing sdkmanager installations.

Official documentation

- [SDK package manager](https://developer.android.com/tools/sdkmanager)
- [NDK installation](https://developer.android.com/studio/projects/install-ndk)
- [Platform Tools](https://developer.android.com/tools/releases/platform-tools)

## 4. Smali tools

The framework patchers expect Java-executable smali and baksmali 2.5.2 JAR
files. The original project's
[README file](https://github.com/JesusFreke/smali) points to Bitbucket as the
download address. Do not use a hypothetical v2.5.2 link under GitHub
Releases.

```sh
python tools/download_smali.py
export SMALI_DIR="$HOME/tools/smali"
java -jar "$SMALI_DIR/smali-2.5.2.jar" --version
java -jar "$SMALI_DIR/baksmali-2.5.2.jar" --version
python tools/preflight.py tools
```

The download tool only fetches the two open-source JARs; it does not download
firmware. It does not modify existing files. The stored SHA-256 values are a
local observation, not a manufacturer-signed verification document.

The API=29 constant inside the patchers and Android SDK API 36 serve
different purposes. Do not change this constant in bulk across all files.
Do not substitute the modern google/smali version for the old 2.5.2 without
verifying them as interchangeable.

For the native patcher you can choose the LLVM tools.

```sh
export NM=llvm-nm
export LLVM_OBJDUMP=llvm-objdump
llvm-nm --version
llvm-objdump --version
```

## 5. First inspection

```sh
python tools/preflight.py tools
python -m compileall -q xmos tools
bash -n tools/unpack.sh
bash -n tools/repack.sh
```

Preflight is read-only and sends no commands to the phone. It exits with a
code distinct from zero for missing tools.

The first target should not be modifying a device. First prepare the
[input files](INPUTS.md), record their hashes, and follow the
[reproduction steps](BUILD_PIPELINE.md).

## 6. Which development path to choose

| Goal | Starting point |
| --- | --- |
| Understand framework behavior | xmos/dextool.py and the related patcher |
| Review manual brightness | HANDOVER.md, the backlight module |
| Produce the global power profile | tools/oneui_onyx_power/build.py |
| Produce the DeX virtual touchpad | tools/oneui_dex_touchpad/sec_touchpad.c |
| Continue developing the audio issue | framework and services patchers, the ixaudio input group |
| Develop QESD | QESD.md |
| Produce a full image candidate | INPUTS.md and REPRODUCIBILITY_GAPS.md must be completed |

Lock/PIN, encryption and the boot chain are separate verification areas.
Having the authentication and encryption settings on a development phone
turned off is not the recommended configuration for a ROM to be distributed.
