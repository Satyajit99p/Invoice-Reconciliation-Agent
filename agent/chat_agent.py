import json

import ollama
from agent.utils.retry import retry_with_backoff, OPENAI_RETRYABLE, OLLAMA_RETRYABLE
from agent.tool_selector_model import SemanticMatcher
from agent.models.model_apis import LLMClient
from agent.models.response_handler import ResponseHandler
from agent.mcp_server import (
    get_excel_total,
    get_system_total,
    compare_totals,
    get_missing_tracking,
    get_duplicate_tracking,
    get_mismatched_invoicelines,
    get_failed_invoicelines,
    get_discrepancies,
    suggest_business_rules,
)
import os
from dotenv import load_dotenv
load_dotenv()

# Global registry for schemas and executable functions
TOOL_SCHEMAS = []
TOOL_REGISTRY = {}

# Decorator to automatically register tools
def register_tool(schema):
    def decorator(func):
        TOOL_SCHEMAS.append(schema)
        TOOL_REGISTRY[schema['function']['name']] = func
        return func
    return decorator



# --- MCP Tools: Invoice Reconciliation ---
register_tool({
    'type': 'function',
    'function': {
        'name': 'get_excel_total',
        'description': 'This calculates the total amount for the invoices present in the uploaded excel file.',
        'parameters': {
            'type': 'object',
            'properties': {'file_path': {'type': 'string'}},
            'required': ['file_path'],
        },
    },
})(get_excel_total)

register_tool({
    'type': 'function',
    'function': {
        'name': 'get_system_total',
        'description': 'This function retrieves the total amount for a single invoice already present in system',
        'parameters': {
            'type': 'object',
            'properties': {'invoice_id': {'type': 'string'}},
            'required': ['invoice_id'],
        },
    },
})(get_system_total)

register_tool({
    'type': 'function',
    'function': {
        'name': 'compare_totals',
        'description': 'Compare Excel and system totals.',
        'parameters': {
            'type': 'object',
            'properties': {
                'excel_total': {'type': 'number'},
                'system_total': {'type': 'number'},
            },
            'required': ['excel_total', 'system_total'],
        },
    },
})(compare_totals)

register_tool({
    'type': 'function',
    'function': {
        'name': 'get_missing_tracking',
        'description': 'Retrieve invoices with missing tracking numbers.',
        'parameters': {
            'type': 'object',
            'properties': {'invoice_id': {'type': 'string'}},
            'required': ['invoice_id'],
        },
    },
})(get_missing_tracking)

register_tool({
    'type': 'function',
    'function': {
        'name': 'get_duplicate_tracking',
        'description': 'Retrieve duplicate tracking records.',
        'parameters': {
            'type': 'object',
            'properties': {'invoice_id': {'type': 'string'}},
            'required': ['invoice_id'],
        },
    },
})(get_duplicate_tracking)

register_tool({
    'type': 'function',
    'function': {
        'name': 'get_mismatched_invoicelines',
        'description': 'Retrieve mismatched invoice lines.',
        'parameters': {
            'type': 'object',
            'properties': {'invoice_id': {'type': 'string'}},
            'required': ['invoice_id'],
        },
    },
})(get_mismatched_invoicelines)

register_tool({
    'type': 'function',
    'function': {
        'name': 'get_failed_invoicelines',
        'description': 'Retrieve failed invoice line records.',
        'parameters': {
            'type': 'object',
            'properties': {'invoice_id': {'type': 'string'}},
            'required': ['invoice_id'],
        },
    },
})(get_failed_invoicelines)

register_tool({
    'type': 'function',
    'function': {
        'name': 'get_discrepancies',
        'description': 'Retrieve all invoice discrepancies.',
        'parameters': {
            'type': 'object',
            'properties': {'invoice_id': {'type': 'string'}},
            'required': ['invoice_id'],
        },
    },
})(get_discrepancies)

register_tool({
    'type': 'function',
    'function': {
        'name': 'suggest_business_rules',
        'description': 'Retrieve business rules relevant to invoice failures.',
        'parameters': {
            'type': 'object',
            'properties': {
                'status_messages': {
                    'type': 'array',
                    'items': {'type': 'string'},
                },
            },
            'required': ['status_messages'],
        },
    },
})(suggest_business_rules)


def process_user_intent(user_query, filtered_tool_name=None, conversation_history=None):
    """
    user_query: The text from the user
    filtered_tool_name: The tool your cosine similarity model picked.
                         If provided, we only pass that specific tool to the model.
    conversation_history: Prior turns from the session (list of {role, content} dicts).

    Returns a tuple (response_str, executed_calls) where executed_calls is a list of
    {name, arguments, result} dicts for every tool that was actually invoked.
    """
    # 1. Determine which tools to send to the model
    if filtered_tool_name and filtered_tool_name in TOOL_REGISTRY:
        # Optimization: Only give the model the exact tool your router picked
        available_tools = [t for t in TOOL_SCHEMAS if t['function']['name'] == filtered_tool_name]
    else:
        # Fallback: Let the model choose from all available tools
        available_tools = TOOL_SCHEMAS

    # 2. Build messages: prepend history so the LLM has multi-turn context
    history = [m for m in (conversation_history or []) if m.get("role") in ("user", "assistant", "system")]
    messages = history + [{'role': 'user', 'content': user_query}]
    active_model = os.getenv("ACTIVE_MODEL")

    try:
        if active_model == "OLLAMA":
            raw_response = ollama.chat(
                model='llama3.2',
                messages=messages,
                tools=available_tools
            )
            normalized_response = ResponseHandler.handle_ollama_response(raw_response)
        else:
            llm_client = LLMClient()
            raw_response = llm_client.chat_completions(
                messages=messages,
                tools=available_tools
            )
            normalized_response = ResponseHandler.handle_openai_response(raw_response)
    except Exception as e:
        return f"Error processing response: {e}", []

    executed_calls = []

    # 3. Dynamic Execution Loop
    if normalized_response.has_tool_calls:
        for call in normalized_response.tool_calls:
            func_name = call['function']['name']
            func_args = call['function']['arguments']

            if func_name in TOOL_REGISTRY:
                print(f"Executing: {func_name} with arguments {func_args}")

                # Dynamic Execution via unpacking Python kwargs (**)
                try:
                    tool_result = TOOL_REGISTRY[func_name](**func_args)
                except TypeError as e:
                    tool_result = {"error": f"Missing or invalid arguments. Details: {e}"}

                executed_calls.append({
                    "name": func_name,
                    "arguments": func_args,
                    "result": tool_result if isinstance(tool_result, dict)
                              else {"output": str(tool_result)},
                })

                tool_json = json.dumps(tool_result, indent=2)

                # Get original message format from raw response
                if 'message' in normalized_response.raw_response:
                    response_message = [normalized_response.raw_response['message']]
                else:
                    response_message = [{'role': 'assistant', 'content': f"The tool {func_name} response was:" + tool_json},
                                        {'role': 'user','content': 'Please use this tool response to continue with the invoice reconciliation.'}]

                # 4. Generate final conversational response
                try:
                    if active_model == "OLLAMA":
                        final_response = retry_with_backoff(
                            ollama.chat,
                            retryable_exceptions=OLLAMA_RETRYABLE,
                            model='llama3.2',
                            messages=messages + response_message,
                        )
                        return final_response['message']['content'], executed_calls
                    else:
                        final_response = retry_with_backoff(
                            llm_client.chat_completions,
                            retryable_exceptions=OPENAI_RETRYABLE,
                            messages=messages + response_message,
                        )
                        return final_response.choices[0].message.content, executed_calls
                except Exception as e:
                    return f"Error generating final response after retries: {e}", executed_calls

    return normalized_response.content or "No response content available", []

if __name__ == "__main__":

    tools_available = {t['function']['name']: t['function']['description'] for t in TOOL_SCHEMAS}

    _tool_selector = SemanticMatcher(tools_available)
    
    query = "Can you fetch me total amount for invoice INV-001?"
    tool_name = _tool_selector.predict(query)

    print(process_user_intent(query, filtered_tool_name=tool_name["predicted_class"]))
    print("-" * 50)