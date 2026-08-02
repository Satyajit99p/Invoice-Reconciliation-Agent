"""
Ragas evaluation metrics for invoice reconciliation pipeline.
"""

import os
import sys
import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from evaluation.config import config as eval_config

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
except ImportError as e:
    RAGAS_AVAILABLE = False
    print("Warning: Ragas not available. Install with: pip install ragas",e)

# Try to build an Ollama-backed LLM/embeddings wrapper for RAGAS
_ragas_llm = None
_ragas_embeddings = None

def _setup_ragas_ollama():
    """Configure RAGAS to use local Ollama instead of OpenAI."""
    global _ragas_llm, _ragas_embeddings
    if not RAGAS_AVAILABLE:
        return
    try:
        from langchain_ollama import ChatOllama, OllamaEmbeddings

        ollama_llm = ChatOllama(
            model=eval_config.LLM_MODEL,
            base_url=eval_config.LLM_BASE_URL,
            temperature=0.0,
            # Instruct the model to return only raw JSON with no surrounding text,
            # which is required by RAGAS's strict output parsers.
            system="You are a JSON-only assistant. Always respond with valid JSON and nothing else. No explanations, no markdown, no code blocks.",
        )
        ollama_emb = OllamaEmbeddings(
            model=eval_config.LLM_MODEL,
            base_url=eval_config.LLM_BASE_URL,
        )

        # ragas 0.4.x wraps langchain objects
        try:
            from ragas.llms import LangchainLLMWrapper
            from ragas.embeddings import LangchainEmbeddingsWrapper
            _ragas_llm = LangchainLLMWrapper(ollama_llm)
            _ragas_embeddings = LangchainEmbeddingsWrapper(ollama_emb)
        except ImportError:
            # Older ragas that accepts langchain objects directly
            _ragas_llm = ollama_llm
            _ragas_embeddings = ollama_emb

        print(f"RAGAS configured with Ollama model: {eval_config.LLM_MODEL}")
    except Exception as e:
        print(f"Warning: Could not configure Ollama for RAGAS ({e}). Falling back to default LLM.")

_setup_ragas_ollama()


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
            
            # Convert JSON analysis to natural language so RAGAS can extract statements
            answer = self._analysis_to_text(result.get("analysis", ""))
            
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
    
    def _analysis_to_text(self, analysis: Any) -> str:
        """Convert JSON analysis output to a natural language string for RAGAS."""
        if not analysis:
            return "No analysis was generated."
        try:
            data = json.loads(analysis) if isinstance(analysis, str) else analysis
            parts = []
            issues = data.get("issue_classification") or []
            if issues:
                parts.append("Issue classification: " + "; ".join(str(i) for i in issues))
            causes = data.get("root_cause") or []
            if causes:
                parts.append("Root cause: " + "; ".join(str(c) for c in causes))
            fixes = data.get("recommended_fixes") or []
            if fixes:
                parts.append("Recommended fixes: " + "; ".join(str(f) for f in fixes))
            status = data.get("status") or data.get("reconciliation_status")
            if status:
                parts.append(f"Reconciliation status: {status}")
            return ". ".join(parts) if parts else str(analysis)
        except (json.JSONDecodeError, TypeError, AttributeError):
            return str(analysis)

    def evaluate_batch(self, evaluation_inputs: List[EvaluationInput]) -> List[RagasResults]:
        """Evaluate a batch of inputs using Ragas metrics."""
        if not evaluation_inputs:
            return []

        # Build dataset — only include context_recall when ground_truth is available
        has_ground_truth = all(inp.ground_truth for inp in evaluation_inputs)

        data = {
            "question": [inp.question for inp in evaluation_inputs],
            "answer": [inp.answer for inp in evaluation_inputs],
            "contexts": [inp.contexts for inp in evaluation_inputs],
        }

        active_metrics = [faithfulness, answer_relevancy, context_precision]
        if has_ground_truth:
            data["ground_truth"] = [inp.ground_truth for inp in evaluation_inputs]
            active_metrics.append(context_recall)

        dataset = Dataset.from_dict(data)

        try:
            # Run Ragas evaluation with Ollama LLM if available
            eval_kwargs: Dict[str, Any] = {"dataset": dataset, "metrics": active_metrics}
            if _ragas_llm is not None:
                eval_kwargs["llm"] = _ragas_llm
            if _ragas_embeddings is not None:
                eval_kwargs["embeddings"] = _ragas_embeddings

            results = evaluate(**eval_kwargs)

            # ragas 0.4.x returns EvaluationResult; per-sample scores live in to_pandas()
            df = results.to_pandas()

            def _safe(col: str, idx: int) -> float:
                if col not in df.columns:
                    return 0.0
                val = df[col].iloc[idx]
                return float(val) if not pd.isna(val) else 0.0

            ragas_results = []
            for i in range(len(evaluation_inputs)):
                f = _safe("faithfulness", i)
                r = _safe("answer_relevancy", i)
                p = _safe("context_precision", i)
                rc = _safe("context_recall", i)
                overall_score = (f + r + p + rc) / 4
                ragas_results.append(RagasResults(
                    faithfulness_score=f,
                    answer_relevancy_score=r,
                    context_precision_score=p,
                    context_recall_score=rc,
                    overall_score=overall_score
                ))

            return ragas_results

        except Exception as e:
            print(f"Error during Ragas evaluation: {e}")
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