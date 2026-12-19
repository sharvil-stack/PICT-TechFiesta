package com.smartirrigation.control.repository;

import com.smartirrigation.control.entity.Valve;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface ValveRepository extends JpaRepository<Valve, Long> {
    List<Valve> findByFarmId(Long farmId);
    Optional<Valve> findByFarmIdAndValveId(Long farmId, String valveId);
}
