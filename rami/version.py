"""The app's version. Builds made from a release tag (GitHub workflow) write rami/_version.py
with that tag, e.g. "v1.2"; anything else (source, local or manual builds) is "dev"."""
try:
    from ._version import VERSION  # noqa: F401
except ImportError:
    VERSION = "dev"
