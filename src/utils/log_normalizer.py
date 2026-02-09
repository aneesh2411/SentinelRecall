"""Log normalization utility for stripping unique identifiers from logs.

This module provides functionality to normalize log messages by removing or masking
unique identifiers such as timestamps, UUIDs, IP addresses, and hex codes. This ensures
that vector embeddings focus on error patterns rather than specific instances.
"""

import re
from typing import Dict, Pattern
from collections import OrderedDict


class LogNormalizer:
    """Normalizes log messages by removing unique identifiers."""
    
    # Regex patterns for common identifiers
    # IMPORTANT: Order matters! More specific patterns must come first
    PATTERNS: Dict[str, Pattern] = OrderedDict([
        # UUIDs must come before hex codes (more specific)
        ("uuid", re.compile(
            r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b'
        )),
        
        # ISO 8601 timestamps: 2024-01-15T10:30:45.123Z
        ("iso_timestamp", re.compile(
            r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d{3,6})?(?:Z|[+-]\d{2}:\d{2})?'
        )),
        
        # Unix timestamps: 1705318245 or 1705318245123
        ("unix_timestamp", re.compile(r'\b\d{10,13}\b')),
        
        # IPv4 addresses: 192.168.1.1
        ("ipv4", re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')),
        
        # IPv6 addresses: 2001:0db8:85a3:0000:0000:8a2e:0370:7334
        ("ipv6", re.compile(
            r'\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b'
        )),
        
        # Memory addresses must come before general hex codes (more specific)
        # Require 12+ hex digits to avoid matching short hex codes
        ("memory_address", re.compile(r'\b0x[0-9a-fA-F]{12,16}\b')),
        
        # Hex codes: 0x1a2b3c4d or 1a2b3c4d (8+ chars)
        ("hex_code", re.compile(r'\b(?:0x)?[0-9a-fA-F]{8,}\b')),
        
        # Request IDs: req_abc123xyz, request-id-12345
        ("request_id", re.compile(r'\b(?:req|request|trace|correlation)[-_]?(?:id)?[-_:=\s]+[a-zA-Z0-9-_]+\b', re.IGNORECASE)),
        
        # Session IDs: sess_abc123, session-xyz789
        ("session_id", re.compile(r'\b(?:sess|session)[-_]?(?:id)?[-_:=\s]+[a-zA-Z0-9-_]+\b', re.IGNORECASE)),
        
        # Process IDs must come before ports (PID:1234 vs :1234)
        ("process_id", re.compile(r'\b(?:pid|process[-_]?id)[:=\s]+\d+\b', re.IGNORECASE)),
        
        # Port numbers: :8080, :3000
        ("port", re.compile(r':\d{2,5}\b')),
        
        # File paths with timestamps or UUIDs in them
        ("timestamped_path", re.compile(r'/[\w-]+/\d{4}-\d{2}-\d{2}[/\w-]*')),
        
        # Thread IDs: Thread-123, thread_456
        ("thread_id", re.compile(r'\b(?:thread|tid)[-_]?\d+\b', re.IGNORECASE)),
    ])
    
    # Replacement tokens for each pattern type
    REPLACEMENTS: Dict[str, str] = {
        "iso_timestamp": "[TIMESTAMP]",
        "unix_timestamp": "[TIMESTAMP]",
        "uuid": "[UUID]",
        "ipv4": "[IP]",
        "ipv6": "[IP]",
        "hex_code": "[HEX]",
        "request_id": "[REQUEST_ID]",
        "session_id": "[SESSION_ID]",
        "port": ":[PORT]",
        "timestamped_path": "/[PATH]",
        "memory_address": "[MEM_ADDR]",
        "thread_id": "[THREAD_ID]",
        "process_id": "[PROCESS_ID]",
    }
    
    def __init__(self, custom_patterns: Dict[str, Pattern] = None):
        """Initialize the normalizer with optional custom patterns.
        
        Args:
            custom_patterns: Additional regex patterns to apply (pattern_name -> compiled regex)
        """
        self.patterns = self.PATTERNS.copy()
        if custom_patterns:
            self.patterns.update(custom_patterns)
    
    def normalize(self, log_text: str, preserve_structure: bool = True) -> str:
        """Normalize a log message by replacing unique identifiers.
        
        Args:
            log_text: Raw log message to normalize
            preserve_structure: If True, preserve whitespace and line structure
            
        Returns:
            Normalized log message with identifiers replaced by tokens
        """
        if not log_text:
            return ""
        
        normalized = log_text
        
        # Apply each pattern replacement
        for pattern_name, pattern in self.patterns.items():
            replacement = self.REPLACEMENTS.get(pattern_name, f"[{pattern_name.upper()}]")
            normalized = pattern.sub(replacement, normalized)
        
        if not preserve_structure:
            # Collapse multiple spaces into one
            normalized = re.sub(r'\s+', ' ', normalized)
            # Remove leading/trailing whitespace
            normalized = normalized.strip()
        
        return normalized
    
    def normalize_batch(self, log_texts: list[str]) -> list[str]:
        """Normalize a batch of log messages.
        
        Args:
            log_texts: List of raw log messages
            
        Returns:
            List of normalized log messages
        """
        return [self.normalize(text) for text in log_texts]
    
    def extract_metadata(self, log_text: str) -> Dict[str, list]:
        """Extract unique identifiers from a log message before normalization.
        
        This can be useful for debugging or creating metadata.
        
        Args:
            log_text: Raw log message
            
        Returns:
            Dictionary mapping pattern names to lists of matched values
        """
        metadata = {}
        
        for pattern_name, pattern in self.patterns.items():
            matches = pattern.findall(log_text)
            if matches:
                metadata[pattern_name] = matches
        
        return metadata


# Convenience function for quick normalization
def normalize_log(log_text: str) -> str:
    """Quick normalization using default patterns.
    
    Args:
        log_text: Raw log message
        
    Returns:
        Normalized log message
    """
    normalizer = LogNormalizer()
    return normalizer.normalize(log_text)
