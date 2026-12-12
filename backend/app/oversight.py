import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from app.config import settings
from app.models import OversightRecord, OversightReviewRequest


class OversightAuditStore:
    """Tracks human-in-the-loop verification decisions and persists an audit log."""

    def __init__(self, log_path: Optional[Path] = None) -> None:
        self.log_path = log_path or (settings.data_dir / "audit_log.jsonl")
        self.latest_status: Dict[str, OversightRecord] = {}
        self._load_existing()

    def _load_existing(self) -> None:
        if not self.log_path.exists():
            return
        for line in self.log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = OversightRecord(**json.loads(line))
            self.latest_status[rec.item_id] = rec

    def record_review(self, req: OversightReviewRequest) -> OversightRecord:
        record = OversightRecord(
            **req.model_dump(),
            timestamp=datetime.now(timezone.utc),
        )
        self.latest_status[record.item_id] = record
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(record.model_dump_json() + "\n")
        return record

    def list_records(self) -> List[OversightRecord]:
        return sorted(self.latest_status.values(), key=lambda r: r.timestamp, reverse=True)
