package com.smartirrigation.farm.service;

import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.repository.FarmRepository;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class FarmServiceTest {

    @Test
    void cannotReadAnotherFarmersFarm() {
        FarmRepository farms = mock(FarmRepository.class);
        when(farms.findByIdAndOwnerId(1L, 2L)).thenReturn(Optional.empty());

        assertThrows(ResourceNotFoundException.class, () -> new FarmService(farms).get(2L, 1L));
    }
}
