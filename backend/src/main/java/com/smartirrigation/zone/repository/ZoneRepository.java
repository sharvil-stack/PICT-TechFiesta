package com.smartirrigation.zone.repository;

import com.smartirrigation.zone.entity.Zone;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface ZoneRepository extends JpaRepository<Zone, Long> {
    List<Zone> findByFarmId(Long farmId);
    Optional<Zone> findByIdAndFarmId(Long id, Long farmId);
    boolean existsByCropIgnoreCase(String crop);
    boolean existsBySoilTypeIgnoreCase(String soilType);
}