package com.smartirrigation.weather.service;

import com.smartirrigation.calculation.IrrigationCalculator;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.weather.entity.WeatherForecast;
import com.smartirrigation.weather.entity.WeatherObservation;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Deterministic per farm and hour, so repeated calls in the same hour agree with each other. */
@Component
public class SimulatedWeatherProvider implements WeatherProvider {

    private static final String[] DRY = {"CLEAR", "PARTLY_CLOUDY", "CLOUDY"};
    private final ZoneId zone;

    public SimulatedWeatherProvider(@Value("${app.timezone:Asia/Kolkata}") String timezone) {
        this.zone = ZoneId.of(timezone);
    }

    @Override
    public String name() {
        return "SIMULATED";
    }

    @Override
    public WeatherObservation current(Farm farm) {
        Instant now = Instant.now();
        Random rnd = new Random(farm.getId() * 31 + now.getEpochSecond() / 3600);
        BigDecimal temp = d(24 + rnd.nextDouble() * 12);
        boolean rainy = rnd.nextInt(10) == 0;
        BigDecimal rain = rainy ? d(2 + rnd.nextDouble() * 25) : BigDecimal.ZERO.setScale(2);
        String conditions = rainy ? "RAIN" : DRY[rnd.nextInt(DRY.length)];
        return new WeatherObservation(farm.getId(), temp, d(40 + rnd.nextDouble() * 45), rain,
                IrrigationCalculator.estimateEt0(temp), conditions, name(), now);
    }

    @Override
    public List<WeatherForecast> forecast(Farm farm, int days) {
        LocalDate today = LocalDate.now(zone);
        Instant now = Instant.now();
        List<WeatherForecast> out = new ArrayList<>();
        for (int i = 0; i < days; i++) {
            LocalDate day = today.plusDays(i);
            Random rnd = new Random(farm.getId() * 17 + day.toEpochDay());
            double min = 20 + rnd.nextDouble() * 6;
            double max = min + 6 + rnd.nextDouble() * 6;
            boolean rainy = rnd.nextInt(5) == 0;
            out.add(new WeatherForecast(farm.getId(), day, d(min), d(max), d(40 + rnd.nextDouble() * 45),
                    rainy ? d(3 + rnd.nextDouble() * 30) : BigDecimal.ZERO.setScale(2),
                    d(rainy ? 60 + rnd.nextDouble() * 35 : rnd.nextDouble() * 25),
                    rainy ? "RAIN" : DRY[rnd.nextInt(DRY.length)], name(), now));
        }
        return out;
    }

    private static BigDecimal d(double v) {
        return BigDecimal.valueOf(v).setScale(2, RoundingMode.HALF_UP);
    }
}
