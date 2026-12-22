package com.smartirrigation.sensor.repository;

import com.smartirrigation.sensor.entity.Sensor;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface SensorRepository extends JpaRepository<Sensor, Long> {
    List<Sensor> findByZoneId(Long zoneId);
    Optional<Sensor> findBySensorId(String sensorId);
    List<Sensor> findByStatus(Sensor.Status status);
}
