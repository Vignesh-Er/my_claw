"""
MY_CLAW MAX PRO — MCP-Compliant Tool Server

Upgraded with 5 new Pro tools:
- append_file: Append to files without overwriting
- python_eval: Execute Python snippets safely
- http_request: Make HTTP GET/POST requests
- get_process_list: List running processes
- find_files: Advanced file finder with glob patterns

Original tools retained: run_command, read_file, write_file,
list_directory, search_files, system_info, edit_file
"""

from __future__ import annotations

import os
import asyncio
import glob
import platform
import psutil
from mcp.server.fastmcp import FastMCP

from src.tools.shell import shell
from src.safety.hitl_controller import hitl
from src.ui import terminal
from src.config import settings

mcp = FastMCP("my-claw-local-tools")


# ── Original Tools (retained) ───────────────────────────────────────

@mcp.tool()
async def run_command(command: str) -> str:
    """Execute a shell command with 3-tier safety classification."""
    tier, base_cmd = shell.classify_command(command)
    if tier == "blocked":
        return f"Error: Command '{base_cmd}' is FORBIDDEN for safety reasons."
    if tier == "gated":
        approved, modification = await hitl.request_approval(f"Execute command: {command}")
        if not approved:
            return "Error: Action DENIED by human operator."
        if modification:
            command = modification
    terminal.print_status(f"Executing: {command}", style="green")
    return await shell.execute(command)


@mcp.tool()
async def read_file(path: str) -> str:
    """Read file contents. Returns content or error message."""
    try:
        if not os.path.exists(path):
            return f"Error: File not found at {path}"
        if os.path.getsize(path) > 500_000:
            return f"Error: File too large ({os.path.getsize(path)} bytes). Use run_command with head/tail."
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        if len(content) > settings.safety.max_output_chars:
            return content[:settings.safety.max_output_chars] + "\n\n[TRUNCATED - Output exceeded safety limits. Only partial content shown.]"
        return content
    except Exception as e:
        return f"Error reading file: {e}"


@mcp.tool()
async def write_file(path: str, content: str) -> str:
    """Create or overwrite a file. Requires human approval."""
    approved, _ = await hitl.request_approval(f"Write to file: {path}")
    if not approved:
        return "Error: File write DENIED by human operator."
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Successfully wrote {len(content)} chars to {path}"
    except Exception as e:
        return f"Error writing file: {e}"


@mcp.tool()
async def list_directory(path: str = ".") -> str:
    """List directory contents with file sizes."""
    try:
        if not os.path.isdir(path):
            return f"Error: {path} is not a directory."
        entries = []
        for item in sorted(os.listdir(path)):
            full_path = os.path.join(path, item)
            if os.path.isdir(full_path):
                entries.append(f"  📁 {item}/")
            else:
                size = os.path.getsize(full_path)
                if size < 1024:
                    size_str = f"{size}B"
                elif size < 1048576:
                    size_str = f"{size/1024:.1f}KB"
                else:
                    size_str = f"{size/1048576:.1f}MB"
                entries.append(f"  📄 {item}  ({size_str})")
        return "\n".join(entries) if entries else "(empty directory)"
    except Exception as e:
        return f"Error listing directory: {e}"


@mcp.tool()
async def search_files(pattern: str, path: str = ".", max_results: int = 20) -> str:
    """Search for a pattern in files under the given directory."""
    try:
        if platform.system() == "Windows":
            cmd = f'findstr /s /n /i "{pattern}" "{path}\\*"'
        else:
            cmd = f'grep -rn --include="*" "{pattern}" "{path}" | head -{max_results}'
        result = await shell.execute(cmd)
        return result if result else f"No matches found for '{pattern}' in {path}"
    except Exception as e:
        return f"Error searching files: {e}"


@mcp.tool()
async def system_info() -> str:
    """Get system information: CPU, RAM, disk, and GPU status."""
    try:
        cpu_pct = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        info = (
            f"OS: {platform.system()} {platform.release()}\n"
            f"CPU: {psutil.cpu_count()} cores, {cpu_pct}% usage\n"
            f"RAM: {mem.used/1e9:.1f}GB / {mem.total/1e9:.1f}GB ({mem.percent}%)\n"
            f"Disk: {disk.used/1e9:.1f}GB / {disk.total/1e9:.1f}GB ({disk.percent}%)\n"
        )
        try:
            from src.safety.vram_monitor import vram_monitor
            vram_status = vram_monitor.check_and_alert()
            if vram_status:
                info += f"GPU VRAM: {vram_status}\n"
        except Exception:
            info += "GPU: N/A\n"
        return info
    except Exception as e:
        return f"Error getting system info: {e}"


@mcp.tool()
async def edit_file(path: str, old_text: str, new_text: str) -> str:
    """Edit a file by replacing a specific text section. Requires approval."""
    approved, _ = await hitl.request_approval(f"Edit file: {path}")
    if not approved:
        return "Error: File edit DENIED by human operator."
    try:
        if not os.path.exists(path):
            return f"Error: File not found at {path}"
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        if old_text not in content:
            return f"Error: Could not find the target text in {path}."
        new_content = content.replace(old_text, new_text, 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_content)
        return f"Successfully edited {path}"
    except Exception as e:
        return f"Error editing file: {e}"


# ── NEW PRO TOOLS ────────────────────────────────────────────────────

@mcp.tool()
async def append_file(path: str, content: str) -> str:
    """Append content to a file without overwriting. Requires approval."""
    approved, _ = await hitl.request_approval(f"Append to file: {path}")
    if not approved:
        return "Error: File append DENIED by human operator."
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(content)
        return f"Successfully appended {len(content)} chars to {path}"
    except Exception as e:
        return f"Error appending to file: {e}"


@mcp.tool()
async def python_eval(code: str) -> str:
    """Execute a Python code snippet and return the output. Requires approval."""
    approved, _ = await hitl.request_approval(f"Execute Python code:\n{code[:200]}")
    if not approved:
        return "Error: Python execution DENIED by human operator."
    try:
        import io, contextlib
        output_buffer = io.StringIO()
        with contextlib.redirect_stdout(output_buffer), contextlib.redirect_stderr(output_buffer):
            exec(code, {"__builtins__": __builtins__})
        result = output_buffer.getvalue()
        return result[:settings.safety.max_output_chars] if result else "(no output)"
    except Exception as e:
        return f"Python execution error: {e}"


@mcp.tool()
async def http_request(url: str, method: str = "GET", body: str = "") -> str:
    """Make an HTTP request (GET or POST). Requires approval."""
    approved, _ = await hitl.request_approval(f"HTTP {method} request to: {url}")
    if not approved:
        return "Error: HTTP request DENIED by human operator."
    try:
        import httpx
        async with httpx.AsyncClient(timeout=15.0) as client:
            if method.upper() == "POST":
                resp = await client.post(url, content=body)
            else:
                resp = await client.get(url)
            result = f"Status: {resp.status_code}\n{resp.text}"
            return result[:settings.safety.max_output_chars]
    except Exception as e:
        return f"HTTP request failed: {e}"


@mcp.tool()
async def get_process_list(filter_name: str = "") -> str:
    """List running processes, optionally filtered by name."""
    try:
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
            info = p.info
            name = info.get("name", "")
            if filter_name and filter_name.lower() not in name.lower():
                continue
            mem = info.get("memory_info")
            mem_mb = f"{mem.rss / 1e6:.1f}MB" if mem else "N/A"
            procs.append(f"  {info['pid']:>6d}  {name:<30s}  {mem_mb}")
        procs = procs[:50]  # Limit output
        header = f"  {'PID':>6s}  {'Name':<30s}  {'Memory'}"
        return header + "\n" + "\n".join(procs) if procs else "No matching processes found."
    except Exception as e:
        return f"Error listing processes: {e}"


@mcp.tool()
async def find_files(pattern: str, path: str = ".", max_results: int = 30) -> str:
    """Find files matching a glob pattern (e.g., '**/*.py')."""
    try:
        matches = glob.glob(os.path.join(path, pattern), recursive=True)
        matches = matches[:max_results]
        if not matches:
            return f"No files found matching '{pattern}' in {path}"
        return "\n".join(f"  📄 {m}" for m in sorted(matches))
    except Exception as e:
        return f"Error finding files: {e}"


# ── ULTRA PRO TOOLS ──────────────────────────────────────────────────

@mcp.tool()
async def web_search(query: str, max_results: int = 5) -> str:
    """Search the web using DuckDuckGo. Returns top results with title, URL, snippet."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                title = r.get("title", "")
                href = r.get("href", "")
                body = r.get("body", "")
                results.append(f"📌 {title}\n   URL: {href}\n   {body[:200]}")
        if not results:
            return f"No search results found for: {query}"
        return "\n\n".join(results)
    except Exception as e:
        return f"Web search failed: {e}"


@mcp.tool()
async def read_document(path: str) -> str:
    """Read and extract text from PDF or DOCX documents."""
    try:
        if not os.path.exists(path):
            return f"Error: File not found at {path}"

        ext = os.path.splitext(path)[1].lower()

        if ext == ".pdf":
            import fitz  # PyMuPDF
            doc = fitz.open(path)
            text_parts = []
            for page_num, page in enumerate(doc, 1):
                page_text = page.get_text()
                if page_text.strip():
                    text_parts.append(f"--- Page {page_num} ---\n{page_text.strip()}")
            doc.close()
            full_text = "\n\n".join(text_parts)
            if not full_text: return "PDF contains no extractable text."
            if len(full_text) > settings.safety.max_output_chars:
                return full_text[:settings.safety.max_output_chars] + "\n\n[TRUNCATED - PDF output exceeded safety limits.]"
            return full_text

        elif ext in (".docx", ".doc"):
            import docx
            doc = docx.Document(path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            full_text = "\n".join(paragraphs)
            if not full_text: return "Document is empty."
            if len(full_text) > settings.safety.max_output_chars:
                return full_text[:settings.safety.max_output_chars] + "\n\n[TRUNCATED - Document output exceeded safety limits.]"
            return full_text

        elif ext in (".txt", ".md", ".csv", ".log", ".json", ".yaml", ".yml"):
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            if len(content) > settings.safety.max_output_chars:
                return content[:settings.safety.max_output_chars] + "\n\n[TRUNCATED - Document output exceeded safety limits.]"
            return content

        else:
            return f"Unsupported document format: {ext}. Supported: .pdf, .docx, .txt, .md, .csv, .log"

    except Exception as e:
        return f"Error reading document: {e}"


@mcp.tool()
async def analyze_image(path: str, question: str = "Describe what is in this image in detail.") -> str:
    """Analyze an image using Gemma4 vision model. Describe objects, text, scenes."""
    try:
        if not os.path.exists(path):
            return f"Error: Image not found at {path}"

        from pathlib import Path
        import ollama as ollama_lib

        image_bytes = Path(path).read_bytes()
        size_mb = len(image_bytes) / (1024 * 1024)
        if size_mb > 20:
            return f"Error: Image too large ({size_mb:.1f}MB). Max 20MB."

        client = ollama_lib.AsyncClient(host=settings.inference.ollama_url)
        response = await client.chat(
            model=settings.inference.primary_model,
            messages=[{
                "role": "user",
                "content": question,
                "images": [image_bytes],
            }],
        )
        return response["message"]["content"]

    except Exception as e:
        return f"Image analysis failed: {e}"

