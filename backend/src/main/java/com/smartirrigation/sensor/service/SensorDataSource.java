package com.smartirrigation.sensor.service;

import java.math.BigDecimal;

/**
 * Seam for real hardware. The simulated implementation below generates demo data; an ESP32/MQTT
 * implementation would subscribe to device topics and feed SensorService.ingest(...) instead.
 */
public interface SensorDataSource {

    record Sample(BigDecimal soilMoisturePct, BigDecimal soilTemperatureC,
                  BigDecimal airTemperatureC, BigDecimal humidityPct) {
    }

    Sample sample(Long zoneId, BigDecimal previousMoisturePct);
}
