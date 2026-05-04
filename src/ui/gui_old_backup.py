"""
MY_CLAW ULTRA — Spectacular Desktop GUI
3-panel layout, color-coded messages, tabbed view, live monitor.
"""
import asyncio, threading, time, psutil
import customtkinter as ctk
from typing import Optional
from src.agent.orchestrator import orchestrator
from src.agent.react_loop import set_gui_callback
from src.safety.vram_monitor import vram_monitor
from src.safety.hitl_controller import hitl
from src.utils.profiler import profiler
from src.inference.engine import engine

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# Color scheme
C_USER = "#2ecc71"
C_THINK = "#f39c12"
C_ACTION = "#3498db"
C_OBS = "#9b59b6"
C_ANSWER = "#ecf0f1"
C_ERROR = "#e74c3c"
C_SYSTEM = "#7f8c8d"
C_BG_DARK = "#1a1a2e"
C_BG_MID = "#16213e"
C_ACCENT = "#0f3460"


class MyClawApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MY_CLAW ULTRA — Autonomous AI Agent")
        self.geometry("1280x780")
        self.minsize(1000, 650)
        self.configure(fg_color=C_BG_DARK)
        self._steps_data = []
        self._plan_data = []
        self._step_count = 0
        self._start_time = time.time()

        self._build_header()
        self._build_body()
        self._build_status_bar()

        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=lambda: (asyncio.set_event_loop(self._loop), self._loop.run_forever()), daemon=True)
        self._thread.start()

        hitl.set_gui_callback(self._handle_hitl)
        set_gui_callback(self._on_agent_event)
        self.after(1000, self._tick)
        self._chat_msg("system", "MY_CLAW ULTRA initialized. Type a task below.")

    # ── Header ───────────────────────────────────────────────────────
    def _build_header(self):
        hdr = ctk.CTkFrame(self, height=50, fg_color=C_BG_MID, corner_radius=0)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text="🐾 MY_CLAW ULTRA", font=ctk.CTkFont(size=22, weight="bold"), text_color=C_ACTION).pack(side="left", padx=20)
        self._model_badge = ctk.CTkLabel(hdr, text=engine.active_model, font=ctk.CTkFont(size=13), text_color="cyan", fg_color=C_ACCENT, corner_radius=6)
        self._model_badge.pack(side="left", padx=10)
        self._mode_badge = ctk.CTkLabel(hdr, text="● NORMAL", font=ctk.CTkFont(size=13, weight="bold"), text_color=C_USER)
        self._mode_badge.pack(side="right", padx=20)

    # ── Body (3 panels) ─────────────────────────────────────────────
    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8, pady=4)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # LEFT sidebar
        sb = ctk.CTkFrame(body, width=200, fg_color=C_BG_MID, corner_radius=8)
        sb.grid(row=0, column=0, sticky="ns", padx=(0,4))
        ctk.CTkLabel(sb, text="── Stats ──", font=ctk.CTkFont(weight="bold")).pack(pady=(12,6))
        self._sb_steps = ctk.CTkLabel(sb, text="Steps: 0", text_color=C_ACTION); self._sb_steps.pack(anchor="w", padx=14)
        self._sb_tools = ctk.CTkLabel(sb, text="Tools: 0", text_color=C_OBS); self._sb_tools.pack(anchor="w", padx=14)
        self._sb_errors = ctk.CTkLabel(sb, text="Errors: 0", text_color=C_ERROR); self._sb_errors.pack(anchor="w", padx=14)
        self._sb_elapsed = ctk.CTkLabel(sb, text="Elapsed: 0s"); self._sb_elapsed.pack(anchor="w", padx=14, pady=(6,0))
        
        ctk.CTkLabel(sb, text="── Tools Available ──", font=ctk.CTkFont(weight="bold")).pack(pady=(16,4))
        tools = ["run_command","read_file","write_file","append_file","list_directory","search_files",
                 "find_files","system_info","edit_file","python_eval","http_request","get_process_list",
                 "web_search","read_document","analyze_image"]
        for t in tools:
            ctk.CTkLabel(sb, text=f"  • {t}", font=ctk.CTkFont(size=11), text_color="#aaa").pack(anchor="w", padx=10)

        # CENTER (tabs)
        center = ctk.CTkFrame(body, fg_color="transparent")
        center.grid(row=0, column=1, sticky="nsew")
        center.grid_rowconfigure(0, weight=1)
        center.grid_columnconfigure(0, weight=1)

        self._tabview = ctk.CTkTabview(center, fg_color=C_BG_MID, segmented_button_selected_color=C_ACCENT)
        self._tabview.grid(row=0, column=0, sticky="nsew")
        self._tab_chat = self._tabview.add("Chat")
        self._tab_steps = self._tabview.add("Steps")
        self._tab_plan = self._tabview.add("Plan")

        # Chat tab
        self._chat_box = ctk.CTkTextbox(self._tab_chat, font=ctk.CTkFont(family="monospace", size=13), fg_color=C_BG_DARK, state="disabled")
        self._chat_box.pack(fill="both", expand=True)
        # Steps tab
        self._steps_box = ctk.CTkTextbox(self._tab_steps, font=ctk.CTkFont(family="monospace", size=12), fg_color=C_BG_DARK, state="disabled")
        self._steps_box.pack(fill="both", expand=True)
        # Plan tab
        self._plan_box = ctk.CTkTextbox(self._tab_plan, font=ctk.CTkFont(family="monospace", size=12), fg_color=C_BG_DARK, state="disabled")
        self._plan_box.pack(fill="both", expand=True)

        # Input bar
        inp = ctk.CTkFrame(center, fg_color="transparent", height=50)
        inp.grid(row=1, column=0, sticky="ew", pady=(4,0))
        inp.grid_columnconfigure(0, weight=1)
        self._entry = ctk.CTkEntry(inp, placeholder_text="Ask MY_CLAW to do something...", height=42, font=ctk.CTkFont(size=14))
        self._entry.grid(row=0, column=0, sticky="ew", padx=(0,8))
        self._entry.bind("<Return>", lambda e: self._submit())
        self._send_btn = ctk.CTkButton(inp, text="Send", width=100, height=42, fg_color=C_ACCENT, hover_color=C_ACTION, command=self._submit)
        self._send_btn.grid(row=0, column=1)

        # RIGHT monitor
        mon = ctk.CTkFrame(body, width=200, fg_color=C_BG_MID, corner_radius=8)
        mon.grid(row=0, column=2, sticky="ns", padx=(4,0))
        ctk.CTkLabel(mon, text="── Monitor ──", font=ctk.CTkFont(weight="bold")).pack(pady=(12,6))
        self._cpu_lbl = ctk.CTkLabel(mon, text="CPU: 0%"); self._cpu_lbl.pack(anchor="w", padx=14)
        self._cpu_bar = ctk.CTkProgressBar(mon, progress_color=C_ACTION); self._cpu_bar.pack(padx=14, fill="x"); self._cpu_bar.set(0)
        self._ram_lbl = ctk.CTkLabel(mon, text="RAM: 0%"); self._ram_lbl.pack(anchor="w", padx=14, pady=(8,0))
        self._ram_bar = ctk.CTkProgressBar(mon, progress_color=C_USER); self._ram_bar.pack(padx=14, fill="x"); self._ram_bar.set(0)
        self._vram_lbl = ctk.CTkLabel(mon, text="VRAM: N/A"); self._vram_lbl.pack(anchor="w", padx=14, pady=(8,0))
        self._vram_bar = ctk.CTkProgressBar(mon, progress_color="#e74c3c"); self._vram_bar.pack(padx=14, fill="x"); self._vram_bar.set(0)
        self._tps_lbl = ctk.CTkLabel(mon, text="0.0 tok/s", font=ctk.CTkFont(size=16, weight="bold"), text_color=C_THINK)
        self._tps_lbl.pack(pady=(16,4))
        self._step_lbl = ctk.CTkLabel(mon, text="Steps: 0"); self._step_lbl.pack()
        self._elapsed_lbl = ctk.CTkLabel(mon, text="Time: 0s"); self._elapsed_lbl.pack()

    # ── Status Bar ───────────────────────────────────────────────────
    def _build_status_bar(self):
        sb = ctk.CTkFrame(self, height=28, fg_color=C_ACCENT, corner_radius=0)
        sb.pack(fill="x")
        self._status_lbl = ctk.CTkLabel(sb, text="Ready", font=ctk.CTkFont(size=11), text_color="#ccc")
        self._status_lbl.pack(side="left", padx=12)

    # ── Chat Messages (color-coded) ─────────────────────────────────
    def _chat_msg(self, msg_type: str, text: str):
        self._chat_box.configure(state="normal")
        colors = {"user": C_USER, "thinking": C_THINK, "action": C_ACTION, "observation": C_OBS, "answer": C_ANSWER, "error": C_ERROR, "system": C_SYSTEM}
        icons = {"user": "👤 YOU", "thinking": "💭 THINKING", "action": "⚡ ACTION", "observation": "👁 OBSERVATION", "answer": "✅ ANSWER", "error": "❌ ERROR", "system": "🔧 SYSTEM"}
        tag = f"tag_{msg_type}_{time.time()}"
        header = icons.get(msg_type, msg_type.upper())
        self._chat_box.insert("end", f"\n{'─'*60}\n")
        self._chat_box.insert("end", f" {header}\n", tag)
        self._chat_box.insert("end", f" {text}\n")
        self._chat_box.tag_config(tag, foreground=colors.get(msg_type, "#fff"))
        self._chat_box.see("end")
        self._chat_box.configure(state="disabled")

    # ── Steps Table ──────────────────────────────────────────────────
    def _add_step_row(self, step: int, tool: str, elapsed: float, status: str):
        self._steps_data.append({"step": step, "tool": tool, "elapsed": elapsed, "status": status})
        self._steps_box.configure(state="normal")
        if len(self._steps_data) == 1:
            self._steps_box.insert("end", f"{'#':>4s}  {'Tool':<22s}  {'Time':>8s}  {'Status'}\n")
            self._steps_box.insert("end", "─" * 55 + "\n")
        self._steps_box.insert("end", f"{step:>4d}  {tool:<22s}  {elapsed:>7.1f}s  {status}\n")
        self._steps_box.see("end")
        self._steps_box.configure(state="disabled")

    # ── Plan Display ─────────────────────────────────────────────────
    def _show_plan(self, steps: list):
        self._plan_box.configure(state="normal")
        self._plan_box.delete("1.0", "end")
        self._plan_box.insert("end", "📋 EXECUTION PLAN\n" + "═" * 50 + "\n\n")
        for s in steps:
            sid = s.get("id", "?")
            goal = s.get("goal", "Unknown")
            deps = s.get("dependencies", [])
            deps_str = ", ".join(str(d) for d in deps) if deps else "none"
            self._plan_box.insert("end", f"  Step {sid}: {goal}\n")
            self._plan_box.insert("end", f"         Dependencies: {deps_str}\n\n")
        self._plan_box.configure(state="disabled")

    # ── Telemetry Tick ───────────────────────────────────────────────
    def _tick(self):
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        self._cpu_bar.set(cpu / 100); self._cpu_lbl.configure(text=f"CPU: {cpu:.0f}%")
        self._ram_bar.set(ram / 100); self._ram_lbl.configure(text=f"RAM: {ram:.0f}%")
        try:
            vs = vram_monitor.get_status()
            if vs.available:
                self._vram_bar.set(vs.usage_pct / 100)
                self._vram_lbl.configure(text=f"VRAM: {vs.usage_pct:.0f}% ({vs.used_mb}MB)")
        except: pass
        try:
            self._tps_lbl.configure(text=f"⚡ {profiler.stats.tokens_per_sec:.1f} tok/s")
        except: pass
        self._model_badge.configure(text=engine.active_model)
        mode = "⚠ DEGRADED" if engine._degraded else "● NORMAL"
        self._mode_badge.configure(text=mode, text_color=C_ERROR if engine._degraded else C_USER)
        self._sb_steps.configure(text=f"Steps: {self._step_count}")
        tc = sum(profiler.stats.tool_calls.values()) if profiler.stats.tool_calls else 0
        self._sb_tools.configure(text=f"Tools: {tc}")
        self.after(1000, self._tick)

    # ── Agent Event Callback ─────────────────────────────────────────
    def _on_agent_event(self, event_type: str, data: dict):
        def _update():
            if event_type == "thinking":
                self._step_count = data.get("step", 0)
                self._chat_msg("thinking", data.get("thought", ""))
                self._step_lbl.configure(text=f"Steps: {self._step_count}")
            elif event_type == "action":
                tool = data.get("tool", "?")
                elapsed = data.get("elapsed", 0)
                params_str = str(data.get("params", {}))[:100]
                self._chat_msg("action", f"{tool}({params_str})")
                self._add_step_row(data.get("step", 0), tool, elapsed, "✔")
                self._status_lbl.configure(text=f"Executing: {tool}")
            elif event_type == "observation":
                self._chat_msg("observation", data.get("output", "")[:400])
            elif event_type == "answer":
                self._chat_msg("answer", data.get("summary", ""))
                self._status_lbl.configure(text="Task completed")
            elif event_type == "error":
                self._chat_msg("error", data.get("error", ""))
                self._sb_errors.configure(text=f"Errors: {int(self._sb_errors.cget('text').split(':')[1]) + 1}")
            elif event_type == "plan":
                self._show_plan(data.get("steps", []))
        self.after(0, _update)

    # ── Submit ───────────────────────────────────────────────────────
    def _submit(self):
        task = self._entry.get().strip()
        if not task: return
        self._entry.delete(0, "end")
        self._chat_msg("user", task)
        self._send_btn.configure(state="disabled")
        self._status_lbl.configure(text="Processing...")
        self._step_count = 0
        self._steps_data.clear()
        self._steps_box.configure(state="normal"); self._steps_box.delete("1.0", "end"); self._steps_box.configure(state="disabled")
        self._start_time = time.time()
        asyncio.run_coroutine_threadsafe(self._run_task(task), self._loop)

    async def _run_task(self, task: str):
        try:
            profiler.reset()
            result = await orchestrator.start_task(task)
            summary = profiler.get_summary()
            self.after(0, lambda: self._chat_msg("answer", result))
            self.after(0, lambda: self._chat_msg("system", f"Performance:\n{summary}"))
        except Exception as e:
            self.after(0, lambda: self._chat_msg("error", str(e)))
        finally:
            self.after(0, lambda: self._send_btn.configure(state="normal"))
            self.after(0, lambda: self._status_lbl.configure(text="Ready"))

    # ── HITL ─────────────────────────────────────────────────────────
    async def _handle_hitl(self, action_desc: str, risk_category: str):
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self.after(0, lambda: self._hitl_dialog(action_desc, risk_category, loop, future))
        return await future

    def _hitl_dialog(self, action_desc, risk_category, loop, future):
        d = ctk.CTkToplevel(self); d.title("🛡️ APPROVAL REQUIRED"); d.geometry("620x420"); d.attributes("-topmost", True); d.grab_set()
        ctk.CTkLabel(d, text=risk_category, text_color=C_THINK, font=ctk.CTkFont(size=14, weight="bold")).pack(pady=10)
        tb = ctk.CTkTextbox(d, width=570, height=200); tb.pack(padx=20, pady=8); tb.insert("0.0", action_desc); tb.configure(state="disabled")
        me = ctk.CTkEntry(d, placeholder_text="Optional modification...", width=570); me.pack(padx=20, pady=8)
        bf = ctk.CTkFrame(d, fg_color="transparent"); bf.pack(pady=10)
        def approve():
            m = me.get().strip(); loop.call_soon_threadsafe(future.set_result, (True, m if m else None)); d.destroy()
        def deny():
            loop.call_soon_threadsafe(future.set_result, (False, None)); d.destroy()
        ctk.CTkButton(bf, text="✅ Approve", fg_color="#27ae60", hover_color="#2ecc71", command=approve).pack(side="left", padx=10)
        ctk.CTkButton(bf, text="❌ Deny", fg_color="#c0392b", hover_color="#e74c3c", command=deny).pack(side="left", padx=10)

    def on_closing(self):
        self._loop.call_soon_threadsafe(self._loop.stop)
        self.destroy()


def launch_gui():
    app = MyClawApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
