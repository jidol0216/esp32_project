#!/usr/bin/env python3
"""
Collect ADC samples from ESP32 serial output for calibration.
Writes CSV with columns: target_distance_cm,adc_raw,esp_distance

Usage:
  python collect_samples.py --port /dev/ttyUSB0 --out calibration_samples.csv

The script prompts you to place an object at target distances and press Enter to start collecting N samples.
"""
import argparse
import csv
import json
import serial
import time


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument('--port', default='/dev/ttyUSB0')
    p.add_argument('--baud', type=int, default=115200)
    p.add_argument('--out', default='calibration_samples.csv')
    p.add_argument('--samples', type=int, default=20)
    p.add_argument('--distances', default='10,20,30,40,60,80,100', help='comma-separated distances in cm')
    return p.parse_args()


def main():
    args = parse_args()
    distances = [float(x) for x in args.distances.split(',') if x.strip()]

    print(f'Opening serial {args.port} @ {args.baud}')
    ser = serial.Serial(args.port, args.baud, timeout=1)
    time.sleep(1.0)

    with open(args.out, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['target_distance_cm','adc_raw','esp_distance'])

        for d in distances:
            input(f'Place object at {d} cm and press Enter to collect {args.samples} samples...')
            collected = 0
            start = time.time()
            while collected < args.samples:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except Exception:
                    continue
                adc = data.get('adc')
                esp_d = data.get('distance', -1)
                if adc is None:
                    # skip if no adc
                    continue
                writer.writerow([d, int(adc), float(esp_d)])
                collected += 1
                if collected % 5 == 0:
                    print(f'  collected {collected}/{args.samples}')
            print(f'Done {d} cm')
    print(f'Wrote samples to {args.out}')

if __name__ == '__main__':
    main()
