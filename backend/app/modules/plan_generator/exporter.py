"""LibreOffice headless exporter converting rendered .docx into .odt and .pdf."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid


@dataclass(frozen=True)
class ExportResult:
    docx_path: Path
    odt_path: Path
    pdf_path: Path
    docx_size: int
    odt_size: int
    pdf_size: int
    pdf_page_count: int | None = None


def _find_libreoffice_binary() -> str:
    for candidate in ("libreoffice", "soffice"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise RuntimeError("系統找不到 libreoffice 或 soffice 執行檔，請先安裝 LibreOffice Writer。")


def _convert_with_libreoffice(
    soffice_bin: str,
    docx_path: Path,
    target_format: str,
    out_dir: Path,
    timeout_seconds: int = 120,
) -> Path:
    """Convert a .docx file via LibreOffice using an isolated per-invocation profile directory."""
    profile_dir = Path(tempfile.gettempdir()) / f"lo_profile_{uuid.uuid4().hex}"
    profile_dir.mkdir(parents=True, exist_ok=True)
    try:
        cmd = [
            soffice_bin,
            "--headless",
            "--nologo",
            "--nodefault",
            "--norestore",
            f"-env:UserInstallation=file://{profile_dir}",
            "--convert-to",
            target_format,
            "--outdir",
            str(out_dir),
            str(docx_path),
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"LibreOffice 轉換 {target_format} 失敗（exit={proc.returncode}）：{proc.stderr or proc.stdout}"
            )
        expected = out_dir / f"{docx_path.stem}.{target_format}"
        if not expected.exists() or expected.stat().st_size == 0:
            raise RuntimeError(f"LibreOffice 未產出預期的 {expected} 檔案。")
        return expected
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)


def _count_pdf_pages(pdf_path: Path) -> int | None:
    try:
        from pypdf import PdfReader

        return len(PdfReader(str(pdf_path)).pages)
    except Exception:
        return None


def export_all_formats(
    docx_path: Path,
    out_dir: Path | None = None,
    timeout_seconds: int = 120,
) -> ExportResult:
    """Export a rendered .docx plan to .odt (ODF) and .pdf in one shot."""
    src = Path(docx_path).resolve()
    if not src.exists():
        raise FileNotFoundError(f"找不到來源 DOCX 檔案：{src}")

    target_dir = Path(out_dir).resolve() if out_dir else src.parent
    target_dir.mkdir(parents=True, exist_ok=True)

    final_docx = target_dir / src.name
    if src != final_docx:
        shutil.copy2(src, final_docx)

    soffice_bin = _find_libreoffice_binary()
    odt_path = _convert_with_libreoffice(soffice_bin, final_docx, "odt", target_dir, timeout_seconds)
    pdf_path = _convert_with_libreoffice(soffice_bin, final_docx, "pdf", target_dir, timeout_seconds)

    return ExportResult(
        docx_path=final_docx,
        odt_path=odt_path,
        pdf_path=pdf_path,
        docx_size=final_docx.stat().st_size,
        odt_size=odt_path.stat().st_size,
        pdf_size=pdf_path.stat().st_size,
        pdf_page_count=_count_pdf_pages(pdf_path),
    )
