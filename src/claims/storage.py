"""Document storage.

For the simulation: a local folder. Later: S3 / Azure Blob - just write a
second class with the same save()/load() methods and nothing else changes.
"""
from pathlib import Path


class LocalStorage:
    def __init__(self, root: str = "storage"):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True)

    def save(self, key: str, content: bytes) -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def load(self, key: str) -> bytes:
        return (self.root / key).read_bytes()
