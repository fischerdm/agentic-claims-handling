"""Builds the deep agent: model, tools, skills and the workspace filesystem.

Workspace filesystem (what the built-in ls/read_file/write_file tools see):

    /skills/   -> src/claims_agent/skills/ on disk   (read-only)
    /drafts/   -> outbox/ on disk                     (the only writable place)
    everything else -> in-memory scratch, discarded after the run (read-only too)

The SKILL.md explains this to the model; the permissions below enforce it,
so a confused model gets a 'permission denied' instead of writing somewhere wrong.
"""
from pathlib import Path

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain_anthropic import ChatAnthropic

from claims_agent.tools import CLAIMS_TOOLS

SKILLS_DIR = Path(__file__).parent / "skills"
OUTBOX_DIR = Path.cwd() / "outbox"  # run from the project root, like the backend

SYSTEM_PROMPT = """\
You are a claims assistant at an insurance company. You help claims handlers
by checking claims and preparing customer emails. You never send emails
yourself; a human reviews every draft.

The claims system, reached through the claims tools, is the only source of
truth about claims and their documents. Your workspace filesystem is separate
from it. Before working on a task, read the matching skill.
"""

PERMISSIONS = [
    FilesystemPermission(operations=["write"], paths=["/drafts/**"], mode="allow"),
    FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
]


def build_agent(model: str = "claude-opus-5-5"):
    OUTBOX_DIR.mkdir(exist_ok=True)
    backend = CompositeBackend(
        default=StateBackend(),
        routes={
            "/skills/": FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
            "/drafts/": FilesystemBackend(root_dir=OUTBOX_DIR, virtual_mode=True),
        },
    )
    llm = ChatAnthropic(model=model, max_tokens=16000, output_config={"effort": "medium"})
    return create_deep_agent(
        model=llm,
        tools=CLAIMS_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        skills=["/skills/"],
        backend=backend,
        permissions=PERMISSIONS,
        name="claims-bot",
    )
