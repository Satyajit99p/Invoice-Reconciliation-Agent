#!/usr/bin/env python3
"""
Script to generate synthetic test data for invoice reconciliation evaluation.
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from evaluation.data.synthetic_generator import SyntheticDataGenerator


def main():
    """Generate synthetic test data."""
    print("Generating synthetic test data for invoice reconciliation evaluation...")
    
    generator = SyntheticDataGenerator()
    
    # Generate test suite with 5 cases per scenario type
    print("Creating test cases...")
    test_data, ground_truths = generator.generate_test_suite(num_cases_per_type=5)
    
    # Save to test_cases directory
    output_dir = os.path.join("evaluation", "data", "test_cases")
    generator.save_test_data(test_data, ground_truths, output_dir)
    
    print("\nTest data generation completed!")
    print(f"Total test cases: {len(test_data)}")
    print(f"Output directory: {output_dir}")
    
    # Print summary by case type
    case_types = {}
    for gt in ground_truths:
        case_type = gt.invoice_id.split('_')[0] + '_' + gt.invoice_id.split('_')[1]
        case_types[case_type] = case_types.get(case_type, 0) + 1
    
    print("\nTest cases by type:")
    for case_type, count in case_types.items():
        print(f"  - {case_type}: {count} cases")


if __name__ == "__main__":
    main()