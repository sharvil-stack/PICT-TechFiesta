package com.smartirrigation.auth.service;

import org.springframework.stereotype.Component;

import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;


@Component
public class TokenBlocklist {

    private final Map<String, Instant> revoked = new ConcurrentHashMap<>();

    public void revoke(String tokenId, Instant expiresAt) {
        if (tokenId == null) {
            return; // an old token without an id: it simply expires
        }
        Instant now = Instant.now();
        revoked.values().removeIf(expiry -> expiry.isBefore(now));
        revoked.put(tokenId, expiresAt == null ? now.plusSeconds(3600) : expiresAt);
    }

    public boolean isRevoked(String tokenId) {
        return tokenId != null && revoked.containsKey(tokenId);
    }
}