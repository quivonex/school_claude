from django.test import TestCase

# Create your tests here.

from rest_framework.test import APIRequestFactory
from .views import PincodeLookupAPIView


class LocationLookupValidationTests(TestCase):
    def test_invalid_offset(self):
        request = APIRequestFactory().post('/state/pincode/', {'pincode': '41', 'offset': -1}, format='json')
        self.assertEqual(PincodeLookupAPIView.as_view()(request).status_code, 400)

    def test_short_locality(self):
        request = APIRequestFactory().post('/state/pincode/', {'query': 'a'}, format='json')
        self.assertEqual(PincodeLookupAPIView.as_view()(request).status_code, 400)
