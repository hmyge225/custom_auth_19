import ipaddress
import re
from urllib.parse import urlsplit

from odoo import api, fields, models
from odoo.exceptions import ValidationError

ADMIN = 'base.group_system'


def normalize_hostname(value):
    """Normalize an exact HTTP hostname; reject URLs, wildcards and userinfo."""
    value = (value or '').strip().lower().rstrip('.')
    if not value or any(char in value for char in '/\\@?#*'):
        return None
    try:
        parsed = urlsplit('//' + value)
        hostname = (parsed.hostname or '').rstrip('.').encode('idna').decode('ascii')
        parsed.port  # Reject malformed/out-of-range ports as well.
        if ':' in hostname:
            return str(ipaddress.IPv6Address(hostname))
        if len(hostname) > 253:
            return None
        if not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label)
                   for label in hostname.split('.')):
            return None
        return hostname
    except (ValueError, UnicodeError):
        return None


class CustomAuthDomain(models.Model):
    _name = 'custom.auth.domain'
    _description = 'Authentication Branding Domain'
    _order = 'hostname'

    hostname = fields.Char(required=True, index=True)
    company_id = fields.Many2one('res.company', required=True, ondelete='cascade', index=True)

    _hostname_unique = models.Constraint(
        'UNIQUE(hostname)', 'An authentication domain can belong to only one company.'
    )

    @api.model
    def _normalize_values(self, values):
        values = dict(values)
        if 'hostname' in values:
            hostname = normalize_hostname(values['hostname'])
            if not hostname:
                raise ValidationError(self.env._(
                    'Enter an exact hostname, without a scheme, path or wildcard.'
                ))
            values['hostname'] = hostname
        return values

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._normalize_values(values) for values in vals_list])

    def write(self, values):
        return super().write(self._normalize_values(values))
