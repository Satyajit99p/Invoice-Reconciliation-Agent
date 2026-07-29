
from data.supabase_da import SupabaseDB
from typing import Any


class SupabaseService:
    def save_vendorInvoiceLine(data):
        try:
            payload_rows: list[dict[str, Any]] = []
            for row in data:
                tracking_number = str(row.get("TrackingNumber", "")).strip()
                if not tracking_number:
                    continue

                payload_rows.append(
                    {
                        "trackingnumber": tracking_number,
                        "invoicenumber": str(row.get("InvoiceNumber", "")).strip(),
                        "chargetype": str(row.get("ChargeType", "")).strip(),
                        "chargeamount": row.get("ChargeAmount"),
                        "vendorname": str(row.get("VendorName", "")).strip(),
                    }
                )

            if not payload_rows:
                return 0

            db = SupabaseDB()
            db.insert("vendorinvoiceline", payload_rows)

        except Exception as e:
            print(f"Error processing rows: {e}")
            return 0
