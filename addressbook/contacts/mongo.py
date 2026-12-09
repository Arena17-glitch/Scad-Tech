"""MongoDB client and staging repository for incoming contact/address documents."""
from __future__ import annotations

from datetime import datetime, timezone
import logging
import threading
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
import mongomock
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.collection import Collection

logger = logging.getLogger(__name__)

_client_lock = threading.Lock()
_cached_client: Optional[Any] = None
_cached_key: Optional[tuple[str, bool]] = None


def _get_client() -> Any:
    """Return a cached pymongo or mongomock client based on Django settings."""
    global _cached_client, _cached_key
    uri = getattr(settings, "MONGO_URI", "mongodb://localhost:27017/")
    use_mock = bool(getattr(settings, "MONGO_USE_MOCK", False))
    key = (uri, use_mock)

    with _client_lock:
        if _cached_client is None or _cached_key != key:
            if use_mock:
                logger.debug("Initializing in-memory mongomock client.")
                _cached_client = mongomock.MongoClient()
            else:
                _cached_client = MongoClient(uri, serverSelectionTimeoutMS=3000)
            _cached_key = key
        return _cached_client


def reset_mongo_client() -> None:
    """Close and clear the cached MongoDB client (primarily for tests)."""
    global _cached_client, _cached_key
    with _client_lock:
        if _cached_client is not None:
            try:
                _cached_client.close()
            except Exception:  # pragma: no cover - defensive close
                pass
        _cached_client = None
        _cached_key = None


def to_json_safe(value: Any) -> Any:
    """Recursively convert MongoDB BSON types into JSON-serializable values."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json_safe(item) for item in value]
    return value


def _parse_object_id(mongo_id: str) -> ObjectId:
    try:
        return ObjectId(mongo_id)
    except (InvalidId, TypeError) as exc:
        raise ValueError(f"Invalid MongoDB ObjectId: {mongo_id!r}") from exc


class MongoStagingRepository:
    """Repository managing raw contact & address documents in MongoDB."""

    def get_collection(self) -> Collection:
        client = _get_client()
        db = client[settings.MONGO_DB]
        return db[settings.MONGO_COLLECTION]

    def ensure_indexes(self) -> None:
        """Create staging indexes for efficient pending-record polling."""
        collection = self.get_collection()
        collection.create_index([("pipeline_status", ASCENDING), ("created_at", ASCENDING)])

    def insert_incoming_entry(self, payload: dict[str, Any]) -> str:
        """Insert a new contact/address document into MongoDB with pending status."""
        if not isinstance(payload, dict):
            raise ValueError("Incoming payload must be a JSON object.")

        doc = dict(payload)
        doc.pop("_id", None)
        doc["pipeline_status"] = "pending"
        doc["created_at"] = datetime.now(timezone.utc)
        doc["processed_at"] = None
        doc["error_message"] = None

        result = self.get_collection().insert_one(doc)
        mongo_id = str(result.inserted_id)
        logger.info("Inserted incoming MongoDB entry %s", mongo_id)
        return mongo_id

    def get_entry(self, mongo_id: str) -> Optional[dict[str, Any]]:
        """Fetch a single staging document by its ObjectId string."""
        oid = _parse_object_id(mongo_id)
        doc = self.get_collection().find_one({"_id": oid})
        if doc is None:
            return None
        return self._serialize_doc(doc)

    def list_incoming_entries(
        self,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """List documents currently residing in the MongoDB staging collection."""
        query: dict[str, Any] = {}
        if status:
            query["pipeline_status"] = status
        cursor = (
            self.get_collection()
            .find(query)
            .sort("created_at", DESCENDING)
            .limit(limit)
        )
        return [self._serialize_doc(doc) for doc in cursor]

    def count_incoming_entries(self, status: Optional[str] = None) -> int:
        query: dict[str, Any] = {}
        if status:
            query["pipeline_status"] = status
        return int(self.get_collection().count_documents(query))

    def claim_next_pending(self) -> Optional[dict[str, Any]]:
        """Atomically claim the oldest pending document for transformation."""
        doc = self.get_collection().find_one_and_update(
            {"pipeline_status": "pending"},
            {
                "$set": {
                    "pipeline_status": "processing",
                    "processing_started_at": datetime.now(timezone.utc),
                }
            },
            sort=[("created_at", ASCENDING)],
            return_document=ReturnDocument.AFTER,
        )
        return doc

    def claim_by_id(self, mongo_id: str) -> Optional[dict[str, Any]]:
        """Atomically claim a specific pending document by its ObjectId string."""
        oid = _parse_object_id(mongo_id)
        doc = self.get_collection().find_one_and_update(
            {"_id": oid, "pipeline_status": "pending"},
            {
                "$set": {
                    "pipeline_status": "processing",
                    "processing_started_at": datetime.now(timezone.utc),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return doc

    def complete_shift(self, mongo_id: str, delete_from_mongo: bool = True) -> bool:
        """Finalize shift after PostgreSQL commit by removing or marking migrated."""
        oid = _parse_object_id(mongo_id)
        collection = self.get_collection()
        if delete_from_mongo:
            res = collection.delete_one({"_id": oid})
            return res.deleted_count > 0

        res = collection.update_one(
            {"_id": oid},
            {
                "$set": {
                    "pipeline_status": "migrated",
                    "processed_at": datetime.now(timezone.utc),
                    "error_message": None,
                }
            },
        )
        return res.matched_count > 0

    def mark_failed(self, mongo_id: str, error_message: str) -> None:
        """Record transformation/load failure on the MongoDB document."""
        oid = _parse_object_id(mongo_id)
        self.get_collection().update_one(
            {"_id": oid},
            {
                "$set": {
                    "pipeline_status": "failed",
                    "error_message": error_message[:2000],
                    "processed_at": datetime.now(timezone.utc),
                }
            },
        )

    def retry_failed(self) -> int:
        """Reset all failed staging documents back to pending so the pipeline retries them."""
        res = self.get_collection().update_many(
            {"pipeline_status": "failed"},
            {
                "$set": {
                    "pipeline_status": "pending",
                    "error_message": None,
                }
            },
        )
        return int(res.modified_count)

    def ping(self) -> tuple[bool, str]:
        """Return (is_healthy, detail_message) for MongoDB connectivity."""
        try:
            client = _get_client()
            if getattr(settings, "MONGO_USE_MOCK", False):
                return True, "mongomock (in-memory)"
            client.admin.command("ping")
            return True, "connected"
        except Exception as exc:
            return False, str(exc)

    @staticmethod
    def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
        serialized = to_json_safe(doc)
        if "_id" in serialized:
            serialized["id"] = serialized["_id"]
        return serialized
