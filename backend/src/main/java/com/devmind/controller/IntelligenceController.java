package com.devmind.controller;

import com.devmind.domain.entity.*;
import com.devmind.domain.repo.*;
import com.devmind.service.AiEngineClient;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.*;

@RestController
@RequestMapping("/api/v1/repositories/{repoId}")
public class IntelligenceController {

    private final RepositoryRepository repoRepo;
    private final RepositoryFileRepository fileRepo;
    private final CodeFindingRepository codeFindingRepo;
    private final SecurityFindingRepository securityFindingRepo;
    private final DocumentationRepository docRepo;
    private final AiEngineClient aiEngineClient;

    public IntelligenceController(
            RepositoryRepository repoRepo,
            RepositoryFileRepository fileRepo,
            CodeFindingRepository codeFindingRepo,
            SecurityFindingRepository securityFindingRepo,
            DocumentationRepository docRepo,
            AiEngineClient aiEngineClient
    ) {
        this.repoRepo = repoRepo;
        this.fileRepo = fileRepo;
        this.codeFindingRepo = codeFindingRepo;
        this.securityFindingRepo = securityFindingRepo;
        this.docRepo = docRepo;
        this.aiEngineClient = aiEngineClient;
    }

    @GetMapping("/findings")
    public List<CodeFindingEntity> getFindings(@PathVariable UUID repoId, Authentication auth) {
        verifyOwnership(repoId, (UUID) auth.getPrincipal());
        return codeFindingRepo.findByRepositoryIdOrderByCreatedAtDesc(repoId);
    }

    @GetMapping("/security")
    public Map<String, Object> getSecurity(@PathVariable UUID repoId, Authentication auth) {
        verifyOwnership(repoId, (UUID) auth.getPrincipal());
        List<SecurityFindingEntity> list = securityFindingRepo.findByRepositoryIdOrderByCreatedAtDesc(repoId);
        return Map.of(
                "findings", list,
                "disclaimer", "Automated static analysis identifies common vulnerability patterns (CWE-mapped) but does not guarantee complete security assurance."
        );
    }

    @GetMapping("/architecture")
    public Map<String, Object> getArchitecture(@PathVariable UUID repoId, Authentication auth) {
        verifyOwnership(repoId, (UUID) auth.getPrincipal());
        List<Map<String, String>> files = fileRepo.findByRepositoryIdOrderByFilePathAsc(repoId).stream()
                .map(f -> Map.of("path", f.getFilePath(), "content", f.getContent() != null ? f.getContent() : ""))
                .toList();
        if (files.isEmpty()) {
            return Map.of("dependency_graph", Map.of(), "call_graph", Map.of(), "symbols", List.of());
        }
        return aiEngineClient.postJson("/analyze/repository", Map.of(
                "repository_id", repoId.toString(),
                "files", files
        ));
    }

    @GetMapping("/documentation")
    public List<DocumentationEntity> getDocs(@PathVariable UUID repoId, Authentication auth) {
        verifyOwnership(repoId, (UUID) auth.getPrincipal());
        return docRepo.findByRepositoryIdOrderByUpdatedAtDesc(repoId);
    }

    private void verifyOwnership(UUID repoId, UUID userId) {
        repoRepo.findByIdAndUserId(repoId, userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));
    }
}
