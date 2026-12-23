import argparse
from pathlib import Path
import yaml
import dns.resolver
import mimetypes
import dns.exception
from collections import deque
import uvicorn
import time
import requests
from fastapi import FastAPI, Request
from fastapi.responses import Response, PlainTextResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from importlib.resources import as_file, files
from jinja2 import Environment, PackageLoader, TemplateNotFound
from .config import Config, getConfig

def serve(config: Config | None, host: str = "0.0.0.0", port: int = 8080, maxNewSSLPerHour: int = 15):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    jinja = Jinja2Templates(env=Environment(loader=PackageLoader("oximeter", "site")))
    pkgDir = files("oximeter").joinpath("site")

    @app.get("/service/{serviceName}")
    def servicePage(serviceName: str, request: Request):
        curentConfig = config or getConfig(request)

        if service := next((service for service in config.services if serviceName == service.name), None):
            service.updateHistory()
            service.clean()
            return jinja.TemplateResponse(request=request, name="service.html", context={"service": service, "config": curentConfig})
        else:
            return jinja.TemplateResponse(request=request, name="404.html", context={"config": curentConfig}, status_code=404)

    if not config:
        ip = requests.get("https://ifconfig.me").text
        approvedDomains: set[str] = set()
        newApprovalTimes: deque[float] = deque()

        @app.get("/checkCNAME")
        def checkCNAME(domain: str):
            domain = domain.lower().rstrip(".")
            ogDomain = domain
            try:
                for i in range(5):
                    try:
                        domain = dns.resolver.resolve(domain, "CNAME", raise_on_no_answer=False, lifetime=2)[0].target.to_text().rstrip(".")
                    except IndexError:
                        if i == 0:
                            return PlainTextResponse(content="No CNAME", status_code=403)
                        break
                else:
                    return PlainTextResponse(content="Over 5 CNAME hops", status_code=403)

                if ip in [record.address for recordType in ['A', 'AAAA'] for record in dns.resolver.resolve(domain, recordType, raise_on_no_answer=False, lifetime=2)]:
                    if ogDomain in approvedDomains:
                        return PlainTextResponse(content="Routes to this IP", status_code=200)

                    now = time.time()
                    while newApprovalTimes and now - newApprovalTimes[0] > 3600:
                        newApprovalTimes.popleft()

                    if len(newApprovalTimes) >= maxNewSSLPerHour:
                        return PlainTextResponse(content="Rate limit exceeded for new domains", status_code=429)

                    newApprovalTimes.append(now)
                    approvedDomains.add(ogDomain)
                    return PlainTextResponse(content="Routes to this IP", status_code=200)
            except dns.exception.DNSException:
                pass

            return PlainTextResponse(content="Doesn't route to this IP", status_code=403)

    @app.get("/{path:path}")
    def catchAll(request: Request, path: str):
        path = path.lstrip("/") or "index.html"

        currentConfig = config or getConfig(request)
        context = {"config": currentConfig}

        for service in currentConfig.services:
            service.updateHistory()
            service.clean()

        if ".." in Path(path).parts:
            return jinja.TemplateResponse(request=request, name="404.html", context=context, status_code=404)

        resource = pkgDir.joinpath(path)
        if resource.is_file() and not path.endswith(".html"):
            with as_file(resource) as file:
                return Response(
                    content=file.read_bytes(),
                    media_type=mimetypes.guess_type(path)[0] or "application/octet-stream",
                )

        try:
            return jinja.TemplateResponse(request=request, name=path if path.endswith(".html") else f"{path}.html", context=context)
        except TemplateNotFound:
            return jinja.TemplateResponse(request=request, name="404.html", context=context, status_code=404)

    uvicorn.run(app, host=host, port=port)

def main():
    parser = argparse.ArgumentParser(description="The Oximeter uptime server.")
    parser.add_argument("config", type=Path, nargs="?", help="Path to the config file.", default=None)
    parser.add_argument("-p", "--port", type=int, help="Port to listen on (default 8080).", default=8080)
    parser.add_argument("--host", type=str, help="The IP address to bind the server to (default 0.0.0.0).", default="0.0.0.0")
    parser.add_argument("--max-new-ssl-per-hour", type=int, help="Maximum number of new SSL certificates per hour (default 15).", default=15)

    args = parser.parse_args()

    path = args.config or Path("oximeter.yaml")
    config = Config.model_validate(yaml.safe_load(path.read_text())) if path.is_file() else None

    if config:
        print(f"Starting with config {path.resolve().relative_to(Path.cwd(), walk_up=True)}.")
    else:
        print("Starting with dynamic config.")

    serve(config, args.host, args.port, args.max_new_ssl_per_hour)

if __name__ == "__main__":
    main()