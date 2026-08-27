#!/usr/bin/env python3
import re
import sys
from pathlib import Path
import csv

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

log_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('examples/get-started/hello_world/serial_log.txt')
out_png = Path('examples/get-started/hello_world/adc_signal.png')
out_csv = Path('examples/get-started/hello_world/adc_signal.csv')

if not log_path.exists():
    print('Log file not found:', log_path)
    sys.exit(1)

text = log_path.read_text(errors='ignore')
# Find all ADC raw values in order
vals = [int(m.group(1)) for m in re.finditer(r"ADC Raw Value:\s*(\d+)", text)]

if not vals:
    print('No ADC values found in log')
    sys.exit(1)

# sampling interval (s) — match firmware delay
dt = 0.2
times = [i * dt for i in range(len(vals))]

# convert ADC to voltage and distance using same formula as firmware
voltages = [(v / 4095.0) * 3.3 for v in vals]

def analog_to_distance_from_voltage(voltage, adc_raw):
    # handle no-detect similar to firmware
    if adc_raw < 50:
        return None
    if voltage <= 0.0:
        return None
    d = 27.86 / voltage
    d = d ** (1.0 / 1.15)
    return d

distances = [analog_to_distance_from_voltage(v, raw) for v, raw in zip(voltages, vals)]

# write CSV
with out_csv.open('w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['time_s','adc_raw','voltage_v','distance_cm'])
    for t, raw, v, d in zip(times, vals, voltages, distances):
        writer.writerow(["{:.3f}".format(t), raw, "{:.3f}".format(v), "{:.3f}".format(d) if d is not None else ''])

# plot
plt.figure(figsize=(10,4))
plt.plot(times, vals, label='ADC raw', marker='o', linestyle='-')
# secondary axis for distance
ax1 = plt.gca()
ax2 = ax1.twinx()
# prepare distances plot (None -> nan)
import math
dist_plot = [d if d is not None else math.nan for d in distances]
ax2.plot(times, dist_plot, label='Distance (cm)', color='orange', marker='x', linestyle='--')

ax1.set_xlabel('Time (s)')
ax1.set_ylabel('ADC raw (0-4095)')
ax2.set_ylabel('Distance (cm)')
plt.title('ADC Raw and Calculated Distance vs Time')
ax1.grid(True)

# legends
lines_1, labels_1 = ax1.get_legend_handles_labels()
lines_2, labels_2 = ax2.get_legend_handles_labels()
plt.legend(lines_1 + lines_2, labels_1 + labels_2, loc='upper right')

plt.tight_layout()
plt.savefig(out_png)
print('Saved', out_png, 'and', out_csv)
