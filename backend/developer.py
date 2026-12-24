"""Loopback integration management, redacted metrics and webhook delivery."""
import asyncio
import logging
from collections import deque
from datetime import datetime, timezone
import hashlib
import secrets
from time import monotonic

import httpx
import psutil
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi import Depends
from pydantic import Field, field_validator

from .domain import Key, Name, Record, uid
from .providers import local_url


bearer = HTTPBearer(auto_error=False)


def now():
    return datetime.now(timezone.utc).isoformat()


class ClientName(Record):
    name: Name


class Hook(Record):
    url: str = Field(max_length=500)

    @field_validator("url")
    @staticmethod
    def local(url):
        return local_url(url)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Developer:
    def __init__(self, db):
        self.db = db
        self.audit = deque(maxlen=100)
        self.last_seen = {}
        self.delivery = deque(maxlen=30)
        self.events = asyncio.Queue()
        self.proc = psutil.Process()
        self.proc.cpu_percent()

    async def authorize(self, request: Request, auth: HTTPAuthorizationCredentials | None =
                        Depends(bearer)):
        if getattr(request.state,"client",None):
            return
        if not auth:
            raise HTTPException(401,"Bearer key required")
        token = digest(auth.credentials)
        for key in await asyncio.to_thread(self.db.items,"client"):
            if key["active"] and secrets.compare_digest(token,key["digest"]):
                self.last_seen[key["id"]] = now()
                request.state.client = key["name"]
                return
        raise HTTPException(401,"Invalid API key")

    async def monitor(self, request, call_next):
        start = monotonic()
        public = request.url.path.startswith("/api/v1/")
        try:
            # FastAPI normally parses multipart bodies before route dependencies.
            if public:
                await self.authorize(request,await bearer(request))
        except HTTPException as error:
            response = JSONResponse({"detail":error.detail},error.status_code)
        else:
            response = await call_next(request)
        if public:
            route = request.scope.get("route")
            self.audit.appendleft(dict(at=now(),method=request.method,path=getattr(route,"path","?"),
                client=getattr(request.state,"client","–"),status=response.status_code,
                ms=round((monotonic()-start)*1000)))
        return response

    async def deliver(self):
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as client:
            while True:
                event = await self.events.get()
                try:
                    for hook in self.db.items("hook"):
                        if not hook["active"]:
                            continue
                        status = 0
                        for attempt in range(3):
                            try:
                                async with client.stream("POST",hook["url"],json=event,
                                        headers={"X-KimVoice-Event":event["event_id"]}) as res:
                                    status = res.status_code
                            except httpx.HTTPError:
                                status = 0
                            if status and status<500 and status!=429:
                                break
                            if attempt<2:
                                await asyncio.sleep(.5*(attempt+1))
                        self.delivery.appendleft(dict(at=now(),hook=hook["id"],status=status,
                                                      attempts=attempt+1,job_id=event["job_id"],
                                                      event_id=event["event_id"],state=event["status"]))
                except Exception:
                    logging.exception("Webhook delivery failed for event %s",event["event_id"])
                finally:
                    self.events.task_done()

    def router(self):
        def studio(request: Request):
            if request.headers.get("X-Studio")!="1":
                raise HTTPException(403,"Studio only")

        api = APIRouter(prefix="/voice/api/developer",dependencies=[Depends(studio)])
        db = self.db

        @api.post("/keys")
        def create(spec: ClientName):
            key = uid()
            token = "kv_"+secrets.token_urlsafe(32)
            db.put("client",key,dict(name=spec.name,digest=digest(token),active=True,created=now()))
            return dict(id=key,token=token)

        @api.post("/hooks")
        def register(spec: Hook):
            key = uid()
            db.put("hook",key,dict(url=spec.url,active=True))
            return {"id":key}

        @api.delete("/{kind}/{key}")
        def disable(kind:str,key:Key):
            bucket = {"keys":"client","hooks":"hook"}.get(kind)
            if not bucket:
                raise HTTPException(404)
            try:
                item = db.get(bucket,key)
            except KeyError:
                raise HTTPException(404)
            del item["id"]
            revision = item.pop("revision")
            db.put(bucket,key,item|{"active":False},revision)
            return {"active":False}

        @api.get("")
        async def dashboard():
            keys = [dict(id=x["id"],name=x["name"],last=self.last_seen.get(x["id"]))
                    for x in db.items("client") if x["active"]]
            hooks = [x for x in db.items("hook") if x["active"]]
            renders, duration, elapsed = await asyncio.to_thread(db.render_totals)
            return dict(keys=keys,hooks=hooks,requests=list(self.audit),deliveries=list(self.delivery),
                        cpu=self.proc.cpu_percent(),ram=round(self.proc.memory_info().rss/1048576),
                        audio_ms=duration,processing_ms=elapsed,renders=renders)
        return api
