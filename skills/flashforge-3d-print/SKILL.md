---
name: flashforge-3d-print
description: "End-to-end 3D printing workflow for FlashForge printers (especially Adventurer 5M). Covers network printer discovery, G-code slicing with PrusaSlicer, G-code conversion for FlashForge/Klipper compatibility (M82 to M83 relative extrusion, center-origin coordinates), uploading files over the FlashForge TCP protocol (port 8899), starting and monitoring prints, and TCP streaming as a fallback. Use this skill whenever the user mentions: 3D printing, FlashForge, Adventurer 5M, AD5M, sending to printer, slicing STL files, G-code conversion, printer discovery, OctoPrint alternatives for FlashForge, or wants to print something on a networked 3D printer. Also trigger when the user has an STL file and wants to print it, or asks about FlashForge network protocol commands."
---

# FlashForge 3D Printing Workflow

This skill guides you through the complete workflow of discovering a FlashForge printer on the network, slicing a 3D model, converting the G-code for compatibility, and sending it to print.

## Overview

FlashForge printers (especially the Adventurer 5M and 5M Pro) run **Klipper firmware** internally but use a **custom TCP protocol on port 8899** for network communication. The most critical thing to know: these printers require **relative extrusion (M83)** and **center-origin coordinates**. Standard slicer output (Marlin/absolute extrusion) will cause the printer's SD file parser to silently deadlock.

## Step 1: Discover the Printer

FlashForge printers communicate on **TCP port 8899**. To find one on the network:

### Quick Discovery
```python
# Scan the local subnet for port 8899
for i in range(1, 255):
    ip = f"192.168.1.{i}"  # adjust subnet
    nc -z -w 1 {ip} 8899  # if open, it's likely FlashForge
```

### Router-Based Discovery (Fritz!Box)
If the user has a Fritz!Box router, query its TR-064 API on port 49000 to enumerate all hosts, then check MAC vendors. FlashForge printers use WiFi modules from Shenzhen-based manufacturers (e.g., MAC prefix 5C:8E:8B).

### UDP Discovery
FlashForge printers respond to UDP discovery:
```bash
echo -n "~M601 S1" | nc -u -w 2 <broadcast-ip> 19000
```
The response contains the machine name/serial.

### Verify with M115
Once you find the IP, confirm it's a FlashForge printer:
```bash
echo -e "~M115\r\n" | nc -w 2 <printer-ip> 8899
```
This returns: Machine Type, Machine Name, Firmware version, Serial, Build volume, Mac Address.

## Step 2: Slice the STL

Use **PrusaSlicer CLI** for automated slicing. Install via `brew install --cask prusaslicer` if needed.

### Critical AD5M Settings

The AD5M uses **center-origin** coordinates and **Klipper G-code flavor**:

```ini
gcode_flavor = klipper
use_relative_e_distances = 1
bed_shape = -110x-110,110x-110,110x110,-110x110
nozzle_diameter = 0.4
max_print_height = 220
```

### Slicing Command
```bash
"/Applications/PrusaSlicer.app/Contents/MacOS/PrusaSlicer" \
  --load profile.ini \
  --center 0,0 \
  --export-gcode \
  --output output.gcode \
  input.stl
```

### If the User Provides Print Settings
Map user settings to PrusaSlicer parameters:
- "Layer height" -> `--layer-height`
- "Walls" / "Perimeters" -> `--perimeters`
- "Infill" -> `--fill-density`
- "Nozzle temp" -> `--temperature` / `--first-layer-temperature`
- "Bed temp" -> `--bed-temperature` / `--first-layer-bed-temperature`
- "Speed" -> `--perimeter-speed`, `--infill-speed`
- "Fan" -> `--min-fan-speed`, `--max-fan-speed`
- "Supports" -> `--support-material` / `--no-support-material`

## Step 2.5: Ask About Speed Optimizations

After slicing (or before, if the user hasn't specified speeds), ALWAYS ask the user if they want speed optimizations. The AD5M is a high-speed Klipper printer capable of 300mm/s and 20,000mm/s² acceleration - most users underutilize it.

Present optimizations in two tiers:

### "Want me to optimize this for speed?"

**Big impact (offer these first):**

| Optimization | Default | Fast | Effect |
|---|---|---|---|
| Acceleration | 3000 mm/s² | 5000-10000 mm/s² | #1 hidden speed killer. Without high accel, the printer never reaches top speed on short moves. |
| Perimeter speed | 80 mm/s | 120-150 mm/s | AD5M handles this easily with input shaping |
| Infill speed | 90 mm/s | 200 mm/s | Infill quality doesn't matter visually |
| Travel speed | 150 mm/s | 250-300 mm/s | Less dead time between moves |
| Extrusion width | 0.45mm | 0.50mm | Fewer lines needed = fewer moves |
| Walls | 3 | 2 | 33% less perimeter time. Fine for non-structural prints. |

**Medium impact (mention if user wants maximum speed):**

| Optimization | Default | Fast | Effect |
|---|---|---|---|
| Layer height | 0.2mm | 0.24-0.28mm | 20-40% fewer layers. Max ~75% of nozzle diameter. |
| Infill pattern | Grid | Lines/Rectilinear | Grid does 2 directions per layer. Lines alternates = half the moves. |
| Top/bottom layers | 4 | 3 | Fewer solid layers, still closes cleanly |
| First layer speed | 30 mm/s | 40-50 mm/s | 30 is very conservative for PLA on AD5M |
| Skirt loops | 2 | 1 | Minor time save at start |

### Print-in-place models
For models with hinges, gears, or interlocking parts, warn the user that maximum speed may cause quality issues at joints. Suggest keeping outer perimeter speed moderate (100-120mm/s) and offer to patch flow rate in hinge/joint zones (reduce to 90% flow in clearance areas to prevent fusing).

### Speed profile presets
- **Quality**: 80mm/s perimeters, 90mm/s infill, 0.2mm layers (what we default to)
- **Balanced**: 120mm/s perimeters, 150mm/s infill, 0.2mm layers, 5000mm/s² accel
- **Fast**: 150mm/s perimeters, 200mm/s infill, 0.24mm layers, 8000mm/s² accel
- **Draft**: 150mm/s perimeters, 250mm/s infill, 0.28mm layers, 10000mm/s² accel

Always let the user choose. If they say "just print it" without mentioning speed, briefly ask: "The AD5M is a fast printer - want me to use balanced speed settings (~40% faster) or prioritize quality?"

## Step 3: Convert G-code for FlashForge

This is the most critical step. If the G-code was NOT sliced with Klipper flavor and relative extrusion, it MUST be converted. The AD5M's SD file parser **deadlocks** on Marlin-style absolute extrusion (M82).

Use `scripts/convert_gcode.py` to convert:
```bash
python3 <skill-path>/scripts/convert_gcode.py input.gcode output.gcode
```

The conversion script handles:
1. **M82 -> M83**: Converts absolute extrusion to relative
2. **E value conversion**: Recalculates all E values as deltas
3. **G92 E0 removal**: Not needed with relative extrusion
4. **Coordinate shift**: Shifts X/Y by -110 for center-origin (if needed)
5. **Start G-code**: Replaces with AD5M-compatible version

### How to Detect if Conversion is Needed
- If the file contains `M82` -> needs conversion
- If the file contains `G92 E0` followed by large absolute E values -> needs conversion
- If X/Y coordinates are all positive (0-220 range) -> needs coordinate shift
- If the file already has `M83` and coordinates centered around 0 -> no conversion needed

## Step 4: Upload and Print

### Upload Protocol
The FlashForge TCP protocol sequence for uploading:

```python
# 1. Connect to port 8899
# 2. Take control
send("~M601 S1")  # Response: "Control Success"

# 3. Start file transfer
send(f"~M28 {file_size} 0:/user/{filename}")  # Response: "Writing to file"

# 4. Send raw file data in 4096-byte chunks
sock.sendall(file_data)

# 5. Wait 3 seconds (critical! per OrcaSlicer protocol analysis)
time.sleep(3)

# 6. End transfer
send("~M29")  # Response: "Done saving file"

# 7. Select file
send(f"~M23 0:/user/{filename}")  # Response: "File selected"

# 8. Start print
send("~M24")  # Response: "ok"
```

Use `scripts/upload_and_print.py` for the complete upload workflow.

### Monitoring
After starting a print, monitor with:
- `~M119` - Machine status (READY, BUILDING_FROM_SD, BUSY)
- `~M105` - Temperatures (T0:current/target B:current/target)
- `~M27` - Print progress (byte percentage, layer count)
- `~M114` - Current position (X, Y, Z, A=extruder)

## Step 5: Troubleshooting

### Print Stalls at Same Position Every Time
**Cause**: G-code uses absolute extrusion (M82) instead of relative (M83).
**Fix**: Run the conversion script. This is the #1 issue with non-FlashPrint G-code.

### Printer Not Responding on Network
- Check port 8899: `nc -z -w 3 <ip> 8899`
- Try power cycling the printer
- Toggle WiFi off/on from the printer's touch screen
- Emergency stop (`~M112`) can crash the network service

### Upload Succeeds but Print Doesn't Start
- Wait 3 seconds before sending `~M29` after upload
- Use `~M23` to select, then `~M24` to start (both are needed)
- Check printer status with `~M119` - must be READY

### TCP Streaming as Fallback
If SD playback has issues, stream G-code directly over TCP. Each line is sent as a command with `~` prefix (e.g., `~G1 X100 Y50 E0.5`). Use `scripts/stream_print.py` for adaptive flow control that prevents buffer overflow.

Key streaming parameters:
- SO_SNDBUF = 32KB (small buffer for early backpressure)
- TCP_NODELAY = 1 (disable Nagle for accurate timing)
- Batch size: 5-15 lines with adaptive delay based on sendall() blocking time

## FlashForge TCP Protocol Reference

For the full command reference, read `references/protocol.md`.

Quick reference of essential commands:
| Command | Description |
|---------|-------------|
| `~M601 S1` | Take control of printer |
| `~M115` | Get printer info (type, firmware, serial) |
| `~M119` | Get status (MachineStatus, MoveMode, CurrentFile) |
| `~M105` | Get temperatures |
| `~M114` | Get position |
| `~M27` | Get print progress |
| `~M28 <size> 0:/user/<file>` | Start file upload |
| `~M29` | End file upload (wait 3s after data!) |
| `~M23 0:/user/<file>` | Select file for printing |
| `~M24` | Start/resume print |
| `~M25` | Pause print |
| `~M26` | Cancel print |
| `~M112` | Emergency stop |
| `~M661` | List files on printer |
| `~M104 S<temp> T0` | Set nozzle temperature |
| `~M140 S<temp>` | Set bed temperature |
| `~M106 S<speed>` | Set fan speed (0-255) |
