"""Check the public backend liveness route without a database."""

from django.test import SimpleTestCase
from django.urls import reverse


class LivenessTests(SimpleTestCase):
    def test_liveness_responds_without_authentication_or_database(self):
        response = self.client.get(reverse('backend-live'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_liveness_rejects_html_only_requests(self):
        response = self.client.get(reverse('backend-live'), HTTP_ACCEPT='text/html')

        self.assertEqual(response.status_code, 406)
        self.assertEqual(response['Content-Type'], 'application/json')
