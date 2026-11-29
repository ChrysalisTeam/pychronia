"""
Permanent redirects from the former "/<lang>/cms/..." CMS urls to their new place at "/<lang>/...".

Page paths changed too (e.g. "jdr-chrysalis-descent" -> "jdr/chrysalis-descent"), so they go through
legacy_cms_urls.json (generated once, when the CMS database was migrated); any other path
(blog posts, categories, ...) only loses its "cms/" prefix.
"""

import json
from pathlib import Path

from django.http import HttpResponsePermanentRedirect

_LEGACY_MAP = json.loads((Path(__file__).parent / "legacy_cms_urls.json").read_text(encoding="utf-8"))


def redirect_legacy_cms_url(request, path):
    lang = request.LANGUAGE_CODE
    new_path = _LEGACY_MAP.get(lang, {}).get(path.strip("/"), path.strip("/"))
    target = "/%s/%s%s" % (lang, new_path, "/" if new_path else "")
    if request.META.get("QUERY_STRING"):
        target += "?" + request.META["QUERY_STRING"]
    return HttpResponsePermanentRedirect(target)
