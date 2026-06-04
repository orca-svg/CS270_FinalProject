#!/usr/bin/env python3
"""Hand gesture controller for LEGO SPIKE Prime over Pybricks BLE (threaded, cross-platform).

Canonical hand-gesture controller. Runs the asyncio Bleak loop in a background
thread while keeping the OpenCV GUI in the main thread. This layout is required on
macOS (the GUI event loop must own the main thread) and also avoids COM threading
conflicts on Windows, so the same file runs on both. The legacy single-thread
version is kept under gesture_bt/legacy/ for reference.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import time
import urllib.request
import threading
import queue
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence, Tuple

try:
    import cv2
    import mediapipe as mp
    import numpy as np
except ModuleNotFoundError as exc:
    missing = exc.name
    package = "opencv-python" if missing == "cv2" else missing
    raise SystemExit(
        f"Missing package: {missing}. Install with: "
        f"python -m pip install opencv-python mediapipe numpy bleak"
    ) from exc

try:
    from mediapipe.tasks import python as mp_tasks_python
    from mediapipe.tasks.python import vision as mp_vision
except Exception as exc:
    raise SystemExit(
        "This controller requires the MediaPipe Tasks API. "
        "Install a recent MediaPipe version with: python -m pip install -U mediapipe"
    ) from exc

from pybricks_ble import DEFAULT_HUB_NAME, DryRunSender, PybricksBleSender, clamp

DEFAULT_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"

HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
)

@dataclass
class HandState:
    x: int
    y: int
    dx: int
    dy: int
    pan: int
    tilt: int
    fist: bool

class OpenCVCamera:
    def __init__(self, index: int, width: int, height: int) -> None:
        self.cap = cv2.VideoCapture(index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if not self.cap.isOpened():
            raise RuntimeError(
                f"Could not open camera index {index}. "
                "On macOS, allow Terminal/iTerm/VS Code to access the camera."
            )

    def read(self):
        ok, frame = self.cap.read()
        return frame if ok else None

    def close(self) -> None:
        self.cap.release()

def ensure_hand_landmarker_model(model_path: Path, model_url: str) -> Path:
    model_path = model_path.expanduser().resolve()
    if model_path.exists() and model_path.stat().st_size > 0:
        return model_path

    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Hand Landmarker model not found. Downloading to: {model_path}")
    try:
        urllib.request.urlretrieve(model_url, model_path)
    except Exception as exc:
        raise RuntimeError("Could not download the MediaPipe Hand Landmarker model.") from exc
    return model_path

def create_hand_landmarker(args: argparse.Namespace):
    model_path = ensure_hand_landmarker_model(Path(args.model_path), args.model_url)
    base_options = mp_tasks_python.BaseOptions(model_asset_path=str(model_path))
    options = mp_vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=mp_vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=args.min_detection_confidence,
        min_hand_presence_confidence=args.min_presence_confidence,
        min_tracking_confidence=args.min_tracking_confidence,
    )
    return mp_vision.HandLandmarker.create_from_options(options)

def estimate_palm_center(landmarks: Sequence[object], width: int, height: int) -> Tuple[int, int]:
    palm_ids = (0, 5, 9, 13, 17)
    xs = [landmarks[i].x * width for i in palm_ids]
    ys = [landmarks[i].y * height for i in palm_ids]
    return int(sum(xs) / len(xs)), int(sum(ys) / len(ys))

def is_closed_fist(landmarks: Sequence[object]) -> bool:
    tips = (8, 12, 16, 20)
    pips = (6, 10, 14, 18)
    bent = 0
    for tip, pip in zip(tips, pips):
        if landmarks[tip].y > landmarks[pip].y:
            bent += 1
    return bent >= 3

def hand_to_speed(hand_x: int, hand_y: int, frame_w: int, frame_h: int, args: argparse.Namespace, fist: bool) -> HandState:
    cx, cy = frame_w // 2, frame_h // 2
    dx, dy = hand_x - cx, hand_y - cy

    if fist:
        return HandState(hand_x, hand_y, dx, dy, 0, 0, True)

    pan = 0 if abs(dx) < args.deadzone_px else int(clamp((dx / (frame_w / 2)) * args.max_pan_speed * args.gain, -args.max_pan_speed, args.max_pan_speed))
    tilt = 0 if abs(dy) < args.deadzone_px else int(clamp((-dy / (frame_h / 2)) * args.max_tilt_speed * args.gain, -args.max_tilt_speed, args.max_tilt_speed))
    return HandState(hand_x, hand_y, dx, dy, pan, tilt, False)

def draw_hand_landmarks(frame, landmarks: Sequence[object]) -> None:
    h, w = frame.shape[:2]
    points = []
    for lm in landmarks:
        x = int(clamp(lm.x, 0.0, 1.0) * w)
        y = int(clamp(lm.y, 0.0, 1.0) * h)
        points.append((x, y))

    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, points[a], points[b], (80, 220, 80), 2)
    for i, point in enumerate(points):
        radius = 5 if i in (0, 4, 8, 12, 16, 20) else 3
        cv2.circle(frame, point, radius, (0, 255, 255), -1)

def draw_overlay(frame, state: Optional[HandState], last_command: str, mirror: bool) -> None:
    h, w = frame.shape[:2]
    cx, cy = w // 2, h // 2
    cv2.drawMarker(frame, (cx, cy), (255, 255, 255), cv2.MARKER_CROSS, 36, 2)
    cv2.line(frame, (cx, 0), (cx, h), (70, 70, 70), 1)
    cv2.line(frame, (0, cy), (w, cy), (70, 70, 70), 1)

    if state is None:
        cv2.putText(frame, "NO HAND", (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
    else:
        color = (0, 0, 255) if state.fist else (0, 255, 0)
        label = "FIST = FIRE" if state.fist else "PALM = FOLLOW"
        cv2.circle(frame, (state.x, state.y), 12, color, -1)
        cv2.line(frame, (cx, cy), (state.x, state.y), (0, 255, 255), 2)
        cv2.putText(frame, label, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
        cv2.putText(frame, f"dx={state.dx} dy={state.dy} M,{state.pan},{state.tilt}", (12, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (230, 230, 230), 2)

    cv2.putText(frame, f"q quit | mirror={'on' if mirror else 'off'} | WIN THREAD", (12, h - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
    cv2.putText(frame, last_command[-80:], (12, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)


# =====================================================================
# BACKGROUND BLE THREAD (Consumer)
# =====================================================================
def ble_worker(args: argparse.Namespace, cmd_queue: queue.Queue, stop_event: threading.Event):
    """Background thread that runs the asyncio loop for Bluetooth communication."""
    async def _ble_loop():
        sender = DryRunSender() if args.dry_run else PybricksBleSender(args.hub_name, args.scan_timeout)
        if hasattr(sender, "print_sends"):
            sender.print_sends = args.print_sends
            
        try:
            print("[BLE Thread] Connecting to Hub...")
            await sender.connect()
        except Exception as exc:
            print(f"[BLE Thread] Connection failed: {exc}")
            stop_event.set()
            return

        while not stop_event.is_set():
            try:
                # 큐에 쌓인 이전 명령어들을 모두 비우고 가장 최신 명령만 가져옵니다.
                # (단, STOP 명령은 즉시 중단해야 하므로 유지)
                cmd = cmd_queue.get(timeout=0.05)
                while not cmd_queue.empty():
                    next_cmd = cmd_queue.get_nowait()
                    if next_cmd == "STOP" or cmd == "STOP":
                        cmd = "STOP"
                    else:
                        # 최신 명령어로 덮어씌웁니다 (fire latch가 유실되지 않도록 체크)
                        # cmd가 M,pan,tilt,1 처럼 발사(fire) 명령인 경우, next_cmd가 0이더라도 발사 명령은 유지하거나 병합할 수 있습니다.
                        if "M," in cmd and "M," in next_cmd:
                            parts_cmd = cmd.split(",")
                            parts_next = next_cmd.split(",")
                            # 만약 이전 명령이나 새 명령 중 하나라도 발사(fire=1) 신호가 있으면 유지
                            fire_status = "1" if (parts_cmd[3] == "1" or parts_next[3] == "1") else "0"
                            cmd = f"M,{parts_next[1]},{parts_next[2]},{fire_status}"
                        else:
                            cmd = next_cmd
                
                if cmd == "STOP":
                    await sender.send("STOP", timeout=0.2)
                    break
                else:
                    await sender.send(cmd)
            except queue.Empty:
                pass
            
            # Hub가 정지했는지 경고 체크
            if hasattr(sender, "maybe_warn_stale"):
                sender.maybe_warn_stale()
                
            await asyncio.sleep(0.01)

        print("[BLE Thread] Cleaning up...")
        with contextlib.suppress(Exception):
            await sender.send("STOP", timeout=0.2)
        await sender.close()

    # 스레드 전용 비동기 루프 실행
    with contextlib.suppress(asyncio.CancelledError):
        asyncio.run(_ble_loop())


# =====================================================================
# MAIN CAMERA THREAD (Producer)
# =====================================================================
def run_camera(args: argparse.Namespace) -> None:
    cmd_queue = queue.Queue()
    stop_event = threading.Event()
    
    # 백그라운드 블루투스 통신 스레드 시작
    ble_thread = threading.Thread(target=ble_worker, args=(args, cmd_queue, stop_event), daemon=True)
    ble_thread.start()

    camera = OpenCVCamera(args.camera, args.width, args.height)
    detector = create_hand_landmarker(args)

    cv2.namedWindow("Gesture BT Controller", cv2.WINDOW_NORMAL)
    last_send_time = 0.0
    last_command = "ready"
    no_hand_since = time.time()
    last_timestamp_ms = 0
    prev_fist = False     
    pending_fire = False  

    print("=====================================================")
    print(" Threaded Controller Started (macOS/Windows)")
    print("=====================================================")

    try:
        while not stop_event.is_set():
            frame = camera.read()
            if frame is None:
                print("Camera frame read failed.")
                break
            if args.mirror:
                frame = cv2.flip(frame, 1)

            frame_h, frame_w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb = np.ascontiguousarray(rgb)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

            timestamp_ms = int(time.monotonic() * 1000)
            if timestamp_ms <= last_timestamp_ms:
                timestamp_ms = last_timestamp_ms + 1
            last_timestamp_ms = timestamp_ms

            result = detector.detect_for_video(mp_image, timestamp_ms)
            state: Optional[HandState] = None

            if result.hand_landmarks:
                no_hand_since = time.time()
                landmarks = result.hand_landmarks[0]
                draw_hand_landmarks(frame, landmarks)
                hand_x, hand_y = estimate_palm_center(landmarks, frame_w, frame_h)
                cx, cy = frame_w // 2, frame_h // 2
                dx = hand_x - cx
                dy = hand_y - cy
                fist = is_closed_fist(landmarks)
                
                pan_err  = int(clamp(dx, -100, 100))
                tilt_err = int(clamp(dy, -100, 100))
                
                if fist and not prev_fist:
                    pending_fire = True
                prev_fist = fist
                state = HandState(hand_x, hand_y, dx, dy, pan_err, tilt_err, fist)
            else:
                pan_err, tilt_err = 0, 0
                prev_fist = False

            now = time.time()
            if now - last_send_time >= args.send_interval:
                if result.hand_landmarks:
                    fire_to_send = 1 if pending_fire else 0
                    pending_fire = False
                    command = f"M,{pan_err},{tilt_err},{fire_to_send}"
                else:
                    command = "M,0,0,0"
                if result.hand_landmarks or now - no_hand_since > args.no_hand_stop_delay:
                    # 블루투스 스레드로 명령 전달
                    cmd_queue.put(command)
                    last_command = command
                    last_send_time = now

            draw_overlay(frame, state, last_command, args.mirror)
            cv2.imshow("Gesture BT Controller", frame)
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                cmd_queue.put("STOP")
                stop_event.set()
                break

    finally:
        stop_event.set()
        with contextlib.suppress(Exception):
            detector.close()
        camera.close()
        cv2.destroyAllWindows()
        print("[Main] Waiting for BLE thread to finish...")
        ble_thread.join(timeout=1.0)
        print("[Main] Exited cleanly.")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", action="store_true", help="Do not connect to BLE; print commands only.")
    p.add_argument("--hub-name", default=DEFAULT_HUB_NAME, help="Pybricks BLE hub name.")
    p.add_argument("--scan-timeout", type=float, default=15.0)
    p.add_argument("--print-sends", action="store_true", help="Print every command sent to the Hub for debugging.")
    p.add_argument("--camera", type=int, default=0, help="OpenCV camera index. Use 0 for most webcams.")
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--mirror", action="store_true", default=True, help="Mirror the camera image.")
    p.add_argument("--no-mirror", action="store_false", dest="mirror", help="Do not mirror the camera image.")
    p.add_argument("--deadzone-px", type=int, default=28)
    p.add_argument("--gain", type=float, default=1.0)
    p.add_argument("--max-pan-speed", type=int, default=70)
    p.add_argument("--max-tilt-speed", type=int, default=80)
    p.add_argument("--send-interval", type=float, default=0.10)
    p.add_argument("--no-hand-stop-delay", type=float, default=0.25)
    p.add_argument("--min-detection-confidence", type=float, default=0.65)
    p.add_argument("--min-presence-confidence", type=float, default=0.65)
    p.add_argument("--min-tracking-confidence", type=float, default=0.65)
    # Changed default model path resolution since the file is in the same dir as the original script
    p.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH), help="Path to hand_landmarker.task model file.")
    p.add_argument("--model-url", default=DEFAULT_MODEL_URL, help="URL used to download the hand landmarker model if missing.")
    return p


def main() -> None:
    args = build_parser().parse_args()
    run_camera(args)


if __name__ == "__main__":
    main()
