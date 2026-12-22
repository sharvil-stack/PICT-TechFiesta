package com.smartirrigation.zone.service;

import com.smartirrigation.crop.repository.CropRepository;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.soil.repository.SoilRepository;
import com.smartirrigation.zone.dto.ZoneRequest;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ZoneServiceTest {

    @Test
    void rejectsUnknownCrop() {
        ZoneRepository zones = mock(ZoneRepository.class);
        FarmRepository farms = mock(FarmRepository.class);
        CropRepository crops = mock(CropRepository.class);
        SoilRepository soils = mock(SoilRepository.class);
        when(farms.findByIdAndOwnerId(1L, 7L)).thenReturn(Optional.of(mock(Farm.class)));
        when(crops.findByNameIgnoreCase("Banana")).thenReturn(Optional.empty());

        ZoneRequest request = new ZoneRequest("Zone A", BigDecimal.valueOf(500), "Banana", "LOAM",
                Zone.GrowthStage.MID_SEASON, new BigDecimal("0.6"), new BigDecimal("0.9"),
                null, null, Zone.Status.ACTIVE);

        ZoneService service = new ZoneService(zones, farms, crops, soils);
        assertThrows(ResponseStatusException.class, () -> service.create(7L, 1L, request));
    }
}