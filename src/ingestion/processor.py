"""Document processing and chunking for ingestion pipeline.

This module handles the processing of postmortem documents and log files,
including metadata extraction, text chunking, and normalization.
"""

import re
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document

from src.utils.log_normalizer import LogNormalizer
from src.config import settings


class DocumentProcessor:
    """Processes documents for ingestion into the vector store."""
    
    def __init__(
        self,
        chunk_size: int = None,
        chunk_overlap: int = None,
        log_normalizer: LogNormalizer = None
    ):
        """Initialize the document processor.
        
        Args:
            chunk_size: Size of text chunks (defaults to config)
            chunk_overlap: Overlap between chunks (defaults to config)
            log_normalizer: Custom log normalizer instance
        """
        self.chunk_size = chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        self.log_normalizer = log_normalizer or LogNormalizer()
        
        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
    
    def extract_metadata_from_filename(self, filepath: Path) -> Dict[str, str]:
        """Extract metadata from filename using common naming patterns.
        
        Expected patterns:
        - service-name_error-type_YYYY-MM-DD.ext
        - service-name_YYYY-MM-DD.ext
        - YYYY-MM-DD_service-name.ext
        
        Args:
            filepath: Path to the file
            
        Returns:
            Dictionary containing extracted metadata
        """
        filename = filepath.stem  # filename without extension
        metadata = {
            "source_file": str(filepath),
            "filename": filepath.name,
        }
        
        # Try to extract date (YYYY-MM-DD format)
        date_pattern = r'(\d{4}-\d{2}-\d{2})'
        date_match = re.search(date_pattern, filename)
        if date_match:
            metadata["date"] = date_match.group(1)
            # Remove date from filename for further parsing
            filename = filename.replace(date_match.group(1), "").strip("_-")
        
        # Split remaining parts by underscore or hyphen
        parts = re.split(r'[-_]', filename)
        parts = [p for p in parts if p]  # Remove empty strings
        
        # First part is typically service name
        if parts:
            metadata["service_name"] = parts[0]
        
        # Second part might be error type
        if len(parts) > 1:
            metadata["error_type"] = parts[1]
        
        return metadata
    
    def extract_metadata_from_content(self, content: str, doc_type: str) -> Dict[str, str]:
        """Extract metadata from document content.
        
        For Markdown postmortems, looks for YAML frontmatter or headers.
        For logs, attempts to extract service name from log format.
        
        Args:
            content: Document content
            doc_type: Type of document ('postmortem' or 'log')
            
        Returns:
            Dictionary containing extracted metadata
        """
        metadata = {}
        
        if doc_type == "postmortem":
            # Look for YAML frontmatter
            frontmatter_pattern = r'^---\s*\n(.*?)\n---\s*\n'
            frontmatter_match = re.search(frontmatter_pattern, content, re.DOTALL)
            
            if frontmatter_match:
                frontmatter = frontmatter_match.group(1)
                # Extract key-value pairs
                for line in frontmatter.split('\n'):
                    if ':' in line:
                        key, value = line.split(':', 1)
                        metadata[key.strip().lower()] = value.strip()
            
            # Look for common headers
            headers = {
                "service": r'(?:^|\n)#+\s*Service:\s*(.+)',
                "incident_date": r'(?:^|\n)#+\s*(?:Date|Incident Date):\s*(.+)',
                "severity": r'(?:^|\n)#+\s*Severity:\s*(.+)',
            }
            
            for key, pattern in headers.items():
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    metadata[key] = match.group(1).strip()
        
        elif doc_type == "log":
            # Try to extract service name from common log formats
            # Example: [service-name] or service-name: or {service: "name"}
            service_patterns = [
                r'\[([a-zA-Z0-9-_]+)\]',
                r'service[:\s]+([a-zA-Z0-9-_]+)',
                r'"service":\s*"([^"]+)"',
            ]
            
            for pattern in service_patterns:
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    metadata["service_name"] = match.group(1)
                    break
        
        return metadata
    
    def process_file(self, filepath: Path, doc_type: str = None) -> List[Document]:
        """Process a single file into chunks with metadata.
        
        Args:
            filepath: Path to the file to process
            doc_type: Type of document ('postmortem' or 'log'), auto-detected if None
            
        Returns:
            List of LangChain Document objects with metadata
        """
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
        
        # Auto-detect document type from extension
        if doc_type is None:
            if filepath.suffix.lower() in ['.md', '.markdown']:
                doc_type = "postmortem"
            elif filepath.suffix.lower() in ['.log', '.txt']:
                doc_type = "log"
            else:
                doc_type = "unknown"
        
        # Read file content
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract metadata from filename
        metadata = self.extract_metadata_from_filename(filepath)
        metadata["document_type"] = doc_type
        
        # Extract metadata from content
        content_metadata = self.extract_metadata_from_content(content, doc_type)
        metadata.update(content_metadata)
        
        # Normalize logs before chunking
        if doc_type == "log":
            content = self.log_normalizer.normalize(content)
            metadata["normalized"] = True
        
        # Split into chunks
        chunks = self.text_splitter.split_text(content)
        
        # Create Document objects with metadata
        documents = []
        for i, chunk in enumerate(chunks):
            chunk_metadata = metadata.copy()
            chunk_metadata["chunk_index"] = i
            chunk_metadata["total_chunks"] = len(chunks)
            chunk_metadata["ingestion_timestamp"] = datetime.utcnow().isoformat()
            
            documents.append(Document(
                page_content=chunk,
                metadata=chunk_metadata
            ))
        
        return documents
    
    def process_directory(
        self,
        directory: Path,
        doc_type: str = None,
        recursive: bool = True
    ) -> List[Document]:
        """Process all files in a directory.
        
        Args:
            directory: Path to directory containing files
            doc_type: Type of documents ('postmortem' or 'log'), auto-detected if None
            recursive: Whether to process subdirectories
            
        Returns:
            List of all processed Document objects
        """
        if not directory.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")
        
        all_documents = []
        
        # Define file patterns to process
        patterns = ['*.md', '*.markdown', '*.log', '*.txt']
        
        for pattern in patterns:
            if recursive:
                files = directory.rglob(pattern)
            else:
                files = directory.glob(pattern)
            
            for filepath in files:
                try:
                    documents = self.process_file(filepath, doc_type)
                    all_documents.extend(documents)
                    print(f"Processed {filepath.name}: {len(documents)} chunks")
                except Exception as e:
                    print(f"Error processing {filepath}: {e}")
        
        return all_documents
