# Common situations and diagnosis

## WSL distribution appears missing

Having another Windows user's WSL installation on the computer does not
mean this session can see that distribution. Check the output of
wsl --list --verbose in your own user session. Do not try to solve this
problem by modifying another user's ext4.vhdx file.

## getfattr or setfattr not found

Install the Linux attr package. Do not continue by losing xattr in the
image tree. After extraction is complete, compare the SELinux label of at
least one regular file and the capability value of a file that carries
capabilities.

## fsck.erofs --xattrs returns EOPNOTSUPP

Even though the option is listed in the build's help, that binary's xattr
extraction path may be unsupported. Do not use a failed extracted tree as
a valid source. Re-extract with Linux tools whose metadata preservation
has been verified.

## Android mkfs.erofs exits with std::bad_cast

This was observed with the One UI system C++ library.
In a development trial the tool ran with the vendor C++ library.
This observation is not a general build recipe for the phone or an
instruction to replace the vendor library with the system one. The
preferred path is the Linux build environment. Do not change the system
library on a working phone for this.

## Smali file not found

smali-2.5.2.jar and baksmali-2.5.2.jar must be present in the SMALI_DIR
directory.
Check the version output with java -jar.
Using the same file name with the smali 3.x family, which uses a
different namespace, does not guarantee version compatibility.

## Patcher throws an assertion or Unsupported input

The input differs in build, DEX version, method count or instruction
layout. First examine the file hash, the target class and the method
disassembly. Do not remove the assert. Make a separate adaptation
explicitly for the new base.

## I re-signed an APK but it does not install

Shared UID, platform signature, signature permissions and overlay
policies differ per application. Repackaging the ZIP or keeping the old
signature block does not produce a valid cryptographic signature.
In a port, having passed package scanning does not prove the release
signature is safe. Do not put private signing keys in the repository.

## Audio improved but regressed on the next boot

First compare the effective JAR and XML hashes, the image set used and
the module state/health records.
repeat-suspended or pending may indicate an old failed boot.
Do not delete the flags without understanding which failure triggered
the protection.

## SIM card appears but SIM contacts do not

Modem/SIM registration, RIL initPB properties and the Samsung Contacts
ready flag are separate layers. Do not write the ready flag to the wrong
slot.
Only the LOADED or READY slot should be handled.
Instead of printing the contact name/number to the log, report counts
and capacity.

## The system verifies network access but the app cannot reach the internet

A shell ping result does not prove the application UID's access.
Evaluate restricted networking and UID restrictions separately, then the
actual application's DNS/HTTPS access.

## Brightness bar moves but the panel is fixed

The Android target, the Xiaomi brightness_clone target and the physical
panel output are not the same measurement. On this device the direct HWC
backlight path was required.
It must be applied before the feature Composer is installed. Changing
the property afterwards does not update the flag read in the constructor.

## Auto brightness stays at the lowest level

The user's last slider preference affects the short-term model.
The sensor time scale, the hysteresis threshold, the user preference and
the panel application path must each be verified separately. The manual
path recovering does not mean auto brightness is also complete.

## QESD notification is present in the file but registration is rejected

Servicemanager may have cached the notification before the module was
loaded.
Read the experiment result in QESD.md.
Do not make Servicemanager restart a permanent installation method.

## SHA256SUMS missing or .incomplete remains

The build, verification or transfer is not complete.
Do not delete the file and present the package as complete.
An incomplete image having the same name as an existing file is not
sufficient.
