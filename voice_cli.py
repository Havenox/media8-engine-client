"""Subcomandos CLI `m8.py voice ...` para integração com m8-voicebox via media8-engine 1.9.0+."""

from __future__ import annotations

import argparse
import json
import urllib.parse
from pathlib import Path
from typing import Any, Callable


def _q(val: str) -> str:
    return urllib.parse.quote(val, safe="")


def _parse_json_arg(raw: str | None) -> Any:
    if not raw:
        return None
    text = raw.strip()
    if text.startswith("@"):
        return json.loads(Path(text[1:]).read_text(encoding="utf-8"))
    return json.loads(text)


def register_voice_subparser(
    sub: Any,
    add_async_flags: Callable[[argparse.ArgumentParser], None],
    add_portaria_flags: Callable[[argparse.ArgumentParser], None],
    *,
    deps: dict[str, Any],
) -> None:
    """Register `voice` subcommand tree on the m8 CLI parser."""
    http_json = deps["http_json"]
    emit = deps["emit"]
    heavy_job = deps["heavy_job"]

    vp = sub.add_parser("voice", help="Síntese de voz, clonagem, efeitos, stories e dublagem via m8-voicebox.")
    vsub = vp.add_subparsers(dest="voice_group", required=True)

    # ---- voice models ----
    vm = vsub.add_parser("models", help="Engines, modelos TTS/STT/LLM e drenagem de VRAM.")
    vmsub = vm.add_subparsers(dest="voice_action", required=True)

    for act in ("capabilities", "status", "drain"):
        sp = vmsub.add_parser(act)
        sp.set_defaults(_v_group="models", _v_act=act)

    sp_dl = vmsub.add_parser("download")
    sp_dl.add_argument("model_name")
    add_async_flags(sp_dl)
    sp_dl.set_defaults(_v_group="models", _v_act="download")

    sp_ld = vmsub.add_parser("load")
    sp_ld.add_argument("model_name")
    sp_ld.set_defaults(_v_group="models", _v_act="load")

    sp_ul = vmsub.add_parser("unload")
    sp_ul.add_argument("model_name", nargs="?")
    sp_ul.set_defaults(_v_group="models", _v_act="unload")

    sp_rm = vmsub.add_parser("delete")
    sp_rm.add_argument("model_name")
    sp_rm.set_defaults(_v_group="models", _v_act="delete")

    # ---- voice profiles ----
    vprof = vsub.add_parser("profiles", help="Perfis de voz, clonagem zero-copy de projeto e Voice Design.")
    vpsub = vprof.add_subparsers(dest="voice_action", required=True)

    vpsub.add_parser("list").set_defaults(_v_group="profiles", _v_act="list")

    sp = vpsub.add_parser("get")
    sp.add_argument("profile_id")
    sp.set_defaults(_v_group="profiles", _v_act="get")

    sp = vpsub.add_parser("create")
    sp.add_argument("--name", required=True)
    sp.add_argument("--language", default="pt")
    sp.add_argument("--voice-type", default="cloned", choices=["cloned", "preset", "designed"])
    sp.add_argument("--engine")
    sp.add_argument("--preset-voice-id")
    sp.add_argument("--design-prompt")
    sp.add_argument("--personality")
    sp.set_defaults(_v_group="profiles", _v_act="create")

    sp = vpsub.add_parser("delete")
    sp.add_argument("profile_id")
    sp.set_defaults(_v_group="profiles", _v_act="delete")

    sp = vpsub.add_parser("clone", help="Adiciona amostra a um perfil direto de um arquivo do projeto HOT.")
    sp.add_argument("profile_id")
    sp.add_argument("--project", required=True)
    sp.add_argument("--rel", required=True)
    sp.add_argument("--ref-text")
    sp.add_argument("--start", type=float)
    sp.add_argument("--end", type=float)
    add_async_flags(sp)
    sp.set_defaults(_v_group="profiles", _v_act="clone")

    sp = vpsub.add_parser("design")
    sp.add_argument("--name", required=True)
    sp.add_argument("--prompt", required=True)
    sp.add_argument("--language", default="pt")
    sp.add_argument("--engine", default="qwen_voice_design")
    sp.set_defaults(_v_group="profiles", _v_act="design")

    sp = vpsub.add_parser("describe-design")
    sp.add_argument("--description", required=True)
    sp.set_defaults(_v_group="profiles", _v_act="describe-design")

    sp = vpsub.add_parser("presets")
    sp.add_argument("engine")
    sp.set_defaults(_v_group="profiles", _v_act="presets")

    sp = vpsub.add_parser("set-effects")
    sp.add_argument("profile_id")
    sp.add_argument("--chain", required=True, help="JSON inline ou @arquivo.json")
    sp.set_defaults(_v_group="profiles", _v_act="set-effects")

    # ---- voice generate ----
    vgen = vsub.add_parser("generate", help="Gera fala/narração (respeitando Brand-Kit.voice) e publica via Portaria.")
    vgen.add_argument("--project", help="Slug do projeto HOT para publicação automática.")
    vgen.add_argument("--text")
    vgen.add_argument("--text-file", type=Path)
    vgen.add_argument("--profile")
    vgen.add_argument("--profile-id")
    vgen.add_argument("--brand-kit")
    vgen.add_argument("--engine")
    vgen.add_argument("--model-size")
    vgen.add_argument("--language")
    vgen.add_argument("--seed", type=int)
    vgen.add_argument("--instruct")
    vgen.add_argument("--personality", action="store_true")
    vgen.add_argument("--preset", dest="effects_preset_id")
    vgen.add_argument("--target", default="hf_assets", choices=["inbox", "references", "recipe", "hf_assets"])
    vgen.add_argument("--subdir", default="voice")
    vgen.add_argument("--filename")
    vgen.add_argument("--overwrite", action="store_true")
    vgen.add_argument("--ephemeral", action=argparse.BooleanOptionalAction, default=True)
    add_portaria_flags(vgen)
    add_async_flags(vgen)
    vgen.set_defaults(_v_group="generate", _v_act="generate")

    # ---- voice effects ----
    vfx = vsub.add_parser("effects", help="Catálogo pedalboard, presets e aplicação em áudios do projeto.")
    vfxsub = vfx.add_subparsers(dest="voice_action", required=True)
    vfxsub.add_parser("available").set_defaults(_v_group="effects", _v_act="available")
    vfxsub.add_parser("presets").set_defaults(_v_group="effects", _v_act="presets")

    sp = vfxsub.add_parser("apply")
    sp.add_argument("--project", required=True)
    sp.add_argument("--rel", required=True)
    sp.add_argument("--preset-id")
    sp.add_argument("--chain", help="JSON inline ou @arquivo.json")
    sp.add_argument("--target", default="hf_assets", choices=["inbox", "references", "recipe", "hf_assets"])
    sp.add_argument("--subdir", default="voice")
    sp.add_argument("--filename")
    sp.add_argument("--overwrite", action="store_true")
    add_portaria_flags(sp)
    add_async_flags(sp)
    sp.set_defaults(_v_group="effects", _v_act="apply")

    # ---- voice stories ----
    vst = vsub.add_parser("stories", help="Timelines multi-track de áudio e export WAV/MP3/M4B.")
    vstsub = vst.add_subparsers(dest="voice_action", required=True)
    vstsub.add_parser("list").set_defaults(_v_group="stories", _v_act="list")

    for act in ("get", "delete"):
        sp = vstsub.add_parser(act)
        sp.add_argument("story_id")
        sp.set_defaults(_v_group="stories", _v_act=act)

    sp = vstsub.add_parser("create")
    sp.add_argument("--name", required=True)
    sp.add_argument("--description")
    sp.set_defaults(_v_group="stories", _v_act="create")

    sp = vstsub.add_parser("add-item")
    sp.add_argument("story_id")
    sp.add_argument("--generation-id")
    sp.add_argument("--text")
    sp.add_argument("--profile")
    sp.add_argument("--profile-id")
    sp.add_argument("--brand-kit")
    sp.add_argument("--engine")
    sp.add_argument("--track", type=int, default=0)
    sp.add_argument("--start-ms", type=int)
    sp.set_defaults(_v_group="stories", _v_act="add-item")

    sp = vstsub.add_parser("export")
    sp.add_argument("story_id")
    sp.add_argument("--project", required=True)
    sp.add_argument("--format", default="wav", choices=["wav", "mp3", "m4b"])
    sp.add_argument("--chapters", default="none", choices=["none", "auto"])
    sp.add_argument("--target", default="hf_assets", choices=["inbox", "references", "recipe", "hf_assets"])
    sp.add_argument("--subdir", default="voice")
    sp.add_argument("--filename")
    sp.add_argument("--overwrite", action="store_true")
    sp.add_argument("--delete-after-export", action="store_true")
    add_portaria_flags(sp)
    add_async_flags(sp)
    sp.set_defaults(_v_group="stories", _v_act="export")

    # ---- voice dub ----
    vdub = vsub.add_parser("dub", help="Dublagem de vídeo zero-copy com tradução, locutores e entrega na Portaria.")
    vdsub = vdub.add_subparsers(dest="voice_action", required=True)

    for act in ("capabilities", "models", "list"):
        vdsub.add_parser(act).set_defaults(_v_group="dub", _v_act=act)

    sp = vdsub.add_parser("create")
    sp.add_argument("--project", required=True)
    sp.add_argument("--rel", required=True)
    sp.add_argument("--name")
    sp.add_argument("--source-language")
    sp.add_argument("--target-lang", action="append", dest="target_languages", required=True)
    sp.add_argument("--ephemeral", action=argparse.BooleanOptionalAction, default=True)
    add_async_flags(sp)
    sp.set_defaults(_v_group="dub", _v_act="create")

    for act in ("status", "speakers", "delete"):
        sp = vdsub.add_parser(act)
        sp.add_argument("dub_project_id")
        sp.set_defaults(_v_group="dub", _v_act=act)

    sp = vdsub.add_parser("lines")
    sp.add_argument("dub_project_id")
    sp.add_argument("--language")
    sp.set_defaults(_v_group="dub", _v_act="lines")

    for act in ("translate", "shorten", "generate"):
        sp = vdsub.add_parser(act)
        sp.add_argument("dub_project_id")
        sp.add_argument("--language", required=True)
        add_async_flags(sp)
        sp.set_defaults(_v_group="dub", _v_act=act)

    sp = vdsub.add_parser("save-voice")
    sp.add_argument("dub_project_id")
    sp.add_argument("speaker_id")
    sp.add_argument("--name", required=True)
    sp.set_defaults(_v_group="dub", _v_act="save-voice")

    sp = vdsub.add_parser("export")
    sp.add_argument("dub_project_id")
    sp.add_argument("--project", required=True)
    sp.add_argument("--language")
    sp.add_argument("--format", default="mp4", choices=["mp4", "wav", "srt", "vtt", "txt"])
    sp.add_argument("--target", default="hf_assets", choices=["inbox", "references", "recipe", "hf_assets"])
    sp.add_argument("--subdir", default="dub")
    sp.add_argument("--filename")
    sp.add_argument("--overwrite", action="store_true")
    sp.add_argument("--ephemeral", action=argparse.BooleanOptionalAction, default=True)
    add_portaria_flags(sp)
    add_async_flags(sp)
    sp.set_defaults(_v_group="dub", _v_act="export")

    for act in ("job", "cancel", "resume"):
        sp = vdsub.add_parser(act)
        sp.add_argument("job_id")
        sp.set_defaults(_v_group="dub", _v_act=act)

    # ---- voice captures & personality ----
    vcap = vsub.add_parser("captures", help="Capturas de microfone/UI e personalidade LLM dos perfis.")
    vcsub = vcap.add_subparsers(dest="voice_action", required=True)
    vcsub.add_parser("list").set_defaults(_v_group="captures", _v_act="list")

    for act in ("get", "refine", "delete"):
        sp = vcsub.add_parser(act)
        sp.add_argument("capture_id")
        sp.set_defaults(_v_group="captures", _v_act=act)

    sp = vcsub.add_parser("promote")
    sp.add_argument("capture_id")
    sp.add_argument("--profile-id", required=True)
    sp.add_argument("--ref-text")
    sp.set_defaults(_v_group="captures", _v_act="promote")

    sp = vcsub.add_parser("compose")
    sp.add_argument("--profile")
    sp.add_argument("--profile-id")
    sp.set_defaults(_v_group="captures", _v_act="compose")

    sp = vcsub.add_parser("rewrite")
    sp.add_argument("--text", required=True)
    sp.add_argument("--profile")
    sp.add_argument("--profile-id")
    sp.add_argument("--model-size")
    sp.set_defaults(_v_group="captures", _v_act="rewrite")

    def cmd_voice(args: argparse.Namespace) -> int:
        grp, act = args._v_group, args._v_act
        if grp == "models":
            if act == "capabilities":
                emit(http_json("GET", "/v1/voice/capabilities"))
            elif act == "status":
                emit(http_json("GET", "/v1/voice/models"))
            elif act == "drain":
                emit(http_json("POST", "/v1/voice/models/drain", {}))
            elif act == "load":
                emit(http_json("POST", "/v1/voice/models/load", {"model_name": args.model_name}, timeout=120))
            elif act == "unload":
                emit(http_json("POST", "/v1/voice/models/unload", {"model_name": args.model_name} if args.model_name else None))
            elif act == "delete":
                emit(http_json("DELETE", f"/v1/voice/models/{_q(args.model_name)}"))
            elif act == "download":
                emit(heavy_job(args, "/v1/voice/models/download", {"model_name": args.model_name}))
            return 0

        if grp == "profiles":
            if act == "list":
                emit(http_json("GET", "/v1/voice/profiles"))
            elif act == "get":
                emit(http_json("GET", f"/v1/voice/profiles/{_q(args.profile_id)}"))
            elif act == "create":
                body = {"name": args.name, "language": args.language, "voice_type": args.voice_type}
                for key, attr in (("default_engine", "engine"), ("preset_voice_id", "preset_voice_id"), ("design_prompt", "design_prompt"), ("personality", "personality")):
                    val = getattr(args, attr)
                    if val is not None:
                        body[key] = val
                emit(http_json("POST", "/v1/voice/profiles", body))
            elif act == "delete":
                emit(http_json("DELETE", f"/v1/voice/profiles/{_q(args.profile_id)}"))
            elif act == "clone":
                body = {"project_id": args.project, "relative_path": args.rel}
                if args.ref_text is not None:
                    body["reference_text"] = args.ref_text
                if args.start is not None:
                    body["start_sec"] = args.start
                if args.end is not None:
                    body["end_sec"] = args.end
                emit(heavy_job(args, f"/v1/voice/profiles/{_q(args.profile_id)}/samples-from-project", body))
            elif act == "design":
                emit(http_json("POST", "/v1/voice/profiles/design", {"name": args.name, "design_prompt": args.prompt, "language": args.language, "default_engine": args.engine}))
            elif act == "describe-design":
                emit(http_json("POST", "/v1/voice/profiles/design/describe", {"description": args.description}))
            elif act == "presets":
                emit(http_json("GET", f"/v1/voice/profiles/presets/{_q(args.engine)}"))
            elif act == "set-effects":
                emit(http_json("PUT", f"/v1/voice/profiles/{_q(args.profile_id)}/effects", {"effects_chain": _parse_json_arg(args.chain)}))
            return 0

        if grp == "generate":
            text = args.text_file.read_text(encoding="utf-8") if args.text_file else args.text
            if not text or not text.strip():
                raise ValueError("Informe --text ou --text-file.")
            body: dict[str, Any] = {
                "text": text,
                "target": args.target,
                "subdir": args.subdir,
                "overwrite": args.overwrite,
                "ephemeral": args.ephemeral,
                "portaria_normalize": args.normalize,
                "personality": args.personality,
            }
            for k, attr in (
                ("project_id", "project"),
                ("profile_name", "profile"),
                ("profile_id", "profile_id"),
                ("brand_kit_id", "brand_kit"),
                ("engine", "engine"),
                ("model_size", "model_size"),
                ("language", "language"),
                ("seed", "seed"),
                ("instruct", "instruct"),
                ("effects_preset_id", "effects_preset_id"),
                ("filename", "filename"),
            ):
                val = getattr(args, attr)
                if val is not None:
                    body[k] = val
            emit(heavy_job(args, "/v1/voice/generate", body))
            return 0

        if grp == "effects":
            if act == "available":
                emit(http_json("GET", "/v1/voice/effects/available"))
            elif act == "presets":
                emit(http_json("GET", "/v1/voice/effects/presets"))
            elif act == "apply":
                body = {
                    "project_id": args.project,
                    "source_rel": args.rel,
                    "target": args.target,
                    "subdir": args.subdir,
                    "overwrite": args.overwrite,
                    "portaria_normalize": args.normalize,
                }
                if args.preset_id:
                    body["preset_id"] = args.preset_id
                if args.chain:
                    body["effects_chain"] = _parse_json_arg(args.chain)
                if args.filename:
                    body["filename"] = args.filename
                emit(heavy_job(args, "/v1/voice/audio/apply-effects", body))
            return 0

        if grp == "stories":
            if act == "list":
                emit(http_json("GET", "/v1/voice/stories"))
            elif act == "get":
                emit(http_json("GET", f"/v1/voice/stories/{_q(args.story_id)}"))
            elif act == "delete":
                emit(http_json("DELETE", f"/v1/voice/stories/{_q(args.story_id)}"))
            elif act == "create":
                body = {"name": args.name}
                if args.description:
                    body["description"] = args.description
                emit(http_json("POST", "/v1/voice/stories", body))
            elif act == "add-item":
                body = {"track": args.track}
                for k, attr in (
                    ("generation_id", "generation_id"),
                    ("text", "text"),
                    ("profile_name", "profile"),
                    ("profile_id", "profile_id"),
                    ("brand_kit_id", "brand_kit"),
                    ("engine", "engine"),
                    ("start_time_ms", "start_ms"),
                ):
                    val = getattr(args, attr)
                    if val is not None:
                        body[k] = val
                emit(http_json("POST", f"/v1/voice/stories/{_q(args.story_id)}/items", body, timeout=180))
            elif act == "export":
                body = {
                    "format": args.format,
                    "chapters": args.chapters,
                    "project_id": args.project,
                    "target": args.target,
                    "subdir": args.subdir,
                    "overwrite": args.overwrite,
                    "portaria_normalize": args.normalize,
                    "delete_after_export": args.delete_after_export,
                }
                if args.filename:
                    body["filename"] = args.filename
                emit(heavy_job(args, f"/v1/voice/stories/{_q(args.story_id)}/export", body))
            return 0

        if grp == "dub":
            if act == "capabilities":
                emit(http_json("GET", "/v1/voice/dub/capabilities"))
            elif act == "models":
                emit(http_json("GET", "/v1/voice/dub/models"))
            elif act == "list":
                emit(http_json("GET", "/v1/voice/dub/projects"))
            elif act == "create":
                body = {"project_id": args.project, "relative_path": args.rel, "target_languages": args.target_languages, "ephemeral": args.ephemeral}
                if args.name:
                    body["name"] = args.name
                if args.source_language:
                    body["source_language"] = args.source_language
                emit(heavy_job(args, "/v1/voice/dub/projects", body))
            elif act == "status":
                emit(http_json("GET", f"/v1/voice/dub/projects/{_q(args.dub_project_id)}"))
            elif act == "delete":
                emit(http_json("DELETE", f"/v1/voice/dub/projects/{_q(args.dub_project_id)}"))
            elif act == "lines":
                q = f"?lang={_q(args.language)}" if args.language else ""
                emit(http_json("GET", f"/v1/voice/dub/projects/{_q(args.dub_project_id)}/lines{q}"))
            elif act in ("translate", "shorten", "generate"):
                emit(heavy_job(args, f"/v1/voice/dub/projects/{_q(args.dub_project_id)}/{act}", {"language": args.language}))
            elif act == "speakers":
                emit(http_json("GET", f"/v1/voice/dub/projects/{_q(args.dub_project_id)}/speakers"))
            elif act == "save-voice":
                emit(http_json("POST", f"/v1/voice/dub/projects/{_q(args.dub_project_id)}/speakers/{_q(args.speaker_id)}/save-voice", {"name": args.name}))
            elif act == "export":
                body = {
                    "format": args.format,
                    "project_id": args.project,
                    "target": args.target,
                    "subdir": args.subdir,
                    "overwrite": args.overwrite,
                    "portaria_normalize": args.normalize,
                    "ephemeral": args.ephemeral,
                }
                if args.language:
                    body["language"] = args.language
                if args.filename:
                    body["filename"] = args.filename
                emit(heavy_job(args, f"/v1/voice/dub/projects/{_q(args.dub_project_id)}/export", body))
            elif act == "job":
                emit(http_json("GET", f"/v1/voice/dub/jobs/{_q(args.job_id)}"))
            elif act == "cancel":
                emit(http_json("POST", f"/v1/voice/dub/jobs/{_q(args.job_id)}/cancel", {}))
            elif act == "resume":
                emit(http_json("POST", f"/v1/voice/dub/jobs/{_q(args.job_id)}/resume", {}))
            return 0

        if grp == "captures":
            if act == "list":
                emit(http_json("GET", "/v1/voice/captures"))
            elif act == "get":
                emit(http_json("GET", f"/v1/voice/captures/{_q(args.capture_id)}"))
            elif act == "delete":
                emit(http_json("DELETE", f"/v1/voice/captures/{_q(args.capture_id)}"))
            elif act == "refine":
                emit(http_json("POST", f"/v1/voice/captures/{_q(args.capture_id)}/refine", {}, timeout=120))
            elif act == "promote":
                body = {"profile_id": args.profile_id}
                if args.ref_text is not None:
                    body["reference_text"] = args.ref_text
                emit(http_json("POST", f"/v1/voice/captures/{_q(args.capture_id)}/promote-sample", body))
            elif act == "compose":
                body = {}
                if args.profile_id:
                    body["profile_id"] = args.profile_id
                if args.profile:
                    body["profile_name"] = args.profile
                emit(http_json("POST", "/v1/voice/personality/compose", body, timeout=120))
            elif act == "rewrite":
                body = {"text": args.text}
                if args.profile_id:
                    body["profile_id"] = args.profile_id
                if args.profile:
                    body["profile_name"] = args.profile
                if args.model_size:
                    body["model_size"] = args.model_size
                emit(http_json("POST", "/v1/voice/personality/rewrite", body, timeout=120))
            return 0

        raise ValueError(f"Ação voice desconhecida: {grp}/{act}")

    vp.set_defaults(func=cmd_voice)
