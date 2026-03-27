#!/usr/bin/env python3
"""
Post-process G-code to reduce flow rate around the print-in-place hinge zone.
This prevents the hinge gap from fusing shut during printing.

The hinge zone is identified from STL analysis as the narrow connection
between the two halves of the cable winder.
"""

import sys
import os

# Hinge zone in G-code coordinates (center-origin)
# STL hinge at X≈-55, converted: X≈-17 (±10mm zone)
HINGE_X_MIN = -27
HINGE_X_MAX = -7
FLOW_MULTIPLIER = 0.90  # 90% flow in hinge zone (10% reduction)


def patch_gcode(input_file, output_file):
    with open(input_file) as f:
        lines = f.readlines()

    output = []
    current_x = 0
    in_hinge_zone = False
    patches_applied = 0

    for line in lines:
        stripped = line.strip()

        if not stripped or stripped.startswith(';'):
            output.append(stripped)
            continue

        if stripped.startswith('G1') or stripped.startswith('G0'):
            parts = stripped.split()
            new_parts = []
            has_e = False
            e_idx = -1

            for j, p in enumerate(parts):
                if p.startswith('X'):
                    try:
                        current_x = float(p[1:])
                    except ValueError:
                        pass
                if p.startswith('E'):
                    has_e = True
                    e_idx = j
                new_parts.append(p)

            # Check if we're in the hinge zone
            in_hinge = HINGE_X_MIN <= current_x <= HINGE_X_MAX

            # Reduce E value if in hinge zone and this is an extrusion move
            if in_hinge and has_e and e_idx >= 0:
                try:
                    e_val = float(new_parts[e_idx][1:])
                    new_e = e_val * FLOW_MULTIPLIER
                    new_parts[e_idx] = f"E{new_e:.5f}"
                    patches_applied += 1
                except ValueError:
                    pass

            output.append(' '.join(new_parts))
        else:
            output.append(stripped)

    with open(output_file, 'w', newline='\n') as f:
        for line in output:
            f.write(line + '\n')

    return patches_applied


def main():
    input_file = "/Users/topraktarkandikici/Desktop/untitled folder 31/cable_winder_clean_ad5m.gcode"
    output_file = "/Users/topraktarkandikici/Desktop/untitled folder 31/cable_winder_hinge_patched.gcode"

    if len(sys.argv) >= 2:
        input_file = sys.argv[1]
    if len(sys.argv) >= 3:
        output_file = sys.argv[2]

    print(f"Input:  {input_file}")
    print(f"Output: {output_file}")
    print(f"Hinge zone: X = {HINGE_X_MIN} to {HINGE_X_MAX}")
    print(f"Flow in hinge: {FLOW_MULTIPLIER * 100:.0f}%")
    print()

    patches = patch_gcode(input_file, output_file)

    size = os.path.getsize(output_file)
    print(f"Patched {patches} extrusion moves in hinge zone")
    print(f"Output: {size} bytes ({size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
