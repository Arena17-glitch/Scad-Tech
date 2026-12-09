"""Management command to seed sample contact/address documents into MongoDB."""
from django.core.management.base import BaseCommand

from contacts.mongo import MongoStagingRepository

SAMPLE_DOCUMENTS = [
    {
        "full_name": "Ada Lovelace",
        "email": "ada@analytical.org",
        "phone": "+44 20 7946 0958",
        "company": "Analytical Engine Labs",
        "tags": ["vip", "engineering", "pioneer"],
        "source": "seed_script",
        "github": "ada-lovelace",
        "addresses": [
            {
                "label": "Work",
                "street_line1": "10 St James's Square",
                "street_line2": "Suite 4B",
                "city": "London",
                "state": "Greater London",
                "postal_code": "SW1Y 4LB",
                "country": "United Kingdom",
                "is_primary": True,
            },
            {
                "label": "Home",
                "street_line1": "12 Horsley Towers",
                "city": "East Horsley",
                "state": "Surrey",
                "postal_code": "KT24 6DU",
                "country": "United Kingdom",
                "is_primary": False,
            },
        ],
    },
    {
        "name": {"first": "Grace", "last": "Hopper"},
        "email": "grace.hopper@navy.mil",
        "phone": "+1 202-555-0142",
        "company": "COBOL Systems",
        "tags": ["compiler", "leadership"],
        "source": "partner_webhook",
        "address": {
            "type": "office",
            "street": "1400 Defense Pentagon",
            "city": "Arlington",
            "state": "VA",
            "zip": "22202",
            "country": "United States",
        },
    },
    {
        "first_name": "Alan",
        "last_name": "Turing",
        "email": "alan.turing@bletchley.ac.uk",
        "phone": "+44 1908 640404",
        "company": "Hut 8 Research",
        "tags": "crypto,mathematics",
        "source": "legacy_csv_import",
        "street": "Sherwood Drive",
        "city": "Milton Keynes",
        "postal_code": "MK3 6EB",
        "country": "United Kingdom",
    },
]


class Command(BaseCommand):
    help = "Insert sample semi-structured contact and address documents into MongoDB."

    def handle(self, *args, **options) -> None:
        repo = MongoStagingRepository()
        inserted_ids = []
        for doc in SAMPLE_DOCUMENTS:
            inserted_ids.append(repo.insert_incoming_entry(doc))

        self.stdout.write(
            self.style.SUCCESS(
                f"Inserted {len(inserted_ids)} sample documents into MongoDB: {', '.join(inserted_ids)}"
            )
        )
