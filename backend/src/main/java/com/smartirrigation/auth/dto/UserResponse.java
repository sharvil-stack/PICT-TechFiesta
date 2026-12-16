package com.smartirrigation.auth.dto;

public record UserResponse(Long id, String fullName, String email, String role, String language) {
}