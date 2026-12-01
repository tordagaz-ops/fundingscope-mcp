#!/usr/bin/env python3
"""stdio-мост к hosted FundingScope MCP.

Зачем он нужен: каталоги MCP-серверов (Glama и подобные) умеют запускать только
локальный stdio-процесс. Мост отвечает на initialize / ping / tools/list из
локального `tools.json` — без сети, поэтому интроспекция проходит всегда, — а
tools/call переправляет на https://fundingscope.tech/mcp, как будто клиент
говорит с сервером напрямую. Ключ берётся из FUNDINGSCOPE_API_KEY и уходит в
заголовке X-API-Key; без ключа сервер сам вернёт ошибку с инструкцией, как его
получить.

Зависимостей нет: только стандартная библиотека.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENDPOINT = os.environ.get("FUNDINGSCOPE_URL", "https://fundingscope.tech/mcp").strip()
API_KEY = (os.environ.get("FUNDINGSCOPE_API_KEY") or "").strip()
TIMEOUT = float(os.environ.get("FUNDINGSCOPE_TIMEOUT", "45") or 45)

# Эти методы отвечаем сами: каталогу нужен список инструментов, и он должен
# приходить мгновенно и без сети — иначе интроспекция отваливается по таймауту.
LOCAL_METHODS = {"initialize", "ping", "tools/list"}


def log(*parts: object) -> None:
    print(*parts, file=sys.stderr, flush=True)


def _load_catalog() -> dict:
    with open(os.path.join(HERE, "tools.json"), encoding="utf-8") as fh:
        return json.load(fh)


CATALOG = _load_catalog()


def _emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _reply(msg_id: object, result: object = None, error: dict | None = None) -> None:
    out: dict = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        out["error"] = error
    else:
        out["result"] = result
    _emit(out)


def _local_result(method: str, params: dict | None = None) -> dict:
    if method == "initialize":
        # Отвечаем версией клиента, если она из известных нам: старые клиенты не
        # понимают 2025-06-18 и падают на согласовании версии.
        asked = (params or {}).get("protocolVersion")
        supported = {"2024-11-05", "2025-03-26", "2025-06-18"}
        version = asked if asked in supported else CATALOG.get("protocolVersion", "2025-06-18")
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": CATALOG["serverInfo"],
            "instructions": CATALOG.get("instructions", ""),
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": CATALOG["tools"]}
    raise KeyError(method)


def _headers() -> dict:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": "fundingscope-stdio-bridge/1.0",
    }
    if API_KEY:
        headers["X-API-Key"] = API_KEY
    return headers


def _forward(payload: object):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(ENDPOINT, data=data, headers=_headers(), method="POST")
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        raw = response.read().decode("utf-8", "replace")
    raw = raw.strip()
    return json.loads(raw) if raw else None


def _upstream_error(exc: Exception) -> dict:
    if isinstance(exc, urllib.error.HTTPError):
        body = ""
        try:
            body = exc.read().decode("utf-8", "replace")
        except Exception:  # тело уже прочитано или соединение порвано
            pass
        try:
            parsed = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            parsed = None
        if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
            return parsed["error"]
        return {"code": -32603, "message": f"upstream HTTP {exc.code}: {body[:300]}"}
    return {"code": -32603, "message": f"upstream unreachable: {exc}"}


def _handle(msg: dict) -> None:
    msg_id = msg.get("id")
    method = msg.get("method")

    if msg_id is None:
        # Уведомления (notifications/initialized и прочие) ответа не требуют.
        # Их незачем гонять в сеть: содержания у них нет.
        return

    if method in LOCAL_METHODS:
        try:
            _reply(msg_id, result=_local_result(str(method), msg.get("params")))
        except KeyError:
            _reply(msg_id, error={"code": -32601, "message": f"method not found: {method}"})
        return

    try:
        upstream = _forward(msg)
    except Exception as exc:  # noqa: BLE001 — любой сбой превращаем в JSON-RPC ошибку
        _reply(msg_id, error=_upstream_error(exc))
        return

    if isinstance(upstream, list):
        for item in upstream:
            if isinstance(item, dict) and item.get("id") is None:
                item["id"] = msg_id
            _emit(item)
        return
    if upstream is None:
        _reply(msg_id, result={})
        return
    # Сервер вправе вернуть id=null (например, в ошибке) — подставляем свой,
    # иначе клиент не поймёт, на что это ответ.
    upstream["id"] = msg_id
    _emit(upstream)


def main() -> int:
    log(f"fundingscope-stdio-bridge -> {ENDPOINT} (key: {'yes' if API_KEY else 'no'})")
    for line in sys.stdin:
        # BOM бывает, если stdin скормлен через PowerShell-пайп: снимаем, иначе
        # первый запрос падает с parse error, а клиент считает сервер мёртвым.
        line = line.lstrip("\ufeff").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            _reply(None, error={"code": -32700, "message": "parse error"})
            continue
        for part in msg if isinstance(msg, list) else [msg]:
            if not isinstance(part, dict):
                continue
            try:
                _handle(part)
            except Exception as exc:  # noqa: BLE001 — процесс не должен падать из-за одного запроса
                log("handler crashed:", exc)
                _reply(part.get("id"), error={"code": -32603, "message": str(exc)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
