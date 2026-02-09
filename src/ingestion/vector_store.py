"""Pinecone vector store integration.

This module handles all interactions with Pinecone, including index creation,
document upsert, and similarity search.
"""

import time
from typing import List, Dict, Optional, Any
from pinecone import Pinecone, ServerlessSpec
from langchain.schema import Document
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore

from src.config import settings


class VectorStoreManager:
    """Manages Pinecone vector store operations."""
    
    def __init__(self):
        """Initialize Pinecone client and embeddings."""
        # Initialize Pinecone
        self.pc = Pinecone(api_key=settings.pinecone_api_key)
        
        # Initialize embeddings
        self.embeddings = OpenAIEmbeddings(
            openai_api_key=settings.openai_api_key,
            model=settings.embedding_model
        )
        
        self.index_name = settings.pinecone_index_name
        self.index = None
        self.vector_store = None
    
    def create_index(
        self,
        dimension: int = 1536,  # Default for text-embedding-3-small
        metric: str = "cosine",
        cloud: str = "aws",
        region: str = "us-east-1"
    ) -> None:
        """Create a Pinecone index if it doesn't exist.
        
        Args:
            dimension: Dimension of embeddings (1536 for text-embedding-3-small)
            metric: Distance metric ('cosine', 'euclidean', or 'dotproduct')
            cloud: Cloud provider ('aws', 'gcp', or 'azure')
            region: Cloud region
        """
        # Check if index already exists
        existing_indexes = [index.name for index in self.pc.list_indexes()]
        
        if self.index_name in existing_indexes:
            print(f"Index '{self.index_name}' already exists")
            self.index = self.pc.Index(self.index_name)
            return
        
        # Create new index
        print(f"Creating index '{self.index_name}'...")
        self.pc.create_index(
            name=self.index_name,
            dimension=dimension,
            metric=metric,
            spec=ServerlessSpec(
                cloud=cloud,
                region=region
            )
        )
        
        # Wait for index to be ready
        while not self.pc.describe_index(self.index_name).status['ready']:
            time.sleep(1)
        
        self.index = self.pc.Index(self.index_name)
        print(f"Index '{self.index_name}' created successfully")
    
    def get_vector_store(self) -> PineconeVectorStore:
        """Get or create LangChain Pinecone vector store.
        
        Returns:
            PineconeVectorStore instance
        """
        if self.vector_store is None:
            # Ensure index exists
            if self.index is None:
                self.create_index()
            
            self.vector_store = PineconeVectorStore(
                index=self.index,
                embedding=self.embeddings,
                text_key="text"
            )
        
        return self.vector_store
    
    def upsert_documents(
        self,
        documents: List[Document],
        batch_size: int = 100,
        namespace: Optional[str] = None
    ) -> Dict[str, int]:
        """Upsert documents to Pinecone with batching.
        
        Args:
            documents: List of LangChain Document objects
            batch_size: Number of documents to upsert per batch
            namespace: Optional namespace for multi-tenancy
            
        Returns:
            Dictionary with upsert statistics
        """
        if not documents:
            return {"total": 0, "batches": 0}
        
        vector_store = self.get_vector_store()
        
        print(f"Upserting {len(documents)} documents in batches of {batch_size}...")
        
        total_upserted = 0
        num_batches = (len(documents) + batch_size - 1) // batch_size
        
        for i in range(0, len(documents), batch_size):
            batch = documents[i:i + batch_size]
            
            try:
                # Extract texts and metadatas
                texts = [doc.page_content for doc in batch]
                metadatas = [doc.metadata for doc in batch]
                
                # Upsert batch
                vector_store.add_texts(
                    texts=texts,
                    metadatas=metadatas,
                    namespace=namespace
                )
                
                total_upserted += len(batch)
                batch_num = (i // batch_size) + 1
                print(f"Batch {batch_num}/{num_batches}: Upserted {len(batch)} documents")
                
            except Exception as e:
                print(f"Error upserting batch {i//batch_size + 1}: {e}")
                continue
        
        return {
            "total": total_upserted,
            "batches": num_batches
        }
    
    def similarity_search(
        self,
        query: str,
        k: int = None,
        filter_dict: Optional[Dict[str, Any]] = None,
        namespace: Optional[str] = None
    ) -> List[tuple[Document, float]]:
        """Perform similarity search with optional metadata filtering.
        
        Args:
            query: Query text
            k: Number of results to return (defaults to config)
            filter_dict: Metadata filters (e.g., {"service_name": "auth-service"})
            namespace: Optional namespace to search within
            
        Returns:
            List of tuples (Document, similarity_score)
        """
        k = k or settings.top_k_results
        vector_store = self.get_vector_store()
        
        # Perform similarity search with scores
        results = vector_store.similarity_search_with_score(
            query=query,
            k=k,
            filter=filter_dict,
            namespace=namespace
        )
        
        return results
    
    def delete_index(self) -> None:
        """Delete the Pinecone index. Use with caution!"""
        if self.index_name in [index.name for index in self.pc.list_indexes()]:
            self.pc.delete_index(self.index_name)
            print(f"Index '{self.index_name}' deleted")
            self.index = None
            self.vector_store = None
        else:
            print(f"Index '{self.index_name}' does not exist")
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Get statistics about the index.
        
        Returns:
            Dictionary with index statistics
        """
        if self.index is None:
            self.index = self.pc.Index(self.index_name)
        
        stats = self.index.describe_index_stats()
        return stats
