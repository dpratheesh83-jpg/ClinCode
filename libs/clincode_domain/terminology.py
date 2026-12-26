"""Versioned terminology as data, snapshotted at coding time.

This module is the combination of three source decisions:

  * Velayutham-S/Clincode ADR-0002 — terminology lives in data, never in
    code; every suggestion stores its code-set version.
  * ClaimLens ADR-0002 — snapshot the governing terms at first
    notification (FNOL); downstream agents read the snapshot, never the
    live record, so historical work stays reproducible.
  * Shelf-Sense ADR-0002 — planograms are versioned data with effective
    dates; resolve the version by the event timestamp, never by "latest".

Applied to ClinCode: when a note is coded, freeze a ``TerminologySnapshot``
(code-set id, release, effective window, content hash, records) and code
against the snapshot. Re-running an old encounter reproduces the original
suggestion set even after a new ICD-10-CM release lands.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .codes import Code


class TerminologyError(ValueError):
    pass


@dataclass(frozen=True)
class TerminologySnapshot:
    code_set_id: str
    release_year: int
    effective_from: date
    effective_to: date | None
    records: tuple[dict, ...]
    content_hash: str = ""

    def __post_init__(self) -> None:
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise TerminologyError("effective_to cannot precede effective_from")
        if not self.records:
            raise TerminologyError("a terminology snapshot cannot be empty")

    @classmethod
    def build(cls, code_set_id, release_year, effective_from, effective_to, records):
        payload = json.dumps(
            sorted(records, key=lambda r: r["code"]), sort_keys=True, default=str
        )
        digest = hashlib.sha256(payload.encode()).hexdigest()[:16]
        return cls(
            code_set_id=code_set_id,
            release_year=int(release_year),
            effective_from=_as_date(effective_from),
            effective_to=_as_date(effective_to) if effective_to else None,
            records=tuple(dict(r) for r in records),
            content_hash=digest,
        )

    def is_effective_on(self, day) -> bool:
        day = _as_date(day)
        if day < self.effective_from:
            return False
        return self.effective_to is None or day <= self.effective_to

    def codes(self) -> list[Code]:
        out: list[Code] = []
        for r in self.records:
            out.append(
                Code(
                    code=r["code"],
                    description=r.get("description", ""),
                    is_billable=bool(r.get("billable", True)),
                    is_manifestation=bool(r.get("is_manifestation", False)),
                    requires_laterality=bool(r.get("requires_laterality", False)),
                    is_unspecified=bool(r.get("is_unspecified", False)),
                )
            )
        return out

    def by_code(self) -> dict[str, dict]:
        return {r["code"]: r for r in self.records}

    def excludes1_pairs(self) -> set[frozenset]:
        pairs: set[frozenset] = set()
        for r in self.records:
            for other in r.get("excludes1") or []:
                pairs.add(frozenset((r["code"], other)))
        return pairs

    def manifestation_codes(self) -> set[str]:
        return {
            r["code"] for r in self.records if r.get("is_manifestation")
        }


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


@dataclass
class TerminologyCatalog:
    """All known code-set releases; resolves by event date, never 'latest'."""

    snapshots: list[TerminologySnapshot] = field(default_factory=list)

    def add(self, snapshot: TerminologySnapshot) -> None:
        for existing in self.snapshots:
            if existing.code_set_id == snapshot.code_set_id:
                raise TerminologyError(
                    f"duplicate code_set_id {snapshot.code_set_id!r}"
                )
        self.snapshots.append(snapshot)

    def snapshot_for(self, day) -> TerminologySnapshot:
        day = _as_date(day)
        for snap in self.snapshots:
            if snap.is_effective_on(day):
                return snap
        raise TerminologyError(
            f"no terminology release effective on {day.isoformat()}"
        )

    @classmethod
    def from_json_file(cls, path: str | Path) -> "TerminologyCatalog":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        catalog = cls()
        for release in data["releases"]:
            catalog.add(
                TerminologySnapshot.build(
                    code_set_id=release["code_set_id"],
                    release_year=release["release_year"],
                    effective_from=release["effective_from"],
                    effective_to=release.get("effective_to"),
                    records=release["codes"],
                )
            )
        return catalog
