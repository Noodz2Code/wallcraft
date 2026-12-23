"""Settings changed through the interface must reach the engine as real enum members."""

import pytest

from conftest import pump
from test_controller import engine  # noqa: F401 - fixture

pytest.importorskip("PySide6")

from wallcraft.config import FitMode, Mode, RuleAction, TriggerKind  # noqa: E402


@pytest.fixture
def ctx(engine):  # noqa: F811
    from wallcraft import paths
    from wallcraft.services.posters import PosterService
    from wallcraft.services.thumbnails import ThumbnailCache
    from wallcraft.ui.context import AppContext

    ctl, backend, store, _files = engine
    thumbs = ThumbnailCache(paths.thumbnail_dir(), PosterService(paths.poster_dir()))
    return AppContext(store, backend, ctl.library, thumbs, ctl)


def choose(combo, text):
    index = combo.findText(text)
    assert index >= 0, f"no entry {text!r}"
    combo.setCurrentIndex(index)


def test_choosing_slideshow_in_the_sidebar_starts_it(ctx):
    from wallcraft.ui.main_window import NowShowing

    ctx.store.config.slideshow.shuffle = False
    sidebar = NowShowing(ctx)
    choose(sidebar._mode, "Slideshow")
    pump(100)
    assert ctx.store.config.mode is Mode.SLIDESHOW
    assert ctx.controller.current_static["m1"], "the slideshow should show its first wallpaper right away"
    assert ctx.controller.slideshow_next_change() is not None


def test_rule_chosen_on_the_performance_page_is_applied(ctx):
    from wallcraft.rules import SystemState
    from wallcraft.ui.pages.performance import PerformancePage

    page = PerformancePage(ctx)
    ctx.controller.backend.state = SystemState(has_battery=True, on_battery=True, battery_percent=80)
    choose(page._combos["on_battery"], RuleAction.STOP.label)
    assert ctx.store.config.performance.on_battery is RuleAction.STOP
    assert ctx.controller.decisions["m1"].action is RuleAction.STOP


def test_fit_and_trigger_choices_are_enum_members(ctx):
    from wallcraft.ui.pages.settings import SettingsPage
    from wallcraft.ui.pages.timeofday import TimeOfDayPage

    choose(SettingsPage(ctx)._fit, "Center")
    assert ctx.store.config.general.fit is FitMode.CENTER
    page = TimeOfDayPage(ctx)
    choose(page._rows[0].trigger, "Sunset")
    assert ctx.store.config.time_of_day.slots[0].trigger is TriggerKind.SUNSET


def test_playlist_folder_leaves_out_folders_with_a_similar_name(tmp_path, qapp, wallcraft_home):
    from wallcraft import paths
    from wallcraft.library import Kind, MediaItem
    from wallcraft.services.config_store import ConfigStore
    from wallcraft.services.library_service import LibraryService
    from wallcraft.services.slideshow_service import SlideshowService

    inside, similar = tmp_path / "nature" / "a.jpg", tmp_path / "nature2" / "b.jpg"
    for f in (inside, similar):
        f.parent.mkdir()
        f.write_bytes(b"x")
    store = ConfigStore(paths.config_file())
    library = LibraryService(store)
    library._items = [MediaItem(str(f), Kind.IMAGE) for f in (inside, similar)]
    store.config.slideshow.use_library = False
    store.config.slideshow.items = [str(inside.parent)]
    assert SlideshowService(store, library).items() == [str(inside)]
