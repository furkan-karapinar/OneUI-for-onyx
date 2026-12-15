"""Patch One UI's telephony-common.jar for a non-Samsung radio HAL.

UiccController asks for SIM card status through Samsung's own radio HAL
(vendor.samsung.hardware.radio ISehRadioSim) whenever the modem service is
"default". HyperOS's vendor has no such HAL, so the request failed with
RADIO_NOT_AVAILABLE, no SIM subscription was created and mobile data could not
start (forty-eighth takeover). Make UiccController take the standard AOSP path
(RIL -> android.hardware.radio.sim.IRadioSim), which qcrild serves.

When the Samsung signal-bar indication is absent, publish measured AOSP
levels for registered cellular service. A real vendor sample takes precedence.

usage: python -P patch_telephony.py <stock telephony-common.jar> <work> <out>
"""
import os, re, shutil, subprocess, sys, zipfile
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_framework import soften_hiddenapi, run, BAKSMALI, SMALI, API


def patch_signal_bars(path):
    path = Path(path)
    source = path.read_text(encoding="utf-8")
    # The constructor already initializes mSignalBarInfo to null. Keep that
    # sentinel until the vendor sends an indication, even if its level is zero.
    placeholder = (
        "    new-instance v1, Landroid/telephony/SignalBarInfo;\n\n"
        "    invoke-direct {v1}, Landroid/telephony/SignalBarInfo;-><init>()V\n\n"
        "    iput-object v1, p0, Lcom/android/internal/telephony/"
        "SignalStrengthController;->mSignalBarInfo:Landroid/telephony/SignalBarInfo;\n"
    )
    handoff = (
        "    iget-object p1, p0, Lcom/android/internal/telephony/"
        "SignalStrengthController;->mSignalBarInfo:Landroid/telephony/SignalBarInfo;\n\n"
        "    invoke-virtual {v0, p1}, Landroid/telephony/SignalStrength;"
        "->setSignalBar(Landroid/telephony/SignalBarInfo;)V\n"
    )
    update = (
        "    invoke-virtual {v0, v1, p1}, Landroid/telephony/SignalStrength;"
        "->updateLevel(Landroid/os/PersistableBundle;Landroid/telephony/ServiceState;)V\n"
    )
    for old, new in (
        (placeholder, ""),
        (handoff, handoff.replace("    invoke-virtual", "    if-eqz p1, :goto_48\n\n    invoke-virtual", 1)),
        (update, update + "\n    invoke-direct {p0, v0, p1}, "
         "Lcom/android/internal/telephony/SignalStrengthController;"
         "->applyXmosSignalBars(Landroid/telephony/SignalStrength;Landroid/telephony/ServiceState;)V\n"),
    ):
        if source.count(old) != 1:
            sys.exit(f"FATAL: unexpected signal bar instructions in {path}: {old.strip()}")
        source = source.replace(old, new)

    helper = """
.method private applyXmosSignalBars(Landroid/telephony/SignalStrength;Landroid/telephony/ServiceState;)V
    .registers 8

    iget-object v0, p0, Lcom/android/internal/telephony/SignalStrengthController;->mSignalBarInfo:Landroid/telephony/SignalBarInfo;
    if-nez v0, :done
    iget-object v0, p0, Lcom/android/internal/telephony/SignalStrengthController;->mPhone:Lcom/android/internal/telephony/Phone;
    invoke-virtual {v0}, Lcom/android/internal/telephony/Phone;->getUnitTestMode()Z
    move-result v0
    if-nez v0, :done

    new-instance v0, Landroid/telephony/SignalBarInfo;
    invoke-direct {v0}, Landroid/telephony/SignalBarInfo;-><init>()V
    invoke-virtual {p2}, Landroid/telephony/ServiceState;->getState()I
    move-result v1
    if-eqz v1, :registered
    invoke-virtual {p2}, Landroid/telephony/ServiceState;->getDataRegistrationState()I
    move-result v1
    if-nez v1, :publish
    invoke-virtual {p2}, Landroid/telephony/ServiceState;->getDataNetworkType()I
    move-result v1
    const/16 v2, 0x12
    if-eq v1, v2, :publish

    :registered
    invoke-virtual {p1}, Landroid/telephony/SignalStrength;->getCellSignalStrengths()Ljava/util/List;
    move-result-object v1
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :next_cell
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :publish
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Landroid/telephony/CellSignalStrength;
    instance-of v3, v2, Landroid/telephony/CellSignalStrengthCdma;
    if-eqz v3, :check_Lte
    check-cast v2, Landroid/telephony/CellSignalStrengthCdma;
    invoke-virtual {v2}, Landroid/telephony/CellSignalStrengthCdma;->getCdmaLevel()I
    move-result v4
    invoke-virtual {v0, v4}, Landroid/telephony/SignalBarInfo;->setCdmaLevel(I)V
    invoke-virtual {v2}, Landroid/telephony/CellSignalStrengthCdma;->getEvdoLevel()I
    move-result v4
    invoke-virtual {v0, v4}, Landroid/telephony/SignalBarInfo;->setEvdoLevel(I)V
    goto :next_cell

    :check_Lte
    invoke-virtual {v2}, Landroid/telephony/CellSignalStrength;->getLevel()I
    move-result v4
"""
    technologies = ("Lte", "Nr", "Gsm", "Wcdma", "Tdscdma")
    for tech, following in zip(technologies, (*technologies[1:], None)):
        following_label = f"check_{following}" if following else "next_cell"
        helper += f"""    instance-of v3, v2, Landroid/telephony/CellSignalStrength{tech};
    if-eqz v3, :{following_label}
    invoke-virtual {{v0, v4}}, Landroid/telephony/SignalBarInfo;->set{tech}Level(I)V
    goto :next_cell
"""
        if following:
            helper += f"\n    :{following_label}\n"
    helper += """
    :publish
    invoke-virtual {p1, v0}, Landroid/telephony/SignalStrength;->setSignalBar(Landroid/telephony/SignalBarInfo;)V
    :done
    return-void
.end method
"""
    path.write_text(source + helper, encoding="utf-8", newline="\n")


def main(stock, work, out):
    if os.path.isdir(work): shutil.rmtree(work)
    os.makedirs(work)
    z = zipfile.ZipFile(stock)
    n = "classes.dex"
    p = os.path.join(work, n); d = os.path.join(work, "classes")
    open(p, "wb").write(soften_hiddenapi(z.read(n)))
    run("java", "-Xmx6g", "-jar", BAKSMALI, "d", "-a", API, p, "-o", d)
    uc = os.path.join(d, "com/android/internal/telephony/uicc/UiccController.smali")
    t = open(uc, encoding="utf-8").read()
    # Each switch is const-string X, "default" compared (TextUtils.equals)
    # with getModemService(); those are the only "default" literals here.
    t, k = re.subn(r'(const-string [vp]\d+, )"default"\n', r'\1"xmos-aosp-radio"\n', t)
    if k != 3: sys.exit("FATAL: expected 3 Samsung radio switches in UiccController, found %d" % k)
    open(uc, "w", encoding="utf-8", newline="\n").write(t)
    print("UiccController: Samsung SIM HAL path disabled at", k, "sites")
    # SIM phonebook: Samsung reads ADN/FDN through ISehRadioSim
    # (loadItemInPhoneBookStorageAll), absent on Xiaomi, so SIM contacts came
    # back empty. Route to the AOSP EF loader (SIM_IO via IRadioSim); both
    # paths answer the same cache message. Extension EF = EF + 0x10
    # (ADN 6F3A -> EXT1 6F4A, FDN 6F3B -> EXT2 6F4B).
    al = os.path.join(d, "com/android/internal/telephony/uicc/AdnRecordLoader.smali")
    t = open(al, encoding="utf-8").read()
    h = re.search(r"(?m)^\.method (?:[a-z-]+ )*loadAllFromPBEntry\(ILandroid/os/Message;\)V\n    \.registers \d+\n", t)
    if not h: sys.exit("FATAL: AdnRecordLoader.loadAllFromPBEntry not found")
    redirect = ("    add-int/lit16 v0, p1, 0x10\n"
                "    invoke-virtual {p0, p1, v0, p2}, Lcom/android/internal/telephony/uicc/"
                "AdnRecordLoader;->loadAllFromEF(IILandroid/os/Message;)V\n    return-void\n")
    t = t[:h.end()] + redirect + t[h.end():]
    open(al, "w", encoding="utf-8", newline="\n").write(t)
    print("AdnRecordLoader: SIM phonebook via AOSP EF loader")
    # Samsung Contacts sizes the SIM phonebook with getUsimPBCapaInfo, which
    # also asks ISehRadioSim; without it the SIM account stays "unready".
    # Build the capacity table (13 x {type, max, len, used}) from the AOSP
    # EF_ADN size: type 1 name {count, recordSize-14}, type 2 number {20}.
    ip = os.path.join(d, "com/android/internal/telephony/IccPhoneBookInterfaceManager.smali")
    t = open(ip, encoding="utf-8").read()
    h = re.search(r"(?m)^\.method (?:[a-z-]+ )*getUsimPBCapaInfo\(\)Lcom/android/internal/telephony/uicc/UsimPhonebookCapaInfo;\n    \.registers (\d+)\n", t)
    if not h or int(h.group(1)) < 6: sys.exit("FATAL: getUsimPBCapaInfo not found")
    capa = """    const/16 v0, 0x6f3a
    invoke-virtual {p0, v0}, Lcom/android/internal/telephony/IccPhoneBookInterfaceManager;->getAdnRecordsSize(I)[I
    move-result-object v0
    if-eqz v0, :xmos_capa_orig
    array-length v1, v0
    const/4 v2, 3
    if-lt v1, v2, :xmos_capa_orig
    const/16 v1, 52
    new-array v1, v1, [I
    const/4 v2, 1
    const/4 v3, 0
    aput v2, v1, v3
    const/4 v3, 2
    aget v4, v0, v3
    aput v4, v1, v2
    const/4 v3, 0
    aget v4, v0, v3
    add-int/lit8 v4, v4, -0xe
    const/4 v3, 2
    aput v4, v1, v3
    const/4 v2, 2
    const/4 v3, 4
    aput v2, v1, v3
    const/4 v2, 6
    const/16 v4, 0x14
    aput v4, v1, v2
    new-instance v0, Lcom/android/internal/telephony/uicc/UsimPhonebookCapaInfo;
    invoke-direct {v0, v1}, Lcom/android/internal/telephony/uicc/UsimPhonebookCapaInfo;-><init>([I)V
    return-object v0
    :xmos_capa_orig
"""
    t = t[:h.end()] + capa + t[h.end():]
    open(ip, "w", encoding="utf-8", newline="\n").write(t)
    print("IccPhoneBookInterfaceManager: USIM capacity from EF_ADN size")
    # Xiaomi's qcrild reports PCO data with empty contents; Samsung's
    # ImsIntentReceiver reads contents[0] and com.sec.imsservice crashed on a
    # loop (forty-ninth takeover). Drop empty PCO updates before broadcast.
    dn = os.path.join(d, "com/android/internal/telephony/data/DataNetwork.smali")
    t = open(dn, encoding="utf-8").read()
    h = re.search(r"(?m)^\.method private (?:[a-z-]+ )*onPcoDataChanged\(Landroid/telephony/PcoData;\)V\n    \.registers \d+\n", t)
    if not h: sys.exit("FATAL: onPcoDataChanged not found")
    guard = ("    iget-object v0, p1, Landroid/telephony/PcoData;->contents:[B\n"
             "    if-eqz v0, :xmos_pco_empty\n    array-length v0, v0\n"
             "    if-nez v0, :xmos_pco_ok\n    :xmos_pco_empty\n    return-void\n    :xmos_pco_ok\n")
    t = t[:h.end()] + guard + t[h.end():]
    open(dn, "w", encoding="utf-8", newline="\n").write(t)
    print("DataNetwork: empty PCO updates dropped")
    # Samsung sends SMS over IMS only when the carrier says "SMS over IMS
    # only"; otherwise it goes CS through Samsung's radio HAL, which this
    # Xiaomi lacks (RADIO_NOT_AVAILABLE, 55th takeover). Use IMS whenever
    # IMS is registered and SMS-capable.
    sd = os.path.join(d, "com/android/internal/telephony/ImsSmsDispatcher.smali")
    t = open(sd, encoding="utf-8").read()
    i = t.index("isImsforNonLegacyImsSms()Z"); j = t.index(".end method", i)
    b = t[i:j]
    old = "    iget-boolean p0, p0, Lcom/android/internal/telephony/ImsSmsDispatcher;->mIsSmsOverImsOnly:Z\n\n    if-eqz p0, :cond_3a\n"
    if b.count(old) != 1: sys.exit("FATAL: isImsforNonLegacyImsSms layout changed")
    t = t[:i] + b.replace(old, "") + t[j:]
    open(sd, "w", encoding="utf-8", newline="\n").write(t)
    print("ImsSmsDispatcher: SMS over IMS whenever registered")
    # isAvailable() picks the IMS dispatcher for sending; it had the same
    # smsOverImsOnly gate (56th takeover). Gate on registration instead.
    t = open(sd, encoding="utf-8").read()
    k = 0
    for m in list(re.finditer(r"(?m)^\.method public (?:[a-z-]+ )*isAvailable\([^)]*\)Z$", t)):
        i = m.start(); j = t.index(".end method", i); b = t[i:j]
        o = "iget-boolean p0, p0, Lcom/android/internal/telephony/ImsSmsDispatcher;->mIsSmsOverImsOnly:Z"
        if b.count(o) == 1:
            t = t[:i] + b.replace(o, o.replace("mIsSmsOverImsOnly", "mIsRegistered")) + t[j:]; k += 1
    if k == 0: sys.exit("FATAL: ImsSmsDispatcher.isAvailable layout changed")
    open(sd, "w", encoding="utf-8", newline="\n").write(t)
    print("ImsSmsDispatcher.isAvailable: IMS used when registered at", k, "sites")
    # CS SMS: GsmSMSDispatcher.sendSms uses Samsung's SemCommandsInterface
    # (ISehRadioMessaging, absent on Xiaomi -> RADIO_NOT_AVAILABLE). Take the
    # AOSP CommandsInterface branch (IRadioMessaging) it uses for CTS.
    gd = os.path.join(d, "com/android/internal/telephony/gsm/GsmSMSDispatcher.smali")
    t = open(gd, encoding="utf-8").read()
    pat = re.compile(r'(const-string v3, "android\.telephony\.cts"\n\n    invoke-virtual \{v3, v11\}, Ljava/lang/String;->equals\(Ljava/lang/Object;\)Z\n\n    move-result v3\n\n)    if-eqz v3, (:cond_\w+)\n\n    (goto :goto_\w+)\n')
    t, k = pat.subn(r'\1    \3\n', t)
    if k != 1: sys.exit("FATAL: GsmSMSDispatcher CTS branch layout changed (%d)" % k)
    open(gd, "w", encoding="utf-8", newline="\n").write(t)
    print("GsmSMSDispatcher: CS SMS via AOSP IRadioMessaging")
    patch_signal_bars(os.path.join(d, "com/android/internal/telephony/SignalStrengthController.smali"))
    print("SignalStrengthController: use measured levels without a vendor signal bar indication")
    # ImsResolver falls back to Samsung's com.sec.imsservice when the carrier
    # config has no IMS package. That app needs Samsung's modem and is absent,
    # so IMS never registered and incoming SMS was late or lost. Fall back to
    # Infinity X's Qualcomm ImsService instead (user verified SMS, 2026-12-14).
    ir = os.path.join(d, "com/android/internal/telephony/ims/ImsResolver.smali")
    t = open(ir, encoding="utf-8").read()
    old = ('    const-string p1, "config_ims_package_override_string"\n\n'
           '    const-string v0, "com.sec.imsservice"\n')
    if t.count(old) != 1: sys.exit("FATAL: ImsResolver Samsung IMS default not found")
    t = t.replace(old, old.replace("com.sec.imsservice", "org.codeaurora.ims"))
    open(ir, "w", encoding="utf-8", newline="\n").write(t)
    print("ImsResolver: default IMS package org.codeaurora.ims")
    kw = re.compile(r" (whitelist|greylist|blacklist|greylist-max-[opqr]|core-platform-api|test-api)(?= )")
    for root, _, files in os.walk(d):
        for fn in files:
            if not fn.endswith(".smali"): continue
            fp = os.path.join(root, fn)
            s = open(fp, encoding="utf-8").read()
            s2 = re.sub(r"(?m)^(\s*\.(?:method|field) [^\n]*)$", lambda m: kw.sub("", kw.sub("", m.group(1))), s)
            if s2 != s: open(fp, "w", encoding="utf-8", newline="\n").write(s2)
    o = os.path.join(work, "new_" + n)
    run("java", "-Xmx6g", "-jar", SMALI, "a", "-a", API, d, "-o", o)
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for i in z.infolist():
            if i.filename == n: zo.write(o, n, compress_type=zipfile.ZIP_STORED)
            else: zo.writestr(i, z.read(i.filename))
    os.replace(tmp, out)
    print("wrote", out)

if __name__ == "__main__":
    main(*sys.argv[1:4])
