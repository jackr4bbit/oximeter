from pydantic import BaseModel, PrivateAttr
from fastapi import Request, HTTPException
import dns.resolver
import requests
import yaml
from enum import StrEnum
from datetime import datetime, timedelta
from collections import defaultdict
import socket
from durability import DataStore
from .utils import getHost, getParentDomain, checkCNAME

history = DataStore()

class Incident(BaseModel):
    time: datetime
    status: Status

    class Status(StrEnum):
        Okay = "okay"
        Minor = "minor"
        Major = "major"
        Matinence = "matinence"
        Unknown = "unknown"

class Service(BaseModel):
    url: str
    name: str

    def getDailyHistory(self) -> list[tuple[Incident.Status, datetime, list[Incident]]]:
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        if not history[self.name]:
            history[self.name] = []
            return [(Incident.Status.Unknown, today - timedelta(days=i), []) for i in range(1, 91)]

        sortedhistory = sorted([Incident.model_validate(incident) for incident in history[self.name]], key=lambda x: x.time)
        earliestTime = sortedhistory[0].time.replace(hour=0, minute=0, second=0, microsecond=0)

        days = []
        i = 0

        for ii in range(round((today - earliestTime).total_seconds() / 86400) + 1):
            time = earliestTime + timedelta(days=ii)
            incidents: list[Incident] = []

            while i < len(sortedhistory):
                incident = sortedhistory[i]
                diff = (incident.time - time).total_seconds()
                if diff < 86400:
                    incidents.append(incident)
                    i += 1
                else:
                    break

            if len(incidents) == 1:
                days.append((incidents[0].status, time, incidents))
            elif len(incidents) == 0:
                days.append((Incident.Status.Unknown, time, []))
            else:
                days.append((incidents[-1].status, time, incidents))

        return ([(Incident.Status.Unknown, earliestTime - timedelta(days=i), []) for i in range(1, max(0, 90 - len(days) + 1))] + days)[-90:]

    def check(self) -> bool:
        if self.url.startswith("http://") or self.url.startswith("https://"):
            try:
                response = requests.get(self.url)
                response.raise_for_status()
                return True
            except requests.exceptions.RequestException:
                return False
        else:
            parts = address.rsplit(":", 1)
            if len(parts) == 1:
                return icmplib.ping(address, count=2, privileged=False).is_alive
            else:
                try:
                    host, port = parts
                    host = host.strip("[]")
                    port = int(port)

                    with socket.create_connection((host, port), timeout=timeout):
                        return True
                except (ValueError, socket.timeout, ConnectionRefusedError, OSError):
                    return False

    def updateHistory(self) -> None:
        if not history[self.name]:
            history[self.name] = []

        status = Incident.Status.Okay if self.check() else Incident.Status.Major
        if len(history[self.name]) < 1 or status != Incident.model_validate(history[self.name][-1]).status:
            history[self.name] = history[self.name] + [Incident(time=datetime.now(), status=status).model_dump(mode="json")]

    def clean(self) -> None:
        tmpHistory = history[self.name][:]
        history[self.name] = []
        for incident in tmpHistory:
            if (datetime.now() - Incident.model_validate(incident).time).total_seconds() < 7776000:
                history[self.name] = history[self.name] + [incident]

class Config(BaseModel):
    name: str
    logo: str | None = None
    services: list[Service]

def getConfig(request: Request, maxNewSSLPerHour: int = 15) -> Config:
    domain = getHost(request)
    if parentDomain := getParentDomain(domain):
        configDomain = parentDomain
    else:
        try:
            configDomain = next(
                (
                    record.removeprefix("oximeter-config=")
                    for rdata in dns.resolver.resolve(domain, "TXT")
                    if (record := b"".join(rdata.strings).decode()).startswith("oximeter-config=")
                )
            )
        except StopIteration:
            raise HTTPException(status_code=422, detail="No parent domain and no TXT record starting with \"oximeter-config=\" found.")

    url = f"https://{configDomain}/oximeter.yaml"

    reason, statusCode = checkCNAME(configDomain, maxNewSSLPerHour=maxNewSSLPerHour)
    if statusCode != 200: raise HTTPException(status_code=statusCode, detail=reason)

    try:
        response = requests.get(url, allow_redirects=False)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=422, detail=f"Fetching {url} failed with: {str(e)}.")

    try:
        return Config.model_validate(yaml.safe_load(response.text))
    except yaml.YAMLError as e:
        raise HTTPException(status_code=422, detail=f"Parsing {url} failed with: {str(e)}.")