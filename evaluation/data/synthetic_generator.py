"""
Synthetic test data generator for invoice reconciliation evaluation.
"""

import pandas as pd
import random
import json
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import os


class TestCaseType(Enum):
    """Types of test cases for evaluation."""
    PERFECT_MATCH = "perfect_match"
    MISSING_TRACKING = "missing_tracking" 
    DUPLICATE_ENTRIES = "duplicate_entries"
    AMOUNT_MISMATCH = "amount_mismatch"
    FAILED_INVOICES = "failed_invoices"
    COMPLEX_SCENARIO = "complex_scenario"


@dataclass
class GroundTruth:
    """Ground truth data for a test case."""
    invoice_id: str
    expected_status: str  # MATCH or MISMATCH
    expected_excel_total: float
    expected_system_total: float
    expected_discrepancies: Dict[str, int]
    expected_issues: List[str]
    expected_root_causes: List[str]


class SyntheticDataGenerator:
    """Generator for synthetic invoice reconciliation test data."""
    
    def __init__(self):
        self.charge_types = ["SHIPPING", "FUEL", "HANDLING", "INSURANCE", "TAX"]
        self.status_messages = [
            "DELIVERED",
            "IN_TRANSIT", 
            "PROCESSING_ERROR",
            "INVALID_ADDRESS",
            "PAYMENT_FAILED",
            "CUSTOMS_HOLD"
        ]
        
    def generate_test_suite(self, num_cases_per_type: int = 10) -> Tuple[List[Dict], List[GroundTruth]]:
        """Generate a complete test suite with all scenario types."""
        test_data = []
        ground_truths = []
        
        for case_type in TestCaseType:
            for i in range(num_cases_per_type):
                case_id = f"{case_type.value}_{i+1:03d}"
                data, truth = self._generate_case(case_id, case_type)
                test_data.extend(data)
                ground_truths.append(truth)
        
        return test_data, ground_truths
    
    def _generate_case(self, case_id: str, case_type: TestCaseType) -> Tuple[List[Dict], GroundTruth]:
        """Generate a single test case of the specified type."""
        base_invoice_data = self._generate_base_invoice(case_id)
        
        if case_type == TestCaseType.PERFECT_MATCH:
            return self._create_perfect_match(case_id, base_invoice_data)
        elif case_type == TestCaseType.MISSING_TRACKING:
            return self._create_missing_tracking(case_id, base_invoice_data)
        elif case_type == TestCaseType.DUPLICATE_ENTRIES:
            return self._create_duplicate_entries(case_id, base_invoice_data)
        elif case_type == TestCaseType.AMOUNT_MISMATCH:
            return self._create_amount_mismatch(case_id, base_invoice_data)
        elif case_type == TestCaseType.FAILED_INVOICES:
            return self._create_failed_invoices(case_id, base_invoice_data)
        elif case_type == TestCaseType.COMPLEX_SCENARIO:
            return self._create_complex_scenario(case_id, base_invoice_data)
    
    def _generate_base_invoice(self, invoice_id: str) -> Dict[str, Any]:
        """Generate base invoice data."""
        num_lines = random.randint(5, 15)
        lines = []
        
        for i in range(num_lines):
            tracking_num = f"TRK{invoice_id[-3:]}_{i+1:03d}"
            charge_amount = round(random.uniform(10.0, 500.0), 2)
            
            lines.append({
                "TrackingNumber": tracking_num,
                "InvoiceNumber": invoice_id,
                "ChargeType": random.choice(self.charge_types),
                "ChargeAmount": charge_amount
            })
        
        return {
            "invoice_id": invoice_id,
            "lines": lines,
            "total": sum(line["ChargeAmount"] for line in lines)
        }
    
    def _create_perfect_match(self, case_id: str, base_data: Dict) -> Tuple[List[Dict], GroundTruth]:
        """Create a perfect match scenario."""
        vendor_data = base_data["lines"]
        system_data = [
            {
                "trackingnumber": line["TrackingNumber"],
                "invoiceid": line["InvoiceNumber"], 
                "chargetype": line["ChargeType"],
                "chargeamount": line["ChargeAmount"],
                "invoicelinestatus": "DELIVERED",
                "invoicelinestatusmsg": "DELIVERED"
            }
            for line in vendor_data
        ]
        
        ground_truth = GroundTruth(
            invoice_id=case_id,
            expected_status="MATCH",
            expected_excel_total=base_data["total"],
            expected_system_total=base_data["total"],
            expected_discrepancies={
                "missing_tracking": 0,
                "duplicate_tracking": 0,
                "mismatched_invoicelines": 0,
                "failed_invoicelines": 0
            },
            expected_issues=[],
            expected_root_causes=[]
        )
        
        return [{"vendor": vendor_data, "system": system_data}], ground_truth
    
    def _create_missing_tracking(self, case_id: str, base_data: Dict) -> Tuple[List[Dict], GroundTruth]:
        """Create a missing tracking numbers scenario."""
        vendor_data = base_data["lines"]
        
        # Remove 2-3 tracking numbers from system data
        missing_count = random.randint(2, min(3, len(vendor_data)))
        missing_indices = random.sample(range(len(vendor_data)), missing_count)
        
        system_data = []
        missing_amount = 0
        
        for i, line in enumerate(vendor_data):
            if i not in missing_indices:
                system_data.append({
                    "trackingnumber": line["TrackingNumber"],
                    "invoiceid": line["InvoiceNumber"],
                    "chargetype": line["ChargeType"], 
                    "chargeamount": line["ChargeAmount"],
                    "invoicelinestatus": "DELIVERED",
                    "invoicelinestatusmsg": "DELIVERED"
                })
            else:
                missing_amount += line["ChargeAmount"]
        
        ground_truth = GroundTruth(
            invoice_id=case_id,
            expected_status="MISMATCH",
            expected_excel_total=base_data["total"],
            expected_system_total=base_data["total"] - missing_amount,
            expected_discrepancies={
                "missing_tracking": missing_count,
                "duplicate_tracking": 0,
                "mismatched_invoicelines": 0,
                "failed_invoicelines": 0
            },
            expected_issues=["Missing tracking numbers in system"],
            expected_root_causes=["Data sync issue", "Incomplete data transfer"]
        )
        
        return [{"vendor": vendor_data, "system": system_data}], ground_truth
    
    def _create_duplicate_entries(self, case_id: str, base_data: Dict) -> Tuple[List[Dict], GroundTruth]:
        """Create duplicate entries scenario."""
        vendor_data = base_data["lines"]
        system_data = []
        
        # Add duplicates for 1-2 tracking numbers
        duplicate_count = random.randint(1, 2)
        duplicate_indices = random.sample(range(len(vendor_data)), duplicate_count)
        
        for i, line in enumerate(vendor_data):
            system_entry = {
                "trackingnumber": line["TrackingNumber"],
                "invoiceid": line["InvoiceNumber"],
                "chargetype": line["ChargeType"],
                "chargeamount": line["ChargeAmount"],
                "invoicelinestatus": "DELIVERED",
                "invoicelinestatusmsg": "DELIVERED"
            }
            system_data.append(system_entry)
            
            # Add duplicate
            if i in duplicate_indices:
                system_data.append(system_entry.copy())
        
        system_total = sum(entry["chargeamount"] for entry in system_data)
        
        ground_truth = GroundTruth(
            invoice_id=case_id,
            expected_status="MISMATCH",
            expected_excel_total=base_data["total"],
            expected_system_total=system_total,
            expected_discrepancies={
                "missing_tracking": 0,
                "duplicate_tracking": duplicate_count,
                "mismatched_invoicelines": 0,
                "failed_invoicelines": 0
            },
            expected_issues=["Duplicate tracking entries"],
            expected_root_causes=["Data processing error", "System sync issue"]
        )
        
        return [{"vendor": vendor_data, "system": system_data}], ground_truth
    
    def _create_amount_mismatch(self, case_id: str, base_data: Dict) -> Tuple[List[Dict], GroundTruth]:
        """Create amount mismatch scenario."""
        vendor_data = base_data["lines"]
        system_data = []
        
        # Modify amounts for 1-3 entries
        mismatch_count = random.randint(1, 3)
        mismatch_indices = random.sample(range(len(vendor_data)), mismatch_count)
        
        system_total = 0
        for i, line in enumerate(vendor_data):
            amount = line["ChargeAmount"]
            if i in mismatch_indices:
                # Add small variance to create mismatch
                amount += random.uniform(-50, 50)
            
            system_data.append({
                "trackingnumber": line["TrackingNumber"],
                "invoiceid": line["InvoiceNumber"],
                "chargetype": line["ChargeType"],
                "chargeamount": amount,
                "invoicelinestatus": "DELIVERED",
                "invoicelinestatusmsg": "DELIVERED"
            })
            system_total += amount
        
        ground_truth = GroundTruth(
            invoice_id=case_id,
            expected_status="MISMATCH", 
            expected_excel_total=base_data["total"],
            expected_system_total=system_total,
            expected_discrepancies={
                "missing_tracking": 0,
                "duplicate_tracking": 0,
                "mismatched_invoicelines": mismatch_count,
                "failed_invoicelines": 0
            },
            expected_issues=["Amount discrepancies"],
            expected_root_causes=["Pricing updates", "Currency conversion errors"]
        )
        
        return [{"vendor": vendor_data, "system": system_data}], ground_truth
    
    def _create_failed_invoices(self, case_id: str, base_data: Dict) -> Tuple[List[Dict], GroundTruth]:
        """Create failed invoice lines scenario."""
        vendor_data = base_data["lines"]
        system_data = []
        
        # Mark 1-2 invoices as failed
        failed_count = random.randint(1, 2)
        failed_indices = random.sample(range(len(vendor_data)), failed_count)
        
        for i, line in enumerate(vendor_data):
            if i in failed_indices:
                status = "REJECTED"
                status_msg = random.choice(["PAYMENT_FAILED", "INVALID_ADDRESS", "CUSTOMS_HOLD"])
            else:
                status = "DELIVERED"
                status_msg = "DELIVERED"
            
            system_data.append({
                "trackingnumber": line["TrackingNumber"],
                "invoiceid": line["InvoiceNumber"],
                "chargetype": line["ChargeType"],
                "chargeamount": line["ChargeAmount"],
                "invoicelinestatus": status,
                "invoicelinestatusmsg": status_msg
            })
        
        ground_truth = GroundTruth(
            invoice_id=case_id,
            expected_status="MISMATCH",
            expected_excel_total=base_data["total"],
            expected_system_total=base_data["total"],
            expected_discrepancies={
                "missing_tracking": 0,
                "duplicate_tracking": 0,
                "mismatched_invoicelines": 0,
                "failed_invoicelines": failed_count
            },
            expected_issues=["Failed invoice processing"],
            expected_root_causes=["Payment issues", "Address validation failed"]
        )
        
        return [{"vendor": vendor_data, "system": system_data}], ground_truth
    
    def _create_complex_scenario(self, case_id: str, base_data: Dict) -> Tuple[List[Dict], GroundTruth]:
        """Create complex scenario with multiple issues."""
        vendor_data = base_data["lines"]
        system_data = []
        
        # Combine multiple issues
        missing_count = 1
        duplicate_count = 1
        failed_count = 1
        
        # Remove one entry (missing)
        missing_idx = 0
        missing_amount = vendor_data[missing_idx]["ChargeAmount"]
        
        system_total = 0
        issues = []
        root_causes = []
        
        for i, line in enumerate(vendor_data):
            if i == missing_idx:
                continue  # Skip this entry (missing)
            
            # Add entry
            if i == 1:  # Duplicate this entry
                entry = {
                    "trackingnumber": line["TrackingNumber"],
                    "invoiceid": line["InvoiceNumber"],
                    "chargetype": line["ChargeType"],
                    "chargeamount": line["ChargeAmount"],
                    "invoicelinestatus": "DELIVERED",
                    "invoicelinestatusmsg": "DELIVERED"
                }
                system_data.append(entry)
                system_data.append(entry.copy())  # Duplicate
                system_total += line["ChargeAmount"] * 2
            elif i == 2:  # Failed entry
                system_data.append({
                    "trackingnumber": line["TrackingNumber"],
                    "invoiceid": line["InvoiceNumber"],
                    "chargetype": line["ChargeType"],
                    "chargeamount": line["ChargeAmount"],
                    "invoicelinestatus": "REJECTED",
                    "invoicelinestatusmsg": "PAYMENT_FAILED"
                })
                system_total += line["ChargeAmount"]
            else:
                system_data.append({
                    "trackingnumber": line["TrackingNumber"],
                    "invoiceid": line["InvoiceNumber"],
                    "chargetype": line["ChargeType"],
                    "chargeamount": line["ChargeAmount"],
                    "invoicelinestatus": "DELIVERED",
                    "invoicelinestatusmsg": "DELIVERED"
                })
                system_total += line["ChargeAmount"]
        
        ground_truth = GroundTruth(
            invoice_id=case_id,
            expected_status="MISMATCH",
            expected_excel_total=base_data["total"],
            expected_system_total=system_total,
            expected_discrepancies={
                "missing_tracking": missing_count,
                "duplicate_tracking": duplicate_count,
                "mismatched_invoicelines": 0,
                "failed_invoicelines": failed_count
            },
            expected_issues=["Missing tracking", "Duplicate entries", "Failed processing"],
            expected_root_causes=["Data sync issues", "System processing errors", "Payment failures"]
        )
        
        return [{"vendor": vendor_data, "system": system_data}], ground_truth
    
    def save_test_data(self, test_data: List[Dict], ground_truths: List[GroundTruth], output_dir: str):
        """Save generated test data and ground truth to files."""
        os.makedirs(output_dir, exist_ok=True)
        
        # Save vendor Excel files
        for i, case_data in enumerate(test_data):
            vendor_df = pd.DataFrame(case_data["vendor"])
            excel_path = os.path.join(output_dir, f"vendor_invoice_{i+1:03d}.xlsx")
            vendor_df.to_excel(excel_path, index=False)
        
        # Save ground truth as JSON
        ground_truth_data = []
        for gt in ground_truths:
            ground_truth_data.append({
                "invoice_id": gt.invoice_id,
                "expected_status": gt.expected_status,
                "expected_excel_total": gt.expected_excel_total,
                "expected_system_total": gt.expected_system_total,
                "expected_discrepancies": gt.expected_discrepancies,
                "expected_issues": gt.expected_issues,
                "expected_root_causes": gt.expected_root_causes
            })
        
        with open(os.path.join(output_dir, "ground_truth.json"), "w") as f:
            json.dump(ground_truth_data, f, indent=2)
        
        # Save system data as JSON for database population
        system_data = []
        for case_data in test_data:
            system_data.extend(case_data["system"])
        
        with open(os.path.join(output_dir, "system_data.json"), "w") as f:
            json.dump(system_data, f, indent=2)
        
        print(f"Generated {len(test_data)} test cases in {output_dir}")
        print(f"- Excel files: vendor_invoice_*.xlsx")
        print(f"- Ground truth: ground_truth.json")
        print(f"- System data: system_data.json")


if __name__ == "__main__":
    generator = SyntheticDataGenerator()
    test_data, ground_truths = generator.generate_test_suite(num_cases_per_type=5)
    generator.save_test_data(test_data, ground_truths, "evaluation/data/test_cases")