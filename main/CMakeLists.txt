idf_component_register(SRCS "servo_main.c"
                       PRIV_REQUIRES spi_flash esp_driver_ledc
                       INCLUDE_DIRS "")
