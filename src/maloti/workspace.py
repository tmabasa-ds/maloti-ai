"""Where things live. One root directory holds the protocol, the lock, the ledger, attestations and run records."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from maloti.protocol import Protocol, load_protocol


@dataclass(frozen=True)
class Workspace:
    root: Path
    protocol_path: Path

    @classmethod
    def at(cls, root, protocol_path=None) -> Workspace:
        root = Path(root).resolve()
        return cls(root, Path(protocol_path).resolve() if protocol_path else root / "protocol" / "protocol.json")

    @property
    def record_dir(self) -> Path:
        return self.root / "runs" / "record"

    @property
    def lock_path(self) -> Path:
        return self.root / "protocol.lock.json"

    @property
    def ledger_path(self) -> Path:
        return self.root / "vault" / "ledger.jsonl"

    @property
    def attestations_path(self) -> Path:
        return self.root / "provenance" / "attestations.json"

    def protocol(self) -> Protocol:
        return load_protocol(self.protocol_path)

    def rel(self, path) -> str:
        p = Path(path).resolve()
        try:
            return p.relative_to(self.root).as_posix()
        except ValueError:
            return p.as_posix()

    def abs(self, path) -> Path:
        p = Path(path)
        return p if p.is_absolute() else self.root / p
