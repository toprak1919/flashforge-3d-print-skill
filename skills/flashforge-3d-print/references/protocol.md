# FlashForge TCP Protocol Reference (Port 8899)

All commands are sent as ASCII text with `\r\n` termination, prefixed with `~`.

## Connection & Control

| Command | Response | Description |
|---------|----------|-------------|
| `~M601 S1` | `Control Success V2.1.` | Take control of printer. Must be first command. |
| `~M602` | `Control Release.` | Release control |
| `~M115` | Machine info block | Get printer info: type, name, firmware, serial, build volume, MAC |
| `~M640` | `ok` | Klipper connect command (for Klipper-based printers like AD5M) |

## Status & Monitoring

| Command | Response | Description |
|---------|----------|-------------|
| `~M119` | Status block | Machine status, move mode, LED, current file |
| `~M105` | `T0:cur/tgt T1:cur/tgt B:cur/tgt` | Temperatures (nozzle, unused, bed) |
| `~M114` | `X:n Y:n Z:n A:n B:n` | Current position (A=right extruder, B=left) |
| `~M27` | `SD printing byte n/100` + `Layer: n` | Print progress |

### MachineStatus Values
- `READY` - Idle, ready for commands
- `BUILDING_FROM_SD` - Printing from internal storage
- `BUSY` - Processing (e.g., cancelling, cooling down)

### MoveMode Values
- `READY` - Idle
- `MOVING` - Executing movement commands
- `HOMING` - Running homing sequence
- `WAIT_ON_TOOL` - Waiting for temperature

## File Management

| Command | Response | Description |
|---------|----------|-------------|
| `~M28 <size> 0:/user/<name>` | `Writing to file: /data/<name>` | Start file upload (size in bytes) |
| `~M29` | `Done saving file.` | End file upload. **Wait 3 seconds after last data chunk before sending.** |
| `~M23 0:/user/<name>` | `File opened: <name> Size: <n>` | Select file for printing |
| `~M24` | `ok` | Start/resume print |
| `~M25` | `ok` | Pause print |
| `~M26` | `ok` | Cancel print |
| `~M661` | Binary file list | List files (response has binary separators) |
| `~M662 /data/<name>` | File data | Download file from printer |

### Upload Protocol Detail

```
1. ~M601 S1        (take control)
2. ~M28 <bytes> 0:/user/<filename>
3. <send raw file data in 4096-byte chunks>
4. sleep(3)         (critical: wait for flush)
5. ~M29             (finalize)
6. ~M23 0:/user/<filename>  (select)
7. ~M24             (start print)
```

## Temperature & Fan Control

| Command | Response | Description |
|---------|----------|-------------|
| `~M104 S<temp> T0` | `ok` | Set nozzle temperature (non-blocking) |
| `~M109 S<temp> T0` | `ok` | Set nozzle temp and wait |
| `~M140 S<temp>` | `ok` | Set bed temperature (non-blocking) |
| `~M190 S<temp>` | `ok` | Set bed temp and wait |
| `~M106 S<speed>` | `ok` | Set fan speed (0-255) |
| `~M107` | `ok` | Fan off |

## Motion Control

| Command | Response | Description |
|---------|----------|-------------|
| `~G28` | `ok` | Home all axes |
| `~G1 X<n> Y<n> Z<n> E<n> F<n>` | (silent) | Linear move. G1 moves don't return responses. |
| `~G90` | `ok` | Absolute positioning |
| `~G91` | `ok` | Relative positioning |
| `~G92 E<n>` | `ok` | Set extruder position |
| `~M82` | `ok` | Absolute extrusion |
| `~M83` | `ok` | Relative extrusion (**required for AD5M SD playback**) |
| `~M112` | `ok` | Emergency stop (may crash network service!) |
| `~M18` | `ok` | Disable steppers |

## Key Quirks

1. **M83 is mandatory for SD playback**: The AD5M's SD file parser deadlocks on M82 absolute extrusion G-code.
2. **3-second delay before M29**: Per OrcaSlicer source code analysis, wait 3 seconds after uploading all data before sending the save command.
3. **Center-origin coordinates**: AD5M uses -110,-110 to 110,110 (not 0,0 to 220,220).
4. **G1 moves are silent**: When streaming over TCP, G1 commands don't return responses. Use sendall() blocking time as flow control.
5. **M112 can crash networking**: Emergency stop may require a power cycle to restore network service.
6. **Control can fail**: `~M601 S1` returns "Control failed" if another client has control or printer is busy. This is non-fatal for many operations.
