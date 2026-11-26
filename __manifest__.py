{
    'name': 'Custom Auth',
    'summary': 'Company-specific branding for native Odoo authentication',
    'description': 'Configurable login, signup, password reset and two-factor authentication layouts, with independent company branding and exact hostname mapping.',
    'version': '19.0.1.0.0',
    'category': 'Tools',
    'author': 'WACC SARL',
    'license': 'LGPL-3',
    'icon': '/custom_auth_19/static/description/icon.png',
    'depends': ['web', 'base_setup', 'auth_signup', 'auth_totp'],
    'data': [
        'security/ir.model.access.csv',
        'views/res_config_settings_views.xml',
        'views/auth_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'custom_auth_19/static/src/scss/auth.scss',
        ],
    },
    'installable': True,
    'application': False,
}
