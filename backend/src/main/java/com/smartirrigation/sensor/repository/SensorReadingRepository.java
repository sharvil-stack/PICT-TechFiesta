package com.smartirrigation.sensor.repository;

import com.smartirrigation.sensor.entity.SensorReading;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface SensorReadingRepository extends JpaRepository<SensorReading, Long> {
    Optional<SensorReading> findFirstByZoneIdOrderByRecordedAtDesc(Long zoneId);
    List<SensorReading> findByZoneIdAndRecordedAtBetweenOrderByRecordedAtDesc(Long zoneId, Instant from, Instant to,
                                                                             Pageable page);
    List<SensorReading> findByZoneIdAndRecordedAtBetween(Long zoneId, Instant from, Instant to);
}
