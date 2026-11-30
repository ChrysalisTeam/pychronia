from pychronia_game.common import *
from pychronia_game.datamanager.abstract_game_view import AbstractGameView, register_view
from pychronia_game import forms
from django.http import Http404, HttpResponseRedirect, HttpResponse
import base64
import binascii
import json

from pychronia_game.forms import HiddenClueForm
from pychronia_game.utilities import mediaplayers
from pychronia_game.datamanager.abstract_form import AbstractGameForm
from django import forms as django_forms


@register_view(access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Static World Map"))
def view_world_map_static(request, template_name="information/world_map_static.html"):
    return render(
        request,
        template_name,
        {
            "world_map_image": request.datamanager.get_global_parameter("world_map_image"),
            "world_map_image_bw": request.datamanager.get_global_parameter("world_map_image_bw"),
        },
    )


@register_view
class DynamicWorldMapView(AbstractGameView):
    TITLE = gettext_lazy("Dynamic World Map")
    NAME = "view_world_map_dynamic"

    TEMPLATE = "information/world_map_dynamic.html"

    ACCESS = UserAccess.anonymous
    REQUIRES_CHARACTER_PERMISSION = False
    REQUIRES_GLOBAL_PERMISSION = True

    def get_template_vars(self, previous_form_data=None):
        all_locations = self.datamanager.get_locations()
        world_map = self.datamanager.get_global_parameter("world_map_image")
        summary_fallback = ""  ##_("No description")
        return dict(all_locations=all_locations, world_map_image=world_map, summary_fallback=summary_fallback)


view_world_map_dynamic = DynamicWorldMapView.as_view


@register_view
class StaticPageView(AbstractGameView):
    """
    This view allows one to see ANY static page on its own, without any permission checking
    (just a "private link" notion), except hidden clues, which only the game master may see here
    (others must find their clue code, see HiddenClueView).
    """

    TITLE = gettext_lazy("Article")
    NAME = "view_static_page"

    TEMPLATE = "information/view_static_page.html"

    ACCESS = UserAccess.anonymous
    REQUIRES_CHARACTER_PERMISSION = False
    REQUIRES_GLOBAL_PERMISSION = False

    def get_template_vars(self, previous_form_data=None):
        page_id = self.kwargs.get("page_id")

        if not page_id or page_id not in self.datamanager.static_pages:
            # print(">>>>", page_id, list(self.datamanager.static_pages.keys()))
            raise Http404  # unexisting static page

        entry = self.datamanager.static_pages[page_id]

        if entry.get("clue_code") and not self.datamanager.is_master():
            raise Http404  # hidden clue, only readable with its clue code

        return dict(entry=entry)


view_static_page = StaticPageView.as_view


@register_view
class HiddenClueView(AbstractGameView):
    """
    This view allows anyone (even anonymous) to access a specific entry of the static pages, thanks to
    its category and a short "clue code" exactly matching one of its keywords.
    """

    TITLE = gettext_lazy("Clue")
    NAME = "view_hidden_clue"

    TEMPLATE = "information/view_hidden_clue.html"

    ACCESS = UserAccess.anonymous
    REQUIRES_CHARACTER_PERMISSION = False
    REQUIRES_GLOBAL_PERMISSION = False

    def get_template_vars(self, previous_form_data=None):
        clue_category = self.request.POST.get("clue_category")
        clue_code = self.request.POST.get("clue_code")

        clue_content = ""
        if clue_category and clue_code:
            try:
                clue_content = self.datamanager.get_hidden_clue_content(
                    clue_category=clue_category, clue_code=clue_code
                )
            except NormalUsageError as exc:
                self.datamanager.user.add_warning(str(exc))  # Should have proper information!

        return dict(clue_content=clue_content, clue_form=HiddenClueForm())

    def _process_html_post_data(self):
        """We bypass normal form processing, here."""
        return dict(result=None, form_data=None)


view_hidden_clue = HiddenClueView.as_view


class EnyclopediaIndexVisibilityForm(AbstractGameForm):
    is_index_visible = django_forms.BooleanField(label=gettext_lazy("Full Index Visibility"), required=False)

    def __init__(self, datamanager, *args, **kwargs):
        super().__init__(datamanager, *args, **kwargs)
        self.fields["is_index_visible"].initial = datamanager.is_encyclopedia_index_visible()


@register_view
class EncyclopediaView(AbstractGameView):
    TITLE = gettext_lazy("Encyclopedia")
    NAME = "view_encyclopedia"

    # Place here dashboard forms that don't have their own containing view! #
    ADMIN_ACTIONS = dict(
        set_encyclopedia_index_visibility=dict(
            title=gettext_lazy("Set encyclopedia index visibility"),
            form_class=EnyclopediaIndexVisibilityForm,
            callback="set_encyclopedia_index_visibility",
        )
    )

    TEMPLATE = "information/encyclopedia.html"

    ACCESS = UserAccess.anonymous
    REQUIRES_CHARACTER_PERMISSION = False
    REQUIRES_GLOBAL_PERMISSION = False

    def _generate_articles_index(self, index_article_ids):
        """index_article_ids might be None, and contain ids of articles which don't exist anymore (ignored)"""
        _pages = self.datamanager.get_static_pages_for_category(self.datamanager.ENCYCLOPEDIA_CATEGORY)
        index_article_ids = index_article_ids or []
        articles_index = [
            (index_article_id, _pages[index_article_id].get("title"))
            for index_article_id in index_article_ids
            if index_article_id in _pages
        ]
        articles_index.sort(
            key=lambda x: x[1]
        )  # sort by title (even is some might be None, resulting in 'identifier' to be shown instead)
        return articles_index

    def _process_standard_request(self, request, current_article_id=None):
        """
        We bypass standard GameView processing here.
        """
        ## set_encyclopedia_index_visibility

        """
        No need for novelty management in here - normal "visited link" browser system will do it.
        """
        dm = self.datamanager

        def _conditionally_update_known_article_ids(ids_list):
            assert isinstance(ids_list, list)
            assert all(isinstance(i, str) for i in ids_list)
            if dm.is_character() and dm.is_game_writable():  # not for master or anonymous!!
                dm.update_character_known_article_ids(article_ids=ids_list)
                # print ("Really IN _conditionally_update_known_article_ids", ids_list, self.datamanager.user.username)

        search_string = None
        search_results_ids = None
        entry = None  # current article data

        if current_article_id:
            entry = dm.get_encyclopedia_entry(current_article_id)  # entry dict or None
            if not entry:
                dm.user.add_error(_("Sorry, no encyclopedia article has been found for id '%s'") % current_article_id)
            else:
                # we store the normalized id, since fetching of the entry is case-insensitive
                _conditionally_update_known_article_ids([current_article_id.lower().strip()])
        else:
            search_string = utilities.get_request_param(
                request, "search"
            )  # needn't appear in browser history, but GET needed for encyclopedia links
            if search_string:
                search_results_ids = dm.get_encyclopedia_matches(search_string)
                if not search_results_ids:
                    dm.user.add_error(
                        _("Sorry, no matching encyclopedia article has been found for '%s'") % search_string
                    )
                else:
                    assert not isinstance(search_results_ids, str)  # already a list
                    _conditionally_update_known_article_ids(search_results_ids)
                    if len(search_results_ids) == 1:
                        dm.user.add_message(_("Your search has led to a single article, below."))
                        return HttpResponseRedirect(
                            redirect_to=game_view_url(
                                "pychronia_game.views.view_encyclopedia",
                                datamanager=dm,
                                current_article_id=search_results_ids[0],
                            )
                        )

        # NOW only retrieve article ids, since known article ids have been updated if necessary
        index_article_ids = None
        if dm.is_encyclopedia_index_visible() or dm.is_master():  # master ALWAYS sees everything
            index_article_ids = dm.get_encyclopedia_article_ids()
        elif dm.is_character():
            index_article_ids = dm.get_character_known_article_ids()
        else:
            assert dm.is_anonymous()  # we leave article_ids to []

        articles_index = self._generate_articles_index(index_article_ids)

        search_results = self._generate_articles_index(search_results_ids)

        return TemplateResponse(
            request=request,
            template=self.TEMPLATE,
            context={
                "page_title": _("Pangea Encyclopedia"),
                "articles_index": articles_index,
                "current_article_id": current_article_id,
                "entry": entry,
                "search_string": search_string,
                "search_results": search_results,
            },
        )

    def set_encyclopedia_index_visibility(self, is_index_visible):
        assert is_index_visible in (True, False)
        self.datamanager.set_encyclopedia_index_visibility(value=is_index_visible)
        return _("Encyclopedia index visibility has now been set to %s") % int(is_index_visible)


view_encyclopedia = EncyclopediaView.as_view


def _encode_audio_id(audio_id):
    return base64.urlsafe_b64encode(audio_id.encode("utf8")).decode("ascii")


def _decode_audio_id(encoded_audio_id):
    """Raises ValueError if the encoded id is invalid."""
    try:
        return base64.urlsafe_b64decode(encoded_audio_id.encode("ascii")).decode("utf8")
    except (TypeError, AttributeError, UnicodeError, binascii.Error) as e:
        raise ValueError("Invalid audio id %r" % encoded_audio_id) from e


# we don't put any security there, at worst a pirate might play with this and prevent playing
# some audio notifications, but it's neither critical nor discreet
@register_view(
    access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Ajax Audio Message Finished")
)
def ajax_notify_audio_message_finished(request, requires_global_permission=False):
    try:
        audio_id = _decode_audio_id(request.GET.get("audio_id", None))
    except ValueError:
        return HttpResponse("ERROR")

    res = request.datamanager.notify_audio_message_termination(audio_id)

    return HttpResponse("OK" if res else "IGNORED")
    # in case of error, a "500" code will be returned (should never happen here)


# we don't put any security there either
@register_view(
    access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Ajax Next Audio Message")
)
def ajax_get_next_audio_message(request):
    radio_is_on = request.datamanager.get_global_parameter("radio_is_on")

    next_audio_id = fileurl = None

    if radio_is_on:
        audio_id = request.datamanager.get_next_audio_message()
        if audio_id:
            fileurl = determine_asset_url(
                request.datamanager.get_audio_message_properties(audio_id), absolute=False
            )  # same-origin url for the HTML5 player
            next_audio_id = _encode_audio_id(audio_id)

    response = json.dumps([next_audio_id, fileurl or None])
    return HttpResponse(response, content_type="application/json")


@register_view(access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Pangea Webradio"))
def personal_webradio_page(request, template_name="information/web_radio_page.html"):
    dm = request.datamanager
    current_playlist = dm.get_all_next_audio_messages()
    current_audio_messages = [dm.get_audio_message_properties(audio_id) for audio_id in current_playlist]

    return render(
        request,
        template_name,
        {
            "page_title": _("Pangea Webradio"),
            "playlist": current_audio_messages,
        },
    )


@register_view(access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Webradio Popup"))
def personal_webradio_popup(request, template_name="information/web_radio_popup.html"):
    return render(request, template_name)


@register_view(access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Ajax Radio Playlist"))
def ajax_get_radio_playlist(request):
    """
    Current playlist of the personal webradio (popup and page), periodically polled by the player.

    The "listening" GET parameter tells us whether the player is actually playing,
    in which case the current playlist is marked as read for the user.
    """
    dm = request.datamanager

    playlist = []
    radio_is_on = dm.get_global_parameter("radio_is_on")  # switched by the "Turn Radio On/Off" admin buttons
    for audio_id in dm.get_all_next_audio_messages() if radio_is_on else []:
        properties = dm.get_audio_message_properties(audio_id)
        fileurl = determine_asset_url(properties, absolute=False)  # same-origin url for the HTML5 player
        if fileurl:
            playlist.append(dict(id=audio_id, url=fileurl, title=properties["title"]))

    if request.GET.get("listening") == "1" and playlist and dm.is_game_writable():
        if not dm.has_read_current_playlist():  # avoids useless DB transactions on each polling
            dm.mark_current_playlist_read()

    response = json.dumps(dict(playlist=playlist))
    return HttpResponse(response, content_type="application/json")


@register_view(access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Radio Station"))
def public_webradio(request, template_name="information/web_radio_public.html"):
    access_authorized = False

    if request.method == "POST":
        with action_failure_handler(request, _("You're listening to Pangea Radio.")):
            frequency = request.POST.get("frequency", None)
            if frequency:
                frequency = frequency.strip()
            request.datamanager.check_radio_frequency(frequency)  # raises UsageError on failure
            access_authorized = True

    if access_authorized:
        form = None
    else:
        form = forms.RadioFrequencyForm()

    assert (form and not access_authorized) or (not form and access_authorized)

    return render(
        request, template_name, {"page_title": _("Radio Station"), "access_authorized": access_authorized, "form": form}
    )


@register_view(access=UserAccess.authenticated, requires_global_permission=False, title=gettext_lazy("Personal Files"))
def personal_folder(request, template_name="information/personal_folder.html"):
    user = request.datamanager.user

    try:
        personal_files = request.datamanager.get_personal_files(absolute_urls=True)

    except OSError:
        personal_files = []
        user.add_error(_("Your personal folder is unreachable."))

    files_to_display = list(zip([os.path.basename(file) for file in personal_files], personal_files))

    if not files_to_display:
        user.add_message(_("You currently don't have any files in your personal folder."))

    return render(
        request,
        template_name,
        {
            "page_title": _("Personal Folder"),
            "files": files_to_display,
            "display_maintenance_notice": True,  # upload disabled notification
        },
    )


# This page is meant for inclusion in pages offering all the required css/js files !
@register_view(access=UserAccess.authenticated, requires_global_permission=False, title=gettext_lazy("View Media"))
def view_media(request, template_name="utilities/view_media.html"):
    fileurl = utilities.get_request_param(request, "url", None)
    autostart = utilities.get_request_param(request, "autostart", "false") == "true"

    # this url comes straight from the query string, so we only accept game files of our own site,
    # with a valid security hash (else: links running javascript, embedding of external contents...)
    if fileurl and mediaplayers.is_own_game_file_url(fileurl):
        media_player = mediaplayers.build_proper_viewer(fileurl, autostart=autostart)
    else:
        media_player = "<p>" + _("You must provide a valid media url.") + "</p>"

    return render(request, template_name, {"media_player": media_player})


@register_view(
    access=UserAccess.authenticated, requires_global_permission=False, title=gettext_lazy("Encrypted Folder")
)
def encrypted_folder(
    request,
    folder,
    entry_template_name="information/encrypted_folder.html",
    display_template_name="information/personal_folder.html",
):
    if not request.datamanager.encrypted_folder_exists(folder):
        raise Http404

    user = request.datamanager.user
    files = None

    if request.method == "POST":
        form = forms.CleartextPasswordForm(request.POST)
        if form.is_valid():
            password = form.cleaned_data["simple_password"].lower()  # normalized !

            with action_failure_handler(request, _("Folder decryption successful.")):
                files = request.datamanager.get_encrypted_files(user.username, folder, password, absolute_urls=False)
                form = None  # triggers the display of files

    else:
        form = forms.CleartextPasswordForm()

    if form:
        return render(
            request,
            entry_template_name,
            {"page_title": _("Encrypted archive '%s'") % folder, "password_form": form, "folder": folder},
        )

    else:  # necessarily, we've managed to decrypt the folder
        assert files is not None
        files_to_display = list(zip([os.path.basename(myfile) for myfile in files], files))

        if not files_to_display:
            user.add_message(_("No files were found in the folder."))

        return render(
            request,
            display_template_name,
            {
                "page_title": _("Decrypted archive"),
                "files": files_to_display,
                "display_maintenance_notice": False,  # upload disabled notification
            },
        )


@register_view(
    access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Forbidden Area Entrance")
)
def enigma_runes_puzzle(request, template_name="information/enigma_runes_puzzle.html"):
    return render(request, template_name, {})


@register_view(
    access=UserAccess.anonymous, requires_global_permission=False, title=gettext_lazy("Song of Treasure Mill")
)
def enigma_runes_cards(request, template_name="information/enigma_runes_cards.html"):
    return render(request, template_name, {})
