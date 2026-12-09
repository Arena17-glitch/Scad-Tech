"""Tests for Django web views and JSON API endpoints."""
import json

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from contacts.models import Address, Contact
from contacts.mongo import MongoStagingRepository, reset_mongo_client


@override_settings(MONGO_USE_MOCK=True, PIPELINE_SHIFT_DELETE_FROM_MONGO=True)
class ViewsAndApiTests(TestCase):
    def setUp(self) -> None:
        super().setUp()
        reset_mongo_client()
        self.repo = MongoStagingRepository()
        self.repo.get_collection().delete_many({})
        self.client = Client()

    def tearDown(self) -> None:
        reset_mongo_client()
        super().tearDown()

    def test_api_ingest_trigger_and_query_flow(self):
        # 1. Post new incoming contact/address to MongoDB via API
        ingest_resp = self.client.post(
            reverse("contacts:api_incoming"),
            data=json.dumps(
                {
                    "full_name": "Dorothy Vaughan",
                    "email": "dorothy@nasa.gov",
                    "tags": ["fortran", "west-computing"],
                    "addresses": [
                        {
                            "label": "work",
                            "street_line1": "100 Langley Blvd",
                            "city": "Hampton",
                            "state": "VA",
                            "postal_code": "23665",
                        }
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(ingest_resp.status_code, 201)
        mongo_id = ingest_resp.json()["mongo_id"]

        # Verify present in MongoDB staging before pipeline runs
        staging_resp = self.client.get(reverse("contacts:api_incoming"))
        self.assertEqual(staging_resp.status_code, 200)
        self.assertEqual(staging_resp.json()["count"], 1)

        # 2. Trigger pipeline shift
        trigger_resp = self.client.post(reverse("contacts:api_pipeline_trigger"))
        self.assertEqual(trigger_resp.status_code, 200)
        self.assertEqual(trigger_resp.json()["succeeded"], 1)

        # Verify removed from MongoDB staging and available in PostgreSQL API
        staging_after = self.client.get(reverse("contacts:api_incoming")).json()
        self.assertEqual(staging_after["count"], 0)

        contacts_resp = self.client.get(reverse("contacts:api_contacts"), {"city": "Hampton"})
        self.assertEqual(contacts_resp.status_code, 200)
        data = contacts_resp.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["mongo_source_id"], mongo_id)
        self.assertEqual(data["results"][0]["addresses"][0]["city"], "Hampton")

    def test_dashboard_form_submission_and_contact_crud(self):
        resp = self.client.post(
            reverse("contacts:dashboard"),
            data={
                "submission_mode": "structured",
                "full_name": "Mary Jackson",
                "email": "mary@nasa.gov",
                "phone": "+1 757-555-0190",
                "company": "NASA",
                "tags": "engineering, aerodynamics",
                "notes": "First Black female engineer at NASA",
                "addr_label": ["home"],
                "addr_street1": ["200 College St"],
                "addr_street2": [""],
                "addr_city": ["Hampton"],
                "addr_state": ["VA"],
                "addr_postal": ["23668"],
                "addr_country": ["United States"],
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.repo.count_incoming_entries(), 1)

        # Run pipeline via UI endpoint
        sweep_resp = self.client.post(reverse("contacts:trigger_pipeline"), follow=True)
        self.assertEqual(sweep_resp.status_code, 200)
        self.assertEqual(Contact.objects.count(), 1)
        self.assertEqual(Address.objects.count(), 1)

        contact = Contact.objects.first()
        detail_resp = self.client.get(reverse("contacts:contact_detail", args=[contact.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Mary Jackson")

        edit_resp = self.client.post(
            reverse("contacts:contact_edit", args=[contact.pk]),
            data={
                "first_name": "Mary",
                "last_name": "Jackson",
                "full_name": "Mary W. Jackson",
                "email": "mary@nasa.gov",
                "phone": "+1 757-555-0190",
                "company": "NASA Langley",
                "tags": "aerospace",
                "notes": "Updated notes",
            },
            follow=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        contact.refresh_from_db()
        self.assertEqual(contact.full_name, "Mary W. Jackson")

        health_resp = self.client.get(reverse("contacts:api_health"))
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.json()["status"], "ok")
