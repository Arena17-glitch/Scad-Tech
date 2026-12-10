import json
import threading
import time
import uuid

from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from pymongo import MongoClient

from addressbook.models import Address, Contact, PipelineState, PipelineSyncLog, Tag
from addressbook.mongo import insert_incoming_record, list_incoming_records, retry_failed_record
from addressbook.pipeline.loader import shift_document_to_postgres
from addressbook.pipeline.transformer import TransformationError, transform_document
from addressbook.pipeline.worker import run_pending_sweep, watch_loop

TEST_MONGO_URI = 'mongodb://127.0.0.1:27017'
TEST_MONGO_DB = 'address_book_test_db'


class TransformerUnitTests(TestCase):
    def test_transforms_nested_multi_address_document(self):
        doc = {
            'contact': {
                'full_name': 'Ada Lovelace',
                'email': '  ADA@Analytical.IO ',
                'phone': '+44-20-5555-0100',
                'company': 'Analytical Engines',
                'tags': ['Math', 'VIP', 'math'],
            },
            'addresses': [
                {
                    'label': 'office',
                    'street_line1': '10 St James Square',
                    'city': 'London',
                    'postal_code': 'sw1y 4le',
                    'country': 'United Kingdom',
                    'is_primary': True,
                },
                {
                    'label': 'residential',
                    'street': '12 Savile Row',
                    'city': 'London',
                    'zip': 'W1S 3JN',
                    'country_code': 'GB',
                    'is_primary': False,
                },
            ],
            'metadata': {'source': 'unit_test'},
        }

        payload = transform_document(doc)
        self.assertEqual(payload.first_name, 'Ada')
        self.assertEqual(payload.last_name, 'Lovelace')
        self.assertEqual(payload.email, 'ada@analytical.io')
        self.assertEqual(payload.tags, ['math', 'vip'])
        self.assertEqual(payload.source, 'unit_test')
        self.assertEqual(len(payload.addresses), 2)
        self.assertEqual(payload.addresses[0].label, 'work')
        self.assertEqual(payload.addresses[0].country_code, 'GB')
        self.assertEqual(payload.addresses[0].postal_code, 'SW1Y 4LE')
        self.assertTrue(payload.addresses[0].is_primary)
        self.assertEqual(payload.addresses[1].label, 'home')
        self.assertFalse(payload.addresses[1].is_primary)

    def test_transforms_flat_legacy_document(self):
        doc = {
            'name': 'Linus Torvalds',
            'email': 'torvalds@example.org',
            'organization': 'Linux Foundation',
            'tags': 'kernel, open-source',
            'street': '548 Market St',
            'city': 'San Francisco',
            'state': 'CA',
            'zip_code': '94104',
            'country': 'USA',
        }

        payload = transform_document(doc)
        self.assertEqual(payload.first_name, 'Linus')
        self.assertEqual(payload.last_name, 'Torvalds')
        self.assertEqual(payload.company, 'Linux Foundation')
        self.assertEqual(payload.tags, ['kernel', 'open-source'])
        self.assertEqual(len(payload.addresses), 1)
        self.assertEqual(payload.addresses[0].country_code, 'US')
        self.assertEqual(payload.addresses[0].country_name, 'United States')
        self.assertTrue(payload.addresses[0].is_primary)

    def test_rejects_missing_city_or_name(self):
        with self.assertRaises(TransformationError):
            transform_document({'contact': {'full_name': 'Jane'}, 'address': {'street': '123 Main'}})

        with self.assertRaises(TransformationError):
            transform_document({'address': {'street': '123 Main', 'city': 'Austin'}})


class MongoPipelineIntegrationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mongo_client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=2000)
        cls.mongo_db = cls.mongo_client[TEST_MONGO_DB]

    @classmethod
    def tearDownClass(cls):
        cls.mongo_client.drop_database(TEST_MONGO_DB)
        cls.mongo_client.close()
        super().tearDownClass()

    def setUp(self):
        self.collection_name = f'intake_{uuid.uuid4().hex[:10]}'
        self.collection = self.mongo_db[self.collection_name]

    def tearDown(self):
        self.collection.drop()

    def test_sweep_shifts_document_from_mongo_to_relational_db(self):
        inserted = insert_incoming_record(
            {
                'contact': {
                    'full_name': 'Grace Hopper',
                    'email': 'grace@navy.mil',
                    'tags': ['cobol', 'pioneer'],
                },
                'address': {
                    'label': 'work',
                    'street_line1': '1400 Defense Pentagon',
                    'city': 'Arlington',
                    'state_province': 'VA',
                    'postal_code': '22202',
                    'country': 'United States',
                    'is_primary': True,
                },
            },
            collection=self.collection,
        )
        mongo_id = inserted['mongo_id']
        self.assertEqual(self.collection.count_documents({}), 1)

        summary = run_pending_sweep(shift_mode='delete', collection=self.collection)
        self.assertEqual(summary, {'processed': 1, 'shifted': 1, 'skipped': 0, 'failed': 0})

        # Shifted out of MongoDB
        self.assertEqual(self.collection.count_documents({}), 0)

        # Persisted cleanly in relational tables
        contact = Contact.objects.get(email='grace@navy.mil')
        self.assertEqual(contact.full_name, 'Grace Hopper')
        self.assertEqual(list(contact.tags.values_list('name', flat=True)), ['cobol', 'pioneer'])
        self.assertEqual(contact.addresses.count(), 1)
        addr = contact.addresses.first()
        self.assertEqual(addr.city, 'Arlington')
        self.assertEqual(addr.source_mongo_id, mongo_id)

        log = PipelineSyncLog.objects.get(mongo_id=mongo_id)
        self.assertEqual(log.status, PipelineSyncLog.Status.SHIFTED)
        self.assertEqual(log.addresses_created, 1)

    def test_second_address_with_same_email_merges_onto_existing_contact(self):
        insert_incoming_record(
            {
                'full_name': 'Alan Turing',
                'email': 'alan@bletchley.uk',
                'street': 'Bletchley Park',
                'city': 'Milton Keynes',
                'country': 'UK',
            },
            collection=self.collection,
        )
        run_pending_sweep(shift_mode='delete', collection=self.collection)

        insert_incoming_record(
            {
                'full_name': 'Alan Turing',
                'email': 'alan@bletchley.uk',
                'label': 'work',
                'street': 'King’s Parade',
                'city': 'Cambridge',
                'country': 'UK',
                'is_primary': False,
            },
            collection=self.collection,
        )
        run_pending_sweep(shift_mode='delete', collection=self.collection)

        self.assertEqual(Contact.objects.filter(email='alan@bletchley.uk').count(), 1)
        contact = Contact.objects.get(email='alan@bletchley.uk')
        self.assertEqual(contact.addresses.count(), 2)

    def test_idempotency_prevents_duplicate_address_rows(self):
        inserted = insert_incoming_record(
            {
                'full_name': 'Katherine Johnson',
                'email': 'katherine@nasa.gov',
                'street': '1 NASA Dr',
                'city': 'Hampton',
                'state': 'VA',
                'country': 'US',
            },
            collection=self.collection,
        )
        doc = self.collection.find_one({'_id': self.collection.find_one()['_id']})

        first_log = shift_document_to_postgres(doc, shift_mode='archive', collection=self.collection)
        second_log = shift_document_to_postgres(doc, shift_mode='archive', collection=self.collection)

        self.assertEqual(first_log.status, PipelineSyncLog.Status.SHIFTED)
        self.assertEqual(second_log.status, PipelineSyncLog.Status.SKIPPED)
        self.assertEqual(Address.objects.filter(source_mongo_id=inserted['mongo_id']).count(), 1)

    def test_invalid_document_marked_failed_and_can_be_retried(self):
        inserted = insert_incoming_record(
            {'contact': {'full_name': 'Broken Doc'}, 'address': {'street': '1 Main St'}},
            collection=self.collection,
        )
        summary = run_pending_sweep(collection=self.collection)
        self.assertEqual(summary['failed'], 1)

        docs = list_incoming_records(collection=self.collection)
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]['pipeline_status'], 'failed')
        self.assertIn('city', docs[0]['error_message'].lower())

        # Fix the document in MongoDB and retry
        from bson import ObjectId

        oid = ObjectId(inserted['mongo_id'])
        self.collection.update_one({'_id': oid}, {'$set': {'address.city': 'Boston'}})
        self.assertTrue(retry_failed_record(inserted['mongo_id'], collection=self.collection))

        summary2 = run_pending_sweep(shift_mode='delete', collection=self.collection)
        self.assertEqual(summary2['shifted'], 1)
        self.assertEqual(self.collection.count_documents({}), 0)
        self.assertTrue(Contact.objects.filter(full_name='Broken Doc').exists())

class WatchLoopThreadingTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mongo_client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=2000)
        cls.mongo_db = cls.mongo_client[TEST_MONGO_DB]

    @classmethod
    def tearDownClass(cls):
        cls.mongo_client.drop_database(TEST_MONGO_DB)
        cls.mongo_client.close()
        super().tearDownClass()

    def setUp(self):
        self.collection_name = f'watch_{uuid.uuid4().hex[:10]}'
        self.collection = self.mongo_db[self.collection_name]

    def tearDown(self):
        self.collection.drop()
        connections.close_all()

    def test_automated_watch_loop_detects_external_mongo_insert(self):
        with override_settings(
            MONGO_URI=TEST_MONGO_URI,
            MONGO_DB_NAME=TEST_MONGO_DB,
            MONGO_COLLECTION_NAME=self.collection_name,
            PIPELINE_POLL_INTERVAL=0.1,
            PIPELINE_SHIFT_MODE='delete',
        ):
            stop_event = threading.Event()
            t = threading.Thread(
                target=watch_loop,
                args=(stop_event, 0.1, 10, 'delete'),
                daemon=True,
            )
            t.start()
            try:
                # Direct insert into MongoDB without pipeline_status
                self.collection.insert_one({
                    'full_name': 'Margaret Hamilton',
                    'email': 'margaret@mit.edu',
                    'street': '77 Massachusetts Ave',
                    'city': 'Cambridge',
                    'state': 'MA',
                    'zip': '02139',
                    'country': 'USA',
                })

                deadline = time.time() + 5.0
                while time.time() < deadline:
                    if Contact.objects.filter(email='margaret@mit.edu').exists():
                        break
                    time.sleep(0.1)

                self.assertTrue(Contact.objects.filter(email='margaret@mit.edu').exists())
                self.assertEqual(self.collection.count_documents({}), 0)
            finally:
                stop_event.set()
                t.join(timeout=3.0)

    def test_management_command_run_pipeline_once(self):
        with override_settings(
            MONGO_URI=TEST_MONGO_URI,
            MONGO_DB_NAME=TEST_MONGO_DB,
            MONGO_COLLECTION_NAME=self.collection_name,
            PIPELINE_SHIFT_MODE='delete',
        ):
            insert_incoming_record(
                {
                    'full_name': 'Tim Berners-Lee',
                    'email': 'tbl@w3.org',
                    'street': '32 Vassar St',
                    'city': 'Cambridge',
                    'state': 'MA',
                    'country': 'US',
                },
                collection=self.collection,
            )
            call_command('run_pipeline', '--once')
            self.assertTrue(Contact.objects.filter(email='tbl@w3.org').exists())
            self.assertEqual(self.collection.count_documents({}), 0)


class ChangeStreamUnitTests(TestCase):
    def test_watch_loop_handles_change_stream_insert_and_persists_resume_token(self):
        stop_event = threading.Event()
        fake_doc = {
            '_id': '660000000000000000000001',
            'contact': {'full_name': 'Hedy Lamarr', 'email': 'hedy@signal.org'},
            'address': {'street': '100 Frequency Blvd', 'city': 'Vienna', 'country': 'AT'},
            'pipeline_status': 'pending',
        }

        class FakeStream:
            def __init__(self):
                self._events = [{'documentKey': {'_id': fake_doc['_id']}}]
                self.resume_token = {'_data': 'token-123'}

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def try_next(self):
                if self._events:
                    return self._events.pop(0)
                stop_event.set()
                return None

        fake_collection = MagicMock()
        fake_collection.find_one_and_update.side_effect = [None, fake_doc]
        fake_collection.watch.return_value = FakeStream()

        with patch('addressbook.pipeline.worker.get_intake_collection', return_value=fake_collection), \
             patch('addressbook.pipeline.worker.ensure_mongo_indexes'):
            watch_loop(stop_event=stop_event, poll_interval=0.05, batch_size=10, shift_mode='delete')

        self.assertTrue(Contact.objects.filter(email='hedy@signal.org').exists())
        fake_collection.delete_one.assert_called_once_with({'_id': fake_doc['_id']})
        state = PipelineState.objects.get(key='change_stream_resume_token')
        self.assertEqual(state.value, {'_data': 'token-123'})


class ApiTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mongo_client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=2000)
        cls.mongo_db = cls.mongo_client[TEST_MONGO_DB]

    @classmethod
    def tearDownClass(cls):
        cls.mongo_client.drop_database(TEST_MONGO_DB)
        cls.mongo_client.close()
        super().tearDownClass()

    def setUp(self):
        self.client = Client()
        self.collection_name = f'api_intake_{uuid.uuid4().hex[:10]}'
        self.collection = self.mongo_db[self.collection_name]

    def tearDown(self):
        self.collection.drop()

    def test_end_to_end_api_intake_trigger_search_and_delete(self):
        with override_settings(
            MONGO_URI=TEST_MONGO_URI,
            MONGO_DB_NAME=TEST_MONGO_DB,
            MONGO_COLLECTION_NAME=self.collection_name,
            PIPELINE_SHIFT_MODE='delete',
        ):
            # 1. API root loads without templates
            resp = self.client.get('/')
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'application/json')
            self.assertIn('endpoints', resp.json())

            # 2. Intake endpoint stores in MongoDB only
            intake_resp = self.client.post(
                '/api/intake/',
                data=json.dumps({
                    'contact': {
                        'full_name': 'Radia Perlman',
                        'email': 'radia@stp.org',
                        'tags': ['networking'],
                    },
                    'address': {
                        'label': 'work',
                        'street_line1': '100 Network Way',
                        'city': 'Seattle',
                        'state': 'WA',
                        'postal_code': '98101',
                        'country': 'US',
                    },
                }),
                content_type='application/json',
            )
            self.assertEqual(intake_resp.status_code, 201)
            self.assertEqual(Contact.objects.count(), 0)
            self.assertEqual(self.collection.count_documents({}), 1)

            # 3. Trigger pipeline shifts MongoDB -> relational DB
            trig_resp = self.client.post('/api/pipeline/trigger/')
            self.assertEqual(trig_resp.status_code, 200)
            self.assertEqual(trig_resp.json()['summary']['shifted'], 1)
            self.assertEqual(self.collection.count_documents({}), 0)

            # 4. Contacts API returns structured record & supports search
            contacts_resp = self.client.get('/api/contacts/?q=Seattle&tag=networking')
            self.assertEqual(contacts_resp.status_code, 200)
            contacts = contacts_resp.json()['contacts']
            self.assertEqual(len(contacts), 1)
            self.assertEqual(contacts[0]['full_name'], 'Radia Perlman')
            self.assertEqual(contacts[0]['addresses'][0]['city'], 'Seattle')

            # 5. Stage extra address for existing contact & trigger
            contact_id = contacts[0]['id']
            extra_resp = self.client.post(
                f'/api/contacts/{contact_id}/addresses/',
                data=json.dumps({
                    'label': 'home',
                    'street_line1': '200 Pine St',
                    'city': 'Bellevue',
                    'state': 'WA',
                    'country': 'US',
                }),
                content_type='application/json',
            )
            self.assertEqual(extra_resp.status_code, 201)
            self.client.post('/api/pipeline/trigger/')
            detail = self.client.get(f'/api/contacts/{contact_id}/').json()['contact']
            self.assertEqual(len(detail['addresses']), 2)

            # 6. Pipeline status endpoint
            status_resp = self.client.get('/api/pipeline/status/')
            self.assertEqual(status_resp.status_code, 200)
            self.assertEqual(status_resp.json()['postgres']['contacts_count'], 1)
            self.assertEqual(status_resp.json()['postgres']['addresses_count'], 2)

            # 7. Delete contact
            del_resp = self.client.delete(f'/api/contacts/{contact_id}/')
            self.assertEqual(del_resp.status_code, 200)
            self.assertEqual(Contact.objects.count(), 0)
