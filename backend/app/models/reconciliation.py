from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class ReconcileRequest(BaseModel):
    """Request model for reconciliation endpoint."""
    invoice_id: str = Field(..., description="Invoice ID to reconcile against")


class ReconcilationSummary(BaseModel):
    """Summary of reconciliation totals."""
    excel_total: float = Field(..., description="Total amount from Excel file")
    system_total: float = Field(..., description="Total amount from system")
    difference: float = Field(..., description="Difference between Excel and system totals")


class ReconciliationIssues(BaseModel):
    """Count of different types of reconciliation issues."""
    missing_tracking: int = Field(..., description="Number of missing tracking entries")
    duplicate_tracking: int = Field(..., description="Number of duplicate tracking entries")
    mismatched_invoicelines: int = Field(..., description="Number of mismatched invoice lines")
    failed_invoicelines: int = Field(..., description="Number of failed invoice lines")


class ReconciliationReport(BaseModel):
    """Complete reconciliation report."""
    invoice_id: str = Field(..., description="Invoice ID that was reconciled")
    status: str = Field(..., description="Overall reconciliation status (MATCH/MISMATCH)")
    summary: ReconcilationSummary = Field(..., description="Financial summary")
    issues: ReconciliationIssues = Field(..., description="Issue counts")
    analysis: str = Field(..., description="LLM analysis of discrepancies")
    vendor_stats: List[Dict[str, Any]] = Field(default_factory=list, description="Per-vendor parcel count and charge amount")


class ReconcileResponse(BaseModel):
    """Response model for reconciliation endpoint."""
    success: bool = Field(..., description="Whether reconciliation completed successfully")
    report: Optional[ReconciliationReport] = Field(None, description="Reconciliation report if successful")
    error: Optional[str] = Field(None, description="Error message if failed")
    processing_time_ms: int = Field(..., description="Time taken for reconciliation in milliseconds")
    timestamp: datetime = Field(default_factory=datetime.now, description="When reconciliation was completed")


class ReconciliationError(BaseModel):
    """Error response for reconciliation failures."""
    success: bool = Field(False, description="Always false for error responses")
    error: str = Field(..., description="Error message")
    error_type: str = Field(..., description="Type of error (validation, processing, system)")
    timestamp: datetime = Field(default_factory=datetime.now, description="When error occurred")