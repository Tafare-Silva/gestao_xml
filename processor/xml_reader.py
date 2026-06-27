"""
Lê XMLs de NF-e / NFC-e e extrai as UFs do emitente e destinatário.
"""
from __future__ import annotations

import re
from typing import NamedTuple, Optional

try:
    from lxml import etree as ET
    LXML = True
except ImportError:
    import xml.etree.ElementTree as ET  # type: ignore
    LXML = False

NF_NS = "http://www.portalfiscal.inf.br/nfe"
_NS = {"nfe": NF_NS}


class NFeInfo(NamedTuple):
    chave: Optional[str]       # chave de acesso (44 dígitos)
    modelo: Optional[str]      # "55" NF-e | "65" NFC-e
    emit_uf: Optional[str]     # UF do emitente
    dest_uf: Optional[str]     # UF do destinatário
    numero: Optional[str]      # número da nota


def _find_text(root, xpath: str) -> Optional[str]:
    el = root.find(xpath, _NS)
    return el.text.strip() if el is not None and el.text else None


def parse_xml(content: bytes) -> Optional[NFeInfo]:
    """Extrai informações relevantes de um XML de NF-e / NFC-e."""
    try:
        if LXML:
            root = ET.fromstring(content)
        else:
            # Remove declaração de namespace problemática se houver
            content = re.sub(rb'encoding=["\'][^"\']+["\']', b"", content, count=1)
            root = ET.fromstring(content)
    except Exception:
        return None

    inf = root.find(".//nfe:infNFe", _NS)
    if inf is None:
        return None

    chave = inf.get("Id", "")
    if chave.startswith("NFe"):
        chave = chave[3:]

    modelo  = _find_text(inf, "nfe:ide/nfe:mod")
    numero  = _find_text(inf, "nfe:ide/nfe:nNF")
    emit_uf = _find_text(inf, "nfe:emit/nfe:enderEmit/nfe:UF")
    dest_uf = _find_text(inf, "nfe:dest/nfe:enderDest/nfe:UF")

    # NFC-e pode não ter destinatário com endereço completo
    if dest_uf is None:
        # Tenta via cUF do destinatário (raro) ou assume mesmo estado
        dest_uf = _find_text(inf, "nfe:dest/nfe:enderDest/nfe:UF")

    return NFeInfo(
        chave=chave or None,
        modelo=modelo,
        emit_uf=emit_uf,
        dest_uf=dest_uf,
        numero=numero,
    )


def classify(info: NFeInfo, home_uf: str = "PR") -> str:
    """
    Retorna:
      'intraestadual'  → emitente e destinatário no mesmo estado (home_uf)
      'interestadual'  → emitente em home_uf, destinatário em outro estado
      'indefinido'     → não foi possível determinar
    """
    if info is None:
        return "indefinido"

    emit = (info.emit_uf or "").upper()
    dest = (info.dest_uf or "").upper()
    home = home_uf.upper()

    if emit != home:
        # Nota não emitida pelo estado configurado — classifica pelo destino
        return "indefinido"

    if not dest:
        # NFC-e consumidor final sem UF de destino → considera intraestadual
        return "intraestadual"

    return "intraestadual" if dest == home else "interestadual"
