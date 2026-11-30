from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, re_path
from django.conf.urls.i18n import i18n_patterns
from django.http.response import HttpResponse

from djangocms_page_sitemap.sitemap import ExtendedSitemap
from djangocms_stories.sitemaps import StoriesSitemap

from pychronia_cms.legacy_urls import redirect_legacy_cms_url


admin.autodiscover()

ROBOTS_TEXT = """\
User-agent: *
Disallow: /static/
Allow: /static/*.css$
Allow: /static/*.js$
Allow: /static/MetalRadiance/img/
Allow: /static/FontAwesome/fonts/
Disallow: /media/
Disallow: *.pdf
Disallow: *.zip

Sitemap: https://chrysalis-games.diskover.me/sitemap.xml
"""


X_DEFAULT_LANGUAGE = "fr"


class HreflangMixin:
    """Adds <xhtml:link rel="alternate" hreflang=...> entries to the urls of a sitemap whose items
    are ONE object per (translatable thing, language), with translated slugs (so Django's native
    "i18n/alternates" support, which expects one object rendered in every language, can't be used).

    Items are grouped by `group_key()`; the alternates of an item are the sitemap locations of all
    the items of its group (itself included, as search engines require), so links are always
    reciprocal, and only existing/public/included translations are ever referenced."""

    def group_key(self, item):
        raise NotImplementedError

    def item_language(self, item):
        raise NotImplementedError

    def get_urls(self, page=1, site=None, protocol=None):
        urls = super().get_urls(page=page, site=site, protocol=protocol)
        # (the site is small, so a single sitemap page holds every url)
        groups = {}
        for url_info in urls:
            item = url_info["item"]
            groups.setdefault(self.group_key(item), {})[self.item_language(item)] = url_info["location"]
        for url_info in urls:
            translations = groups[self.group_key(url_info["item"])]
            if len(translations) < 2:
                continue  # untranslated, nothing to link
            alternates = [{"lang_code": lang, "location": loc} for lang, loc in sorted(translations.items())]
            if X_DEFAULT_LANGUAGE in translations:
                alternates.append({"lang_code": "x-default", "location": translations[X_DEFAULT_LANGUAGE]})
            url_info["alternates"] = alternates
        return urls


class HreflangPagesSitemap(HreflangMixin, ExtendedSitemap):
    def group_key(self, page_url):
        return page_url.page_id

    def item_language(self, page_url):
        return page_url.language


class PerLanguageStoriesSitemap(HreflangMixin, StoriesSitemap):
    """StoriesSitemap.items() resolves each PostContent's url in the *request* language, so it
    listed every post twice in that language and none in the other; resolve it in its own."""

    def group_key(self, postcontent):
        return postcontent.post_id

    def item_language(self, postcontent):
        return postcontent.language

    def items(self):
        items = super().items()
        for postcontent in items:
            self.url_cache[postcontent] = postcontent.get_absolute_url(postcontent.language)
        return items


sitemaps = {
    "cmspages": HreflangPagesSitemap,
    #'tags': TagSitemap,
    "blog": PerLanguageStoriesSitemap,
    #'authors': AuthorSitemap,
}

urlpatterns = [
    re_path(r"^robots.txt$", lambda r: HttpResponse(ROBOTS_TEXT, content_type="text/plain")),
    re_path(r"^sitemap\.xml$", sitemap, {"sitemaps": sitemaps}),
    re_path(r"^i18n/", include("django.conf.urls.i18n")),  # to set language
]

urlpatterns += i18n_patterns(
    # the admin MUST be language-prefixed (django CMS toolbar/preview/edit URLs rely on it to render
    # the right translation; unprefixed, the active language comes from cookie/Accept-Language instead)
    re_path(r"^admin/", admin.site.urls),
    # (r'^accounts/', include('userprofiles.urls')), # one-step registration
    # not needed, CMS does it: (r'^weblog/', include(...)),
    # url(r'^comments/', include('django.contrib.comments.urls')), useless ATM ?
    # former "/<lang>/cms/..." urls, kept alive for external links (MUST come before the CMS catch-all)
    re_path(r"^cms/(?P<path>.*)$", redirect_legacy_cms_url),
    # the CMS is served directly at "/<lang>/", its own catch-all pattern must stay last
    re_path(r"^", include("cms.urls")),
)

# Django Debug Toolbar
import debug_toolbar

urlpatterns += [
    re_path(r"^__debug__/", include(debug_toolbar.urls)),
]

# from pprint import pprint
# pprint(urlpatterns)

""" UNUSED MODULES
    # Uncomment the admin/doc line below and add 'django.contrib.admindocs'
    # to INSTALLED_APPS to enable admin documentation:
    # (r'^admin/doc/', include('django.contrib.admindocs.urls')),

    #(r'^admin/filebrowser/', include('filebrowser.urls')), # TO BE PUT BEFORE "admin/" !!
"""
