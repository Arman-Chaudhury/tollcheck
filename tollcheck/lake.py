"""Where the shared copy of the data lives: a local folder, or an Azure Data Lake.

Layout, one file per dataset per day:
    raw/preliminary/2024-03-05.parquet
    raw/reconciled/2024-03-05.parquet
    reports/latest.txt
"""

from pathlib import Path


class FolderLake:
    def __init__(self, root: Path | str):
        self.root = Path(root)

    def list(self, prefix: str) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in (self.root / prefix).rglob("*") if p.is_file())

    def read(self, name: str) -> bytes:
        return (self.root / name).read_bytes()

    def write(self, name: str, data: bytes) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


class AzureLake:
    """Signs in as whoever is running it: your `az login`, or the job's own identity. No keys."""

    def __init__(self, url: str):
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import ContainerClient

        self.container = ContainerClient.from_container_url(url, credential=DefaultAzureCredential())

    def list(self, prefix: str) -> list[str]:
        # A Data Lake also lists folders; only files have a size.
        return sorted(b.name for b in self.container.list_blobs(name_starts_with=prefix) if b.size)

    def read(self, name: str) -> bytes:
        return self.container.download_blob(name).readall()

    def write(self, name: str, data: bytes) -> None:
        self.container.upload_blob(name, data, overwrite=True)


def open_lake(location: str):
    return AzureLake(location) if location.startswith("https://") else FolderLake(location)
