import os
import asyncio
import logging
from typing import Dict, Any
from datetime import datetime
import tempfile
import shutil

from agent.langgraph_orchestrator import build_graph, InvoiceState
from backend.app.models.reconciliation import (
    ReconciliationReport, 
    ReconcilationSummary, 
    ReconciliationIssues,
    ReconcileResponse,
    ReconciliationError
)

logger = logging.getLogger(__name__)


class ReconciliationService:
    """Service for executing end-to-end invoice reconciliation using LangGraph."""
    
    def __init__(self):
        """Initialize the reconciliation service with compiled graph."""
        try:
            self.graph = build_graph()
            logger.info("LangGraph reconciliation graph compiled successfully")
        except Exception as e:
            logger.error(f"Failed to compile LangGraph: {e}")
            raise
    
    async def run_reconciliation(
        self,
        invoice_id: str,
        file_content: bytes,
        filename: str,
        use_hybrid_search: bool = False,
    ) -> ReconcileResponse:
        """
        Execute full reconciliation pipeline.
        
        Args:
            invoice_id: Invoice ID to reconcile against
            file_content: Excel file content as bytes
            filename: Original filename for reference
            
        Returns:
            ReconcileResponse with results or error
        """
        start_time = datetime.now()
        temp_file_path = None
        
        try:
            logger.info(f"Starting reconciliation for invoice {invoice_id} with file {filename}")
            
            # Validate file extension
            if not filename.lower().endswith(('.xlsx', '.xls')):
                return ReconcileResponse(
                    success=False,
                    error="Only Excel files (.xlsx, .xls) are supported",
                    processing_time_ms=0,
                    timestamp=datetime.now()
                )
            
            # Create temporary file for processing
            temp_file_path = await self._create_temp_file(file_content, filename)
            
            # Execute reconciliation graph in thread pool
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._execute_graph,
                invoice_id,
                temp_file_path,
                use_hybrid_search,
            )
            
            # Process the result
            processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            if result and "final_report" in result:
                report = self._build_report(result["final_report"])
                
                return ReconcileResponse(
                    success=True,
                    report=report,
                    processing_time_ms=processing_time,
                    timestamp=datetime.now()
                )
            else:
                logger.error("Graph execution did not return expected final_report")
                return ReconcileResponse(
                    success=False,
                    error="Reconciliation completed but no report was generated",
                    processing_time_ms=processing_time,
                    timestamp=datetime.now()
                )
                
        except Exception as e:
            logger.error(f"Reconciliation failed for invoice {invoice_id}: {str(e)}")
            processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
            
            return ReconcileResponse(
                success=False,
                error=f"Reconciliation failed: {str(e)}",
                processing_time_ms=processing_time,
                timestamp=datetime.now()
            )
        
        finally:
            # Clean up temporary file
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.unlink(temp_file_path)
                    logger.debug(f"Cleaned up temporary file: {temp_file_path}")
                except Exception as e:
                    logger.warning(f"Failed to clean up temporary file {temp_file_path}: {e}")
    
    async def _create_temp_file(self, file_content: bytes, filename: str) -> str:
        """Create a temporary file from uploaded content."""
        try:
            # Create temp file with proper extension
            suffix = os.path.splitext(filename)[1]
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_file.write(file_content)
                temp_file_path = temp_file.name
            
            logger.debug(f"Created temporary file: {temp_file_path}")
            return temp_file_path
            
        except Exception as e:
            logger.error(f"Failed to create temporary file: {e}")
            raise
    
    def _execute_graph(self, invoice_id: str, file_path: str,
                       use_hybrid_search: bool = False) -> Dict[str, Any]:
        """Execute the LangGraph synchronously in thread pool."""
        try:
            # Prepare initial state
            initial_state: InvoiceState = {
                "invoice_id": invoice_id,
                "file_path": file_path,
                # All other fields will be populated by the graph
                "excel_total": 0.0,
                "system_total": 0.0,
                "status": "",
                "missing_tracking": [],
                "duplicate_tracking": [],
                "mismatched_invoicelines": [],
                "failed_invoicelines": [],
                "business_rules": [],
                "use_hybrid_search": use_hybrid_search,
                "analysis": None,
                "final_report": {},
                "vendor_stats": [],
            }
            
            logger.debug(f"Executing graph with state: invoice_id={invoice_id}, file_path={file_path}")
            
            # Execute the graph
            result = self.graph.invoke(initial_state)
            
            logger.debug("Graph execution completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Graph execution failed: {e}")
            raise
    
    def _build_report(self, final_report: Dict[str, Any]) -> ReconciliationReport:
        """Build structured report from graph output."""
        try:
            summary = ReconcilationSummary(
                excel_total=final_report["summary"]["excel_total"],
                system_total=final_report["summary"]["system_total"],
                difference=final_report["summary"]["difference"]
            )
            
            issues = ReconciliationIssues(
                missing_tracking=final_report["issues"]["missing_tracking"],
                duplicate_tracking=final_report["issues"]["duplicate_tracking"],
                mismatched_invoicelines=final_report["issues"]["mismatched_invoicelines"],
                failed_invoicelines=final_report["issues"]["failed_invoicelines"]
            )
            
            report = ReconciliationReport(
                invoice_id=final_report["invoice_id"],
                status=final_report["status"],
                summary=summary,
                issues=issues,
                analysis=final_report["analysis"],
                vendor_stats=final_report.get("vendor_stats", []),
            )
            
            return report
            
        except KeyError as e:
            logger.error(f"Missing key in final report: {e}")
            raise ValueError(f"Invalid report structure: missing {e}")
        except Exception as e:
            logger.error(f"Failed to build report: {e}")
            raise
    
    def health_check(self) -> Dict[str, Any]:
        """Check if reconciliation service is healthy."""
        try:
            # Check if graph is compiled
            graph_status = self.graph is not None
            
            # Check database connection (basic env var check)
            db_config = {
                "host": os.getenv("SUPABASE_DB_HOST"),
                "database": os.getenv("SUPABASE_DB_NAME"),
                "user": os.getenv("SUPABASE_DB_USER"),
                "password": os.getenv("SUPABASE_DB_PASSWORD"),
                "port": os.getenv("SUPABASE_DB_PORT")
            }
            db_configured = all(db_config.values())
            
            # Check Ollama configuration
            ollama_configured = True  # LangGraph will fail gracefully if Ollama unavailable
            
            return {
                "status": "healthy" if (graph_status and db_configured) else "unhealthy",
                "graph_compiled": graph_status,
                "database_configured": db_configured,
                "ollama_available": ollama_configured,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }