package com.smartirrigation.schedule.repository;

import com.smartirrigation.schedule.entity.IrrigationSchedule;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface IrrigationScheduleRepository extends JpaRepository<IrrigationSchedule, Long> {
    List<IrrigationSchedule> findByFarmId(Long farmId);
    List<IrrigationSchedule> findByEnabledTrue();
    Optional<IrrigationSchedule> findByIdAndFarmId(Long id, Long farmId);
}
