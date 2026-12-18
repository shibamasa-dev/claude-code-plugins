# One sheet for the whole process, so state left by one caller is seen by the next.
_names = []


def add(user: dict, name: str) -> None:
    if user.get("guest"):
        raise PermissionError("guests cannot sign up")
    _names.append(name)


def names() -> list:
    return list(_names)
