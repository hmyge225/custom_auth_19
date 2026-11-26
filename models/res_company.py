import base64
import re
from datetime import date
from urllib.parse import urlencode, urlsplit, urlunsplit

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import email_normalize
from odoo.tools.mimetypes import guess_mimetype

from .branding_domain import ADMIN, normalize_hostname

PRIMARY = '#153D37'
SECONDARY = '#DCE7D9'
RASTER_TYPES = {'image/png', 'image/jpeg', 'image/webp', 'image/gif'}


def contrast_color(color):
    """Choose black or white with the greatest WCAG contrast for a solid color."""
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
              for value in channels]
    luminance = sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    return '#FFFFFF' if 1.05 / (luminance + 0.05) >= (luminance + 0.05) / 0.05 else '#000000'


def link_color(color):
    """Darken a brand color until it provides at least 4.5:1 against white."""
    channels = [int(color[index:index + 2], 16) for index in (1, 3, 5)]
    for _ in range(30):
        result = '#' + ''.join(f'{channel:02X}' for channel in channels)
        linear = [value / 255 / 12.92 if value / 255 <= 0.04045
                  else ((value / 255 + 0.055) / 1.055) ** 2.4 for value in channels]
        if 1.05 / (sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722))) + 0.05) >= 4.5:
            return result
        channels = [int(channel * 0.85) for channel in channels]
    return '#153D37'


class ResCompany(models.Model):
    _inherit = 'res.company'

    custom_auth_enabled = fields.Boolean(string='Customize authentication', default=True, groups=ADMIN)
    custom_auth_logo = fields.Image(string='Login logo', max_width=800, max_height=400,
                                   attachment=False, groups=ADMIN)
    custom_auth_background = fields.Image(string='Login background', max_width=2400, max_height=2400,
                                         attachment=False, groups=ADMIN)
    custom_auth_primary_color = fields.Char(string='Primary color', default=PRIMARY, groups=ADMIN)
    custom_auth_secondary_color = fields.Char(string='Secondary color', default=SECONDARY, groups=ADMIN)
    custom_auth_title = fields.Char(string='Welcome title', translate=True, groups=ADMIN)
    custom_auth_welcome_message = fields.Text(string='Welcome message', translate=True, groups=ADMIN)
    custom_auth_slogan = fields.Text(string='Company slogan', translate=True, groups=ADMIN)
    custom_auth_footer = fields.Text(string='Footer text', translate=True, groups=ADMIN)
    custom_auth_support_label = fields.Char(string='Support label', translate=True, groups=ADMIN)
    custom_auth_support_email = fields.Char(string='Support email', groups=ADMIN)
    custom_auth_support_phone = fields.Char(string='Support phone', groups=ADMIN)
    custom_auth_slug = fields.Char(string='Login identifier', index=True, copy=False, groups=ADMIN,
                                  help='Optional public identifier, for example acme. It selects appearance only.')
    custom_auth_domain_ids = fields.One2many('custom.auth.domain', 'company_id',
                                           string='Login domains', groups=ADMIN)
    custom_auth_login_url = fields.Char(string='Branded login URL', compute='_compute_custom_auth_login_url',
                                       groups=ADMIN)

    _custom_auth_slug_unique = models.Constraint(
        'UNIQUE(custom_auth_slug)', 'The login identifier must be unique across companies.'
    )

    @api.constrains('custom_auth_primary_color', 'custom_auth_secondary_color', 'custom_auth_slug',
                    'custom_auth_support_email', 'custom_auth_support_phone',
                    'custom_auth_logo', 'custom_auth_background')
    def _check_custom_auth_configuration(self):
        for company in self:
            for name in ('custom_auth_primary_color', 'custom_auth_secondary_color'):
                if company[name] and not re.fullmatch(r'#[0-9a-fA-F]{6}', company[name]):
                    raise ValidationError(self.env._('Colors must use the format #RRGGBB.'))
            if company.custom_auth_slug and not re.fullmatch(r'[a-z][a-z0-9-]{0,62}', company.custom_auth_slug):
                raise ValidationError(self.env._(
                    'The login identifier must start with a lowercase letter and contain only lowercase letters, digits and hyphens (63 characters maximum).'
                ))
            if company.custom_auth_support_email and not email_normalize(company.custom_auth_support_email):
                raise ValidationError(self.env._('Enter a valid support email address.'))
            if company.custom_auth_support_phone and not re.fullmatch(r'[+0-9 ()./-]{3,50}', company.custom_auth_support_phone):
                raise ValidationError(self.env._('Enter a valid support phone number.'))
            for name in ('custom_auth_logo', 'custom_auth_background'):
                if company[name] and guess_mimetype(base64.b64decode(company[name])) not in RASTER_TYPES:
                    raise ValidationError(self.env._('Use a PNG, JPEG, WebP or GIF image.'))

    def _custom_auth_key(self):
        self.ensure_one()
        return self.custom_auth_slug or str(self.id)

    @api.depends('custom_auth_slug', 'custom_auth_domain_ids.hostname')
    def _compute_custom_auth_login_url(self):
        base = urlsplit(self.env['ir.config_parameter'].sudo().get_param('web.base.url', 'http://localhost:8069'))
        for company in self:
            host = base.netloc
            if company.custom_auth_domain_ids:
                domain = company.custom_auth_domain_ids[0].hostname
                host = base.netloc if domain == normalize_hostname(base.netloc) else domain
                if ':' in host and not host.startswith('[') and domain == host:
                    host = f'[{host}]'
            query = urlencode({'db': self.env.cr.dbname, 'auth_company': company._custom_auth_key()})
            company.custom_auth_login_url = urlunsplit((base.scheme or 'https', host, '/web/login', query, ''))

    @api.model
    def _custom_auth_resolve_company(self, hostname='', slug=None, remembered=None):
        """Resolve public appearance only; never change the authentication company/context."""
        companies = self.sudo()
        hostname = normalize_hostname(hostname)
        domain = self.env['custom.auth.domain'].sudo().search([
            ('hostname', '=', hostname), ('company_id.active', '=', True),
        ], limit=1) if hostname else False
        if domain:
            return domain.company_id
        if slug is not None:
            company = companies.browse()
            if isinstance(slug, str) and 0 < len(slug) <= 63:
                if slug.isascii() and slug.isdecimal():
                    company = companies.search([('id', '=', int(slug)), ('active', '=', True)], limit=1) if (
                        len(slug) <= 10 and 0 < int(slug) <= 2147483647
                    ) else companies.browse()
                else:
                    company = companies.search([('custom_auth_slug', '=', slug), ('active', '=', True)], limit=1)
            if company:
                return company
            # An invalid explicit identifier must not reuse another company's remembered brand.
            remembered = None
        if remembered and isinstance(remembered, int):
            company = companies.search([('id', '=', remembered), ('active', '=', True)], limit=1)
            if company:
                return company
        return self.env.ref('base.main_company').sudo()

    @api.model
    def _custom_auth_request_company(self, persist=True):
        from odoo.http import request

        hostname = normalize_hostname(request.httprequest.host)
        previous = request.session.get('custom_auth_branding') or {}
        remembered = previous.get('company_id') if (
            isinstance(previous, dict) and previous.get('db') == self.env.cr.dbname
            and previous.get('host') == hostname
        ) else None
        company = self._custom_auth_resolve_company(
            hostname=hostname, slug=request.params.get('auth_company'), remembered=remembered,
        )
        if persist:
            selection = {'db': self.env.cr.dbname, 'host': hostname, 'company_id': company.id}
            if previous != selection:
                request.session['custom_auth_branding'] = selection
        return company

    @api.model
    def _custom_auth_branding(self):
        """Return an explicit allowlist of public values to the QWeb login layout."""
        from odoo.http import request

        company = self._custom_auth_request_company()
        if not company.custom_auth_enabled:
            return {'enabled': False}
        primary = company.custom_auth_primary_color or PRIMARY
        secondary = company.custom_auth_secondary_color or SECONDARY
        query = urlencode({'db': self.env.cr.dbname, 'auth_company': company._custom_auth_key(),
                           'v': fields.Datetime.to_string(company.write_date)})
        title = company.custom_auth_title or self.env._('Welcome back.')
        message = company.custom_auth_welcome_message or self.env._('Sign in to access your workspace.')
        page = 'login'
        path = request.httprequest.path.rstrip('/')
        if path == '/web/signup':
            page = 'signup'
            title, message = self.env._('Create your account.'), self.env._('Your workspace is just a few details away.')
        elif path == '/web/reset_password':
            page = 'reset'
            title, message = self.env._('Reset your password.'), self.env._('Follow the steps below to regain access to your account.')
        elif path.startswith('/web/login/') and path != '/web/login/successful':
            page = 'verify'
            title, message = self.env._('Verify your identity.'), self.env._('One more step to securely access your workspace.')
        return {
            'enabled': True,
            'page': page,
            'company_name': company.name,
            'title': title,
            'welcome_message': message,
            'slogan': company.custom_auth_slogan or self.env._('Your business.\nIn good hands.'),
            'footer': company.custom_auth_footer or f'© {date.today().year} {company.name}',
            'support_label': company.custom_auth_support_label or self.env._('Need help?'),
            'support_email': email_normalize(company.custom_auth_support_email) or '',
            'support_phone': company.custom_auth_support_phone or '',
            'support_phone_uri': re.sub(r'[^+0-9]', '', company.custom_auth_support_phone or ''),
            'primary': primary,
            'primary_ink': contrast_color(primary),
            'secondary': secondary,
            'secondary_ink': contrast_color(secondary),
            'link_color': link_color(primary),
            'logo_url': '/custom_auth_19/image/logo?' + query,
            'background_url': ('/custom_auth_19/image/background?' + query) if company.custom_auth_background
                              else '/custom_auth_19/static/src/img/login_background.webp',
        }
