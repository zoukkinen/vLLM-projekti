import asyncio
import hashlib
import hmac
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from .messages import Message, exception_message, message_fields, redact_error
from .config import PROJECTS, Settings
from .auth import LoginLimiter
from .manager import BusyError, Manager
from .demo import DemoManager
from .storage import StorageError


STATIC = Path(__file__).parent / "static"
HOP_HEADERS = {"host", "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
               "te", "trailer", "transfer-encoding", "upgrade", "authorization", "cookie",
               "set-cookie", "content-length"}


class Login(BaseModel):
    password: str = Field(max_length=1024)


class Start(BaseModel):
    project: str = Field(max_length=16)
    model_id: str | None = Field(default=None, max_length=128)
    custom_repo: str | None = Field(default=None, max_length=200)


class StorageModel(BaseModel):
    repo: str = Field(max_length=200)


class StoragePin(StorageModel):
    pinned: bool


class StoragePolicy(BaseModel):
    enabled: bool


def create_app(settings=None, manager=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.settings = settings or Settings.from_env()
        if manager is not None:
            app.state.manager = manager
        elif app.state.settings.demo_mode:
            app.state.manager = DemoManager(app.state.settings)
        else:
            app.state.manager = Manager(app.state.settings)
        await asyncio.to_thread(app.state.manager.reconcile)
        try:
            yield
        finally:
            if manager is None and app.state.settings.demo_mode:
                await asyncio.to_thread(app.state.manager.close)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    login_limiter = LoginLimiter()

    @app.exception_handler(HTTPException)
    async def app_http_exception(request, exc):
        metadata = message_fields(exc.detail, "error")
        if not metadata:
            return await http_exception_handler(request, exc)
        return JSONResponse({"detail": str(exc.detail), **metadata},
                            status_code=exc.status_code, headers=exc.headers)

    def signature(value):
        s = app.state.settings
        return hmac.new((s.session_secret + s.password).encode(), value.encode(), hashlib.sha256).hexdigest()

    def session_valid(token):
        try:
            value, sig = token.rsplit(".", 1)
            expiry, _ = value.split(":", 1)
            return time.time() < int(expiry) and hmac.compare_digest(signature(value), sig)
        except (ValueError, AttributeError):
            return False

    def require_session(request):
        token = request.cookies.get("session", "")
        if not session_valid(token):
            raise HTTPException(401, Message("login_required", "Sign in."))
        return token

    def require_mutation(request):
        token = require_session(request)
        csrf = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(signature("csrf:" + token), csrf):
            raise HTTPException(403, Message("invalid_csrf", "Invalid CSRF token. Refresh the page."))

    def bearer_valid(request, project):
        expected = "Bearer " + app.state.settings.key_for(project)
        return hmac.compare_digest(request.headers.get("authorization", ""), expected)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if not request.url.path.startswith(("/comfy/", "/v1/")):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"
            )
        return response

    @app.get("/healthz")
    def healthz():
        return {"status": "ok", "mode": "demo" if getattr(app.state.manager, "is_demo", False) else "gpu"}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.post("/api/login")
    def login(body: Login, request: Request):
        ip = request.client.host if request.client else "unknown"
        # Ignore client-supplied X-Forwarded-For headers.
        login_limiter.authenticate(ip, body.password, app.state.settings.password)
        value = f"{int(time.time()) + 8 * 3600}:{secrets.token_urlsafe(24)}"
        token = value + "." + signature(value)
        response = JSONResponse({"csrf": signature("csrf:" + token)})
        response.set_cookie("session", token, httponly=True, samesite="strict",
                            secure=app.state.settings.session_secure, max_age=8 * 3600)
        return response

    @app.get("/api/session")
    def session(request: Request):
        token = require_session(request)
        return {"csrf": signature("csrf:" + token)}

    @app.post("/api/logout")
    def logout(request: Request):
        require_mutation(request)
        response = JSONResponse({"ok": True})
        response.delete_cookie("session")
        return response

    @app.get("/api/status")
    def status(request: Request):
        require_session(request)
        return app.state.manager.snapshot()

    @app.get("/api/catalog")
    def catalog(request: Request):
        require_session(request)
        s = app.state.settings
        return {"models": app.state.manager.catalog, "hf_token_set": bool(s.hf_token),
                "demo": bool(getattr(app.state.manager, "is_demo", False)),
                "images": {"vllm": s.vllm_image, "omni": s.omni_image, "comfyui": s.comfy_image}}

    def storage_call(method, *args):
        manager = app.state.manager
        try:
            return getattr(manager, method)(*args)
        except BusyError as exc:
            raise HTTPException(409, exception_message(exc)) from exc
        except (StorageError, ValueError) as exc:
            raise HTTPException(400, redact_error(exc, manager.settings.redact)) from exc
        except Exception as exc:
            raise HTTPException(502, redact_error(exc, manager.settings.redact)) from exc

    @app.get("/api/storage")
    def storage(request: Request):
        require_session(request)
        return storage_call("storage_status")

    @app.post("/api/storage/estimate")
    def storage_estimate(body: Start, request: Request):
        require_mutation(request)
        return storage_call("storage_estimate", body.project, body.model_id, body.custom_repo)

    @app.post("/api/storage/delete")
    def storage_delete(body: StorageModel, request: Request):
        require_mutation(request)
        return storage_call("update_storage", "delete", body.repo)

    @app.post("/api/storage/pin")
    def storage_pin(body: StoragePin, request: Request):
        require_mutation(request)
        return storage_call("update_storage", "pin", body.repo, body.pinned)

    @app.post("/api/storage/policy")
    def storage_policy(body: StoragePolicy, request: Request):
        require_mutation(request)
        return storage_call("update_storage", "policy", None, body.enabled)

    @app.post("/api/start", status_code=202)
    def start(body: Start, request: Request):
        require_mutation(request)
        try:
            app.state.manager.submit(body.project, body.model_id, body.custom_repo)
        except ValueError as exc:
            raise HTTPException(400, exception_message(exc)) from exc
        except BusyError as exc:
            raise HTTPException(409, exception_message(exc)) from exc
        return {"accepted": True}

    @app.post("/api/stop", status_code=202)
    def stop(request: Request):
        require_mutation(request)
        try:
            app.state.manager.submit()
        except BusyError as exc:
            raise HTTPException(409, exception_message(exc)) from exc
        return {"accepted": True}

    @app.get("/api/logs/{project}")
    def logs(project: str, request: Request):
        require_session(request)
        try:
            return {"logs": app.state.manager.logs(project)}
        except ValueError as exc:
            raise HTTPException(400, exception_message(exc)) from exc
        except Exception as exc:
            raise HTTPException(502, redact_error(exc, app.state.settings.redact)) from exc

    @app.get("/api/connections")
    def connections(request: Request):
        require_session(request)
        return {project: {"key": app.state.settings.key_for(project),
                          "path": "/comfy/" if project == "comfyui" else "/v1"}
                for project in PROJECTS}

    def active_project(expected=None):
        if getattr(app.state.manager, "is_demo", False):
            raise HTTPException(501, Message("demo_service_unavailable", "The preview has no live model service or ComfyUI editor."))
        with app.state.manager.state_lock:
            state = dict(app.state.manager.state)
        project = state.get("project")
        if state["phase"] != "ready" or (expected and project != expected):
            raise HTTPException(503, Message("environment_not_ready", "The selected environment is still preparing."))
        return project

    async def proxy(request, project, path):
        # Forward to a fixed Docker destination and strip client credentials.
        base = app.state.manager.upstream(project)
        url = httpx.URL(base + "/" + path.lstrip("/"), query=request.url.query.encode())
        client = httpx.AsyncClient(timeout=httpx.Timeout(600, connect=10), trust_env=False)
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_HEADERS}
        try:
            upstream = await client.send(client.build_request(request.method, url,
                                         headers=headers, content=request.stream()), stream=True)
        except httpx.HTTPError:
            await client.aclose()
            raise HTTPException(502, Message("upstream_unreachable", "Could not connect to the model service."))

        async def stream():
            try:
                async for chunk in upstream.aiter_raw():
                    yield chunk
            finally:
                await upstream.aclose()
                await client.aclose()

        response_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in HOP_HEADERS}
        # Preserve the /comfy/ prefix for relative ComfyUI redirects.
        if response_headers.get("location", "").startswith("/") and project == "comfyui":
            response_headers["location"] = "/comfy" + response_headers["location"]
        return StreamingResponse(stream(), status_code=upstream.status_code, headers=response_headers)

    @app.api_route("/v1/{path:path}", methods=["GET", "POST", "DELETE", "PUT", "PATCH"])
    async def model_api(path: str, request: Request):
        # An invalid key returns 401 even when the environment is stopped.
        authorized = [p for p in ("vllm", "omni") if bearer_valid(request, p)]
        if not authorized:
            raise HTTPException(401, Message("invalid_api_key", "Invalid API key."))
        project = active_project(authorized[0])
        return await proxy(request, project, "v1/" + path)

    @app.api_route("/comfy/{path:path}", methods=["GET", "POST", "DELETE", "PUT", "PATCH"])
    async def comfy_api(path: str, request: Request):
        if not bearer_valid(request, "comfyui"):
            require_session(request)
            # ComfyUI omits the controller's CSRF header. Check the Strict cookie and Origin.
            if request.method not in ("GET", "HEAD"):
                origin = request.headers.get("origin", "")
                if urlsplit(origin).netloc != request.headers.get("host"):
                    raise HTTPException(403, Message("same_origin_required", "Only same-origin requests are allowed."))
        active_project("comfyui")
        return await proxy(request, "comfyui", path)

    @app.websocket("/comfy/ws")
    async def comfy_ws(websocket: WebSocket):
        origin = websocket.headers.get("origin", "")
        api_auth = bearer_valid(websocket, "comfyui")
        if not api_auth and (not session_valid(websocket.cookies.get("session", ""))
                             or urlsplit(origin).netloc != websocket.headers.get("host")):
            await websocket.close(code=1008)
            return
        try:
            active_project("comfyui")
        except HTTPException:
            await websocket.close(code=1013)
            return
        url = app.state.manager.upstream("comfyui").replace("http://", "ws://") + "/ws"
        if websocket.url.query:
            url += "?" + websocket.url.query
        await websocket.accept()
        try:
            async with connect(url, max_size=64 * 1024 * 1024, proxy=None) as upstream:
                async def to_engine():
                    while True:
                        message = await websocket.receive()
                        if message["type"] == "websocket.disconnect":
                            return
                        await upstream.send(message.get("bytes") if message.get("bytes") is not None else message["text"])

                async def to_browser():
                    async for message in upstream:
                        if isinstance(message, bytes):
                            await websocket.send_bytes(message)
                        else:
                            await websocket.send_text(message)

                tasks = [asyncio.create_task(to_engine()), asyncio.create_task(to_browser())]
                try:
                    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                    for task in done:
                        task.result()
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except (OSError, ConnectionClosed, WebSocketDisconnect):
            pass
        finally:
            try:
                await websocket.close()
            except RuntimeError:
                pass

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
