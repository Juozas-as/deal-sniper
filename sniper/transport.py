from __future__ import annotations

import asyncio
import os
import random
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from .config import Settings
from .db import Database
from .models import valid_source_url


class Deferred(RuntimeError):
    """Work is not due yet; not an adapter failure."""


class AccessRestricted(RuntimeError):
    pass


class Transport:
    """Persistent per-domain budget shared by profiles, details, retries and robots.

    No sleeping worker occupies a GitHub runner for a rate-limit delay. Work resumes
    on the next scheduler pass. Cookies remain confined to a source's session.
    """

    def __init__(self, db: Database, settings: Settings):
        self.db, self.settings = db, settings
        self.clients: dict[str, httpx.AsyncClient] = {}
        self.locks: dict[str, asyncio.Lock] = {}

    async def close(self) -> None:
        for client in self.clients.values():
            await client.aclose()

    def client(self, source: str) -> httpx.AsyncClient:
        if source not in self.clients:
            proxies = [os.getenv(k) for k in self.settings.proxy_env_names if os.getenv(k)]
            cookies = httpx.Cookies()
            for cookie in self.db.get_meta(f"cookies:{source}", []):
                if not cookie.get("expires") or cookie["expires"] > time.time():
                    cookies.set(cookie["name"], cookie["value"], domain=cookie["domain"], path=cookie["path"])
            self.clients[source] = httpx.AsyncClient(
                timeout=25,
                follow_redirects=False,
                trust_env=False,
                proxy=random.choice(proxies) if proxies else None,
                cookies=cookies,
                headers={
                    "User-Agent": random.choice(self.settings.user_agents),
                    "Accept-Language": "lt,en;q=0.8",
                },
                limits=httpx.Limits(max_connections=2),
            )
        return self.clients[source]

    async def _request(self, source: str, url: str, headers: dict | None = None) -> httpx.Response:
        if not valid_source_url(source, url):
            raise AccessRestricted("URL nepriklauso leidžiamam portalui")
        lock = self.locks.setdefault(source, asyncio.Lock())
        async with lock:
            timestamp = time.time()
            budget = self.db.get_meta(f"budget:{source}", {})
            if timestamp < budget.get("next", 0):
                raise Deferred("Bendras portalo užklausų limitas; bandymas kitame cikle")
            budget["next"] = timestamp + self.settings.domain_interval_seconds
            self.db.set_meta(f"budget:{source}", budget)
            try:
                # Stream and cap the response to avoid unbounded HTML allocations.
                async with self.client(source).stream("GET", url, headers=headers) as streamed:
                    chunks, size = [], 0
                    async for chunk in streamed.aiter_bytes():
                        size += len(chunk)
                        if size > 4_000_000:
                            raise AccessRestricted("Puslapis viršija 4 MB ribą")
                        chunks.append(chunk)
                    response = httpx.Response(
                        streamed.status_code,
                        headers=streamed.headers,
                        content=b"".join(chunks),
                        request=streamed.request,
                    )
                self.db.set_meta(
                    f"cookies:{source}",
                    [
                        {
                            "name": c.name,
                            "value": c.value,
                            "domain": c.domain,
                            "path": c.path,
                            "expires": c.expires,
                        }
                        for c in list(self.client(source).cookies.jar)[:30]
                    ],
                )
            except httpx.HTTPError:
                budget["failures"] = min(budget.get("failures", 0) + 1, 8)
                budget["next"] = timestamp + min(7200, 120 * 2 ** budget["failures"]) + random.uniform(0, 30)
                self.db.set_meta(f"budget:{source}", budget)
                raise RuntimeError(f"{source}: tinklo klaida") from None
            if response.status_code in {403, 429} or response.status_code >= 500:
                failures = min(budget.get("failures", 0) + 1, 8)
                delay = max(self.settings.domain_interval_seconds, min(7200, 120 * 2**failures))
                if response.status_code == 403:
                    delay = max(delay, 3600)
                retry = response.headers.get("Retry-After", "")
                if retry:
                    try:
                        delay = max(delay, int(retry))
                    except ValueError:
                        try:
                            delay = max(
                                delay, (parsedate_to_datetime(retry) - datetime.now(UTC)).total_seconds()
                            )
                        except (ValueError, TypeError):
                            pass
                self.db.set_meta(f"budget:{source}", {"next": timestamp + delay, "failures": failures})
                raise AccessRestricted(f"{source}: HTTP {response.status_code}; automatinė pauzė")
            if response.is_redirect:
                # Redirect is deferred and validated again; never fetch arbitrary destinations.
                raise AccessRestricted(f"{source}: pasikeitė URL, patikrinkite paieškos nuorodą")
            budget["failures"] = 0
            self.db.set_meta(f"budget:{source}", budget)
            return response

    async def get(self, source: str, url: str) -> str:
        if source in {"facebook", "vinted"}:
            raise AccessRestricted("Šis šaltinis palaiko tik importą")
        origin = f"https://{urlparse(url).netloc}"
        robot_key = f"robots:{origin}"
        robots = self.db.get_meta(robot_key)
        if not robots or time.time() - robots["time"] > 86400:
            response = await self._request(source, origin + "/robots.txt")
            if response.status_code not in {200, 404}:
                raise AccessRestricted("Nepavyko patikrinti robots.txt")
            robots = {"time": time.time(), "text": response.text if response.status_code == 200 else ""}
            self.db.set_meta(robot_key, robots)
        parser = RobotFileParser()
        parser.parse(robots["text"].splitlines())
        if not parser.can_fetch("DealSniperLT", url):
            raise AccessRestricted("robots.txt neleidžia šios paieškos")
        crawl_delay = parser.crawl_delay("DealSniperLT")
        if crawl_delay and crawl_delay > self.settings.domain_interval_seconds:
            budget = self.db.get_meta(f"budget:{source}", {})
            previous = budget.get("next", 0) - self.settings.domain_interval_seconds
            if time.time() < previous + crawl_delay:
                raise Deferred("robots.txt Crawl-delay")
        with self.db.connect() as c:
            cached = c.execute("SELECT * FROM cache WHERE url=?", (url,)).fetchone()
        headers = {}
        if cached:
            if time.time() - float(cached["fetched_at"]) < 120:
                return cached["body"]
            if cached["etag"]:
                headers["If-None-Match"] = cached["etag"]
            if cached["modified"]:
                headers["If-Modified-Since"] = cached["modified"]
        response = await self._request(source, url, headers)
        if response.status_code == 304 and cached:
            with self.db.connect() as c:
                c.execute("UPDATE cache SET fetched_at=? WHERE url=?", (str(time.time()), url))
            return cached["body"]
        if response.status_code != 200:
            raise RuntimeError(f"{source}: HTTP {response.status_code}")
        body = response.text
        if "text/html" not in response.headers.get("content-type", "text/html"):
            raise AccessRestricted("Netikėtas turinio tipas")
        if any(marker in body.lower() for marker in ["verify you are human", "cf-chl-", "captcha-container"]):
            raise AccessRestricted("Aptiktas prieigos patikrinimas; reikia rankinės peržiūros")
        with self.db.connect() as c:
            c.execute(
                "INSERT OR REPLACE INTO cache VALUES(?,?,?,?,?)",
                (
                    url,
                    body,
                    response.headers.get("etag"),
                    response.headers.get("last-modified"),
                    str(time.time()),
                ),
            )
            c.execute("DELETE FROM cache WHERE CAST(fetched_at AS REAL) < ?", (time.time() - 172800,))
        return body
