from fastapi import Request

def getHost(request: Request) -> str:
    firstHost = (
        request.headers.get("x-forwarded-host")
        or request.headers.get("host")
        or request.url.hostname
        or ""
    ).split(",")[0].strip()
    if firstHost.startswith("["):
        return firstHost.split("]")[0] + "]"
    else:
        return firstHost.split(":")[0]

def getParentDomain(domain: str) -> str | None:
    parts = domain.split(".", 1)
    return parts[1] if len(parts) > 1 and "." in parts[1] else None