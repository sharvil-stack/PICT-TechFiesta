package com.smartirrigation.history.repository;

import com.smartirrigation.history.entity.RecommendationRecord;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface RecommendationRecordRepository extends JpaRepository<RecommendationRecord, Long> {
    List<RecommendationRecord> findByFarmIdOrderByCreatedAtDesc(Long farmId, Pageable page);
    Optional<RecommendationRecord> findByIdAndFarmId(Long id, Long farmId);
    boolean existsByZoneIdAndStatusAndCreatedAtAfter(Long zoneId, RecommendationRecord.Status status, Instant after);
    long countByFarmIdAndCreatedAtBetween(Long farmId, Instant from, Instant to);
}
