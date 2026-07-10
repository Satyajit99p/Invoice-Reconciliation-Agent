"""
Ragas evaluation metrics for invoice reconciliation pipeline.
"""

import json
import asyncio
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import pandas as pd

try:
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        answer_relevancy, 
        context_precision,
        context_recall
    )
    from datasets import Dataset
    RAGAS_AVAILABLE = True
except ImportError:
    RAGAS_AVAILABLE = False
    print("Warning: Ragas not available. Install with: pip install ragas")


@dataclass
class EvaluationInput:
    """Input data for Ragas evaluation."""
    question: str
    answer: str
    contexts: List[str]
    ground_truth: Optional[str] = None


@dataclass 
class RagasResults:
    """Results from Ragas evaluation."""
    faithfulness_score: float
    answer_relevancy_score: float
    context_precision_score: float
    context_recall_score: float
    overall_score: float


class RagasEvaluator:
    """Evaluator using Ragas metrics for invoice reconciliation pipeline."""
    
    def __init__(self):
        if not RAGAS_AVAILABLE:
            raise ImportError("Ragas is not available. Please install with: pip install ragas")
        
        self.metrics = [
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall
        ]
    
    def prepare_evaluation_data(self, pipeline_results: List[Dict[str, Any]], 
                              ground_truths: List[Dict[str, Any]]) -> List[EvaluationInput]:
        """Prepare data for Ragas evaluation from pipeline results."""
        evaluation_inputs = []
        
        for result, gt in zip(pipeline_results, ground_truths):
            # Extract the question/query from the discrepancies
            question = self._build_evaluation_question(result)
            
            # Extract the LLM analysis as the answer
            answer = result.get("analysis", "")
            
            # Extract business rules as contexts
            contexts = self._extract_contexts(result)
            
            # Use ground truth expected issues/root causes as ground truth
            ground_truth = self._build_ground_truth_answer(gt)
            
            evaluation_inputs.append(EvaluationInput(
                question=question,
                answer=answer,
                contexts=contexts,
                ground_truth=ground_truth
            ))
        
        return evaluation_inputs
    
    def _build_evaluation_question(self, result: Dict[str, Any]) -> str:
        """Build evaluation question from pipeline result."""
        discrepancies = []
        
        if result.get("missing_tracking"):
            discrepancies.append(f"Missing tracking: {len(result['missing_tracking'])} items")
        
        if result.get("duplicate_tracking"):
            discrepancies.append(f"Duplicate tracking: {len(result['duplicate_tracking'])} items")
        
        if result.get("mismatched_invoicelines"):
            discrepancies.append(f"Mismatched lines: {len(result['mismatched_invoicelines'])} items")
            
        if result.get("failed_invoicelines"):
            discrepancies.append(f"Failed lines: {len(result['failed_invoicelines'])} items")
        
        discrepancy_summary = "; ".join(discrepancies) if discrepancies else "No discrepancies found"
        
        return f"Analyze the following invoice reconciliation discrepancies and provide root cause analysis: {discrepancy_summary}"
    
    def _extract_contexts(self, result: Dict[str, Any]) -> List[str]:
        """Extract business rules as contexts for evaluation."""
        business_rules = result.get("business_rules", "")
        
        if isinstance(business_rules, str):
            # Split by newlines and filter empty lines
            contexts = [rule.strip() for rule in business_rules.split("\n") if rule.strip()]
        elif isinstance(business_rules, list):
            contexts = [str(rule) for rule in business_rules]
        else:
            contexts = []
        
        # If no contexts, provide a default
        if not contexts:
            contexts = ["No specific business rules retrieved for this case"]
        
        return contexts
    
    def _build_ground_truth_answer(self, ground_truth: Dict[str, Any]) -> str:
        """Build ground truth answer from expected results."""
        expected_issues = ground_truth.get("expected_issues", [])
        expected_root_causes = ground_truth.get("expected_root_causes", [])
        
        gt_answer = {
            "issue_classification": expected_issues,
            "root_cause": expected_root_causes,
            "status": ground_truth.get("expected_status", "")
        }
        
        return json.dumps(gt_answer, indent=2)
    
    def evaluate_batch(self, evaluation_inputs: List[EvaluationInput]) -> List[RagasResults]:
        """Evaluate a batch of inputs using Ragas metrics."""
        if not evaluation_inputs:
            return []
        
        # Convert to Dataset format expected by Ragas
        data = {
            "question": [inp.question for inp in evaluation_inputs],
            "answer": [inp.answer for inp in evaluation_inputs],
            "contexts": [inp.contexts for inp in evaluation_inputs],
        }
        
        # Add ground truth if available
        if all(inp.ground_truth for inp in evaluation_inputs):
            data["ground_truth"] = [inp.ground_truth for inp in evaluation_inputs]
        
        dataset = Dataset.from_dict(data)
        
        try:
            # Run Ragas evaluation
            results = evaluate(
                dataset=dataset,
                metrics=self.metrics,
            )
            
            # Convert results to RagasResults objects
            ragas_results = []
            for i in range(len(evaluation_inputs)):
                faithfulness_score = results["faithfulness"][i] if "faithfulness" in results else 0.0
                relevancy_score = results["answer_relevancy"][i] if "answer_relevancy" in results else 0.0
                precision_score = results["context_precision"][i] if "context_precision" in results else 0.0
                recall_score = results["context_recall"][i] if "context_recall" in results else 0.0
                
                overall_score = (faithfulness_score + relevancy_score + precision_score + recall_score) / 4
                
                ragas_results.append(RagasResults(
                    faithfulness_score=faithfulness_score,
                    answer_relevancy_score=relevancy_score,
                    context_precision_score=precision_score,
                    context_recall_score=recall_score,
                    overall_score=overall_score
                ))
            
            return ragas_results
            
        except Exception as e:
            print(f"Error during Ragas evaluation: {e}")
            # Return default results on error
            return [RagasResults(
                faithfulness_score=0.0,
                answer_relevancy_score=0.0,
                context_precision_score=0.0,
                context_recall_score=0.0,
                overall_score=0.0
            ) for _ in evaluation_inputs]
    
    def evaluate_single(self, question: str, answer: str, contexts: List[str], 
                       ground_truth: Optional[str] = None) -> RagasResults:
        """Evaluate a single instance."""
        evaluation_input = EvaluationInput(
            question=question,
            answer=answer,
            contexts=contexts,
            ground_truth=ground_truth
        )
        
        results = self.evaluate_batch([evaluation_input])
        return results[0] if results else RagasResults(0.0, 0.0, 0.0, 0.0, 0.0)
    
    def generate_ragas_report(self, results: List[RagasResults]) -> Dict[str, Any]:
        """Generate comprehensive report from Ragas evaluation results."""
        if not results:
            return {"error": "No evaluation results provided"}
        
        # Calculate aggregate statistics
        faithfulness_scores = [r.faithfulness_score for r in results]
        relevancy_scores = [r.answer_relevancy_score for r in results]
        precision_scores = [r.context_precision_score for r in results]
        recall_scores = [r.context_recall_score for r in results]
        overall_scores = [r.overall_score for r in results]
        
        report = {
            "summary": {
                "total_evaluations": len(results),
                "average_scores": {
                    "faithfulness": sum(faithfulness_scores) / len(faithfulness_scores),
                    "answer_relevancy": sum(relevancy_scores) / len(relevancy_scores),
                    "context_precision": sum(precision_scores) / len(precision_scores),
                    "context_recall": sum(recall_scores) / len(recall_scores),
                    "overall": sum(overall_scores) / len(overall_scores)
                }
            },
            "distribution": {
                "faithfulness": {
                    "min": min(faithfulness_scores),
                    "max": max(faithfulness_scores),
                    "std": pd.Series(faithfulness_scores).std()
                },
                "answer_relevancy": {
                    "min": min(relevancy_scores),
                    "max": max(relevancy_scores),
                    "std": pd.Series(relevancy_scores).std()
                },
                "context_precision": {
                    "min": min(precision_scores),
                    "max": max(precision_scores),
                    "std": pd.Series(precision_scores).std()
                },
                "context_recall": {
                    "min": min(recall_scores),
                    "max": max(recall_scores),
                    "std": pd.Series(recall_scores).std()
                }
            },
            "detailed_results": [
                {
                    "faithfulness": r.faithfulness_score,
                    "answer_relevancy": r.answer_relevancy_score,
                    "context_precision": r.context_precision_score,
                    "context_recall": r.context_recall_score,
                    "overall": r.overall_score
                } for r in results
            ]
        }
        
        return report


# Example usage function
def evaluate_pipeline_with_ragas(pipeline_results: List[Dict], 
                                ground_truths: List[Dict]) -> Dict[str, Any]:
    """Convenience function to evaluate pipeline results with Ragas."""
    if not RAGAS_AVAILABLE:
        return {"error": "Ragas not available"}
    
    evaluator = RagasEvaluator()
    
    # Prepare evaluation data
    evaluation_inputs = evaluator.prepare_evaluation_data(pipeline_results, ground_truths)
    
    # Run evaluation
    results = evaluator.evaluate_batch(evaluation_inputs)
    
    # Generate report
    report = evaluator.generate_ragas_report(results)
    
    return report