import React, { useState } from 'react';
import { useDropzone } from 'react-dropzone';
import toast from 'react-hot-toast';
import { X, Upload, FileText, Loader2, AlertCircle, CheckCircle, XCircle } from 'lucide-react';

import { documentsAPI, handleAPIError } from '../services/api';

const DocumentUploadModal = ({ isOpen, onClose, onSuccess }) => {
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [errors, setErrors] = useState({});

  // Dropzone configuration
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: {
      'application/pdf': ['.pdf'],
      'text/plain': ['.txt'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx']
    },
    maxFiles: 10, // Allow multiple files
    maxSize: 10 * 1024 * 1024, // 10MB per file
    onDrop: (acceptedFiles, rejectedFiles) => {
      // Handle rejected files
      if (rejectedFiles.length > 0) {
        rejectedFiles.forEach((rejection) => {
          if (rejection.errors.some(e => e.code === 'file-too-large')) {
            toast.error(`File "${rejection.file.name}" is too large (max 10MB)`);
          } else if (rejection.errors.some(e => e.code === 'file-invalid-type')) {
            toast.error(`File "${rejection.file.name}" has unsupported type`);
          } else if (rejection.errors.some(e => e.code === 'too-many-files')) {
            toast.error('Too many files selected (max 10 files)');
          } else {
            toast.error(`Invalid file: "${rejection.file.name}"`);
          }
        });
      }

      // Handle accepted files
      if (acceptedFiles.length > 0) {
        setSelectedFiles(prev => [...prev, ...acceptedFiles]);
        setErrors(prev => ({ ...prev, files: null }));
      }
    }
  });

  // Validation
  const validateForm = () => {
    const newErrors = {};

    if (selectedFiles.length === 0) {
      newErrors.files = 'At least one document is required';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Handle document upload submission
  const handleSubmit = async () => {
    if (!validateForm()) {
      return;
    }

    setIsLoading(true);
    setUploadProgress(0);

    const uploadStartTime = Date.now();

    try {
      console.log('Starting document upload:', {
        fileCount: selectedFiles.length,
        fileNames: selectedFiles.map(f => f.name)
      });

      const response = await documentsAPI.upload(selectedFiles, setUploadProgress);

      console.log('Document upload response:', response.data);

      if (response.data.success) {
        const results = response.data.results;

        // Show success message
        if (results.failure_count === 0) {
          toast.success(`Successfully processed ${results.success_count} documents and created ${results.total_chunks_created} embeddings!`);
        } else {
          toast.success(`Processed ${results.success_count} of ${results.total_files} documents`);
          if (results.failure_count > 0) {
            toast.error(`${results.failure_count} documents failed to process`);
          }
        }

        // Call success callback with the results
        if (onSuccess) {
          onSuccess(response.data.results, Date.now() - uploadStartTime);
        }
        
        // Close modal and reset form
        handleClose();
      } else {
        const errorMessage = response.data.error || 'Document upload failed';
        toast.error(errorMessage);
        console.error('Document upload failed:', response.data);
      }

    } catch (error) {
      console.error('Document upload error:', error);
      const errorMessage = handleAPIError(error);
      toast.error(`Document upload failed: ${errorMessage}`);
    } finally {
      setIsLoading(false);
      setUploadProgress(0);
    }
  };

  // Handle modal close
  const handleClose = () => {
    if (isLoading) {
      return; // Prevent closing while loading
    }
    
    setSelectedFiles([]);
    setUploadProgress(0);
    setErrors({});
    onClose();
  };

  // Remove selected file
  const removeFile = (indexToRemove) => {
    setSelectedFiles(prev => prev.filter((_, index) => index !== indexToRemove));
    setErrors(prev => ({ ...prev, files: null }));
  };

  // Get file type icon
  const getFileIcon = (fileName) => {
    const ext = fileName.split('.').pop().toLowerCase();
    switch (ext) {
      case 'pdf':
        return <FileText className="w-6 h-6 text-red-500" />;
      case 'txt':
        return <FileText className="w-6 h-6 text-blue-500" />;
      case 'docx':
        return <FileText className="w-6 h-6 text-blue-600" />;
      default:
        return <FileText className="w-6 h-6 text-gray-500" />;
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">
            Add Documents to Knowledge Base
          </h2>
          <button
            onClick={handleClose}
            disabled={isLoading}
            className="p-1 text-gray-400 hover:text-gray-600 disabled:opacity-50"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-6">
          {/* Instructions */}
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <p className="text-sm text-blue-800">
              Upload PDF, TXT, or DOCX documents to add them to your knowledge base. 
              These documents will be available during reconciliation to provide additional context and insights.
            </p>
          </div>

          {/* File Upload Area */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Documents (PDF, TXT, DOCX)
            </label>
            
            {/* Dropzone */}
            <div
              {...getRootProps()}
              className={`border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition-colors ${
                isDragActive
                  ? 'border-primary-500 bg-primary-50'
                  : errors.files
                  ? 'border-red-500 bg-red-50'
                  : 'border-gray-300 hover:border-gray-400'
              } ${isLoading ? 'pointer-events-none opacity-50' : ''}`}
            >
              <input {...getInputProps()} />
              <Upload className="w-8 h-8 mx-auto mb-2 text-gray-400" />
              <p className="text-sm text-gray-600">
                {isDragActive ? (
                  'Drop your documents here'
                ) : (
                  <>
                    Drag & drop documents here, or{' '}
                    <span className="text-primary-600 font-medium">click to browse</span>
                  </>
                )}
              </p>
              <p className="text-xs text-gray-500 mt-1">
                Supports PDF, TXT, and DOCX files (max 10MB each, up to 10 files)
              </p>
            </div>
            
            {errors.files && (
              <p className="mt-1 text-sm text-red-600 flex items-center">
                <AlertCircle className="w-4 h-4 mr-1" />
                {errors.files}
              </p>
            )}
          </div>

          {/* Selected Files List */}
          {selectedFiles.length > 0 && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Selected Documents ({selectedFiles.length})
              </label>
              <div className="space-y-2 max-h-48 overflow-y-auto border border-gray-200 rounded-lg p-3">
                {selectedFiles.map((file, index) => (
                  <div key={index} className="flex items-center justify-between bg-gray-50 p-2 rounded">
                    <div className="flex items-center">
                      {getFileIcon(file.name)}
                      <div className="ml-3">
                        <p className="text-sm font-medium text-gray-900">
                          {file.name}
                        </p>
                        <p className="text-xs text-gray-500">
                          {(file.size / 1024 / 1024).toFixed(2)} MB
                        </p>
                      </div>
                    </div>
                    
                    {!isLoading && (
                      <button
                        onClick={() => removeFile(index)}
                        className="p-1 text-gray-400 hover:text-gray-600"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Upload Progress */}
          {isLoading && uploadProgress > 0 && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <div className="flex items-center mb-2">
                <Loader2 className="w-5 h-5 animate-spin text-blue-500 mr-3" />
                <div>
                  <p className="text-sm font-medium text-blue-900">
                    Processing Documents
                  </p>
                  <p className="text-xs text-blue-700">
                    Upload Progress: {uploadProgress}%
                  </p>
                </div>
              </div>
              <div className="w-full bg-blue-200 rounded-full h-2">
                <div 
                  className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}

          {/* Processing Status */}
          {isLoading && uploadProgress === 0 && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <div className="flex items-center">
                <Loader2 className="w-5 h-5 animate-spin text-blue-500 mr-3" />
                <div>
                  <p className="text-sm font-medium text-blue-900">
                    Preparing Documents
                  </p>
                  <p className="text-xs text-blue-700">
                    This may take a few minutes for multiple files...
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end space-x-3 p-6 border-t border-gray-200">
          <button
            onClick={handleClose}
            disabled={isLoading}
            className="btn-secondary"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={isLoading || selectedFiles.length === 0}
            className="btn-primary"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
                Processing...
              </>
            ) : (
              `Upload ${selectedFiles.length} Document${selectedFiles.length !== 1 ? 's' : ''}`
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default DocumentUploadModal;