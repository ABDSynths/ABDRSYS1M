# Roland SYSTEM-1m Firmware Architecture (Clean-Room RE Oracle)

## 1. Artifact & Evidence Identity
- **File**: `SYSTEM1M_UPD.BIN` (Official Roland SYSTEM-1m System Program Ver. 1.30)
- **Size**: `4,194,320` bytes (`0x400010`)
- **SHA-256**: `bbb9a39c55b8fb34bfba3c561892147aeb849305a097db66a3b78f90960bb540`
- **REA Byte-Entropy Evidence**: `ev_9136ca6274f6606a65776a62d55d68c3ac25aebfe0205e6596b220fa6a3d2c1f` (`file_entropy = 1.9658`)

## 2. Flash Partition Map & SoC Architecture (`ESC91` / `ESC2`)
The SYSTEM-1m runs on Roland's **ESC91 (`ESC2`)** SoC, combining two ARM Cortex/Thumb-2 control cores with a proprietary **ESC2 VLIW Audio DSP ASIC**:

| Offset | Tag / Build | Unpacked Size | Role |
| :--- | :--- | ---: | :--- |
| `0x000000` | `ESC91.010` | Boot header | Primary bootloader / vector table |
| `0x004000` | `ESC91.000` | Boot header | Fallback bootloader |
| `0x008000` | `SYSTEM-1:Updater` (`14-0303`) | `174,016` B (LZSS) | USB Mass-Storage / Flash updater |
| `0x030000` | `SYSTEM-1:Appli` (`16-1026` v1.30) | `731,536` B (LZSS) | Main ARM Core (HMI, MIDI, CC/SysEx, Preset DB, Jack Calib) |
| `0x130000` | `SYSTEM-1:Appli` (`16-1026` v1.30) | `377,420` B (LZSS) | Bridge ARM Core + `~210 KB` proprietary `ESC2` VLIW DSP ASIC microcode (`Appli_B + 0x19c00..0x4d000`) |

### Clean-Room Boundary (`GUIA_CREACION_SINTETIZADORES.md §4.8`)
- All 96 kHz sample-rate ACB oscillators, ZDF ladder integrators, crusher, delay, and reverb execute inside undocumented **ESC2 VLIW DSP ASIC microcode** (`driver\esc2_dsp_drv_init.cpp`), not ARM C++.
- Zero ROM bytes, lookup tables (`tblCurveA256`, `dbTbl`), or disassemblies are copied into `Source/Dsp/`. All C++20 DSP blocks use clean-room analytical mathematics calibrated against 96 kHz USB audio captures.

## 3. Complete 72-Parameter Internal Schema (`0x0160..0x01b7`)
- `0x0160..0x0166`: `LFO_WAVE`, `LFO_FADE`, `LFO_RATE`, `LFO_PITCH`, `LFO_FLT`, `LFO_AMP`, `LFO_TRIG`
- `0x0167..0x016b`: `OSC1_WAVE`, `OSC1_COLOR`, `OSC1_MOD`, `OSC1_RANGE`, `OSC1_CRS_MOD`
- `0x016c..0x0173`: `OSC2_WAVE`, `OSC2_COLOR`, `OSC2_MOD`, `OSC2_RANGE`, `OSC2_TUNE`, `OSC2_RING`, `OSC2_SYNC`, `OSC2_COARSE`
- `0x0174..0x0179`: `MIX_OSC1`, `MIX_OSC2`, `MIX_SUB_OSC`, `MIX_NOISE`, `MIX_OSC_TYPE`, `MIX_NOISE_TYPE`
- `0x017a..0x017c`: `PIT_ENV`, `PIT_ATK`, `PIT_DCY`
- `0x017d..0x0186`: `FLT_LPF`, `FLT_TYPE`, `FLT_RESO`, `FLT_HPF`, `FLT_ENV`, `FLT_ATK`, `FLT_DCY`, `FLT_SUS`, `FLT_REL`, `FLT_KEY`
- `0x0187..0x018a`: `AMP_ATK`, `AMP_DCY`, `AMP_SUS`, `AMP_REL`
- `0x018b..0x018f`: `AMP_TONE`, `CRUSHER`, `REVERB`, `DELAY`, `DELAY_TM`
- `0x0190..0x019f`: `PORTAMENTO`, `LEGATO`, `MONO`, `BEND_RANGE`, `MOD_ASGN` (`CTRL1..7`), `TEMPO_SYNC`, `MOD_ID1..3`, `MOD_PRM1..3`, `PAT_LEV` (`-19.8..+4.8 dB`), `PAT_LEV_SW`, `OSC1_EX`, `OSC2_EX`
- `0x01b0..0x01b7`: `INPUT_JACK_SW`, `ARP_SW`, `ARP_TYPE`, `ARP_STEP`, `SCAT_TYPE`, `SCAT_DEP`, `CTRL_OCT` (`KEY TRANSPOSE`), `CTRL_HOLD`

## 4. Dual MIDI CC Support (`Ver. 1.0` + `Ver. 1.2/1.3`) & EFX Topology
- **Ver. 1.2/1.3 Stepped Selectors**: `CC35` (LFO Wave), `CC46/61` (OSC1/2 Wave), `CC47/62` (OSC1/2 Range), `CC60/63` (OSC1/2 Color Mod).
- **Ver. 1.0 Legacy Selectors**: `CC25` (LFO Wave), `CC48` (OSC1 Wave), `CC49` (OSC1 Range), `CC51` (OSC1 Mod), `CC53` (OSC2 Wave), `CC54` (OSC2 Range), `CC57` (OSC2 Mod).
- **Performance CCs**: `CC1` (Modulation -> `MOD_ASGN` `CTRL1..7`), `CC10` (Panpot), `CC11` (Expression), `CC64/66/67` (Hold/Sostenuto).
- **EFX Sub-Blocks**:
  - `AMP TONE`: Dual-pivot `700 Hz / 800 Hz` tilt filter (`0(700Hz)..14(Flat)..17(800Hz)`).
  - `DELAY`: 3 modes (`0=SINGLE`, `1=PAN`, `2=STEREO`) + feedback `DELAY LPF` (`400..3000 Hz`).
  - `REVERB`: 5 modes (`0=Ambience`, `1=Room`, `2=Hall1`, `3=Hall2`, `4=Plate`) + `Pre-Delay` (`0..100 ms`), `HPF`, `LPF`, `Time`.
