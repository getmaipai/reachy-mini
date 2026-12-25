"""Pairing against a local stand-in for Home: the code, the approval wait, the redeem cookie."""
import contextlib
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path


class FakeHub(http.server.BaseHTTPRequestHandler):
    """A scripted stand-in for the three Home endpoints pair.py calls."""

    code_status = 200
    poll_responses = [{'status': 'approved', 'device_token': 'tok-123'}]
    redeem_status = 200
    cookie_value = 'hub-session'
    code_body_seen = None
    origin_seen = None
    poll_tokens_seen = []
    redeem_body_seen = None
    polls = 0

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        pass

    def _send_json(self, status, body, headers=None):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    @classmethod
    def send_json(cls, handler, status, body, headers=None):
        """One JSON answer, callable from the class-level script tables."""
        return handler._send_json(status, body, headers)

    def do_POST(self):  # noqa: N802 - stdlib handler name
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
        hub = type(self)
        hub.origin_seen = self.headers.get('Origin')
        if self.path == '/api/auth/quick-connect/code':
            hub.code_body_seen = body
            if hub.code_status != 200:
                self._send_json(hub.code_status, {'error': 'hub is busy'})
            else:
                self._send_json(200, {'code': 'AB12CD', 'poll_token': 'poll-1'})
        elif self.path == '/api/auth/devices/redeem':
            hub.redeem_body_seen = body
            if hub.redeem_status != 200:
                self._send_json(hub.redeem_status, {'error': 'token refused'})
            else:
                self._send_json(200, {'success': True},
                                {'Set-Cookie': f'session={hub.cookie_value}; Path=/; HttpOnly'})
        else:
            self._send_json(404, {'error': 'not found'})

    def do_GET(self):  # noqa: N802 - stdlib handler name
        hub = type(self)
        from urllib.parse import parse_qs, urlparse
        query = parse_qs(urlparse(self.path).query)
        hub.poll_tokens_seen.append(query.get('poll_token', [''])[0])
        hub.polls += 1
        responses = hub.poll_responses
        self._send_json(200, responses[hub.polls - 1] if hub.polls < len(responses) else responses[-1])


class PairTests(unittest.TestCase):
    def setUp(self):
        import home_pair as pair
        self.pair = pair
        self.saved = dict(os.environ)
        self.addCleanup(self.restore_env)
        os.environ.pop('HOME_URL', None)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'home'
        self.home.mkdir()
        os.environ['HOME'] = str(self.home)
        os.environ.pop('XDG_CONFIG_HOME', None)
        FakeHub.code_status = 200
        FakeHub.redeem_status = 200
        FakeHub.cookie_value = 'hub-session'
        FakeHub.poll_responses = [{'status': 'approved', 'device_token': 'tok-123'}]
        FakeHub.code_body_seen = None
        FakeHub.origin_seen = None
        FakeHub.poll_tokens_seen = []
        FakeHub.redeem_body_seen = None
        FakeHub.polls = 0
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeHub)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        # Cleanups run last in first, so stop the loop before joining its thread.
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'
        os.environ['HOME_URL'] = self.base

    def restore_env(self):
        os.environ.clear()
        os.environ.update(self.saved)

    def test_home_url_comes_from_the_environment(self):
        self.assertEqual(self.pair.home_url(), self.base)

    def test_settings_come_from_the_kit_env_file_when_not_exported(self):
        os.environ.pop('HOME_URL')
        env = self.home / 'agent.env'
        env.write_text('AGENT_HOME_URL=https://192.0.2.20:3000\n')
        self.pair.AGENT_ENV, saved = env, self.pair.AGENT_ENV
        self.addCleanup(setattr, self.pair, 'AGENT_ENV', saved)
        self.assertEqual(self.pair.home_url(), 'https://192.0.2.20:3000')

    def test_no_home_certificate_means_the_normal_trust_store(self):
        os.environ.pop('AGENT_HOME_CA', None)
        self.assertIsNone(self.pair.ssl_context())

    def test_the_home_certificate_is_checked_but_not_in_strict_mode(self):
        import ssl
        bundle = ssl.get_default_verify_paths().cafile or '/etc/ssl/cert.pem'
        os.environ['AGENT_HOME_CA'] = bundle
        context = self.pair.ssl_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertFalse(context.verify_flags & ssl.VERIFY_X509_STRICT)

    def test_a_missing_home_certificate_says_what_to_do(self):
        os.environ['AGENT_HOME_CA'] = str(self.home / 'no.crt')
        with self.assertRaises(RuntimeError) as caught:
            self.pair.ssl_context()
        self.assertIn('AGENT_HOME_CA', str(caught.exception))

    def test_missing_home_url_says_what_to_set(self):
        os.environ.pop('HOME_URL')
        with self.assertRaises(RuntimeError) as caught:
            self.pair.home_url()
        self.assertIn('HOME_URL', str(caught.exception))

    def test_request_code_sends_the_robot_label_and_kind(self):
        issued = self.pair.request_code(self.base)
        self.assertEqual(issued, {'code': 'AB12CD', 'poll_token': 'poll-1'})
        self.assertEqual(FakeHub.code_body_seen,
                         {'label': 'Reachy', 'kind': 'robot', 'capabilities': ['mic', 'speaker', 'camera']})

    def test_request_code_says_the_route_and_status_and_never_echoes_the_body(self):
        FakeHub.code_status = 503
        with self.assertRaises(RuntimeError) as caught:
            self.pair.request_code(self.base)
        self.assertIn('503', str(caught.exception))
        self.assertIn('quick-connect/code', str(caught.exception))
        self.assertIn('retry', str(caught.exception))
        self.assertNotIn('hub is busy', str(caught.exception))
        self.assertTrue(self.pair.unreachable(str(caught.exception)))

    def test_post_carries_the_origin_of_home(self):
        self.pair.request_code(self.base)
        self.assertEqual(FakeHub.origin_seen, self.base)

    def test_wait_for_approval_walks_pending_then_approved(self):
        FakeHub.poll_responses = [{'status': 'pending'}, {'status': 'pending'},
                                  {'status': 'approved', 'device_token': 'tok-9'}]
        sleeps = []
        token = self.pair.wait_for_approval(self.base, 'poll-1', sleeps.append)
        self.assertEqual(token, 'tok-9')
        self.assertEqual(sleeps, [self.pair.POLL_INTERVAL_S, self.pair.POLL_INTERVAL_S])
        self.assertEqual(FakeHub.poll_tokens_seen, ['poll-1'] * 3)

    def test_wait_for_approval_reports_an_expired_code(self):
        FakeHub.poll_responses = [{'status': 'expired'}]
        with self.assertRaises(RuntimeError) as caught:
            self.pair.wait_for_approval(self.base, 'poll-1', lambda seconds: None)
        self.assertIn('expired', str(caught.exception))

    def test_wait_for_approval_stops_at_the_timeout(self):
        FakeHub.poll_responses = [{'status': 'pending'}]
        clock = Clock()
        with self.assertRaises(RuntimeError) as caught:
            self.pair.wait_for_approval(self.base, 'poll-1', clock.sleep, timeout_s=6)
        self.assertIn('6', str(caught.exception))
        self.assertGreaterEqual(clock.now(), 106)

    def test_session_cookie_returns_the_name_value_pair(self):
        cookie = self.pair.session_cookie(self.base, 'tok-123')
        self.assertEqual(cookie, 'session=hub-session')
        self.assertEqual(FakeHub.redeem_body_seen, {'token': 'tok-123'})
        self.assertEqual(FakeHub.origin_seen, self.base)

    def test_session_cookie_says_the_route_and_status_and_never_echoes_the_body_or_token(self):
        FakeHub.redeem_status = 401
        with self.assertRaises(RuntimeError) as caught:
            self.pair.session_cookie(self.base, 'tok-123')
        self.assertIn('401', str(caught.exception))
        self.assertIn('devices/redeem', str(caught.exception))
        self.assertNotIn('token refused', str(caught.exception))
        self.assertNotIn('tok-123', str(caught.exception))

    def test_saved_token_lands_in_the_config_folder_with_mode_0600(self):
        path = self.pair.save_token('tok-123')
        self.assertTrue(path.is_file())
        self.assertEqual(path.read_text(), 'tok-123')
        self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')

    def test_read_token_names_the_path_when_nothing_was_saved(self):
        with self.assertRaises(RuntimeError) as caught:
            self.pair.read_token()
        self.assertIn('reachy-duplex-token', str(caught.exception))

    def test_main_prints_the_code_and_saves_the_token_without_it(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.pair.main([])
        text = out.getvalue()
        self.assertIn('AB12CD', text)
        self.assertIn('approve it in Home', text)
        self.assertNotIn('tok-123', text)
        self.assertEqual(self.pair.read_token(), 'tok-123')

    def test_cookie_flag_prints_only_the_cookie_line(self):
        self.pair.main([])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.pair.main(['--cookie'])
        self.assertEqual(out.getvalue().strip(), 'session=hub-session')

    def test_cookie_flag_says_what_to_run_when_no_token_is_saved(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            self.pair.main(['--cookie'])
        self.assertIn('pair.py', out.getvalue())

    def test_request_code_sends_the_enrollment_code_as_pairing_secret(self):
        self.pair.request_code(self.base, 'enroll-secret')
        self.assertEqual(FakeHub.code_body_seen['pairing_secret'], 'enroll-secret')
        self.assertEqual(FakeHub.code_body_seen['kind'], 'robot')

    def test_request_code_without_an_enrollment_code_sends_no_pairing_secret(self):
        self.pair.request_code(self.base)
        self.assertNotIn('pairing_secret', FakeHub.code_body_seen)

    def test_main_with_a_code_pairs_without_showing_a_code_or_the_secret(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.pair.main(['--code', 'enroll-secret'])
        text = out.getvalue()
        self.assertNotIn('approve it in Home', text)
        self.assertNotIn('enroll-secret', text)
        self.assertNotIn('tok-123', text)
        self.assertEqual(self.pair.read_token(), 'tok-123')
        self.assertEqual(FakeHub.code_body_seen['pairing_secret'], 'enroll-secret')

    def test_main_reads_the_code_from_stdin_when_given_a_dash(self):
        saved = sys.stdin
        sys.stdin = io.StringIO('from-stdin\n')
        self.addCleanup(setattr, sys, 'stdin', saved)
        with contextlib.redirect_stdout(io.StringIO()):
            self.pair.main(['--code', '-'])
        self.assertEqual(FakeHub.code_body_seen['pairing_secret'], 'from-stdin')

    def test_leased_url_is_http_on_the_control_port(self):
        self.assertEqual(self.pair.leased_url('100.64.0.1', 62923), 'http://100.64.0.1:62923')
        self.assertEqual(self.pair.leased_url('https://100.64.0.1/', 62900), 'http://100.64.0.1:62900')

    def test_leased_url_refuses_a_port_outside_the_range_and_a_bad_address(self):
        with self.assertRaises(RuntimeError) as port:
            self.pair.leased_url('100.64.0.1', 3000)
        self.assertIn('62900 to 62999', str(port.exception))
        with self.assertRaises(RuntimeError):
            self.pair.leased_url('100.64.0.1:62910', 62910)

    def test_address_without_the_other_two_says_what_to_copy(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            self.pair.main(['--address', '100.64.0.1'])
        self.assertIn('go together', out.getvalue())

    def test_save_home_url_replaces_the_old_line_and_keeps_the_rest(self):
        env = self.home / 'agent.env'
        env.write_text('A=1\nAGENT_HOME_URL=https://192.0.2.9:3000\nB=2\n')
        self.pair.save_home_url('http://100.64.0.1:62910', env)
        self.assertEqual(env.read_text(), 'A=1\nB=2\nAGENT_HOME_URL=http://100.64.0.1:62910\n')

    def test_a_refused_redeem_leaves_the_old_token_and_settings_untouched(self):
        self.pair.save_token('old-token')
        FakeHub.redeem_status = 401
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            self.pair.main([])
        self.assertEqual(self.pair.read_token(), 'old-token')
        self.assertFalse(self.pair.token_path().with_name('reachy-duplex-token.bak').exists())
        self.assertNotIn('tok-123', out.getvalue())
        self.assertIn('--promote', out.getvalue())
        # Home hands the token out once, so the approved one is kept for a retry.
        self.assertEqual(self.pair.read_token(self.pair.pending_path()), 'tok-123')

    def test_promote_makes_the_waiting_token_the_token_once_home_accepts_it(self):
        self.pair.save_token('old-token')
        FakeHub.redeem_status = 401
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            self.pair.main([])
        FakeHub.redeem_status = 200
        with contextlib.redirect_stdout(io.StringIO()):
            self.pair.main(['--promote'])
        self.assertEqual(self.pair.read_token(), 'tok-123')
        self.assertFalse(self.pair.pending_path().exists())
        self.assertEqual(self.pair.read_token(self.pair.token_path().with_name('reachy-duplex-token.bak')), 'old-token')

    def test_the_new_token_replaces_the_old_one_which_is_kept_as_a_backup(self):
        self.pair.save_token('old-token')
        with contextlib.redirect_stdout(io.StringIO()):
            self.pair.main([])
        self.assertEqual(self.pair.read_token(), 'tok-123')
        backup = self.pair.token_path().with_name('reachy-duplex-token.bak')
        self.assertEqual(backup.read_text(), 'old-token')
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)

    def test_the_old_settings_file_is_kept_when_the_address_is_saved(self):
        env = self.home / 'agent.env'
        env.write_text('A=1\nAGENT_HOME_URL=http://192.0.2.9:3000\n')
        self.pair.AGENT_ENV, saved = env, self.pair.AGENT_ENV
        self.addCleanup(setattr, self.pair, 'AGENT_ENV', saved)
        self.pair.leased_url = lambda address, port: self.base
        with contextlib.redirect_stdout(io.StringIO()):
            self.pair.main(['--address', '100.64.0.1', '--control-port', '62903', '--code', 'enroll'])
        self.assertIn(f'AGENT_HOME_URL={self.base}', env.read_text())
        self.assertEqual((self.home / 'agent.env.bak').read_text(), 'A=1\nAGENT_HOME_URL=http://192.0.2.9:3000\n')

    def test_promote_with_an_address_also_saves_the_leased_url(self):
        env = self.home / 'agent.env'
        env.write_text('A=1\nAGENT_HOME_URL=http://192.0.2.9:3000\n')
        self.pair.AGENT_ENV, saved = env, self.pair.AGENT_ENV
        self.addCleanup(setattr, self.pair, 'AGENT_ENV', saved)
        self.pair.save_token('tok-new', self.pair.pending_path())
        self.pair.leased_url = lambda address, port: self.base
        with contextlib.redirect_stdout(io.StringIO()):
            self.pair.main(['--promote', '--address', '100.64.0.1', '--control-port', '62903'])
        self.assertEqual(self.pair.read_token(), 'tok-new')
        self.assertIn(f'AGENT_HOME_URL={self.base}', env.read_text())
        self.assertTrue((self.home / 'agent.env.bak').is_file())


class Clock:
    """A monotonic clock the test drives by hand."""

    def __init__(self):
        self.t = 100.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.t += seconds


if __name__ == '__main__':
    unittest.main()

class SecretsStayOut(unittest.TestCase):
    """Credentials rules: the enrollment code reaches Home's request body and nowhere else."""

    def test_the_enrollment_code_and_tokens_never_appear_in_an_error_or_a_log_line(self):
        import home_pair as pair
        FakeHub.code_status, FakeHub.redeem_status, FakeHub.polls = 503, 401, 0
        FakeHub.poll_responses = [{'status': 'approved', 'device_token': 'tok-secret'}]
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeHub)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        base = f'http://127.0.0.1:{server.server_address[1]}'
        texts = []
        for call in (lambda: pair.request_code(base, 'enroll-secret'), lambda: pair.session_cookie(base, 'tok-secret')):
            with self.assertRaises(RuntimeError) as caught:
                call()
            texts.append(str(caught.exception))
        with self.assertLogs(level='DEBUG') as logs:
            import logging
            logging.getLogger().debug('probe')
            pair.token_path()
        joined = ' '.join(texts + logs.output)
        for secret in ('enroll-secret', 'tok-secret', 'hub is busy', 'token refused'):
            self.assertNotIn(secret, joined)
