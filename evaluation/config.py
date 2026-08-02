"""
Configuration settings for the evaluation framework.
"""

import os
from typing import Optional

class EvaluationConfig:
    """Configuration class for evaluation framework."""
    
    # LangSmith Configuration
    LANGSMITH_API_KEY: Optional[str] = os.getenv("LANGSMITH_API_KEY")
    LANGSMITH_PROJECT: str = os.getenv("LANGSMITH_PROJECT", "invoice-reconciliation-eval")
    LANGSMITH_ENDPOINT: str = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
    LANGSMITH_TRACING: bool = os.getenv("LANGSMITH_TRACING", "true").lower() == "true"
    
    # Database Configuration (reusing existing settings)
    SUPABASE_DB_HOST: Optional[str] = os.getenv("SUPABASE_DB_HOST")
    SUPABASE_DB_NAME: Optional[str] = os.getenv("SUPABASE_DB_NAME")
    SUPABASE_DB_USER: Optional[str] = os.getenv("SUPABASE_DB_USER")
    SUPABASE_DB_PASSWORD: Optional[str] = os.getenv("SUPABASE_DB_PASSWORD")
    SUPABASE_DB_PORT: Optional[str] = os.getenv("SUPABASE_DB_PORT")
    
    # Evaluation Settings
    TEST_DATA_PATH: str = "evaluation/data"
    REPORTS_PATH: str = "evaluation/reports"
    BATCH_SIZE: int = 10
    
    # Model Configuration
    LLM_MODEL: str = "llama3.2"
    LLM_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    # LLM Judge Configuration
    EVAL_JUDGE_MODEL: str = os.getenv("EVAL_JUDGE_MODEL", "llama3.2")
    OLLAMA_HOST: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    
    # ChromaDB Configuration
    CHROMA_COLLECTION_NAME: str = "invoice_reconciliation_rules"
    
    @classmethod
    def validate_config(cls) -> bool:
        """Validate that required configuration is available."""
        required_vars = [
            cls.SUPABASE_DB_HOST,
            cls.SUPABASE_DB_NAME,
            cls.SUPABASE_DB_USER,
            cls.SUPABASE_DB_PASSWORD,
            cls.SUPABASE_DB_PORT
        ]
        
        missing = [var for var in required_vars if var is None]
        if missing:
            print(f"Missing required environment variables: {missing}")
            return False
            
        if cls.LANGSMITH_TRACING and not cls.LANGSMITH_API_KEY:
            print("Warning: LangSmith tracing enabled but LANGSMITH_API_KEY not set")
            
        return True

# Global configuration instance
config = EvaluationConfig()