import logging
from typing import Dict, Any
from fastapi import APIRouter, File, UploadFile, Form, HTTPException, Depends, status
from fastapi.responses import JSONResponse

from backend.app.models.reconciliation import (
    ReconcileResponse, 
    ReconciliationError,
    ReconcileRequest
)
from backend.app.services.reconciliation_service import ReconciliationService

logger = logging.getLogger(__name__)

router = APIRouter()

# Dependency to get reconciliation service
def get_reconciliation_service() -> ReconciliationService:
    """Get reconciliation service instance."""
    return ReconciliationService()


@router.post(
    "/reconciliation/run", 
    response_model=ReconcileResponse,
    responses={
        400: {"model": ReconciliationError, "description": "Validation error"},
        500: {"model": ReconciliationError, "description": "Processing error"}
    }
)
async def run_reconciliation(
    invoice_id: str = Form(..., description="Invoice ID to reconcile against"),
    file: UploadFile = File(..., description="Excel file to reconcile"),
    use_hybrid_search: bool = Form(False, description="Use hybrid BM25+TF-IDF+RRF retrieval"),
    service: ReconciliationService = Depends(get_reconciliation_service)
):
    """
    Execute end-to-end invoice reconciliation.
    
    Uploads an Excel file and runs the complete reconciliation pipeline 
    using LangGraph orchestrator against the specified invoice ID.
    
    Args:
        invoice_id: Invoice ID to reconcile against (from form data)
        file: Excel file upload (.xlsx or .xls)
        service: Injected reconciliation service
        
    Returns:
        ReconcileResponse with reconciliation report or error details
    """
    try:
        logger.info(f"Reconciliation request: invoice_id={invoice_id}, filename={file.filename}")
        
        # Validate input
        if not invoice_id or not invoice_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invoice ID is required and cannot be empty"
            )
        
        if not file or not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Excel file is required"
            )
        
        # Validate file type
        if not file.filename.lower().endswith(('.xlsx', '.xls')):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only Excel files (.xlsx, .xls) are supported"
            )
        
        # Validate file size (limit to 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        file_content = await file.read()
        
        if len(file_content) > max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File size exceeds 10MB limit"
            )
        
        if len(file_content) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty"
            )
        
        # Execute reconciliation
        result = await service.run_reconciliation(
            invoice_id=invoice_id.strip(),
            file_content=file_content,
            filename=file.filename,
            use_hybrid_search=use_hybrid_search,
        )
        
        logger.info(f"Reconciliation completed for {invoice_id}: success={result.success}")
        
        return result
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error(f"Unexpected error in reconciliation endpoint: {e}")
        
        error_response = ReconciliationError(
            error=f"Internal server error: {str(e)}",
            error_type="system"
        )
        
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response.dict()
        )


@router.get("/reconciliation/health")
async def reconciliation_health(
    service: ReconciliationService = Depends(get_reconciliation_service)
) -> Dict[str, Any]:
    """
    Check reconciliation service health.
    
    Returns status of LangGraph compilation, database configuration,
    and other dependencies required for reconciliation.
    """
    try:
        health_status = service.health_check()
        
        if health_status["status"] == "healthy":
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content=health_status
            )
        else:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=health_status
            )
            
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )


@router.get("/reconciliation/info")
async def reconciliation_info() -> Dict[str, Any]:
    """
    Get information about the reconciliation service.
    
    Returns details about supported file formats, size limits,
    and other service capabilities.
    """
    return {
        "service": "Invoice Reconciliation",
        "version": "1.0.0",
        "supported_formats": [".xlsx", ".xls"],
        "max_file_size_mb": 10,
        "features": [
            "Excel file ingestion",
            "Database total computation", 
            "Discrepancy detection",
            "LLM-powered analysis",
            "Structured reporting"
        ],
        "pipeline_steps": [
            "ingest_excel",
            "compute_totals", 
            "check_mismatch",
            "fetch_discrepancies",
            "retrieve_rules",
            "llm_analysis", 
            "generate_report"
        ]
    }