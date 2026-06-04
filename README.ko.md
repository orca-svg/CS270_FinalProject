# 🎯 CS270 기말 프로젝트 — LEGO SPIKE Pybricks BLE 발사기

[English README](README.md)

> LEGO SPIKE Prime 팬-틸트 발사기를 위한 실시간 컴퓨터 비전 제어 프로젝트.
> Mac이 비전 + 제어 루프를 돌리고 **Pybricks BLE**로 Hub를 직접 구동한다 —
> SPIKE 앱도, 중간 서버도 없다.

```text
Mac / laptop  ──Pybricks BLE (GATT c5f50002-…)──►  SPIKE Prime Hub  ──►  Motors A/B/C/D/F
 비전 + 제어 루프                                    hub_pybricks_gesture_server.py
```

공유 저장소는 Pybricks BLE 구현, 기술 문서, 재현 가능한 실행/검증 절차를 담는다.
정본 스크립트는 스레드 구조라 **macOS와 Windows에서 동일하게 실행**된다 — Bleak BLE
루프는 백그라운드 스레드에서 돌고 OpenCV는 메인 스레드를 차지한다(macOS는 GUI가
메인 스레드를 점유해야 하고, Windows COM 스레딩 충돌도 함께 회피). 로봇 없이 도는
오프라인 도구(`*_offline.py`)가 비전/예측 작업용으로 함께 있으며, 대체된 단일 스레드 /
중앙 게이트 구버전은 `gesture_bt/legacy/`에 보존한다.

---

## 🚀 빠른 시작

```bash
git clone https://github.com/orca-svg/CS270_FinalProject.git
cd CS270_FinalProject/gesture_bt

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements_gesture_bt.txt
```

**그다음:** [Pybricks Code](https://code.pybricks.com)에서
`hub_pybricks_gesture_server.py`를 Hub에 저장하고, Mac 스크립트를 실행하기 전
Pybricks Code/SPIKE App 연결을 해제한다. Mac 측 도구는 Pybricks 원격 `START`를
자동 전송한다. 실행 도중 Hub 프로그램이 멈추면 Mac이 `START`를 다시 보내고 다음
`rdy`에 재동기화한 뒤 이어서 진행한다. BLE 연결은 자동 재시도된다.
`balloon_intercept.py`의 기본값은 `--connect-attempts 5`, `--scan-timeout 20`이다.
Hub 중앙 버튼으로 직접 시작하는 진단 때만 `--no-auto-start`를 사용한다.

## 🧭 어떤 스크립트를 실행하나?

Mac 측 진입점은 3개이며, 모두 `pybricks_ble.py`로 BLE를 공유한다:

| 스크립트 | 용도 | 로봇 필요? |
|---------|------|:---------:|
| **`bt_manual_motor_test.py`** | 카메라 없이 BLE + 모터 배선 검증. **가장 먼저 실행.** | ✅ 예 |
| **`gesture_bt_controller.py`** | 손 제스처 제어(MediaPipe): 손바닥 조준, 주먹 발사. | ✅ 예 |
| **`balloon_intercept.py`** | C-RAM 데모: 빨간 표적 탐지 + 3D 공기저항/중력 리드샷 + 각도 무관 발사. | ✅ 예 |

```bash
# 1) 배선 확인 (로봇 필요)
python bt_manual_motor_test.py --hub-name "Team5" --print-sends

# 2) 손 제스처 제어
python gesture_bt_controller.py --hub-name "Team5" --print-sends

# 3) 풍선 / 표적 요격  (데모 주력)
python balloon_intercept.py --hub-name "Team5" --print-sends
```

> 현재 업로드 경로는 실제 로봇에서 검증된 실행 경로다. Hub 전원을 켜고
> Pybricks Code/SPIKE App 연결을 끊은 뒤, Mac 스크립트가 저장된 Hub 프로그램을
> 자동 시작하게 둔다.

> **크로스플랫폼.** 동일한 `gesture_bt_controller.py`, `balloon_intercept.py`가
> macOS와 Windows에서 그대로 실행된다 — Bleak BLE 루프는 백그라운드 스레드, OpenCV는
> 메인 스레드. 로봇 없이 비전/예측을 개발하려면 `balloon_tracker_offline.py`,
> `hand_tracker_offline.py`가 BLE 없이 카메라만으로 동작한다.

---

## 📦 저장소 구조

```text
gesture_bt/
  pybricks_ble.py                    # 공유 BLE 스캔 / 재연결 / readiness / 진단
  bt_manual_motor_test.py            # 카메라 없이 BLE + 모터 경로 테스트
  bt_verify_restart_shot.py          # 발사 + 강제 재시작 검증
  camera_check.py                    # macOS/OpenCV 카메라 권한 확인
  hub_angle_reader.py                # 홈 캘리브레이션용 D/F/C 절대 각도 읽기
  calibrate_angle_regression.py      # 기록된 명중점으로 픽셀→팬/틸트 각도 보정식 피팅
  gesture_bt_controller.py           # 손 제스처 컨트롤러 (스레드 BLE, macOS + Windows)
  balloon_intercept.py               # HSV + 3D 공기저항/중력 리드샷 + 각도 무관 발사 (스레드 BLE)
  hub_pybricks_gesture_server.py     # Hub 측 BLE 서버 + 모터 상태 머신
  requirements_gesture_bt.txt
  legacy/                            # 대체된 구버전 보존(참고용)
    balloon_intercept_centered.py        # 구 단일 스레드, 화면 중앙 발사 게이트, 포물선 예측
    gesture_bt_controller_centered.py     # 구 단일 스레드 손 컨트롤러
    hub_pybricks_gesture_server_bak.py    # 이전 Hub 서버 빌드 백업본

balloon_tracker_offline.py           # 로봇 없이 도는 3D 물리 풍선 트래커 (카메라 + 마우스 HSV 스포이드)
hand_tracker_offline.py              # 로봇 없이 도는 MediaPipe 손/제스처 테스터
balloon_aimbot_design.md             # 풍선 궤적 + 자동조준 설계 노트 (공기저항, 리드샷)
models/
  hand_landmarker.task               # 오프라인 도구용으로 동봉한 MediaPipe 모델

docs/                                # 심화 기술 문서 (영문 + ko/)
  ARCHITECTURE.md  PROTOCOL.md  STATE_MACHINES.md  PREDICTION.md
```

비전 스크립트(`gesture_bt_controller.py`, `balloon_intercept.py`)는 최초 실행 시
MediaPipe hand-landmarker 모델을 `gesture_bt/models/`에 다운로드하며 이 경로는
Git에서 무시된다. 오프라인 도구가 다운로드 없이 동작하도록 저장소 루트
`models/hand_landmarker.task`에 사본을 커밋해 둔다. 발사 캘리브레이션
중 생성되는 `gesture_bt/aim_dataset.csv`는 Git에서 무시된다. 로컬 하네스 파일,
가상환경, 다른 사이드 프로젝트도 무시하여 팀원/교수/TA가 보는 GitHub 저장소를
실행 코드와 문서 중심으로 유지한다.

## 🔌 하드웨어 포트

| Port | Motor | 역할 |
|:----:|-------|------|
| A | `launch_l` | 왼쪽 발사 휠 |
| B | `launch_r` | 오른쪽 발사 휠 (반대 방향) |
| C | `c_motor` | 발사 / 재장전 메커니즘 (왕복) |
| D | `tilt_motor` | 틸트 축 (0°–80°) |
| F | `pan_motor` | 팬 축 (−35°–+35°) |

각 포트는 `safe_motor()`로 탐지한다. 모터가 없으면 `PORT_<label>_MISSING`만
출력하고 건너뛰므로, A/B/C가 미완성이어도 D/F 팬-틸트 테스트가 가능하다.

---

## 📡 BLE 프로토콜 (요약)

Mac은 Pybricks command/event characteristic에 선행 `0x06`을 붙여 쓴다. Hub는
명령마다 **정확히 4바이트**를 읽고, 바이트 정렬이 깨져도 재동기화한다.

| Byte | Field | 의미 |
|:----:|-------|------|
| 0 | opcode | `M` = 이동/발사. Hub 정지는 Pybricks 원격 `STOP` 사용; stdin `S`는 legacy 용도 |
| 1 | `pan_err_i8` | signed pan 오차 `[-100, 100]`, `value & 0xFF`로 인코딩 |
| 2 | `tilt_err_i8` | signed tilt 오차 `[-100, 100]`, `value & 0xFF`로 인코딩 |
| 3 | `fire` | `1`이면 발사 1회 래치, 평소 `0` |

현재 Hub runner는 `reset_angle()`을 호출하지 않는다. 대신 Team5 로봇에서 측정한
절대 홈 기준값을 사용한다: F 포트 `PAN_HOME=-172`, D 포트 `TILT_HOME=-20`,
C 포트 `C_HOME=43`. Mac의 signed 명령은 카메라 offset으로 변환한 뒤
`HOME + offset`으로 적용한다:

```python
pan_offset  = clamp(pan_val / 100.0 * PAN_MAX, PAN_MIN, PAN_MAX)
tilt_offset = clamp((tilt_val + 100) / 200.0 * (TILT_MAX - TILT_MIN) + TILT_MIN,
                    TILT_MIN, TILT_MAX)
pan_motor.track_target(PAN_HOME + pan_offset)
tilt_motor.track_target(TILT_HOME + tilt_offset)
```

Hub는 시작 시점과 각 패킷 처리 후 `rdy`를 보낸다. Mac이 `[Hub] ...`로 출력하는
상태 라인은 `HOME_CHECK`, `SERVER_VERSION`, `READY`, `ARMED`, `FIRE_REQ`,
`SPINUP`, `SHOT f=... d=...`, `FIRING`, `RETURNING`, `FIRED`이다.

> 📖 상세: [`docs/PROTOCOL.md`](docs/PROTOCOL.md) ·
> [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) ·
> [`docs/STATE_MACHINES.md`](docs/STATE_MACHINES.md) ·
> [`docs/PREDICTION.md`](docs/PREDICTION.md)

---

## ▶️ 실행 흐름

### 1. 수동 BLE + 모터 테스트 (가장 먼저)

```bash
python bt_manual_motor_test.py --hub-name "Team5" --print-sends
```

예상 흐름:

```text
[SCAN] name='Team5' timeout=15.0s
[BLE] connected to Team5
[START] sent remote START command to Hub.
[STATUS] Hub user program: RUNNING
[READY] rdy received.
[SEND] M,100,0,0 -> b'M\x64\x00\x00'
[SEND] M,0,0,1   -> b'M\x00\x00\x01'
[Hub] FIRE_REQ → SPINUP → SHOT f=... d=... → FIRING → RETURNING → ARMED → FIRED
```

홈 위치만 확인:

```bash
python bt_manual_motor_test.py --hub-name "Team5" --print-sends --debug-rx \
  --connect-attempts 5 --connect-timeout 60 \
  --home-only --home-seconds 6 --home-pan 0 --home-tilt -100
```

### 2. 손 제스처 제어

```bash
python gesture_bt_controller.py --hub-name "Team5" --print-sends
```

| 입력 | 동작 |
|------|------|
| 손바닥 | 화면 중심 대비 손 오차를 따라 팬/틸트 이동 |
| 주먹 전환 | `fire=1`을 한 번 전송 |
| 손 미검출 | 지연 후 0 오차 전송 |
| `q` | `STOP` 전송 후 종료 |

### 3. 풍선 / 표적 요격 (데모 주력)

```bash
python balloon_intercept.py --hub-name "Team5" --print-sends
```

HSV로 빨간 표적을 감지하고, 바운딩 박스 크기로 **3D 위치(깊이)**를 추정한 뒤
**공기저항 + 중력 리드샷 시뮬레이션**을 돌려 예측 탄착점을 다시 픽셀로 역투사한다.
카메라가 **고정**이라 `pixel_to_motor_vals`가 표적이 화면 어디에 있든 그 절대
pan/tilt 각도로 포탑을 조준한다 — **중앙에 올 필요가 없다.** 한 표적 1발 상태기계
`TRACKING -> LOCKED -> FIRED_FOR_TARGET -> REARM_WAIT`로, 표적이 **연속 약 0.4초**
감지되면 `fire=1`을 보낸다. 발사 후 같은 연속 표적에는 `--target-lost-rearm`초 동안
사라지기 전까지 조준 명령만 보낸다.

발사 시 Mac은 명령한 조준각을, Hub는 실측 엔코더각을 각각 출력한다:

```text
[FIRE]    target=(531,202) predict=(537,210) aim pan=+33.4deg tilt=72.1deg (pan_val=95 tilt_val=20)
[DATASET] sample 1: x=531 y=202 pan_angle=-138 tilt_angle=52 -> aim_dataset.csv
```

| 옵션 | 목적 |
|------|------|
| `--dry-run` | BLE 없이 비전 + 로그만 실행(로봇 불필요) |
| `--no-fire` | `fire=1` 없이 추적/조준만 수행 |
| `--target-lost-rearm` | 다음 발사를 허용하기 위해 표적이 사라져야 하는 시간(기본 `0.5`) |
| `--min-area` | 빨간 contour 최소 면적 |
| `--mirror` / `--no-mirror` | 카메라 영상 좌우 반전(기본 반전) |
| `--send-interval` | BLE 명령 최소 전송 간격 |
| `--dataset` / `--no-dataset` | `SHOT`과 결합한 캘리브레이션 row를 `aim_dataset.csv`에 저장/비활성화 |
| `--camera`, `--width`, `--height` | 카메라 인덱스와 프레임 크기 |
| `--no-auto-start` | Mac 측 원격 START 비활성화 |
| `--connect-timeout` | BLE 연결 타임아웃(초, 기본 `45`) |
| `--connect-attempts` | 포기 전 BLE 스캔/연결 재시도 횟수(기본 `5`) |
| `--keep-hub-running` | 카메라 스크립트 종료 후에도 Hub 프로그램 유지(기본은 `STOP` 전송으로 재실행 준비) |

> 약 `0.4초` 연속 감지 락은 현재 `balloon_intercept.py` 안의 상수다. `--fire-px` /
> `--fire-confirm-frames`는 남아 있지만 더 이상 발사를 게이트하지 않는다. 옛 화면
> 중앙 게이트 동작은 `legacy/balloon_intercept_centered.py`에 있다.

#### 풍선 명중 테스트 (단계별)

목표: 고정 카메라 앞에 빨간 풍선을 들고, 포탑이 그 각도로 조준해 발사하게 한 뒤,
인식 위치 + 발사 각도를 로그로 뽑아 명중 여부를 확인한다.

1. **Hub**: [Pybricks Code](https://code.pybricks.com)에서 `hub_pybricks_gesture_server.py`를
   1회 실행 → **Stop** → Pybricks Code 연결 해제(BLE를 놓아줘야 함).
2. **Mac/Windows**: venv 활성화 후 러너 실행(양쪽 동일 명령):
   ```bash
   cd gesture_bt && source .venv/bin/activate    # Windows: .venv\Scripts\activate
   python3 -u balloon_intercept.py --hub-name "Team5" --print-sends
   ```
   `[BLE Thread]` 준비 및 `Threaded Interceptor Started` 배너를 기다린다.
3. **(선택) 먼저 dry run**: `--dry-run`으로 로봇 없이 탐지 + `[FIRE]` 로그를 확인하거나,
   `--no-fire`로 발사 없이 조준만 본다.
4. **풍선을 화면 아무 위치에나** 가만히 든다. 초록 박스/점=인식, 빨간 원=예측 탄착.
   포탑이 그 각도로 회전하고 `LOCKING: x.xxs` 카운트다운이 0이 되면 발사한다.
5. **로그 확인**(`[FIRE]`=명령 조준각(deg)+인식 픽셀, `[DATASET]`=발사 순간 Hub 엔코더각).
   매 발사마다 `gesture_bt/aim_dataset.csv`에 한 줄씩 기록된다.
6. 같은 풍선 **재발사**는 `--target-lost-rearm`초 동안 화면 밖으로 뺐다가 다시 들인다.
   **종료**는 `q`(`STOP` 전송).

팁: 풍선 색이 다르면 `red_mask()`의 빨강 HSV 범위를 조정하고, 작은 빨간 잡음은
`--min-area`를 올려 거른다.

### 4. 발사와 재연결 검증

```bash
# 단발 발사 검증
python bt_verify_restart_shot.py --hub-name "Team5" --print-sends --debug-rx \
  --connect-attempts 5 --connect-timeout 60 --shot-timeout 10 --skip-forced-stop

# 강제 STOP 후 자동 복구 + 발사 검증
python bt_verify_restart_shot.py --hub-name "Team5" --print-sends --debug-rx \
  --connect-attempts 5 --connect-timeout 60 --shot-timeout 10
```

통과 로그에는 `SERVER_VERSION gesture_server_2026_06_03_fire_spinup_state`,
`SHOT f=... d=...`, `RETURNING`, `ARMED`, `FIRED`가 포함된다.

---

## 👥 팀 & 역할 (확정)

| 팀원 | 역할 | 집중 영역 |
|:----:|------|----------|
| **P1** | 🔧 하드웨어 엔지니어 | 로봇 제작, 발사 메커니즘, 모터 장착, 배선 |
| **P2** | 🔗 HW/SW 통합 | Hub 펌웨어, BLE 프로토콜, 캘리브레이션 브리지, 발사 타이밍 |
| **P3** | 👁️ 비전 엔지니어 | HSV 감지 강건성, 표적 추적, 카메라 파라미터 |
| **P4** | 📐 예측 / 알고리즘 | 리드샷 수학, 체공 시간 튜닝, 지연 보상 |
| **P5** | 🎯 캘리브레이션 & 테스트 / 문서 | 캘리브레이션 절차, 평가 하네스, 세션 운영, README/보고서 |

## 📊 프로젝트 대시보드

**범례:** ✅ 완료 · 🔜 진행 중 · ⬜ 예정

| 모듈 | 상태 | 담당 |
|------|:----:|:----:|
| Pybricks BLE 직결 아키텍처 | ✅ | P2 |
| 4바이트 프로토콜 + `rdy` 흐름 제어 | ✅ | P2 |
| Hub 파서 자가 복구 + stdin flush | ✅ | P2 |
| Hub 절대 홈 캘리브레이션 (`F=-172`, `D=-20`, `C=43`) | ✅ | P2 · P5 |
| 수동 BLE 모터 테스트 | ✅ | P2 |
| 손 제스처 제어 + 주먹 발사 래치 | ✅ | P3 · P2 |
| 풍선/표적 HSV 요격 + 3D 공기저항/중력 리드샷, 각도 무관 발사 | ✅ | P3 · P4 |
| 한 표적 1발 자동 발사 FSM | ✅ | P2 · P4 |
| Mac 측 원격 START + `rdy` 흐름 제어 | ✅ | P2 |
| 재연결 replay 보호: aim-only, `fire=1` 재전송 없음 | ✅ | P2 |
| `SHOT f/d` 기반 발사 캘리브레이션 데이터 로깅 | ✅ | P5 |
| 팀 역할 + README 대시보드 + 문서 | ✅ | P5 |
| 카메라-포탑 캘리브레이션 회귀 | 🔜 | P5 · P2 |
| 결정적 녹화 영상 리플레이 하네스 | 🔜 | P5 |
| 표적 강건성 (면적 게이트, 연속 추적, 소실 복구) | ⬜ | P3 |
| 체공 시간 + 지연 캘리브레이션 | ⬜ | P4 · P5 |
| 평가 로깅 (명중률, 오차, 세션 CSV) | ⬜ | P5 |
| 최종 보고서 그림 + 데모 | ⬜ | 전원 |

## ✅ 할 일 상세 (우선순위 순)

| # | 항목 | 담당 | 중요한 이유 | 기기? |
|:-:|------|:----:|------------|:----:|
| 1 | **카메라-포탑 캘리브레이션 회귀** | P5 · P2 | 이제 `SHOT f/d` row가 기록된다. 다음 단계는 충분한 샘플을 모아 픽셀→각도 보정식을 맞추는 것이다. 정확도를 가장 크게 좌우한다. | 🔴 예 |
| 2 | **녹화 영상 리플레이 하네스** | P5 | 결정적 클립 리플레이 모드를 추가하면 P3/P4가 동일 입력에서 감지/예측 변경을 비교할 수 있다. | 🟢 아니오 |
| 3 | **표적 강건성** | P3 | 최소/최대 면적 게이팅, 프레임 간 연속성, 소실 복구로 false lock과 오발을 줄인다. | 🟢 아니오 |
| 4 | **체공 시간 / 지연 캘리브레이션** | P4 · P5 | BLE + 처리 + 발사체 지연이 올바른 리드를 결정한다. 측정하여 예측기에 반영한다. | 🔴 예 |
| 5 | **평가 로깅** | P5 | 명중/실패, 예측 오차, 실험 조건을 CSV로 — 최종 보고서 근거. | 🟡 부분 |
| 6 | **최종 통합 & 데모** | 전원 | 데모 조건에서 Hub + 카메라 + 표적 + 발사기 전체 루프 검증. | 🔴 예 |

## 🤝 로봇 1대 기준 팀 워크플로우

기기 없이 가능한 일은 병렬로, 단일 로봇은 짧은 슬롯으로 예약한다.

| 단계 | 🔴 로봇 슬롯 | 🟢 로봇 없이 병렬 진행 |
|------|------------|---------------------|
| **1. 구동** | P1/P2: 배선, Hub 업로드, `bt_manual_motor_test.py` | P3 HSV 튜닝, P4 영상 기반 예측, P5 문서 |
| **2. 캘리브레이션** | P2/P5: sign, gain, threshold | P3 감지 강건성, P4 리드/지연 모델 |
| **3. 통합** | 전원: 예약된 end-to-end 테스트 | P5 결과 로깅, P3/P4 녹화 데이터 기반 튜닝 |
| **4. 보고서/데모** | 최종 리허설 | P5 README/보고서 그림 + 데모 설명 정리 |

> 💡 로봇 슬롯은 배선, 캘리브레이션, 실사격에 집중 배정하라. 비전/예측 변경은
> 가능한 한 저장된 카메라 클립 기준으로 개발한다.

---

## 🛠️ 문제 해결

| 증상 | 가능 원인 | 조치 |
|------|----------|------|
| `[SCAN] no matching Hub` | 앱이 점유 중, Hub 꺼짐, 이름 불일치 | Pybricks Code/SPIKE 앱 연결 해제, Hub 재부팅, 재시도 (이름 실패 후 UUID fallback 실행) |
| 연결 후 `STOPPED` 반복 | 저장된 Hub 프로그램 미실행 | 기본 스크립트는 원격 `START`를 자동 전송한다. `[START] sent remote START command to Hub.` 로그 확인 |
| 실행 도중 멈췄다가 다시 진행 | Hub 프로그램 종료 후 Mac이 자동 복구 | 정상 동작: Mac이 `START` 재전송(`[RECOVER] ... sending remote START`) 후 다음 `rdy`에 재개 |
| 첫 연결 실패, 두 번째 성공 | 첫 시도에서 BLE 스캔/연결 불안정 | 기본 3회 재시도로 예상되는 동작. 계속되면 `--connect-attempts`/`--connect-timeout` 상향 |
| `[BLE] connected`인데 `[READY]` 없음 | Hub 프로그램이 `rdy`를 보내지 않음 | `--auto-start` 기본값 유지, Pybricks Code/SPIKE App 연결 해제, Hub 재부팅 후 재시도 |
| `[WAIT] Hub not sending rdy` | Hub 프로그램이 아직 시작/응답하지 않음 | `--debug-rx`로 재시도. 수동 중앙 버튼 진단 때만 `--no-auto-start` 사용 |
| Pybricks Code 사용 후 `READY`가 안 보임 | Pybricks Code가 BLE를 점유 중이거나 Hub가 advertising하지 않음 | Pybricks Code 연결 해제, Hub 전원 재시작, Team5 advertising을 기다린 뒤 Mac 스크립트 실행 |
| `[STALE] Hub is silent` | 링크는 살아있으나 Hub 프로그램 정지/크래시 | 자동 복구가 원격 `START`를 보내게 둔다. 반복되면 Hub 전원 재시작 후 현재 Hub 코드를 다시 업로드 |
| `[DISCONNECT]` / `[RECONNECT]` | BLE 링크 끊김 | Hub를 가까이·전원 유지; `--no-reconnect`가 아니면 3초마다 재스캔 |
| 모터가 반대쪽을 가리킴 | 카메라-모터 매핑 불일치 | Mac의 `pixel_to_motor_vals()`와 Hub의 `PAN_MIN/PAN_MAX`, `TILT_MIN/TILT_MAX` 확인 |
| 모터 범위가 너무 작거나 큼 | 각도 범위 불일치 | `hub_pybricks_gesture_server.py`의 `PAN_MIN/PAN_MAX`, `TILT_MIN/TILT_MAX` 조정 |
| macOS 카메라 미동작 | 카메라 권한 없음 | Terminal/iTerm/VS Code 카메라 권한 허용 |

---

*2026-06-03 Team5 Hub에서 Mac 측 원격 START, 강제 STOP 복구, 단발 발사 로그로
검증. 방향: Pybricks BLE 직결 제어. 저장소 범위: `gesture_bt/`, `docs/`, 루트
오프라인 도구(`*_offline.py`), `balloon_aimbot_design.md`,
`models/hand_landmarker.task`, `README*.md`. 가상환경, bytecode cache, local log,
generated dataset, 최초 실행 시 받는 `gesture_bt/models/` 다운로드는 업로드하지 않음.*
