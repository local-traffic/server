from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpRequest
from django.views.static import serve

ASSET_DIRECTORY = "assets/"


def serve_website(request: HttpRequest, page_path: str):
    """The built Vue site: files that exist are served as they are, every other path gets index.html (client routing).

    In production Caddy serves these files and Django never sees these paths; this keeps the dev server and tests on
    one origin.
    """
    website_dir = Path(settings.WEBSITE_DIST_DIR)
    if page_path.startswith(ASSET_DIRECTORY) or (page_path and (website_dir / page_path).is_file()):
        return serve(request, page_path, document_root=website_dir)
    if not (website_dir / "index.html").is_file():
        raise Http404("website not built: npm --prefix frontend run build")
    return serve(request, "index.html", document_root=website_dir)
