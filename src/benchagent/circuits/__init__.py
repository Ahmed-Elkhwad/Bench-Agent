"""Reference circuit designs, separate from the simulated DUT."""

from importlib.resources import files


def load_reference(name: str) -> str:
    """Read a named reference circuit from the package's .cir resources."""
    if not name or any(
        character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
        for character in name
    ):
        raise ValueError("Circuit name must contain only letters, numbers, underscores or hyphens")
    return files(__package__).joinpath(f"{name}.cir").read_text(encoding="utf-8")
