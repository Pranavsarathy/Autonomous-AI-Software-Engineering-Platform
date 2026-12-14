package com.devmind;

import com.devmind.security.EncryptionService;
import com.devmind.security.JwtService;
import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class JwtAndEncryptionTests {

    @Test
    void jwtRoundTripAndRefreshHashing() {
        JwtService jwt = new JwtService("test-secret-key-must-be-at-least-32-bytes-long", 60000, 120000);
        UUID userId = UUID.randomUUID();
        String token = jwt.generateAccessToken(userId, "dev@devmind.ai", "USER");
        Claims claims = jwt.parseToken(token);
        assertEquals(userId.toString(), claims.getSubject());
        assertEquals("dev@devmind.ai", claims.get("email", String.class));

        String h1 = jwt.hashToken("refresh-abc");
        String h2 = jwt.hashToken("refresh-abc");
        assertEquals(h1, h2);
        assertNotEquals("refresh-abc", h1);
    }

    @Test
    void aesGcmEncryptionRoundTrip() {
        EncryptionService enc = new EncryptionService("test-encryption-key-material-32b");
        String secret = "ghp_exampleSensitiveToken123456";
        String cipher = enc.encrypt(secret);
        assertNotEquals(secret, cipher);
        assertEquals(secret, enc.decrypt(cipher));
    }
}
