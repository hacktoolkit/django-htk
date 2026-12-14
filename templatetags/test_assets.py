"""Asset tags tested without a database or external services."""

from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.template import Context, Engine
from django.test import SimpleTestCase, override_settings

from htk.templatetags import htk_tags


class Element(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class AssetTagTests(SimpleTestCase):
    def render(self, template, context=None):
        engine = Engine(libraries={'htk_tags': 'htk.templatetags.htk_tags'})
        return engine.from_string('{% load htk_tags %}' + template).render(
            Context(context or {})
        )

    def test_legacy_js_and_jsx_calls_keep_default_behavior(self):
        for jsx in (False, True):
            html = htk_tags.loadjs({}, '/static/app.js', jsx)
            self.assertEqual(
                html,
                '<script type="%s" src="/static/app.js"></script>'
                % ('text/babel' if jsx else 'text/javascript'),
            )
        self.assertEqual(
            htk_tags.loadjsx({}, '/app.jsx'),
            htk_tags.loadjs({}, '/app.jsx', True),
        )

    def test_defer_is_opt_in_and_works_in_templates(self):
        for tag in ('loadjs', 'loadjsx'):
            html = self.render(
                '{% ' + tag + ' "/app.js" defer=True %}',
                {'asset_version': 'release-2'},
            )
            attrs = Element(html).elements[0][1]
            self.assertIn('defer', attrs)
            self.assertEqual(attrs['src'], '/app.js?v=release-2')
            self.assertNotIn(
                'defer',
                Element(
                    self.render('{% ' + tag + ' "/app.js" defer=False %}')
                ).elements[0][1],
            )

    def test_versions_replace_existing_v_and_preserve_query_and_fragment(self):
        url = '//cdn.example.org/app.js?lang=en&flag=&v=old&v=older&x=1&x=2#module'
        html = htk_tags.loadjs({'asset_version': 'build &" 2'}, url)
        parsed = urlsplit(Element(html).elements[0][1]['src'])
        self.assertEqual(parsed.netloc, 'cdn.example.org')
        self.assertEqual(parsed.fragment, 'module')
        self.assertEqual(
            parse_qs(parsed.query, keep_blank_values=True),
            {
                'lang': ['en'],
                'flag': [''],
                'v': ['build &" 2'],
                'x': ['1', '2'],
            },
        )
        self.assertIn('&amp;', html)

    def test_loadcss_versions_url_and_preserves_media(self):
        attrs = Element(
            self.render(
                '{% loadcss "/static/app.css?theme=dark#main" media="print" %}',
                {'asset_version': '17'},
            )
        ).elements[0][1]
        self.assertEqual(attrs['href'], '/static/app.css?theme=dark&v=17#main')
        self.assertEqual(attrs['media'], 'print')
        self.assertEqual(attrs['rel'], 'stylesheet')

    def test_lesscss_preserves_extension_rel_and_media(self):
        for context, ext, rel in [
            ({}, 'css', 'stylesheet'),
            (
                {'css_ext': 'less', 'css_rel': 'stylesheet/less'},
                'less',
                'stylesheet/less',
            ),
        ]:
            attrs = Element(
                htk_tags.lesscss(
                    {**context, 'asset_version': '22'},
                    '/static/app?theme=dark#main',
                    'screen',
                )
            ).elements[0][1]
            self.assertEqual(
                attrs['href'], '/static/app.' + ext + '?theme=dark&v=22#main'
            )
            self.assertEqual(attrs['rel'], rel)
            self.assertEqual(attrs['media'], 'screen')

    def test_no_version_leaves_urls_unversioned(self):
        for version in (None, ''):
            context = {'asset_version': version}
            self.assertEqual(
                Element(htk_tags.loadcss(context, '/app.css?x=#end')).elements[
                    0
                ][1]['href'],
                '/app.css?x=#end',
            )
            self.assertEqual(
                Element(htk_tags.lesscss(context, '/app')).elements[0][1][
                    'href'
                ],
                '/app.css',
            )

    @override_settings(STATIC_URL='/assets/')
    def test_loadstatic_uses_static_url_and_template_assignment(self):
        html = self.render(
            '{% loadstatic "icons/icon.svg" as url %}<img src="{{ url }}">',
            {'asset_version': '30'},
        )
        self.assertEqual(
            Element(html).elements[0][1]['src'], '/assets/icons/icon.svg?v=30'
        )

    def test_loadstatic_respects_storage_resolution(self):
        with patch(
            'htk.templatetags.htk_tags.static',
            return_value='https://cdn.example.org/app.abc123.css',
        ) as resolver:
            self.assertEqual(
                htk_tags.loadstatic({'asset_version': '40'}, 'app.css'),
                'https://cdn.example.org/app.abc123.css?v=40',
            )
            resolver.assert_called_once_with('app.css')

    def test_dynamic_attributes_are_escaped_not_injected(self):
        url = '/app.js" onload="alert(1)'
        for html, attr in [
            (htk_tags.loadjs({}, url), 'src'),
            (
                htk_tags.loadcss({}, url, media='screen" onload="alert(1)'),
                'href',
            ),
            (
                htk_tags.lesscss(
                    {'css_rel': 'stylesheet" onload="alert(1)'}, url
                ),
                'href',
            ),
        ]:
            elements = Element(html).elements
            self.assertEqual(len(elements), 1)
            self.assertNotIn('onload', elements[0][1])
            self.assertIn('&quot;', html)

    def test_direct_loadstatic_output_is_autoescaped(self):
        with patch(
            'htk.templatetags.htk_tags.static', return_value='/a?x=1&y=2'
        ):
            html = self.render('{% loadstatic "a" %}', {'asset_version': 'v'})
            self.assertEqual(html, '/a?x=1&amp;y=2&amp;v=v')

    def test_css_and_js_share_the_deployment_version(self):
        for version in ('release-1', 'release-2'):
            html = self.render(
                '{% loadcss "/app.css" %}{% loadjs "/app.js" defer=True %}',
                {'asset_version': version},
            )
            self.assertEqual(
                [
                    a.get('href', a.get('src'))
                    for _, a in Element(html).elements
                ],
                ['/app.css?v=' + version, '/app.js?v=' + version],
            )

    @override_settings(STATIC_URL='/assets/')
    def test_inline_static_paths_and_options_in_templates(self):
        for tag, attr, options in (
            ('loadcss', 'href', 'media="print"'),
            ('loadjs', 'src', 'defer=True'),
            ('loadjsx', 'src', 'defer=True'),
        ):
            with self.subTest(tag=tag):
                html = self.render(
                    '{% ' + tag + ' path static=True ' + options + ' %}',
                    {'path': 'app/site.js', 'asset_version': '42'},
                )
                attrs = Element(html).elements[0][1]
                self.assertEqual(attrs[attr], '/assets/app/site.js?v=42')
                if tag == 'loadcss':
                    self.assertEqual(attrs['media'], 'print')
                else:
                    self.assertIn('defer', attrs)
                    self.assertEqual(
                        attrs['type'],
                        'text/babel' if tag == 'loadjsx' else 'text/javascript',
                    )

    def test_url_mode_never_invokes_static_resolution(self):
        for tag, attr in (
            ('loadcss', 'href'),
            ('loadjs', 'src'),
            ('loadjsx', 'src'),
        ):
            for option in ('', ' static=False'):
                for url in (
                    'relative.js',
                    '/static/app.js',
                    'https://cdn.example.org/app.js',
                    '//cdn.example.org/app.js',
                ):
                    with self.subTest(tag=tag, option=option, url=url):
                        with patch(
                            'htk.templatetags.htk_tags.static'
                        ) as resolver:
                            html = self.render(
                                '{% ' + tag + ' path' + option + ' %}',
                                {'path': url, 'asset_version': 'v2'},
                            )
                            self.assertEqual(
                                Element(html).elements[0][1][attr],
                                url + '?v=v2',
                            )
                            resolver.assert_not_called()

    @override_settings(INSTALLED_APPS=['django.contrib.staticfiles'])
    def test_inline_static_uses_storage_url_before_versioning(self):
        resolved = (
            'https://cdn.example.org/app.abc123.js?x=1&x=2&empty=&v=old#module'
        )
        for tag, attr in (
            ('loadcss', 'href'),
            ('loadjs', 'src'),
            ('loadjsx', 'src'),
        ):
            for version in ('release-2', None, ''):
                with self.subTest(tag=tag, version=version):
                    with patch(
                        'django.contrib.staticfiles.storage.staticfiles_storage.url',
                        return_value=resolved,
                    ) as resolver:
                        html = self.render(
                            '{% ' + tag + ' "app.js" static=True %}',
                            {'asset_version': version},
                        )
                        resolver.assert_called_once_with('app.js')
                    url = Element(html).elements[0][1][attr]
                    if version:
                        parts = urlsplit(url)
                        self.assertEqual(parts.netloc, 'cdn.example.org')
                        self.assertEqual(parts.path, '/app.abc123.js')
                        self.assertEqual(parts.fragment, 'module')
                        self.assertEqual(
                            parse_qs(parts.query, keep_blank_values=True),
                            {'x': ['1', '2'], 'empty': [''], 'v': [version]},
                        )
                    else:
                        self.assertEqual(url, resolved)

    def test_inline_static_escapes_storage_urls(self):
        for tag, attr in (
            ('loadcss', 'href'),
            ('loadjs', 'src'),
            ('loadjsx', 'src'),
        ):
            with patch(
                'htk.templatetags.htk_tags.static',
                return_value='/asset.js" onload="bad',
            ):
                html = self.render('{% ' + tag + ' "app.js" static=True %}')
            elements = Element(html).elements
            self.assertEqual(len(elements), 1)
            self.assertEqual(elements[0][1][attr], '/asset.js" onload="bad')
            self.assertNotIn('onload', elements[0][1])

    def test_legacy_positional_options_are_unchanged(self):
        self.assertIn('media="print"', htk_tags.loadcss({}, '/a.css', 'print'))
        self.assertEqual(
            htk_tags.loadjs({}, '/a.jsx', True, True),
            htk_tags.loadjsx({}, '/a.jsx', True),
        )
