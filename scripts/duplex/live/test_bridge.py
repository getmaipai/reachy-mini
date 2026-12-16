"""Cookie auth for the duplex handshake: the Cookie header, its Origin and the untouched token path."""
import os
import unittest


class BridgeTests(unittest.TestCase):
    def setUp(self):
        import bridge
        self.bridge = bridge
        self.saved = dict(os.environ)
        self.addCleanup(self.restore_env)
        for name in ('DUPLEX_URL', 'DUPLEX_HOST', 'DUPLEX_PORT', 'DUPLEX_TOKEN',
                     'DUPLEX_USER', 'DUPLEX_PASSWORD', 'DUPLEX_COOKIE'):
            os.environ.pop(name, None)

    def restore_env(self):
        os.environ.clear()
        os.environ.update(self.saved)

    def test_cookie_adds_the_header_and_the_origin_of_a_plain_socket(self):
        os.environ['DUPLEX_COOKIE'] = 'session=abc'
        os.environ['DUPLEX_URL'] = 'ws://example.com:8765/api/voice/duplex'
        headers = self.bridge.handshake_headers('ws://example.com:8765/api/voice/duplex')
        self.assertEqual(headers['Cookie'], 'session=abc')
        self.assertEqual(headers['Origin'], 'http://example.com:8765')

    def test_secure_socket_maps_to_an_https_origin(self):
        os.environ['DUPLEX_COOKIE'] = 'session=abc'
        os.environ['DUPLEX_URL'] = 'wss://home.example.com/api/voice/duplex'
        headers = self.bridge.handshake_headers('wss://home.example.com/api/voice/duplex')
        self.assertEqual(headers['Cookie'], 'session=abc')
        self.assertEqual(headers['Origin'], 'https://home.example.com')

    def test_cookie_value_is_not_printed(self):
        import io
        import contextlib
        os.environ['DUPLEX_COOKIE'] = 'session=topsecret'
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
            self.bridge.handshake_headers('ws://example.com:8765/api/voice/duplex')
        self.assertNotIn('topsecret', buffer.getvalue())

    def test_token_still_wins_and_needs_no_origin(self):
        os.environ['DUPLEX_TOKEN'] = 'abc'
        os.environ['DUPLEX_COOKIE'] = 'session=abc'
        headers = self.bridge.handshake_headers('ws://example.com:8765/api/voice/duplex')
        self.assertEqual(headers['Authorization'], 'Bearer abc')
        self.assertEqual(headers['Cookie'], 'session=abc')
        self.assertEqual(headers['Origin'], 'http://example.com:8765')

    def test_user_password_still_builds_basic_auth(self):
        os.environ['DUPLEX_USER'] = 'marlow'
        os.environ['DUPLEX_PASSWORD'] = 'nova'
        headers = self.bridge.handshake_headers('ws://example.com:8765/api/voice/duplex')
        self.assertTrue(headers['Authorization'].startswith('Basic '))
        self.assertNotIn('Cookie', headers)
        self.assertNotIn('Origin', headers)

    def test_without_a_cookie_only_authorization_is_sent(self):
        os.environ['DUPLEX_TOKEN'] = 'abc'
        headers = self.bridge.handshake_headers('ws://example.com:8765/api/voice/duplex')
        self.assertEqual(set(headers), {'Authorization'})

    def test_url_defaults_come_from_the_environment(self):
        os.environ['DUPLEX_HOST'] = 'example.com'
        os.environ['DUPLEX_PORT'] = '9000'
        self.assertEqual(self.bridge.duplex_url(), 'ws://example.com:9000/api/voice/duplex')


if __name__ == '__main__':
    unittest.main()