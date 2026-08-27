#!/usr/bin/env python3
"""
Calibrate IR sensor model V = K * distance^(-n)
Input CSV: calibration_samples.csv with columns: target_distance_cm,adc_raw,esp_distance
Outputs: ir_fit_params.txt with K and n, and prints recommended C defines.
"""
import csv
import math
import numpy as np
from pathlib import Path

CSV = 'calibration_samples.csv'
VREF = 3.3
ADC_MAX = 4095.0

rows = []
with open(CSV, newline='') as f:
    r = csv.reader(f)
    header = next(r)
    for row in r:
        if not row: continue
        d = float(row[0])
        adc = float(row[1])
        if adc <= 0: continue
        v = (adc/ADC_MAX)*VREF
        rows.append((d, adc, v))

if not rows:
    print('No data in', CSV)
    raise SystemExit(1)

d = np.array([r[0] for r in rows])
v = np.array([r[2] for r in rows])

# Fit log(v) = log(K) - n*log(d) => log(v) = a + b*log(d) with b=-n
X = np.vstack([np.ones_like(d), np.log(d)]).T
y = np.log(v)
coeffs, *_ = np.linalg.lstsq(X, y, rcond=None)
a, b = coeffs
K = math.exp(a)
n = -b

print(f'Fitted K={K:.6f}, n={n:.6f}')

# Save parameters
out = Path('ir_fit_params.txt')
out.write_text(f'K={K:.6f}\nn={n:.6f}\nVREF={VREF}\nADC_MAX={ADC_MAX}\n')
print('Wrote', out)

# Optional: compute predicted distances and linear correction to true distance
pred = (K / v) ** (1.0 / n)
true = d
A, B = np.polyfit(pred, true, 1)
print(f'Linear correction: true ≈ A*pred + B -> A={A:.6f}, B={B:.6f}')
print('\nRecommended C defines:')
print(f'#define IR_K {K:.6ff}')
print(f'#define IR_N {n:.6ff}')
print(f'// Optional linear correction: CALIB_A={A:.6f}, CALIB_B={B:.6f}')
