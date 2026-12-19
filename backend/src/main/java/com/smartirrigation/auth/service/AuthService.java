package com.smartirrigation.auth.service;

import com.smartirrigation.auth.dto.*;
import com.smartirrigation.user.entity.User;
import com.smartirrigation.user.repository.UserRepository;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AuthService {

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final TokenService tokens;
    private final TokenBlocklist blocklist;

    public AuthService(UserRepository users, PasswordEncoder encoder, TokenService tokens,
                       TokenBlocklist blocklist) {
        this.users = users;
        this.encoder = encoder;
        this.tokens = tokens;
        this.blocklist = blocklist;
    }

    public UserResponse register(RegisterRequest request) {
        String email = request.email().toLowerCase();
        if (users.existsByEmail(email)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Email already registered");
        }
        String language = request.language() == null ? "en" : request.language();
        User user = users.save(new User(request.fullName(), email,
                encoder.encode(request.password()), language));
        return toResponse(user);
    }

    public LoginResponse login(LoginRequest request) {
        User user = users.findByEmail(request.email().toLowerCase())
                .filter(u -> encoder.matches(request.password(), u.getPasswordHash()))
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.UNAUTHORIZED, "Wrong email or password"));
        return new LoginResponse(tokens.createToken(user));
    }

    public void logout(Jwt jwt) {
        blocklist.revoke(jwt.getId(), jwt.getExpiresAt());
    }

    public UserResponse profile(Long userId) {
        return toResponse(find(userId));
    }

    public UserResponse updateProfile(Long userId, UpdateProfileRequest request) {
        User user = find(userId);
        user.updateProfile(request.fullName(), request.language());
        return toResponse(users.save(user));
    }

    public UserResponse updateLanguage(Long userId, UpdateLanguageRequest request) {
        User user = find(userId);
        user.changeLanguage(request.language());
        return toResponse(users.save(user));
    }

    private User find(Long userId) {
        return users.findById(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));
    }

    private UserResponse toResponse(User user) {
        return new UserResponse(user.getId(), user.getFullName(), user.getEmail(),
                user.getRole().name(), user.getPreferredLanguage());
    }
}