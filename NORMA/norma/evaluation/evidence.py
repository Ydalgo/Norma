# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Recogida y validación de evidencias para la evaluación de cumplimiento."""

from __future__ import annotations
import hashlib
import json
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, Set
import mimetypes

from norma.dependencias import ruta_capa_norma
from norma.domain.entities import Evidence, EvidenceState, Finding
from norma.domain.identifiers import generate_evidence_id
from norma.evaluation.engine import EvaluationContext, VerificationMethod, VerificationMethodType


class EvidenceType(str, Enum):
    """Tipos de evidencia."""
    DOCUMENTAL = "DOCUMENTAL"       # Documentos, políticas, procedimientos
    TECNICA = "TECNICA"             # Salidas técnicas, registros, configuraciones
    TESTIGO = "TESTIGO"             # Declaraciones de testigos
    PERICIAL = "PERICIAL"           # Análisis de expertos
    AUTOMATICA = "AUTOMATICA"       # Salida de herramientas automatizadas
    CAPTURA_PANTALLA = "CAPTURA_PANTALLA"  # Capturas de pantalla
    REGISTRO_AUDITORIA = "REGISTRO_AUDITORIA"  # Registros de auditoría


@dataclass
class EvidenceMetadata:
    """Metadatos de una evidencia."""
    evidence_type: EvidenceType
    title: str
    description: str
    tags: List[str] = field(default_factory=list)
    confidentiality: str = "INTERNAL"  # PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
    retention_years: int = 7
    legal_hold: bool = False


class EvidenceCollector:
    """Recoge y gestiona las evidencias de la evaluación de cumplimiento."""

    def __init__(self, project_root: Path, evidence_dir: Optional[Path] = None):
        self.project_root = project_root
        self.evidence_dir = evidence_dir or ruta_capa_norma(project_root) / "evidence"
        self.evidence_dir.mkdir(parents=True, exist_ok=True)

    def collect_automated(
        self,
        finding: Finding,
        requirement_id: str,
        command: List[str],
        working_dir: Optional[Path] = None,
        timeout: int = 60,
        metadata: Optional[EvidenceMetadata] = None,
    ) -> Evidence:
        """Ejecuta un comando y recoge su salida como evidencia automática."""
        wd = working_dir or Path.cwd()

        try:
            result = subprocess.run(
                command,
                cwd=wd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            output = f"STDOUT:\n{result.stdout}\n\nSTDERR:\n{result.stderr}\n\nCÓDIGO DE SALIDA: {result.returncode}"
            content_hash = hashlib.sha256(output.encode()).hexdigest()

            # Guarda la salida en un fichero
            evidence_file = self.evidence_dir / f"{generate_evidence_id()}.txt"
            evidence_file.write_text(output, encoding="utf-8")

            # Determina el estado de la evidencia según el código de salida
            if result.returncode == 0:
                estado = EvidenceState.COLLECTED
            else:
                estado = EvidenceState.REJECTED

            evidence = Evidence(
                id=generate_evidence_id(),
                finding_id=finding.id,
                requirement_id=requirement_id,
                tipo="AUTOMATICA",
                descripcion=metadata.description if metadata else f"Ejecución automática: {' '.join(command)}",
                contenido_hash=content_hash,
                contenido_ref=str(evidence_file),
                ejecutado_por=" ".join(command),
                parametros={"command": command, "working_dir": str(wd)},
                entorno={"cwd": str(wd), "timeout": timeout},
                salida=result.stdout,
                estado=estado,
            )

            return evidence

        except subprocess.TimeoutExpired:
            output = f"COMANDO SUPERADO EL TIEMPO LÍMITE TRAS {timeout} s: {' '.join(command)}"
            content_hash = hashlib.sha256(output.encode()).hexdigest()

            evidence = Evidence(
                id=generate_evidence_id(),
                finding_id=finding.id,
                requirement_id=requirement_id,
                tipo="AUTOMATICA",
                descripcion=f"Timeout en comando: {' '.join(command)}",
                contenido_hash=content_hash,
                contenido_ref="timeout",
                ejecutado_por=" ".join(command),
                parametros={"command": command, "timeout": timeout},
                salida=output,
                estado=EvidenceState.REJECTED,
            )
            return evidence

    def collect_document(
        self,
        finding: Finding,
        requirement_id: str,
        file_path: Path,
        metadata: Optional[EvidenceMetadata] = None,
    ) -> Evidence:
        """Recoge un fichero de documento como evidencia."""
        if not file_path.exists():
            raise FileNotFoundError(f"Fichero de evidencia no encontrado: {file_path}")

        content = file_path.read_bytes()
        content_hash = hashlib.sha256(content).hexdigest()

        # Copia al directorio de evidencias
        evidence_file = self.evidence_dir / f"{generate_evidence_id()}{file_path.suffix}"
        evidence_file.write_bytes(content)

        # Determina el tipo MIME
        mime_type, _ = mimetypes.guess_type(str(file_path))

        evidence = Evidence(
            id=generate_evidence_id(),
            finding_id=finding.id,
            requirement_id=requirement_id,
            tipo="DOCUMENTAL",
            descripcion=metadata.description if metadata else f"Documento: {file_path.name}",
            contenido_hash=content_hash,
            contenido_ref=str(evidence_file),
            ejecutado_por="manual_upload",
            parametros={"original_path": str(file_path), "mime_type": mime_type},
            entorno={"file_size": len(content)},
            estado=EvidenceState.COLLECTED,
        )

        return evidence

    def collect_screenshot(
        self,
        finding: Finding,
        requirement_id: str,
        image_data: bytes,
        metadata: Optional[EvidenceMetadata] = None,
    ) -> Evidence:
        """Recoge una captura de pantalla como evidencia."""
        content_hash = hashlib.sha256(image_data).hexdigest()
        evidence_file = self.evidence_dir / f"{generate_evidence_id()}.png"
        evidence_file.write_bytes(image_data)

        evidence = Evidence(
            id=generate_evidence_id(),
            finding_id=finding.id,
            requirement_id=requirement_id,
            tipo="CAPTURA_PANTALLA",
            descripcion=metadata.description if metadata else "Captura de pantalla",
            contenido_hash=content_hash,
            contenido_ref=str(evidence_file),
            ejecutado_por="screenshot_tool",
            parametros={"format": "png"},
            entorno={"size_bytes": len(image_data)},
            estado=EvidenceState.COLLECTED,
        )

        return evidence

    def collect_audit_log(
        self,
        finding: Finding,
        requirement_id: str,
        log_entries: List[Dict],
        metadata: Optional[EvidenceMetadata] = None,
    ) -> Evidence:
        """Recoge entradas del registro de auditoría como evidencia."""
        content = json.dumps(log_entries, ensure_ascii=False, indent=2)
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        evidence_file = self.evidence_dir / f"{generate_evidence_id()}.json"
        evidence_file.write_text(content, encoding="utf-8")

        evidence = Evidence(
            id=generate_evidence_id(),
            finding_id=finding.id,
            requirement_id=requirement_id,
            tipo="REGISTRO_AUDITORIA",
            descripcion=metadata.description if metadata else f"Registros de auditoría ({len(log_entries)} entradas)",
            contenido_hash=content_hash,
            contenido_ref=str(evidence_file),
            ejecutado_por="audit_log_collector",
            parametros={"entry_count": len(log_entries)},
            estado=EvidenceState.COLLECTED,
        )

        return evidence


class EvidenceValidator:
    """Valida la integridad y pertinencia de las evidencias."""

    def __init__(self, evidence_dir: Path):
        self.evidence_dir = evidence_dir

    def validate_hash(self, evidence: Evidence) -> bool:
        """Comprueba que el hash del contenido coincide con el contenido almacenado."""
        if not evidence.contenido_ref:
            return False

        ref_path = Path(evidence.contenido_ref)
        if not ref_path.exists():
            return False

        if ref_path.is_file():
            content = ref_path.read_bytes()
            actual_hash = hashlib.sha256(content).hexdigest()
            return actual_hash == evidence.contenido_hash

        return False

    def validate_relevance(
        self,
        evidence: Evidence,
        requirement_id: str,
        keywords: List[str],
    ) -> Tuple[bool, str]:
        """Comprueba si la evidencia es pertinente al requisito."""
        if not evidence.contenido_ref:
            return False, "Sin contenido de referencia"

        ref_path = Path(evidence.contenido_ref)
        if not ref_path.exists() or not ref_path.is_file():
            return False, "Fichero de evidencia no accesible"

        try:
            content = ref_path.read_text(encoding="utf-8", errors="ignore").lower()
            requirement_keywords = [requirement_id.lower()] + [k.lower() for k in keywords]

            matches = sum(1 for kw in requirement_keywords if kw in content)
            relevance_score = matches / len(requirement_keywords) if requirement_keywords else 0

            if relevance_score > 0.3:
                return True, f"Puntuación de pertinencia: {relevance_score:.2f}"
            else:
                return False, f"Puntuación de pertinencia baja: {relevance_score:.2f}"

        except Exception as e:
            return False, f"No se pudo validar la pertinencia: {e}"

    def validate_chain_of_custody(self, evidence: Evidence) -> Dict[str, Any]:
        """Valida los metadatos de la cadena de custodia de la evidencia."""
        result = {
            "has_hash": bool(evidence.contenido_hash),
            "has_reference": bool(evidence.contenido_ref),
            "has_collector": bool(evidence.ejecutado_por),
            "has_timestamp": bool(evidence.recopilada_en),
            "hash_verified": False,
            "file_exists": False,
        }

        if evidence.contenido_ref:
            ref_path = Path(evidence.contenido_ref)
            result["file_exists"] = ref_path.exists()

            if result["has_hash"] and result["file_exists"]:
                result["hash_verified"] = self.validate_hash(evidence)

        return result


class AutomatedEvidence:
    """Ayudante para crear evidencias automáticas de fuentes habituales."""

    @staticmethod
    def from_git_diff(
        repo_path: Path,
        base: str = "HEAD~1",
        head: str = "HEAD",
    ) -> List[Evidence]:
        """Recoge un git diff como evidencia."""
        try:
            result = subprocess.run(
                ["git", "diff", base, head],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode != 0:
                return []

            content = result.stdout
            content_hash = hashlib.sha256(content.encode()).hexdigest()

            evidence = Evidence(
                id=generate_evidence_id(),
                finding_id="",
                requirement_id="",
                tipo="TECNICA",
                descripcion=f"Git diff {base}..{head}",
                contenido_hash=content_hash,
                contenido_ref=f"git:diff:{base}..{head}",
                ejecutado_por=f"git diff {base} {head}",
                parametros={"base": base, "head": head},
                salida=result.stdout,
                estado=EvidenceState.COLLECTED,
            )
            return [evidence]

        except Exception:
            return []

    @staticmethod
    def from_config_file(
        config_path: Path,
        requirement_id: str,
        finding_id: str,
    ) -> Optional[Evidence]:
        """Recoge un fichero de configuración como evidencia."""
        if not config_path.exists():
            return None

        content = config_path.read_text(encoding="utf-8", errors="ignore")
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        return Evidence(
            id=generate_evidence_id(),
            finding_id=finding_id,
            requirement_id=requirement_id,
            tipo="TECNICA",
            descripcion=f"Archivo de configuración: {config_path.name}",
            contenido_hash=content_hash,
            contenido_ref=str(config_path),
            ejecutado_por="config_collector",
            parametros={"config_file": str(config_path)},
            entorno={"file_size": config_path.stat().st_size},
            estado=EvidenceState.COLLECTED,
        )

    @staticmethod
    def from_command_output(
        command: List[str],
        working_dir: Path,
        requirement_id: str,
        finding_id: str,
        timeout: int = 30,
    ) -> Evidence:
        """Ejecuta un comando y recoge su salida como evidencia."""
        try:
            result = subprocess.run(
                command,
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            output = f"STDOUT:\n{result.stdout}\n\nSTDERR:\n{result.stderr}\n\nCÓDIGO DE SALIDA: {result.returncode}"
            content_hash = hashlib.sha256(output.encode()).hexdigest()

            return Evidence(
                id=generate_evidence_id(),
                finding_id=finding_id,
                requirement_id=requirement_id,
                tipo="AUTOMATICA",
                descripcion=f"Ejecución: {' '.join(command)}",
                contenido_hash=content_hash,
                contenido_ref=f"cmd:{' '.join(command)}",
                ejecutado_por=" ".join(command),
                parametros={"command": command, "working_dir": str(working_dir)},
                salida=result.stdout,
                estado=EvidenceState.COLLECTED if result.returncode == 0 else EvidenceState.REJECTED,
            )

        except subprocess.TimeoutExpired:
            output = f"TIEMPO LÍMITE SUPERADO TRAS {timeout} s: {' '.join(command)}"
            content_hash = hashlib.sha256(output.encode()).hexdigest()
            return Evidence(
                id=generate_evidence_id(),
                finding_id=finding_id,
                requirement_id=requirement_id,
                tipo="AUTOMATICA",
                descripcion=f"Timeout ejecutando: {' '.join(command)}",
                contenido_hash=content_hash,
                contenido_ref="timeout",
                ejecutado_por=" ".join(command),
                parametros={"command": command, "timeout": timeout},
                salida=output,
                estado=EvidenceState.REJECTED,
            )


class ManualEvidence:
    """Ayudante para crear entradas de evidencias manuales."""

    @staticmethod
    def from_document(
        file_path: Path,
        requirement_id: str,
        finding_id: str,
        description: str,
        collector: str,
    ) -> Evidence:
        """Crea una evidencia a partir de un fichero de documento."""
        content = file_path.read_bytes()
        content_hash = hashlib.sha256(content).hexdigest()

        return Evidence(
            id=generate_evidence_id(),
            finding_id=finding_id,
            requirement_id=requirement_id,
            tipo="DOCUMENTAL",
            descripcion=description,
            contenido_hash=content_hash,
            contenido_ref=str(file_path),
            ejecutado_por=collector,
            parametros={"original_file": str(file_path)},
            estado=EvidenceState.COLLECTED,
        )

    @staticmethod
    def from_witness_statement(
        requirement_id: str,
        finding_id: str,
        statement: str,
        witness: str,
        role: str,
    ) -> Evidence:
        """Crea una evidencia a partir de una declaración de testigo."""
        content = f"Declaración de {witness} ({role}):\n\n{statement}"
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        return Evidence(
            id=generate_evidence_id(),
            finding_id=finding_id,
            requirement_id=requirement_id,
            tipo="TESTIGO",
            descripcion=f"Declaración testimonial de {witness} ({role})",
            contenido_hash=content_hash,
            contenido_ref="witness_statement",
            ejecutado_por=witness,
            parametros={"witness": witness, "role": role, "statement": statement},
            estado=EvidenceState.COLLECTED,
        )

    @staticmethod
    def from_expert_report(
        requirement_id: str,
        finding_id: str,
        expert: str,
        credentials: str,
        report: str,
        conclusion: str,
    ) -> Evidence:
        """Crea una evidencia a partir de un informe pericial."""
        content = f"Informe pericial de {expert} ({credentials}):\n\n{report}\n\nConclusión: {conclusion}"
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        return Evidence(
            id=generate_evidence_id(),
            finding_id=finding_id,
            requirement_id=requirement_id,
            tipo="PERICIAL",
            descripcion=f"Informe pericial de {expert}: {conclusion[:100]}",
            contenido_hash=content_hash,
            contenido_ref="expert_report",
            ejecutado_por=expert,
            parametros={"expert": expert, "credentials": credentials, "conclusion": conclusion},
            estado=EvidenceState.COLLECTED,
        )
