"""The news outlets that can be collected."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Outlet:
    """A WordPress news site and the main language it publishes in."""

    name: str
    base_url: str
    language: str

    @property
    def posts_endpoint(self) -> str:
        """Address of the WordPress REST API list of posts."""
        return f"{self.base_url}/wp-json/wp/v2/posts"


OUTLETS: dict[str, Outlet] = {
    outlet.name: outlet
    for outlet in (
        Outlet("onlinekhabar_ne", "https://www.onlinekhabar.com", "ne"),
        Outlet("onlinekhabar_en", "https://english.onlinekhabar.com", "en"),
    )
}


def get_outlet(name: str) -> Outlet:
    """Look up an outlet by name."""
    try:
        return OUTLETS[name]
    except KeyError:
        known = ", ".join(sorted(OUTLETS))
        raise ValueError(f"Unknown outlet '{name}'. Choose one of: {known}") from None
