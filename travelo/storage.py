"""Static file storage that puts a content hash in every file name.

nginx serves ``/static/`` with ``expires 30d``, which is only safe when the URL
of a file changes as soon as its content does.  Without that, a visitor who
loaded the site once keeps the old stylesheet for a month - exactly the bug that
made the previous/next cards on a blog post lose their thumbnails after a
deploy.

``collectstatic`` writes ``staticfiles.json`` next to the files; the template
tag ``{% static %}`` then resolves ``css/blog.css`` to ``css/blog.<hash>.css``.
"""

from django.contrib.staticfiles.storage import ManifestStaticFilesStorage


class HashedStaticFilesStorage(ManifestStaticFilesStorage):
    """Content-hash static names, but stay usable without a manifest.

    Production runs ``collectstatic``, so the manifest is always there.  A fresh
    checkout does not: the test suite may run before anything was collected, and
    then the plain path is returned instead of raising ``ValueError``.

    The bundled vendor files also point at source maps that were never shipped
    (``bootstrap.bundle.min.js.map`` and friends).  Those references are left
    untouched rather than failing the whole ``collectstatic``.
    """

    manifest_strict = False

    def hashed_name(self, name, content=None, filename=None):
        try:
            return super().hashed_name(name, content=content, filename=filename)
        except ValueError:
            return name

    def stored_name(self, name):
        try:
            return super().stored_name(name)
        except ValueError:
            return self.clean_name(name)
