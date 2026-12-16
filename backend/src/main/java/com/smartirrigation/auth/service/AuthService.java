package com.smartirrigation.auth.service;

import com.smartirrigation.auth.dto.RegisterRequest;
import com.smartirrigation.auth.dto.UserResponse;
import com.smartirrigation.user.entity.User;
import com.smartirrigation.user.repository.UserRepository;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AuthService {

    private final UserRepository users;
    private final PasswordEncoder encoder;

    public AuthService(UserRepository users, PasswordEncoder encoder) {
        this.users = users;
        this.encoder = encoder;
    }

    public UserResponse register(RegisterRequest request) {
        String email = request.email().toLowerCase();
        if (users.existsByEmail(email)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Email already registered");
        }
        String language = request.language() == null ? "en" : request.language();
        User user = users.save(new User(request.fullName(), email,
                encoder.encode(request.password()), language));
        return new UserResponse(user.getId(), user.getFullName(), user.getEmail(),
                user.getRole().name(), user.getPreferredLanguage());
    }
}