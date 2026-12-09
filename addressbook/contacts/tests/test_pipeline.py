"""Integration tests for the automated MongoDB -> PostgreSQL shift pipeline."""
import threading
import time
from unittest.mock import MagicMock, patch

from bson import ObjectId
from django.test import TransactionTestCase, override_settings

from contacts.models import Address, Contact, PipelineRunLog
from contacts.mongo import MongoStagingRepository, reset_mongo_client
from contacts.pipeline import AddressPipelineService


@override_settings(MONGO_USE_MOCK=True, PIPELINE_SHIFT_DELETE_FROM_MONGO=True)
class PipelineTests(TransactionTestCase):
    def setUp(self) -> None:
        super().setUp()
        reset_mongo_client()
        self.repo = MongoStagingRepository()
        self.repo.get_collection().delete_many({})
        self.service = AddressPipelineService(repo=self.repo)

    def tearDown(self) -> None:
        reset_mongo_client()
        super().tearDown()

    def test_sweep_transforms_and_shifts_document_from_mongo_to_relational_db(self):
        mongo_id = self.repo.insert_incoming_entry(
            {
                "full_name": "Katherine Johnson",
                "email": "katherine@nasa.gov",
                "phone": "+1 757-555-0188",
                "company": "NASA Langley",
                "tags": ["aerospace", "vip"],
                "department": "Flight Research",
                "addresses": [
                    {
                        "label": "work",
                        "street_line1": "1 NASA Drive",
                        "city": "Hampton",
                        "state": "VA",
                        "postal_code": "23681",
                        "country": "United States",
                    }
                ],
            }
        )

        self.assertEqual(self.repo.count_incoming_entries(), 1)
        results = self.service.sweep_pending(detection_mode="test_sweep")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "success")
        self.assertTrue(results[0].shifted_from_mongo)

        # Document has been shifted out of MongoDB staging
        self.assertEqual(self.repo.count_incoming_entries(), 0)
        self.assertIsNone(self.repo.get_entry(mongo_id))

        # Structured relational records exist in Django ORM (PostgreSQL in prod)
        contact = Contact.objects.get(mongo_source_id=mongo_id)
        self.assertEqual(contact.full_name, "Katherine Johnson")
        self.assertEqual(contact.extra_metadata, {"department": "Flight Research"})
        self.assertEqual(list(contact.tags.values_list("name", flat=True)), ["aerospace", "vip"])

        addresses = list(contact.addresses.all())
        self.assertEqual(len(addresses), 1)
        self.assertEqual(addresses[0].city, "Hampton")
        self.assertTrue(addresses[0].is_primary)

        log = PipelineRunLog.objects.get(mongo_id=mongo_id)
        self.assertEqual(log.status, "success")
        self.assertEqual(log.addresses_created, 1)
        self.assertTrue(log.shifted_from_mongo)

    def test_invalid_document_is_marked_failed_and_can_be_retried(self):
        mongo_id = self.repo.insert_incoming_entry(
            {"full_name": "Incomplete Contact", "email": "incomplete@example.com"}
        )

        results = self.service.sweep_pending(detection_mode="test_sweep")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "failed")

        staged = self.repo.get_entry(mongo_id)
        self.assertIsNotNone(staged)
        self.assertEqual(staged["pipeline_status"], "failed")
        self.assertIn("at least one valid address", staged["error_message"])
        self.assertEqual(Contact.objects.count(), 0)
        self.assertEqual(PipelineRunLog.objects.filter(status="failed").count(), 1)

        # Fix the MongoDB document and retry
        self.repo.get_collection().update_one(
            {"_id": ObjectId(mongo_id)},
            {"$set": {"address": {"street": "42 Fix Ave", "city": "Austin", "state": "TX"}}},
        )
        reset_count = self.repo.retry_failed()
        self.assertEqual(reset_count, 1)

        retry_results = self.service.sweep_pending(detection_mode="test_retry")
        self.assertEqual(len(retry_results), 1)
        self.assertEqual(retry_results[0].status, "success")
        self.assertEqual(self.repo.count_incoming_entries(), 0)
        self.assertEqual(Address.objects.filter(city="Austin").count(), 1)

    def test_background_pipeline_detects_and_shifts_newly_inserted_entry(self):
        stop_event = threading.Event()
        worker = threading.Thread(
            target=self.service.run_forever,
            args=(stop_event, 0.05),
            daemon=True,
        )
        worker.start()
        try:
            mongo_id = self.repo.insert_incoming_entry(
                {
                    "full_name": "Margaret Hamilton",
                    "email": "margaret@apollo.org",
                    "street": "100 Charles St",
                    "city": "Cambridge",
                    "state": "MA",
                    "zip": "02142",
                }
            )

            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                if Contact.objects.filter(mongo_source_id=mongo_id).exists():
                    break
                time.sleep(0.05)

            self.assertTrue(Contact.objects.filter(mongo_source_id=mongo_id).exists())
            self.assertEqual(self.repo.count_incoming_entries(), 0)
        finally:
            stop_event.set()
            worker.join(timeout=2.0)

    def test_change_stream_listener_processes_insert_event(self):
        mongo_id = self.repo.insert_incoming_entry(
            {
                "full_name": "Tim Berners-Lee",
                "email": "timbl@w3.org",
                "address": {"street": "32 Vassar St", "city": "Cambridge", "state": "MA"},
            }
        )
        stop_event = threading.Event()

        def fake_try_next():
            stop_event.set()
            return {"operationType": "insert", "documentKey": {"_id": ObjectId(mongo_id)}}

        mock_stream = MagicMock()
        mock_stream.__enter__.return_value = mock_stream
        mock_stream.__exit__.return_value = False
        mock_stream.try_next.side_effect = fake_try_next

        with patch.object(self.repo, "get_collection") as mock_get_col:
            real_col = MongoStagingRepository().get_collection()
            mock_col = MagicMock(wraps=real_col)
            mock_col.watch.return_value = mock_stream
            mock_get_col.return_value = mock_col

            self.service._watch_change_stream(stop_event, sweep_interval=1.0)

        self.assertTrue(Contact.objects.filter(mongo_source_id=mongo_id).exists())
        log = PipelineRunLog.objects.get(mongo_id=mongo_id)
        self.assertEqual(log.detection_mode, "change_stream")
