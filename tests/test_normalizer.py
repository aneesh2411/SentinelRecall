"""Tests for log normalizer utility."""

import pytest
from src.utils.log_normalizer import LogNormalizer, normalize_log


class TestLogNormalizer:
    """Test cases for LogNormalizer class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.normalizer = LogNormalizer()
    
    def test_normalize_iso_timestamp(self):
        """Test ISO 8601 timestamp normalization."""
        log = "Error occurred at 2024-01-15T10:30:45.123Z in service"
        normalized = self.normalizer.normalize(log)
        assert "[TIMESTAMP]" in normalized
        assert "2024-01-15" not in normalized
    
    def test_normalize_uuid(self):
        """Test UUID normalization."""
        log = "Request ID: 550e8400-e29b-41d4-a716-446655440000 failed"
        normalized = self.normalizer.normalize(log)
        assert "[UUID]" in normalized
        assert "550e8400" not in normalized
    
    def test_normalize_ipv4(self):
        """Test IPv4 address normalization."""
        log = "Connection from 192.168.1.100 failed"
        normalized = self.normalizer.normalize(log)
        assert "[IP]" in normalized
        assert "192.168.1.100" not in normalized
    
    def test_normalize_hex_code(self):
        """Test hex code normalization."""
        log = "Error code: 0x1a2b3c4d"
        normalized = self.normalizer.normalize(log)
        assert "[HEX]" in normalized
        assert "1a2b3c4d" not in normalized
    
    def test_normalize_request_id(self):
        """Test request ID normalization."""
        log = "req_abc123xyz failed with error"
        normalized = self.normalizer.normalize(log)
        assert "[REQUEST_ID]" in normalized
        assert "abc123xyz" not in normalized
    
    def test_normalize_multiple_patterns(self):
        """Test normalization with multiple patterns."""
        log = """
        [2024-01-15T10:30:45Z] ERROR: Database connection failed
        Request ID: req_abc123
        IP: 192.168.1.100
        Error code: 0x1a2b3c4d
        """
        normalized = self.normalizer.normalize(log)
        
        assert "[TIMESTAMP]" in normalized
        assert "[REQUEST_ID]" in normalized
        assert "[IP]" in normalized
        assert "[HEX]" in normalized
        assert "2024-01-15" not in normalized
        assert "192.168.1.100" not in normalized
    
    def test_normalize_preserves_error_message(self):
        """Test that error messages are preserved."""
        log = "2024-01-15T10:30:45Z Connection timeout to database"
        normalized = self.normalizer.normalize(log)
        
        assert "Connection timeout to database" in normalized
        assert "[TIMESTAMP]" in normalized
    
    def test_normalize_batch(self):
        """Test batch normalization."""
        logs = [
            "Error at 2024-01-15T10:30:45Z",
            "Request 550e8400-e29b-41d4-a716-446655440000 failed",
            "IP 192.168.1.100 blocked"
        ]
        normalized = self.normalizer.normalize_batch(logs)
        
        assert len(normalized) == 3
        assert "[TIMESTAMP]" in normalized[0]
        assert "[UUID]" in normalized[1]
        assert "[IP]" in normalized[2]
    
    def test_extract_metadata(self):
        """Test metadata extraction."""
        log = "Error at 2024-01-15T10:30:45Z from 192.168.1.100"
        metadata = self.normalizer.extract_metadata(log)
        
        assert "iso_timestamp" in metadata
        assert "ipv4" in metadata
        assert len(metadata["iso_timestamp"]) > 0
        assert len(metadata["ipv4"]) > 0
    
    def test_convenience_function(self):
        """Test convenience normalize_log function."""
        log = "Error at 2024-01-15T10:30:45Z"
        normalized = normalize_log(log)
        
        assert "[TIMESTAMP]" in normalized
        assert "2024-01-15" not in normalized


class TestRealWorldLogs:
    """Test with real-world log examples."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.normalizer = LogNormalizer()
    
    def test_cloudwatch_log(self):
        """Test CloudWatch-style log."""
        log = """
        2024-01-15 10:30:45.123 [ERROR] [auth-service] [req-abc123] 
        Failed to connect to database at 10.0.1.50:5432
        Connection timeout after 30s
        Thread-12345 PID:9876
        """
        normalized = self.normalizer.normalize(log)
        
        assert "[TIMESTAMP]" in normalized
        assert "[REQUEST_ID]" in normalized
        assert "[IP]" in normalized
        assert "[PORT]" in normalized
        assert "[THREAD_ID]" in normalized
        assert "[PROCESS_ID]" in normalized
        assert "Failed to connect to database" in normalized
    
    def test_application_error_log(self):
        """Test application error log."""
        log = """
        ERROR: NullPointerException at 0x7fff5fbff710
        Request ID: 550e8400-e29b-41d4-a716-446655440000
        User session: sess_xyz789
        Timestamp: 1705318245123
        """
        normalized = self.normalizer.normalize(log)
        
        assert "[MEM_ADDR]" in normalized
        assert "[UUID]" in normalized
        assert "[SESSION_ID]" in normalized
        assert "[TIMESTAMP]" in normalized
        assert "NullPointerException" in normalized
