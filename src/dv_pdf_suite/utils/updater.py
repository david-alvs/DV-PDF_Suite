"""Verificador e aplicador de atualizações híbridas via GitHub Releases (100% stdlib).

Estratégia híbrida pensada para redes corporativas (sem reativar análise de antivírus):
- PATCH_ZIP: quando apenas código Python mudou e a base binária instalada atende
  ``min_base_version``, baixa um pacote leve (~150-300 KB), valida SHA-256, grava em
  ``%LOCALAPPDATA%/DV-PDF Suite/updates/`` e reinicia o mesmo ``DV-PDF_Suite.exe``.
- FULL_INSTALLER: quando dependências nativas ou o instalador mudaram, baixa o
  ``DV-PDF_Suite_Setup_vX.Y.Z.exe``, valida SHA-256 e abre o assistente normal do Inno Setup.
- RELEASE_PAGE: fallback seguro abrindo a página oficial da Release no GitHub.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from dv_pdf_suite import APP_NAME, APP_REPO_URL, __version__
from dv_pdf_suite.utils.logger import get_logger

_log = get_logger("updater")

GITHUB_OWNER = "david-alvs"
GITHUB_REPO = "DV-PDF_Suite"
GITHUB_LATEST_RELEASE_API = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
UPDATE_CHECK_INTERVAL_SECONDS = 24 * 60 * 60
_VERSION_PART_RE = re.compile(r"\d+")
_DOWNLOAD_CHUNK_BYTES = 64 * 1024

ACTIVE_PATCH_META_FILE = "active_patch.json"
PENDING_BOOT_FLAG_FILE = "pending_boot.flag"

ProgressCallback = Callable[[int, int, str], None]
CancelCheck = Callable[[], bool]


class UpdateStrategy(StrEnum):
    """Modo de entrega escolhido para aplicar a atualização."""

    PATCH_ZIP = "patch_zip"
    FULL_INSTALLER = "full_installer"
    RELEASE_PAGE = "release_page"


class UpdateError(RuntimeError):
    """Erro base ao verificar, baixar ou preparar uma atualização."""


class UpdateIntegrityError(UpdateError):
    """Hash SHA-256 ou estrutura do pacote baixado não confere."""


class UpdateCancelledError(UpdateError):
    """Download cancelado pelo usuário."""


@dataclass(frozen=True, slots=True)
class UpdateInfo:
    """Metadados consolidados de uma nova versão disponível no GitHub."""

    version: str
    release_name: str
    release_notes: str
    release_url: str
    published_at: str
    strategy: UpdateStrategy
    download_url: str
    asset_name: str
    asset_size_bytes: int
    expected_sha256: str | None = None
    min_base_version: str | None = None


@dataclass(frozen=True, slots=True)
class UpdateCheckResult:
    """Resultado consolidado de uma verificação no GitHub Releases."""

    current_version: str
    latest_version: str
    update_available: bool
    info: UpdateInfo | None = None


def parse_version(version: str) -> tuple[int, ...]:
    """Converte uma versão semântica ('v2.1.0' ou '2.1.0') em tupla comparável."""
    nums = [int(m) for m in _VERSION_PART_RE.findall(version or "")]
    if not nums:
        return (0, 0, 0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def is_newer_version(candidate: str, current: str) -> bool:
    """Retorna True se ``candidate`` for estritamente maior que ``current``."""
    return parse_version(candidate) > parse_version(current)


def get_updates_dir() -> Path:
    """Diretório gravável do usuário para armazenar patches validados e downloads."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    path = base / APP_NAME / "updates"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_downloads_dir() -> Path:
    """Diretório amigável para salvar o instalador completo quando necessário."""
    downloads = Path.home() / "Downloads"
    if downloads.is_dir():
        return downloads
    return get_updates_dir()


def get_base_binary_version() -> str:
    """Retorna a versão fixa do binário base instalado (definida no main.py)."""
    env_ver = os.environ.get("DV_PDF_SUITE_BASE_VERSION", "").strip()
    return env_ver or __version__


def is_frozen_onedir_install() -> bool:
    """Retorna True quando rodando como instalação onedir empacotada (suporta patch zip)."""
    if not getattr(sys, "frozen", False):
        return False
    # No modo onedir, _internal (ou DLLs ao lado do exe) existe no diretório do executável
    exe_dir = Path(sys.executable).resolve().parent
    return (exe_dir / "_internal").is_dir()


def compute_sha256(file_path: Path) -> str:
    """Calcula o hash SHA-256 hexadecimal em minúsculas de um arquivo."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(_DOWNLOAD_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().lower()


def mark_patch_boot_healthy(updates_dir: Path | None = None) -> None:
    """Remove a flag de boot pendente após a janela principal abrir com sucesso."""
    target_dir = updates_dir or get_updates_dir()
    flag = target_dir / PENDING_BOOT_FLAG_FILE
    with contextlib.suppress(OSError):
        flag.unlink(missing_ok=True)


def _http_get_json(url: str, *, user_agent: str, timeout: float = 6.0) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": user_agent,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise UpdateError("Resposta inesperada da API do GitHub.")
            return parsed
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError("Nenhuma release publicada no repositório ainda.") from exc
        if exc.code == 403:
            raise UpdateError("Limite temporário de consultas à API do GitHub atingido.") from exc
        raise UpdateError(f"Erro HTTP {exc.code} ao consultar o GitHub.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Não foi possível conectar ao GitHub: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise UpdateError("Resposta JSON inválida ao verificar atualizações.") from exc


def _http_get_text(url: str, *, user_agent: str, timeout: float = 6.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _parse_sha256sums(text: str) -> dict[str, str]:
    """Interpreta arquivo SHA256SUMS.txt no formato '<hash>  <arquivo>'."""
    result: dict[str, str] = {}
    for line in text.splitlines():
        clean = line.strip()
        if not clean or clean.startswith("#"):
            continue
        parts = clean.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            filename = parts[-1].lstrip("*")
            result[filename.casefold()] = parts[0].lower()
    return result


def select_update_from_release(
    release_payload: dict[str, Any],
    *,
    current_version: str,
    base_binary_version: str,
    patch_capable: bool,
    manifest: dict[str, Any] | None = None,
    checksums: dict[str, str] | None = None,
) -> UpdateCheckResult:
    """Decide se há atualização e escolhe a melhor estratégia (PATCH_ZIP vs FULL_INSTALLER)."""
    tag = str(release_payload.get("tag_name") or "").strip()
    latest = (
        str(manifest.get("version") or "").strip() if isinstance(manifest, dict) else ""
    ) or tag.lstrip("vV")
    if not latest:
        return UpdateCheckResult(
            current_version=current_version,
            latest_version=current_version,
            update_available=False,
        )

    if not is_newer_version(latest, current_version):
        return UpdateCheckResult(
            current_version=current_version,
            latest_version=latest,
            update_available=False,
        )

    release_url = str(release_payload.get("html_url") or f"{APP_REPO_URL}/releases")
    release_name = str(release_payload.get("name") or f"DV-PDF Suite v{latest}")
    published_at = str(release_payload.get("published_at") or "")
    manifest_notes = (
        str(manifest.get("release_notes") or "").strip() if isinstance(manifest, dict) else ""
    )
    release_notes = manifest_notes or str(release_payload.get("body") or "").strip()

    assets_raw = release_payload.get("assets") or []
    assets_by_name: dict[str, dict[str, Any]] = {}
    for item in assets_raw:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            assets_by_name[item["name"].casefold()] = item

    min_base_version: str | None = None
    manifest_patch: dict[str, Any] = {}
    manifest_installer: dict[str, Any] = {}
    if isinstance(manifest, dict):
        mbv = str(manifest.get("min_base_version") or "").strip()
        min_base_version = mbv or None
        if isinstance(manifest.get("patch"), dict):
            manifest_patch = manifest["patch"]
        if isinstance(manifest.get("installer"), dict):
            manifest_installer = manifest["installer"]

    sums = checksums or {}

    def _find_asset(
        preferred_name: str | None,
        predicate: Callable[[str], bool],
    ) -> dict[str, Any] | None:
        if preferred_name:
            hit = assets_by_name.get(preferred_name.casefold())
            if hit is not None:
                return hit
        for name_cf, asset in assets_by_name.items():
            if predicate(name_cf):
                return asset
        return None

    # 1) Tenta PATCH_ZIP leve (sem trocar o .exe — evita análise de antivírus no trabalho)
    patch_asset = _find_asset(
        str(manifest_patch.get("filename") or "") or None,
        lambda n: "patch" in n and n.endswith(".zip"),
    )
    patch_sha = (
        str(manifest_patch.get("sha256") or "").strip().lower()
        or (sums.get(str(patch_asset["name"]).casefold()) if patch_asset else None)
        or None
    )
    base_ok = min_base_version is None or parse_version(base_binary_version) >= parse_version(
        min_base_version
    )
    force_installer = bool(manifest.get("force_installer")) if isinstance(manifest, dict) else False

    if (
        patch_capable
        and not force_installer
        and base_ok
        and patch_asset is not None
        and patch_sha is not None
        and patch_asset.get("browser_download_url")
    ):
        return UpdateCheckResult(
            current_version=current_version,
            latest_version=latest,
            update_available=True,
            info=UpdateInfo(
                version=latest,
                release_name=release_name,
                release_notes=release_notes,
                release_url=release_url,
                published_at=published_at,
                strategy=UpdateStrategy.PATCH_ZIP,
                download_url=str(patch_asset["browser_download_url"]),
                asset_name=str(patch_asset["name"]),
                asset_size_bytes=int(patch_asset.get("size") or 0),
                expected_sha256=patch_sha,
                min_base_version=min_base_version,
            ),
        )

    # 2) Fallback para Instalador Completo (Inno Setup)
    installer_asset = _find_asset(
        str(manifest_installer.get("filename") or "") or None,
        lambda n: "setup" in n and n.endswith(".exe"),
    )
    if installer_asset is not None and installer_asset.get("browser_download_url"):
        inst_sha = (
            str(manifest_installer.get("sha256") or "").strip().lower()
            or sums.get(str(installer_asset["name"]).casefold())
            or None
        )
        return UpdateCheckResult(
            current_version=current_version,
            latest_version=latest,
            update_available=True,
            info=UpdateInfo(
                version=latest,
                release_name=release_name,
                release_notes=release_notes,
                release_url=release_url,
                published_at=published_at,
                strategy=UpdateStrategy.FULL_INSTALLER,
                download_url=str(installer_asset["browser_download_url"]),
                asset_name=str(installer_asset["name"]),
                asset_size_bytes=int(installer_asset.get("size") or 0),
                expected_sha256=inst_sha,
                min_base_version=min_base_version,
            ),
        )

    # 3) Fallback seguro: abrir página oficial da Release no GitHub
    return UpdateCheckResult(
        current_version=current_version,
        latest_version=latest,
        update_available=True,
        info=UpdateInfo(
            version=latest,
            release_name=release_name,
            release_notes=release_notes,
            release_url=release_url,
            published_at=published_at,
            strategy=UpdateStrategy.RELEASE_PAGE,
            download_url=release_url,
            asset_name="",
            asset_size_bytes=0,
            expected_sha256=None,
            min_base_version=min_base_version,
        ),
    )


def check_for_updates(
    *,
    current_version: str = __version__,
    base_binary_version: str | None = None,
    patch_capable: bool | None = None,
    api_url: str = GITHUB_LATEST_RELEASE_API,
    timeout: float = 6.0,
) -> UpdateCheckResult:
    """Consulta a última release pública no GitHub e avalia a melhor estratégia de atualização."""
    user_agent = f"DV-PDF-Suite/{current_version}"
    payload = _http_get_json(api_url, user_agent=user_agent, timeout=timeout)

    manifest: dict[str, Any] | None = None
    checksums: dict[str, str] = {}

    for asset in payload.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "").casefold()
        dl_url = str(asset.get("browser_download_url") or "")
        if not dl_url:
            continue
        if name == "update_manifest.json":
            with contextlib.suppress(Exception):
                manifest = _http_get_json(dl_url, user_agent=user_agent, timeout=timeout)
        elif name in ("sha256sums.txt", "checksums.txt"):
            with contextlib.suppress(Exception):
                checksums = _parse_sha256sums(
                    _http_get_text(dl_url, user_agent=user_agent, timeout=timeout)
                )

    return select_update_from_release(
        payload,
        current_version=current_version,
        base_binary_version=base_binary_version or get_base_binary_version(),
        patch_capable=is_frozen_onedir_install() if patch_capable is None else patch_capable,
        manifest=manifest,
        checksums=checksums,
    )


def download_update_asset(
    info: UpdateInfo,
    *,
    dest_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
    is_cancelled: CancelCheck | None = None,
    timeout: float = 20.0,
) -> Path:
    """Baixa patch ou instalador de forma atômica (.part -> final) com validação SHA-256."""
    if not info.download_url or not info.asset_name:
        raise UpdateError("Esta versão não possui arquivo para download direto.")

    target_dir = dest_dir or (
        get_updates_dir() if info.strategy == UpdateStrategy.PATCH_ZIP else get_downloads_dir()
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(info.asset_name).name
    final_path = target_dir / safe_name
    part_path = target_dir / f"{safe_name}.part"

    req = urllib.request.Request(
        info.download_url,
        headers={"User-Agent": f"DV-PDF-Suite/{__version__}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            header_len = resp.headers.get("Content-Length")
            total = (
                int(header_len) if header_len and header_len.isdigit() else info.asset_size_bytes
            )
            downloaded = 0
            with part_path.open("wb") as out:
                while True:
                    if is_cancelled is not None and is_cancelled():
                        raise UpdateCancelledError("Download cancelado pelo usuário.")
                    chunk = resp.read(_DOWNLOAD_CHUNK_BYTES)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb is not None:
                        pct_label = (
                            f"Baixando {safe_name}... "
                            f"({downloaded / (1024 * 1024):.2f} MB"
                            + (f" de {total / (1024 * 1024):.2f} MB)" if total > 0 else ")")
                        )
                        progress_cb(downloaded, max(total, downloaded, 1), pct_label)

        if info.expected_sha256:
            if progress_cb is not None:
                progress_cb(100, 100, "Verificando integridade do download...")
            actual = compute_sha256(part_path)
            if actual != info.expected_sha256.lower():
                raise UpdateIntegrityError(
                    "Falha na verificação de integridade (SHA-256 divergente). "
                    "O download foi descartado por segurança."
                )

        if info.strategy == UpdateStrategy.PATCH_ZIP:
            _validate_patch_zip(part_path)

        os.replace(part_path, final_path)
        return final_path
    except Exception:
        with contextlib.suppress(OSError):
            part_path.unlink(missing_ok=True)
        raise


def _validate_patch_zip(zip_path: Path) -> None:
    """Valida que o patch .zip é íntegro, contém dv_pdf_suite/__init__.py e não tem traversal."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise UpdateIntegrityError(f"Arquivo corrompido dentro do patch: {bad}")
            names = zf.namelist()
            for name in names:
                norm = name.replace("\\", "/")
                if norm.startswith("/") or ".." in norm.split("/"):
                    raise UpdateIntegrityError(f"Caminho inseguro detectado no patch: {name}")
            if "dv_pdf_suite/__init__.py" not in {n.replace("\\", "/") for n in names}:
                raise UpdateIntegrityError(
                    "Pacote de patch inválido: falta dv_pdf_suite/__init__.py."
                )
    except zipfile.BadZipFile as exc:
        raise UpdateIntegrityError("Pacote de atualização corrompido (ZIP inválido).") from exc


def stage_zip_patch(
    zip_path: Path,
    *,
    version: str,
    expected_sha256: str,
    base_binary_version: str | None = None,
    updates_dir: Path | None = None,
) -> Path:
    """Registra o patch .zip validado em ``active_patch.json`` para ativação no próximo boot."""
    target_dir = updates_dir or get_updates_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    _validate_patch_zip(zip_path)
    actual_sha = compute_sha256(zip_path)
    if actual_sha != expected_sha256.lower():
        raise UpdateIntegrityError("SHA-256 do patch não confere ao preparar atualização.")

    dest_zip = target_dir / zip_path.name
    if zip_path.resolve() != dest_zip.resolve():
        shutil.copy2(zip_path, dest_zip)

    meta = {
        "version": version.lstrip("vV"),
        "zip_name": dest_zip.name,
        "sha256": actual_sha,
        "base_version": base_binary_version or get_base_binary_version(),
    }
    meta_path = target_dir / ACTIVE_PATCH_META_FILE
    tmp_meta = target_dir / f"{ACTIVE_PATCH_META_FILE}.tmp"
    tmp_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    os.replace(tmp_meta, meta_path)

    # Limpa eventuais patches antigos para não acumular espaço em disco
    for old_zip in target_dir.glob("dv_pdf_suite_patch_*.zip"):
        if old_zip.name != dest_zip.name:
            with contextlib.suppress(OSError):
                old_zip.unlink()

    return meta_path


def launch_installer(installer_path: Path) -> None:
    """Abre o instalador oficial Inno Setup em modo assistente visível (nunca silencioso)."""
    if sys.platform == "win32":
        os.startfile(str(installer_path))  # type: ignore[attr-defined]
    else:
        subprocess.Popen([str(installer_path)])


def relaunch_current_app() -> None:
    """Relança a aplicação atual para ativar imediatamente o patch .zip aplicado."""
    if getattr(sys, "frozen", False):
        cmd = [sys.executable]
    else:
        root_main = Path(__file__).resolve().parents[3] / "main.py"
        cmd = [sys.executable, str(root_main)]
    subprocess.Popen(cmd, close_fds=True)
