# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Recuperación basada en AST para NORMA: análisis de estructura de código y resolución de símbolos."""

from __future__ import annotations
import ast
import tokenize
import io
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, List as TypingList
from enum import Enum
from collections import defaultdict


class ASTNodeType(str, Enum):
    """Tipos de nodos del AST que se registran."""
    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    ASYNC_FUNCTION = "async_function"
    METHOD = "method"
    VARIABLE = "variable"
    IMPORT = "import"
    FROM_IMPORT = "from_import"
    CALL = "call"
    ATTRIBUTE = "attribute"
    CONSTANT = "constant"
    ANNOTATION = "annotation"


@dataclass
class ASTSymbol:
    """Un símbolo encontrado en el AST."""
    name: str
    node_type: ASTNodeType
    file_path: str
    line_start: int
    line_end: int
    column: int
    parent: Optional[str] = None
    decorators: List[str] = field(default_factory=list)
    annotations: Dict[str, str] = field(default_factory=dict)
    docstring: Optional[str] = None
    complexity: int = 1
    source_snippet: str = ""


@dataclass
class ASTFile:
    """AST analizado de un único fichero."""
    file_path: str
    module_name: str
    symbols: List[ASTSymbol] = field(default_factory=list)
    imports: List[Dict[str, Any]] = field(default_factory=list)
    complexity: int = 0
    lines_of_code: int = 0
    parse_errors: List[str] = field(default_factory=list)


@dataclass
class ASTRetrieverConfig:
    """Configuración del recuperador AST."""
    project_root: Path
    include_patterns: List[str] = field(default_factory=lambda: ["**/*.py"])
    exclude_patterns: List[str] = field(default_factory=lambda: [
        "**/__pycache__/**",
        "**/.venv/**",
        "**/venv/**",
        "**/.venv/**",
        "**/build/**",
        "**/dist/**",
        "**/*.pyc",
    ])
    max_file_size: int = 1024 * 1024  # 1 MB
    max_complexity: int = 50
    include_private: bool = False


class ASTRetriever:
    """
    Recuperación de estructura de código basada en AST.

    Analiza los ficheros fuente Python en AST y extrae:
    - Símbolos (clases, funciones, métodos, variables)
    - Relaciones de importación
    - Grafos de llamadas
    - Anotaciones de tipos
    - Métricas de complejidad
    """

    def __init__(self, config: ASTRetrieverConfig):
        self.config = config
        self._cache: Dict[str, ASTFile] = {}
        self._symbol_index: Dict[str, List[Tuple[str, ASTSymbol]]] = defaultdict(list)

    def _should_parse(self, file_path: Path) -> bool:
        """Comprueba si el fichero debe analizarse."""
        if file_path.stat().st_size > self.config.max_file_size:
            return False
        
        for pattern in self.config.exclude_patterns:
            if file_path.match(pattern):
                return False
        
        for pattern in self.config.include_patterns:
            if file_path.match(pattern):
                return True
        
        return False

    def parse_file(self, file_path: Path, use_cache: bool = True) -> ASTFile:
        """Analiza un único fichero Python en AST."""
        if use_cache and str(file_path) in self._cache:
            return self._cache[str(file_path)]

        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return ASTFile(
                file_path=str(file_path),
                module_name="",
                parse_errors=[f"Error de codificación en {file_path}"]
            )

        try:
            tree = ast.parse(content, filename=str(file_path))
        except SyntaxError as e:
            return ASTFile(
                file_path=str(file_path),
                module_name="",
                parse_errors=[f"Error de sintaxis en la línea {e.lineno}: {e.msg}"]
            )

        file_obj = ASTFile(
            file_path=str(file_path),
            module_name=file_path.stem,
        )

        # Recorre el AST
        visitor = ASTVisitor(file_obj, self.config)
        visitor.visit(tree)

        # Calcula la complejidad
        file_obj.complexity = sum(s.complexity for s in file_obj.symbols)
        file_obj.lines_of_code = len(content.splitlines())

        # Construye el índice de símbolos
        for symbol in file_obj.symbols:
            key = f"{symbol.name}"
            if symbol.parent:
                key = f"{symbol.parent}.{key}"
            self._symbol_index[key].append((str(file_path), symbol))

        # Guarda en la caché
        self._cache[str(file_path)] = file_obj

        return file_obj

    def parse_project(self, force_refresh: bool = False) -> Dict[str, ASTFile]:
        """Analiza todos los ficheros Python del proyecto."""
        if force_refresh:
            self._cache.clear()
            self._symbol_index.clear()

        project_root = self.config.project_root
        for file_path in project_root.rglob("*.py"):
            if self._should_parse(file_path):
                self.parse_file(file_path)

        return self._cache

    def find_symbol(
        self,
        name: str,
        node_type: Optional[ASTNodeType] = None,
        file_path: Optional[Path] = None
    ) -> List[Tuple[Path, ASTSymbol]]:
        """Busca símbolos por nombre (coincidencia exacta o parcial)."""
        results = []
        
        # Primero la coincidencia exacta
        if name in self._symbol_index:
            for file_path_str, symbol in self._symbol_index[name]:
                if file_path and file_path != str(file_path_str):
                    continue
                if node_type and symbol.node_type != node_type:
                    continue
                results.append((Path(file_path_str), symbol))
        
        # Coincidencia parcial: busca símbolos que terminen en .name o sean exactamente name
        if not results:
            for key, symbols in self._symbol_index.items():
                if key == name or key.endswith(f".{name}"):
                    for file_path_str, symbol in symbols:
                        if file_path and file_path != str(file_path_str):
                            continue
                        if node_type and symbol.node_type != node_type:
                            continue
                        results.append((Path(file_path_str), symbol))
        
        return results

    def find_references(
        self,
        symbol_name: str,
        include_imports: bool = True
    ) -> List[Tuple[Path, int, str]]:
        """Busca referencias a un símbolo (llamadas, referencias, etc.)."""
        results = []
        
        for file_path, file_obj in self._cache.items():
            content = Path(file_path).read_text(encoding="utf-8")
            lines = content.splitlines()
            
            # Por ahora búsqueda de texto simple; podría mejorarse con AST
            for i, line in enumerate(lines):
                if symbol_name in line and not line.strip().startswith("#"):
                    results.append((Path(file_path), i + 1, line.strip()))
        
        return results

    def get_call_graph(
        self,
        entry_points: Optional[List[str]] = None
    ) -> Dict[str, Set[str]]:
        """Construye el grafo de llamadas desde el AST."""
        call_graph = defaultdict(set)
        
        for file_path, file_obj in self._cache.items():
            for symbol in file_obj.symbols:
                if symbol.node_type in (ASTNodeType.FUNCTION, ASTNodeType.METHOD, ASTNodeType.ASYNC_FUNCTION):
                    # Busca las llamadas dentro de esta función
                    calls = self._extract_calls_from_symbol(symbol, file_path)
                    call_graph[symbol.name] = calls
        
        return dict(call_graph)

    def _extract_calls_from_symbol(
        self,
        symbol: ASTSymbol,
        file_path: str
    ) -> Set[str]:
        """Extrae las llamadas a funciones del código fuente de un símbolo."""
        calls = set()
        
        # Vuelve a analizar la función concreta para encontrar llamadas
        file_path = Path(symbol.file_path)
        content = file_path.read_text(encoding="utf-8")
        lines = content.splitlines()
        
        # Extrae las líneas de este símbolo
        symbol_lines = lines[symbol.line_start - 1:symbol.line_end]
        symbol_content = "\n".join(symbol_lines)
        
        try:
            tree = ast.parse(symbol_content)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        calls.add(node.func.id)
                    elif isinstance(node.func, ast.Attribute):
                        calls.add(node.func.attr)
        except SyntaxError:
            pass
        
        return calls

    def get_complexity_report(self) -> Dict[str, Any]:
        """Genera el informe de complejidad del proyecto."""
        total_files = len(self._cache)
        total_symbols = sum(len(f.symbols) for f in self._cache.values())
        total_complexity = sum(f.complexity for f in self._cache.values())
        total_loc = sum(f.lines_of_code for f in self._cache.values())

        # Funciones más complejas
        all_symbols = []
        for f in self._cache.values():
            for s in f.symbols:
                if s.node_type in (ASTNodeType.FUNCTION, ASTNodeType.METHOD, ASTNodeType.ASYNC_FUNCTION):
                    all_symbols.append((s.complexity, s.name, s.file_path, s.line_start))

        all_symbols.sort(key=lambda x: x[0], reverse=True)

        return {
            "total_files": total_files,
            "total_symbols": total_symbols,
            "total_complexity": total_complexity,
            "total_loc": total_loc,
            "avg_complexity_per_file": total_complexity / max(1, total_files),
            "top_complex_functions": [
                {"name": name, "file": file, "line": line, "complexity": comp}
                for comp, name, file, line in all_symbols[:20]
            ],
        }

    def clear_cache(self):
        """Vacía todas las cachés."""
        self._cache.clear()
        self._symbol_index.clear()


class ASTVisitor(ast.NodeVisitor):
    """Visitador del AST para extraer símbolos."""

    def __init__(self, file_obj: ASTFile, config: ASTRetrieverConfig):
        self.file_obj = file_obj
        self.config = config
        self.current_class: Optional[str] = None
        self.current_function: Optional[str] = None

    def visit(self, node):
        if isinstance(node, ast.Module):
            self.generic_visit(node)
        else:
            super().visit(node)

    def visit_Module(self, node):
        # Docstring del módulo
        docstring = ast.get_docstring(node)
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        symbol = ASTSymbol(
            name=node.name,
            node_type=ASTNodeType.CLASS,
            file_path=self.file_obj.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            column=node.col_offset,
            decorators=[self._get_decorator_name(d) for d in node.decorator_list],
            docstring=ast.get_docstring(node),
        )
        self.file_obj.symbols.append(symbol)

        old_class = self.current_class
        self.current_class = node.name
        self.generic_visit(node)
        self.current_class = old_class

    def visit_FunctionDef(self, node):
        is_async = isinstance(node, ast.AsyncFunctionDef)
        node_type = ASTNodeType.ASYNC_FUNCTION if is_async else ASTNodeType.FUNCTION
        if self.current_class:
            node_type = ASTNodeType.METHOD

        # Calcula la complejidad
        complexity = self._calculate_complexity(node)

        symbol = ASTSymbol(
            name=node.name,
            node_type=node_type,
            file_path=self.file_obj.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            column=node.col_offset,
            parent=self.current_class,
            decorators=[self._get_decorator_name(d) for d in node.decorator_list],
            annotations=self._extract_annotations(node),
            docstring=ast.get_docstring(node),
            complexity=complexity,
            source_snippet="",
        )
        self.file_obj.symbols.append(symbol)

        old_func = self.current_function
        self.current_function = node.name
        self.generic_visit(node)
        self.current_function = old_func

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)

    def visit_Assign(self, node):
        # Asignaciones de variables a nivel de módulo
        if not self.current_class and not self.current_function:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    symbol = ASTSymbol(
                        name=target.id,
                        node_type=ASTNodeType.VARIABLE,
                        file_path=self.file_obj.file_path,
                        line_start=node.lineno,
                        line_end=node.end_lineno or node.lineno,
                        column=node.col_offset,
                        annotations=self._extract_annotations_from_assign(node),
                        complexity=1,
                    )
                    self.file_obj.symbols.append(symbol)
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        # Asignaciones anotadas
        if isinstance(node.target, ast.Name) and not self.current_class and not self.current_function:
            symbol = ASTSymbol(
                name=node.target.id,
                node_type=ASTNodeType.VARIABLE,
                file_path=self.file_obj.file_path,
                line_start=node.lineno,
                line_end=node.end_lineno or node.lineno,
                column=node.col_offset,
                annotations={"type": ast.unparse(node.annotation) if hasattr(ast, 'unparse') else str(node.annotation)},
                complexity=1,
            )
            self.file_obj.symbols.append(symbol)
        self.generic_visit(node)

    def visit_Import(self, node):
        for alias in node.names:
            self.file_obj.imports.append({
                "type": "import",
                "module": alias.name,
                "alias": alias.asname,
                "line": node.lineno,
            })
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        module = node.module or ""
        for alias in node.names:
            self.file_obj.imports.append({
                "type": "from_import",
                "module": module,
                "name": alias.name,
                "alias": alias.asname,
                "level": node.level,
                "line": node.lineno,
            })
        self.generic_visit(node)

    def _get_decorator_name(self, node) -> str:
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return node.attr
        elif isinstance(node, ast.Call):
            return self._get_decorator_name(node.func)
        return ""

    def _extract_annotations(self, node: ast.FunctionDef) -> Dict[str, str]:
        annotations = {}
        for arg in node.args.args:
            if arg.annotation:
                annotations[arg.arg] = ast.unparse(arg.annotation) if hasattr(ast, 'unparse') else str(arg.annotation)
        if node.returns:
            annotations["return"] = ast.unparse(node.returns) if hasattr(ast, 'unparse') else str(node.returns)
        return annotations

    def _extract_annotations_from_assign(self, node: ast.Assign) -> Dict[str, str]:
        annotations = {}
        if hasattr(node, 'annotation') and node.annotation:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    annotations[target.id] = ast.unparse(node.annotation) if hasattr(ast, 'unparse') else str(node.annotation)
        return annotations

    def _calculate_complexity(self, node: ast.AST) -> int:
        """Calcula la complejidad ciclomática."""
        complexity = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        return complexity
