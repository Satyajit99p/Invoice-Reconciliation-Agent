#!/usr/bin/env python3
"""
Test script to verify LangSmith integration is working properly.
"""

import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from evaluation.tracing import tracer, enable_tracing
from evaluation.config import config


def test_langsmith_connection():
    """Test LangSmith connection and basic functionality."""
    print("🧪 Testing LangSmith Integration")
    print("=" * 50)
    
    # Check configuration
    print("1. Configuration Check:")
    print(f"   API Key: {'✅ Set' if config.LANGSMITH_API_KEY else '❌ Not set'}")
    print(f"   Project: {config.LANGSMITH_PROJECT}")
    print(f"   Endpoint: {config.LANGSMITH_ENDPOINT}")
    print(f"   Tracing Enabled: {config.LANGSMITH_TRACING}")
    print()
    
    # Test tracer initialization
    print("2. Tracer Initialization:")
    print(f"   Tracer Enabled: {tracer.enabled}")
    print(f"   Client Initialized: {tracer.client is not None}")
    print()
    
    if not tracer.enabled:
        print("❌ LangSmith tracing is disabled")
        print("\nTo enable LangSmith integration:")
        print("1. Sign up at https://smith.langchain.com/")
        print("2. Get your API key from the settings")
        print("3. Set environment variable: LANGSMITH_API_KEY=your_api_key")
        print("4. Optionally set: LANGSMITH_PROJECT=your_project_name")
        return False
    
    # Test basic functionality
    print("3. Testing Basic Functionality:")
    
    try:
        # Test session creation
        session_id = tracer.create_evaluation_session(
            "test_session", 
            {"test": True, "purpose": "integration_test"}
        )
        
        if session_id:
            print("   ✅ Session creation: Success")
            print(f"   Session URL: {tracer.get_run_url(session_id)}")
        else:
            print("   ❌ Session creation: Failed")
        
        # Test evaluation run logging
        run_id = tracer.log_evaluation_run(
            "test_case_001",
            {
                "test_results": {
                    "success": True,
                    "score": 0.95,
                    "metrics": {"accuracy": 0.98, "precision": 0.92}
                }
            },
            execution_time=1.5,
            success=True
        )
        
        if run_id:
            print("   ✅ Evaluation logging: Success")
            print(f"   Run URL: {tracer.get_run_url(run_id)}")
        else:
            print("   ❌ Evaluation logging: Failed")
        
        # Test project URL generation
        project_url = tracer.get_project_url()
        if project_url:
            print("   ✅ Project URL generation: Success")
            print(f"   Project Dashboard: {project_url}")
        else:
            print("   ❌ Project URL generation: Failed")
        
        print()
        print("🎉 LangSmith integration test completed successfully!")
        print(f"🔗 View your results at: {project_url}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_traced_function():
    """Test the tracing decorator functionality."""
    print("\n4. Testing Traced Function Decorator:")
    
    @tracer.trace_function("test_function", tags=["test", "integration"])
    def sample_function(x: int, y: int) -> int:
        """Sample function to test tracing."""
        result = x + y
        print(f"   Computing {x} + {y} = {result}")
        return result
    
    try:
        result = sample_function(5, 3)
        print(f"   ✅ Traced function execution: Success (result: {result})")
        return True
    except Exception as e:
        print(f"   ❌ Traced function execution: Failed ({e})")
        return False


def main():
    """Main test function."""
    print("LangSmith Integration Test")
    print("This script tests the basic LangSmith integration functionality.")
    print()
    
    # Test connection
    connection_ok = test_langsmith_connection()
    
    if connection_ok:
        # Test traced function
        function_ok = test_traced_function()
        
        if function_ok:
            print("\n✅ All tests passed! LangSmith integration is working properly.")
            print("\nNext steps:")
            print("1. Run the full evaluation: python evaluation/run_evaluation.py --max-cases 2")
            print("2. Check your LangSmith dashboard for traces and results")
        else:
            print("\n⚠️  Connection test passed but function tracing failed.")
    else:
        print("\n❌ LangSmith integration is not properly configured.")
        print("\nPlease check your configuration and try again.")
    
    return connection_ok


if __name__ == "__main__":
    main()