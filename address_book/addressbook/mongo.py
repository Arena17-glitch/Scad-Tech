from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from pymongo import ASCENDING, MongoClient, ReturnDocument


@lru_cache(maxsize=4)
def _get_client(uri: str) -> MongoClient:
    return MongoClient(uri, serverSelectionTimeoutMS=3000)


def get_intake_collection():
    """Return the configured MongoDB collection used for incoming documents."""
    client = _get_client(settings.MONGO_URI)
    db = client[settings.MONGO_DB_NAME]
    collection = db[settings.MONGO_COLLECTION_NAME]
    return collection


def ensure_mongo_indexes(collection=None) -> None:
    """Create indexes for fast pending-document polling."""
    col = collection if collection is not None else get_intake_collection()
    col.create_index([('pipeline_status', ASCENDING), ('created_at', ASCENDING)])


def serialize_mongo_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert BSON types (ObjectId, datetime) into JSON-serializable primitives."""
    def _convert(value: Any) -> Any:
        if isinstance(value, ObjectId):
            return str(value)
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, dict):
            return {k: _convert(v) for k, v in value.items()}
        if isinstance(value, list):
            return [_convert(item) for item in value]
        return value

    return _convert(doc)


def insert_incoming_record(payload: dict[str, Any], collection=None) -> dict[str, Any]:
    """Store an incoming contact & address document in MongoDB with pending status."""
    col = collection if collection is not None else get_intake_collection()
    doc = dict(payload)
    doc.setdefault('pipeline_status', 'pending')
    doc.setdefault('created_at', datetime.now(timezone.utc))
    doc.setdefault('processed_at', None)
    doc.setdefault('error_message', None)
    result = col.insert_one(doc)
    doc['_id'] = result.inserted_id
    return {
        'mongo_id': str(result.inserted_id),
        'document': serialize_mongo_doc(doc),
    }


def list_incoming_records(status: str | None = None, limit: int = 50, collection=None) -> list[dict[str, Any]]:
    """List documents currently residing in the MongoDB intake collection."""
    col = collection if collection is not None else get_intake_collection()
    query: dict[str, Any] = {}
    if status:
        query['pipeline_status'] = status
    cursor = col.find(query).sort('created_at', -1).limit(limit)
    return [serialize_mongo_doc(doc) for doc in cursor]


def get_intake_counts(collection=None) -> dict[str, int]:
    """Return counts grouped by pipeline_status for documents in MongoDB."""
    col = collection if collection is not None else get_intake_collection()
    counts = {'pending': 0, 'processing': 0, 'failed': 0, 'shifted': 0, 'total': 0}
    for row in col.aggregate([
        {'$group': {'_id': {'$ifNull': ['$pipeline_status', 'pending']}, 'count': {'$sum': 1}}},
    ]):
        key = row['_id']
        if key in counts:
            counts[key] = row['count']
        counts['total'] += row['count']
    return counts


def claim_document_by_id(doc_id: Any, collection=None) -> dict[str, Any] | None:
    """Atomically claim a specific pending/new MongoDB document for processing.

    Documents inserted directly into MongoDB without a `pipeline_status` field are
    also treated as pending so external inserts trigger the pipeline seamlessly.
    """
    col = collection if collection is not None else get_intake_collection()
    return col.find_one_and_update(
        {
            '_id': doc_id,
            '$or': [
                {'pipeline_status': 'pending'},
                {'pipeline_status': {'$exists': False}},
            ],
        },
        {'$set': {'pipeline_status': 'processing'}},
        return_document=ReturnDocument.AFTER,
    )


def claim_next_pending_batch(batch_size: int = 50, collection=None) -> list[dict[str, Any]]:
    """Atomically claim up to `batch_size` pending documents from MongoDB."""
    col = collection if collection is not None else get_intake_collection()
    claimed: list[dict[str, Any]] = []
    for _ in range(batch_size):
        doc = col.find_one_and_update(
            {
                '$or': [
                    {'pipeline_status': 'pending'},
                    {'pipeline_status': {'$exists': False}},
                ],
            },
            {'$set': {'pipeline_status': 'processing'}},
            sort=[('created_at', ASCENDING), ('_id', ASCENDING)],
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            break
        claimed.append(doc)
    return claimed


def mark_shifted(doc_id: Any, shift_mode: str = 'delete', collection=None) -> None:
    """Shift a successfully processed document out of MongoDB (delete or archive)."""
    col = collection if collection is not None else get_intake_collection()
    if shift_mode == 'archive':
        col.update_one(
            {'_id': doc_id},
            {
                '$set': {
                    'pipeline_status': 'shifted',
                    'processed_at': datetime.now(timezone.utc),
                    'error_message': None,
                }
            },
        )
    else:
        col.delete_one({'_id': doc_id})


def mark_failed(doc_id: Any, error_message: str, collection=None) -> None:
    """Mark a MongoDB document as failed so it can be inspected or retried."""
    col = collection if collection is not None else get_intake_collection()
    col.update_one(
        {'_id': doc_id},
        {
            '$set': {
                'pipeline_status': 'failed',
                'error_message': error_message,
                'processed_at': datetime.now(timezone.utc),
            }
        },
    )


def retry_failed_record(mongo_id_str: str, collection=None) -> bool:
    """Reset a failed MongoDB document back to pending status."""
    col = collection if collection is not None else get_intake_collection()
    try:
        oid = ObjectId(mongo_id_str)
    except InvalidId:
        return False
    res = col.update_one(
        {'_id': oid, 'pipeline_status': 'failed'},
        {'$set': {'pipeline_status': 'pending', 'error_message': None, 'processed_at': None}},
    )
    return res.matched_count > 0

