# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Operaciones Git locales para los proyectos de NORMA."""

from __future__ import annotations
import subprocess
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
from enum import Enum

from norma.dependencias import NORMA_DIR_NAME, RUNS_FILE_NAME
from .paths import ensure_directory, validate_path


class GitError(Exception):
    """Error de una operación Git."""
    pass


class GitLocalConfig:
    """Configuración para las operaciones Git locales."""

    DEFAULT_INCLUDE_PATTERNS = [
        "*.py", "*.md", "*.txt", "*.json", "*.yaml", "*.yml",
        "*.toml", "*.cfg", "*.ini", "*.conf",
        "*.sql", "*.sh", "*.ps1", "*.bat",
        "Dockerfile*", "docker-compose*",
        ".gitignore", ".gitattributes", ".editorconfig",
    ]

    DEFAULT_EXCLUDE_PATTERNS = [
        "__pycache__/",
        ".pytest_cache/",
        ".mypy_cache/",
        ".ruff_cache/",
        "*.pyc",
        "*.pyo",
        "*.pyd",
        ".coverage",
        "htmlcov/",
        ".tox/",
        ".venv/",
        "venv/",
        "env/",
        "*.log",
        "*.tmp",
        "*.temp",
        ".DS_Store",
        "Thumbs.db",
        "*.swp",
        "*.swo",
        "*~",
        # Específicos de NORMA
        f"{NORMA_DIR_NAME}/ephemeral/",
        f"{NORMA_DIR_NAME}/backups/",
        f"{NORMA_DIR_NAME}/{RUNS_FILE_NAME}",  # Fichero grande, no necesario en Git
    ]

    def __init__(
        self,
        auto_init: bool = True,
        auto_commit: bool = False,
        commit_message_template: str = "NORMA: {action} - {timestamp}",
        include_patterns: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None,
        user_name: str = "NORMA Engine",
        user_email: str = "norma@local",
        commit_gpg_sign: bool = False,
    ):
        self.auto_init = auto_init
        self.auto_commit = auto_commit
        self.commit_message_template = commit_message_template
        self.include_patterns = include_patterns or self.DEFAULT_INCLUDE_PATTERNS.copy()
        self.exclude_patterns = exclude_patterns or self.DEFAULT_EXCLUDE_PATTERNS.copy()
        self.user_name = user_name
        self.user_email = user_email
        self.commit_gpg_sign = commit_gpg_sign


class GitStatus(str, Enum):
    """Estado del repositorio Git."""
    CLEAN = "clean"
    DIRTY = "dirty"
    UNTRACKED = "untracked"
    STAGED = "staged"
    CONFLICT = "conflict"
    NOT_A_REPO = "not_a_repo"
    ERROR = "error"


@dataclass
class GitFileStatus:
    """Estado de un fichero individual."""
    path: str
    status: str  # M, A, D, R, C, U, ?, !
    staged: bool = False
    unstaged: bool = False


@dataclass
class GitRepoStatus:
    """Estado completo del repositorio."""
    status: GitStatus
    branch: str
    commit_hash: Optional[str] = None
    commit_message: Optional[str] = None
    ahead: int = 0
    behind: int = 0
    files: List[GitFileStatus] = field(default_factory=list)
    untracked_count: int = 0
    staged_count: int = 0
    modified_count: int = 0
    message: str = ""


class GitLocalManager:
    """Gestiona las operaciones Git locales para los proyectos de NORMA."""

    def __init__(self, project_root: Path, config: Optional[GitLocalConfig] = None):
        self.project_root = Path(project_root).resolve()
        self.config = config or GitLocalConfig()
        self._git_dir = self.project_root / ".git"

    def _run_git(self, args: List[str], capture: bool = True) -> subprocess.CompletedProcess:
        """Ejecuta un comando git con la configuración adecuada."""
        cmd = ["git", "-C", str(self.project_root)] + args

        # Configura el usuario para este repositorio si no está establecido
        if self.config.user_name:
            subprocess.run(
                ["git", "-C", str(self.project_root), "config", "user.name", self.config.user_name],
                capture_output=True, check=False
            )
        if self.config.user_email:
            subprocess.run(
                ["git", "-C", str(self.project_root), "config", "user.email", self.config.user_email],
                capture_output=True, check=False
            )

        result = subprocess.run(
            cmd,
            capture_output=capture,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return result

    def is_repo(self) -> bool:
        """Comprueba si el directorio es un repositorio Git."""
        return (self.project_root / ".git").exists()

    def init_repo(self, force: bool = False) -> bool:
        """Inicializa el repositorio Git."""
        if self.is_repo() and not force:
            return False

        ensure_directory(self.project_root)

        # Inicializa el repositorio
        result = self._run_git(["init"])
        if result.returncode != 0:
            raise GitError(f"Fallo al inicializar el repositorio: {result.stderr}")

        # Configura el usuario
        self._run_git(["config", "user.name", self.config.user_name])
        self._run_git(["config", "user.email", self.config.user_email])

        # Crea el .gitignore
        self._create_gitignore()

        # Commit inicial si hay ficheros
        if self.config.auto_commit:
            self._run_git(["add", "-A"])
            self._run_git(["commit", "-m", "Commit inicial de NORMA"])

        return True

    def _create_gitignore(self) -> None:
        """Crea el .gitignore con los patrones configurados."""
        gitignore_path = self.project_root / ".gitignore"

        # Lee el existente si lo hay
        existing = ""
        if gitignore_path.exists():
            existing = gitignore_path.read_text(encoding="utf-8")

        # Construye el contenido nuevo
        lines = [existing.strip()] if existing else []
        lines.append("\n# Patrones gestionados por NORMA")
        lines.append("# Patrones incluidos (explícitos)")
        for pattern in self.config.include_patterns:
            lines.append(f"!{pattern}")

        lines.append("\n# Patrones excluidos")
        for pattern in self.config.exclude_patterns:
            lines.append(pattern)

        content = "\n".join(line for line in lines if line.strip()) + "\n"
        gitignore_path.write_text(content, encoding="utf-8")

    def status(self) -> GitRepoStatus:
        """Obtiene el estado del repositorio."""
        if not self.is_repo():
            return GitRepoStatus(status=GitStatus.NOT_A_REPO, branch="", message="No es un repositorio Git")

        # Obtiene la rama
        result = self._run_git(["branch", "--show-current"])
        branch = result.stdout.strip() if result.returncode == 0 else "unknown"

        # Obtiene el estado
        result = self._run_git(["status", "--porcelain=v1"])
        if result.returncode != 0:
            return GitRepoStatus(status=GitStatus.ERROR, branch=branch, message=result.stderr)

        lines = result.stdout.strip().splitlines() if result.stdout.strip() else []

        files = []
        staged_count = 0
        modified_count = 0
        untracked_count = 0

        for line in lines:
            if len(line) < 3:
                continue
            status_code = line[:2]
            file_path = line[3:].strip()

            staged = status_code[0] != " " and status_code[0] != "?"
            unstaged = status_code[1] != " "

            status_char = "?"
            if status_code[0] != " ":
                status_char = status_code[0]
            elif status_code[1] != " ":
                status_char = status_code[1]

            files.append(GitFileStatus(
                path=file_path,
                status=status_char,
                staged=staged,
                unstaged=unstaged,
            ))

            if staged:
                staged_count += 1
            if unstaged:
                modified_count += 1
            if status_code == "??":
                untracked_count += 1

        # Determina el estado general
        if not lines:
            status = GitStatus.CLEAN
        elif any(f.status == "U" or f.status == "UU" for f in files):
            status = GitStatus.CONFLICT
        elif staged_count > 0 and modified_count > 0:
            status = GitStatus.STAGED
        elif staged_count > 0:
            status = GitStatus.STAGED
        elif modified_count > 0:
            status = GitStatus.DIRTY
        elif untracked_count > 0:
            status = GitStatus.UNTRACKED
        else:
            status = GitStatus.CLEAN

        # Obtiene el commit actual
        commit_result = self._run_git(["rev-parse", "HEAD"])
        commit_hash = commit_result.stdout.strip()[:8] if commit_result.returncode == 0 else None

        # Obtiene el mensaje del commit
        commit_msg = None
        if commit_hash:
            msg_result = self._run_git(["log", "-1", "--pretty=%s", "HEAD"])
            if msg_result.returncode == 0:
                commit_msg = msg_result.stdout.strip()

        # Obtiene adelantado/retrasado
        ahead = 0
        behind = 0
        if commit_hash:
            upstream_result = self._run_git(["rev-list", "--left-right", "--count", "HEAD...@{u}"])
            if upstream_result.returncode == 0:
                parts = upstream_result.stdout.strip().split()
                if len(parts) == 2:
                    ahead = int(parts[0])
                    behind = int(parts[1])

        return GitRepoStatus(
            status=status,
            branch=branch,
            commit_hash=commit_hash,
            commit_message=commit_msg,
            ahead=ahead,
            behind=behind,
            files=files,
            untracked_count=untracked_count,
            staged_count=staged_count,
            modified_count=modified_count,
        )

    def add(self, paths: Optional[List[str]] = None) -> bool:
        """Añade ficheros al área de preparación."""
        args = ["add"]
        if paths:
            args.extend(paths)
        else:
            args.append("-A")

        result = self._run_git(args)
        return result.returncode == 0

    def commit(self, message: str, author: Optional[str] = None) -> bool:
        """Crea un commit con el mensaje dado."""
        if not self.config.auto_commit:
            # Permite el commit manual aunque auto_commit sea False
            pass

        args = ["commit", "-m", message]
        if self.config.commit_gpg_sign:
            args.append("-S")
        if author:
            args.extend(["--author", author])

        result = self._run_git(args)
        return result.returncode == 0

    def add_and_commit(self, message: str, paths: Optional[List[str]] = None) -> bool:
        """Añade y confirma en una sola operación."""
        if not self.add(paths):
            return False
        return self.commit(message)

    def log(self, limit: int = 10, oneline: bool = True) -> List[Dict[str, Any]]:
        """Obtiene el registro de commits."""
        args = ["log", f"-{limit}"]
        if oneline:
            args.append("--oneline")
        else:
            args.extend(["--pretty=format:%H|%an|%ae|%ad|%s", "--date=iso"])

        result = self._run_git(args)
        if result.returncode != 0:
            return []

        commits = []
        for line in result.stdout.strip().splitlines():
            if oneline:
                parts = line.split(" ", 1)
                if len(parts) == 2:
                    commits.append({"hash": parts[0], "message": parts[1]})
            else:
                parts = line.split("|", 4)
                if len(parts) == 5:
                    commits.append({
                        "hash": parts[0],
                        "author": parts[1],
                        "email": parts[2],
                        "date": parts[3],
                        "message": parts[4],
                    })
        return commits

    def diff(self, staged: bool = False, path: Optional[str] = None) -> str:
        """Muestra el diff."""
        args = ["diff"]
        if staged:
            args.append("--staged")
        if path:
            args.extend(["--", path])
        result = self._run_git(args)
        return result.stdout if result.returncode == 0 else ""

    def branch_list(self) -> List[str]:
        """Lista las ramas."""
        result = self._run_git(["branch", "--format=%(refname:short)"])
        if result.returncode != 0:
            return []
        return [b.strip() for b in result.stdout.strip().splitlines() if b.strip()]

    def checkout(self, branch: str, create: bool = False) -> bool:
        """Cambia a una rama."""
        args = ["checkout"]
        if create:
            args.append("-b")
        args.append(branch)
        result = self._run_git(args)
        return result.returncode == 0

    def remote_add(self, name: str, url: str) -> bool:
        """Añade un remoto."""
        result = self._run_git(["remote", "add", name, url])
        return result.returncode == 0

    def push(self, remote: str = "origin", branch: Optional[str] = None, force: bool = False) -> bool:
        """Envía al remoto."""
        args = ["push"]
        if force:
            args.append("--force")
        args.append(remote)
        if branch:
            args.append(branch)
        result = self._run_git(args)
        return result.returncode == 0

    def pull(self, remote: str = "origin", branch: Optional[str] = None) -> bool:
        """Trae desde el remoto."""
        args = ["pull", remote]
        if branch:
            args.append(branch)
        result = self._run_git(args)
        return result.returncode == 0


def init_git_local(
    project_root: Path,
    config: Optional[GitLocalConfig] = None,
) -> GitLocalManager:
    """Inicializa y devuelve un GitLocalManager."""
    manager = GitLocalManager(project_root, config)
    if not manager.is_repo():
        manager.init_repo()
    return manager


def is_git_repo(path: Path) -> bool:
    """Comprueba si la ruta es un repositorio Git."""
    return (Path(path).resolve() / ".git").exists()


def git_status(project_root: Path) -> GitRepoStatus:
    """Obtiene el estado Git de un proyecto."""
    manager = GitLocalManager(project_root)
    return manager.status()


def git_add_commit(
    project_root: Path,
    message: str,
    paths: Optional[List[str]] = None,
) -> bool:
    """Añade y confirma en una sola operación."""
    manager = GitLocalManager(project_root)
    return manager.add_and_commit(message, paths)
