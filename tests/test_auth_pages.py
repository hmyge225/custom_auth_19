import base64
import json
import time
from unittest.mock import patch
from urllib.parse import urlencode

from lxml import html

from odoo.tests import HttpCase, new_test_user, tagged
from odoo.addons.auth_totp.models.totp import hotp


@tagged('post_install', '-at_install')
class TestCustomAuthPages(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.main = cls.env.ref('base.main_company')
        cls.other = cls.env['res.company'].create({
            'name': 'Public Brand', 'custom_auth_slug': 'public-brand',
            'custom_auth_title': 'A distinct welcome',
            'custom_auth_slogan': 'Public brand slogan',
            'custom_auth_support_email': 'support@example.com',
        })
        cls.test_user = new_test_user(cls.env, login='custom-auth-http',
                                     password='custom-auth-test-password', groups='base.group_user',
                                     context={'no_reset_password': True})
        cls.env['ir.config_parameter'].sudo().set_param('auth_signup.invitation_scope', 'b2c')
        cls.env['ir.config_parameter'].sudo().set_param('auth_signup.reset_password', 'True')

    def setUp(self):
        super().setUp()
        mail = patch.object(type(self.env['mail.mail']), 'send', return_value=True)
        mail.start()
        self.addCleanup(mail.stop)

    def _path(self, route='/web/login', **values):
        return route + '?' + urlencode({'db': self.env.cr.dbname, 'auth_company': 'public-brand', **values})

    def _document(self, route='/web/login', **values):
        response = self.url_open(self._path(route, **values))
        self.assertEqual(response.status_code, 200)
        return html.fromstring(response.content)

    def _csrf(self, document):
        return document.xpath('//input[@name="csrf_token"]/@value')[0]

    def _login(self, password='custom-auth-test-password'):
        document = self._document()
        return self.url_open('/web/login', data={
            'csrf_token': self._csrf(document), 'login': self.test_user.login,
            'password': password, 'type': 'password', 'auth_company': 'public-brand',
        })

    def test_native_login_form_and_extensions_are_preserved(self):
        document = self._document(debug='1')
        self.assertTrue(document.xpath('//body[contains(@class, "o_custom_auth_19")]'))
        self.assertEqual(document.xpath('string(//h1[@id="ca-title"])'), 'A distinct welcome')
        self.assertTrue(document.xpath('//form[@action="/web/login"]//input[@name="csrf_token"]'))
        self.assertTrue(document.xpath('//input[@name="password" and @type="password"]'))
        self.assertTrue(document.xpath('//button[contains(@class,"o_show_password")]'))
        self.assertTrue(document.xpath('//a[contains(@href,"/web/signup")]'))
        self.assertTrue(document.xpath('//a[contains(@href,"/web/reset_password")]'))
        self.assertTrue(document.xpath('//button[@name="redirect" and @value="/web/become"]'))
        self.assertIn("frame-ancestors 'self'", self.url_open(self._path()).headers.get('Content-Security-Policy', ''))

    def test_invalid_password_keeps_branding_and_native_error(self):
        response = self._login(password='incorrect-password')
        self.assertEqual(response.status_code, 200)
        document = html.fromstring(response.content)
        self.assertTrue(document.xpath('//p[@role="alert"]'))
        self.assertIn('A distinct welcome', response.text)
        self.assertFalse(document.xpath('//body[contains(@class,"o_web_client")]'))

    def test_native_csrf_protection_is_preserved(self):
        self._document()
        response = self.url_open('/web/login', data={'login': self.test_user.login, 'password': 'custom-auth-test-password'})
        self.assertEqual(response.status_code, 400)

    def test_successful_native_login(self):
        response = self._login()
        self.assertEqual(response.status_code, 200)
        self.assertIn('o_web_client', response.text)
        self.assertNotIn('class="ca-stage"', response.text)

    def test_signup_validation_and_reset_form(self):
        document = self._document('/web/signup')
        for name in ('name', 'login', 'password', 'confirm_password', 'csrf_token', 'token'):
            self.assertTrue(document.xpath(f'//input[@name="{name}"]'))
        response = self.url_open(self._path('/web/signup'), data={
            'csrf_token': self._csrf(document), 'name': 'No account created',
            'login': 'custom-auth-mismatch@example.com', 'password': 'one-password', 'confirm_password': 'another-password',
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('alert-danger', response.text)
        self.assertFalse(self.env['res.users'].search([('login', '=', 'custom-auth-mismatch@example.com')]))
        reset = self._document('/web/reset_password')
        self.assertTrue(reset.xpath('//form[contains(@class,"oe_reset_password_form")]//input[@name="login"]'))
        self.assertTrue(reset.xpath('//input[@name="csrf_token"]'))
        with patch.object(type(self.env['res.users']), 'reset_password', return_value=True) as reset_password:
            response = self.url_open(self._path('/web/reset_password'), data={
                'csrf_token': self._csrf(reset), 'login': self.test_user.login,
            })
        self.assertEqual(response.status_code, 200)
        reset_password.assert_called_once_with(self.test_user.login)
        self.assertIn('alert-success', response.text)

    def test_successful_native_signup(self):
        document = self._document('/web/signup')
        response = self.url_open(self._path('/web/signup'), data={
            'csrf_token': self._csrf(document), 'name': 'Custom Auth signup test',
            'login': 'custom-auth-signup@example.com',
            'password': 'custom-auth-signup-test', 'confirm_password': 'custom-auth-signup-test',
        })
        self.assertEqual(response.status_code, 200)
        user = self.env['res.users'].search([('login', '=', 'custom-auth-signup@example.com')])
        self.assertTrue(user)
        self.assertNotIn(self.other, user.company_ids)

    def test_native_password_reset_with_a_signed_token(self):
        partner = self.test_user.partner_id
        partner.signup_prepare(signup_type='reset')
        token = partner._generate_signup_token()
        document = self._document('/web/reset_password', token=token)
        self.assertTrue(document.xpath('//input[@name="password"]'))
        self.assertTrue(document.xpath('//input[@name="confirm_password"]'))
        response = self.url_open(self._path('/web/reset_password', token=token), data={
            'csrf_token': self._csrf(document), 'token': token,
            'password': 'custom-auth-reset-test', 'confirm_password': 'custom-auth-reset-test',
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('alert-success', response.text)
        self.assertIn('o_web_client', self._login(password='custom-auth-reset-test').text)

    def test_host_mapping_precedes_query_and_remembered_branding(self):
        self.env['custom.auth.domain'].create({'hostname': 'login.custom-auth.test', 'company_id': self.other.id})
        response = self.url_open('/web/login?' + urlencode({
            'db': self.env.cr.dbname, 'auth_company': str(self.main.id),
        }), headers={'Host': 'login.custom-auth.test'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('A distinct welcome', response.text)
        # A session for a different host must not carry over this brand.
        response = self.url_open('/web/login?' + urlencode({'db': self.env.cr.dbname}),
                                 headers={'Host': 'different.custom-auth.test'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('A distinct welcome', response.text)

    def test_branding_survives_native_two_factor_authentication(self):
        secret = 'JBSWY3DPEHPK3PXP'
        self.test_user.totp_secret = secret
        response = self._login()
        self.assertIn('/web/login/totp', response.url)
        document = html.fromstring(response.content)
        self.assertTrue(document.xpath('//input[@name="totp_token"]'))
        self.assertIn('Public brand slogan', response.text)
        self.assertNotIn('o_web_client', response.text)
        response = self.url_open('/web/login/totp', data={
            'csrf_token': self._csrf(document), 'totp_token': 'not-a-number',
        })
        self.assertIn('alert-danger', response.text)
        self.assertIn('Public brand slogan', response.text)
        document = html.fromstring(response.content)
        code = hotp(base64.b32decode(secret), int(time.time() // 30))
        response = self.url_open('/web/login/totp', data={
            'csrf_token': self._csrf(document), 'totp_token': f'{code:06}',
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('o_web_client', response.text)

    def test_public_images_are_narrowly_scoped(self):
        response = self.url_open(self._path('/custom_auth_19/image/logo'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers['Content-Type'].startswith('image/'))
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(self.url_open(self._path('/custom_auth_19/image/api_key')).status_code, 404)
        self.assertEqual(self.url_open(self._path('/custom_auth_19/image/background')).status_code, 404)

    def test_custom_text_is_escaped_and_disabled_branding_is_native(self):
        self.other.custom_auth_title = '<script>alert("test")</script>'
        response = self.url_open(self._path())
        self.assertNotIn('<script>alert("test")</script>', response.text)
        self.assertIn('&lt;script&gt;', response.text)
        self.other.custom_auth_enabled = False
        response = self.url_open(self._path())
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('o_custom_auth_19', html.fromstring(response.content).xpath('string(//body/@class)'))
        self.assertNotIn('class="ca-stage"', response.text)
        self.assertIn('oe_login_form', response.text)

    def test_brand_selection_does_not_change_database_or_user_company(self):
        original_company = self.test_user.company_id
        self._document()
        response = self._login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.test_user.company_id, original_company)
        self.assertNotIn(self.other, self.test_user.company_ids)

    def test_private_resolvers_cannot_be_called_over_rpc(self):
        self._login()
        response = self.url_open('/web/dataset/call_kw/res.company/_custom_auth_resolve_company',
                                 data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': {
                                     'model': 'res.company', 'method': '_custom_auth_resolve_company',
                                     'args': [], 'kwargs': {},
                                 }}), headers={'Content-Type': 'application/json'})
        self.assertNotIn('Public Brand', response.text)
        self.assertTrue(response.status_code in (400, 401, 403, 404) or 'error' in response.json())
