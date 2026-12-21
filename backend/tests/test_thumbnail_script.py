"""Tests for scripts/11_pdf_thumbnails.py decision helpers."""

import importlib.util
import os

_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts",
    "11_pdf_thumbnails.py",
)
_spec = importlib.util.spec_from_file_location("pdf_thumbnails", _SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


class TestNeedsThumbnail:
    def test_no_metadata_needs_render(self):
        assert mod.needs_thumbnail(None, force=False)

    def test_empty_metadata_needs_render(self):
        assert mod.needs_thumbnail({}, force=False)

    def test_existing_file_skipped(self):
        meta = {"thumbnail_path": "/x/y.png"}
        assert not mod.needs_thumbnail(meta, force=False, isfile=lambda p: True)

    def test_stale_path_re_renders(self):
        meta = {"thumbnail_path": "/gone/y.png"}
        assert mod.needs_thumbnail(meta, force=False, isfile=lambda p: False)

    def test_force_overrides_existing(self):
        meta = {"thumbnail_path": "/x/y.png"}
        assert mod.needs_thumbnail(meta, force=True, isfile=lambda p: True)


class TestBuildCmd:
    def test_renders_first_page_only(self):
        cmd = mod.build_cmd("/a/doc.pdf", "/t/out", 640)
        assert cmd[0] == "pdftoppm"
        f_idx = cmd.index("-f")
        l_idx = cmd.index("-l")
        assert cmd[f_idx + 1] == "1" and cmd[l_idx + 1] == "1"

    def test_singlefile_no_page_suffix(self):
        cmd = mod.build_cmd("/a/doc.pdf", "/t/out", 640)
        assert "-singlefile" in cmd

    def test_scale_propagates(self):
        cmd = mod.build_cmd("/a/doc.pdf", "/t/out", 480)
        assert cmd[cmd.index("-scale-to") + 1] == "480"

    def test_src_and_prefix_positional_order(self):
        cmd = mod.build_cmd("/a/doc.pdf", "/t/out", 640)
        assert cmd[-2:] == ["/a/doc.pdf", "/t/out"]
