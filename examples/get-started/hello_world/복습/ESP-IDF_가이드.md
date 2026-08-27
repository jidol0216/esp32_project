# ESP-IDF 빌드 & 플래시 가이드

## 1. 환경 설정

빌드 전에 ESP-IDF 환경을 활성화해야 합니다:

```bash
. $HOME/esp-idf/export.sh
```

## 2. 빌드

```bash
idf.py build
```

## 3. 플래시 (보드에 업로드)

```bash
# 자동 포트 감지
idf.py flash

# 특정 포트 지정
idf.py -p /dev/ttyUSB0 flash
```

## 4. 시리얼 모니터

```bash
idf.py monitor -p /dev/ttyUSB0
```

모니터 종료: `Ctrl+]`

## 5. 한 번에 빌드 + 플래시 + 모니터

```bash
idf.py -p /dev/ttyUSB0 build flash monitor
```

---

## 서보 모터 추가 방법

### 1) CMakeLists.txt 수정

`main/CMakeLists.txt`에 LEDC 드라이버 의존성 추가:

```cmake
idf_component_register(SRCS "hello_world_main.c"
                       PRIV_REQUIRES spi_flash esp_driver_ledc
                       INCLUDE_DIRS "")
```

### 2) 서보 제어 코드 (hello_world_main.c)

```c
#include "driver/ledc.h"

// 서보 모터 설정
#define SERVO_GPIO          22          // 서보 신호 핀
#define SERVO_MIN_PULSEWIDTH_US 544     // 최소 펄스 폭 (0도)
#define SERVO_MAX_PULSEWIDTH_US 2400    // 최대 펄스 폭 (180도)
#define SERVO_MAX_DEGREE        180

// LEDC 설정
#define LEDC_TIMER              LEDC_TIMER_0
#define LEDC_MODE               LEDC_LOW_SPEED_MODE
#define LEDC_CHANNEL            LEDC_CHANNEL_0
#define LEDC_DUTY_RES           LEDC_TIMER_14_BIT
#define LEDC_FREQUENCY          50      // 서보는 50Hz PWM 사용

static uint32_t angle_to_duty(int angle)
{
    uint32_t pulse_width = SERVO_MIN_PULSEWIDTH_US + 
        (SERVO_MAX_PULSEWIDTH_US - SERVO_MIN_PULSEWIDTH_US) * angle / SERVO_MAX_DEGREE;
    return (pulse_width * ((1 << LEDC_DUTY_RES) - 1)) / 20000;
}

static void servo_init(void)
{
    ledc_timer_config_t ledc_timer = {
        .speed_mode       = LEDC_MODE,
        .timer_num        = LEDC_TIMER,
        .duty_resolution  = LEDC_DUTY_RES,
        .freq_hz          = LEDC_FREQUENCY,
        .clk_cfg          = LEDC_AUTO_CLK
    };
    ledc_timer_config(&ledc_timer);

    ledc_channel_config_t ledc_channel = {
        .speed_mode     = LEDC_MODE,
        .channel        = LEDC_CHANNEL,
        .timer_sel      = LEDC_TIMER,
        .intr_type      = LEDC_INTR_DISABLE,
        .gpio_num       = SERVO_GPIO,
        .duty           = 0,
        .hpoint         = 0
    };
    ledc_channel_config(&ledc_channel);
}

static void servo_set_angle(int angle)
{
    if (angle < 0) angle = 0;
    if (angle > SERVO_MAX_DEGREE) angle = SERVO_MAX_DEGREE;
    
    uint32_t duty = angle_to_duty(angle);
    ledc_set_duty(LEDC_MODE, LEDC_CHANNEL, duty);
    ledc_update_duty(LEDC_MODE, LEDC_CHANNEL);
}
```

### 3) 서보 배선

| 서보 선 | ESP32 핀 |
|---------|----------|
| 빨간선 (VCC) | 5V (VIN) |
| 갈색/검정선 (GND) | GND |
| 주황/노란선 (Signal) | GPIO 22 |

---

## 유용한 명령어

| 명령어 | 설명 |
|--------|------|
| `idf.py menuconfig` | 프로젝트 설정 |
| `idf.py fullclean` | 빌드 폴더 완전 삭제 |
| `idf.py set-target esp32s3` | 타겟 칩 변경 |
| `idf.py size` | 바이너리 크기 분석 |

## 포트 권한 문제 해결

```bash
sudo usermod -a -G dialout $USER
# 로그아웃 후 다시 로그인
```
