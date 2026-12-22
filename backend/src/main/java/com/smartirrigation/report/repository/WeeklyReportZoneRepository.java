package com.smartirrigation.report.repository;

import com.smartirrigation.report.entity.WeeklyReportZone;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface WeeklyReportZoneRepository extends JpaRepository<WeeklyReportZone, Long> {
    List<WeeklyReportZone> findByReportId(Long reportId);
}
