"""
LLM-as-Judge evaluation for qualitative assessment of reconciliation responses.

Uses local Ollama models to evaluate faithfulness, relevancy, and overall quality
of generated reconciliation analyses.
"""

import json
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import ollama

from evaluation.config import config

logger = logging.getLogger(__name__)

class JudgmentCriterion(Enum):
    """Evaluation criteria for LLM judge."""
    FAITHFULNESS = "faithfulness"
    RELEVANCY = "relevancy" 
    COMPLETENESS = "completeness"
    CLARITY = "clarity"

@dataclass
class JudgmentResult:
    """Result from LLM judge evaluation."""
    criterion: JudgmentCriterion
    score: int  # 1-5 scale
    reasoning: str
    confidence: Optional[float] = None

@dataclass
class ComprehensiveJudgment:
    """Complete evaluation from LLM judge."""
    overall_score: float  # Average of all criteria
    individual_scores: Dict[str, JudgmentResult]
    summary: str


class LLMJudge:
    """LLM-based judge for evaluating reconciliation response quality."""
    
    def __init__(self, model_name: str = None, ollama_host: str = None):
        self.model_name = model_name or config.EVAL_JUDGE_MODEL
        self.ollama_host = ollama_host or config.OLLAMA_HOST
        self._validate_model()
    
    def _validate_model(self):
        """Verify that the specified model is available in Ollama."""
        try:
            models_resp = ollama.list()
            # Handle both old dict API (ollama <0.3) and new object API (ollama 0.3+)
            if hasattr(models_resp, "models"):
                available_models = [
                    m.model if hasattr(m, "model") else m.get("name", "")
                    for m in models_resp.models
                ]
            else:
                available_models = [m["name"] for m in models_resp.get("models", [])]

            # Normalize: strip tags like ":latest" for comparison
            normalized = {m.split(":")[0]: m for m in available_models}
            judge_base = self.model_name.split(":")[0]

            if self.model_name not in available_models and judge_base not in normalized:
                logger.warning(f"Model {self.model_name} not found in Ollama. Available: {available_models}")
                if available_models:
                    self.model_name = available_models[0]
                    logger.info(f"Using fallback model: {self.model_name}")
                else:
                    raise RuntimeError("No Ollama models available")
            elif self.model_name not in available_models and judge_base in normalized:
                self.model_name = normalized[judge_base]
                logger.info(f"Using judge model: {self.model_name}")
            else:
                logger.info(f"Using judge model: {self.model_name}")

        except Exception as e:
            logger.error(f"Failed to validate Ollama model: {e}")
            raise
    
    def _create_judgment_prompt(
        self, 
        criterion: JudgmentCriterion,
        query: str,
        response: str,
        context: Optional[List[str]] = None,
        sql_results: Optional[Dict[str, Any]] = None
    ) -> str:
        """Create evaluation prompt for specific criterion."""
        
        base_prompt = f"""You are an expert evaluator for invoice reconciliation systems. 
        
                        Your task is to evaluate the following response based on the criterion: {criterion.value.upper()}

                        Query: {query}

                        Response to evaluate: {response}"""
        
        if context:
            base_prompt += f"\n\nRetrieved context:\n" + "\n".join([f"- {chunk}" for chunk in context])
        
        if sql_results:
            base_prompt += f"\n\nSQL Results (Ground Truth):\n{json.dumps(sql_results, indent=2)}"
        
        # Criterion-specific instructions
        if criterion == JudgmentCriterion.FAITHFULNESS:
            instruction = """
FAITHFULNESS: Evaluate how well the response is supported by the provided context and SQL results.

Score 1: Response contains major hallucinations or contradicts the evidence
Score 2: Response has some unsupported claims or minor inaccuracies  
Score 3: Response is mostly supported but has some unsupported details
Score 4: Response is well-supported with minor gaps
Score 5: Response is fully grounded in the provided evidence

Consider:
- Are numerical counts accurate compared to SQL results?
- Are business rules correctly cited from context?
- Does the response make claims not supported by evidence?
"""
        
        elif criterion == JudgmentCriterion.RELEVANCY:
            instruction = """
RELEVANCY: Evaluate how well the response addresses the specific query and reconciliation task.

Score 1: Response is off-topic or doesn't address the query
Score 2: Response partially addresses the query but misses key points
Score 3: Response addresses the query adequately but lacks focus
Score 4: Response is relevant and addresses most aspects of the query  
Score 5: Response directly and comprehensively addresses all aspects of the query

Consider:
- Does the response focus on the specific invoice reconciliation issues?
- Are the identified discrepancies relevant to the query?
- Does the analysis help with the reconciliation task?
"""
        
        elif criterion == JudgmentCriterion.COMPLETENESS:
            instruction = """
COMPLETENESS: Evaluate whether the response covers all important aspects of the reconciliation analysis.

Score 1: Response misses most critical reconciliation aspects
Score 2: Response covers some aspects but has significant gaps
Score 3: Response covers main aspects but misses some details
Score 4: Response is comprehensive with minor omissions
Score 5: Response thoroughly covers all relevant reconciliation aspects

Consider:
- Are all types of discrepancies (missing, duplicate, mismatched, failed) addressed?
- Is root cause analysis provided where appropriate?
- Are recommended fixes or next steps included?
"""
        
        elif criterion == JudgmentCriterion.CLARITY:
            instruction = """
CLARITY: Evaluate how clear, well-structured, and understandable the response is.

Score 1: Response is confusing, poorly structured, or hard to understand
Score 2: Response has structure but lacks clarity in key areas
Score 3: Response is generally clear but could be better organized
Score 4: Response is clear and well-structured with minor issues
Score 5: Response is exceptionally clear, well-organized, and easy to understand

Consider:
- Is the response logically organized?
- Are technical terms explained appropriately?
- Is the analysis easy to follow and actionable?
"""
        
        base_prompt += instruction
        
        base_prompt += """

Provide your evaluation in the following JSON format:
{
    "score": [1-5 integer],
    "reasoning": "Detailed explanation of your scoring decision",
    "key_strengths": ["list", "of", "strengths"],
    "key_weaknesses": ["list", "of", "weaknesses"]
}

Be objective and provide specific examples from the response to support your scoring."""
        
        return base_prompt
    
    def _parse_judgment_response(self, response_text: str) -> Dict[str, Any]:
        """Parse JSON response from judge model."""
        try:
            # Try to extract JSON from response
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            
            if start_idx != -1 and end_idx != 0:
                json_str = response_text[start_idx:end_idx]
                return json.loads(json_str)
            else:
                raise ValueError("No JSON found in response")
                
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse judge response as JSON: {e}")
            # Fallback: try to extract score with regex
            import re
            score_match = re.search(r'score["\s:]+(\d)', response_text)
            if score_match:
                return {
                    "score": int(score_match.group(1)),
                    "reasoning": "Failed to parse full response",
                    "key_strengths": [],
                    "key_weaknesses": ["Unable to parse detailed evaluation"]
                }
            else:
                return {
                    "score": 3,  # Default neutral score
                    "reasoning": "Failed to parse evaluation response",
                    "key_strengths": [],
                    "key_weaknesses": ["Evaluation parsing failed"]
                }
    
    def evaluate_response(
        self,
        query: str,
        response: str,
        context: Optional[List[str]] = None,
        sql_results: Optional[Dict[str, Any]] = None,
        criteria: Optional[List[JudgmentCriterion]] = None
    ) -> ComprehensiveJudgment:
        """
        Evaluate a response across multiple criteria.
        
        Args:
            query: Original user query
            response: Generated response to evaluate
            context: Retrieved context chunks (for faithfulness)
            sql_results: Ground truth SQL results (for faithfulness)
            criteria: List of criteria to evaluate (defaults to all)
            
        Returns:
            ComprehensiveJudgment with scores and reasoning
        """
        if criteria is None:
            criteria = list(JudgmentCriterion)
        
        individual_scores = {}
        total_score = 0
        
        for criterion in criteria:
            try:
                # Create prompt for this criterion
                prompt = self._create_judgment_prompt(
                    criterion, query, response, context, sql_results
                )
                
                # Get judgment from model
                ollama_response = ollama.chat(
                    model=self.model_name,
                    messages=[{"role": "user", "content": prompt}],
                    options={
                        "temperature": 0.1,  # Low temperature for consistent evaluation
                        "top_p": 0.9,
                        "num_predict": 500
                    }
                )
                
                # Parse response — handle both old dict API and new object API
                if hasattr(ollama_response, "message"):
                    response_text = ollama_response.message.content
                else:
                    response_text = ollama_response["message"]["content"]
                judgment_data = self._parse_judgment_response(response_text)
                
                # Create judgment result
                judgment = JudgmentResult(
                    criterion=criterion,
                    score=judgment_data["score"],
                    reasoning=judgment_data["reasoning"]
                )
                
                individual_scores[criterion.value] = judgment
                total_score += judgment.score
                
                logger.debug(f"Evaluated {criterion.value}: {judgment.score}/5")
                
            except Exception as e:
                logger.error(f"Failed to evaluate criterion {criterion.value}: {e}")
                # Default judgment for failed evaluation
                judgment = JudgmentResult(
                    criterion=criterion,
                    score=3,
                    reasoning=f"Evaluation failed: {str(e)}"
                )
                individual_scores[criterion.value] = judgment
                total_score += 3
        
        # Calculate overall score
        overall_score = total_score / len(criteria) if criteria else 0
        
        # Generate summary
        high_scores = [k for k, v in individual_scores.items() if v.score >= 4]
        low_scores = [k for k, v in individual_scores.items() if v.score <= 2]
        
        summary_parts = []
        if high_scores:
            summary_parts.append(f"Strengths: {', '.join(high_scores)}")
        if low_scores:
            summary_parts.append(f"Areas for improvement: {', '.join(low_scores)}")
        
        summary = "; ".join(summary_parts) if summary_parts else "Average performance across all criteria"
        
        return ComprehensiveJudgment(
            overall_score=overall_score,
            individual_scores=individual_scores,
            summary=summary
        )
    
    def quick_evaluate(self, query: str, response: str, context: Optional[List[str]] = None) -> float:
        """
        Quick evaluation focusing on faithfulness and relevancy.
        
        Returns:
            Average score (1-5) for quick assessment
        """
        judgment = self.evaluate_response(
            query, 
            response, 
            context, 
            criteria=[JudgmentCriterion.FAITHFULNESS, JudgmentCriterion.RELEVANCY]
        )
        return judgment.overall_score