"""Subcomandos CLI `m8.py assets`, `overlay-profiles` e `voice-envelope` (Plano 025)."""

from __future__ import annotations

import argparse
import io
import json
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

_ASSET_TYPES = [
    "character_25d",
    "model_3d",
    "character_3d",
    "font",
    "logo",
    "image",
    "audio",
]


def _q(val: str) -> str:
    return urllib.parse.quote(val, safe="")


def _split_ref(ref: str) -> tuple[str, str | None]:
    raw = str(ref or "").strip()
    if "@" in raw:
        item_id, ver = raw.split("@", 1)
        return item_id.strip(), ver.strip() or None
    return raw, None


def _parse_csv(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _zip_directory_bytes(folder: Path) -> bytes:
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError(f"Pasta de asset inválida: {folder}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
            if item.is_symlink() or getattr(item.lstat(), "st_file_attributes", 0) & 0x400:
                raise ValueError(f"Link ou junction não permitido no pacote: {item}")
            if item.is_file():
                rel = item.relative_to(folder).as_posix()
                archive.writestr(rel, item.read_bytes())
    return buf.getvalue()


def _http_multipart_json_zip(
    base_url: str,
    auth_headers: dict[str, str],
    path: str,
    manifest_dict: dict[str, Any],
    archive_bytes: bytes,
    *,
    filename: str = "asset.zip",
    http_error_cls: type[Exception] = RuntimeError,
    timeout: int = 1800,
) -> dict[str, Any]:
    boundary = f"----m8boundary{uuid4().hex}"
    manifest_bytes = json.dumps(manifest_dict, ensure_ascii=False).encode("utf-8")
    safe_name = Path(filename).name.replace('"', "_") or "asset.zip"
    body = b"".join(
        [
            f"--{boundary}\r\n".encode("ascii"),
            b'Content-Disposition: form-data; name="manifest_json"\r\n',
            b"Content-Type: application/json; charset=utf-8\r\n\r\n",
            manifest_bytes,
            b"\r\n",
            f"--{boundary}\r\n".encode("ascii"),
            f'Content-Disposition: form-data; name="archive"; filename="{safe_name}"\r\n'.encode("utf-8"),
            b"Content-Type: application/zip\r\n\r\n",
            archive_bytes,
            f"\r\n--{boundary}--\r\n".encode("ascii"),
        ]
    )
    headers = {
        "Accept": "application/json",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Content-Length": str(len(body)),
        **auth_headers,
    }
    req = urllib.request.Request(f"{base_url.rstrip('/')}{path}", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        raise http_error_cls(exc.code, path, err) from exc


def _http_download_binary(
    base_url: str,
    auth_headers: dict[str, str],
    path: str,
    dest: Path,
    *,
    http_error_cls: type[Exception] = RuntimeError,
    timeout: int = 1800,
) -> int:
    req = urllib.request.Request(f"{base_url.rstrip('/')}{path}", headers=auth_headers, method="GET")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(f"{dest.name}.{uuid4().hex}.part")
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, part.open("wb") as fh:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                total += len(chunk)
        part.replace(dest)
        return total
    except urllib.error.HTTPError as exc:
        part.unlink(missing_ok=True)
        err = exc.read().decode("utf-8", errors="replace")
        raise http_error_cls(exc.code, path, err) from exc
    except Exception:
        part.unlink(missing_ok=True)
        raise


def _build_asset_manifest(args: argparse.Namespace, parse_json_arg: Callable[[str | None], Any]) -> dict[str, Any]:
    doc: dict[str, Any] = {}
    if getattr(args, "from_json", None):
        loaded = parse_json_arg(args.from_json)
        if not isinstance(loaded, dict):
            raise ValueError("--from-json deve conter um objeto JSON de manifesto.")
        doc.update(loaded)
    for field in ("id", "version", "type", "name", "entrypoint", "description", "preview"):
        val = getattr(args, field, None)
        if val is not None:
            doc[field] = val
    if getattr(args, "tags", None) is not None:
        doc["tags"] = _parse_csv(args.tags)
    if getattr(args, "capabilities", None) is not None:
        doc["capabilities"] = _parse_csv(args.capabilities)
    if getattr(args, "defaults", None) is not None:
        defaults_val = parse_json_arg(args.defaults)
        if not isinstance(defaults_val, dict):
            raise ValueError("--defaults deve ser um objeto JSON.")
        doc["defaults"] = defaults_val
    if getattr(args, "origin", None) is not None:
        origin_val = parse_json_arg(args.origin)
        if not isinstance(origin_val, dict):
            raise ValueError("--origin deve ser um objeto JSON.")
        doc["origin"] = origin_val

    missing = [k for k in ("id", "version", "type", "name", "entrypoint") if not doc.get(k)]
    if missing:
        raise ValueError(f"Campos obrigatórios ausentes no manifesto do asset: {', '.join(missing)}")
    return doc


def _parse_files_map(entries: list[str] | None) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for raw in entries or []:
        if "=" not in raw:
            raise ValueError(f"Formato inválido em --file '{raw}'. Use ORIGEM=DESTINO.")
        src, dst = raw.split("=", 1)
        src, dst = src.strip(), dst.strip()
        if not src or not dst:
            raise ValueError(f"Formato inválido em --file '{raw}'. Use ORIGEM=DESTINO.")
        items.append({"source_rel": src, "target_rel": dst})
    return items


def register_library_subparsers(sub: Any, *, deps: dict[str, Any]) -> None:
    """Register `assets`, `overlay-profiles` (`overlays`), and `voice-envelope` commands."""
    http_json = deps["http_json"]
    emit = deps["emit"]
    parse_json_arg = deps["parse_json_arg"]
    base_url = deps["base_url"]
    auth_headers = deps["auth_headers"]
    http_error_cls = deps["http_error_cls"]

    # ---------------- assets ----------------
    ap = sub.add_parser("assets", help="Catálogo central versionado de assets reutilizáveis (2.5D, 3D .glb, fontes, logos).")
    asub = ap.add_subparsers(dest="assets_action", required=True)

    al = asub.add_parser("list", help="Lista assets publicados na biblioteca central.")
    al.add_argument("--type", choices=_ASSET_TYPES)
    al.add_argument("--tag")
    al.add_argument("--q")
    al.add_argument("--all-versions", action="store_true")

    def cmd_assets_list(args: argparse.Namespace) -> int:
        params: dict[str, str] = {}
        if args.type:
            params["type"] = args.type
        if args.tag:
            params["tag"] = args.tag
        if args.q:
            params["q"] = args.q
        if args.all_versions:
            params["latest_only"] = "false"
        query = urllib.parse.urlencode(params)
        route = f"/v1/library/assets?{query}" if query else "/v1/library/assets"
        emit(http_json("GET", route))
        return 0

    al.set_defaults(func=cmd_assets_list)

    ag = asub.add_parser("get", help="Consulta manifesto de um asset por ID ou ID@VERSÃO.")
    ag.add_argument("ref")

    def cmd_assets_get(args: argparse.Namespace) -> int:
        asset_id, version = _split_ref(args.ref)
        route = f"/v1/library/assets/{_q(asset_id)}/{_q(version)}" if version else f"/v1/library/assets/{_q(asset_id)}"
        emit(http_json("GET", route))
        return 0

    ag.set_defaults(func=cmd_assets_get)

    ad = asub.add_parser("download", help="Baixa um arquivo específico de um asset publicado.")
    ad.add_argument("ref", help="ID ou ID@VERSÃO (ex.: ciclope-professor@1.0.0)")
    ad.add_argument("rel_path", help="Caminho relativo no pacote (ex.: character.svg)")
    ad.add_argument("--out", required=True, type=Path)

    def cmd_assets_download(args: argparse.Namespace) -> int:
        asset_id, version = _split_ref(args.ref)
        ver_seg = _q(version) if version else "latest"
        rel_clean = "/".join(urllib.parse.quote(seg, safe="") for seg in args.rel_path.strip("/").split("/") if seg)
        if not rel_clean:
            raise ValueError("Informe rel_path válido para download.")
        route = f"/v1/library/assets/{_q(asset_id)}/{ver_seg}/files/{rel_clean}"
        dest = args.out.expanduser().resolve()
        size = _http_download_binary(
            base_url(),
            auth_headers(),
            route,
            dest,
            http_error_cls=http_error_cls,
        )
        emit({"ref": args.ref, "rel_path": args.rel_path, "saved_to": str(dest), "size_bytes": size})
        return 0

    ad.set_defaults(func=cmd_assets_download)

    apub = asub.add_parser("publish", help="Publica um asset imutável a partir de uma pasta ou arquivo .zip.")
    apub.add_argument("--from-json", help="JSON inline ou @manifesto.json")
    apub.add_argument("--id")
    apub.add_argument("--version")
    apub.add_argument("--type", choices=_ASSET_TYPES)
    apub.add_argument("--name")
    apub.add_argument("--entrypoint")
    apub.add_argument("--description")
    apub.add_argument("--tags", help="Lista separada por vírgula")
    apub.add_argument("--preview")
    apub.add_argument("--capabilities", help="Lista separada por vírgula")
    apub.add_argument("--defaults", help="Objeto JSON inline ou @arquivo.json")
    apub.add_argument("--origin", help="Objeto JSON inline ou @arquivo.json")
    src_grp = apub.add_mutually_exclusive_group(required=True)
    src_grp.add_argument("--zip", type=Path, help="Arquivo .zip do pacote do asset")
    src_grp.add_argument("--dir", type=Path, help="Pasta local a empacotar e publicar")

    def cmd_assets_publish(args: argparse.Namespace) -> int:
        manifest = _build_asset_manifest(args, parse_json_arg)
        if args.zip is not None:
            zpath = args.zip.expanduser().resolve()
            if not zpath.is_file():
                raise ValueError(f"Arquivo .zip não encontrado: {zpath}")
            archive_bytes = zpath.read_bytes()
            fname = zpath.name
        else:
            dpath = args.dir.expanduser().resolve()
            archive_bytes = _zip_directory_bytes(dpath)
            fname = f"{manifest['id']}-{manifest['version']}.zip"
        resp = _http_multipart_json_zip(
            base_url(),
            auth_headers(),
            "/v1/library/assets/publish",
            manifest,
            archive_bytes,
            filename=fname,
            http_error_cls=http_error_cls,
        )
        emit(resp)
        return 0

    apub.set_defaults(func=cmd_assets_publish)

    apro = asub.add_parser("promote", help="Promove arquivos de um projeto HOT direto para a Asset Library central.")
    apro.add_argument("--from-project", required=True, help="Slug do projeto HOT de origem")
    apro.add_argument("--from-json", help="JSON inline ou @manifesto.json")
    apro.add_argument("--id")
    apro.add_argument("--version")
    apro.add_argument("--type", choices=_ASSET_TYPES)
    apro.add_argument("--name")
    apro.add_argument("--entrypoint")
    apro.add_argument("--file", dest="files", action="append", help="Mapeamento ORIGEM=DESTINO. Repetível.")
    apro.add_argument("--description")
    apro.add_argument("--tags", help="Lista separada por vírgula")
    apro.add_argument("--preview")
    apro.add_argument("--capabilities", help="Lista separada por vírgula")
    apro.add_argument("--defaults", help="Objeto JSON inline ou @arquivo.json")
    apro.add_argument("--origin", help="Objeto JSON inline ou @arquivo.json")

    def cmd_assets_promote(args: argparse.Namespace) -> int:
        metadata = _build_asset_manifest(args, parse_json_arg)
        files_map = _parse_files_map(args.files)
        if not files_map and args.from_json:
            loaded = parse_json_arg(args.from_json)
            if isinstance(loaded, dict) and isinstance(loaded.get("files_map"), list):
                files_map = loaded["files_map"]
        if not files_map:
            raise ValueError("Informe ao menos um mapeamento --file ORIGEM=DESTINO.")
        payload = {
            "mode": "promote",
            "project_id": args.from_project,
            "metadata": metadata,
            "files_map": files_map,
        }
        emit(http_json("POST", "/v1/library/assets/publish", payload))
        return 0

    apro.set_defaults(func=cmd_assets_promote)

    # ---------------- overlay-profiles ----------------
    op = sub.add_parser(
        "overlay-profiles",
        aliases=["overlays"],
        help="Perfis complementares combináveis (ex.: popcine_ciclope) e descoberta por aliases.",
    )
    osub = op.add_subparsers(dest="overlay_action", required=True)

    ol = osub.add_parser("list", help="Lista overlay-profiles publicados.")
    ol.add_argument("--alias")
    ol.add_argument("--tag")
    ol.add_argument("--brand-kit")
    ol.add_argument("--q")
    ol.add_argument("--all-versions", action="store_true")

    def cmd_overlay_list(args: argparse.Namespace) -> int:
        params: dict[str, str] = {}
        if args.alias:
            params["alias"] = args.alias
        if args.tag:
            params["tag"] = args.tag
        if args.brand_kit:
            params["brand_kit"] = args.brand_kit
        if args.q:
            params["q"] = args.q
        if args.all_versions:
            params["latest_only"] = "false"
        query = urllib.parse.urlencode(params)
        route = f"/v1/library/overlay-profiles?{query}" if query else "/v1/library/overlay-profiles"
        emit(http_json("GET", route))
        return 0

    ol.set_defaults(func=cmd_overlay_list)

    og = osub.add_parser("get", help="Consulta um overlay-profile por ID, ID@VERSÃO ou alias.")
    og.add_argument("ref_or_alias")

    def cmd_overlay_get(args: argparse.Namespace) -> int:
        pid, version = _split_ref(args.ref_or_alias)
        if version:
            route = f"/v1/library/overlay-profiles/{_q(pid)}/{_q(version)}"
        else:
            route = f"/v1/library/overlay-profiles/{_q(args.ref_or_alias)}"
        emit(http_json("GET", route))
        return 0

    og.set_defaults(func=cmd_overlay_get)

    ores = osub.add_parser("resolve", help="Resolve e combina uma lista de overlay-profiles/aliases sem compilar.")
    ores.add_argument("refs", nargs="+", help="Um ou mais IDs, refs ID@VERSÃO ou aliases.")
    ores.add_argument("--brand-kit", help="Brand-Kit explícito de maior precedência.")
    ores.add_argument("--voice-profile", help="Voice profile explícito de maior precedência.")

    def cmd_overlay_resolve(args: argparse.Namespace) -> int:
        body: dict[str, Any] = {"overlay_profiles": list(args.refs)}
        if args.brand_kit:
            body["brand_kit"] = args.brand_kit
        if args.voice_profile:
            body["voice_profile"] = args.voice_profile
        emit(http_json("POST", "/v1/library/overlay-profiles/resolve", body))
        return 0

    ores.set_defaults(func=cmd_overlay_resolve)

    opub = osub.add_parser("publish", help="Publica um overlay-profile imutável a partir de JSON.")
    opub.add_argument("--from-json", required=True, help="JSON inline ou @arquivo.json")

    def cmd_overlay_publish(args: argparse.Namespace) -> int:
        body = parse_json_arg(args.from_json)
        if not isinstance(body, dict):
            raise ValueError("--from-json deve conter um objeto JSON de overlay-profile.")
        emit(http_json("POST", "/v1/library/overlay-profiles", body))
        return 0

    opub.set_defaults(func=cmd_overlay_publish)

    # ---------------- voice-envelope ----------------
    ve = sub.add_parser(
        "voice-envelope",
        help="Extrai ou lê a curva de amplitude vocal RMS por quadro (voice-envelope.json) de um projeto HOT.",
    )
    ve.add_argument("project_id")
    ve.add_argument("--narration-source", help="Caminho relativo da voz isolada no projeto (ex.: inbox/voz.flac).")
    ve.add_argument("--fps", type=float, default=30.0)
    ve.add_argument("--refresh", action="store_true")

    def cmd_voice_envelope(args: argparse.Namespace) -> int:
        params: dict[str, str] = {"fps": str(args.fps)}
        if args.narration_source:
            params["narration_source"] = args.narration_source
        if args.refresh:
            params["refresh"] = "true"
        query = urllib.parse.urlencode(params)
        emit(http_json("GET", f"/v1/projects/{_q(args.project_id)}/voice-envelope?{query}"))
        return 0

    ve.set_defaults(func=cmd_voice_envelope)
