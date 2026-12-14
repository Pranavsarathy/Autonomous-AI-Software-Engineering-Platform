package com.devmind.controller;

import com.devmind.domain.entity.SessionEntity;
import com.devmind.domain.entity.UserEntity;
import com.devmind.domain.repo.GitHubAccountRepository;
import com.devmind.domain.repo.SessionRepository;
import com.devmind.domain.repo.UserRepository;
import com.devmind.security.JwtService;
import com.devmind.service.AuditService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {

    private final UserRepository userRepo;
    private final SessionRepository sessionRepo;
    private final GitHubAccountRepository gitHubAccountRepo;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final AuditService auditService;

    public AuthController(
            UserRepository userRepo,
            SessionRepository sessionRepo,
            GitHubAccountRepository gitHubAccountRepo,
            PasswordEncoder passwordEncoder,
            JwtService jwtService,
            AuditService auditService
    ) {
        this.userRepo = userRepo;
        this.sessionRepo = sessionRepo;
        this.gitHubAccountRepo = gitHubAccountRepo;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.auditService = auditService;
    }

    public record RegisterRequest(
            @NotBlank @Email String email,
            @NotBlank @Size(min = 3, max = 50) String username,
            @NotBlank @Size(min = 8, max = 128) String password,
            String fullName
    ) {}

    public record LoginRequest(
            @NotBlank String email,
            @NotBlank String password
    ) {}

    public record RefreshRequest(@NotBlank String refreshToken) {}

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Object> register(@Valid @RequestBody RegisterRequest req, HttpServletRequest http) {
        if (userRepo.existsByEmailIgnoreCase(req.email())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Email already registered");
        }
        if (userRepo.existsByUsernameIgnoreCase(req.username())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Username already taken");
        }

        UserEntity user = new UserEntity();
        user.setEmail(req.email().trim().toLowerCase());
        user.setUsername(req.username().trim());
        user.setPasswordHash(passwordEncoder.encode(req.password()));
        user.setFullName(req.fullName() != null ? req.fullName().trim() : req.username().trim());
        user = userRepo.save(user);

        auditService.log(user.getId(), "USER_REGISTERED", "USER", user.getId().toString(), http.getRemoteAddr());
        return issueSessionTokens(user, http);
    }

    @PostMapping("/login")
    public Map<String, Object> login(@Valid @RequestBody LoginRequest req, HttpServletRequest http) {
        UserEntity user = userRepo.findByEmailIgnoreCase(req.email().trim())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid credentials"));

        if (!passwordEncoder.matches(req.password(), user.getPasswordHash())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid credentials");
        }

        auditService.log(user.getId(), "USER_LOGIN", "USER", user.getId().toString(), http.getRemoteAddr());
        return issueSessionTokens(user, http);
    }

    @PostMapping("/refresh")
    public Map<String, Object> refresh(@Valid @RequestBody RefreshRequest req, HttpServletRequest http) {
        String hash = jwtService.hashToken(req.refreshToken());
        SessionEntity session = sessionRepo.findByRefreshTokenHash(hash)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid refresh token"));

        if (session.getRevokedAt() != null || session.getExpiresAt().isBefore(Instant.now())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Refresh token expired or revoked");
        }

        // Rotate refresh token
        session.setRevokedAt(Instant.now());
        sessionRepo.save(session);

        UserEntity user = userRepo.findById(session.getUserId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User not found"));

        return issueSessionTokens(user, http);
    }

    @PostMapping("/logout")
    public Map<String, Object> logout(@RequestBody(required = false) RefreshRequest req, Authentication auth) {
        if (req != null && req.refreshToken() != null) {
            sessionRepo.findByRefreshTokenHash(jwtService.hashToken(req.refreshToken()))
                    .ifPresent(s -> {
                        s.setRevokedAt(Instant.now());
                        sessionRepo.save(s);
                    });
        }
        if (auth != null) {
            auditService.log((UUID) auth.getPrincipal(), "USER_LOGOUT", "SESSION", "", "");
        }
        return Map.of("loggedOut", true);
    }

    @PostMapping("/guest")
    public Map<String, Object> guest(HttpServletRequest http) {
        UserEntity user = userRepo.findByEmailIgnoreCase("guest@devmind.ai").orElseGet(() -> {
            UserEntity g = new UserEntity();
            g.setEmail("guest@devmind.ai");
            g.setUsername("guest");
            g.setFullName("Guest Engineer");
            g.setPasswordHash(passwordEncoder.encode(UUID.randomUUID().toString()));
            return userRepo.save(g);
        });
        auditService.log(user.getId(), "GUEST_LOGIN", "USER", user.getId().toString(), http.getRemoteAddr());
        return issueSessionTokens(user, http);
    }

    @GetMapping("/me")
    public Map<String, Object> me(Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        UserEntity user = userRepo.findById(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));
        var gh = gitHubAccountRepo.findByUserId(userId);
        return Map.of(
                "id", user.getId(),
                "email", user.getEmail(),
                "username", user.getUsername(),
                "fullName", user.getFullName() != null ? user.getFullName() : "",
                "role", user.getRole(),
                "githubConnected", gh.isPresent(),
                "githubUsername", gh.map(g -> g.getGithubUsername()).orElse("")
        );
    }

    private Map<String, Object> issueSessionTokens(UserEntity user, HttpServletRequest http) {
        String accessToken = jwtService.generateAccessToken(user.getId(), user.getEmail(), user.getRole());
        String rawRefresh = UUID.randomUUID() + "." + UUID.randomUUID();

        SessionEntity session = new SessionEntity();
        session.setUserId(user.getId());
        session.setRefreshTokenHash(jwtService.hashToken(rawRefresh));
        session.setExpiresAt(Instant.now().plusMillis(jwtService.getRefreshExpirationMs()));
        session.setIpAddress(http.getRemoteAddr());
        session.setUserAgent(http.getHeader("User-Agent"));
        sessionRepo.save(session);

        return Map.of(
                "accessToken", accessToken,
                "refreshToken", rawRefresh,
                "user", Map.of(
                        "id", user.getId(),
                        "email", user.getEmail(),
                        "username", user.getUsername(),
                        "fullName", user.getFullName() != null ? user.getFullName() : "",
                        "role", user.getRole()
                )
        );
    }
}
