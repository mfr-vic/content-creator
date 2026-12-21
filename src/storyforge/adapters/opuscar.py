"""lemo-opuscar (spec 9.5): code-rendered film styles at ``--size 1080x1920``."""

from storyforge.adapters.agents import AgentSkillRoute


class OpuscarRoute(AgentSkillRoute):
    name = "opuscar"
    component = "lemo-opuscar"
    skill = "lemo-opuscar"
    install_hint = "see docs/how-to/agent-skills.md"
