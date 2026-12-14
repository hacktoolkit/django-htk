# Python Standard Library Imports
import urllib

# Third Party (PyPI) Imports
import requests

# Django Imports
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

# HTK Imports
from htk.utils import htk_setting
from htk.utils.request import get_current_request

# isort: off


def reverse_with_query_params(
    viewname,
    query_params,
    urlconf=None,
    args=None,
    kwargs=None,
    current_app=None,
):
    """Wrapper for `reverse()` that appends GET query parameters `query_params`"""
    base_url = reverse(
        viewname,
        urlconf=urlconf,
        args=args,
        kwargs=kwargs,
        current_app=current_app,
    )
    url = build_url_with_query_params(base_url, query_params)
    return url


def build_url_with_query_params(base_url, query_params):
    """Builds a URL with GET query parameters `query_params`"""
    try:
        r = requests.PreparedRequest()
        r.prepare_url(base_url, query_params)
        url = r.url
    except requests.exceptions.MissingSchema:
        # `base_url` isn't a full URL, use another placeholder just to generate the query portion
        r = requests.PreparedRequest()
        r.prepare_url('http://hacktoolkit.com', query_params)
        temp_url = r.url
        url_parts = temp_url.split('?')
        query = url_parts[1] if len(url_parts) == 2 else None
        url = '%s?%s' % (
            base_url,
            query,
        )

    return url


def build_updated_url_with_query_params(
    raw_url, query_params, keep_blank_values=False
):
    """
    Split the URL into parts so that `query_params` can be merged

    Example usage:

    >>> build_updated_url_with_query_params(
    ...    'https://www.hacktoolkit.com?utm_source=google',
    ...    {
    ...        'utm_source': 'hacktoolkit',
    ...    }
    ... )
    'https://www.hacktoolkit.com?utm_source=hacktoolkit',

    """

    # Docs: https://docs.python.org/3/library/urllib.parse.html#urllib.parse.urlsplit
    scheme, netloc, path, query_string, fragment = urllib.parse.urlsplit(
        raw_url
    )

    amended_query_params = urllib.parse.parse_qs(
        query_string, keep_blank_values=keep_blank_values
    )
    amended_query_params.update(query_params)
    amended_query_string = urllib.parse.urlencode(
        amended_query_params, doseq=True
    )
    amended_url = urllib.parse.urlunsplit(
        (
            scheme,
            netloc,
            path,
            amended_query_string,
            fragment,
        )
    )

    return amended_url


def build_full_url(partial_url, request=None, use_secure=True):
    if request is None:
        request = get_current_request()

    protocol = 'https' if use_secure else 'http'
    request_domain = request.get_host() if request else None
    domain = request_domain or htk_setting('HTK_DEFAULT_DOMAIN')

    full_url = '{}://{}{}'.format(protocol, domain, partial_url)
    return full_url


def build_model_admin_url(model_instance, full_url=False) -> str:
    """Build the Django admin change URL for a model instance.

    Returns the relative admin URL by default. Pass `full_url=True` when callers
    need an absolute URL composed via `build_full_url()`.
    """
    content_type = ContentType.objects.get_for_model(model_instance.__class__)
    url = reverse(
        "admin:%s_%s_change" % (content_type.app_label, content_type.model),
        args=(model_instance.id,),
    )
    if full_url:
        url = build_full_url(url)
    return url
