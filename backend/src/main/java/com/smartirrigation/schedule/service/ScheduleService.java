package com.smartirrigation.schedule.service;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.schedule.dto.ScheduleDtos.*;
import com.smartirrigation.schedule.entity.IrrigationSchedule;
import com.smartirrigation.schedule.repository.IrrigationScheduleRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class ScheduleService {

    private final IrrigationScheduleRepository schedules;
    private final OwnershipGuard guard;

    public ScheduleService(IrrigationScheduleRepository schedules, OwnershipGuard guard) {
        this.schedules = schedules;
        this.guard = guard;
    }

    @Transactional
    public ScheduleResponse create(Long ownerId, Long farmId, ScheduleRequest r) {
        guard.requireZone(ownerId, farmId, r.zoneId());
        return ScheduleResponse.from(schedules.save(new IrrigationSchedule(farmId, r.zoneId(), r.daysOfWeek(),
                r.startTime(), r.targetVolumeLitres(), r.enabled() == null || r.enabled())));
    }

    public List<ScheduleResponse> list(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        return schedules.findByFarmId(farmId).stream().map(ScheduleResponse::from).toList();
    }

    @Transactional
    public ScheduleResponse update(Long ownerId, Long farmId, Long id, ScheduleRequest r) {
        guard.requireZone(ownerId, farmId, r.zoneId());
        IrrigationSchedule s = find(farmId, id);
        s.update(r.zoneId(), r.daysOfWeek(), r.startTime(), r.targetVolumeLitres(),
                r.enabled() == null || r.enabled());
        return ScheduleResponse.from(schedules.save(s));
    }

    @Transactional
    public void delete(Long ownerId, Long farmId, Long id) {
        guard.requireFarm(ownerId, farmId);
        schedules.delete(find(farmId, id));
    }

    private IrrigationSchedule find(Long farmId, Long id) {
        return schedules.findByIdAndFarmId(id, farmId)
                .orElseThrow(() -> new ResourceNotFoundException("Schedule not found"));
    }
}
