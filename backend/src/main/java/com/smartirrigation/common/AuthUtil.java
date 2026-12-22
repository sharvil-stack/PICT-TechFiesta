package com.smartirrigation.common;

import org.springframework.security.oauth2.jwt.Jwt;

public final class AuthUtil {
    private AuthUtil() {
    }

    public static Long userId(Jwt jwt) {
        return Long.valueOf(jwt.getSubject());
    }
}
