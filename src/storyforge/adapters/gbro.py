"""gbro-collage-broll (spec 9.6): one halftone collage clip per line, 720x1280, 24 fps, 5 s.

Gate 1 (metaphor) is meant to be an LLM call recorded as a Decision; gate 2 needs a still from
an image generator or a human; gate 3 runs ``scripts/generate_video.py`` with
``"model": "gemini-omni-1.1-flash"``. The collect step checks 720x1280, 24/1 fps, about 5 s and
zero audio streams, and upscales with ``scale=1080:1920:flags=lanczos`` in assemble.
"""

from storyforge.adapters.agents import AgentSkillRoute


class GbroRoute(AgentSkillRoute):
    name = "gbro"
    component = "gbro-collage-broll"
    skill = "gbro-collage-broll"
    install_hint = "see docs/how-to/agent-skills.md"
