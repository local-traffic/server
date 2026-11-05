from ninja import NinjaAPI

website_api = NinjaAPI(urls_namespace="website_api", version="1")


@website_api.get("/health")
def report_health(request) -> dict[str, str]:
    return {"status": "ok"}
