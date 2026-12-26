from collections.abc import Iterator
from threading import RLock
from typing import Any

from sqlalchemy import DateTime, Integer, JSON, LargeBinary, String, create_engine, delete, select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .models import Case
from .settings import setting
from .upload_bloom import BloomFilter


class Base(DeclarativeBase):
    pass


class CaseRecord(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[Any] = mapped_column(DateTime(timezone=True), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)


class UploadBloomRecord(Base):
    __tablename__ = "upload_bloom_filters"

    owner_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    bits: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CaseRepository:
    def __init__(self, database_url: str | None = None):
        url = database_url if database_url is not None else setting("DATABASE_URL")
        self._memory: dict[str, Case] | None = {} if not url else None
        self._memory_blooms: dict[str, BloomFilter] = {}
        self._dedupe_lock = RLock()
        self._engine = create_engine(url, pool_pre_ping=True) if url else None
        self._sessions = sessionmaker(self._engine, expire_on_commit=False) if self._engine else None

    @property
    def persistent(self) -> bool:
        return self._engine is not None

    def __getitem__(self, case_id: str) -> Case:
        if self._memory is not None:
            return self._memory[case_id]
        with self._session() as session:
            record = session.get(CaseRecord, case_id)
            if record is None:
                raise KeyError(case_id)
            return Case.model_validate(record.payload)

    def __setitem__(self, case_id: str, case: Case) -> None:
        if self._memory is not None:
            self._memory[case_id] = case
            return
        with self._session() as session:
            record = session.get(CaseRecord, case_id)
            values = {
                "owner_id": case.owner_id,
                "status": case.status,
                "created_at": case.created_at,
                "payload": case.model_dump(mode="json"),
            }
            if record is None:
                session.add(CaseRecord(id=case_id, **values))
            else:
                for name, value in values.items():
                    setattr(record, name, value)
            session.commit()

    def __contains__(self, case_id: object) -> bool:
        if not isinstance(case_id, str):
            return False
        if self._memory is not None:
            return case_id in self._memory
        with self._session() as session:
            return session.get(CaseRecord, case_id) is not None

    def __iter__(self) -> Iterator[str]:
        if self._memory is not None:
            return iter(self._memory)
        with self._session() as session:
            return iter(list(session.scalars(select(CaseRecord.id))))

    def __len__(self) -> int:
        if self._memory is not None:
            return len(self._memory)
        with self._session() as session:
            return len(session.scalars(select(CaseRecord.id)).all())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, dict) and not other:
            return len(self) == 0
        return NotImplemented

    def clear(self) -> None:
        if self._memory is not None:
            self._memory.clear()
            with self._dedupe_lock:
                self._memory_blooms.clear()
            return
        with self._session() as session:
            session.execute(delete(CaseRecord))
            session.execute(delete(UploadBloomRecord))
            session.commit()

    def register_upload(self, owner_id: str, fingerprint: bytes) -> bool:
        if self._memory is not None:
            with self._dedupe_lock:
                bloom = self._memory_blooms.setdefault(owner_id, BloomFilter())
                seen = bloom.might_contain(fingerprint)
                bloom.add(fingerprint)
                return seen

        if self._sessions is None:
            raise RuntimeError("Database is not configured.")
        with self._sessions.begin() as session:
            dialect = session.get_bind().dialect.name
            values = {
                "owner_id": owner_id,
                "bits": BloomFilter().to_bytes(),
                "item_count": 0,
            }
            if dialect == "postgresql":
                statement = postgresql_insert(UploadBloomRecord).values(**values)
                session.execute(statement.on_conflict_do_nothing(index_elements=["owner_id"]))
            elif dialect == "sqlite":
                statement = sqlite_insert(UploadBloomRecord).values(**values)
                session.execute(statement.on_conflict_do_nothing(index_elements=["owner_id"]))
            elif session.get(UploadBloomRecord, owner_id) is None:
                session.add(UploadBloomRecord(**values))
                session.flush()

            record = session.execute(
                select(UploadBloomRecord)
                .where(UploadBloomRecord.owner_id == owner_id)
                .with_for_update()
            ).scalar_one()
            bloom = BloomFilter(record.bits)
            seen = bloom.might_contain(fingerprint)
            if not seen:
                bloom.add(fingerprint)
                record.bits = bloom.to_bytes()
                record.item_count += 1
            return seen

    def values(self) -> list[Case]:
        if self._memory is not None:
            return list(self._memory.values())
        with self._session() as session:
            records = session.scalars(
                select(CaseRecord).order_by(CaseRecord.created_at.desc())
            ).all()
            return [Case.model_validate(record.payload) for record in records]

    def ping(self) -> bool:
        if self._memory is not None:
            return True
        with self._session() as session:
            session.execute(select(1))
            return True

    def _session(self) -> Session:
        if self._sessions is None:
            raise RuntimeError("Database is not configured.")
        return self._sessions()
