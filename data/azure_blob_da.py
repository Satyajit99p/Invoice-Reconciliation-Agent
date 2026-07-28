import gzip
import json
import os
from typing import Dict

from azure.storage.blob import BlobServiceClient, ContentSettings


class AzureBlobDA:
    """Azure Blob Storage data access for archiving chat messages."""

    def __init__(self):
        conn_str = os.environ["AZURE_STORAGE_CONNECTION_STRING"]
        self.client = BlobServiceClient.from_connection_string(conn_str)

    def upload_json_gz(self, container: str, blob_name: str, data: Dict) -> str:
        """Compress data as gzip+JSON and upload to blob. Returns blob_name."""
        compressed = gzip.compress(json.dumps(data, default=str).encode("utf-8"))
        blob = self.client.get_blob_client(container=container, blob=blob_name)
        blob.upload_blob(
            compressed,
            overwrite=True,
            content_settings=ContentSettings(content_type="application/gzip"),
        )
        return blob_name

    def download_json_gz(self, container: str, blob_name: str) -> Dict:
        """Download and decompress a gzip+JSON blob."""
        blob = self.client.get_blob_client(container=container, blob=blob_name)
        raw = blob.download_blob().readall()
        return json.loads(gzip.decompress(raw).decode("utf-8"))
