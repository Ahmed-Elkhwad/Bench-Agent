# Lab instruments

> Source of truth for the real bench. Coding agents: read this before writing any `VisaBackend` / driver code
> (Week 5). Values marked **(verify)** come from datasheets or memory and must be checked on the actual unit.
> Photos → `docs/lab/photos/`. Programming manuals (PDF) → `docs/lab/manuals/` (git-ignored).

**Status (2026-11-18):** model families identified from the owner's product links; exact model numbers not yet
confirmed from the instrument labels. All four are Keysight, all speak SCPI (IEEE-488.2), all have USB + LAN.
Power supply identified 2026-11-18 as a likely EDU36311A.

---

## 1. Digital multimeter (role: `Meter`)
- **Brand + model:** Keysight **EDU34450A** (most likely) **or 34450A** — both are on the "Essential Benchtop DMMs"
  page and look almost identical. **(verify: read the label; "EDU" prefix or not)**
- **Type:** 5½-digit, dual display, up to ~110 readings/s.
- **Remote interfaces (EDU34450A):** rear USB-B (device) + LAN. Front USB-A is only for flash drives.
  The plain 34450A has a different rear panel (no LAN as far as I know) **(verify if it's a 34450A)**.
- **Language:** SCPI-1994.0 + IEEE-488.2 (`*IDN?`, `*RST`, `*CLS`, `*OPC?`). Example commands: `CONF:VOLT:DC`,
  `MEAS:VOLT:DC?`, `READ?`.
- **Manuals:** [EDU34450A User's Guide (includes SCPI reference)](https://www.keysight.com/us/en/assets/9921-01392/user-manuals/EDU34450A-Digital-Multimeter-Users-Guide.pdf),
  [Data sheet](https://www.keysight.com/us/en/assets/3121-1002/data-sheets/EDU34450A-5-5-Digit-Dual-Display-Digital-Multimeter.pdf)
- **Limits:** CAT-rated inputs up to 1 kV / 3 A **(verify)** — far above anything our boards use.
- **Project notes:**
  - One measurement at a time between two test leads. It cannot choose a node by itself → on real boards
    `measure_voltage(node)` means "ask the human to put the red lead on `node`" (human-in-the-loop probe mode).
  - `measure_current` needs the circuit broken and the meter in series (and the leads in the current jack).
    Treat it as unavailable on real boards unless the board has a jumper for it.

## 2. Oscilloscope (role: `Scope`)
- **Brand + model:** Keysight **DSOX1202A** (InfiniiVision 1200 X-Series), 2 analog channels, 70 MHz
  (software-upgradeable to 100/200 MHz), 2 GSa/s. **(verify: "A" vs "G"; a DSOX1202G has a built-in WaveGen)**
- **Remote interfaces:** rear USB 2.0 device port + LAN, both always active. LAN set up from the front panel:
  Utility → I/O → Configure.
- **Language:** SCPI (Keysight InfiniiVision command set) + IEEE-488.2. Example: `:WAVeform:DATA?`, `:DIGitize`.
- **Manuals:** [Programmer's Guide (1200 X-Series)](https://www.keysight.com/lv/en/assets/9018-07747/programming-guides/9018-07747.pdf)
- **Project notes:** 2 channels → at most 2 nodes captured at once. Probes are placed by the human, same as the DMM.

## 3. Waveform / function generator (role: none yet — see Open questions)
- **Brand + model:** Keysight **EDU33210 series**: **EDU33211A** (1 channel) or **EDU33212A** (2 channels), 20 MHz.
  **(verify: label, and number of output channels)**
- **Remote interfaces:** USB + LAN. SCPI, IVI driver, web browser, BenchVue.
- **Output:** fixed 50 Ω output impedance. Amplitude ~1 mVpp–10 Vpp into 50 Ω (double into high-Z), DC offset
  ~±5 V into 50 Ω **(verify in the data sheet)**. Set the instrument's "load" setting to High-Z when driving a
  circuit, or the displayed amplitude will be wrong by 2×.
- **Manuals:** [Programming Guide](https://physicslabs.colorado.edu/courses/phys-3330/resources/manuals-and-data-sheets/man-EDU33210-Keysight-Arbitrary-Waveform-Generator-Programming-Guide.pdf),
  [User's Guide](https://www.keysight.com/tr/en/assets/9921-01386/user-manuals/EDU33210-Series-Trueform-Arbitrary-Waveform-Generator-Users-Guide.pdf),
  [Data sheet](https://www.keysight.com/gb/en/assets/3121-1004/data-sheets/EDU33210-Series-20-MHz-Function-Arbitrary-Waveform-Generators.pdf)
- **Project notes:** it is **not** a power supply: 50 Ω output and a few tens of mA at most, so it can't power the
  LED driver or regulator boards properly. Useful later for AC tests (e.g. the RC filter's frequency response).

## 4. DC power supply (role: `PowerSupply`)
- **Brand + model:** Keysight **EDU36311A** (Smart Bench Essentials), triple output, 90 W total.
  **(verify: label — owner thinks this is the one)**
- **Channels (electrically isolated):**
  | Channel | Max V | Max A |
  |---|---|---|
  | CH1 | 6 V | 5 A |
  | CH2 | 30 V | 1 A |
  | CH3 | 30 V | 1 A |
- **Built-in protection:** OVP (over-voltage), OCP (over-current), OTP (over-temperature). Settling time 80 ms
  after a voltage change (wait before measuring). Programming accuracy ≈ 0.1% + 5 mV.
- **Remote interfaces:** USB + LAN. SCPI + IEEE-488.2 **(verify command set in the User's Guide)**.
- **Manuals:** [Data sheet](https://www.keysight.com/us/en/assets/3121-1003/data-sheets/EDU36311A-Triple-Output-Bench-Power-Supply.pdf),
  [User's Guide](https://media.distrelec.com/Web/Downloads/_m/an/EDU36311A_mul_man.pdf)
- **Project notes:**
  - One `PowerSupply` object = **one output channel**. The bench config says which channel (e.g. "EDU36311A CH2"),
    so the `PowerSupply` interface needs no channel argument (D-013, proposed).
  - The channels are **isolated**: each channel's black (−) terminal must be wired to the board's ground, or that
    channel floats and readings are meaningless.
  - The instrument's own OVP/OCP is a useful *second* layer. It does **not** replace the software caps in the
    protected `safety/` layer (written by hand by the owner in Week 5).
  - Proposed channel map for our circuits (decide in Week 5): main supply on **CH2**, second source on **CH3**.
    Both reach the 12 V that `regulator` / `opamp_noninv` need; CH1 tops out at 6 V. Damage protection comes
    from the current limit set by `safety/`, not from which channel is used.
    | Circuit | Main supply | Second source |
    |---|---|---|
    | divider, rc_filter | 5 V | — |
    | led_driver | 5 V (V1) | 3.3 V (VCTL) |
    | regulator | 12 V | — |
    | opamp_noninv | 12 V (V1) | 1 V (VSIG) |

---

## Open questions (owner)
1. ~~Is there a DC power supply?~~ → likely EDU36311A (2026-11-18).
2. Exact model numbers from the labels (DMM: EDU34450A vs 34450A; scope: DSOX1202A vs G; generator: 33211A vs
   33212A; supply: EDU36311A).
3. Shared with other people? (Can we leave them connected and configured?)
4. Connection plan from the Mac: LAN needs either the lab network (IT may block it) or a direct Ethernet cable /
   small switch. USB needs a USB-TMC driver stack. Decide in Week 4 with `*IDN?` tests.

## Design implications (for Claude / coding agents)
- One brand + standard SCPI → drivers will be small and similar; IEEE-488.2 common commands are shared by all.
- The waveform generator is a 4th kind of box. It is **not** added as a role yet (agent tools are frozen, D-011);
  decide at Week 4/5 planning whether to add a `SignalSource` role.
- Real-board probing is human-in-the-loop for both DMM and scope until the Week 7 gantry.

---

## Connection check (end of Week 4)
| Instrument | Connection used | VISA address | `*IDN?` reply | Date |
|---|---|---|---|---|
| DMM |  |  |  |  |
| Scope |  |  |  |  |
| Generator |  |  |  |  |
| Supply |  |  |  |  |
