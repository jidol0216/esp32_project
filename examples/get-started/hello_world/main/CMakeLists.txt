idf_component_register(SRCS "hello_world_main.c"
                       PRIV_REQUIRES spi_flash esp_driver_ledc esp_adc esp_driver_uart
                       INCLUDE_DIRS "")
