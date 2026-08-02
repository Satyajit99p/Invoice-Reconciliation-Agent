#!/usr/bin/env python3
"""
Main script to run complete evaluation pipeline with Ragas and LangSmith.
"""

import os
import sys
import argparse
from typing import Optional

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from evaluation.runners.batch_evaluator import BatchEvaluator
from evaluation.reports.report_generator import EvaluationReportGenerator, ReportConfig
from evaluation.config import config


def setup_evaluation():
    """Setup evaluation environment and validate configuration."""
    print("=== Invoice Reconciliation Pipeline Evaluation ===")
    print()
    
    # Validate configuration
    if not config.validate_config():
        print("❌ Configuration validation failed!")
        return False
    
    print("✅ Configuration validated")
    
    # Check if test data exists
    test_data_dir = "evaluation/data/test_cases"
    if not os.path.exists(test_data_dir):
        print(f"❌ Test data directory not found: {test_data_dir}")
        print("   Run: python evaluation/data/generate_test_data.py")
        return False
    
    ground_truth_path = os.path.join(test_data_dir, "ground_truth.json")
    if not os.path.exists(ground_truth_path):
        print(f"❌ Ground truth file not found: {ground_truth_path}")
        return False
    
    print("✅ Test data available")
    return True


def run_evaluation(max_cases: Optional[int] = None,
                  enable_ragas: bool = True,
                  enable_tracing: bool = True,
                  enable_llm_judge: bool = True,
                  financial_tolerance: float = 0.01):
    """Run the complete evaluation pipeline."""

    print(f"\n=== Running Batch Evaluation ===")
    print(f"Max cases: {max_cases or 'All'}")
    print(f"Ragas enabled: {enable_ragas}")
    print(f"LLM Judge enabled: {enable_llm_judge}")
    print(f"Tracing enabled: {enable_tracing}")
    print(f"Financial tolerance: {financial_tolerance}")
    print()

    # Initialize evaluator
    evaluator = BatchEvaluator(
        enable_ragas=enable_ragas,
        enable_custom_metrics=True,
        enable_tracing=enable_tracing,
        enable_llm_judge=enable_llm_judge,
        financial_tolerance=financial_tolerance
    )
    
    # Run batch evaluation
    test_data_dir = "evaluation/data/test_cases"
    output_dir = "evaluation/reports"
    
    try:
        report = evaluator.run_batch_evaluation(
            test_data_dir=test_data_dir,
            max_cases=max_cases
        )
        
        # Save report
        evaluator.save_report(report, output_dir)
        
        print(f"\n✅ Evaluation completed successfully!")
        print(f"   Report ID: {report.evaluation_id}")
        print(f"   Success rate: {(report.successful_cases/report.total_cases)*100:.1f}%")
        print(f"   Average time: {report.average_execution_time:.2f}s")
        
        return report
        
    except Exception as e:
        print(f"❌ Evaluation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def generate_report(report_id: Optional[str] = None):
    """Generate HTML report from evaluation results."""
    
    print(f"\n=== Generating HTML Report ===")
    
    reports_dir = "evaluation/reports"
    
    if report_id:
        report_path = os.path.join(reports_dir, f"{report_id}_report.json")
    else:
        # Find the most recent report
        report_files = [f for f in os.listdir(reports_dir) if f.endswith('_report.json')]
        if not report_files:
            print("❌ No evaluation reports found")
            return None
        
        latest_report = max(report_files)
        report_path = os.path.join(reports_dir, latest_report)
        report_id = latest_report.replace('_report.json', '')
    
    if not os.path.exists(report_path):
        print(f"❌ Report file not found: {report_path}")
        return None
    
    try:
        # Initialize report generator
        config_obj = ReportConfig(
            include_plots=True,
            include_detailed_analysis=True,
            output_format="html"
        )
        
        generator = EvaluationReportGenerator(config_obj)
        
        # Load and generate report
        report_data = generator.load_evaluation_report(report_path)
        output_path = os.path.join(reports_dir, f"{report_id}_report.html")
        
        generator.generate_html_report(report_data, output_path)
        
        print(f"✅ HTML report generated: {output_path}")
        return output_path
        
    except Exception as e:
        print(f"❌ Report generation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """Main function with command line interface."""
    parser = argparse.ArgumentParser(
        description="Run Invoice Reconciliation Pipeline Evaluation"
    )
    
    parser.add_argument(
        "--max-cases", 
        type=int, 
        default=2,
        help="Maximum number of test cases to evaluate (default: all)"
    )
    
    parser.add_argument(
        "--disable-ragas",
        action="store_true",
        help="Disable Ragas evaluation metrics"
    )

    parser.add_argument(
        "--disable-llm-judge",
        action="store_true",
        help="Disable LLM-as-a-Judge evaluation"
    )

    parser.add_argument(
        "--disable-tracing",
        action="store_true",
        help="Disable LangSmith tracing"
    )
    
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.01,
        help="Financial tolerance for accuracy evaluation (default: 0.01)"
    )
    
    parser.add_argument(
        "--report-only",
        type=str,
        default=None,
        help="Only generate HTML report for specified evaluation ID"
    )
    
    parser.add_argument(
        "--skip-report",
        action="store_true",
        help="Skip HTML report generation"
    )
    
    args = parser.parse_args()
    
    # Setup evaluation environment
    if not setup_evaluation():
        sys.exit(1)
    
    # If only generating report
    if args.report_only:
        generate_report(args.report_only)
        return
    
    # Run evaluation
    report = run_evaluation(
        max_cases=args.max_cases,
        enable_ragas=not args.disable_ragas,
        enable_tracing=not args.disable_tracing,
        enable_llm_judge=not args.disable_llm_judge,
        financial_tolerance=args.tolerance
    )
    
    if report is None:
        sys.exit(1)
    
    # Generate HTML report
    if not args.skip_report:
        generate_report(report.evaluation_id)
    
    print(f"\n🎉 Evaluation pipeline completed!")
    
    # Print summary
    if report.custom_metrics_summary and "aggregated_scores" in report.custom_metrics_summary:
        scores = report.custom_metrics_summary["aggregated_scores"]
        print(f"\n=== Performance Summary ===")
        
        if "overall_pipeline" in scores:
            overall_score = scores["overall_pipeline"]["mean"] * 100
            print(f"Overall Pipeline Score: {overall_score:.1f}%")
        
        if "financial_accuracy" in scores:
            financial_score = scores["financial_accuracy"]["mean"] * 100
            print(f"Financial Accuracy: {financial_score:.1f}%")
        
        if "discrepancy_detection" in scores:
            detection_score = scores["discrepancy_detection"]["mean"] * 100
            print(f"Discrepancy Detection: {detection_score:.1f}%")
        
        if "analysis_quality" in scores:
            analysis_score = scores["analysis_quality"]["mean"] * 100
            print(f"Analysis Quality: {analysis_score:.1f}%")

    if report.llm_judge_summary and "overall" in report.llm_judge_summary:
        judge_score = report.llm_judge_summary["overall"]["mean"] * 5
        print(f"LLM Judge Score: {judge_score:.2f}/5")
        for crit, vals in report.llm_judge_summary.get("criteria", {}).items():
            print(f"  {crit.title()}: {vals['mean']*5:.2f}/5")

    print(f"\nView detailed results: evaluation/reports/{report.evaluation_id}_report.html")

sys.argv = [
    'run_evaluation.py',      # Script name (argv[0])
    '--max-cases', '10',       # Maximum number of test cases
    '--tolerance', '0.005',   # Financial tolerance
    '--disable-ragas',      # Uncomment to disable Ragas
    # '--disable-llm-judge',  # Uncomment to disable LLM Judge
    # '--disable-tracing',    # Uncomment to disable tracing
    # '--skip-report',        # Uncomment to skip HTML report generation
    # '--report-only', 'some_evaluation_id'  # Only generate report for specific ID
]

if __name__ == "__main__":
    main()