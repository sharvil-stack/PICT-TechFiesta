package com.smartirrigation.auth.controller;

import com.smartirrigation.auth.dto.LoginRequest;
import com.smartirrigation.auth.dto.LoginResponse;
import com.smartirrigation.auth.dto.RegisterRequest;
import com.smartirrigation.auth.dto.UpdateLanguageRequest;
import com.smartirrigation.auth.dto.UpdateProfileRequest;
import com.smartirrigation.auth.dto.UserResponse;
import com.smartirrigation.auth.service.AuthService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public UserResponse register(@Valid @RequestBody RegisterRequest request) {
        return authService.register(request);
    }

    @PostMapping("/login")
    public LoginResponse login(@Valid @RequestBody LoginRequest request) {
        return authService.login(request);
    }

    /** Cancels the token used for this call. The app should also discard it. */
    @PostMapping("/logout")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void logout(@AuthenticationPrincipal Jwt jwt) {
        authService.logout(jwt);
    }

    @GetMapping("/me")
    public UserResponse me(@AuthenticationPrincipal Jwt jwt) {
        return authService.profile(userId(jwt));
    }

    @PutMapping("/me")
    public UserResponse updateProfile(@AuthenticationPrincipal Jwt jwt,
                                      @Valid @RequestBody UpdateProfileRequest request) {
        return authService.updateProfile(userId(jwt), request);
    }

    @PutMapping("/me/language")
    public UserResponse updateLanguage(@AuthenticationPrincipal Jwt jwt,
                                       @Valid @RequestBody UpdateLanguageRequest request) {
        return authService.updateLanguage(userId(jwt), request);
    }
}