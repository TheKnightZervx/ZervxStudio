"""Allowlisted local tools for ZervxStudio. No shell or arbitrary code execution."""
import ast
import datetime
import math
import operator
from pathlib import Path


class ToolKit:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()
        self._operations = {
            ast.Add: operator.add, ast.Sub: operator.sub,
            ast.Mult: operator.mul, ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
            ast.Pow: operator.pow,
        }

    def describe_tools(self):
        return [
            {"type": "function", "function": {
                "name": "calculate",
                "description": "Evaluate basic arithmetic with numbers, parentheses and + - * / // % **.",
                "parameters": {"type": "object", "properties": {
                    "expression": {"type": "string"}}, "required": ["expression"]}}},
            {"type": "function", "function": {
                "name": "get_current_time",
                "description": "Get the computer's local date and time.",
                "parameters": {"type": "object", "properties": {}}}},
            {"type": "function", "function": {
                "name": "list_directory",
                "description": "List files and folders inside the current workspace or a subfolder.",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string", "description": "Relative folder path; use . for workspace root."}}}}},
            {"type": "function", "function": {
                "name": "read_text_file",
                "description": "Read a UTF-8 text file inside the current workspace, up to 20000 bytes.",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}}, "required": ["path"]}}},
            {"type": "function", "function": {
                "name": "write_text_file",
                "description": "Create or replace a UTF-8 text file inside the current workspace. Always asks the user for terminal confirmation.",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["path", "content"]}}}
        ]

    def _safe_path(self, value):
        candidate = (self.workspace / str(value or ".")).resolve()
        try:
            candidate.relative_to(self.workspace)
        except ValueError as exc:
            raise ValueError("That path is outside the current workspace.") from exc
        return candidate

    def _calculate_node(self, node):
        if isinstance(node, ast.Expression):
            return self._calculate_node(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = self._calculate_node(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in self._operations:
            left = self._calculate_node(node.left)
            right = self._calculate_node(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 8:
                raise ValueError("Exponent is too large.")
            result = self._operations[type(node.op)](left, right)
            if type(result) not in (int, float) or not math.isfinite(result):
                raise ValueError("Result must be a finite real number.")
            if abs(result) > 10**100:
                raise ValueError("Result is too large.")
            return result
        raise ValueError("Only basic arithmetic is allowed.")

    def execute(self, name, arguments):
        if not isinstance(arguments, dict):
            return {"error": "Tool arguments must be an object."}
        try:
            if name == "calculate":
                tree = ast.parse(arguments.get("expression", ""), mode="eval")
                return {"result": self._calculate_node(tree)}
            if name == "get_current_time":
                return {"local_time": datetime.datetime.now().astimezone().isoformat()}
            if name == "list_directory":
                folder = self._safe_path(arguments.get("path", "."))
                if not folder.is_dir():
                    return {"error": "Folder not found."}
                entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
                return {"path": str(folder.relative_to(self.workspace)) or ".",
                        "entries": [{"name": p.name, "type": "directory" if p.is_dir() else "file"}
                                    for p in entries[:200]]}
            if name == "read_text_file":
                path = self._safe_path(arguments.get("path", ""))
                if not path.is_file():
                    return {"error": "File not found."}
                if path.stat().st_size > 20000:
                    return {"error": "File exceeds the 20000-byte safety limit."}
                return {"path": str(path.relative_to(self.workspace)),
                        "content": path.read_text(encoding="utf-8")}
            if name == "write_text_file":
                path = self._safe_path(arguments.get("path", ""))
                if path.exists() and path.is_dir():
                    return {"error": "The target is a directory."}
                content = arguments.get("content", "")
                if not isinstance(content, str) or len(content) > 50000:
                    return {"error": "Content must be text under 50000 characters."}
                print("\nZervxStudio wants to write:", path)
                print("Preview:", repr(content[:300]))
                approval = input("Allow this file write? [y/N]: ").strip().lower()
                if approval != "y":
                    return {"status": "cancelled", "message": "User denied the write."}
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                return {"status": "success", "path": str(path.relative_to(self.workspace))}
            return {"error": "Unknown tool: " + str(name)}
        except (OSError, UnicodeError, SyntaxError, ValueError, ZeroDivisionError,
                OverflowError) as exc:
            return {"error": str(exc)}
