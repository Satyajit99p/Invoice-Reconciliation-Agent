"""
Batch evaluation runner for invoice reconciliation pipeline.
"""

import os
import json
import time
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import traceback

# Import project modules
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from agent.langgraph_orchestrator_traced import run_invoice_reconciliation
from evaluation.metrics.ragas_evaluator import RagasEvaluator, evaluate_pipeline_with_ragas
from evaluation.metrics.custom_metrics import CustomMetricsEvaluator, evaluate_reconciliation_pipeline
from evaluation.tracing import tracer
from evaluation.config import config


@dataclass
class EvaluationResult:
    """Complete evaluation result for a single test case."""
    test_case_id: str
    execution_time: float
    success: bool
    error_message: Optional[str]
    
    # Pipeline outputs
    pipeline_result: Optional[Dict[str, Any]]
    
    # Evaluation metrics
    ragas_scores: Optional[Dict[str, Any]]
    custom_metrics: Optional[Dict[str, Any]]
    
    # Metadata
    timestamp: str
    ground_truth: Dict[str, Any]


@dataclass
class BatchEvaluationReport:
    """Complete batch evaluation report."""
    evaluation_id: str
    timestamp: str
    total_cases: int
    successful_cases: int
    failed_cases: int
    average_execution_time: float
    
    # Aggregate metrics
    ragas_summary: Optional[Dict[str, Any]]
    custom_metrics_summary: Dict[str, Any]
    
    # Individual results
    detailed_results: List[EvaluationResult]
    
    # Configuration used
    evaluation_config: Dict[str, Any]


class BatchEvaluator:
    """Batch evaluator for invoice reconciliation pipeline."""
    
    def __init__(self, 
                 enable_ragas: bool = True,
                 enable_custom_metrics: bool = True,
                 enable_tracing: bool = True,
                 financial_tolerance: float = 0.01):
        """Initialize batch evaluator."""
        self.enable_ragas = enable_ragas
        self.enable_custom_metrics = enable_custom_metrics
        self.enable_tracing = enable_tracing
        self.financial_tolerance = financial_tolerance
        
        # Initialize evaluators
        if self.enable_ragas:
            try:
                self.ragas_evaluator = RagasEvaluator()
            except ImportError:
                print("Warning: Ragas not available, skipping Ragas evaluation")
                self.enable_ragas = False
                self.ragas_evaluator = None
        
        if self.enable_custom_metrics:
            self.custom_evaluator = CustomMetricsEvaluator(financial_tolerance=financial_tolerance)
        
        # Enable tracing if requested
        if self.enable_tracing:
            from evaluation.tracing import enable_tracing
            enable_tracing()
    
    def load_test_data(self, test_data_dir: str) -> Tuple[List[str], List[Dict[str, Any]]]:
        """Load test cases and ground truth from directory."""
        ground_truth_path = os.path.join(test_data_dir, "ground_truth.json")
        
        if not os.path.exists(ground_truth_path):
            raise FileNotFoundError(f"Ground truth file not found: {ground_truth_path}")
        
        with open(ground_truth_path, 'r') as f:
            ground_truths = json.load(f)
        
        # Find corresponding Excel files
        test_files = []
        for i, gt in enumerate(ground_truths):
            excel_file = os.path.join(test_data_dir, f"vendor_invoice_{i+1:03d}.xlsx")
            if os.path.exists(excel_file):
                test_files.append(excel_file)
            else:
                print(f"Warning: Excel file not found: {excel_file}")
        
        return test_files, ground_truths
    
    def run_single_evaluation(self, 
                            invoice_id: str, 
                            file_path: str, 
                            ground_truth: Dict[str, Any]) -> EvaluationResult:
        """Run evaluation for a single test case."""
        start_time = time.time()
        langsmith_run_id = None
        
        try:
            # Run the pipeline
            pipeline_result = run_invoice_reconciliation(invoice_id, file_path)
            execution_time = time.time() - start_time
            
            # Initialize result
            result = EvaluationResult(
                test_case_id=invoice_id,
                execution_time=execution_time,
                success=True,
                error_message=None,
                pipeline_result=pipeline_result,
                ragas_scores=None,
                custom_metrics=None,
                timestamp=datetime.now().isoformat(),
                ground_truth=ground_truth
            )
            
            # Run Ragas evaluation if enabled
            if self.enable_ragas and self.ragas_evaluator:
                try:
                    ragas_report = evaluate_pipeline_with_ragas([pipeline_result], [ground_truth])
                    result.ragas_scores = ragas_report
                except Exception as e:
                    print(f"Ragas evaluation failed for {invoice_id}: {e}")
                    result.ragas_scores = {"error": str(e)}
            
            # Run custom metrics evaluation
            if self.enable_custom_metrics and self.custom_evaluator:
                try:
                    custom_report = evaluate_reconciliation_pipeline(
                        [pipeline_result], [ground_truth], self.financial_tolerance
                    )
                    result.custom_metrics = custom_report
                except Exception as e:
                    print(f"Custom metrics evaluation failed for {invoice_id}: {e}")
                    result.custom_metrics = {"error": str(e)}
            
            # Log to LangSmith if tracing enabled
            if self.enable_tracing:
                langsmith_run_id = tracer.log_evaluation_run(
                    test_case_id=invoice_id,
                    results={
                        "pipeline_result": pipeline_result,
                        "ragas_scores": result.ragas_scores,
                        "custom_metrics": result.custom_metrics,
                        "ground_truth_summary": {
                            "expected_status": ground_truth.get("expected_status"),
                            "expected_discrepancies": ground_truth.get("expected_discrepancies"),
                            "test_scenario": ground_truth.get("invoice_id", "").split("_")[0] if "_" in ground_truth.get("invoice_id", "") else "unknown"
                        }
                    },
                    execution_time=execution_time,
                    success=True
                )
                
                if langsmith_run_id:
                    print(f"  📊 LangSmith run: {tracer.get_run_url(langsmith_run_id)}")
            
            return result
            
        except Exception as e:
            execution_time = time.time() - start_time
            error_message = f"Pipeline execution failed: {str(e)}"
            print(f"Error evaluating {invoice_id}: {error_message}")
            print(f"Traceback: {traceback.format_exc()}")
            
            # Log failure to LangSmith
            if self.enable_tracing:
                langsmith_run_id = tracer.log_evaluation_run(
                    test_case_id=invoice_id,
                    results={"error_details": traceback.format_exc()},
                    execution_time=execution_time,
                    success=False,
                    error=error_message
                )
            
            return EvaluationResult(
                test_case_id=invoice_id,
                execution_time=execution_time,
                success=False,
                error_message=error_message,
                pipeline_result=None,
                ragas_scores=None,
                custom_metrics=None,
                timestamp=datetime.now().isoformat(),
                ground_truth=ground_truth
            )
    
    def run_batch_evaluation(self, 
                           test_data_dir: str,
                           max_cases: Optional[int] = None) -> BatchEvaluationReport:
        """Run batch evaluation on test dataset."""
        print("Starting batch evaluation...")
        
        # Create LangSmith evaluation session
        session_id = None
        if self.enable_tracing:
            session_name = f"batch_eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            session_metadata = {
                "test_data_dir": test_data_dir,
                "max_cases": max_cases,
                "ragas_enabled": self.enable_ragas,
                "custom_metrics_enabled": self.enable_custom_metrics,
                "financial_tolerance": self.financial_tolerance
            }
            session_id = tracer.create_evaluation_session(session_name, session_metadata)
            
            if session_id:
                print(f"🔗 LangSmith session: {tracer.get_run_url(session_id)}")
        
        # Load test data
        test_files, ground_truths = self.load_test_data(test_data_dir)
        
        # Limit cases if requested
        if max_cases is not None:
            test_files = test_files[:max_cases]
            ground_truths = ground_truths[:max_cases]
        
        print(f"Evaluating {len(test_files)} test cases...")
        
        # Run evaluations
        results = []
        successful_cases = 0
        total_execution_time = 0
        
        for i, (file_path, ground_truth) in enumerate(zip(test_files, ground_truths)):
            invoice_id = ground_truth["invoice_id"]
            print(f"Evaluating case {i+1}/{len(test_files)}: {invoice_id}")
            
            result = self.run_single_evaluation(invoice_id, file_path, ground_truth)
            results.append(result)
            
            if result.success:
                successful_cases += 1
                total_execution_time += result.execution_time
            
            print(f"  - Success: {result.success}, Time: {result.execution_time:.2f}s")
        
        # Calculate summary statistics
        average_execution_time = total_execution_time / successful_cases if successful_cases > 0 else 0
        
        # Aggregate Ragas results
        ragas_summary = None
        if self.enable_ragas:
            successful_ragas = [r.ragas_scores for r in results 
                              if r.success and r.ragas_scores and "error" not in r.ragas_scores]
            if successful_ragas:
                ragas_summary = self._aggregate_ragas_results(successful_ragas)
        
        # Aggregate custom metrics
        custom_metrics_summary = {}
        if self.enable_custom_metrics:
            successful_custom = [r.custom_metrics for r in results 
                               if r.success and r.custom_metrics and "error" not in r.custom_metrics]
            if successful_custom:
                custom_metrics_summary = self._aggregate_custom_metrics(successful_custom)
        
        # Create report
        evaluation_id = f"batch_eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        report = BatchEvaluationReport(
            evaluation_id=evaluation_id,
            timestamp=datetime.now().isoformat(),
            total_cases=len(results),
            successful_cases=successful_cases,
            failed_cases=len(results) - successful_cases,
            average_execution_time=average_execution_time,
            ragas_summary=ragas_summary,
            custom_metrics_summary=custom_metrics_summary,
            detailed_results=results,
            evaluation_config={
                "enable_ragas": self.enable_ragas,
                "enable_custom_metrics": self.enable_custom_metrics,
                "enable_tracing": self.enable_tracing,
                "financial_tolerance": self.financial_tolerance,
                "test_data_dir": test_data_dir,
                "max_cases": max_cases
            }
        )
        
        # Log batch summary to LangSmith
        if self.enable_tracing and session_id:
            batch_summary = {
                "total_cases": report.total_cases,
                "successful_cases": report.successful_cases,
                "failed_cases": report.failed_cases,
                "success_rate": report.successful_cases / report.total_cases if report.total_cases > 0 else 0,
                "average_execution_time": report.average_execution_time,
                "ragas_summary": report.ragas_summary,
                "custom_metrics_summary": report.custom_metrics_summary
            }
            
            tracer.log_evaluation_run(
                test_case_id=f"batch_summary_{report.evaluation_id}",
                results=batch_summary,
                execution_time=sum(r.execution_time for r in results if r.success),
                success=report.successful_cases > 0
            )

        print(f"\nBatch evaluation completed!")
        print(f"  - Total cases: {report.total_cases}")
        print(f"  - Successful: {report.successful_cases}")
        print(f"  - Failed: {report.failed_cases}")
        print(f"  - Average execution time: {report.average_execution_time:.2f}s")
        
        if self.enable_tracing and tracer.get_project_url():
            print(f"🔗 View results in LangSmith: {tracer.get_project_url()}")
        
        return report
    
    def _aggregate_ragas_results(self, ragas_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Aggregate Ragas results across multiple evaluations."""
        if not ragas_results:
            return {}
        
        # Extract summary scores from each result
        summaries = [r.get("summary", {}) for r in ragas_results]
        
        if not summaries:
            return {}
        
        # Calculate aggregate statistics
        avg_scores = summaries[0].get("average_scores", {})
        aggregate = {}
        
        for metric in avg_scores.keys():
            scores = [s.get("average_scores", {}).get(metric, 0) for s in summaries]
            aggregate[metric] = {
                "mean": sum(scores) / len(scores),
                "min": min(scores),
                "max": max(scores)
            }
        
        return {
            "total_evaluations": len(ragas_results),
            "aggregated_scores": aggregate
        }
    
    def _aggregate_custom_metrics(self, custom_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Aggregate custom metrics results across multiple evaluations."""
        if not custom_results:
            return {}
        
        summaries = [r.get("summary", {}) for r in custom_results]
        
        if not summaries:
            return {}
        
        # Calculate aggregate statistics
        avg_scores = summaries[0].get("average_scores", {})
        aggregate = {}
        
        for metric in avg_scores.keys():
            scores = [s.get("average_scores", {}).get(metric, 0) for s in summaries]
            aggregate[metric] = {
                "mean": sum(scores) / len(scores),
                "min": min(scores),
                "max": max(scores)
            }
        
        # Special aggregation for tolerance met
        tolerance_rates = [s.get("financial_tolerance_met", 0) for s in summaries]
        aggregate["financial_tolerance_met"] = {
            "mean": sum(tolerance_rates) / len(tolerance_rates),
            "min": min(tolerance_rates),
            "max": max(tolerance_rates)
        }
        
        return {
            "total_evaluations": len(custom_results),
            "aggregated_scores": aggregate
        }
    
    def save_report(self, report: BatchEvaluationReport, output_dir: str):
        """Save evaluation report to file."""
        os.makedirs(output_dir, exist_ok=True)
        
        report_path = os.path.join(output_dir, f"{report.evaluation_id}_report.json")
        
        # Convert dataclasses to dict for JSON serialization
        report_dict = asdict(report)
        
        with open(report_path, 'w') as f:
            json.dump(report_dict, f, indent=2)
        
        print(f"Evaluation report saved to: {report_path}")
        
        # Also save a summary CSV for quick analysis
        self._save_summary_csv(report, output_dir)
    
    def _save_summary_csv(self, report: BatchEvaluationReport, output_dir: str):
        """Save summary results as CSV for analysis."""
        import pandas as pd
        
        summary_data = []
        
        for result in report.detailed_results:
            row = {
                "test_case_id": result.test_case_id,
                "success": result.success,
                "execution_time": result.execution_time,
                "error": result.error_message or "None"
            }
            
            # Add custom metrics if available
            if result.custom_metrics and "summary" in result.custom_metrics:
                avg_scores = result.custom_metrics["summary"].get("average_scores", {})
                for metric, score in avg_scores.items():
                    row[f"custom_{metric}"] = score
            
            # Add Ragas metrics if available
            if result.ragas_scores and "summary" in result.ragas_scores:
                avg_scores = result.ragas_scores["summary"].get("average_scores", {})
                for metric, score in avg_scores.items():
                    row[f"ragas_{metric}"] = score
            
            summary_data.append(row)
        
        df = pd.DataFrame(summary_data)
        csv_path = os.path.join(output_dir, f"{report.evaluation_id}_summary.csv")
        df.to_csv(csv_path, index=False)
        
        print(f"Summary CSV saved to: {csv_path}")


def main():
    """Main function to run batch evaluation."""
    # Configuration
    test_data_dir = "evaluation/data/test_cases"
    output_dir = "evaluation/reports"
    
    # Initialize evaluator
    evaluator = BatchEvaluator(
        enable_ragas=True,
        enable_custom_metrics=True,
        enable_tracing=True,
        financial_tolerance=0.01
    )
    
    # Run evaluation
    report = evaluator.run_batch_evaluation(
        test_data_dir=test_data_dir,
        max_cases=5  # Limit for demo
    )
    
    # Save report
    evaluator.save_report(report, output_dir)


if __name__ == "__main__":
    main()