package com.smartirrigation.report.repository;

import com.smartirrigation.report.entity.WeeklyReport;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.LocalDate;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

public interface WeeklyReportRepository extends JpaRepository<WeeklyReport, Long> {
    List<WeeklyReport> findByFarmIdOrderByWeekStartDesc(Long farmId);
    Optional<WeeklyReport> findFirstByFarmIdOrderByWeekStartDesc(Long farmId);
    Optional<WeeklyReport> findByFarmIdAndWeekStart(Long farmId, LocalDate weekStart);
    Optional<WeeklyReport> findByIdAndFarmId(Long id, Long farmId);
    List<WeeklyReport> findByFarmIdInAndStatusOrderByWeekStartDesc(Collection<Long> farmIds, WeeklyReport.Status status);
}
