from odoo import fields, models

from .branding_domain import ADMIN


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    custom_auth_enabled = fields.Boolean(related='company_id.custom_auth_enabled', readonly=False, groups=ADMIN)
    custom_auth_logo = fields.Image(related='company_id.custom_auth_logo', readonly=False, groups=ADMIN)
    custom_auth_background = fields.Image(related='company_id.custom_auth_background', readonly=False, groups=ADMIN)
    custom_auth_primary_color = fields.Char(related='company_id.custom_auth_primary_color', readonly=False, groups=ADMIN)
    custom_auth_secondary_color = fields.Char(related='company_id.custom_auth_secondary_color', readonly=False, groups=ADMIN)
    custom_auth_title = fields.Char(related='company_id.custom_auth_title', readonly=False, groups=ADMIN)
    custom_auth_welcome_message = fields.Text(related='company_id.custom_auth_welcome_message', readonly=False, groups=ADMIN)
    custom_auth_slogan = fields.Text(related='company_id.custom_auth_slogan', readonly=False, groups=ADMIN)
    custom_auth_footer = fields.Text(related='company_id.custom_auth_footer', readonly=False, groups=ADMIN)
    custom_auth_support_label = fields.Char(related='company_id.custom_auth_support_label', readonly=False, groups=ADMIN)
    custom_auth_support_email = fields.Char(related='company_id.custom_auth_support_email', readonly=False, groups=ADMIN)
    custom_auth_support_phone = fields.Char(related='company_id.custom_auth_support_phone', readonly=False, groups=ADMIN)
    custom_auth_slug = fields.Char(related='company_id.custom_auth_slug', readonly=False, groups=ADMIN)
    custom_auth_domain_ids = fields.One2many(related='company_id.custom_auth_domain_ids', readonly=False, groups=ADMIN)
    custom_auth_login_url = fields.Char(related='company_id.custom_auth_login_url', groups=ADMIN)
