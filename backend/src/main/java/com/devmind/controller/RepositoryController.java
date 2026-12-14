package com.devmind.controller;

import com.devmind.domain.entity.CodeFindingEntity;
import com.devmind.domain.entity.RepositoryEntity;
import com.devmind.domain.entity.RepositoryFileEntity;
import com.devmind.domain.entity.SecurityFindingEntity;
import com.devmind.domain.repo.CodeFindingRepository;
import com.devmind.domain.repo.GitHubAccountRepository;
import com.devmind.domain.repo.RepositoryFileRepository;
import com.devmind.domain.repo.RepositoryRepository;
import com.devmind.domain.repo.SecurityFindingRepository;
import com.devmind.service.AiEngineClient;
import com.devmind.service.AuditService;
import com.devmind.service.GitHubService;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.*;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

@RestController
@RequestMapping("/api/v1/repositories")
public class RepositoryController {

    private final RepositoryRepository repoRepo;
    private final RepositoryFileRepository fileRepo;
    private final CodeFindingRepository codeFindingRepo;
    private final SecurityFindingRepository securityFindingRepo;
    private final GitHubAccountRepository gitHubAccountRepo;
    private final GitHubService gitHubService;
    private final AiEngineClient aiEngineClient;
    private final AuditService auditService;
    private final ObjectMapper objectMapper;

    public RepositoryController(
            RepositoryRepository repoRepo,
            RepositoryFileRepository fileRepo,
            CodeFindingRepository codeFindingRepo,
            SecurityFindingRepository securityFindingRepo,
            GitHubAccountRepository gitHubAccountRepo,
            GitHubService gitHubService,
            AiEngineClient aiEngineClient,
            AuditService auditService,
            ObjectMapper objectMapper
    ) {
        this.repoRepo = repoRepo;
        this.fileRepo = fileRepo;
        this.codeFindingRepo = codeFindingRepo;
        this.securityFindingRepo = securityFindingRepo;
        this.gitHubAccountRepo = gitHubAccountRepo;
        this.gitHubService = gitHubService;
        this.aiEngineClient = aiEngineClient;
        this.auditService = auditService;
        this.objectMapper = objectMapper;
    }

    public record GitHubImportRequest(
            @NotBlank String fullName,
            String branch,
            boolean isPrivate
    ) {}

    public record LocalFileDto(@NotBlank String path, String content) {}

    public record LocalFilesImportRequest(
            @NotBlank String name,
            @NotEmpty List<LocalFileDto> files
    ) {}

    @GetMapping
    public List<Map<String, Object>> list(Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        return repoRepo.findByUserIdOrderByUpdatedAtDesc(userId).stream().map(r -> Map.<String, Object>of(
                "id", r.getId(),
                "name", r.getName(),
                "fullName", r.getFullName(),
                "sourceType", r.getSourceType(),
                "defaultBranch", r.getDefaultBranch(),
                "isPrivate", r.isPrivate(),
                "primaryLanguage", r.getPrimaryLanguage() != null ? r.getPrimaryLanguage() : "Unknown",
                "healthScore", r.getHealthScore(),
                "indexStatus", r.getIndexStatus(),
                "fileCount", fileRepo.countByRepositoryId(r.getId()),
                "findingsCount", codeFindingRepo.countByRepositoryId(r.getId()),
                "updatedAt", r.getUpdatedAt().toString()
        )).toList();
    }

    @PostMapping("/import/github")
    @Transactional
    public Map<String, Object> importFromGitHub(@Valid @RequestBody GitHubImportRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        String branch = (req.branch() != null && !req.branch().isBlank()) ? req.branch() : "main";
        String token = gitHubAccountRepo.findByUserId(userId).isPresent()
                ? gitHubService.getDecryptedToken(userId)
                : null;

        List<Map<String, Object>> tree = gitHubService.fetchRepoTree(token, req.fullName(), branch);
        List<LocalFileDto> files = new ArrayList<>();
        for (Map<String, Object> node : tree) {
            if ("blob".equals(node.get("type"))) {
                String path = String.valueOf(node.get("path"));
                if (isTextCodeFile(path) && files.size() < 60) {
                    String content = gitHubService.fetchFileContent(token, req.fullName(), path, branch);
                    files.add(new LocalFileDto(path, content));
                }
            }
        }
        if (files.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "No indexable source files found in repository");
        }
        String name = req.fullName().contains("/") ? req.fullName().substring(req.fullName().indexOf('/') + 1) : req.fullName();
        return persistAndAnalyzeRepo(userId, name, req.fullName(), "GITHUB", branch, req.isPrivate(), files);
    }

    @PostMapping("/import/zip")
    @Transactional
    public Map<String, Object> importZip(
            @RequestParam("name") String name,
            @RequestParam("file") MultipartFile zipFile,
            Authentication auth
    ) throws IOException {
        UUID userId = (UUID) auth.getPrincipal();
        List<LocalFileDto> files = new ArrayList<>();
        try (ZipInputStream zis = new ZipInputStream(zipFile.getInputStream())) {
            ZipEntry entry;
            while ((entry = zis.getNextEntry()) != null && files.size() < 150) {
                if (entry.isDirectory()) continue;
                String cleanPath = entry.getName().replace("\\", "/");
                if (cleanPath.contains("..")) {
                    throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid path in ZIP: " + cleanPath);
                }
                if (isTextCodeFile(cleanPath) && entry.getSize() < 512_000) {
                    String content = new String(zis.readAllBytes(), StandardCharsets.UTF_8);
                    files.add(new LocalFileDto(cleanPath, content));
                }
            }
        }
        if (files.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "ZIP archive contained no supported source files");
        }
        return persistAndAnalyzeRepo(userId, name, "local/" + name, "ZIP", "main", true, files);
    }

    @PostMapping("/import/files")
    @Transactional
    public Map<String, Object> importFiles(@Valid @RequestBody LocalFilesImportRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        return persistAndAnalyzeRepo(userId, req.name(), "local/" + req.name(), "LOCAL", "main", true, req.files());
    }

    @GetMapping("/{id}")
    public Map<String, Object> getOne(@PathVariable UUID id, Authentication auth) {
        RepositoryEntity r = getOwnedRepo(id, (UUID) auth.getPrincipal());
        return Map.of(
                "id", r.getId(),
                "name", r.getName(),
                "fullName", r.getFullName(),
                "sourceType", r.getSourceType(),
                "defaultBranch", r.getDefaultBranch(),
                "primaryLanguage", r.getPrimaryLanguage() != null ? r.getPrimaryLanguage() : "Unknown",
                "frameworksJson", r.getFrameworksJson(),
                "healthScore", r.getHealthScore(),
                "indexStatus", r.getIndexStatus(),
                "fileCount", fileRepo.countByRepositoryId(r.getId())
        );
    }

    @GetMapping("/{id}/tree")
    public List<Map<String, Object>> getTree(@PathVariable UUID id, Authentication auth) {
        RepositoryEntity r = getOwnedRepo(id, (UUID) auth.getPrincipal());
        return fileRepo.findByRepositoryIdOrderByFilePathAsc(r.getId()).stream().map(f -> Map.<String, Object>of(
                "id", f.getId(),
                "path", f.getFilePath(),
                "language", f.getLanguage() != null ? f.getLanguage() : "Other",
                "lineCount", f.getLineCount(),
                "sizeBytes", f.getSizeBytes(),
                "analysisStatus", f.getAnalysisStatus()
        )).toList();
    }

    @GetMapping("/{id}/files/content")
    public Map<String, Object> getFileContent(
            @PathVariable UUID id,
            @RequestParam("path") String path,
            Authentication auth
    ) {
        RepositoryEntity r = getOwnedRepo(id, (UUID) auth.getPrincipal());
        RepositoryFileEntity file = fileRepo.findByRepositoryIdAndFilePath(r.getId(), path)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "File not found"));
        return Map.of(
                "id", file.getId(),
                "path", file.getFilePath(),
                "language", file.getLanguage() != null ? file.getLanguage() : "Other",
                "lineCount", file.getLineCount(),
                "content", file.getContent() != null ? file.getContent() : ""
        );
    }

    @GetMapping("/{id}/search")
    public List<Map<String, Object>> search(
            @PathVariable UUID id,
            @RequestParam("q") String q,
            Authentication auth
    ) {
        RepositoryEntity r = getOwnedRepo(id, (UUID) auth.getPrincipal());
        String needle = q.toLowerCase();
        List<Map<String, Object>> matches = new ArrayList<>();
        for (RepositoryFileEntity f : fileRepo.findByRepositoryIdOrderByFilePathAsc(r.getId())) {
            String content = f.getContent() != null ? f.getContent() : "";
            String[] lines = content.split("\n");
            for (int i = 0; i < lines.length; i++) {
                if (lines[i].toLowerCase().contains(needle)) {
                    matches.add(Map.of(
                            "filePath", f.getFilePath(),
                            "line", i + 1,
                            "snippet", lines[i].trim()
                    ));
                    if (matches.size() >= 50) return matches;
                }
            }
        }
        return matches;
    }

    @PostMapping("/{id}/index")
    @Transactional
    public Map<String, Object> reindex(@PathVariable UUID id, Authentication auth) {
        RepositoryEntity r = getOwnedRepo(id, (UUID) auth.getPrincipal());
        List<LocalFileDto> files = fileRepo.findByRepositoryIdOrderByFilePathAsc(r.getId()).stream()
                .map(f -> new LocalFileDto(f.getFilePath(), f.getContent() != null ? f.getContent() : ""))
                .toList();
        return runAiAnalysis(r, files);
    }

    @DeleteMapping("/{id}")
    @Transactional
    public Map<String, Object> deleteRepo(@PathVariable UUID id, Authentication auth) {
        RepositoryEntity r = getOwnedRepo(id, (UUID) auth.getPrincipal());
        repoRepo.delete(r);
        auditService.log((UUID) auth.getPrincipal(), "REPOSITORY_DELETED", "REPOSITORY", id.toString(), "");
        return Map.of("deleted", true);
    }

    private RepositoryEntity getOwnedRepo(UUID repoId, UUID userId) {
        return repoRepo.findByIdAndUserId(repoId, userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));
    }

    private Map<String, Object> persistAndAnalyzeRepo(
            UUID userId,
            String name,
            String fullName,
            String sourceType,
            String branch,
            boolean isPrivate,
            List<LocalFileDto> files
    ) {
        RepositoryEntity repo = new RepositoryEntity();
        repo.setUserId(userId);
        repo.setName(name);
        repo.setFullName(fullName);
        repo.setSourceType(sourceType);
        repo.setDefaultBranch(branch);
        repo.setPrivate(isPrivate);
        repo.setIndexStatus("INDEXING");
        repo = repoRepo.save(repo);

        for (LocalFileDto dto : files) {
            String cleanPath = dto.path().replace("\\", "/");
            if (cleanPath.contains("..")) continue;
            String content = dto.content() != null ? dto.content() : "";
            RepositoryFileEntity file = new RepositoryFileEntity();
            file.setRepositoryId(repo.getId());
            file.setFilePath(cleanPath);
            file.setLanguage(guessLanguage(cleanPath));
            file.setSizeBytes(content.getBytes(StandardCharsets.UTF_8).length);
            file.setLineCount(content.isEmpty() ? 0 : content.split("\n", -1).length);
            file.setContentHash(sha256(content));
            file.setContent(content);
            file.setAnalysisStatus("INDEXED");
            fileRepo.save(file);
        }

        auditService.log(userId, "REPOSITORY_IMPORTED", "REPOSITORY", repo.getId().toString(), "");
        return runAiAnalysis(repo, files);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> runAiAnalysis(RepositoryEntity repo, List<LocalFileDto> files) {
        auditService.broadcastProgress(repo.getUserId(), "INDEXING_STARTED", Map.of("repositoryId", repo.getId().toString()));
        try {
            List<Map<String, String>> payloadFiles = files.stream()
                    .map(f -> Map.of("path", f.path(), "content", f.content() != null ? f.content() : ""))
                    .toList();

            Map<String, Object> aiRes = aiEngineClient.postJson("/analyze/repository", Map.of(
                    "repository_id", repo.getId().toString(),
                    "files", payloadFiles
            ));

            codeFindingRepo.deleteByRepositoryId(repo.getId());
            securityFindingRepo.deleteByRepositoryId(repo.getId());

            if (aiRes.get("findings") instanceof List<?> list) {
                for (Object item : list) {
                    Map<String, Object> m = (Map<String, Object>) item;
                    CodeFindingEntity cf = new CodeFindingEntity();
                    cf.setRepositoryId(repo.getId());
                    cf.setCategory(String.valueOf(m.get("category")));
                    cf.setSourceType(String.valueOf(m.get("source_type")));
                    cf.setSeverity(String.valueOf(m.get("severity")));
                    cf.setTitle(String.valueOf(m.get("title")));
                    cf.setDescription(String.valueOf(m.get("description")));
                    cf.setFilePath(String.valueOf(m.get("file_path")));
                    cf.setStartLine(((Number) m.get("start_line")).intValue());
                    cf.setEndLine(((Number) m.get("end_line")).intValue());
                    cf.setEvidenceSnippet(String.valueOf(m.getOrDefault("evidence_snippet", "")));
                    cf.setSuggestedFix(String.valueOf(m.getOrDefault("suggested_fix", "")));
                    codeFindingRepo.save(cf);
                }
            }

            if (aiRes.get("security_findings") instanceof List<?> secList) {
                for (Object item : secList) {
                    Map<String, Object> m = (Map<String, Object>) item;
                    SecurityFindingEntity sf = new SecurityFindingEntity();
                    sf.setRepositoryId(repo.getId());
                    sf.setRuleId(String.valueOf(m.get("rule_id")));
                    sf.setCweId(String.valueOf(m.getOrDefault("cwe_id", "")));
                    sf.setVulnerabilityType(String.valueOf(m.get("vulnerability_type")));
                    sf.setSeverity(String.valueOf(m.get("severity")));
                    sf.setFilePath(String.valueOf(m.get("file_path")));
                    sf.setLineNumber(((Number) m.get("line_number")).intValue());
                    sf.setEvidence(String.valueOf(m.get("evidence")));
                    sf.setRiskExplanation(String.valueOf(m.get("risk_explanation")));
                    sf.setRemediation(String.valueOf(m.get("remediation")));
                    securityFindingRepo.save(sf);
                }
            }

            repo.setPrimaryLanguage(aiRes.get("primary_language") != null ? String.valueOf(aiRes.get("primary_language")) : "Mixed");
            repo.setFrameworksJson(objectMapper.writeValueAsString(aiRes.getOrDefault("frameworks", List.of())));
            repo.setHealthScore(((Number) aiRes.getOrDefault("health_score", 80.0)).doubleValue());
            repo.setIndexStatus("COMPLETED");
            repo.setLastIndexedAt(Instant.now());
            repo.setUpdatedAt(Instant.now());
            repoRepo.save(repo);

            auditService.notify(repo.getUserId(), "SUCCESS", "Repository Indexed", repo.getName() + " analysis complete.", "/explorer/" + repo.getId());
            return Map.of(
                    "id", repo.getId(),
                    "name", repo.getName(),
                    "indexStatus", repo.getIndexStatus(),
                    "healthScore", repo.getHealthScore(),
                    "analysis", aiRes
            );
        } catch (Exception e) {
            repo.setIndexStatus("FAILED");
            repoRepo.save(repo);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "AI Engine analysis failed: " + e.getMessage());
        }
    }

    private boolean isTextCodeFile(String path) {
        String low = path.toLowerCase();
        if (low.contains("node_modules/") || low.contains(".git/") || low.contains("target/") || low.contains("dist/")) {
            return false;
        }
        return low.endsWith(".py") || low.endsWith(".java") || low.endsWith(".ts") || low.endsWith(".tsx")
                || low.endsWith(".js") || low.endsWith(".jsx") || low.endsWith(".go") || low.endsWith(".rs")
                || low.endsWith(".c") || low.endsWith(".cpp") || low.endsWith(".h") || low.endsWith(".sql")
                || low.endsWith(".json") || low.endsWith(".yml") || low.endsWith(".yaml") || low.endsWith(".md")
                || low.endsWith("pom.xml") || low.endsWith("dockerfile");
    }

    private String guessLanguage(String path) {
        String low = path.toLowerCase();
        if (low.endsWith(".py")) return "Python";
        if (low.endsWith(".java")) return "Java";
        if (low.endsWith(".ts") || low.endsWith(".tsx")) return "TypeScript";
        if (low.endsWith(".js") || low.endsWith(".jsx")) return "JavaScript";
        if (low.endsWith(".go")) return "Go";
        if (low.endsWith(".rs")) return "Rust";
        if (low.endsWith(".c") || low.endsWith(".h")) return "C";
        if (low.endsWith(".cpp") || low.endsWith(".hpp")) return "C++";
        if (low.endsWith(".sql")) return "SQL";
        if (low.endsWith(".json")) return "JSON";
        if (low.endsWith(".yml") || low.endsWith(".yaml")) return "YAML";
        if (low.endsWith(".md")) return "Markdown";
        return "Other";
    }

    private String sha256(String input) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(input.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (Exception e) {
            return String.valueOf(input.hashCode());
        }
    }
}
