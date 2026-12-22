package com.smartirrigation.common;

import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.stereotype.Component;

/** Single place that decides "does this farmer own this farm/zone?". Not-owned looks like not-found. */
@Component
public class OwnershipGuard {

    private final FarmRepository farms;
    private final ZoneRepository zones;

    public OwnershipGuard(FarmRepository farms, ZoneRepository zones) {
        this.farms = farms;
        this.zones = zones;
    }

    public Farm requireFarm(Long ownerId, Long farmId) {
        return farms.findByIdAndOwnerId(farmId, ownerId)
                .orElseThrow(() -> new ResourceNotFoundException("Farm not found"));
    }

    public Zone requireZone(Long ownerId, Long farmId, Long zoneId) {
        requireFarm(ownerId, farmId);
        return zones.findByIdAndFarmId(zoneId, farmId)
                .orElseThrow(() -> new ResourceNotFoundException("Zone not found"));
    }
}
