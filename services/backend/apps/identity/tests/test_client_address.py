"""Verify that account limits do not trust forged forwarding headers."""

from ipaddress import ip_address

from allauth.core.internal.ratelimit import get_ip
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.identity.adapters import AccountAdapter


class ClientAddressTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.adapter = AccountAdapter()

    @override_settings(TRUSTED_PROXY_IPS=frozenset({ip_address('192.0.2.10')}))
    def test_direct_client_header_cannot_change_limit_address(self):
        request = self.factory.get(
            '/', REMOTE_ADDR='198.51.100.7',
            HTTP_X_FORWARDED_FOR='203.0.113.99',
        )
        self.assertEqual(self.adapter.get_client_ip(request), '198.51.100.7')
        self.assertEqual(get_ip(request), '198.51.100.7')

    @override_settings(TRUSTED_PROXY_IPS=frozenset({ip_address('192.0.2.10')}))
    def test_trusted_proxy_uses_address_it_appended(self):
        request = self.factory.get(
            '/', REMOTE_ADDR='192.0.2.10',
            HTTP_X_FORWARDED_FOR='203.0.113.99, 198.51.100.7',
        )
        self.assertEqual(get_ip(request), '198.51.100.7')

    @override_settings(TRUSTED_PROXY_IPS=frozenset({
        ip_address('192.0.2.10'), ip_address('192.0.2.11'),
    }))
    def test_multiple_trusted_proxies_select_nearest_untrusted_hop(self):
        request = self.factory.get(
            '/', REMOTE_ADDR='192.0.2.11',
            HTTP_X_FORWARDED_FOR='203.0.113.99, 198.51.100.7, 192.0.2.10',
        )
        self.assertEqual(get_ip(request), '198.51.100.7')

    @override_settings(TRUSTED_PROXY_IPS=frozenset({ip_address('192.0.2.10')}))
    def test_missing_or_invalid_forwarded_address_fails_closed(self):
        missing = self.factory.get('/', REMOTE_ADDR='192.0.2.10')
        invalid = self.factory.get(
            '/', REMOTE_ADDR='192.0.2.10', HTTP_X_FORWARDED_FOR='unknown',
        )
        for request in (missing, invalid):
            with self.subTest(request=request):
                with self.assertRaises(PermissionDenied):
                    get_ip(request)

    @override_settings(TRUSTED_PROXY_IPS=frozenset({ip_address('192.0.2.10')}))
    def test_all_trusted_hops_cannot_supply_a_client_address(self):
        request = self.factory.get(
            '/', REMOTE_ADDR='192.0.2.10',
            HTTP_X_FORWARDED_FOR='192.0.2.10',
        )
        with self.assertRaises(PermissionDenied):
            get_ip(request)
