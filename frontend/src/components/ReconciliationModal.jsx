import React, { useState } from 'react';
import { useDropzone } from 'react-dropzone';
import toast from 'react-hot-toast';
import { X, Upload, FileSpreadsheet, Loader2, AlertCircle } from 'lucide-react';

import { reconciliationAPI, handleAPIError } from '../services/api';

const ReconciliationModal = ({ isOpen, onClose, onSuccess, useHybridSearch = false }) => {
  const [invoiceId, setInvoiceId] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [errors, setErrors] = useState({});

  // Dropzone configuration
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: {
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
      'application/vnd.ms-excel': ['.xls']
    },
    maxFiles: 1,
    maxSize: 10 * 1024 * 1024, // 10MB
    onDrop: (acceptedFiles, rejectedFiles) => {
      if (rejectedFiles.length > 0) {
        const rejection = rejectedFiles[0];
        if (rejection.errors.some(e => e.code === 'file-too-large')) {
          toast.error('File size exceeds 10MB limit');
        } else if (rejection.errors.some(e => e.code === 'file-invalid-type')) {
          toast.error('Only Excel files (.xlsx, .xls) are supported');
        } else {
          toast.error('Invalid file selected');
        }
        return;
      }

      if (acceptedFiles.length > 0) {
        setSelectedFile(acceptedFiles[0]);
        setErrors(prev => ({ ...prev, file: null }));
      }
    }
  });

  // Validation
  const validateForm = () => {
    const newErrors = {};

    if (!invoiceId.trim()) {
      newErrors.invoiceId = 'Invoice ID is required';
    } else if (invoiceId.trim().length < 3) {
      newErrors.invoiceId = 'Invoice ID must be at least 3 characters';
    }

    if (!selectedFile) {
      newErrors.file = 'Excel file is required';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Handle reconciliation submission
  const handleSubmit = async () => {
    if (!validateForm()) {
      return;
    }

    setIsLoading(true);
    setUploadProgress(0);

    try {
      console.log('Starting reconciliation:', { 
        invoiceId: invoiceId.trim(), 
        fileName: selectedFile.name 
      });

      const response = await reconciliationAPI.run(
        invoiceId.trim(),
        selectedFile,
        setUploadProgress,
        useHybridSearch
      );

      console.log('Reconciliation response:', response.data);

      if (response.data.success) {
        toast.success('Reconciliation completed successfully!');

        // Call success callback with the report
        if (onSuccess) {
          onSuccess(response.data.report, invoiceId.trim(), selectedFile.name, response.data.processing_time_ms);
        }
        
        // Close modal and reset form
        handleClose();
      } else {
        const errorMessage = response.data.error || 'Reconciliation failed';
        toast.error(errorMessage);
        console.error('Reconciliation failed:', response.data);
      }

    } catch (error) {
      console.error('Reconciliation error:', error);
      const errorMessage = handleAPIError(error);
      toast.error(`Reconciliation failed: ${errorMessage}`);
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
    
    setInvoiceId('');
    setSelectedFile(null);
    setUploadProgress(0);
    setErrors({});
    onClose();
  };

  // Remove selected file
  const removeFile = () => {
    setSelectedFile(null);
    setErrors(prev => ({ ...prev, file: null }));
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-md mx-4">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">
            Run Full Reconciliation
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
          {/* Invoice ID Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Invoice ID *
            </label>
            <input
              type="text"
              value={invoiceId}
              onChange={(e) => {
                setInvoiceId(e.target.value);
                setErrors(prev => ({ ...prev, invoiceId: null }));
              }}
              placeholder="Enter invoice ID (e.g., INV-001)"
              className={`input ${errors.invoiceId ? 'border-red-500 focus:border-red-500 focus:ring-red-500' : ''}`}
              disabled={isLoading}
            />
            {errors.invoiceId && (
              <p className="mt-1 text-sm text-red-600 flex items-center">
                <AlertCircle className="w-4 h-4 mr-1" />
                {errors.invoiceId}
              </p>
            )}
          </div>

          {/* File Upload */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Excel File *
            </label>
            
            {!selectedFile ? (
              <div
                {...getRootProps()}
                className={`border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition-colors ${
                  isDragActive
                    ? 'border-primary-500 bg-primary-50'
                    : errors.file
                    ? 'border-red-500 bg-red-50'
                    : 'border-gray-300 hover:border-gray-400'
                } ${isLoading ? 'pointer-events-none opacity-50' : ''}`}
              >
                <input {...getInputProps()} />
                <Upload className="w-8 h-8 mx-auto mb-2 text-gray-400" />
                <p className="text-sm text-gray-600">
                  {isDragActive ? (
                    'Drop your Excel file here'
                  ) : (
                    <>
                      Drag & drop an Excel file here, or{' '}
                      <span className="text-primary-600 font-medium">click to browse</span>
                    </>
                  )}
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  Supports .xlsx and .xls files (max 10MB)
                </p>
              </div>
            ) : (
              <div className="border border-gray-300 rounded-lg p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center">
                    <FileSpreadsheet className="w-8 h-8 text-green-500 mr-3" />
                    <div>
                      <p className="text-sm font-medium text-gray-900">
                        {selectedFile.name}
                      </p>
                      <p className="text-xs text-gray-500">
                        {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                      </p>
                    </div>
                  </div>
                  
                  {!isLoading && (
                    <button
                      onClick={removeFile}
                      className="p-1 text-gray-400 hover:text-gray-600"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                </div>
                
                {/* Upload Progress */}
                {isLoading && uploadProgress > 0 && (
                  <div className="mt-3">
                    <div className="flex justify-between text-xs text-gray-600 mb-1">
                      <span>Uploading...</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-1.5">
                      <div 
                        className="bg-primary-600 h-1.5 rounded-full transition-all duration-300"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
            
            {errors.file && (
              <p className="mt-1 text-sm text-red-600 flex items-center">
                <AlertCircle className="w-4 h-4 mr-1" />
                {errors.file}
              </p>
            )}
          </div>

          {/* Processing Status */}
          {isLoading && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <div className="flex items-center">
                <Loader2 className="w-5 h-5 animate-spin text-blue-500 mr-3" />
                <div>
                  <p className="text-sm font-medium text-blue-900">
                    Processing Reconciliation
                  </p>
                  <p className="text-xs text-blue-700">
                    This may take up to 2 minutes...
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
            disabled={isLoading || !invoiceId.trim() || !selectedFile}
            className="btn-primary"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
                Processing...
              </>
            ) : (
              'Run Reconciliation'
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ReconciliationModal;