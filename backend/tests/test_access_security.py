import asyncio
import os
import secrets
import tempfile
import unittest
from ipaddress import ip_address, ip_network
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.security.client_ip import ClientIPResolver
from app.security.ip_allowlist import IPAllowlistMiddleware


class AccessSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password = secrets.token_urlsafe(24)
        cls.password_hash = hash_password(cls.password)
        cls.secret_key = secrets.token_urlsafe(48)
        cls.state_directory = tempfile.TemporaryDirectory(prefix='sentinel-access-test-')
        # Import the real application using only isolated test configuration.
        # Never depend on credentials or network permissions in the real .env.
        with patch.dict(os.environ, cls.build_environment(), clear=True):
            get_settings.cache_clear()
            from app.main import create_app

            cls.create_app = staticmethod(create_app)
            get_settings.cache_clear()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.state_directory.cleanup()

    @classmethod
    def build_environment(cls) -> dict[str, str]:
        return {
            'SENTINEL_NODE_NAME': 'test-node',
            'SENTINEL_ENVIRONMENT': 'test',
            'SENTINEL_USERNAME': 'test-user',
            'SENTINEL_PASSWORD_HASH': cls.password_hash,
            'SENTINEL_SECRET_KEY': cls.secret_key,
            'SENTINEL_ALLOWED_CLIENT_IPS': '10.1.13.19',
            'SENTINEL_TRUSTED_PROXY_IPS': '127.0.0.1,::1',
            'SENTINEL_ALLOWED_ORIGINS': 'http://localhost:5173',
            'SENTINEL_ALLOWED_HOSTS': 'localhost,127.0.0.1,sentinel.example.test',
            'SENTINEL_APPS_CONFIG': str(Path(__file__).parents[1] / 'apps.example.yml'),
            'SENTINEL_STATE_DB_PATH': str(Path(cls.state_directory.name) / 'state.sqlite3'),
        }

    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, self.build_environment(), clear=True))
        self.settings = Settings(_env_file=None)
        self.credentials = {'username': 'test-user', 'password': self.password}
        self.addCleanup(get_settings.cache_clear)

    def client(self, ip: str = '10.1.13.19', **configuration) -> TestClient:
        settings = Settings(_env_file=None, **configuration)
        # This patch also supplies the same settings to the lifespan handler.
        self.enterContext(patch('app.main.get_settings', return_value=settings))
        application = self.create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        return self.enterContext(
            TestClient(application, base_url='http://localhost', client=(ip, 12345))
        )

    def assert_forbidden(self, response) -> None:
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {'detail': 'Acesso não autorizado.'})

    def test_allowed_ip_reaches_jwt_authentication(self) -> None:
        self.assertEqual(self.client().get('/api/status').status_code, 401)

    def test_other_ip_is_forbidden(self) -> None:
        self.assert_forbidden(self.client('10.1.13.20').get('/api/status'))

    def test_ip_inside_configured_cidr_is_allowed(self) -> None:
        response = self.client('10.1.14.42', allowed_client_ips='10.1.14.0/24').get('/api/status')
        self.assertEqual(response.status_code, 401)

    def test_ip_outside_configured_cidr_is_forbidden(self) -> None:
        response = self.client('10.1.15.42', allowed_client_ips='10.1.14.0/24').get('/api/status')
        self.assert_forbidden(response)

    def test_empty_allowlist_denies_everyone(self) -> None:
        self.assert_forbidden(self.client(allowed_client_ips='').get('/api/status'))

    def test_trusted_proxy_forwarded_for_is_used(self) -> None:
        response = self.client('127.0.0.1').get('/api/status', headers={'X-Forwarded-For': '10.1.13.19'})
        self.assertEqual(response.status_code, 401)

    def test_trusted_proxy_external_forwarded_for_is_forbidden(self) -> None:
        response = self.client('127.0.0.1').get(
            '/api/status',
            headers={'X-Forwarded-For': '179.84.134.86'},
        )
        self.assert_forbidden(response)

    def test_untrusted_peer_cannot_spoof_forwarded_headers(self) -> None:
        response = self.client('10.1.13.20').get('/api/status', headers={
            'X-Forwarded-For': '10.1.13.19', 'X-Real-IP': '10.1.13.19',
        })
        self.assert_forbidden(response)

    def test_allowed_direct_client_ignores_forwarded_headers(self) -> None:
        response = self.client().get('/api/status', headers={
            'X-Forwarded-For': '10.1.13.20', 'X-Real-IP': '10.1.13.20',
        })
        self.assertEqual(response.status_code, 401)

    def test_proxy_trust_comes_only_from_configuration(self) -> None:
        response = self.client('127.0.0.1', trusted_proxy_ips='').get(
            '/api/status', headers={'X-Forwarded-For': '10.1.13.19'},
        )
        self.assert_forbidden(response)

    def test_leftmost_spoofed_ip_does_not_bypass_allowlist(self) -> None:
        response = self.client('127.0.0.1').get('/api/status', headers={
            'X-Forwarded-For': '10.1.13.19, 10.1.13.20',
            'X-Real-IP': '10.1.13.19',
        })
        self.assert_forbidden(response)

    def test_multiple_trusted_proxy_hops(self) -> None:
        response = self.client('127.0.0.1', trusted_proxy_ips='127.0.0.1,10.2.0.0/24').get(
            '/api/status', headers={'X-Forwarded-For': '10.1.13.19, 10.2.0.10'},
        )
        self.assertEqual(response.status_code, 401)

    def test_duplicate_forwarded_for_headers_preserve_chain_order(self) -> None:
        response = self.client('127.0.0.1').get('/api/status', headers=[
            ('X-Forwarded-For', '10.1.13.19'), ('X-Forwarded-For', '10.1.13.20'),
        ])
        self.assert_forbidden(response)

    def test_trusted_real_ip_is_used_without_forwarded_for(self) -> None:
        response = self.client('127.0.0.1').get('/api/status', headers={'X-Real-IP': '10.1.13.19'})
        self.assertEqual(response.status_code, 401)

    def test_invalid_forwarded_ip_denies_without_falling_back(self) -> None:
        client = self.client('127.0.0.1')
        for value in (
            '',
            'unknown',
            'unknown, 10.1.13.19',
            '10.1.13.19,',
            '10.1.13.19:80',
            '::1%lo',
        ):
            with self.subTest(value=value):
                self.assert_forbidden(client.get('/api/status', headers={
                    'X-Forwarded-For': value, 'X-Real-IP': '10.1.13.19',
                }))

    def test_ambiguous_real_ip_denies(self) -> None:
        response = self.client('127.0.0.1').get('/api/status', headers=[
            ('X-Real-IP', '10.1.13.19'), ('X-Real-IP', '10.1.13.20'),
        ])
        self.assert_forbidden(response)

    def test_ipv6_client_and_proxy(self) -> None:
        response = self.client('::1', allowed_client_ips='2001:db8::/32').get(
            '/api/status', headers={'X-Forwarded-For': '2001:db8::19'},
        )
        self.assertEqual(response.status_code, 401)

    def test_missing_or_invalid_peer_is_unresolvable(self) -> None:
        resolver = ClientIPResolver(self.settings.trusted_proxy_ips)
        for peer in (None, ('invalid', 12345)):
            with self.subTest(peer=peer):
                request = Request({'type': 'http', 'client': peer, 'headers': []})
                self.assertIsNone(resolver.resolve(request))

    def test_trusted_proxy_without_headers_uses_peer(self) -> None:
        resolver = ClientIPResolver(self.settings.trusted_proxy_ips)
        request = Request({'type': 'http', 'client': ('127.0.0.1', 12345), 'headers': []})
        self.assertEqual(resolver.resolve(request), ip_address('127.0.0.1'))

    def test_authorized_valid_login_returns_usable_bearer_token(self) -> None:
        client = self.client()
        login = client.post('/api/auth/token', json=self.credentials)
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()['token_type'], 'bearer')
        token = login.json()['access_token']
        self.assertTrue(token)
        response = client.get('/api/status', headers={'Authorization': f'Bearer {token}'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'message': 'Positivo e operando'})

    def test_trusted_proxy_allowed_ip_with_valid_token_returns_200(self) -> None:
        client = self.client('127.0.0.1')
        proxy_headers = {'X-Forwarded-For': '10.1.13.19'}
        login = client.post('/api/auth/token', json=self.credentials, headers=proxy_headers)
        token = login.json()['access_token']
        response = client.get(
            '/api/status',
            headers={**proxy_headers, 'Authorization': f'Bearer {token}'},
        )
        self.assertEqual(response.status_code, 200)

    def test_authorized_invalid_password_returns_401(self) -> None:
        response = self.client().post('/api/auth/token', json={
            **self.credentials, 'password': 'incorrect',
        })
        self.assertEqual(response.status_code, 401)

    def test_blocked_login_never_checks_credentials_or_reads_body(self) -> None:
        client = self.client('10.1.13.20')
        with (
            patch('app.modules.auth.queries.authenticate_user.authenticate_user_query.verify_password') as verify,
            patch('starlette.requests.Request.body') as read_body,
        ):
            self.assert_forbidden(client.post('/api/auth/token', json=self.credentials))
            self.assert_forbidden(client.post('/api/auth/token', content='invalid JSON'))
            verify.assert_not_called()
            read_body.assert_not_called()

    def test_blocked_request_never_decodes_jwt(self) -> None:
        with patch('app.modules.auth.bearer_authentication.decode_access_token') as decode:
            response = self.client('10.1.13.20').get('/api/status', headers={'Authorization': 'Bearer invalid'})
            self.assert_forbidden(response)
            decode.assert_not_called()

    def test_ip_allowlist_runs_before_host_and_cors(self) -> None:
        response = self.client('10.1.13.20').options('/api/auth/token', headers={
            'Host': 'untrusted.example.test',
            'Origin': 'http://untrusted.example.test',
            'Access-Control-Request-Method': 'POST',
        })
        self.assert_forbidden(response)

    def test_health_is_also_protected(self) -> None:
        response = self.client('10.1.13.20').get('/health')
        self.assert_forbidden(response)

    def test_api_root_and_unknown_api_routes_are_also_protected(self) -> None:
        client = self.client('10.1.13.20')
        for path in ('/api', '/api/', '/api/unknown', '/api%2Fstatus'):
            with self.subTest(path=path):
                self.assert_forbidden(client.get(path))
        self.assert_forbidden(client.get('/api-other'))

    def test_root_path_cannot_bypass_allowlist(self) -> None:
        async def downstream(scope, receive, send) -> None:
            self.fail('A request bloqueada não pode chegar ao app.')

        middleware = IPAllowlistMiddleware(
            downstream,
            self.settings.allowed_client_ips,
            ClientIPResolver(self.settings.trusted_proxy_ips),
        )
        scope = {
            'type': 'http',
            'asgi': {'version': '3.0'},
            'http_version': '1.1',
            'method': 'GET',
            'scheme': 'http',
            'root_path': '/sentinel-api',
            # Uvicorn 0.53 prepends root_path to the incoming path.
            'path': '/sentinel-api/api/status',
            'raw_path': b'/sentinel-api/api/status',
            'query_string': b'',
            'headers': [(b'x-forwarded-for', b'179.84.134.86')],
            'client': ('127.0.0.1', 12345),
            'server': ('127.0.0.1', 9000),
        }
        messages = []

        async def receive():
            return {'type': 'http.request', 'body': b'', 'more_body': False}

        async def send(message) -> None:
            messages.append(message)

        asyncio.run(middleware(scope, receive, send))  # type: ignore[arg-type]
        self.assertEqual(messages[0]['status'], 403)

    def test_cors_allows_only_configured_origin_methods_and_headers(self) -> None:
        client = self.client()
        headers = {
            'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'authorization,content-type',
        }
        response = client.options('/api/auth/token', headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['access-control-allow-origin'], headers['Origin'])
        self.assertEqual(response.headers['access-control-allow-methods'], 'GET, POST')
        self.assertNotIn('*', response.headers['access-control-allow-headers'])
        self.assertNotIn('access-control-allow-credentials', response.headers)
        for override in (
            {'Origin': 'http://untrusted.example.test'},
            {'Access-Control-Request-Method': 'DELETE'},
            {'Access-Control-Request-Headers': 'x-unnecessary'},
        ):
            with self.subTest(override=override):
                self.assertEqual(client.options('/api/auth/token', headers={**headers, **override}).status_code, 400)

    def test_actual_cors_response_and_jwt_error_keep_explicit_origin(self) -> None:
        response = self.client().get('/api/status', headers={'Origin': 'http://localhost:5173'})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers['access-control-allow-origin'], 'http://localhost:5173')

    def test_unconfigured_origin_is_not_echoed(self) -> None:
        response = self.client().get('/api/status', headers={'Origin': 'http://untrusted.example.test'})
        self.assertNotIn('access-control-allow-origin', response.headers)

    def test_trusted_host_uses_configuration(self) -> None:
        client = self.client(allowed_hosts='sentinel.example.test')
        self.assertEqual(client.get('/health', headers={'Host': 'sentinel.example.test'}).status_code, 200)
        self.assertEqual(client.get('/health', headers={'Host': 'localhost'}).status_code, 400)

    def test_host_is_checked_before_cors(self) -> None:
        response = self.client().options('/api/auth/token', headers={
            'Host': 'untrusted.example.test',
            'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST',
        })
        self.assertEqual(response.status_code, 400)
        self.assertNotIn('access-control-allow-origin', response.headers)

    def test_csv_settings_parse_ips_networks_spaces_and_empty_values(self) -> None:
        settings = Settings(_env_file=None,
            allowed_client_ips=' 10.1.13.19, 10.1.13.20, 10.1.14.0/24, ',
            trusted_proxy_ips='127.0.0.1, ::1',
            allowed_origins=' http://localhost:5173, https://sentinel.example.test ',
            allowed_hosts=' localhost, sentinel.example.test ',
        )
        self.assertEqual(settings.allowed_client_ips, (
            ip_network('10.1.13.19/32'), ip_network('10.1.13.20/32'), ip_network('10.1.14.0/24'),
        ))
        self.assertEqual(settings.trusted_proxy_ips, (ip_network('127.0.0.1/32'), ip_network('::1/128')))
        self.assertEqual(settings.allowed_origins, ('http://localhost:5173', 'https://sentinel.example.test'))
        self.assertEqual(settings.allowed_hosts, ('localhost', 'sentinel.example.test'))

    def test_missing_security_settings_fail_closed(self) -> None:
        environment = self.build_environment()
        for field in ('ALLOWED_CLIENT_IPS', 'TRUSTED_PROXY_IPS', 'ALLOWED_ORIGINS', 'ALLOWED_HOSTS'):
            del environment[f'SENTINEL_{field}']
        with patch.dict(os.environ, environment, clear=True):
            settings = Settings(_env_file=None)
        self.assertEqual(settings.allowed_client_ips, ())
        self.assertEqual(settings.trusted_proxy_ips, ())
        self.assertEqual(settings.allowed_origins, ())
        self.assertEqual(settings.allowed_hosts, ())

    def test_invalid_security_configuration_is_rejected(self) -> None:
        for override in (
            {'allowed_client_ips': '*'},
            {'allowed_client_ips': 'invalid'},
            {'allowed_client_ips': '10.1.14.19/24'},
            {'trusted_proxy_ips': '*'},
            {'allowed_origins': '*'},
            {'allowed_origins': 'https://*.example.test'},
            {'allowed_origins': 'https://example.test/path'},
            {'allowed_origins': 'https://user:password@example.test'},
            {'allowed_origins': 'https://example.test:99999'},
            {'allowed_hosts': '*'},
            {'allowed_hosts': '*.example.test'},
            {'allowed_hosts': 'https://example.test'},
            {'allowed_hosts': 'example.test:9000'},
        ):
            with self.subTest(override=override), self.assertRaises(ValidationError):
                Settings(_env_file=None, **override)

    def test_entrypoint_disables_uvicorn_proxy_header_rewriting(self) -> None:
        from app.__main__ import main

        with patch('app.__main__.get_settings', return_value=self.settings), patch('app.__main__.uvicorn.run') as run:
            main()
            run.assert_called_once_with(
                'app.main:app', host=self.settings.api_host,
                port=self.settings.api_port, proxy_headers=False, access_log=False,
            )


if __name__ == '__main__':
    unittest.main()
