"""Settings: init args > environment > .env > YAML file > secrets dir (spec section 4).

Every threshold the spec labels (proposed) lives here so it can be changed without code.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, ClassVar, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, PlainSerializer, SecretStr
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

DEFAULT_CONFIG = Path("config/storyforge.yaml")
# Same JSON on every OS, so exported schemas and config hashes in cache keys match.
FsPath = Annotated[Path, PlainSerializer(lambda p: p.as_posix(), return_type=str, when_used="json")]


class Group(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LLMSettings(Group):
    provider: Literal["anthropic", "fake", "fixture", "ollama"] = "anthropic"
    ideate_model: str = "claude-sonnet-5-5"
    script_model: str = "claude-opus-5-5"
    critique_model: str = "claude-haiku-5-5"
    arbitration_model: str = "claude-opus-5-5"
    ideate_effort: str = "medium"
    script_effort: str = "high"
    critique_effort: str = "medium"
    effort: str = "high"  # default for anything not listed
    max_tokens: int = 8000
    # Server-side refusal fallback (beta) for models that support it (Opus/Sonnet 5.5).
    refusal_fallback: bool = True
    fixtures_dir: FsPath = Path("tests/fixtures/llm")
    record: bool = False  # STORYFORGE_LLM__RECORD=1 writes real responses as fixtures
    ollama_base_url: str = "http://127.0.0.1:11434/v1"


class VoiceStudioSettings(Group):
    url: str = "http://127.0.0.1:3900"
    model: str = "tts-1"
    engine_component: str = "voicestudio-omnivoice"
    voice: str = "default"
    clone: bool = False
    consent_ref: str | None = None


class TTSSettings(Group):
    engine: Literal["kokoro", "voicestudio", "fake"] = "kokoro"
    voice: str = "af_heart"
    speed: float = 1.0
    lang_code: str = "a"
    pause_within_beat_ms: int = 200  # proposed: 150-250 ms
    pause_section_ms: int = 500  # proposed: 400-600 ms
    trim_threshold_db: float = -50.0
    aligner: Literal["native", "faster-whisper", "ctc"] = "native"
    min_match_ratio: float = 0.9  # proposed
    voicestudio: VoiceStudioSettings = VoiceStudioSettings()


class VisualsSettings(Group):
    routes: list[str] = ["stock_video", "stock_photo", "title_card"]
    stock_video_providers: list[str] = ["pexels", "pixabay"]
    stock_photo_providers: list[str] = ["pexels", "pixabay"]
    gameplay_dir: FsPath | None = None  # local free-to-use gameplay clips (spec 9.6a)
    max_download_mb: int = 200
    max_source_duration_s: float = 1800
    search_cache_hours: int = 24
    agent_budget_usd: float = 2.0
    agent_timeout_s: float = 3600
    title_card_colors: list[str] = ["0x1d3557", "0x457b9d", "0xe63946", "0x2a9d8f"]


class CaptionSettings(Group):
    mode: Literal["engage", "signal"] = "engage"
    max_words: int = 3
    max_chars: int = 18
    max_gap_s: float = 0.6
    font_name: str = "Montserrat ExtraBold"
    font_file: FsPath = Path("assets/fonts/Montserrat-ExtraBold.ttf")
    font_size: int = 84
    outline: int = 6
    shadow: int = 2
    y: int = 1250
    margin_x: int = 120  # 840 px line width centred at x=540
    highlight_bgr: str = "00E5FF"
    pop: bool = True


class SafeZone(Group):
    """Proposed default box (1080x1920 coordinates) from third-party estimates (spec 11)."""

    top: int = 260
    bottom: int = 1500
    left: int = 60
    right: int = 960


class AudioSettings(Group):
    target_lufs: float = -14.0
    true_peak_db: float = -1.5
    lra: float = 11.0
    tolerance_lu: float = 1.0  # proposed
    music_dir: FsPath | None = None
    music_gain_db: float = -15.0  # proposed: bed 12-18 dB below the voice


class VideoSettings(Group):
    width: int = 1080
    height: int = 1920
    fps: int = 30
    crf: int = 18
    preset: str = "slow"
    maxrate: str = "12M"
    bufsize: str = "24M"
    duration_tolerance_s: float = 0.5
    max_duration_s: float = 180.0


class VariationSettings(Group):
    window: int = 10
    max_reuse: dict[str, int] = {"style": 3, "arc": 4, "template": 3, "hook_archetype": 3}


class IdeateSettings(Group):
    n_directions: int = 8
    ideas_per_direction: int = 2
    novelty_min: float = 0.25
    pool_min_distance: float = 0.15
    min_pool: int = 6


class ScriptSettings(Group):
    words_per_minute: float = 155.0  # open question in the spec; configurable
    duration_tolerance: float = 0.25
    default_audience: str = "curious general audience, 18-45"
    default_platform: Literal["youtube_shorts", "tiktok", "reels"] = "youtube_shorts"
    default_duration_s: float = 45.0


class CritiqueSettings(Group):
    max_rounds: int = 2  # open question in the spec; configurable
    judge_samples: int = 3
    hook_pass: float = 7.0


class VerifySettings(Group):
    hook_window_s: float = 3.0
    contiguity_s: float = 0.5
    similarity_window: int = 10
    similarity_max: float = 0.6


class PublishSettings(Group):
    platforms: list[Literal["youtube", "tiktok", "instagram"]] = ["youtube"]
    privacy: Literal["private", "unlisted", "public"] = "private"
    dry_run: bool = True
    disclosure_default: bool = True
    category_id: str = "22"  # placeholder; look it up with videoCategories.list
    max_uploads_per_day: int = 3
    oauth_client_file: FsPath | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STORYFORGE_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        yaml_file=str(DEFAULT_CONFIG),
    )
    _yaml_path: ClassVar[Path] = DEFAULT_CONFIG

    commercial: bool = False
    runs_dir: FsPath = Path("runs")
    max_parallel: int = 2
    max_cost_usd: float = 2.0
    tool_timeout_s: float = 900.0
    principles_dir: FsPath = Path("principles")
    prompts_dir: FsPath = Path("prompts")
    components_file: FsPath = Path("config/components.yaml")
    cas_dir: FsPath | None = None  # cross-run cache; None = platformdirs user cache

    llm: LLMSettings = LLMSettings()
    tts: TTSSettings = TTSSettings()
    visuals: VisualsSettings = VisualsSettings()
    captions: CaptionSettings = CaptionSettings()
    safe_zone: SafeZone = SafeZone()
    audio: AudioSettings = AudioSettings()
    video: VideoSettings = VideoSettings()
    variation: VariationSettings = VariationSettings()
    ideate: IdeateSettings = IdeateSettings()
    script: ScriptSettings = ScriptSettings()
    critique: CritiqueSettings = CritiqueSettings()
    verify: VerifySettings = VerifySettings()
    publish: PublishSettings = PublishSettings()

    anthropic_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "STORYFORGE_ANTHROPIC_API_KEY"),
    )
    pexels_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("PEXELS_API_KEY", "STORYFORGE_PEXELS_API_KEY")
    )
    pixabay_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("PIXABAY_API_KEY", "STORYFORGE_PIXABAY_API_KEY"),
    )
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "STORYFORGE_GEMINI_API_KEY")
    )
    omnivoice_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("OMNIVOICE_API_KEY", "STORYFORGE_OMNIVOICE_API_KEY"),
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlConfigSettingsSource(settings_cls, yaml_file=cls._yaml_path),
            file_secret_settings,
        )

    def snapshot(self) -> dict[str, Any]:
        """Resolved non-secret settings, for ``config.snapshot.yaml`` and ``config_sha256``."""
        data = self.model_dump(mode="json", exclude=SECRET_FIELDS)
        return data

    def slice(self, keys: list[str]) -> dict[str, Any]:
        """The config keys one stage reads (dotted paths), for its cache key."""
        snap = self.snapshot()
        out: dict[str, Any] = {}
        for key in sorted(keys):
            cur: Any = snap
            for part in key.split("."):
                cur = cur[part]
            out[key] = cur
        return out


SECRET_FIELDS = {
    "anthropic_api_key",
    "pexels_api_key",
    "pixabay_api_key",
    "gemini_api_key",
    "omnivoice_api_key",
}


def load_settings(config: Path | None = None, **overrides: Any) -> Settings:
    """Load settings with ``config`` as the YAML layer (missing file = no YAML layer)."""
    path = config or DEFAULT_CONFIG
    cls = type("Settings", (Settings,), {"_yaml_path": path})
    settings: Settings = cls(**overrides)
    return settings
