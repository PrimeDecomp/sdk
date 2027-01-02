import re
from typing import List, Dict, Any, Optional

from tools.project import (
    Object,
)


def sdk_versions(sdk_dir: str = "extern/sdk") -> dict[str, int]:
    """The SDK_VERSION_* values of SDKVersion.h, keyed by the name after the prefix."""
    with open(f"{sdk_dir}/include/SDKVersion.h") as f:
        return {
            name: int(value)
            for name, value in re.findall(r"#define SDK_VERSION_(\w+) (\d+)", f.read())
        }

def modules_for(
    sdk_version: int,
    cflags_base: list[str],
    sdk_dir: str = "extern/sdk",
    non_matching: bool = False,
    prototype: bool = False,
) -> list[dict]:
    src_dir = f"{sdk_dir}/src"
    SDK = sdk_versions(sdk_dir)
    # sdk_version is one of the SDK_VERSION_* values of SDKVersion.h, chosen by the game's
    # configure.py, which defines the same value as SDK_VERSION when building.
    is_prime = sdk_version < SDK["DOLPHIN_2003_04"]
    is_wii = sdk_version >= SDK["RVL_2007_06"]
    # The June 2002 runtime libraries were built with a later compiler than the retail ones.
    is_june_2002 = sdk_version == SDK["DOLPHIN_2002_06"]

    def flags_if(cond: bool, *flags: str) -> List[str]:
        return list(flags) if cond else []

    def per_sdk(prime, echoes, wii):
        """Pick the value for the Prime GameCube, Echoes GameCube or Wii SDK build."""
        return prime if is_prime else wii if is_wii else echoes

    IPA_FILE = flags_if(is_wii, "-ipa file")
    CHAR_UNSIGNED = flags_if(not is_prime, "-char unsigned")
    # Prime contracts multiply-adds in its Dolphin libraries, except in a few objects and mtx.
    FP_CONTRACT_OFF = flags_if(is_prime, "-fp_contract off")
    # Prime builds its Dolphin and TRK libraries as Shift-JIS source, but not the runtime ones.
    SJIS = True if is_prime else None
    NOT_SJIS = False if is_prime else None

    # Dolphin flags
    cflags_fp_contract_off = [*cflags_base, "-fp_contract off"]
    cflags_dolphin = [*cflags_base] if is_prime else cflags_fp_contract_off

    # The Wii SDK keeps its inline assembly blocks in source order.
    cflags_rvl_sdk = [
        *cflags_dolphin,
        '-pragma "optimizewithasm off"',
    ]

    # Metrowerks library flags
    wii_runtime = is_wii and not prototype
    cflags_runtime_common = [
        *cflags_base,
        "-use_lmw_stmw on",
        "-str reuse,pool,readonly",
        "-gccinc",
        "-common off",
        *flags_if(wii_runtime, "-fp_contract off"),
        *flags_if(is_prime, "-char signed"),
    ]
    cflags_runtime = [
        *cflags_runtime_common,
        "-inline auto" if wii_runtime else "-inline deferred,auto",
        *flags_if(wii_runtime, "-func_align 4"),
    ]
    cflags_msl = [
        *cflags_runtime,
        *flags_if(is_june_2002 or not is_prime, "-DMSL_OLD_FP_CLASSIFY"),
        *flags_if(not is_prime, "-DMSL_NO_INLINE_SQRT"),
        *flags_if(not is_prime and not is_wii, "-D__MSL__=MSL_C_VERSION_8_0"),
    ]
    runtime_mw_version = "GC/1.3.2" if is_june_2002 else per_sdk(prime="GC/1.3", echoes="GC/2.7", wii="Wii/1.0RC1")

    # The Wii SDK libraries name their compiler in their version strings.
    RVL_SDK_MW_VERSIONS = {
        "ai": "GC/3.0a5.2",
        "ax": "GC/3.0a5.2",
        "kpad": "GC/3.0a5.2",
        "arc": "GC/3.0a3",
        "base": "GC/3.0a5.2",
        "dsp": "GC/3.0a5.2",
        "dvd": "GC/3.0a5.2",
        "exi": "GC/3.0a5.2",
        "ipc": "GC/3.0a5.2",
        "wpad": "GC/3.0a3",
        "fs": "GC/3.0a3",
        "euart": "GC/3.0a3",
        "nand": "GC/3.0a3",
        "wud": "GC/3.0a3",
        "usb": "GC/3.0a3",
        "tpl": "GC/3.0a3",
        "esp": "GC/3.0a3",
        "mem": "GC/3.0a3",
        "sc": "GC/3.0a3",
        "bte": "GC/3.0a3",
        "gx": "GC/3.0a3.4",
        "mtx": "GC/3.0a5.2",
        "os": "GC/3.0a5.2",
        "pad": "GC/3.0a5.2",
        "NdevExi2AD": "GC/3.0a5",
        "si": "GC/3.0a5.2",
        "thp": "GC/3.0a5.2",
        "vi": "GC/3.0a5.2",
        "nwc24": "GC/3.0a5.2",
        "vf": "GC/3.0a3",
        "wenc": "GC/3.0a5.2",
        "rso": "GC/3.0a5.2",
        "odh": "GC/3.0a5.2",
        "net": "GC/3.0a5.2",
    }

    # Software floating point, for the few Wii SDK objects built with it. OSFastCast.h leaves out
    # its paired-single helpers there, which need the floating-point registers.
    FP_SOFT = ["-fp soft", "-DOS_SOFT_FLOAT"]

    # The Bluetooth stack keeps its own headers next to the public ones.
    BTE_CFLAGS = [
        f"-i {sdk_dir}/include/revolution/bte/internal",
        "-inline auto,level=3",
    ]

    # Helper function for Dolphin libraries
    def DolphinLib(
        lib_name: str,
        objects: List[Object],
        gc_only: bool = False,
        cflags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if gc_only and is_wii:
            # The Wii versions use the separate Revolution library instead.
            objects = []
        mw_version = "GC/1.2.5n"
        cflags = cflags or cflags_dolphin
        if lib_name in RVL_SDK_MW_VERSIONS and is_wii:
            mw_version = RVL_SDK_MW_VERSIONS[lib_name]
            cflags = cflags_rvl_sdk
        return {
            "lib": lib_name,
            "src_dir": src_dir,
            "mw_version": mw_version,
            "shift_jis": SJIS,
            "cflags": cflags,
            "progress_category": "sdk",
            "host": False,
            "objects": objects,
        }

    # Helper function for Revolution (Wii) SDK libraries
    def RevolutionLib(
        lib_name: str, objects: List[Object], extra_cflags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        return {
            "lib": f"rvl_{lib_name}",
            "src_dir": src_dir,
            "mw_version": RVL_SDK_MW_VERSIONS[lib_name],
            "shift_jis": SJIS,
            "cflags": [*cflags_rvl_sdk, "-ipa file", *(extra_cflags or [])],
            "progress_category": "sdk",
            "host": False,
            "objects": objects if is_wii else [],
        }

    Matching = True
    NonMatching = False

    # Object is only matching for specific versions
    def MatchingFor(*versions):
        if prototype:
            return "PROTO" in versions
        return sdk_version in [SDK[v] for v in versions if v != "PROTO"]

    def EquivalentFor(*versions):
        return MatchingFor(*versions) and non_matching

    GC_VERSIONS = [
        "DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2003_04", "DOLPHIN_2004_04_OS_APR",
        "DOLPHIN_2004_04",
    ]

    libs = [
        {
            # The Dolphin LCF places mslsupp.o first in .text. The archive follows MusyX for .bss.
            "archive_anchor": "TRK_MINNOW_DOLPHIN/nubinit.c",
            "lib": "TRK_MINNOW_DOLPHIN",
            "src_dir": src_dir,
            "mw_version": "GC/1.2.5n",
            "shift_jis": SJIS,
            "cflags": [
                *cflags_base,
                "-use_lmw_stmw on",
                "-pool off",
                "-sdata 0",
                "-sdata2 0",
                "-inline on,noauto",
                "-rostr",
            ],
            "progress_category": "sdk",
            "host": False,
            "objects": [
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"),
                    "TRK_MINNOW_DOLPHIN/nubinit.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"),
                    "TRK_MINNOW_DOLPHIN/mslsupp.c",
                ),
            ],
        },
        {
            "lib": "MetroTRK",
            "src_dir": src_dir,
            "shift_jis": SJIS,
            "cflags": cflags_runtime,
            "progress_category": "sdk",
            "host": False,
            "objects": [
                Object(MatchingFor("DOLPHIN_2004_04"), "MetroTRK/mslsupp.c"),
            ],
        },
        {
            "lib": "TRK",
            "src_dir": src_dir,
            "shift_jis": SJIS,
            "mw_version": "Wii/1.0RC1",
            "progress_category": "sdk",
            "cflags": [
                *cflags_rvl_sdk,
                "-use_lmw_stmw on",
                "-str reuse,pool",
                "-func_align 4",
                f"-i {sdk_dir}/include/MetroTRK",
                "-DMETRO_TRK",
                "-D__REGISTER=register",
            ],
            "progress_category": "sdk",
            "host": False,
            "objects": [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/CircleBuffer.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/MWCriticalSection_gc.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/gdev_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/dispatch.c"),
                Object(MatchingFor("RVL_2008_01"), "MetroTRK/exception.s"),
                Object(NonMatching, "MetroTRK/dolphin_trk.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/dolphin_trk_glue.c"),
                Object(MatchingFor("RVL_2007_06", "RVL_2008_01", "RVL_2008_12"), "MetroTRK/flush_cache.c"),
                Object(MatchingFor("RVL_2007_06", "RVL_2008_01", "RVL_2008_12"), "MetroTRK/main_TRK.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/mainloop.c"),
                Object(NonMatching, "MetroTRK/mem_TRK.c"),
                Object(MatchingFor("RVL_2007_06", "RVL_2008_01", "RVL_2008_12"), "MetroTRK/mpc_7xx_603e.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/msg.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/msgbuf.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/msghndlr.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/Export/mslsupp.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/notify.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/nubevent.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/nubinit.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/serpoll.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/string_TRK.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/support.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/Os/targcont.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/Os/target_options.c"),
                Object(NonMatching, "MetroTRK/targimpl.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "MetroTRK/targsupp.c"),
            ],
        },
        {
            "lib": "Runtime.PPCEABI.H",
            "src_dir": src_dir,
            "mw_version": runtime_mw_version,
            "shift_jis": NOT_SJIS,
            "cflags": [
                *cflags_runtime,
                *flags_if(not is_prime, "-RTTI on", "-str nopool"),
            ],
            "progress_category": "sdk",
            "objects": [
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2007_06", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "Runtime/__va_arg.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2007_06", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "Runtime/global_destructor_chain.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "Runtime/CPlusLibPPC.cpp",
                ),
                Object(
                    MatchingFor("DOLPHIN_2004_04", "PROTO"),
                    "Runtime/New.cp",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "Runtime/NMWException.cp",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2007_06", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "Runtime/ptmf.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "Runtime/runtime.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2007_06", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "Runtime/__init_cpp_exceptions.cpp",
                ),
                Object(
                    MatchingFor(
                        "DOLPHIN_2002_06",
                        "DOLPHIN_2002_09",
                        "DOLPHIN_2002_11",
                        "DOLPHIN_2003_02",
                        "DOLPHIN_2004_04",
                        "RVL_2008_01",
                        "RVL_2008_12",
                        "PROTO",
                    ),
                    "Runtime/Gecko_ExceptionPPC.cp",
                    extab_padding=[0x02, 0x55] if not is_prime else None,
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "Runtime/__mem.c",
                ),
                *([Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "Runtime/strlen.c")] if is_wii else []),
            ],
        },
        {
            "lib": "MSL_C.PPCEABI.bare.H",
            "src_dir": src_dir,
            "mw_version": runtime_mw_version,
            "shift_jis": NOT_SJIS,
            "cflags": cflags_msl,
            "progress_category": "sdk",
            "host": False,
            "objects": [
                Object(
                    MatchingFor(*GC_VERSIONS),
                    "Runtime/abort_exit.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "Runtime/alloc.c"),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/errno.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "Runtime/ansi_files.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "Runtime/ansi_fp.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/arith.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/buffer_io.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS),
                    "Runtime/critical_regions.gamecube.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/ctype.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "Runtime/locale.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/direct_io.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/file_io.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS),
                    "Runtime/FILE_POS.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/mbstring.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/mem.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2007_06", "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/mem_funcs.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/misc_io.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "Runtime/printf.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/qsort.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/rand.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/float.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/sscanf.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS),
                    "Runtime/signal.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/string.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "Runtime/strtold.c"),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "Runtime/strtoul.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/wchar_io.c",
                ),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "Runtime/wstring.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "Runtime/wctype.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/uart_console_io.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS),
                    "Runtime/e_acos.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS),
                    "Runtime/e_asin.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/e_atan2.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/e_fmod.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/e_log.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/e_log10.c",
                ),
                Object(MatchingFor(*GC_VERSIONS), "Runtime/e_pow.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/e_rem_pio2.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/k_cos.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/k_rem_pio2.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/k_sin.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/k_tan.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/s_atan.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_copysign.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_cos.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_floor.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_frexp.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_ldexp.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_modf.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/s_sin.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/s_tan.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/w_acos.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/w_asin.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/w_atan2.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/w_fmod.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/w_log10.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/w_pow.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06"),
                    "Runtime/e_sqrt.c",
                ),
                Object(MatchingFor(*GC_VERSIONS), "Runtime/math_ppc.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12"),
                    "Runtime/w_sqrt.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "Runtime/e_exp.c"),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "Runtime/s_nextafter.c"),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "Runtime/w_exp.c"),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "Runtime/w_log.c"),
            ],
        },
        DolphinLib(
            "dsp",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"), "dolphin/dsp/dsp.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO", "RVL_2007_06"),
                    "dolphin/dsp/dsp_debug.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"), "dolphin/dsp/dsp_task.c"
                ),
            ],
        ),
        DolphinLib(
            "dtk",
            [
                Object(MatchingFor(*GC_VERSIONS), "dolphin/dtk.c"),
            ],
        ),
        DolphinLib(
            "dvd",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/dvd/dvdlow.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/dvd/dvdfs.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/dvd/dvd.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/dvd/dvdqueue.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/dvd/dvderror.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "dolphin/dvd/dvdidutils.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/dvd/dvdfatal.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/dvd/fstload.c"),
            ],
            gc_only=True,
        ),
        DolphinLib(
            "gba",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBA.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBAGetProcessStatus.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBAJoyBoot.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBAKey.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBARead.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBAWrite.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/GBA/GBAXfer.c"),
            ],
        ),
        RevolutionLib(
            "dvd",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/dvd/dvdfs.c"),
                Object(EquivalentFor("DOLPHIN_2004_04"), "revolution/dvd/dvd.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/dvd/dvdqueue.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/dvd/dvderror.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/dvd/dvdidutils.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/dvd/dvdFatal.c"),
                Object(EquivalentFor("DOLPHIN_2004_04"), "revolution/dvd/dvdDeviceError.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/dvd/dvd_broadway.c"),
            ],
        ),
        RevolutionLib(
            "NdevExi2AD",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/NdevExi2AD/DebuggerDriver.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/NdevExi2AD/exi2.c"),
            ],
        ),
        RevolutionLib(
            "os",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSUtf.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSIpc.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/os/OSStateTM.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSPlayRecord.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSStateFlags.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSNet.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSNandbootInfo.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/os/OSPlayTime.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/os/OSLaunch.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/os/OSFont.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/os/OSExec.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/os/OSReset.c"),
                Object(MatchingFor("RVL_2007_06", "RVL_2008_01", "RVL_2008_12"), "revolution/os/OSLink.c"),
            ],
        ),
        RevolutionLib(
            "kpad",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/kpad/KPAD.c"),
            ],
        ),
        RevolutionLib(
            "wpad",
            [
                Object(
                    MatchingFor("RVL_2008_01"),
                    "revolution/wpad/WPAD.c",
                    extra_cflags=FP_SOFT,
                ),
                Object(MatchingFor("RVL_2008_01"), "revolution/wpad/WPADHIDParser.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/wpad/WPADMem.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/wpad/WPADEncrypt.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/wpad/debug_msg.c"),
            ],
        ),
        RevolutionLib(
            "fs",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/fs/fs.c"),
            ],
        ),
        RevolutionLib(
            "euart",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/euart/euart.c"),
            ],
        ),
        RevolutionLib(
            "ipc",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ipc/ipcMain.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ipc/ipcclt.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/ipc/memory.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ipc/ipcProfile.c"),
            ],
        ),
        RevolutionLib(
            "nand",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nand/nand.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nand/NANDOpenClose.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nand/NANDCore.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nand/NANDSecret.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nand/NANDCheck.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nand/NANDLogging.c"),
            ],
        ),
        RevolutionLib(
            "bte",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/gki_buffer.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/gki_time.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/gki_ppc.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/hcisu_h2.c"),
                Object(
                    MatchingFor("RVL_2008_01", "RVL_2008_12"),
                    "revolution/bte/uusb_ppc.c",
                    mw_version="GC/3.0a5.2",
                ),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_dm_cfg.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_hh_cfg.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_sys_cfg.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bte_hcisu.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/bte_init.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bte_logmsg.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bte_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btu_task1.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bd.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/bta_sys_conn.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_sys_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/ptim.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/utl.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_dm_act.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_dm_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_dm_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_dm_pm.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_hh_act.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_hh_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_hh_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/bta_hh_utils.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_acl.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/btm_dev.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_devctl.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_discovery.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_inq.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_pm.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_sco.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btm_sec.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btu_hcif.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/btu_init.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/wbt_ext.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/bte/gap_api.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/bte/gap_conn.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/bte/gap_utils.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/hcicmds.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/hidd_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/hidd_conn.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/hidd_mgmt.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/hidd_pm.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/hidh_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/hidh_conn.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/l2c_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/l2c_csm.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/l2c_link.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/l2c_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/l2c_utils.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/port_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/port_rfc.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/port_utils.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/rfc_l2cap_if.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/rfc_mx_fsm.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/rfc_port_fsm.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/rfc_port_if.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/rfc_ts_frames.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/rfc_utils.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/sdp_api.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/sdp_db.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/sdp_discovery.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/bte/sdp_main.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/sdp_server.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/bte/sdp_utils.c"),
            ],
            extra_cflags=BTE_CFLAGS,
        ),
        RevolutionLib(
            "wud",
            [
                Object(
                    MatchingFor("RVL_2008_01"),
                    "revolution/wud/WUD.c",
                    extra_cflags=FP_SOFT,
                ),
                Object(MatchingFor("RVL_2008_01"), "revolution/wud/WUDHidHost.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/wud/debug_msg.c"),
            ],
        ),
        RevolutionLib(
            "usb",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/usb/usb.c"),
            ],
        ),
        RevolutionLib(
            "mem",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/mem/mem_heapCommon.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/mem/mem_expHeap.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/mem/mem_list.c"),
            ],
        ),
        RevolutionLib(
            "sc",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/sc/scsystem.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/sc/scapi.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/sc/scapi_prdinfo.c"),
            ],
        ),
        RevolutionLib(
            "ai",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/ai/ai.c"),
            ],
        ),
        RevolutionLib(
            "ax",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/ax/AX.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ax/AXAlloc.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ax/AXAux.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/ax/AXCL.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ax/AXOut.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/ax/AXSPB.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ax/AXVPB.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/ax/AXComp.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/ax/DSPCode.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/ax/AXProf.c"),
            ],
        ),
        RevolutionLib(
            "si",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/si/SIBios.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/si/SISamplingRate.c"),
            ],
        ),
        RevolutionLib(
            "arc",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/arc/arc.c"),
            ],
        ),
        RevolutionLib(
            "tpl",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/tpl/TPL.c"),
            ],
        ),
        RevolutionLib(
            "nwc24",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/nwc24/NWC24StdAPI.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24FileAPI.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24Config.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nwc24/NWC24Utils.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24Manage.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24MsgObj.c"),
                Object(EquivalentFor("DOLPHIN_2004_04"), "revolution/nwc24/NWC24MBoxCtrl.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nwc24/NWC24Mime.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24Parser.c"),
                Object(EquivalentFor("DOLPHIN_2004_04"), "revolution/nwc24/NWC24MsgCommit.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24Schedule.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/nwc24/NWC24DateParser.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24FriendList.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24SecretFList.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nwc24/NWC24Time.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/nwc24/NWC24Ipc.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24Download.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/nwc24/NWC24System.c"),
            ],
            extra_cflags=["-inline auto,level=3"],
        ),
        RevolutionLib(
            "vf",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_clib.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_code.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_service.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_str.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_w_clib.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_driver.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pdm_bpb.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/vf/pdm_disk.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/vf/pdm_partition.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pdm_mbr.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pdm_dskmng.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_cache.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_cluster.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_dir.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_entry.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_entry_iterator.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_fat.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fat12.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fat16.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fat32.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_fatfs.c"),
                Object(
                    EquivalentFor("DOLPHIN_2004_04"),
                    "revolution/vf/pf_file.c",
                    extra_cflags=FP_SOFT,
                ),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_path.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_sector.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_volume.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_cp932.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_api_util.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_attach.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_detach.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_errnum.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fclose.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_finfo.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fopen.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fread.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fseek.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_fwrite.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_getdev.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_init_prfile2.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_remove.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12", "RVL_2007_06"), "revolution/vf/pf_unmount.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_filelock.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/pf_system.c"),
                Object(
                    MatchingFor("RVL_2008_01"),
                    "revolution/vf/d_vf.c",
                    extra_cflags=FP_SOFT,
                ),
                Object(
                    MatchingFor("RVL_2008_01"),
                    "revolution/vf/d_vf_sys.c",
                    extra_cflags=FP_SOFT,
                ),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/d_hash.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/vf/d_time.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/d_common.c"),
                Object(
                    MatchingFor("RVL_2008_01"),
                    "revolution/vf/nand_drv.c",
                    extra_cflags=FP_SOFT,
                ),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/vf/sd_drv.c"),
            ],
            extra_cflags=["-inline auto,level=3"],
        ),
        RevolutionLib(
            "wenc",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/wenc/wenc.c"),
            ],
        ),
        RevolutionLib(
            "rso",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/rso/RSOLink.c"),
            ],
        ),
        RevolutionLib(
            "odh",
            [
                Object(EquivalentFor("DOLPHIN_2004_04"), "revolution/odh/odh.cpp"),
            ],
        ),
        RevolutionLib(
            "net",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/net/nettime.c"),
                Object(MatchingFor("RVL_2008_01"), "revolution/net/NETVersion.c"),
            ],
        ),
        RevolutionLib(
            "esp",
            [
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/esp/esp.c"),
            ],
        ),
        DolphinLib(
            "exi",
            [
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"),
                    "dolphin/exi/EXIBios.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/exi/EXIUart.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/exi/EXIUart.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2008_12"), "revolution/exi/EXICommon.c"),
            ],
        ),
        DolphinLib(
            "gx",
            [
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/gx/GXInit.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"),
                    "dolphin/gx/GXFifo.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/gx/GXAttr.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/gx/GXMisc.c"),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/gx/GXGeometry.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"),
                    "dolphin/gx/GXFrameBuf.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/gx/GXLight.c",
                    extra_cflags=FP_CONTRACT_OFF,
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/gx/GXTexture.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"), "dolphin/gx/GXBump.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"), "dolphin/gx/GXTev.c"),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"),
                    "dolphin/gx/GXPixel.c",
                    extra_cflags=FP_CONTRACT_OFF,
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "RVL_2007_06", "PROTO"),
                    "dolphin/gx/GXDisplayList.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/gx/GXTransform.c",
                    extra_cflags=[*IPA_FILE, *FP_CONTRACT_OFF],
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/gx/GXPerf.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/gx/GXStubs.c"),
            ],
        ),
        DolphinLib(
            "mtx",
            [
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO") or EquivalentFor("DOLPHIN_2002_06"),
                    "dolphin/mtx/mtx.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "RVL_2007_06", "PROTO"),
                    "dolphin/mtx/mtxvec.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/mtx/mtx44.c",
                ),
                Object(NonMatching, "dolphin/mtx/mtxstack.c"),
                Object(NonMatching, "dolphin/mtx/mtx44vec.c"),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01"), "dolphin/mtx/vec.c"),
                Object(
                    MatchingFor("DOLPHIN_2004_04") or EquivalentFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "RVL_2008_01"),
                    "dolphin/mtx/quat.c",
                ),
                Object(MatchingFor("DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "RVL_2008_01", "RVL_2008_12"), "dolphin/mtx/psmtx.c"),
            ],
            cflags=cflags_fp_contract_off,
        ),
        DolphinLib(
            "pad",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "dolphin/pad/PadClamp.c"),
                # Only the Corruption prototype's splits name these so far.
                Object(MatchingFor("PROTO"), "dolphin/pad/PadFallback.c"),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01"),
                    "dolphin/pad/Pad.c",
                    extra_cflags=CHAR_UNSIGNED,
                ),
            ],
        ),
        DolphinLib(
            "vi",
            [
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"),
                    "dolphin/vi/vi.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(
                    MatchingFor("RVL_2008_01"),
                    "dolphin/vi/i2c.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(MatchingFor("RVL_2008_01"), "dolphin/vi/vi3in1.c"),
            ],
        ),
        DolphinLib(
            "ai",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/ai.c"),
            ],
        ),
        DolphinLib(
            "si",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/si/SIBios.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/si/SISamplingRate.c"),
            ],
        ),
        DolphinLib(
            "thp",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/thp/THPDec.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/thp/THPAudio.c"),
            ],
            gc_only=True,
        ),
        RevolutionLib(
            "thp",
            [
                Object(MatchingFor("RVL_2008_01"), "revolution/thp/THPDec.c"),
                Object(MatchingFor("RVL_2008_01", "RVL_2007_06"), "revolution/thp/THPAudio.c"),
            ],
        ),
        DolphinLib(
            "ar",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/ar/ar.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/ar/arq.c"),
            ],
        ),
        DolphinLib(
            "card",
            [
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/card/CARDBios.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/card/CARDUnlock.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/card/CARDRdwr.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "dolphin/card/CARDBlock.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/card/CARDDir.c"),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"),
                    "dolphin/card/CARDCheck.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"),
                    "dolphin/card/CARDMount.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"),
                    "dolphin/card/CARDFormat.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/card/CARDOpen.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "dolphin/card/CARDCreate.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/card/CARDRead.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "dolphin/card/CARDWrite.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "PROTO"),
                    "dolphin/card/CARDDelete.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/card/CARDStat.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "PROTO"), "dolphin/card/CARDNet.c"),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2003_02", "DOLPHIN_2004_04"), "dolphin/card/CARDRename.c"),
                Object(MatchingFor("DOLPHIN_2004_04"), "dolphin/card/CARDStatEx.c"),
                Object(MatchingFor("DOLPHIN_2004_04"), "dolphin/card/CARDRaw.c"),
                Object(MatchingFor("DOLPHIN_2004_04"), "dolphin/card/CARDErase.c"),
                Object(MatchingFor("DOLPHIN_2004_04"), "dolphin/card/CARDProgram.c"),
            ],
        ),
        DolphinLib(
            "base",
            [
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/PPCArch.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"), "dolphin/db.c"),
            ],
        ),
        DolphinLib(
            "os",
            [
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"),
                    "dolphin/os/OS.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"),
                    "dolphin/os/OSAlarm.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "PROTO"),
                    "dolphin/os/OSArena.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSAudioSystem.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"), "dolphin/os/OSCache.c"
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSContext.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSError.c",
                ),
                Object(MatchingFor("DOLPHIN_2004_04", "PROTO"), "dolphin/os/OSExec.c"),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"), "dolphin/os/OSFatal.c"
                ),
                Object(
                    MatchingFor(
                        "DOLPHIN_2002_06", "DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02",
                        "DOLPHIN_2004_04_OS_APR", "DOLPHIN_2004_04", "PROTO",
                    ),
                    "dolphin/os/OSFont.c",
                    extra_cflags=CHAR_UNSIGNED,
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSInterrupt.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/os/OSLink.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "PROTO"),
                    "dolphin/os/OSMemory.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSMutex.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSReboot.c",
                ),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/os/OSReset.c"),
                Object(MatchingFor(*GC_VERSIONS, "PROTO"), "dolphin/os/OSResetSW.c"),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSRtc.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "PROTO", "RVL_2007_06"),
                    "dolphin/os/OSSync.c",
                ),
                Object(
                    MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02", "DOLPHIN_2004_04", "RVL_2008_01", "PROTO"),
                    "dolphin/os/OSThread.c",
                    extra_cflags=IPA_FILE,
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/OSTime.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/__start.c",
                ),
                Object(
                    MatchingFor(*GC_VERSIONS, "RVL_2008_01", "RVL_2008_12", "PROTO"),
                    "dolphin/os/__ppc_eabi_init.cpp",
                ),
                Object(MatchingFor("DOLPHIN_2002_09", "DOLPHIN_2002_11", "DOLPHIN_2003_02"), "dolphin/os/OSMessage.c"),
                # Only the Corruption prototype's splits name these so far.
                Object(MatchingFor("PROTO"), "dolphin/os/OSAlloc.c"),
                Object(MatchingFor("PROTO"), "dolphin/os/OSSem.c"),
            ],
            cflags=[*cflags_dolphin, *flags_if(prototype, "-DSDK_USE_METROTRK_BBA")],
        ),
        # Libraries that only the Corruption prototype has. Without splits naming them, no other
        # game builds them, so they are listed for every version but only built for Corruption.
        DolphinLib(
            "AMCStubs",
            [
                Object(MatchingFor("PROTO"), "dolphin/amcstubs/AmcExi2Stubs.c"),
            ],
        ),
        DolphinLib(
            "AX",
            [
                Object(MatchingFor("PROTO"), "dolphin/ax/AX.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXAlloc.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXAux.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXCL.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXOut.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXSPB.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXVPB.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXProf.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/AXComp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ax/DSPCode.c"),
            ],
        ),
        DolphinLib(
            "AXFX",
            [
                Object(MatchingFor("PROTO"), "dolphin/axfx/AXFXReverbHi.c"),
                Object(MatchingFor("PROTO"), "dolphin/axfx/AXFXReverbStd.c"),
                Object(MatchingFor("PROTO"), "dolphin/axfx/AXFXHooks.c"),
                Object(MatchingFor("PROTO"), "dolphin/axfx/AXFXReverbHiDpl2.c"),
            ],
        ),
        DolphinLib(
            "ETH",
            [
                Object(MatchingFor("PROTO"), "dolphin/eth/eth.c"),
                Object(MatchingFor("PROTO"), "dolphin/eth/ethsec.c"),
                Object(MatchingFor("PROTO"), "dolphin/eth/md5.c"),
                Object(MatchingFor("PROTO"), "dolphin/eth/base64.c"),
            ],
        ),
        DolphinLib(
            "HIO",
            [
                Object(MatchingFor("PROTO"), "dolphin/hio/hio.c"),
            ],
        ),
        DolphinLib(
            "IP",
            [
                Object(MatchingFor("PROTO"), "dolphin/ip/IPArp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPZero.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IP.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPDhcp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPDns.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPEther.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPFrag.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPIcmp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPIgmp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPOpt.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IFFifo.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IFRing.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPRoute.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPSocket.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPTcpUser.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPTcp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPTcpOutput.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPTcpTimeWait.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPTcpTimer.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPUdp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPPPP.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPChap.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPIpcp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPLcp.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPPap.c"),
                Object(MatchingFor("PROTO"), "dolphin/ip/IPPPPoE.c"),
            ],
            cflags=[*cflags_dolphin, *flags_if(prototype, "-DSDK_IP_VERSION=SDK_IP_VERSION_2003_09")],
        ),
        DolphinLib(
            "MCC",
            [
                Object(MatchingFor("PROTO"), "dolphin/mcc/mcc.c"),
                Object(MatchingFor("PROTO"), "dolphin/mcc/fio.c"),
                Object(MatchingFor("PROTO"), "dolphin/mcc/tty.c"),
            ],
        ),
        DolphinLib(
            "MIX",
            [
                Object(MatchingFor("PROTO"), "dolphin/mix/mix.c"),
            ],
        ),
        DolphinLib(
            "ODENotStub",
            [
                Object(MatchingFor("PROTO"), "dolphin/odenotstub/odenotstub.c"),
            ],
        ),
        DolphinLib(
            "OdemuExi2",
            [
                Object(MatchingFor("PROTO"), "dolphin/odemuexi2/DebuggerDriver.c"),
            ],
        ),
        DolphinLib(
            "Revolution",
            [
                Object(MatchingFor("PROTO"), "revolution/WPAD.c"),
                Object(MatchingFor("PROTO"), "revolution/KPAD.c"),
            ],
        ),
    ]

    # The June 2002 demo and the prototype both carry the full Dolphin debugger.
    if prototype or MatchingFor("DOLPHIN_2002_06"):
        libs = [lib for lib in libs if lib["lib"] not in ("MetroTRK", "TRK", "TRK_MINNOW_DOLPHIN")]
        libs += [
            {
                "lib": "TRK_MINNOW_DOLPHIN",
                "src_dir": src_dir,
                "mw_version": "GC/1.3.2",
                "cflags": [
                    *cflags_base,
                    "-char signed",
                    "-use_lmw_stmw on",
                    "-str reuse,readonly",
                    "-common off",
                    "-sdata 0",
                    "-sdata2 0",
                    "-sdatathreshold 0",
                    "-inline auto,deferred",
                    f"-i {sdk_dir}/include/TRK_MINNOW_DOLPHIN",
                ],
                "progress_category": "sdk",
                "objects": [
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/mainloop.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/nubevent.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/nubinit.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/msg.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/msgbuf.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/serpoll.c", extra_cflags=["-sdata 8", "-sdata2 8", "-sdatathreshold 8"]),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/usr_put.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/dispatch.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/msghndlr.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/support.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/mutex_TRK.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/notify.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/flush_cache.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/mem_TRK.c"),
                    Object(MatchingFor("PROTO"), "MetroTRK/exception.s"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/targimpl.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/targsupp.s"),
                    Object(MatchingFor("DOLPHIN_2002_06", "PROTO"), "TRK_MINNOW_DOLPHIN/mpc_7xx_603e.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/dolphin_trk.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/main_TRK.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/dolphin_trk_glue.c"),
                    Object(MatchingFor("DOLPHIN_2002_06", "PROTO"), "TRK_MINNOW_DOLPHIN/targcont.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/target_options.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/mslsupp.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/udp_cc.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/ddh_cc.c", extra_cflags=["-sdata 8", "-sdata2 8", "-sdatathreshold 8"]),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/circle_buffer.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/gdev_cc.c", extra_cflags=["-sdata 8", "-sdata2 8", "-sdatathreshold 8"]),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/MWTrace.c"),
                    Object(MatchingFor("PROTO"), "TRK_MINNOW_DOLPHIN/critical_section.c"),
                ],
            },
        ]

    if prototype:
        libs = [lib for lib in libs if lib["lib"] != "MSL_C.PPCEABI.bare.H"]
        libs += [
            {
                "lib": "MSL_C.PPCEABI.bare.H",
                "src_dir": src_dir,
                "mw_version": runtime_mw_version,
                "cflags": cflags_msl,
                "progress_category": "sdk",
                "objects": [
                    Object(MatchingFor("PROTO"), "Runtime/abort_exit.c"),
                    Object(MatchingFor("PROTO"), "Runtime/alloc.c"),
                    Object(MatchingFor("PROTO"), "Runtime/errno.c"),
                    Object(MatchingFor("PROTO"), "Runtime/ansi_files.c"),
                    Object(MatchingFor("PROTO"), "Runtime/ansi_fp.c"),
                    Object(MatchingFor("PROTO"), "Runtime/arith.c"),
                    Object(MatchingFor("PROTO"), "Runtime/buffer_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/char_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/critical_regions.gamecube.c"),
                    Object(MatchingFor("PROTO"), "Runtime/ctype.c"),
                    Object(MatchingFor("PROTO"), "Runtime/locale.c"),
                    Object(MatchingFor("PROTO"), "Runtime/direct_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/file_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/FILE_POS.c"),
                    Object(MatchingFor("PROTO"), "Runtime/mbstring.c"),
                    Object(MatchingFor("PROTO"), "Runtime/mem.c"),
                    Object(MatchingFor("PROTO"), "Runtime/mem_funcs.c"),
                    Object(MatchingFor("PROTO"), "Runtime/misc_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/printf.c"),
                    Object(MatchingFor("PROTO"), "Runtime/qsort.c"),
                    Object(MatchingFor("PROTO"), "Runtime/rand.c"),
                    Object(MatchingFor("PROTO"), "Runtime/sscanf.c"),
                    Object(MatchingFor("PROTO"), "Runtime/signal.c"),
                    Object(MatchingFor("PROTO"), "Runtime/string.c"),
                    Object(MatchingFor("PROTO"), "Runtime/float.c"),
                    Object(MatchingFor("PROTO"), "Runtime/strtold.c"),
                    Object(MatchingFor("PROTO"), "Runtime/strtoul.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wstrtold.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wstrtoul.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wctype.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wmem.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wprintf.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wscanf.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wstring.c"),
                    Object(MatchingFor("PROTO"), "Runtime/wchar_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/uart_console_io.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_acos.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_asin.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_atan2.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_exp.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_fmod.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_log.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_log10.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_pow.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_rem_pio2.c"),
                    Object(MatchingFor("PROTO"), "Runtime/k_cos.c"),
                    Object(MatchingFor("PROTO"), "Runtime/k_rem_pio2.c"),
                    Object(MatchingFor("PROTO"), "Runtime/k_sin.c"),
                    Object(MatchingFor("PROTO"), "Runtime/k_tan.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_atan.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_ceil.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_copysign.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_cos.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_floor.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_frexp.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_ldexp.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_modf.c"),
                    Object(NonMatching, "Runtime/s_nextafter.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_rint.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_sin.c"),
                    Object(MatchingFor("PROTO"), "Runtime/s_tan.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_acos.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_asin.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_atan2.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_exp.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_fmod.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_log.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_log10.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_pow.c"),
                    Object(MatchingFor("PROTO"), "Runtime/e_sqrt.c"),
                    Object(MatchingFor("PROTO"), "Runtime/math_ppc.c"),
                    Object(MatchingFor("PROTO"), "Runtime/w_sqrt.c"),
                    Object(MatchingFor("PROTO"), "Runtime/stricmp.c"),
                ],
            },
        ]

    return libs
