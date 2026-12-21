from pathlib import Path

from storyforge.licence.gate import (
    EXIT_GATE,
    Registry,
    check_assets,
    check_config,
    check_python_licences,
    main,
)
from storyforge.models.common import Asset
from storyforge.settings import load_settings

REG = Registry.load(Path("config/components.yaml"))


def test_commercial_ok_fixture_passes() -> None:
    assert main(["--commercial", "--config", "tests/fixtures/config_commercial_ok.yaml"]) == 0


def test_commercial_with_non_commercial_components_is_refused() -> None:
    code = main(["--commercial", "--config", "tests/fixtures/config_commercial_with_nc.yaml"])
    assert code == EXIT_GATE


def test_same_config_only_warns_when_non_commercial() -> None:
    s = load_settings(Path("tests/fixtures/config_commercial_with_nc.yaml"))
    res = check_config(s, REG, commercial=False)
    assert not res.errors
    assert any("onetake" in w for w in res.warnings)


def test_unverified_anthropic_terms_block_commercial_runs() -> None:
    s = load_settings(Path("config/storyforge.yaml"))
    res = check_config(s, REG, commercial=True)
    assert any("anthropic-api" in e and "not verified" in e for e in res.errors)


def test_asset_licences() -> None:
    nc = Asset(
        path="05_visuals/assets/x.mp4",
        sha256="0" * 64,
        licence="uploader-label",
        commercial_use=False,
        component="gameplay-clips",
    )
    assert check_assets([nc], REG, commercial=True).errors
    assert not check_assets([nc], REG, commercial=False).errors


def test_python_licences_need_override_for_empty_metadata() -> None:
    entries = [{"Name": "jinja2", "License": "UNKNOWN"}, {"Name": "x", "License": "MIT License"}]
    assert check_python_licences(entries, {}, commercial=True).errors
    assert not check_python_licences(entries, {"jinja2": "BSD-3-Clause"}, commercial=True).errors
    gpl = [{"Name": "y", "License": "GNU General Public License v3"}]
    assert check_python_licences(gpl, {}, commercial=True).errors
