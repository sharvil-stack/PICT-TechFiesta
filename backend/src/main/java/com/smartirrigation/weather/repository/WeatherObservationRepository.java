package com.smartirrigation.weather.repository;

import com.smartirrigation.weather.entity.WeatherObservation;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface WeatherObservationRepository extends JpaRepository<WeatherObservation, Long> {
    Optional<WeatherObservation> findFirstByFarmIdOrderByObservedAtDesc(Long farmId);
    List<WeatherObservation> findByFarmIdAndObservedAtBetweenOrderByObservedAtDesc(Long farmId, Instant from,
                                                                                  Instant to, Pageable page);
    List<WeatherObservation> findByFarmIdAndObservedAtBetween(Long farmId, Instant from, Instant to);
}
