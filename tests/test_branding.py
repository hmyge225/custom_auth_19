from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger
from psycopg2.errors import UniqueViolation
import sass
from odoo.tools import file_path

from ..models.branding_domain import normalize_hostname
from ..models.res_company import PRIMARY, SECONDARY, contrast_color, link_color


@tagged('post_install', '-at_install')
class TestAuthBranding(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.main = cls.env.ref('base.main_company')
        cls.other = cls.env['res.company'].create({'name': 'Another Company', 'custom_auth_slug': 'another-company'})
        cls.employee = new_test_user(cls.env, login='custom-auth-employee', groups='base.group_user',
                                     company_id=cls.main.id, context={'no_reset_password': True})

    def test_company_defaults_and_settings_are_independent(self):
        self.assertTrue(self.other.custom_auth_enabled)
        self.assertEqual(self.other.custom_auth_primary_color, PRIMARY)
        self.assertEqual(self.other.custom_auth_secondary_color, SECONDARY)
        settings = self.env['res.config.settings'].create({'company_id': self.other.id})
        settings.write({'custom_auth_title': 'Another welcome', 'custom_auth_enabled': False})
        self.assertEqual(self.other.custom_auth_title, 'Another welcome')
        self.assertFalse(self.other.custom_auth_enabled)
        self.assertNotEqual(self.main.custom_auth_title, 'Another welcome')
        self.assertTrue(self.main.custom_auth_enabled)

    def test_domain_normalization(self):
        domain = self.env['custom.auth.domain'].create({'hostname': 'LOGIN.EXAMPLE.COM.:443', 'company_id': self.other.id})
        self.assertEqual(domain.hostname, 'login.example.com')
        self.assertEqual(normalize_hostname('localhost:8071'), 'localhost')
        self.assertEqual(normalize_hostname('[::1]:8071'), '::1')
        self.assertIsNone(normalize_hostname('https://example.com'))
        self.assertIsNone(normalize_hostname('example.com/another'))
        self.assertIsNone(normalize_hostname('attacker@example.com'))
        self.assertIsNone(normalize_hostname('*.example.com'))

    @mute_logger('odoo.sql_db')
    def test_domains_are_unique_and_validated(self):
        self.env['custom.auth.domain'].create({'hostname': 'login.example.com', 'company_id': self.main.id})
        with self.assertRaises(UniqueViolation), self.cr.savepoint():
            self.env['custom.auth.domain'].create({'hostname': 'LOGIN.EXAMPLE.COM', 'company_id': self.other.id})
        for value in ('https://login.example.com', '*.example.com', 'example.com/path'):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                self.env['custom.auth.domain'].create({'hostname': value, 'company_id': self.other.id})

    def test_resolution_prioritizes_exact_domain(self):
        self.env['custom.auth.domain'].create({'hostname': 'tenant.example.com', 'company_id': self.other.id})
        resolver = self.env['res.company']._custom_auth_resolve_company
        self.assertEqual(resolver('tenant.example.com:443', str(self.main.id), self.main.id), self.other)
        self.assertEqual(resolver('other.example.com', 'another-company'), self.other)
        self.assertEqual(resolver('other.example.com', remembered=self.other.id), self.other)
        self.assertEqual(resolver('other.example.com'), self.main)

    def test_invalid_or_inactive_identifiers_fall_back_safely(self):
        resolver = self.env['res.company']._custom_auth_resolve_company
        for value in ('does-not-exist', '9' * 63, '-1', '<script>', '١٢٣', 'x' * 100):
            with self.subTest(value=value):
                self.assertEqual(resolver(slug=value, remembered=self.other.id), self.main)
        self.other.active = False
        self.assertEqual(resolver(slug='another-company'), self.main)
        self.assertEqual(resolver(remembered=self.other.id), self.main)

    @mute_logger('odoo.sql_db')
    def test_login_identifier_is_unique_and_not_a_url(self):
        with self.assertRaises(UniqueViolation), self.cr.savepoint():
            self.main.custom_auth_slug = 'another-company'
        for value in ('UPPER', '1company', 'company<script>', 'https://example.com'):
            with self.subTest(value=value), self.assertRaises(ValidationError), self.cr.savepoint():
                self.other.custom_auth_slug = value

    def test_colors_are_validated_and_have_accessible_text(self):
        for color, ink in (('#FFFFFF', '#000000'), ('#000000', '#FFFFFF'), (PRIMARY, '#FFFFFF')):
            self.assertEqual(contrast_color(color), ink)
        self.assertNotEqual(link_color('#FFFFFF'), '#FFFFFF')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.other.custom_auth_primary_color = 'red; background: url(https://example.com)'

    def test_support_contacts_are_validated(self):
        self.other.write({'custom_auth_support_email': 'support@example.com', 'custom_auth_support_phone': '+225 01 02 03 04 05'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.other.custom_auth_support_email = 'not-an-email'
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.other.custom_auth_support_phone = 'javascript:alert(1)'

    def test_only_system_administrators_can_change_branding(self):
        with self.assertRaises(AccessError):
            self.main.with_user(self.employee).write({'custom_auth_title': 'Unauthorized'})
        with self.assertRaises(AccessError):
            self.main.with_user(self.employee).read(['custom_auth_support_email'])
        with self.assertRaises(AccessError):
            self.env['custom.auth.domain'].with_user(self.employee).create({
                'hostname': 'unauthorized.example.com', 'company_id': self.main.id,
            })

    def test_branded_url_contains_an_explicit_database_and_company_hint(self):
        self.assertIn('auth_company=another-company', self.other.custom_auth_login_url)
        self.assertIn('db=' + self.env.cr.dbname, self.other.custom_auth_login_url)
        self.assertIn('/web/login?', self.other.custom_auth_login_url)

    def test_authentication_styles_compile_with_odoo_sass(self):
        stylesheet = file_path('custom_auth_19/static/src/scss/auth.scss')
        css = sass.compile(filename=stylesheet, output_style='compressed')
        self.assertIn('body.o_custom_auth_19 .ca-shell', css)
