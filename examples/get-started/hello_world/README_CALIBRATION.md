Calibration workflow

1. Flash the ESP32 firmware (already modified to emit ADC in JSON). Connect device.

2. Collect samples:

```bash
cd examples/get-started/hello_world
python collect_samples.py --port /dev/ttyUSB0 --out calibration_samples.csv --samples 20 --distances 10,20,30,40,60,80,100
```
Follow prompts: place object at each target distance and press Enter.

3. Fit model:

```bash
python calibrate_ir.py
```
This produces `ir_fit_params.txt` and prints recommended `IR_K` and `IR_N`, plus optional linear correction `CALIB_A`/`CALIB_B`.

4. Apply to firmware:
- Edit `main/hello_world_main.c`: replace the hardcoded formula with

```c
#define IR_K <value from fit>
#define IR_N <value from fit>

static float analog_to_distance(int adc_value) {
    float voltage = (adc_value / 4095.0f) * VREF;
    if (adc_value < 50) return -1.0f;
    if (voltage <= 0.0f) return -1.0f;
    float distance = powf(IR_K / voltage, 1.0f / IR_N);
    distance = CALIB_A * distance + CALIB_B; // optional
    return distance;
}
```

5. Rebuild and flash the ESP32:

```bash
cd examples/get-started/hello_world
idf.py build
idf.py -p /dev/ttyUSB0 flash monitor
```

Notes:
- Take multiple samples and use stable lighting; sensor is sensitive to ambient reflections.
- If you prefer, use the `esp32` to stream raw ADC continuously and run collection from PC.
