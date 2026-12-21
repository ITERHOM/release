import socket
import unittest
from unittest.mock import patch

from signing_url import signing_url


REPO = "ITERHOM/sample"


class SigningURLTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(signing_url(REPO, "public"), "https://github.com/" + REPO)
        for visibility in ("private", "internal", "", None, "unknown", "Public"):
            self.assertEqual(signing_url(REPO, visibility), "https://iterhom.com")
        for repo in ("other/sample", "ITERHOM/..", "ITERHOM/name\nother=value"):
            with self.assertRaises(ValueError):
                signing_url(repo, "public")

    @patch("signing_url.socket.getaddrinfo")
    def test_override(self, lookup):
        url = "https://product.example.org/downloads/v1.0/"
        lookup.return_value = [(0, 0, 0, "", ("1.1.1.1", 443))]
        for visibility in ("private", "public", "internal", ""):
            self.assertEqual(signing_url(REPO, visibility, url), url)
        lookup.return_value.append((0, 0, 0, "", ("fd00::1", 443)))
        with self.assertRaises(ValueError):
            signing_url(REPO, "public", url)
        lookup.side_effect = socket.gaierror()
        with self.assertRaises(ValueError):
            signing_url(REPO, "public", url)

    @patch("signing_url.socket.getaddrinfo")
    def test_rejected_inputs(self, lookup):
        for url in ("http://example.org", "https://user:pass@example.org", "https://127.0.0.1",
                    "https://[::1]", "https://localhost", "https://private.local",
                    "https://example.org:8443", "https://example.org/?token=test",
                    "https://example.org/#fragment", "https://example.org/%0a",
                    "https://example.org/../x", "https://example.org/\nfoo=bar",
                    "https://example.org/a b", "https://example.org/$(cmd)", " "):
            with self.subTest(url=url), self.assertRaises(ValueError):
                signing_url(REPO, "private", url)
        lookup.assert_not_called()
