package com.smartirrigation.sensor.service;

import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.concurrent.ThreadLocalRandom;

@Component
public class SimulatedSensorDataSource implements SensorDataSource {

    @Override
    public Sample sample(Long zoneId, BigDecimal previousMoisturePct) {
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        double moisture = previousMoisturePct == null
                ? rnd.nextDouble(14, 30)
                : previousMoisturePct.doubleValue() - rnd.nextDouble(0.2, 1.2); // soil slowly dries
        moisture = Math.max(5, Math.min(45, moisture));
        return new Sample(d(moisture), d(rnd.nextDouble(20, 32)), d(rnd.nextDouble(24, 38)),
                d(rnd.nextDouble(35, 80)));
    }

    private static BigDecimal d(double v) {
        return BigDecimal.valueOf(v).setScale(2, RoundingMode.HALF_UP);
    }
}
