"""
Report generation and analysis dashboard for evaluation results.
"""

import os
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from dataclasses import dataclass


@dataclass
class ReportConfig:
    """Configuration for report generation."""
    include_plots: bool = True
    include_detailed_analysis: bool = True
    output_format: str = "html"  # html, pdf, markdown
    plot_style: str = "default"  # matplotlib style


class EvaluationReportGenerator:
    """Generator for comprehensive evaluation reports."""
    
    def __init__(self, config: ReportConfig = None):
        """Initialize report generator."""
        self.config = config or ReportConfig()
        
        # Set plot style
        if self.config.include_plots:
            try:
                plt.style.use(self.config.plot_style)
                sns.set_palette("husl")
            except:
                pass  # Use default style if specified style not available
    
    def load_evaluation_report(self, report_path: str) -> Dict[str, Any]:
        """Load evaluation report from JSON file."""
        with open(report_path, 'r') as f:
            return json.load(f)
    
    def generate_html_report(self, report_data: Dict[str, Any], output_path: str):
        """Generate comprehensive HTML report."""
        html_content = self._create_html_template()
        
        # Add summary section
        html_content += self._generate_summary_html(report_data)
        
        # Add metrics analysis
        html_content += self._generate_metrics_analysis_html(report_data)
        
        # Add detailed results
        if self.config.include_detailed_analysis:
            html_content += self._generate_detailed_results_html(report_data)
        
        # Add performance plots
        if self.config.include_plots:
            html_content += self._generate_plots_html(report_data, output_path)
        
        # Add LangSmith integration section
        html_content += self._generate_langsmith_integration_html(report_data)
        
        # Add recommendations
        html_content += self._generate_recommendations_html(report_data)
        
        # Close HTML template
        html_content += """
        </div>
    </body>
</html>
"""
        
        # Save HTML report
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"HTML report generated: {output_path}")
    
    def _create_html_template(self) -> str:
        """Create HTML template with styling."""
        return """
<!DOCTYPE html>
<html>
<head>
    <title>Invoice Reconciliation Evaluation Report</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 0 20px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2c3e50;
            text-align: center;
            margin-bottom: 30px;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }
        h2 {
            color: #34495e;
            margin-top: 30px;
            margin-bottom: 15px;
            border-left: 4px solid #3498db;
            padding-left: 15px;
        }
        h3 {
            color: #2c3e50;
            margin-top: 20px;
        }
        .metric-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            margin: 10px;
            border-radius: 8px;
            display: inline-block;
            min-width: 200px;
            text-align: center;
        }
        .metric-value {
            font-size: 2em;
            font-weight: bold;
        }
        .metric-label {
            font-size: 0.9em;
            margin-top: 5px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }
        th, td {
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }
        th {
            background-color: #3498db;
            color: white;
        }
        tr:nth-child(even) {
            background-color: #f2f2f2;
        }
        .success {
            color: #27ae60;
            font-weight: bold;
        }
        .failure {
            color: #e74c3c;
            font-weight: bold;
        }
        .plot-container {
            text-align: center;
            margin: 20px 0;
        }
        .plot-container img {
            max-width: 100%;
            height: auto;
            border: 1px solid #ddd;
            border-radius: 5px;
        }
        .recommendation {
            background-color: #ecf0f1;
            padding: 15px;
            margin: 10px 0;
            border-left: 4px solid #f39c12;
            border-radius: 5px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Invoice Reconciliation Pipeline Evaluation Report</h1>
"""
    
    def _generate_summary_html(self, report_data: Dict[str, Any]) -> str:
        """Generate summary section of HTML report."""
        html = "<h2>Executive Summary</h2>\n"
        
        # Basic statistics
        total_cases = report_data.get("total_cases", 0)
        successful_cases = report_data.get("successful_cases", 0)
        success_rate = (successful_cases / total_cases * 100) if total_cases > 0 else 0
        avg_time = report_data.get("average_execution_time", 0)
        
        html += f"""
        <div class="metric-card">
            <div class="metric-value">{total_cases}</div>
            <div class="metric-label">Total Test Cases</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{success_rate:.1f}%</div>
            <div class="metric-label">Success Rate</div>
        </div>
        <div class="metric-card">
            <div class="metric-value">{avg_time:.2f}s</div>
            <div class="metric-label">Avg Execution Time</div>
        </div>
        """
        
        # Custom metrics summary
        custom_summary = report_data.get("custom_metrics_summary", {})
        if custom_summary and "aggregated_scores" in custom_summary:
            scores = custom_summary["aggregated_scores"]
            
            if "overall_pipeline" in scores:
                overall_score = scores["overall_pipeline"]["mean"] * 100
                html += f"""
        <div class="metric-card">
            <div class="metric-value">{overall_score:.1f}%</div>
            <div class="metric-label">Overall Pipeline Score</div>
        </div>
        """
            
            if "financial_accuracy" in scores:
                financial_score = scores["financial_accuracy"]["mean"] * 100
                html += f"""
        <div class="metric-card">
            <div class="metric-value">{financial_score:.1f}%</div>
            <div class="metric-label">Financial Accuracy</div>
        </div>
        """
        
        html += "<div style='clear: both;'></div>\n"
        
        return html
    
    def _generate_metrics_analysis_html(self, report_data: Dict[str, Any]) -> str:
        """Generate metrics analysis section."""
        html = "<h2>Detailed Metrics Analysis</h2>\n"
        
        # Custom Metrics Analysis
        html += "<h3>Custom Metrics Performance</h3>\n"
        custom_summary = report_data.get("custom_metrics_summary", {})
        
        if custom_summary and "aggregated_scores" in custom_summary:
            scores = custom_summary["aggregated_scores"]
            
            html += "<table>\n"
            html += "<tr><th>Metric</th><th>Mean Score</th><th>Min Score</th><th>Max Score</th><th>Performance</th></tr>\n"
            
            for metric, values in scores.items():
                if isinstance(values, dict) and "mean" in values:
                    mean_score = values["mean"]
                    min_score = values["min"]
                    max_score = values["max"]
                    
                    # Determine performance level
                    if mean_score >= 0.8:
                        performance = '<span class="success">Excellent</span>'
                    elif mean_score >= 0.6:
                        performance = '<span style="color: #f39c12;">Good</span>'
                    else:
                        performance = '<span class="failure">Needs Improvement</span>'
                    
                    html += f"""
                    <tr>
                        <td>{metric.replace('_', ' ').title()}</td>
                        <td>{mean_score:.3f}</td>
                        <td>{min_score:.3f}</td>
                        <td>{max_score:.3f}</td>
                        <td>{performance}</td>
                    </tr>
                    """
            
            html += "</table>\n"
        
        # Ragas Metrics Analysis
        ragas_summary = report_data.get("ragas_summary")
        if ragas_summary and "aggregated_scores" in ragas_summary:
            html += "<h3>Ragas Metrics Performance</h3>\n"
            scores = ragas_summary["aggregated_scores"]

            html += "<table>\n"
            html += "<tr><th>Ragas Metric</th><th>Mean Score</th><th>Min Score</th><th>Max Score</th></tr>\n"

            for metric, values in scores.items():
                if isinstance(values, dict) and "mean" in values:
                    html += f"""
                    <tr>
                        <td>{metric.replace('_', ' ').title()}</td>
                        <td>{values['mean']:.3f}</td>
                        <td>{values['min']:.3f}</td>
                        <td>{values['max']:.3f}</td>
                    </tr>
                    """

            html += "</table>\n"

        # LLM Judge Analysis
        judge_summary = report_data.get("llm_judge_summary")
        if judge_summary and "criteria" in judge_summary:
            html += "<h3>LLM-as-a-Judge Scores (1–5 scale, normalized to 0–1)</h3>\n"
            overall = judge_summary.get("overall", {})
            html += f"""
            <p>
                <strong>Overall Judge Score:</strong>
                {overall.get('mean', 0):.3f}
                (min: {overall.get('min', 0):.3f}, max: {overall.get('max', 0):.3f})
            </p>
            """

            html += "<table>\n"
            html += "<tr><th>Criterion</th><th>Mean Score (0–1)</th><th>Min</th><th>Max</th><th>Rating</th></tr>\n"

            for criterion, values in judge_summary["criteria"].items():
                if isinstance(values, dict) and "mean" in values:
                    mean_val = values["mean"]
                    if mean_val >= 0.8:
                        rating = '<span class="success">Excellent</span>'
                    elif mean_val >= 0.6:
                        rating = '<span style="color: #f39c12;">Good</span>'
                    else:
                        rating = '<span class="failure">Needs Improvement</span>'

                    html += f"""
                    <tr>
                        <td>{criterion.replace('_', ' ').title()}</td>
                        <td>{mean_val:.3f}</td>
                        <td>{values['min']:.3f}</td>
                        <td>{values['max']:.3f}</td>
                        <td>{rating}</td>
                    </tr>
                    """

            html += "</table>\n"

        return html
    
    def _generate_detailed_results_html(self, report_data: Dict[str, Any]) -> str:
        """Generate detailed results section."""
        html = "<h2>Detailed Test Case Results</h2>\n"
        
        detailed_results = report_data.get("detailed_results", [])
        
        if detailed_results:
            html += "<table>\n"
            html += "<tr><th>Test Case ID</th><th>Status</th><th>Execution Time</th><th>Custom Score</th><th>Error</th></tr>\n"
            
            for result in detailed_results:
                test_id = result.get("test_case_id", "Unknown")
                success = result.get("success", False)
                exec_time = result.get("execution_time", 0)
                error_msg = result.get("error_message", "None")
                
                # Extract custom score if available
                custom_score = "N/A"
                if result.get("custom_metrics") and "summary" in result["custom_metrics"]:
                    avg_scores = result["custom_metrics"]["summary"].get("average_scores", {})
                    if "overall_pipeline" in avg_scores:
                        custom_score = f"{avg_scores['overall_pipeline']:.3f}"
                
                status_display = '<span class="success">Success</span>' if success else '<span class="failure">Failed</span>'
                
                html += f"""
                <tr>
                    <td>{test_id}</td>
                    <td>{status_display}</td>
                    <td>{exec_time:.2f}s</td>
                    <td>{custom_score}</td>
                    <td>{error_msg[:50]}{'...' if len(error_msg) > 50 else ''}</td>
                </tr>
                """
            
            html += "</table>\n"
        
        return html
    
    def _generate_plots_html(self, report_data: Dict[str, Any], output_path: str) -> str:
        """Generate performance plots and embed in HTML."""
        html = "<h2>Performance Visualizations</h2>\n"
        
        plots_dir = os.path.dirname(output_path)
        plots_subdir = os.path.join(plots_dir, "plots")
        os.makedirs(plots_subdir, exist_ok=True)
        
        try:
            # Generate performance distribution plot
            self._create_performance_distribution_plot(report_data, plots_subdir)
            html += """
            <div class="plot-container">
                <h3>Performance Distribution</h3>
                <img src="plots/performance_distribution.png" alt="Performance Distribution">
            </div>
            """
            
            # Generate metrics comparison plot
            self._create_metrics_comparison_plot(report_data, plots_subdir)
            html += """
            <div class="plot-container">
                <h3>Metrics Comparison</h3>
                <img src="plots/metrics_comparison.png" alt="Metrics Comparison">
            </div>
            """
            
            # Generate execution time analysis
            self._create_execution_time_plot(report_data, plots_subdir)
            html += """
            <div class="plot-container">
                <h3>Execution Time Analysis</h3>
                <img src="plots/execution_times.png" alt="Execution Time Analysis">
            </div>
            """

            # Generate LLM Judge plot if data exists
            if report_data.get("llm_judge_summary"):
                self._create_llm_judge_plot(report_data, plots_subdir)
                html += """
                <div class="plot-container">
                    <h3>LLM-as-a-Judge Scores by Criterion</h3>
                    <img src="plots/llm_judge_scores.png" alt="LLM Judge Scores">
                </div>
                """

        except Exception as e:
            html += f"<p>Error generating plots: {str(e)}</p>\n"

        return html
    
    def _create_performance_distribution_plot(self, report_data: Dict[str, Any], plots_dir: str):
        """Create performance distribution plot."""
        detailed_results = report_data.get("detailed_results", [])
        
        # Extract overall pipeline scores
        scores = []
        for result in detailed_results:
            if result.get("success") and result.get("custom_metrics"):
                custom_metrics = result["custom_metrics"]
                if "summary" in custom_metrics:
                    avg_scores = custom_metrics["summary"].get("average_scores", {})
                    if "overall_pipeline" in avg_scores:
                        scores.append(avg_scores["overall_pipeline"])
        
        if scores:
            plt.figure(figsize=(10, 6))
            plt.hist(scores, bins=20, alpha=0.7, color='skyblue', edgecolor='black')
            plt.title('Overall Pipeline Score Distribution')
            plt.xlabel('Pipeline Score')
            plt.ylabel('Frequency')
            plt.grid(True, alpha=0.3)
            
            # Add vertical line for mean
            mean_score = sum(scores) / len(scores)
            plt.axvline(mean_score, color='red', linestyle='--', label=f'Mean: {mean_score:.3f}')
            plt.legend()
            
            plt.tight_layout()
            plt.savefig(os.path.join(plots_dir, 'performance_distribution.png'), dpi=300, bbox_inches='tight')
            plt.close()
    
    def _create_metrics_comparison_plot(self, report_data: Dict[str, Any], plots_dir: str):
        """Create metrics comparison radar chart."""
        custom_summary = report_data.get("custom_metrics_summary", {})
        
        if custom_summary and "aggregated_scores" in custom_summary:
            scores = custom_summary["aggregated_scores"]
            
            metrics = []
            values = []
            
            for metric, data in scores.items():
                if isinstance(data, dict) and "mean" in data:
                    metrics.append(metric.replace('_', ' ').title())
                    values.append(data["mean"])
            
            if metrics and values:
                plt.figure(figsize=(10, 8))
                bars = plt.bar(metrics, values, color='lightcoral', alpha=0.7)
                plt.title('Average Performance Across Metrics')
                plt.ylabel('Score')
                plt.xticks(rotation=45, ha='right')
                plt.grid(True, alpha=0.3)
                
                # Add value labels on bars
                for bar, value in zip(bars, values):
                    plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01, 
                            f'{value:.3f}', ha='center', va='bottom')
                
                plt.tight_layout()
                plt.savefig(os.path.join(plots_dir, 'metrics_comparison.png'), dpi=300, bbox_inches='tight')
                plt.close()
    
    def _create_execution_time_plot(self, report_data: Dict[str, Any], plots_dir: str):
        """Create execution time analysis plot."""
        detailed_results = report_data.get("detailed_results", [])
        
        # Extract execution times and test case IDs
        test_cases = []
        exec_times = []
        success_status = []
        
        for result in detailed_results:
            test_cases.append(result.get("test_case_id", "Unknown"))
            exec_times.append(result.get("execution_time", 0))
            success_status.append(result.get("success", False))
        
        if exec_times:
            plt.figure(figsize=(12, 6))
            
            # Color code by success/failure
            colors = ['green' if success else 'red' for success in success_status]
            
            plt.bar(range(len(test_cases)), exec_times, color=colors, alpha=0.7)
            plt.title('Execution Time by Test Case')
            plt.xlabel('Test Case')
            plt.ylabel('Execution Time (seconds)')
            plt.xticks(range(len(test_cases)), test_cases, rotation=45, ha='right')
            plt.grid(True, alpha=0.3)
            
            # Add legend
            from matplotlib.patches import Patch
            legend_elements = [Patch(facecolor='green', alpha=0.7, label='Success'),
                             Patch(facecolor='red', alpha=0.7, label='Failed')]
            plt.legend(handles=legend_elements)
            
            plt.tight_layout()
            plt.savefig(os.path.join(plots_dir, 'execution_times.png'), dpi=300, bbox_inches='tight')
            plt.close()
    
    def _create_llm_judge_plot(self, report_data: Dict[str, Any], plots_dir: str):
        """Create a grouped bar chart for LLM Judge criterion scores."""
        judge_summary = report_data.get("llm_judge_summary", {})
        criteria = judge_summary.get("criteria", {})
        detailed_results = report_data.get("detailed_results", [])

        if not criteria:
            return

        criterion_names = list(criteria.keys())
        mean_scores = [criteria[c]["mean"] for c in criterion_names]
        min_scores = [criteria[c]["min"] for c in criterion_names]
        max_scores = [criteria[c]["max"] for c in criterion_names]

        x = range(len(criterion_names))
        labels = [c.replace("_", " ").title() for c in criterion_names]

        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # Left: summary bar chart with error bars
        ax1 = axes[0]
        errors_low = [m - mn for m, mn in zip(mean_scores, min_scores)]
        errors_high = [mx - m for m, mx in zip(mean_scores, max_scores)]
        bars = ax1.bar(x, mean_scores, color="#5b9bd5", alpha=0.85,
                       yerr=[errors_low, errors_high], capsize=5, error_kw={"ecolor": "#333"})
        ax1.set_xticks(list(x))
        ax1.set_xticklabels(labels, rotation=20, ha="right")
        ax1.set_ylim(0, 1.05)
        ax1.set_ylabel("Score (0–1)")
        ax1.set_title("LLM Judge — Average Scores by Criterion")
        ax1.axhline(0.6, color="orange", linestyle="--", linewidth=1, label="Good threshold (0.6)")
        ax1.axhline(0.8, color="green", linestyle="--", linewidth=1, label="Excellent threshold (0.8)")
        ax1.legend(fontsize=8)
        ax1.grid(axis="y", alpha=0.3)
        for bar, val in zip(bars, mean_scores):
            ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.02,
                     f"{val:.2f}", ha="center", va="bottom", fontsize=9)

        # Right: per-test-case heatmap
        ax2 = axes[1]
        case_ids = []
        heatmap_data = []
        for r in detailed_results:
            jscores = r.get("llm_judge_scores")
            if jscores and "error" not in jscores and jscores.get("criteria"):
                case_ids.append(r.get("test_case_id", "?")[-12:])
                row = [jscores["criteria"].get(c, {}).get("score_normalized", 0) for c in criterion_names]
                heatmap_data.append(row)

        if heatmap_data:
            import numpy as np
            mat = np.array(heatmap_data)
            im = ax2.imshow(mat, aspect="auto", cmap="RdYlGn", vmin=0, vmax=1)
            ax2.set_xticks(range(len(criterion_names)))
            ax2.set_xticklabels(labels, rotation=25, ha="right", fontsize=8)
            ax2.set_yticks(range(len(case_ids)))
            ax2.set_yticklabels(case_ids, fontsize=7)
            ax2.set_title("LLM Judge — Per-Case Heatmap")
            plt.colorbar(im, ax=ax2, label="Score (0–1)")
            for i in range(len(case_ids)):
                for j in range(len(criterion_names)):
                    ax2.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center",
                             fontsize=7, color="black")
        else:
            ax2.text(0.5, 0.5, "No per-case judge data", ha="center", va="center",
                     transform=ax2.transAxes)
            ax2.set_title("LLM Judge — Per-Case Heatmap")

        plt.tight_layout()
        plt.savefig(os.path.join(plots_dir, "llm_judge_scores.png"), dpi=150, bbox_inches="tight")
        plt.close()

    def _generate_recommendations_html(self, report_data: Dict[str, Any]) -> str:
        """Generate recommendations section."""
        html = "<h2>Recommendations</h2>\n"
        
        recommendations = self._analyze_and_generate_recommendations(report_data)
        
        for recommendation in recommendations:
            html += f"""
            <div class="recommendation">
                <strong>{recommendation['category']}:</strong> {recommendation['text']}
            </div>
            """
        
        return html
    
    def _analyze_and_generate_recommendations(self, report_data: Dict[str, Any]) -> List[Dict[str, str]]:
        """Analyze results and generate actionable recommendations."""
        recommendations = []
        
        # Analyze success rate
        total_cases = report_data.get("total_cases", 0)
        successful_cases = report_data.get("successful_cases", 0)
        success_rate = (successful_cases / total_cases) if total_cases > 0 else 0
        
        if success_rate < 0.9:
            recommendations.append({
                "category": "Reliability",
                "text": f"Success rate is {success_rate*100:.1f}%. Investigate failed test cases and improve error handling."
            })
        
        # Analyze performance
        avg_time = report_data.get("average_execution_time", 0)
        if avg_time > 5.0:
            recommendations.append({
                "category": "Performance",
                "text": f"Average execution time is {avg_time:.2f}s. Consider optimizing database queries and LLM inference."
            })
        
        # Analyze custom metrics
        custom_summary = report_data.get("custom_metrics_summary", {})
        if custom_summary and "aggregated_scores" in custom_summary:
            scores = custom_summary["aggregated_scores"]
            
            # Financial accuracy
            if "financial_accuracy" in scores and scores["financial_accuracy"]["mean"] < 0.95:
                recommendations.append({
                    "category": "Financial Accuracy",
                    "text": "Financial accuracy is below 95%. Review amount calculations and data ingestion processes."
                })
            
            # Discrepancy detection
            if "discrepancy_detection" in scores and scores["discrepancy_detection"]["mean"] < 0.85:
                recommendations.append({
                    "category": "Detection Accuracy",
                    "text": "Discrepancy detection accuracy is below 85%. Improve SQL queries and detection logic."
                })
            
            # Analysis quality
            if "analysis_quality" in scores and scores["analysis_quality"]["mean"] < 0.75:
                recommendations.append({
                    "category": "LLM Analysis",
                    "text": "LLM analysis quality is below 75%. Consider prompt engineering or model fine-tuning."
                })
        
        # Default recommendations if no specific issues found
        if not recommendations:
            recommendations.append({
                "category": "Monitoring",
                "text": "System performance is good. Continue monitoring and consider expanding test coverage."
            })
            recommendations.append({
                "category": "Enhancement",
                "text": "Consider implementing real-time monitoring and automated alerting for production deployment."
            })
        
        return recommendations
    
    def _generate_langsmith_integration_html(self, report_data: Dict[str, Any]) -> str:
        """Generate LangSmith integration section."""
        html = "<h2>LangSmith Integration</h2>\n"
        
        # Import here to avoid circular imports
        try:
            from evaluation.tracing import tracer
            
            if tracer.enabled and tracer.get_project_url():
                project_url = tracer.get_project_url()
                html += f"""
                <div class="recommendation">
                    <strong>LangSmith Dashboard:</strong> 
                    <a href="{project_url}" target="_blank">{project_url}</a>
                    <br>
                    <small>View detailed traces, execution logs, and performance metrics for this evaluation run.</small>
                </div>
                """
            else:
                html += """
                <div class="recommendation">
                    <strong>LangSmith Integration:</strong> Not configured or disabled.
                    <br>
                    <small>To enable LangSmith tracing, set LANGSMITH_API_KEY in your environment and ensure LANGSMITH_TRACING=true.</small>
                </div>
                """
        except ImportError:
            html += """
            <div class="recommendation">
                <strong>LangSmith Integration:</strong> LangSmith not available.
                <br>
                <small>Install langsmith package to enable trace publishing: pip install langsmith</small>
            </div>
            """
        
        return html
    
    def generate_comparative_report(self, report_paths: List[str], output_path: str):
        """Generate comparative analysis report across multiple evaluations."""
        reports = [self.load_evaluation_report(path) for path in report_paths]
        
        html = self._create_html_template()
        html += "<h1>Comparative Evaluation Analysis</h1>\n"
        
        # Generate comparison tables and plots
        html += self._generate_comparative_analysis(reports)
        
        html += """
        </div>
    </body>
</html>
"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)
        
        print(f"Comparative report generated: {output_path}")
    
    def _generate_comparative_analysis(self, reports: List[Dict[str, Any]]) -> str:
        """Generate comparative analysis between multiple reports."""
        html = "<h2>Performance Comparison</h2>\n"
        
        # Create comparison table
        html += "<table>\n"
        html += "<tr><th>Report</th><th>Success Rate</th><th>Avg Time</th><th>Overall Score</th><th>Financial Accuracy</th></tr>\n"
        
        for i, report in enumerate(reports):
            report_id = report.get("evaluation_id", f"Report_{i+1}")
            success_rate = (report.get("successful_cases", 0) / report.get("total_cases", 1)) * 100
            avg_time = report.get("average_execution_time", 0)
            
            # Extract overall score
            overall_score = "N/A"
            financial_accuracy = "N/A"
            
            custom_summary = report.get("custom_metrics_summary", {})
            if custom_summary and "aggregated_scores" in custom_summary:
                scores = custom_summary["aggregated_scores"]
                if "overall_pipeline" in scores:
                    overall_score = f"{scores['overall_pipeline']['mean']*100:.1f}%"
                if "financial_accuracy" in scores:
                    financial_accuracy = f"{scores['financial_accuracy']['mean']*100:.1f}%"
            
            html += f"""
            <tr>
                <td>{report_id}</td>
                <td>{success_rate:.1f}%</td>
                <td>{avg_time:.2f}s</td>
                <td>{overall_score}</td>
                <td>{financial_accuracy}</td>
            </tr>
            """
        
        html += "</table>\n"
        
        return html


def main():
    """Example usage of report generator."""
    # Configuration
    config = ReportConfig(
        include_plots=True,
        include_detailed_analysis=True,
        output_format="html"
    )
    
    generator = EvaluationReportGenerator(config)
    
    # Generate report for the most recent evaluation
    reports_dir = "evaluation/reports"
    if os.path.exists(reports_dir):
        report_files = [f for f in os.listdir(reports_dir) if f.endswith('_report.json')]
        if report_files:
            latest_report = max(report_files)
            report_path = os.path.join(reports_dir, latest_report)
            
            # Load and generate HTML report
            report_data = generator.load_evaluation_report(report_path)
            output_path = os.path.join(reports_dir, latest_report.replace('.json', '.html'))
            
            generator.generate_html_report(report_data, output_path)
        else:
            print("No evaluation reports found. Run batch evaluation first.")
    else:
        print("Reports directory not found. Run batch evaluation first.")


if __name__ == "__main__":
    main()