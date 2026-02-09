#!/usr/bin/env python3
"""Ingestion script for processing and upserting documents to Pinecone.

This script processes postmortem documents and log files from specified directories,
extracts metadata, chunks the content, and upserts to the vector store.

Usage:
    python scripts/ingest_documents.py --postmortems data/postmortems --logs data/logs
    python scripts/ingest_documents.py --postmortems data/postmortems --create-index
"""

import argparse
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ingestion.processor import DocumentProcessor
from src.ingestion.vector_store import VectorStoreManager
from src.config import settings


def main():
    """Main ingestion function."""
    parser = argparse.ArgumentParser(
        description="Ingest postmortems and logs into the vector store"
    )
    parser.add_argument(
        "--postmortems",
        type=str,
        help="Path to directory containing postmortem markdown files"
    )
    parser.add_argument(
        "--logs",
        type=str,
        help="Path to directory containing log files"
    )
    parser.add_argument(
        "--create-index",
        action="store_true",
        help="Create Pinecone index if it doesn't exist"
    )
    parser.add_argument(
        "--delete-index",
        action="store_true",
        help="Delete existing index before ingestion (CAUTION!)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Batch size for upsert operations (default: 100)"
    )
    parser.add_argument(
        "--namespace",
        type=str,
        help="Pinecone namespace for multi-tenancy"
    )
    
    args = parser.parse_args()
    
    # Validate inputs
    if not args.postmortems and not args.logs:
        parser.error("At least one of --postmortems or --logs must be specified")
    
    print("=" * 60)
    print("Internal Tool Failure Memory System - Document Ingestion")
    print("=" * 60)
    
    # Initialize components
    print("\n[1/4] Initializing components...")
    processor = DocumentProcessor()
    vector_store_manager = VectorStoreManager()
    
    # Handle index operations
    if args.delete_index:
        print("\n[WARNING] Deleting existing index...")
        response = input("Are you sure? This cannot be undone. Type 'yes' to confirm: ")
        if response.lower() == 'yes':
            vector_store_manager.delete_index()
        else:
            print("Index deletion cancelled")
            return
    
    if args.create_index:
        print("\n[2/4] Creating Pinecone index...")
        vector_store_manager.create_index()
    else:
        print("\n[2/4] Using existing Pinecone index...")
    
    # Process documents
    print("\n[3/4] Processing documents...")
    all_documents = []
    
    if args.postmortems:
        postmortem_path = Path(args.postmortems)
        if not postmortem_path.exists():
            print(f"Error: Postmortem directory not found: {postmortem_path}")
            sys.exit(1)
        
        print(f"\nProcessing postmortems from: {postmortem_path}")
        postmortem_docs = processor.process_directory(
            postmortem_path,
            doc_type="postmortem"
        )
        all_documents.extend(postmortem_docs)
        print(f"✓ Processed {len(postmortem_docs)} postmortem chunks")
    
    if args.logs:
        log_path = Path(args.logs)
        if not log_path.exists():
            print(f"Error: Log directory not found: {log_path}")
            sys.exit(1)
        
        print(f"\nProcessing logs from: {log_path}")
        log_docs = processor.process_directory(
            log_path,
            doc_type="log"
        )
        all_documents.extend(log_docs)
        print(f"✓ Processed {len(log_docs)} log chunks")
    
    if not all_documents:
        print("\nNo documents found to ingest. Exiting.")
        return
    
    print(f"\nTotal documents to ingest: {len(all_documents)}")
    
    # Upsert to vector store
    print("\n[4/4] Upserting to Pinecone...")
    stats = vector_store_manager.upsert_documents(
        documents=all_documents,
        batch_size=args.batch_size,
        namespace=args.namespace
    )
    
    print("\n" + "=" * 60)
    print("Ingestion Complete!")
    print("=" * 60)
    print(f"Total documents upserted: {stats['total']}")
    print(f"Number of batches: {stats['batches']}")
    print(f"Index name: {settings.pinecone_index_name}")
    if args.namespace:
        print(f"Namespace: {args.namespace}")
    
    # Show index stats
    print("\nIndex Statistics:")
    try:
        index_stats = vector_store_manager.get_index_stats()
        print(f"Total vectors: {index_stats.get('total_vector_count', 'N/A')}")
        print(f"Dimension: {index_stats.get('dimension', 'N/A')}")
    except Exception as e:
        print(f"Could not fetch index stats: {e}")
    
    print("\n✓ Ingestion successful!")


if __name__ == "__main__":
    main()
