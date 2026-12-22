package com.smartirrigation.control.repository;

import com.smartirrigation.control.entity.ControlMode;
import com.smartirrigation.control.entity.FarmControlState;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface FarmControlStateRepository extends JpaRepository<FarmControlState, Long> {
    List<FarmControlState> findByModeInAndEmergencyStoppedFalse(List<ControlMode> modes);
}
