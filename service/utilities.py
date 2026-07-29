from service.supabase_service import SupabaseService
import pandas as pd

class Utility:

    def ingest_vendor_excel(file_path):
        if str(file_path).lower().endswith(".csv"):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)

        records = df.to_dict(orient='records')
        SupabaseService.save_vendorInvoiceLine(records)

        total = df["ChargeAmount"].fillna(0).sum()

        vendor_stats = []
        if "VendorName" in df.columns:
            grouped = (
                df.groupby("VendorName")
                .agg(
                    parcel_count=("TrackingNumber", "nunique"),
                    total_amount=("ChargeAmount", "sum"),
                )
                .reset_index()
                .rename(columns={"VendorName": "vendor"})
            )
            vendor_stats = grouped.to_dict(orient="records")

        return float(total), vendor_stats
    
    def select_tool(query: str) -> str:
        pass