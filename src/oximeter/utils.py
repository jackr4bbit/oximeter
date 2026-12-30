from fastapi import Request
import tldextract
from collections import deque
import requests
import dns.resolver
import dns.exception
import time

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

ip = requests.get("https://ifconfig.me").text
approvedDomains: set[str] = set()
newApprovalTimes: deque[float] = deque()

def checkCNAME(domain: str, maxNewSSLPerHour: int = 15) -> tuple[str, int]:
    domain = domain.lower().rstrip(".")
    ogDomain = domain
    try:
        for i in range(5):
            try:
                domain = dns.resolver.resolve(domain, "CNAME", raise_on_no_answer=False, lifetime=2)[0].target.to_text().rstrip(".")
            except IndexError:
                if i == 0:
                    return "No CNAME", 403
                break
        else:
            return "Over 5 CNAME hops", 403

        if ip in [record.address for recordType in ['A', 'AAAA'] for record in dns.resolver.resolve(domain, recordType, raise_on_no_answer=False, lifetime=2)]:
            if ogDomain in approvedDomains:
                return "Routes to this IP", 200

            now = time.time()
            while newApprovalTimes and now - newApprovalTimes[0] > 3600:
                newApprovalTimes.popleft()

            if len(newApprovalTimes) >= maxNewSSLPerHour:
                return "Rate limit exceeded for new domains", 429

            newApprovalTimes.append(now)
            approvedDomains.add(ogDomain)
            return "Routes to this IP", 200
    except dns.exception.DNSException:
        pass

    return "Doesn't route to this IP", 403