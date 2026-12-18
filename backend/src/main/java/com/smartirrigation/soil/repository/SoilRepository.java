package com.smartirrigation.soil.repository;

import com.smartirrigation.soil.entity.Soil;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface SoilRepository extends JpaRepository<Soil, Long> {
    Optional<Soil> findBySoilTypeIgnoreCase(String soilType);
}