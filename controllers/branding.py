import base64
import hashlib

from odoo import http
from odoo.http import request
from odoo.tools.mimetypes import guess_mimetype
from werkzeug.exceptions import NotFound

from ..models.res_company import RASTER_TYPES


class CustomAuthBranding(http.Controller):
    @http.route('/custom_auth_19/image/<string:kind>', type='http', auth='public',
                methods=['GET'], readonly=True, sitemap=False)
    def image(self, kind, **kwargs):
        """Expose only the two public branding images of the resolved company."""
        if kind not in ('logo', 'background'):
            raise NotFound()
        company = request.env['res.company']._custom_auth_request_company(persist=False)
        if not company.custom_auth_enabled:
            raise NotFound()
        value = (company.custom_auth_logo or company.logo_web) if kind == 'logo' else company.custom_auth_background
        if not value:
            raise NotFound()
        data = base64.b64decode(value)
        mimetype = guess_mimetype(data)
        if mimetype not in RASTER_TYPES:
            raise NotFound()
        response = request.make_response(data, headers=[
            ('Content-Type', mimetype),
            ('Cache-Control', 'private, max-age=300'),
            ('X-Content-Type-Options', 'nosniff'),
            ('Content-Security-Policy', "default-src 'none'; sandbox"),
        ])
        response.set_etag(hashlib.sha256(data).hexdigest())
        response.make_conditional(request.httprequest)
        return response
