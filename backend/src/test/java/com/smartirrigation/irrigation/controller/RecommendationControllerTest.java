package com.smartirrigation.irrigation.controller;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(RecommendationController.class)
@AutoConfigureMockMvc(addFilters = false)
class RecommendationControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void returnsMockRecommendation() throws Exception {
        mockMvc.perform(get("/api/irrigation/recommendations/1")).andExpect(status().isOk());
    }

    @Test
    void rejectsZeroFarmId() throws Exception {
        mockMvc.perform(get("/api/irrigation/recommendations/0")).andExpect(status().isBadRequest());
    }
}