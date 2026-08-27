/*
 * SPDX-FileCopyrightText: 2010-2022 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: CC0-1.0
 */

#include <stdio.h>
#include <inttypes.h>
#include <math.h>
#include <string.h>
#include "sdkconfig.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_chip_info.h"
#include "esp_flash.h"
#include "esp_system.h"
#include "esp_adc/adc_oneshot.h"
#include "driver/uart.h"

// 적외선 센서 설정 (GP2Y0A21YK0F)
#define IR_SENSOR_ADC_CHANNEL   ADC_CHANNEL_4   // ADC1_4 (GPIO32)
#define IR_SENSOR_ADC_UNIT      ADC_UNIT_1      // ADC1 사용
#define IR_SENSOR_ADC_ATTEN     ADC_ATTEN_DB_12 // 12dB 감쇠 (0-3.3V 측정)
// 샘플링 및 보정 설정
#define SAMPLE_COUNT 5
// 보정식: corrected = CALIB_A * distance + CALIB_B
#define CALIB_A 1.0f
#define CALIB_B 0.0f

static adc_oneshot_unit_handle_t adc1_handle = NULL;

static void ir_sensor_init(void)
{
    // ADC 설정
    adc_oneshot_unit_init_cfg_t init_config = {
        .unit_id = IR_SENSOR_ADC_UNIT,
    };
    adc_oneshot_new_unit(&init_config, &adc1_handle);
    
    // ADC 채널 설정
    adc_oneshot_chan_cfg_t config = {
        .bitwidth = ADC_BITWIDTH_12,
        .atten = IR_SENSOR_ADC_ATTEN,
    };
    adc_oneshot_config_channel(adc1_handle, IR_SENSOR_ADC_CHANNEL, &config);
    
    printf("IR Sensor (GP2Y0A21YK0F) initialized on ADC1_4 (GPIO32)\n");
}

// 아날로그 값을 거리(cm)로 변환하는 함수
// GP2Y0A21YK0F: Vout = 27.86 * distance^(-1.15) (대략적인 공식)
static float analog_to_distance(int adc_value)
{
    // ADC 값을 전압으로 변환 (0-4095 -> 0-3.3V)
    float voltage = (adc_value / 4095.0) * 3.3;

    // Very small ADC values mean no valid reflection (no detection)
    if (adc_value < 50) {
        return -1.0f; // indicate no detection
    }

    // GP2Y0A21YK0F의 특성 곡선을 이용한 거리 계산
    // Vout = 27.86 / distance^1.15
    // distance = (27.86 / Vout)^(1/1.15)
    if (voltage <= 0.0f) {
        return -1.0f;
    }

    float distance = 27.86f / voltage;
    distance = powf(distance, 1.0f / 1.15f);

    return distance;
}

static void ir_sensor_read_task(void *pvParameters)
{
    float samples[SAMPLE_COUNT] = {0};
    int idx = 0;
    int filled = 0;

    while (1) {
        int adc_value = 0;

        // ADC 값 읽기
        adc_oneshot_read(adc1_handle, IR_SENSOR_ADC_CHANNEL, &adc_value);

        // 거리 계산
        float distance = analog_to_distance(adc_value);

        if (distance < 0.0f) {
            // 감지 실패
            printf("{\"distance\": -1, \"status\": \"no_detection\"}\n");
        } else {
            // 보정 적용
            float corrected = CALIB_A * distance + CALIB_B;

            // 버퍼에 추가
            samples[idx] = corrected;
            idx = (idx + 1) % SAMPLE_COUNT;
            if (filled < SAMPLE_COUNT) filled++;

            // 평균 계산
            float sum = 0.0f;
            for (int i = 0; i < filled; i++) sum += samples[i];
            float mean = sum / (float)filled;

            // JSON 형식으로 출력 (Python에서 파싱하기 쉽게)
            printf("{\"distance\": %.2f, \"status\": \"ok\"}\n", mean);
        }

        vTaskDelay(200 / portTICK_PERIOD_MS);
    }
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

    // 적외선 센서 초기화
    ir_sensor_init();

    // 적외선 센서 읽기 태스크 생성
    xTaskCreate(ir_sensor_read_task, "ir_sensor_task", 2048, NULL, 5, NULL);
    
    printf("Initialization complete!\n");
}
