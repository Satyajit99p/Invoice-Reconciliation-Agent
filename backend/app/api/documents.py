"""
Document upload and processing API endpoints.
"""

import logging
from typing import Annotated
from fastapi import APIRouter, HTTPException, UploadFile, File, BackgroundTasks

from backend.app.services.document_service import DocumentProcessor

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/documents/upload")
async def upload_documents(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Upload and process multiple documents to add their embeddings to ChromaDB.
    Supports PDF, TXT, and DOCX files.
    """
    try:
        # Validate that files were provided
        if not file:
            raise HTTPException(status_code=400, detail="No files provided")

        # Validate file count (limit to reasonable number)
        # max_files = 10  # Configurable limit
        # if len(files) > max_files:
        #     raise HTTPException(
        #         status_code=400, 
        #         detail=f"Too many files. Maximum {max_files} files allowed per upload"
        #     )

        # Validate file types and sizes
        allowed_extensions = {'.pdf', '.txt', '.docx'}
        max_file_size = 10 * 1024 * 1024  # 10MB per file
        
        # validated_files = []
        # for file in files:
        #     # Check filename
        if not file.filename:
            raise HTTPException(status_code=400, detail="File has no filename")
            
        # Check file extension
        import os
        file_extension = os.path.splitext(file.filename)[1].lower()
        if file_extension not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File '{file.filename}' has unsupported type '{file_extension}'. "
                        f"Allowed types: {', '.join(allowed_extensions)}"
            )
            
        # Check file size (peek at content)
        file_content = await file.read()
        if len(file_content) == 0:
            raise HTTPException(
                status_code=400,
                detail=f"File '{file.filename}' is empty"
            )
            
        if len(file_content) > max_file_size:
            raise HTTPException(
                status_code=400,
                detail=f"File '{file.filename}' is too large. Maximum size: {max_file_size} bytes"
            )
            
        # Reset file position and add to validated list
        await file.seek(0)
        # validated_files.append(file)

        # Process documents
        processor = DocumentProcessor()
        
        # logger.info(f"Processing {len(validated_files)} documents")
        results = await processor.process_documents([file])

        # Prepare response
        response_data = {
            "success": True,
            "message": f"Processed {results['success_count']} of {results['total_files']} documents",
            "results": {
                "total_files": results["total_files"],
                "success_count": results["success_count"],
                "failure_count": results["failure_count"],
                "total_chunks_created": results["total_chunks"],
                "processed_documents": results["processed_documents"],
                "failed_documents": results["failed_documents"]
            }
        }

        # Log results
        if results["failure_count"] > 0:
            logger.warning(f"Some documents failed to process: {results['failed_documents']}")
        
        logger.info(f"Document upload completed: {results['success_count']} succeeded, "
                   f"{results['failure_count']} failed, {results['total_chunks']} total chunks created")

        return response_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in document upload: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error during document processing: {str(e)}"
        )


@router.get("/documents/stats")
async def get_document_stats():
    """Get statistics about document processing."""
    try:
        processor = DocumentProcessor()
        stats = processor.get_processing_stats()
        
        return {
            "success": True,
            "stats": stats
        }
    
    except Exception as e:
        logger.error(f"Error getting document stats: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get document statistics: {str(e)}"
        )


@router.get("/documents/health")
async def health_check():
    """Health check endpoint for document processing service."""
    try:
        # Test ChromaDB connection and RagHelper initialization
        processor = DocumentProcessor()
        stats = processor.get_processing_stats()
        
        return {
            "status": "healthy",
            "service": "document_processor",
            "collection": stats["collection_name"],
            "available": stats["available"]
        }
    
    except Exception as e:
        logger.error(f"Document service health check failed: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Document service unhealthy: {str(e)}"
        )