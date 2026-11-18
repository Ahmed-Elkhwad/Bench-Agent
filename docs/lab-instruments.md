# Lab instruments

> Fill in one block per instrument. Unknown? Write `?` and move on. Photos of the front panel and the
> back label (model + serial sticker) go in `docs/lab/photos/`. Programming manuals (PDF) go in
> `docs/lab/manuals/` (git-ignored: they are large and copyrighted).

## How to find each field
- **Brand / model:** printed on the front panel (e.g. "RIGOL DP832").
- **Interfaces:** look at the back panel for: USB-B port (square-ish, "USB Device"), Ethernet (LAN), GPIB
  (wide 24-pin), RS-232 (9-pin D). USB-A ports (flat) are usually for memory sticks, not control.
- **SCPI?** Search "<model> programming guide". If a PDF with commands like `*IDN?` exists → yes.
- **Max V / I:** front-panel label or datasheet (per channel for supplies).
- **Shared?** Is it booked by other people? (Affects whether we can leave it connected.)

---

### Instrument 1
- Role: power supply / multimeter (DMM) / oscilloscope / other: 
- Brand + model: 
- Interfaces on the back (USB-B / LAN / GPIB / RS-232): 
- SCPI programming guide found (link): 
- Channels: 
- Max voltage / current (per channel): 
- Shared with others? 
- Photo filenames: 
- Notes: 

### Instrument 2
- Role: 
- Brand + model: 
- Interfaces on the back: 
- SCPI programming guide found (link): 
- Channels: 
- Max voltage / current: 
- Shared with others? 
- Photo filenames: 
- Notes: 

### Instrument 3
- Role: 
- Brand + model: 
- Interfaces on the back: 
- SCPI programming guide found (link): 
- Channels: 
- Max voltage / current: 
- Shared with others? 
- Photo filenames: 
- Notes: 

---

## Later (end of Week 4): connection check
For each instrument, record the answer to `*IDN?` (the instrument's self-identification) and which
connection worked:

| Instrument | Connection used | VISA address | `*IDN?` reply | Date |
|---|---|---|---|---|
|  |  |  |  |  |
