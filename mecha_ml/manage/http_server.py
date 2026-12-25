"""网络版 DataNode 服务端（标准库 http.server，零三方依赖）。

把 `LocalDataManager` 包成 HTTP 服务，供其它机器(Windows actor/learner)推送数据集/产物/
运行记录。产物走**二进制 blob + 内容寻址 + 分块流式**(大 checkpoint 不占内存)。

部署在 Mac Pro 上：
    python -m mecha_ml.manage.http_server --root /data/mecha --host 0.0.0.0 --port 50201
客户端见 manage/http_store.py（注册为 *_store="http"）。
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from .local_store import LocalDataManager

CHUNK = 65536


class _Handler(BaseHTTPRequestHandler):
    server_version = "mecha-datanode/1.0"

    # ---- 便捷 ----
    @property
    def mgr(self) -> LocalDataManager:
        return self.server.manager  # type: ignore[attr-defined]

    @property
    def lock(self):
        return self.server.lock  # type: ignore[attr-defined]

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _err(self, code, msg):
        self._json({"error": msg}, code)

    def _read_body_to_file(self, path):
        remaining = int(self.headers.get("Content-Length", 0))
        with open(path, "wb") as f:
            while remaining > 0:
                data = self.rfile.read(min(CHUNK, remaining))
                if not data:
                    break
                f.write(data)
                remaining -= len(data)

    def _read_json_body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def log_message(self, *a):  # 静音默认日志
        pass

    # ---- 路由 ----
    def do_GET(self):
        u = urlparse(self.path)
        parts = [p for p in u.path.split("/") if p]
        q = parse_qs(u.query)
        ver = q.get("version", [None])[0]
        try:
            if parts == ["health"]:
                return self._json({"ok": True, "protocol": "1.0"})
            if parts == ["datasets"]:
                with self.lock:
                    return self._json([asdict(r) for r in self.mgr.list_datasets()])
            if len(parts) == 2 and parts[0] == "datasets":
                with self.lock:
                    return self._json(asdict(self.mgr.get_dataset(unquote(parts[1]), ver)))
            if len(parts) == 3 and parts[0] == "datasets" and parts[2] == "episodes":
                with self.lock:
                    ref = self.mgr.get_dataset(unquote(parts[1]), ver)
                    from ..data.schema import episode_to_record
                    recs = [episode_to_record(ep) for ep in self.mgr.load_episodes(ref)]
                return self._json(recs)
            if parts == ["artifacts"]:
                with self.lock:
                    return self._json([asdict(r) for r in self.mgr.list_artifacts()])
            if len(parts) == 2 and parts[0] == "artifacts":
                with self.lock:
                    return self._json(asdict(self.mgr.get_artifact(unquote(parts[1]), ver)))
            if len(parts) == 3 and parts[0] == "artifacts" and parts[2] == "blob":
                with self.lock:
                    ref = self.mgr.get_artifact(unquote(parts[1]), ver)
                path = ref.path
                size = os.path.getsize(path)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.send_header("X-Content-Hash", ref.version.content_hash)
                self.end_headers()
                with open(path, "rb") as f:
                    for chunk in iter(lambda: f.read(CHUNK), b""):
                        self.wfile.write(chunk)
                return
            if parts == ["runs"]:
                with self.lock:
                    return self._json([asdict(r) for r in self.mgr.list_runs()])
            if len(parts) == 2 and parts[0] == "runs":
                with self.lock:
                    return self._json(asdict(self.mgr.get_run(unquote(parts[1]))))
            if len(parts) == 3 and parts[0] == "runs" and parts[2] == "lineage":
                with self.lock:
                    return self._json(self.mgr.lineage(unquote(parts[1])))
            return self._err(404, f"未知路径: {u.path}")
        except FileNotFoundError:
            return self._err(404, "not found")
        except Exception as e:  # noqa: BLE001
            return self._err(500, f"{type(e).__name__}: {e}")

    def do_POST(self):
        u = urlparse(self.path)
        parts = [p for p in u.path.split("/") if p]
        q = parse_qs(u.query)
        try:
            if len(parts) == 3 and parts[0] == "datasets" and parts[2] == "episodes":
                from ..data.schema import record_to_episode
                ep = record_to_episode(self._read_json_body())
                with self.lock:
                    self.mgr.put_episode(unquote(parts[1]), ep)
                return self._json({"ok": True})
            if len(parts) == 3 and parts[0] == "datasets" and parts[2] == "commit":
                ver = q.get("version", [None])[0]
                with self.lock:
                    ref = self.mgr.commit(unquote(parts[1]), ver)
                return self._json(asdict(ref))
            if len(parts) == 2 and parts[0] == "artifacts":
                kind = q.get("kind", ["checkpoint"])[0]
                meta = json.loads(q.get("meta", ["{}"])[0])
                fd, tmp = tempfile.mkstemp(suffix="_" + q.get("filename", ["blob"])[0])
                os.close(fd)
                try:
                    self._read_body_to_file(tmp)  # 分块流式落盘
                    with self.lock:
                        ref = self.mgr.put(unquote(parts[1]), tmp, kind, meta)
                finally:
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                return self._json(asdict(ref))
            if parts == ["runs"]:
                from .schema import run_record_from_dict
                run = run_record_from_dict(self._read_json_body())
                with self.lock:
                    self.mgr.record(run)
                return self._json({"ok": True, "run_id": run.run_id})
            return self._err(404, f"未知路径: {u.path}")
        except Exception as e:  # noqa: BLE001
            return self._err(500, f"{type(e).__name__}: {e}")


class DataNodeServer:
    """可编程启动/停止的 DataNode 服务（测试与部署共用）。"""

    def __init__(self, root: str, host: str = "127.0.0.1", port: int = 0):
        self.manager = LocalDataManager(root)
        self.httpd = ThreadingHTTPServer((host, port), _Handler)
        self.httpd.manager = self.manager          # type: ignore[attr-defined]
        self.httpd.lock = threading.Lock()         # type: ignore[attr-defined]
        self.host, self.port = self.httpd.server_address[:2]

    def serve_forever(self):
        self.httpd.serve_forever()

    def start_background(self) -> "DataNodeServer":
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mecha-datanode")
    p.add_argument("--root", required=True, help="数据根目录")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=50201)
    args = p.parse_args(argv)
    s = DataNodeServer(root=args.root, host=args.host, port=args.port)
    print(f"DataNode 监听 http://{args.host}:{s.port}  root={args.root}")
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        s.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
