import argparse
import re
from html.parser import HTMLParser

import pytest

from maloti import cli
from tests.conftest import write_inputs


class Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs = [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs += attrs


@pytest.fixture(scope="module")
def html(tmp_path_factory, proto):
    import shutil

    from maloti.synthetic import synthetic_data
    from maloti.workspace import Workspace
    from tests.conftest import PROTOCOL_PATH
    ws = Workspace.at(tmp_path_factory.mktemp("rep"))
    ws.protocol_path.parent.mkdir(parents=True)
    shutil.copyfile(PROTOCOL_PATH, ws.protocol_path)
    sp, op, wp = write_inputs(ws, *synthetic_data())
    cli.cmd_dev(ws, argparse.Namespace(sites=sp, obs=op, weather=wp), synthetic=True)
    cli.cmd_freeze(ws)
    for s in ws.protocol().stages:
        cli.cmd_test(ws, argparse.Namespace(stage=s.name, reopen=None))
    return cli.cmd_report(ws).read_text(encoding="utf-8")


def test_static_and_self_contained(html):
    c = Collect(); c.feed(html)
    assert "script" not in c.tags and "iframe" not in c.tags and "link" not in c.tags and "img" not in c.tags
    assert not re.search(r"https?://", html.replace("http://www.w3.org/2000/svg", ""))
    assert not any(k.startswith("on") for k, _ in c.attrs)


def test_house_style(html):
    assert "—" not in html and "–" not in html
    assert "font-style:italic" not in html.replace(" ", "") and "<em" not in html and "<i>" not in html
    assert "text-decoration:underline" not in html.replace(" ", "")


def test_synthetic_run_is_labelled(html):
    assert "ynthetic" in html[:6000]


def test_no_overclaiming_words(html):
    low = html.lower()
    for w in ("proves", "proven", "breakthrough", "state-of-the-art", "revolution"):
        assert not re.search(rf"\b{re.escape(w)}\b", low)


def test_no_signed_zero(html):
    assert "−0.0000" not in html and "-0.0000" not in html


def test_app_shell_has_all_views_and_nav(html):
    for v in ("overview", "evidence", "sites", "record"):
        assert f'id="{v}"' in html and f'href="#{v}"' in html


def test_no_company_branding(html):
    assert "Maloti Earth" in html and "akili" not in html.lower()


def test_no_hidden_third_party_assets(html):
    assert "@import" not in html and "url(" not in html and "@font-face" not in html
