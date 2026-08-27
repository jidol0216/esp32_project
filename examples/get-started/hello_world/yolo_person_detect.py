#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""
YOLO Person Detection with IR Distance Sensor
Improved: CLI options, frame resizing for performance, vision+sensor fusion,
optional alarm, file logging, and configurable thresholds.
"""

import argparse
import json
import logging
import threading
import time
import os

import cv2
from ultralytics import YOLO
import serial


def parse_args():
    p = argparse.ArgumentParser(description='YOLOv8 person detection with IR sensor')
    p.add_argument('--serial', default='/dev/ttyUSB0', help='Serial port for IR sensor')
    p.add_argument('--baud', type=int, default=115200, help='Serial baud rate')
    p.add_argument('--camera', type=int, default=0, help='Camera index to try first')
    p.add_argument('--width', type=int, default=640, help='Inference frame width (resized)')
    p.add_argument('--height', type=int, default=480, help='Inference frame height (resized)')
    p.add_argument('--warn', type=float, default=50.0, help='Warning threshold in cm')
    p.add_argument('--stop', type=float, default=30.0, help='Stop threshold in cm')
    p.add_argument('--no-sensor', action='store_true', help='Run without reading serial sensor')
    p.add_argument('--headless', action='store_true', help='Do not show display window')
    p.add_argument('--logfile', default='yolo_person.log', help='Log file path')
    return p.parse_args()


args = parse_args()

# logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger('yolo_person')
file_handler = logging.FileHandler(args.logfile)
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s: %(message)s'))
logger.addHandler(file_handler)

# Global distance (shared with sensor thread)
current_distance = -1.0
sensor_lock = threading.Lock()


def sensor_reader_thread(port: str, baudrate: int):
    """Read JSON lines from serial and update `current_distance`."""
    global current_distance
    try:
        ser = serial.Serial(port, baudrate, timeout=1)
        logger.info(f'Connected to sensor at {port}')
    except Exception as e:
        logger.warning(f'Cannot open serial {port}: {e}')
        return

    while True:
        try:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if not line:
                continue
            if line.startswith('{'):
                data = json.loads(line)
                d = data.get('distance', -1)
                try:
                    d = float(d)
                except Exception:
                    d = -1.0
                with sensor_lock:
                    current_distance = d
        except json.JSONDecodeError:
            continue
        except Exception as e:
            logger.warning(f'Serial read error: {e}')
            time.sleep(0.2)


def find_camera(start_index: int = 0, max_try: int = 5):
    for i in [start_index] + list(range(0, max_try)):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            return cap, i
        cap.release()
    return None, None


def main():
    # start sensor reader unless disabled
    if not args.no_sensor:
        t = threading.Thread(target=sensor_reader_thread, args=(args.serial, args.baud), daemon=True)
        t.start()
        logger.info('Sensor reader thread started')

    # load model
    logger.info('Loading YOLOv8 model (yolov8n.pt)')
    model = YOLO('yolov8n.pt')

    cap, idx = find_camera(args.camera, 5)
    if cap is None:
        logger.error('No webcam found')
        return
    logger.info(f'Using camera index {idx}')

    # set capture size (may be overridden by resize for inference)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    target_fps = 30
    frame_time = 1.0 / target_fps
    last_time = time.time()
    frame_count = 0
    fps_display = 0.0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                logger.warning('Frame read failed')
                break

            # inference on resized frame
            small = cv2.resize(frame, (args.width, args.height))
            results = model(small, conf=0.45, verbose=False)
            result = results[0]

            # build person box list with coords mapped to original frame
            person_boxes = []
            sx = frame.shape[1] / args.width
            sy = frame.shape[0] / args.height
            for box in result.boxes:
                if int(box.cls[0]) == 0:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    x1 = int(x1 * sx)
                    x2 = int(x2 * sx)
                    y1 = int(y1 * sy)
                    y2 = int(y2 * sy)
                    conf = float(box.conf[0])
                    person_boxes.append((x1, y1, x2, y2, conf))

            annotated = frame.copy()
            for (x1, y1, x2, y2, conf) in person_boxes:
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(annotated, f'Person {conf:.2f}', (x1, max(10, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,0), 2)

            # person count
            person_count = len(person_boxes)
            cv2.putText(annotated, f'Persons: {person_count}', (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0,255,0), 2)

            # read distance
            with sensor_lock:
                distance = current_distance

            if distance > 0:
                cv2.putText(annotated, f'Distance: {distance:.1f} cm', (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0,255,0), 2)

            # determine person_in_focus
            person_in_focus = False
            if person_boxes:
                areas = [((x2-x1)*(y2-y1), x1, y1, x2, y2) for (x1,y1,x2,y2,_) in person_boxes]
                areas.sort(reverse=True)
                area_val, bx1, by1, bx2, by2 = areas[0]
                area_ratio = area_val / (annotated.shape[0] * annotated.shape[1])
                bx_c = (bx1 + bx2) / 2
                if area_ratio > 0.02 or (0.2*annotated.shape[1] < bx_c < 0.8*annotated.shape[1]):
                    person_in_focus = True

            # warning logic using args.warn and args.stop
            warning_level = 0
            warning_color = (0,255,0)
            warning_text = ''
            border_thickness = 0

            if person_count > 0 and distance < 0:
                warning_level = 1
                warning_color = (0,255,255)
                warning_text = 'CAUTION: Person detected'
            elif distance > 0:
                if distance < args.stop and (person_in_focus or distance < args.stop):
                    warning_level = 3
                    warning_color = (0,0,255)
                    warning_text = 'STOP! PERSON TOO CLOSE!'
                    border_thickness = 12
                    logger.warning(f'CRISIS: Person at {distance:.1f} cm')
                elif distance < args.warn:
                    warning_level = 2
                    warning_color = (0,165,255)
                    warning_text = 'WARNING: DANGER ZONE'
                    border_thickness = 8
                    logger.warning(f'WARNING: Person at {distance:.1f} cm')
                else:
                    warning_level = 1
                    warning_color = (0,255,255)
                    warning_text = 'CAUTION: Person approaching'
                    border_thickness = 4

            if warning_level > 0 and border_thickness > 0:
                cv2.rectangle(annotated, (0,0), (annotated.shape[1], annotated.shape[0]), warning_color, border_thickness)

            if warning_level >= 2 and warning_text:
                # multi-line if needed
                if len(warning_text) > 25:
                    words = warning_text.split()
                    half = len(words)//2
                    line1 = ' '.join(words[:half])
                    line2 = ' '.join(words[half:])
                    ts1 = cv2.getTextSize(line1, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 2)[0]
                    ts2 = cv2.getTextSize(line2, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 2)[0]
                    w = max(ts1[0], ts2[0])
                    h = ts1[1]+ts2[1]+10
                    cx = max(20, min(annotated.shape[1]-w-20, (annotated.shape[1]-w)//2))
                    cy = annotated.shape[0]//2
                    pad = 10
                    cv2.rectangle(annotated, (cx-pad, cy-pad-10), (cx+w+pad, cy+h+pad), (0,0,0), -1)
                    cv2.putText(annotated, line1, (cx, cy), cv2.FONT_HERSHEY_SIMPLEX, 1.0, warning_color, 2)
                    cv2.putText(annotated, line2, (cx, cy+ts1[1]+6), cv2.FONT_HERSHEY_SIMPLEX, 1.0, warning_color, 2)
                else:
                    ts = cv2.getTextSize(warning_text, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 2)[0]
                    cx = max(20, min(annotated.shape[1]-ts[0]-20, (annotated.shape[1]-ts[0])//2))
                    cy = annotated.shape[0]//2
                    pad = 10
                    cv2.rectangle(annotated, (cx-pad, cy-ts[1]-pad), (cx+ts[0]+pad, cy+pad), (0,0,0), -1)
                    cv2.putText(annotated, warning_text, (cx, cy), cv2.FONT_HERSHEY_SIMPLEX, 1.2, warning_color, 2)

            # small indicator for level 1
            if warning_level == 1 and warning_text:
                cv2.rectangle(annotated, (10,120), (10+260,160), warning_color, 2)
                cv2.putText(annotated, warning_text, (20,145), cv2.FONT_HERSHEY_SIMPLEX, 0.7, warning_color, 2)

            # FPS
            frame_count += 1
            now = time.time()
            elapsed = now - last_time
            if elapsed > 1.0:
                fps_display = frame_count/elapsed
                frame_count = 0
                last_time = now

            cv2.putText(annotated, f'FPS: {fps_display:.1f}', (10,110), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2)

            if not args.headless:
                cv2.imshow('YOLO Person Detection', annotated)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    logger.info('Exit requested')
                    break

            # rate limit
            time.sleep(max(0, frame_time - (time.time() - now)))

    finally:
        cap.release()
        if not args.headless:
            cv2.destroyAllWindows()
        logger.info('Stopped')


if __name__ == '__main__':
    main()
