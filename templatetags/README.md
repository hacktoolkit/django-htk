# Template Tags

Django template filters and tags for common operations.

## Quick Start

```django
{% load htk_tags %}

<!-- Markdown conversion -->
{{ text|markdownify }}

<!-- Base64 encoding/decoding -->
{{ data|btoa }}
{{ encoded|atob }}

<!-- Phone formatting -->
{{ phone_number|phonenumber:"US" }}

<!-- QR codes -->
{% qrcode_image_url text as qr_url %}
<img src="{{ qr_url }}" alt="QR Code">
```

## Available Tags

### Text Processing

```django
<!-- Markdown to HTML -->
{{ markdown_text|markdownify }}

<!-- Obfuscate text (hide from bots) -->
{{ secret_text|obfuscate }}

<!-- Obfuscate email link -->
{{ email|obfuscate_mailto }}

<!-- Format phone number -->
{{ "2025551234"|phonenumber:"US" }}
```

### Encoding/Decoding

```django
<!-- Base64 encode -->
{{ text|btoa }}

<!-- Base64 decode -->
{{ encoded|atob }}
```

### Django Settings

```django
<!-- Get Django setting -->
{% get_django_setting "DEBUG" as debug_mode %}
{% if debug_mode %}
  <div>Debug mode enabled</div>
{% endif %}
```

### Asset Versions

All asset tags use `asset_version` from the template context. HTK's normal
view helpers supply it; the deployment asset-version update script refreshes
it. A missing/empty version leaves URLs unversioned.

```django
{% load static htk_tags %}

<!-- A versioned URL for any asset, resolved through Django static storage -->
{% loadstatic "images/logo.svg" as logo_url %}
<img src="{{ logo_url }}" alt="Logo">

<!-- Resolve storage-relative paths inline (including CDN/hashed URLs) -->
{% loadcss "app/site.css" static=True %}
{% loadjs "app/site.js" static=True defer=True %}
{% loadjsx "app/widget.jsx" static=True defer=True %}

<!-- Without static=True, loaders still accept already-resolved URLs -->
{% static "app/site.css" as css_url %}
{% loadcss css_url %}
{% static "app/site.js" as js_url %}
{% loadjs js_url defer=True %}

<!-- Optional media and JSX -->
{% loadcss "/static/app/print.css" media="print" %}
{% loadjsx "/static/app/widget.jsx" defer=True %}

<!-- LESS/CSS takes an extensionless URL, as before -->
{% lesscss "/static/app/site" %}
```

- `loadstatic` returns a URL rather than an HTML element and honors Django's
  configured static storage (including CDN/hashed URLs). Pass a storage-relative
  path, just as with Django's `static` tag.
- `loadcss`, `loadjs`, and `loadjsx` accept an already-resolved URL by default.
  Omitting `static` (or passing `static=False`) preserves that behavior, including
  absolute/external URLs. With `static=True`, pass a storage-relative path, not
  a `/static/` URL: Django resolves it before deployment versioning is applied.
  This keyword-only option avoids a separate `{% static ... as ... %}` step;
  only `{% load htk_tags %}` is needed for the inline form.
- `loadstatic` and `lesscss` retain their existing behavior; the new option is
  supported only by `loadcss`, `loadjs`, and `loadjsx`.
- `lesscss` retains `css_ext` (default `css`), `css_rel` (default `stylesheet`),
  and optional `media`. It now appends the deployment version too. Do not include
  `.css` in its input, or the extension would be appended twice.
- Existing `loadjs`/`loadjsx` calls remain synchronous unless `defer=True` is
  explicitly supplied. The existing positional `jsx` argument to `loadjs`
  retains its meaning.
- URL queries and fragments are preserved, including repeated/blank query
  values. An existing `v` parameter is replaced, not duplicated. Versions are
  URL-encoded, and generated HTML attributes are escaped.

Focused tests in a configured host project:

```bash
python manage.py test htk.templatetags.test_assets
```

### Template Rendering

```django
<!-- Render template string -->
{% render_string template_string with context_var=value %}
```

### Redirect Links

```django
<!-- Create redirect link -->
{% redir "example.com" %}

<!-- Create truncated redirect link -->
{% redir_trunc "https://example.com/very/long/url" max_length=30 %}
```

## Common Patterns

### Dynamic Content with Markdown

```django
<div class="content">
  {{ post.content|markdownify }}
</div>
```

### Email Obfuscation

```django
<!-- Prevent email harvesting -->
<p>Contact us: {{ "support@example.com"|obfuscate_mailto }}</p>
```

### QR Code Generation

```django
{% qrcode_image_url request.build_absolute_uri as qr_url %}
<img src="{{ qr_url }}" alt="Share this page">
```

### HTTP Header Formatting

```django
{% http_header "CONTENT_TYPE" %}
```
