package com.smartirrigation.history.repository;

import com.smartirrigation.history.entity.IrrigationEvent;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface IrrigationEventRepository extends JpaRepository<IrrigationEvent, Long> {
    List<IrrigationEvent> findByStatus(IrrigationEvent.Status status);
    List<IrrigationEvent> findByFarmIdAndStatus(Long farmId, IrrigationEvent.Status status);
    List<IrrigationEvent> findByFarmIdAndPumpIdAndStatus(Long farmId, String pumpId, IrrigationEvent.Status status);
    Optional<IrrigationEvent> findFirstByZoneIdAndStatus(Long zoneId, IrrigationEvent.Status status);
    boolean existsByZoneIdAndStatus(Long zoneId, IrrigationEvent.Status status);
    boolean existsByFarmIdAndPumpIdAndStatus(Long farmId, String pumpId, IrrigationEvent.Status status);
    boolean existsByFarmIdAndValveIdAndStatus(Long farmId, String valveId, IrrigationEvent.Status status);
    List<IrrigationEvent> findByFarmIdAndStartedAtBetweenOrderByStartedAtDesc(Long farmId, Instant from, Instant to,
                                                                             Pageable page);
    List<IrrigationEvent> findByFarmIdAndZoneIdAndStartedAtBetweenOrderByStartedAtDesc(Long farmId, Long zoneId,
                                                                                      Instant from, Instant to,
                                                                                      Pageable page);
    List<IrrigationEvent> findByFarmIdAndStartedAtBetween(Long farmId, Instant from, Instant to);
}
