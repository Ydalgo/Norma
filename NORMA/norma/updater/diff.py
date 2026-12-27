# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Utilidades de diff para comparar instrumentos y requisitos regulatorios."""

from __future__ import annotations
import difflib
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from .models import (
    InstrumentChange,
    RequirementChange,
    ChangeType,
    ChangeSeverity,
)


@dataclass
class TextDiff:
    """Representa un diff entre dos versiones de texto."""
    old_text: str
    new_text: str
    added_lines: List[str] = field(default_factory=list)
    removed_lines: List[str] = field(default_factory=list)
    changed_lines: List[Dict[str, str]] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.added_lines or self.removed_lines or self.changed_lines)

    def to_unified_diff(self, context: int = 3) -> str:
        """Genera el diff en formato unificado."""
        diff = difflib.unified_diff(
            self.old_text.splitlines(keepends=True),
            self.new_text.splitlines(keepends=True),
            n=context,
        )
        return "".join(diff)


def compute_text_diff(old_text: str, new_text: str) -> TextDiff:
    """Calcula el diff detallado entre dos textos."""
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()

    # Usa SequenceMatcher para la comparación detallada
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)

    added = []
    removed = []
    changed = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        elif tag == "delete":
            removed.extend(old_lines[i1:i2])
        elif tag == "insert":
            added.extend(new_lines[j1:j2])
        elif tag == "replace":
            old_segment = old_lines[i1:i2]
            new_segment = new_lines[j1:j2]
            changed.append({
                "old": "\n".join(old_segment),
                "new": "\n".join(new_segment),
            })

    return TextDiff(
        old_text=old_text,
        new_text=new_text,
        added_lines=added,
        removed_lines=removed,
        changed_lines=changed,
    )


def diff_instruments(old: Dict[str, Any], new: Dict[str, Any]) -> List[InstrumentChange]:
    """Compara dos versiones de un instrumento y devuelve la lista de cambios."""
    changes = []

    # Comprueba el cambio de versión
    if old.get("version") != new.get("version"):
        changes.append(InstrumentChange(
            instrument_id=new.get("id", ""),
            change_type=ChangeType.NEW_VERSION,
            severity=ChangeSeverity.HIGH,
            previous_version=old.get("version"),
            new_version=new.get("version"),
            description=f"Versión cambiada de {old.get('version')} a {new.get('version')}",
        ))

    # Comprueba el cambio de estado
    if old.get("status") != new.get("status"):
        severity = ChangeSeverity.CRITICAL if new.get("status") == "REPEALED" else ChangeSeverity.HIGH
        changes.append(InstrumentChange(
            instrument_id=new.get("id", ""),
            change_type=ChangeType.STATUS_CHANGE,
            severity=severity,
            description=f"Estado cambiado de {old.get('status')} a {new.get('status')}",
        ))

    # Comprueba los cambios de fechas
    date_fields = [
        "publication_date", "entry_into_force_date",
        "application_date", "repeal_date"
    ]
    for field_name in date_fields:
        if old.get(field_name) != new.get(field_name):
            changes.append(InstrumentChange(
                instrument_id=new.get("id", ""),
                change_type=ChangeType.DATE_CHANGE,
                severity=ChangeSeverity.MEDIUM,
                description=f"{field_name} cambiado de {old.get(field_name)} a {new.get(field_name)}",
                affected_articles=[field_name],
            ))

    # Comprueba los cambios de contenido (si hay texto completo disponible)
    if "content" in old and "content" in new:
        if old["content"] != new["content"]:
            diff = compute_text_diff(old["content"], new["content"])
            if diff.has_changes:
                changes.append(InstrumentChange(
                    instrument_id=new.get("id", ""),
                    change_type=ChangeType.MODIFIED,
                    severity=ChangeSeverity.HIGH,
                    description="Contenido del instrumento modificado",
                    raw_diff=diff.to_unified_diff(),
                ))

    return changes


def diff_requirements(
    old_reqs: List[Dict[str, Any]],
    new_reqs: List[Dict[str, Any]],
) -> List[RequirementChange]:
    """Compara dos listas de requisitos y devuelve la lista de cambios."""
    changes = []

    # Indexa por identificador
    old_by_id = {r["id"]: r for r in old_reqs}
    new_by_id = {r["id"]: r for r in new_reqs}

    old_ids = set(old_by_id.keys())
    new_ids = set(new_by_id.keys())

    # Requisitos nuevos
    for req_id in new_ids - old_ids:
        req = new_by_id[req_id]
        changes.append(RequirementChange(
            requirement_id=req_id,
            instrument_id=req.get("instrument_id", ""),
            change_type=ChangeType.NEW_REQUIREMENT,
            severity=ChangeSeverity.HIGH,
            description=f"Requisito nuevo añadido: {req.get('article', req_id)}",
            new_text=req.get("operative_paraphrase", ""),
            new_criticality=req.get("criticality"),
            new_verifier=req.get("automatic_verifier"),
        ))

    # Requisitos eliminados
    for req_id in old_ids - new_ids:
        req = old_by_id[req_id]
        changes.append(RequirementChange(
            requirement_id=req_id,
            instrument_id=req.get("instrument_id", ""),
            change_type=ChangeType.REMOVED_REQUIREMENT,
            severity=ChangeSeverity.CRITICAL,
            description=f"Requisito eliminado: {req.get('article', req_id)}",
            previous_text=req.get("operative_paraphrase", ""),
            previous_criticality=req.get("criticality"),
            previous_verifier=req.get("automatic_verifier"),
        ))

    # Requisitos modificados
    for req_id in old_ids & new_ids:
        old_req = old_by_id[req_id]
        new_req = new_by_id[req_id]

        req_changes = _diff_single_requirement(old_req, new_req)
        changes.extend(req_changes)

    return changes


def _diff_single_requirement(old: Dict[str, Any], new: Dict[str, Any]) -> List[RequirementChange]:
    """Genera el diff de un requisito individual y devuelve la lista de cambios."""
    changes = []
    req_id = new.get("id", "")

    # Registra qué campos cambiaron
    field_mapping = {
        "operative_paraphrase": ("text", ChangeType.MODIFIED_REQUIREMENT),
        "criticality": ("criticality", ChangeType.MODIFIED_REQUIREMENT),
        "automatic_verifier": ("verifier", ChangeType.MODIFIED_REQUIREMENT),
        "requires_human_review": ("verifier", ChangeType.MODIFIED_REQUIREMENT),
        "requires_specialist": ("verifier", ChangeType.MODIFIED_REQUIREMENT),
        "implementation_status": ("status", ChangeType.MODIFIED_REQUIREMENT),
        "article": ("article", ChangeType.MODIFIED_REQUIREMENT),
        "annex": ("article", ChangeType.MODIFIED_REQUIREMENT),
        "section": ("article", ChangeType.MODIFIED_REQUIREMENT),
        "official_text": ("text", ChangeType.MODIFIED_REQUIREMENT),
        "obligated_subject": ("subject", ChangeType.MODIFIED_REQUIREMENT),
        "subject_role": ("subject", ChangeType.MODIFIED_REQUIREMENT),
        "required_evidence": ("evidence", ChangeType.MODIFIED_REQUIREMENT),
    }

    for field_name, (_change_subtype, change_type) in field_mapping.items():
        old_val = old.get(field_name)
        new_val = new.get(field_name)
        if old_val != new_val:
            # Determina la severidad
            if field_name == "criticality":
                severity = _criticality_change_severity(old_val, new_val)
            elif field_name in ("implementation_status", "automatic_verifier"):
                severity = ChangeSeverity.HIGH
            else:
                severity = ChangeSeverity.MEDIUM

            changes.append(RequirementChange(
                requirement_id=req_id,
                instrument_id=new.get("instrument_id", ""),
                change_type=change_type,
                severity=severity,
                description=f"{field_name} cambiado",
                previous_text=str(old_val) if old_val else None,
                new_text=str(new_val) if new_val else None,
                previous_criticality=old.get("criticality") if field_name == "criticality" else None,
                new_criticality=new.get("criticality") if field_name == "criticality" else None,
                previous_verifier=old.get("automatic_verifier") if field_name in ("automatic_verifier", "requires_human_review", "requires_specialist") else None,
                new_verifier=new.get("automatic_verifier") if field_name in ("automatic_verifier", "requires_human_review", "requires_specialist") else None,
            ))

    return changes


def _criticality_change_severity(old: Optional[str], new: Optional[str]) -> ChangeSeverity:
    """Determina la severidad del cambio de criticidad."""
    if not old or not new:
        return ChangeSeverity.MEDIUM

    levels = {"BAJA": 1, "MEDIA": 2, "ALTA": 3, "CRITICA": 4}
    old_level = levels.get(old, 0)
    new_level = levels.get(new, 0)

    if new_level > old_level:
        # Mayor criticidad = mayor severidad
        diff = new_level - old_level
        if diff >= 2:
            return ChangeSeverity.CRITICAL
        return ChangeSeverity.HIGH
    elif new_level < old_level:
        # Menor criticidad = severidad media
        return ChangeSeverity.MEDIUM
    return ChangeSeverity.LOW


def classify_changes(
    instrument_changes: List[InstrumentChange],
    requirement_changes: List[RequirementChange],
) -> Dict[str, Any]:
    """Clasifica los cambios por tipo y severidad para su informe."""
    return {
        "instrument_changes": {
            "total": len(instrument_changes),
            "by_type": _count_by_field(instrument_changes, "change_type"),
            "by_severity": _count_by_field(instrument_changes, "severity"),
        },
        "requirement_changes": {
            "total": len(requirement_changes),
            "by_type": _count_by_field(requirement_changes, "change_type"),
            "by_severity": _count_by_field(requirement_changes, "severity"),
        },
        "critical_count": sum(
            1 for c in instrument_changes + requirement_changes
            if c.severity == ChangeSeverity.CRITICAL
        ),
        "high_count": sum(
            1 for c in instrument_changes + requirement_changes
            if c.severity == ChangeSeverity.HIGH
        ),
    }


def _count_by_field(items: List, field: str) -> Dict[str, int]:
    counts = {}
    for item in items:
        val = getattr(item, field, None)
        if val:
            key = val.value if hasattr(val, "value") else str(val)
            counts[key] = counts.get(key, 0) + 1
    return counts


def generate_change_summary(
    instrument_changes: List[InstrumentChange],
    requirement_changes: List[RequirementChange],
) -> str:
    """Genera un resumen legible de los cambios."""
    lines = ["Resumen de cambios detectados:", ""]

    if instrument_changes:
        lines.append(f"Instrumentos modificados: {len(instrument_changes)}")
        for c in instrument_changes:
            lines.append(f"  - {c.instrument_id}: {c.change_type.value} ({c.severity.value}) - {c.description}")
        lines.append("")

    if requirement_changes:
        lines.append(f"Requisitos modificados: {len(requirement_changes)}")
        # Agrupa por instrumento
        by_inst = {}
        for c in requirement_changes:
            by_inst.setdefault(c.instrument_id, []).append(c)
        for inst_id, changes in by_inst.items():
            lines.append(f"  {inst_id}: {len(changes)} cambios")
            for c in changes[:5]:  # Muestra los 5 primeros
                lines.append(f"    - {c.requirement_id}: {c.change_type.value} ({c.severity.value})")
            if len(changes) > 5:
                lines.append(f"    ... y {len(changes) - 5} más")
        lines.append("")

    # Resumen de severidades
    all_changes = instrument_changes + requirement_changes
    critical = sum(1 for c in all_changes if c.severity == ChangeSeverity.CRITICAL)
    high = sum(1 for c in all_changes if c.severity == ChangeSeverity.HIGH)

    if critical > 0:
        lines.append(f"⚠️  CRÍTICOS: {critical}")
    if high > 0:
        lines.append(f"⚠️  ALTOS: {high}")

    return "\n".join(lines)
