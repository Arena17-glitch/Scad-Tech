"""Unit tests for MongoDB document -> relational model transformation."""
from bson import ObjectId
from django.test import SimpleTestCase

from contacts.transformer import TransformationError, transform_mongo_document


class TransformerTests(SimpleTestCase):
    def test_transforms_nested_addresses_and_preserves_extra_metadata(self):
        oid = ObjectId()
        doc = {
            "_id": oid,
            "full_name": "Ada Lovelace",
            "email": "ada@analytical.org",
            "phone": "+44 20 7946 0958",
            "company": "Analytical Engine Ltd",
            "tags": ["VIP", "Engineering", "vip"],
            "github": "ada-lovelace",
            "addresses": [
                {
                    "label": "office",
                    "street_line1": "10 St James's Square",
                    "street_line2": "Suite 4B",
                    "city": "London",
                    "state": "Greater London",
                    "postal_code": "SW1Y 4LB",
                    "country": "United Kingdom",
                },
                {
                    "label": "home",
                    "street": "12 Horsley Towers",
                    "city": "East Horsley",
                    "postal_code": "KT24 6DU",
                    "country": "United Kingdom",
                    "is_primary": True,
                },
            ],
        }

        result = transform_mongo_document(doc)
        self.assertEqual(result.mongo_source_id, str(oid))
        self.assertEqual(result.first_name, "Ada")
        self.assertEqual(result.last_name, "Lovelace")
        self.assertEqual(result.full_name, "Ada Lovelace")
        self.assertEqual(result.tags, ["vip", "engineering"])
        self.assertEqual(result.extra_metadata, {"github": "ada-lovelace"})
        self.assertEqual(len(result.addresses), 2)
        self.assertEqual(result.addresses[0].label, "work")
        self.assertFalse(result.addresses[0].is_primary)
        self.assertTrue(result.addresses[1].is_primary)

    def test_transforms_nested_name_and_single_address_object(self):
        doc = {
            "_id": ObjectId(),
            "name": {"first": "Grace", "last": "Hopper"},
            "email": "grace@navy.mil",
            "address": {
                "type": "residence",
                "street": "1400 Defense Pentagon",
                "city": "Arlington",
                "state": "VA",
                "zip": "22202",
            },
        }

        result = transform_mongo_document(doc)
        self.assertEqual(result.full_name, "Grace Hopper")
        self.assertEqual(result.first_name, "Grace")
        self.assertEqual(result.last_name, "Hopper")
        self.assertEqual(len(result.addresses), 1)
        self.assertEqual(result.addresses[0].label, "home")
        self.assertEqual(result.addresses[0].postal_code, "22202")
        self.assertTrue(result.addresses[0].is_primary)

    def test_transforms_flat_address_and_csv_tags(self):
        doc = {
            "_id": ObjectId(),
            "first_name": "Alan",
            "last_name": "Turing",
            "tags": "crypto, mathematics, crypto",
            "street": "Sherwood Drive",
            "city": "Milton Keynes",
            "postcode": "MK3 6EB",
            "country": "United Kingdom",
        }

        result = transform_mongo_document(doc)
        self.assertEqual(result.full_name, "Alan Turing")
        self.assertEqual(result.tags, ["crypto", "mathematics"])
        self.assertEqual(len(result.addresses), 1)
        self.assertEqual(result.addresses[0].street_line1, "Sherwood Drive")
        self.assertEqual(result.addresses[0].city, "Milton Keynes")
        self.assertEqual(result.addresses[0].postal_code, "MK3 6EB")

    def test_raises_on_missing_address(self):
        with self.assertRaises(TransformationError):
            transform_mongo_document({"_id": ObjectId(), "full_name": "No Address"})

    def test_raises_on_missing_identity(self):
        with self.assertRaises(TransformationError):
            transform_mongo_document(
                {"_id": ObjectId(), "street": "1 Main St", "city": "Boston"}
            )
