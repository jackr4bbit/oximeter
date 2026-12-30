from fastapi import Request
import tldextract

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
    domain = tldextract.extract(domain)

    if not domain.subdomain:
        return None

    subdomains = domain.subdomain.split(".", 1)
    if len(subdomains) > 1:
        return f"{subdomains[1]}.{domain.registered_domain}"

    return domain.registered_domain