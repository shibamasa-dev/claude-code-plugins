from dataclasses import dataclass, field

TITLE_MAX = 120


@dataclass
class User:
    id: str
    team: str
    role: str  # "viewer" or "editor"


@dataclass
class Note:
    id: str
    team: str
    author: str
    title: str
    text: str
    created: str
    private: bool = False
    tags: list = field(default_factory=list)

    def __post_init__(self):
        if len(self.title) > TITLE_MAX:
            raise ValueError("TITLE_TOO_LONG")
