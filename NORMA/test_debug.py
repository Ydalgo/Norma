#!/usr/bin/env python3
import sys
from pathlib import Path
import tempfile
from norma.evaluation.evidence import EvidenceCollector
from norma.domain.entities import Finding
from norma.domain.identifiers import generate_finding_id

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    collector = EvidenceCollector(root)
    finding = Finding(
        id=generate_finding_id(),
        requirement_id="REQ-001",
        assessment_id="ASM-001",
        descripcion="Test finding",
    )
    cmd = [sys.executable, "-c", "print('test output')"]
    print(f"Command: {cmd}")
    print(f"sys.executable: {sys.executable}")
    try:
        evidence = EvidenceCollector(root).collect_automated(
            finding=Finding(
                id=generate_finding_id(),
                requirement_id="REQ-001",
                assessment_id="ASM-001",
                descripcion="Test finding",
            ),
            requirement_id="REQ-001",
            command=[sys.executable, "-c", "print('test output')"],
        )
        print(f"Success: {evidence.salida}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
