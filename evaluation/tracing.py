"""
LangSmith tracing utilities for the invoice reconciliation evaluation framework.
"""

import os
import functools
import uuid
from datetime import datetime
from typing import Any, Dict, Optional, Callable, List
from langsmith import traceable, Client
from langsmith.schemas import Run, RunTypeEnum
from evaluation.config import config


class LangSmithTracer:
    """Wrapper class for LangSmith tracing functionality."""
    
    def __init__(self):
        self.client = None
        self.enabled = config.LANGSMITH_TRACING
        self._setup_tracing()
    
    def _setup_tracing(self):
        """Initialize LangSmith client and environment variables."""
        if not self.enabled:
            return
            
        # Set environment variables for LangSmith
        if config.LANGSMITH_API_KEY:
            os.environ["LANGCHAIN_API_KEY"] = config.LANGSMITH_API_KEY
        
        os.environ["LANGCHAIN_PROJECT"] = config.LANGSMITH_PROJECT
        os.environ["LANGCHAIN_ENDPOINT"] = config.LANGSMITH_ENDPOINT
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        
        try:
            if config.LANGSMITH_API_KEY:
                self.client = Client(
                    api_url=config.LANGSMITH_ENDPOINT,
                    api_key=config.LANGSMITH_API_KEY
                )
                
                # Test connection
                if self._test_connection():
                    print(f"✅ LangSmith tracing initialized for project: {config.LANGSMITH_PROJECT}")
                    print(f"   Dashboard: {config.LANGSMITH_ENDPOINT.replace('api.', '')}/o/default/p/{config.LANGSMITH_PROJECT}")
                else:
                    print("❌ LangSmith connection test failed, tracing disabled")
                    self.enabled = False
            else:
                print("LangSmith API key not provided, tracing disabled")
                self.enabled = False
        except Exception as e:
            print(f"Failed to initialize LangSmith client: {e}")
            self.enabled = False
    
    def _test_connection(self) -> bool:
        """Test LangSmith connection and project access."""
        if not self.client:
            return False
        
        try:
            # Try to list runs (this will validate API key and project access)
            list(self.client.list_runs(project_name=config.LANGSMITH_PROJECT, limit=1))
            return True
        except Exception as e:
            print(f"LangSmith connection test failed: {e}")
            return False
    
    def trace_function(self, name: Optional[str] = None, **trace_kwargs):
        """Decorator to trace function execution with LangSmith."""
        def decorator(func: Callable) -> Callable:
            if not self.enabled:
                return func
                
            @functools.wraps(func)
            @traceable(name=name or func.__name__, **trace_kwargs)
            def wrapper(*args, **kwargs):
                result = func(*args, **kwargs)
                
                # For LangGraph nodes, try to extract additional metadata
                if args and isinstance(args[0], dict) and 'invoice_id' in args[0]:
                    state = args[0]
                    
                    # Add metadata based on function name and state
                    metadata = self._extract_node_metadata(func.__name__, state, result)
                    
                    # This metadata is available to the traceable decorator
                    if hasattr(wrapper, '_langsmith_extra'):
                        wrapper._langsmith_extra.update(metadata)
                    else:
                        wrapper._langsmith_extra = metadata
                
                return result
            return wrapper
        return decorator
    
    def _extract_node_metadata(self, func_name: str, input_state: Dict[str, Any], 
                              output_state: Dict[str, Any]) -> Dict[str, Any]:
        """Extract metadata from LangGraph node execution."""
        metadata = {
            "invoice_id": input_state.get("invoice_id", "unknown"),
            "node_name": func_name
        }
        
        # Add specific metadata based on node type
        if func_name == "ingest_excel":
            metadata.update({
                "excel_total": output_state.get("excel_total"),
                "file_path": input_state.get("file_path")
            })
        
        elif func_name == "compute_totals":
            metadata.update({
                "system_total": output_state.get("system_total"),
                "excel_total": input_state.get("excel_total")
            })
        
        elif func_name == "check_mismatch":
            excel_total = input_state.get("excel_total", 0)
            system_total = input_state.get("system_total", 0)
            metadata.update({
                "status": output_state.get("status"),
                "difference": abs(excel_total - system_total),
                "match_result": output_state.get("status") == "MATCH"
            })
        
        elif func_name == "retrieve_rules":
            failed_count = len(input_state.get("failed_invoicelines", []))
            rules_retrieved = len(output_state.get("business_rules", "").split("\n"))
            metadata.update({
                "failed_invoices_count": failed_count,
                "rules_retrieved": rules_retrieved
            })
        
        elif func_name == "llm_analysis":
            total_discrepancies = (
                len(input_state.get('missing_tracking', [])) + 
                len(input_state.get('duplicate_tracking', [])) + 
                len(input_state.get('mismatched_invoicelines', [])) + 
                len(input_state.get('failed_invoicelines', []))
            )
            metadata.update({
                "total_discrepancies": total_discrepancies,
                "has_analysis": bool(output_state.get("analysis"))
            })
        
        elif func_name == "generate_report":
            final_report = output_state.get("final_report", {})
            issues = final_report.get("issues", {})
            metadata.update({
                "final_status": final_report.get("status"),
                "total_issues": sum(issues.values()) if issues else 0,
                "report_generated": bool(final_report)
            })
        
        return metadata
    
    def trace_langgraph_node(self, node_name: str):
        """Specific decorator for LangGraph nodes."""
        return self.trace_function(
            name=f"langgraph_node_{node_name}",
            tags=["langgraph", "invoice_reconciliation", node_name]
        )
    
    def trace_llm_call(self, model_name: str):
        """Specific decorator for LLM calls."""
        return self.trace_function(
            name=f"llm_call_{model_name}",
            tags=["llm", "inference", model_name]
        )
    
    def trace_retrieval(self, retrieval_type: str):
        """Specific decorator for retrieval operations."""
        return self.trace_function(
            name=f"retrieval_{retrieval_type}",
            tags=["retrieval", "rag", retrieval_type]
        )
    
    def log_evaluation_run(self, test_case_id: str, results: Dict[str, Any], 
                          execution_time: float = 0.0, success: bool = True,
                          error: Optional[str] = None) -> Optional[str]:
        """Log evaluation results to LangSmith."""
        if not self.enabled or not self.client:
            return None
            
        try:
            # Extract key metrics for tagging
            tags = ["evaluation", "batch_run", f"case_type_{test_case_id.split('_')[0]}"]
            
            if results.get("custom_metrics"):
                custom_summary = results["custom_metrics"].get("summary", {})
                if "average_scores" in custom_summary:
                    avg_scores = custom_summary["average_scores"]
                    if "overall_pipeline" in avg_scores:
                        score = avg_scores["overall_pipeline"]
                        if score >= 0.8:
                            tags.append("high_performance")
                        elif score >= 0.6:
                            tags.append("medium_performance")
                        else:
                            tags.append("low_performance")
            
            # Add success/failure tag
            tags.append("success" if success else "failed")
            
            # Create run in LangSmith
            run_id = str(uuid.uuid4())
            
            run = self.client.create_run(
                name=f"evaluation_{test_case_id}",
                project_name=config.LANGSMITH_PROJECT,
                inputs={"test_case_id": test_case_id, "evaluation_type": "invoice_reconciliation"},
                outputs={
                    "success": success,
                    "execution_time": execution_time,
                    "error": error,
                    **results
                },
                run_type="chain",
                tags=tags,
                extra={
                    "evaluation_framework": "ragas_langsmith",
                    "pipeline_version": "1.0.0"
                }
            )
            
            print(f"✅ Logged evaluation results for {test_case_id} to LangSmith")
            return run.id if hasattr(run, 'id') else run_id
            
        except Exception as e:
            print(f"❌ Failed to log evaluation results for {test_case_id}: {e}")
            return None
    
    def create_evaluation_session(self, session_name: str, metadata: Dict[str, Any] = None) -> Optional[str]:
        """Create a new evaluation session in LangSmith."""
        if not self.enabled or not self.client:
            return None
            
        try:
            session_id = str(uuid.uuid4())
            session_metadata = metadata or {}
            
            # Create a parent run for the evaluation session
            session_run = self.client.create_run(
                name=f"evaluation_session_{session_name}",
                project_name=config.LANGSMITH_PROJECT,
                inputs={
                    "session_name": session_name,
                    "timestamp": datetime.now().isoformat(),
                    **session_metadata
                },
                run_type="chain",
                tags=["evaluation_session", "batch_evaluation"],
                extra={
                    "session_id": session_id,
                    "evaluation_framework": "ragas_langsmith"
                }
            )
            
            print(f"✅ Created evaluation session: {session_name}")
            return session_run.id if hasattr(session_run, 'id') else session_id
            
        except Exception as e:
            print(f"❌ Failed to create evaluation session {session_name}: {e}")
            return None
    
    def get_project_url(self) -> Optional[str]:
        """Get the LangSmith project dashboard URL."""
        if not self.enabled:
            return None
        
        base_url = config.LANGSMITH_ENDPOINT.replace('api.', '')
        return f"{base_url}/o/default/p/{config.LANGSMITH_PROJECT}"
    
    def get_run_url(self, run_id: str) -> Optional[str]:
        """Get the URL for a specific run in LangSmith."""
        if not self.enabled or not run_id:
            return None
        
        project_url = self.get_project_url()
        if project_url:
            return f"{project_url}/r/{run_id}"
        return None


# Global tracer instance
tracer = LangSmithTracer()


def enable_tracing():
    """Enable LangSmith tracing globally."""
    tracer.enabled = True
    tracer._setup_tracing()


def disable_tracing():
    """Disable LangSmith tracing globally."""
    tracer.enabled = False
    os.environ.pop("LANGCHAIN_TRACING_V2", None)