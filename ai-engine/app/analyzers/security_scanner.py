from __future__ import annotations

import re
from dataclasses import dataclass
from app.schemas import RepoFileInput, SecurityFindingOut, Severity


@dataclass(frozen=True)
class SecurityRule:
    rule_id: str
    cwe_id: str
    vulnerability_type: str
    severity: Severity
    pattern: re.Pattern[str]
    risk_explanation: str
    remediation: str


SECURITY_RULES: list[SecurityRule] = [
    SecurityRule(
        rule_id="SEC-SQLI-001",
        cwe_id="CWE-89",
        vulnerability_type="SQL Injection",
        severity=Severity.CRITICAL,
        pattern=re.compile(r"(?:SELECT|INSERT|UPDATE|DELETE)\s+.+?(?:\+\s*\w+|\{\w+\}|%s|f[\"']SELECT)", re.IGNORECASE),
        risk_explanation="User-controlled input may be concatenated or interpolated directly into a SQL query, allowing arbitrary SQL execution.",
        remediation="Use parameterized queries / prepared statements instead of string concatenation or f-strings.",
    ),
    SecurityRule(
        rule_id="SEC-XSS-001",
        cwe_id="CWE-79",
        vulnerability_type="Cross-Site Scripting (XSS)",
        severity=Severity.HIGH,
        pattern=re.compile(r"(?:dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\s*\()"),
        risk_explanation="Injecting unescaped HTML into the DOM enables attackers to execute arbitrary JavaScript in user sessions.",
        remediation="Render text safely via framework bindings or sanitize HTML with DOMPurify before rendering.",
    ),
    SecurityRule(
        rule_id="SEC-SECRET-001",
        cwe_id="CWE-798",
        vulnerability_type="Hardcoded Secret / Credential",
        severity=Severity.CRITICAL,
        pattern=re.compile(r"(?:AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|(?:password|api_key|secret_key|jwt_secret)\s*=\s*[\"'][^\"']{6,}[\"'])", re.IGNORECASE),
        risk_explanation="Hardcoded credentials in source code can be extracted from version control or compiled artifacts.",
        remediation="Move secrets to environment variables or a managed secrets vault and rotate exposed credentials immediately.",
    ),
    SecurityRule(
        rule_id="SEC-CMD-001",
        cwe_id="CWE-78",
        vulnerability_type="OS Command Injection",
        severity=Severity.CRITICAL,
        pattern=re.compile(r"(?:os\.system\s*\(|subprocess\.(?:run|Popen|call)\s*\([^)]*shell\s*=\s*True|Runtime\.getRuntime\(\)\.exec\s*\()"),
        risk_explanation="Executing shell commands with shell=True or concatenated strings allows attackers to inject arbitrary OS commands.",
        remediation="Pass command arguments as a list with shell=False and validate all inputs strictly.",
    ),
    SecurityRule(
        rule_id="SEC-DESER-001",
        cwe_id="CWE-502",
        vulnerability_type="Unsafe Deserialization",
        severity=Severity.HIGH,
        pattern=re.compile(r"(?:pickle\.loads?\s*\(|yaml\.load\s*\([^)]*(?!Loader\s*=\s*yaml\.SafeLoader)|ObjectInputStream)"),
        risk_explanation="Deserializing untrusted byte streams or YAML without SafeLoader can lead to remote code execution.",
        remediation="Use JSON or yaml.safe_load() and never deserialize untrusted binary payloads.",
    ),
    SecurityRule(
        rule_id="SEC-AUTH-001",
        cwe_id="CWE-287",
        vulnerability_type="Insecure Authentication / Weak Cryptography",
        severity=Severity.HIGH,
        pattern=re.compile(r"(?:hashlib\.(?:md5|sha1)\s*\(|verify\s*=\s*False|jwt\.decode\s*\([^)]*verify_signature[\"']?\s*:\s*False)"),
        risk_explanation="Disabling TLS/JWT verification or using MD5/SHA1 for credentials weakens authentication guarantees.",
        remediation="Use BCrypt/Argon2 for passwords, enforce TLS certificate validation, and always verify JWT signatures.",
    ),
    SecurityRule(
        rule_id="SEC-PATH-001",
        cwe_id="CWE-22",
        vulnerability_type="Path Traversal / Insecure File Access",
        severity=Severity.HIGH,
        pattern=re.compile(r"(?:send_file|open|Files\.readString)\s*\([^)]*(?:request\.|req\.|params\.|filename)"),
        risk_explanation="Constructing file paths from user input without canonicalization allows reading or overwriting arbitrary files.",
        remediation="Normalize paths and verify they remain strictly within the intended base directory.",
    ),
    SecurityRule(
        rule_id="SEC-EXPOSURE-001",
        cwe_id="CWE-200",
        vulnerability_type="Sensitive Information Exposure",
        severity=Severity.MEDIUM,
        pattern=re.compile(r"(?:DEBUG\s*=\s*True|console\.log\s*\([^)]*(?:password|token|secret)|print\s*\([^)]*(?:password|token|secret))", re.IGNORECASE),
        risk_explanation="Debug mode or logging sensitive tokens/passwords exposes secrets in logs or error responses.",
        remediation="Disable debug mode in production and redact sensitive fields from logs.",
    ),
]

SECURITY_DISCLAIMER = (
    "Automated static analysis identifies common vulnerability patterns (CWE-mapped) but does not "
    "guarantee complete security assurance. Combine with manual security review and dynamic testing."
)


def scan_security(files: list[RepoFileInput]) -> list[SecurityFindingOut]:
    findings: list[SecurityFindingOut] = []
    for f in files:
        if f.path.endswith((".md", ".txt", ".lock")):
            continue
        lines = f.content.splitlines()
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "//", "*")):
                continue
            for rule in SECURITY_RULES:
                if rule.pattern.search(line):
                    findings.append(
                        SecurityFindingOut(
                            rule_id=rule.rule_id,
                            cwe_id=rule.cwe_id,
                            vulnerability_type=rule.vulnerability_type,
                            severity=rule.severity,
                            file_path=f.path,
                            line_number=idx,
                            evidence=stripped[:240],
                            risk_explanation=rule.risk_explanation,
                            remediation=rule.remediation,
                            verification_status="UNVERIFIED",
                        )
                    )
    return findings
