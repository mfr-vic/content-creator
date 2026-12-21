"""onetake (spec 9.4): continuous-take films. Non-commercial licence: the licence gate refuses
it in commercial runs, and the route refuses itself as well."""

from storyforge.adapters.agents import AgentSkillRoute


class OnetakeRoute(AgentSkillRoute):
    name = "onetake"
    component = "onetake"
    skill = "onetake"
    install_hint = "see docs/how-to/agent-skills.md"
    non_commercial = True
