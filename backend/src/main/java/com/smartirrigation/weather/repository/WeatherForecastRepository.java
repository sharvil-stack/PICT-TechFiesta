package com.smartirrigation.weather.repository;

import com.smartirrigation.weather.entity.WeatherForecast;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.LocalDate;
import java.util.List;

public interface WeatherForecastRepository extends JpaRepository<WeatherForecast, Long> {
    List<WeatherForecast> findByFarmIdAndForecastDateGreaterThanEqualOrderByForecastDateAsc(Long farmId, LocalDate from);
    void deleteByFarmId(Long farmId);
}
