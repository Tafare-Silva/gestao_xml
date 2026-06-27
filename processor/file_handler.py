"""
Descompacta ZIPs, classifica os XMLs e organiza em ZIPs / pastas de saída.
"""
from __future__ import annotations

import io
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from processor.xml_reader import NFeInfo, classify, parse_xml

CATEGORIAS = ("intraestadual", "interestadual", "indefinido")


@dataclass
class ProcessResult:
    total: int = 0
    intraestadual: int = 0
    interestadual: int = 0
    indefinido: int = 0
    erros: List[str] = field(default_factory=list)
    # modelo "55" = NF-e, "65" = NFC-e
    por_modelo: Dict[str, int] = field(default_factory=dict)
    # UFs de destino das notas interestaduais
    dest_ufs: Dict[str, int] = field(default_factory=dict)


def _iter_xmls_in_zip(zf: zipfile.ZipFile):
    """Itera recursivamente sobre XMLs dentro de um ZIP (suporta ZIPs aninhados)."""
    for info in zf.infolist():
        name_lower = info.filename.lower()
        if name_lower.endswith(".xml"):
            with zf.open(info) as f:
                yield info.filename, f.read()
        elif name_lower.endswith(".zip"):
            with zf.open(info) as f:
                inner_bytes = f.read()
            try:
                with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner_zf:
                    yield from _iter_xmls_in_zip(inner_zf)
            except zipfile.BadZipFile:
                pass


def process_zip_to_folders(
    zip_path: Path,
    output_dir: Path,
    home_uf: str = "PR",
    progress_cb: Optional[Callable[[str], None]] = None,
) -> ProcessResult:
    """
    Lê um ZIP, classifica cada XML e salva em subpastas de output_dir:
      output_dir/intraestadual/
      output_dir/interestadual/
      output_dir/indefinido/
    """
    result = ProcessResult()

    for cat in CATEGORIAS:
        (output_dir / cat).mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        items = list(_iter_xmls_in_zip(zf))

    for filename, content in items:
        result.total += 1
        basename = Path(filename).name

        info = parse_xml(content)
        cat = classify(info, home_uf) if info else "indefinido"

        dest_path = output_dir / cat / basename
        # Evita sobrescrever arquivos com mesmo nome
        if dest_path.exists():
            stem, suffix = dest_path.stem, dest_path.suffix
            dest_path = output_dir / cat / f"{stem}_{result.total}{suffix}"

        dest_path.write_bytes(content)

        if cat == "intraestadual":
            result.intraestadual += 1
        elif cat == "interestadual":
            result.interestadual += 1
        else:
            result.indefinido += 1

        if progress_cb:
            progress_cb(f"{cat}: {basename}")

    return result


def process_zip_to_zips(
    zip_source: bytes | Path,
    home_uf: str = "PR",
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[Dict[str, bytes], ProcessResult]:
    """
    Lê um ZIP (bytes ou caminho) e retorna ZIPs separados por categoria.

    Retorna:
      ({"intraestadual": bytes_zip, "interestadual": bytes_zip, ...}, ProcessResult)
    """
    result = ProcessResult()

    buffers: Dict[str, io.BytesIO] = {cat: io.BytesIO() for cat in CATEGORIAS}
    writers: Dict[str, zipfile.ZipFile] = {
        cat: zipfile.ZipFile(buffers[cat], "w", zipfile.ZIP_DEFLATED)
        for cat in CATEGORIAS
    }

    if isinstance(zip_source, (str, Path)):
        cm = zipfile.ZipFile(zip_source, "r")
    else:
        cm = zipfile.ZipFile(io.BytesIO(zip_source), "r")

    with cm as zf:
        items = list(_iter_xmls_in_zip(zf))

    seen: Dict[str, int] = {}
    for filename, content in items:
        result.total += 1
        basename = Path(filename).name

        info = parse_xml(content)
        cat = classify(info, home_uf) if info else "indefinido"

        # Estatísticas por modelo
        if info and info.modelo:
            modelo_label = {"55": "NF-e (55)", "65": "NFC-e (65)"}.get(info.modelo, f"Mod {info.modelo}")
            result.por_modelo[modelo_label] = result.por_modelo.get(modelo_label, 0) + 1

        # UF de destino apenas para interestaduais
        if cat == "interestadual" and info and info.dest_uf:
            uf = info.dest_uf.upper()
            result.dest_ufs[uf] = result.dest_ufs.get(uf, 0) + 1

        # Garante nomes únicos dentro do ZIP de destino
        key = f"{cat}/{basename}"
        if key in seen:
            seen[key] += 1
            stem, suffix = Path(basename).stem, Path(basename).suffix
            basename = f"{stem}_{seen[key]}{suffix}"
        else:
            seen[key] = 0

        writers[cat].writestr(basename, content)

        if cat == "intraestadual":
            result.intraestadual += 1
        elif cat == "interestadual":
            result.interestadual += 1
        else:
            result.indefinido += 1

        if progress_cb:
            progress_cb(f"{cat}: {basename}")

    for w in writers.values():
        w.close()

    output = {cat: buffers[cat].getvalue() for cat in CATEGORIAS}
    return output, result


def process_directory(
    input_dir: Path,
    output_dir: Path,
    home_uf: str = "PR",
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Dict[str, ProcessResult]:
    """Processa todos os ZIPs de um diretório e salva em pastas separadas."""
    results: Dict[str, ProcessResult] = {}
    zip_files = list(input_dir.glob("*.zip")) + list(input_dir.glob("*.ZIP"))

    for zip_path in zip_files:
        zip_out = output_dir / zip_path.stem
        if progress_cb:
            progress_cb(f"Processando: {zip_path.name}")
        results[zip_path.name] = process_zip_to_folders(
            zip_path, zip_out, home_uf, progress_cb
        )

    return results
