package com.smartirrigation.control.repository;

import com.smartirrigation.control.entity.Pump;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface PumpRepository extends JpaRepository<Pump, Long> {
    List<Pump> findByFarmId(Long farmId);
    List<Pump> findByState(Pump.State state);
    Optional<Pump> findByFarmIdAndPumpId(Long farmId, String pumpId);

    /** Row lock so two simultaneous start commands cannot both pass the duplicate check. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select p from Pump p where p.farmId = :farmId and p.pumpId = :pumpId")
    Optional<Pump> lockByFarmIdAndPumpId(@Param("farmId") Long farmId, @Param("pumpId") String pumpId);
}
