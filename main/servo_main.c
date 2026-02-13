/*
 * SPDX-FileCopyrightText: 2010-2022 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: CC0-1.0
 */

#include <stdio.h>
#include <inttypes.h>
#include "sdkconfig.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_system.h"
#include "driver/ledc.h"

// 서보 모터 설정
#define SERVO_GPIO          22          // 서보 신호 핀 (변경 가능)
#define SERVO_MIN_PULSEWIDTH_US 544     // 최소 펄스 폭 (0도) - SG90 기준
#define SERVO_MAX_PULSEWIDTH_US 2400    // 최대 펄스 폭 (180도) - SG90 기준
#define SERVO_MAX_DEGREE        180     // 최대 각도

// LEDC 설정
#define LEDC_TIMER              LEDC_TIMER_0
#define LEDC_MODE               LEDC_LOW_SPEED_MODE
#define LEDC_CHANNEL            LEDC_CHANNEL_0
#define LEDC_DUTY_RES           LEDC_TIMER_14_BIT  // 더 높은 해상도
#define LEDC_FREQUENCY          50      // 서보는 50Hz PWM 사용

static uint32_t angle_to_duty(int angle)
{
    uint32_t pulse_width = SERVO_MIN_PULSEWIDTH_US + 
        (SERVO_MAX_PULSEWIDTH_US - SERVO_MIN_PULSEWIDTH_US) * angle / SERVO_MAX_DEGREE;
    // 듀티 = (펄스 폭 / 주기) * 최대 듀티값
    // 주기 = 1000000us / 50Hz = 20000us
    return (pulse_width * ((1 << LEDC_DUTY_RES) - 1)) / 20000;
}

static void servo_init(void)
{
    // LEDC 타이머 설정
    ledc_timer_config_t ledc_timer = {
        .speed_mode       = LEDC_MODE,
        .timer_num        = LEDC_TIMER,
        .duty_resolution  = LEDC_DUTY_RES,
        .freq_hz          = LEDC_FREQUENCY,
        .clk_cfg          = LEDC_AUTO_CLK
    };
    ledc_timer_config(&ledc_timer);

    // LEDC 채널 설정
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

void app_main(void)
{
    printf("Hello world!\n");

    /* Print chip information */
    esp_chip_info_t chip_info;
    uint32_t flash_size;
    esp_chip_info(&chip_info);
    printf("This is %s chip with %d CPU core(s), %s%s%s%s, ",
           CONFIG_IDF_TARGET,
           chip_info.cores,
           (chip_info.features & CHIP_FEATURE_WIFI_BGN) ? "WiFi/" : "",
           (chip_info.features & CHIP_FEATURE_BT) ? "BT" : "",
           (chip_info.features & CHIP_FEATURE_BLE) ? "BLE" : "",
           (chip_info.features & CHIP_FEATURE_IEEE802154) ? ", 802.15.4 (Zigbee/Thread)" : "");

    unsigned major_rev = chip_info.revision / 100;
    unsigned minor_rev = chip_info.revision % 100;
    printf("silicon revision v%d.%d, ", major_rev, minor_rev);
    if(esp_flash_get_size(NULL, &flash_size) != ESP_OK) {
        printf("Get flash size failed");
        return;
    }

    printf("%" PRIu32 "MB %s flash\n", flash_size / (uint32_t)(1024 * 1024),
           (chip_info.features & CHIP_FEATURE_EMB_FLASH) ? "embedded" : "external");

    printf("Minimum free heap size: %" PRIu32 " bytes\n", esp_get_minimum_free_heap_size());

    // 서보 모터 초기화
    printf("Initializing servo on GPIO %d...\n", SERVO_GPIO);
    servo_init();

    // 서보 모터 움직이기
    printf("Moving servo!\n");
    
    // 먼저 90도 중간 위치로
    printf("Moving to center (90 degrees)...\n");
    servo_set_angle(90);
    vTaskDelay(1000 / portTICK_PERIOD_MS);

    while (1) {
        // 0도로 이동
        printf("Moving to 0 degrees\n");
        servo_set_angle(0);
        vTaskDelay(1000 / portTICK_PERIOD_MS);
        
        // 180도로 이동
        printf("Moving to 180 degrees\n");
        servo_set_angle(180);
        vTaskDelay(1000 / portTICK_PERIOD_MS);
    }
}
