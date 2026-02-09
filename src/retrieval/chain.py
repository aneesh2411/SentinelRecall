"""LangChain retrieval chain with anti-hallucination prompt.

This module implements the retrieval chain that searches for similar incidents
and provides root-cause analysis with strict anti-hallucination measures.
"""

from typing import Dict, List, Optional, Any
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain.schema import Document

from src.ingestion.vector_store import VectorStoreManager
from src.utils.log_normalizer import LogNormalizer
from src.config import settings


class IncidentAnalyzer:
    """Analyzes incidents using RAG with anti-hallucination measures."""
    
    # Anti-hallucination prompt template
    PROMPT_TEMPLATE = """You are an incident analysis assistant for a software engineering team.

Your task is to analyze the provided error log and suggest a root cause and potential fix based ONLY on the historical context provided below.

CRITICAL RULES:
1. If the historical context does not contain relevant information about this specific error pattern, you MUST respond with: "No historical record found for this error pattern."
2. Do NOT make assumptions or suggestions based on general knowledge.
3. Do NOT hallucinate fixes that are not explicitly mentioned in the context.
4. If the context is partially relevant, clearly state what is known and what is unknown.
5. Always cite which historical incident(s) your analysis is based on.

Historical Context:
{context}

Current Error Log:
{question}

Analysis:
"""
    
    def __init__(
        self,
        vector_store_manager: VectorStoreManager = None,
        log_normalizer: LogNormalizer = None
    ):
        """Initialize the incident analyzer.
        
        Args:
            vector_store_manager: Vector store manager instance
            log_normalizer: Log normalizer instance
        """
        self.vector_store_manager = vector_store_manager or VectorStoreManager()
        self.log_normalizer = log_normalizer or LogNormalizer()
        
        # Initialize LLM
        self.llm = ChatOpenAI(
            openai_api_key=settings.openai_api_key,
            model=settings.llm_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
        
        # Create prompt
        self.prompt = PromptTemplate(
            template=self.PROMPT_TEMPLATE,
            input_variables=["context", "question"]
        )
        
        # Initialize retrieval chain
        self._init_chain()
    
    def _init_chain(self):
        """Initialize the RetrievalQA chain."""
        vector_store = self.vector_store_manager.get_vector_store()
        
        self.chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=vector_store.as_retriever(
                search_kwargs={"k": settings.top_k_results}
            ),
            return_source_documents=True,
            chain_type_kwargs={"prompt": self.prompt}
        )
    
    def analyze_incident(
        self,
        raw_log: str,
        service_name: Optional[str] = None,
        namespace: Optional[str] = None
    ) -> Dict[str, Any]:
        """Analyze an incident log and provide root-cause analysis.
        
        Args:
            raw_log: Raw error log text
            service_name: Optional service name for filtering
            namespace: Optional Pinecone namespace
            
        Returns:
            Dictionary containing analysis results and metadata
        """
        # Normalize the log
        normalized_log = self.log_normalizer.normalize(raw_log)
        
        # Build metadata filter
        filter_dict = {}
        if service_name:
            filter_dict["service_name"] = service_name
        
        # Perform similarity search with scores
        results = self.vector_store_manager.similarity_search(
            query=normalized_log,
            k=settings.top_k_results,
            filter_dict=filter_dict if filter_dict else None,
            namespace=namespace
        )
        
        # Extract documents and scores
        retrieved_docs = [doc for doc, score in results]
        similarity_scores = [float(score) for doc, score in results]
        
        # Determine confidence based on similarity scores
        confidence = self._calculate_confidence(similarity_scores)
        
        # Check if we have relevant results
        if not results or (similarity_scores and max(similarity_scores) < settings.similarity_threshold):
            return {
                "analysis": "No historical record found for this error pattern.",
                "retrieved_documents": [],
                "similarity_scores": similarity_scores,
                "confidence": "none",
                "normalized_query": normalized_log,
                "filter_applied": filter_dict
            }
        
        # Run the chain
        try:
            response = self.chain.invoke({"query": normalized_log})
            
            # Format retrieved documents
            formatted_docs = []
            for i, (doc, score) in enumerate(results):
                formatted_docs.append({
                    "content": doc.page_content[:500],  # Truncate for response
                    "metadata": doc.metadata,
                    "similarity_score": float(score),
                    "rank": i + 1
                })
            
            return {
                "analysis": response["result"],
                "retrieved_documents": formatted_docs,
                "similarity_scores": similarity_scores,
                "confidence": confidence,
                "normalized_query": normalized_log,
                "filter_applied": filter_dict
            }
            
        except Exception as e:
            return {
                "analysis": f"Error during analysis: {str(e)}",
                "retrieved_documents": [],
                "similarity_scores": similarity_scores,
                "confidence": "error",
                "normalized_query": normalized_log,
                "filter_applied": filter_dict,
                "error": str(e)
            }
    
    def _calculate_confidence(self, similarity_scores: List[float]) -> str:
        """Calculate confidence level based on similarity scores.
        
        Args:
            similarity_scores: List of similarity scores
            
        Returns:
            Confidence level: 'high', 'medium', 'low', or 'none'
        """
        if not similarity_scores:
            return "none"
        
        max_score = max(similarity_scores)
        avg_score = sum(similarity_scores) / len(similarity_scores)
        
        # High confidence: top score > 0.8 and average > 0.7
        if max_score > 0.8 and avg_score > 0.7:
            return "high"
        # Medium confidence: top score > 0.6 and average > 0.5
        elif max_score > 0.6 and avg_score > 0.5:
            return "medium"
        # Low confidence: top score > threshold
        elif max_score > settings.similarity_threshold:
            return "low"
        else:
            return "none"
    
    def batch_analyze(
        self,
        logs: List[Dict[str, str]],
        namespace: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Analyze multiple incidents in batch.
        
        Args:
            logs: List of dicts with 'raw_log' and optional 'service_name'
            namespace: Optional Pinecone namespace
            
        Returns:
            List of analysis results
        """
        results = []
        
        for log_entry in logs:
            result = self.analyze_incident(
                raw_log=log_entry["raw_log"],
                service_name=log_entry.get("service_name"),
                namespace=namespace
            )
            results.append(result)
        
        return results
