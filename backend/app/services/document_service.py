"""
Document processing service for handling PDF, TXT, and DOCX files.
"""

import os
import logging
import tempfile
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

import pdfplumber
from docx import Document

from service.chromadb_service import RagHelper
from backend.app.core.config import get_upload_path

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Service for processing and embedding documents."""

    def __init__(self):
        self.rag_helper = RagHelper()
        self.collection_name = "invoice_reconciliation_rules"

    def extract_text_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file using pdfplumber."""
        try:
            text_content = []
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_content.append(page_text)
            
            return "\n\n".join(text_content)
        except Exception as e:
            logger.error(f"Error extracting text from PDF {file_path}: {e}")
            raise ValueError(f"Failed to extract text from PDF: {str(e)}")

    def extract_text_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX file using python-docx."""
        try:
            doc = Document(file_path)
            paragraphs = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    paragraphs.append(paragraph.text.strip())
            
            return "\n\n".join(paragraphs)
        except Exception as e:
            logger.error(f"Error extracting text from DOCX {file_path}: {e}")
            raise ValueError(f"Failed to extract text from DOCX: {str(e)}")

    def extract_text_from_txt(self, file_path: str) -> str:
        """Extract text from TXT file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        except UnicodeDecodeError:
            # Try with different encoding if UTF-8 fails
            try:
                with open(file_path, 'r', encoding='latin1') as file:
                    return file.read()
            except Exception as e:
                logger.error(f"Error reading TXT file {file_path}: {e}")
                raise ValueError(f"Failed to read TXT file: {str(e)}")
        except Exception as e:
            logger.error(f"Error extracting text from TXT {file_path}: {e}")
            raise ValueError(f"Failed to extract text from TXT: {str(e)}")

    def extract_text_from_file(self, file_path: str, file_type: str) -> str:
        """Extract text from file based on its type."""
        file_type_lower = file_type.lower()
        
        if file_type_lower == '.pdf':
            return self.extract_text_from_pdf(file_path)
        elif file_type_lower == '.docx':
            return self.extract_text_from_docx(file_path)
        elif file_type_lower == '.txt':
            return self.extract_text_from_txt(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    def process_single_document(
        self, 
        file_path: str, 
        filename: str, 
        file_size: int, 
        file_type: str
    ) -> Dict[str, Any]:
        """Process a single document and return processing result."""
        try:
            # Extract text based on file type
            text_content = self.extract_text_from_file(file_path, file_type)
            
            if not text_content.strip():
                raise ValueError("No text content extracted from file")

            # Create document metadata
            upload_date = datetime.now().isoformat()
            
            document_data = {
                "text": text_content,
                "filename": filename,
                "file_type": file_type,
                "file_size": file_size,
                "upload_date": upload_date,
            }

            # Process with RagHelper
            chunks_count = self.rag_helper.save_text_embeddings(
                text_content=text_content,
                source_name=filename,
                collection_name=self.collection_name,
                base_metadata={
                    "file_type": file_type,
                    "file_size": file_size,
                    "upload_date": upload_date,
                }
            )

            return {
                "filename": filename,
                "status": "success",
                "chunks_created": chunks_count,
                "text_length": len(text_content),
                "upload_date": upload_date
            }

        except Exception as e:
            logger.error(f"Error processing document {filename}: {e}")
            return {
                "filename": filename,
                "status": "failed",
                "error": str(e),
                "chunks_created": 0
            }

    async def process_documents(
        self, 
        files: List[Any], 
        temp_dir: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process multiple uploaded documents and add them to ChromaDB.
        
        Args:
            files: List of UploadFile objects
            temp_dir: Optional temporary directory for file processing
        
        Returns:
            Dict containing processing results and statistics
        """
        results = {
            "processed_documents": [],
            "failed_documents": [],
            "total_files": len(files),
            "success_count": 0,
            "failure_count": 0,
            "total_chunks": 0
        }

        # Use provided temp directory or create one
        if temp_dir is None:
            temp_dir = tempfile.mkdtemp()

        try:
            for file in files:
                try:
                    # Validate file type
                    file_extension = os.path.splitext(file.filename)[1].lower()
                    if file_extension not in ['.pdf', '.txt', '.docx']:
                        results["failed_documents"].append({
                            "filename": file.filename,
                            "error": f"Unsupported file type: {file_extension}",
                            "status": "failed"
                        })
                        results["failure_count"] += 1
                        continue

                    # Read file content
                    file_content = await file.read()
                    file_size = len(file_content)

                    # Save to temporary file for processing
                    temp_file_path = os.path.join(temp_dir, f"{uuid.uuid4()}_{file.filename}")
                    with open(temp_file_path, "wb") as temp_file:
                        temp_file.write(file_content)

                    # Process the document
                    result = self.process_single_document(
                        file_path=temp_file_path,
                        filename=file.filename,
                        file_size=file_size,
                        file_type=file_extension
                    )

                    if result["status"] == "success":
                        results["processed_documents"].append(result)
                        results["success_count"] += 1
                        results["total_chunks"] += result["chunks_created"]
                    else:
                        results["failed_documents"].append(result)
                        results["failure_count"] += 1

                    # Clean up temporary file
                    try:
                        os.remove(temp_file_path)
                    except:
                        pass

                except Exception as e:
                    logger.error(f"Error processing file {file.filename}: {e}")
                    results["failed_documents"].append({
                        "filename": file.filename,
                        "error": str(e),
                        "status": "failed"
                    })
                    results["failure_count"] += 1

        finally:
            # Clean up temp directory
            try:
                os.rmdir(temp_dir)
            except:
                pass

        logger.info(f"Document processing completed. Success: {results['success_count']}, "
                   f"Failed: {results['failure_count']}, Total chunks: {results['total_chunks']}")

        return results

    def get_processing_stats(self) -> Dict[str, Any]:
        """Get statistics about processed documents."""
        # This could be enhanced to query ChromaDB for actual statistics
        return {
            "collection_name": self.collection_name,
            "available": True
        }