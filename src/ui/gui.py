"""
MY_CLAW ULTRA — Mission Control Dashboard
5-zone layout: Header, Mission Control, Center Workspace, Telemetry, Status Bar
"""
import asyncio, threading, time, psutil, datetime
import customtkinter as ctk
from typing import Optional
from src.agent.orchestrator import orchestrator
from src.agent.event_bus import event_bus
from src.safety.vram_monitor import vram_monitor
from src.safety.hitl_controller import hitl
from src.safety.loop_breaker import loop_breaker
from src.safety.anomaly_detector import anomaly_detector
from src.utils.profiler import profiler
from src.inference.engine import engine
from src.memory.knowledge_base import knowledge_base
from src.config import settings

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# ── Color Palette ──
C = dict(
    user="#2ecc71", think="#f39c12", action="#3498db", obs="#9b59b6",
    answer="#ecf0f1", error="#e74c3c", system="#7f8c8d",
    bg="#0d1117", bg2="#161b22", bg3="#21262d", bg4="#30363d",
    accent="#58a6ff", accent2="#1f6feb", green="#3fb950", red="#f85149",
    amber="#d29922", border="#30363d", text="#c9d1d9", dim="#8b949e",
    header="#010409", bar="#0d1117",
)

def _gauge_color(pct):
    if pct < 60: return C["green"]
    if pct < 85: return C["amber"]
    return C["red"]


class MyClawApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MY_CLAW ULTRA — Mission Control")
        self.geometry("1400x820")
        self.minsize(1100, 700)
        self.configure(fg_color=C["bg"])
        # Cached fonts to avoid X11 resource exhaustion
        self._f10 = ctk.CTkFont(size=10)
        self._f10b = ctk.CTkFont(size=10, weight="bold")
        self._f11 = ctk.CTkFont(size=11)
        self._f12 = ctk.CTkFont(size=12)
        self._f12m = ctk.CTkFont(family="monospace", size=12)
        self._f13m = ctk.CTkFont(family="monospace", size=13)
        self._f14 = ctk.CTkFont(size=14)
        self._f14b = ctk.CTkFont(size=14, weight="bold")
        self._f18b = ctk.CTkFont(size=18, weight="bold")
        self._f20b = ctk.CTkFont(size=20, weight="bold")
        self._steps_data, self._plan_data = [], []
        self._step_count, self._error_count, self._tool_use = 0, 0, 0
        self._start_time = time.time()
        self._task_running = False
        self._current_task_future = None
        self._build_header()
        self._build_body()
        self._build_status_bar()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=lambda: (asyncio.set_event_loop(self._loop), self._loop.run_forever()),
            daemon=True
        )
        self._thread.start()
        hitl.set_gui_callback(self._handle_hitl)
        event_bus.subscribe("*", self._on_agent_event)
        self.after(1000, self._tick)
        self._chat_msg("system", "Mission Control online. All systems nominal.")

    # ══════════════════════════════════════════════════════════════════
    # ZONE 1: HEADER BAR
    # ══════════════════════════════════════════════════════════════════
    def _build_header(self):
        hdr = ctk.CTkFrame(self, height=52, fg_color=C["header"], corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="🐾 MY_CLAW ULTRA", font=self._f20b,
                     text_color=C["accent"]).pack(side="left", padx=16)
        ctk.CTkLabel(hdr, text="MISSION CONTROL", font=self._f11,
                     text_color=C["dim"]).pack(side="left", padx=(0,20))
        self._model_badge = ctk.CTkLabel(hdr, text=engine.active_model,
            font=self._f12, text_color="#fff",
            fg_color=C["accent2"], corner_radius=8, width=120)
        self._model_badge.pack(side="left", padx=6)
        self._mode_badge = ctk.CTkLabel(hdr, text="● NORMAL",
            font=self._f12, text_color=C["green"])
        self._mode_badge.pack(side="left", padx=10)
        self._clock_lbl = ctk.CTkLabel(hdr, text="", font=self._f11,
                                        text_color=C["dim"])
        self._clock_lbl.pack(side="right", padx=16)
        self._session_lbl = ctk.CTkLabel(hdr, text="SES: —",
            font=self._f11, text_color=C["dim"])
        self._session_lbl.pack(side="right", padx=10)


    # ══════════════════════════════════════════════════════════════════
    # ZONE 2-4: BODY (Left Mission Control | Center Workspace | Right Telemetry)
    # ══════════════════════════════════════════════════════════════════
    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=6, pady=4)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # ── LEFT: Mission Control Panel ──
        left = ctk.CTkFrame(body, width=210, fg_color=C["bg2"], corner_radius=10,
                            border_width=1, border_color=C["border"])
        left.grid(row=0, column=0, sticky="ns", padx=(0,4))
        left.grid_propagate(False)

        self._sec("━━ MISSION STATUS ━━", left, C["accent"])
        self._task_lbl = ctk.CTkLabel(left, text="Idle", font=self._f11,
            text_color=C["text"], wraplength=180); self._task_lbl.pack(anchor="w", padx=12)
        self._elapsed_lbl = ctk.CTkLabel(left, text="⏱ 0s", text_color=C["dim"],
            font=self._f11); self._elapsed_lbl.pack(anchor="w", padx=12, pady=(0,6))

        self._sec("━━ TOOL ARSENAL ━━", left, C["action"])
        self._tools_list = ["run_command","read_file","write_file","append_file","list_directory",
                 "search_files","find_files","system_info","edit_file","python_eval",
                 "http_request","get_process_list","web_search","read_document","analyze_image"]
        self._tools_box = ctk.CTkTextbox(left, height=180, font=self._f10,
            fg_color="transparent", state="disabled", activate_scrollbars=False)
        self._tools_box.pack(fill="x", padx=8)
        self._refresh_tools()

        self._sec("━━ SAFETY ━━", left, C["amber"])
        self._hitl_lbl = ctk.CTkLabel(left, text="HITL: ✔ ON  │  0A / 0D",
            font=self._f10, text_color=C["green"]); self._hitl_lbl.pack(anchor="w", padx=12)
        self._loop_lbl = ctk.CTkLabel(left, text="Loops: 0  │  Anomalies: 0",
            font=self._f10, text_color=C["dim"]); self._loop_lbl.pack(anchor="w", padx=12)

        self._sec("━━ KNOWLEDGE BASE ━━", left, C["obs"])
        kbf = ctk.CTkFrame(left, fg_color="transparent"); kbf.pack(fill="x", padx=10, pady=(0,6))
        self._kb_lbl = ctk.CTkLabel(kbf, text=f"Tips: {len(knowledge_base._tips)}",
            font=self._f10, text_color=C["dim"]); self._kb_lbl.pack(side="left", padx=2)
        ctk.CTkButton(kbf, text="✎ Edit", width=40, height=20, fg_color=C["bg3"], font=("Arial", 10),
            command=self._open_kb_editor).pack(side="right", padx=2)

        self._sec("━━ CONTROLS ━━", left, C["red"])
        bf = ctk.CTkFrame(left, fg_color="transparent"); bf.pack(fill="x", padx=10, pady=4)
        ctk.CTkButton(bf, text="⛔ Kill Task", width=88, height=28, fg_color="#b62324",
            hover_color=C["red"], font=("Arial", 11),
            command=self._kill_task).pack(side="left", padx=(0,4))
        ctk.CTkButton(bf, text="⚠ Degrade", width=88, height=28, fg_color="#6e4000",
            hover_color=C["amber"], font=("Arial", 11),
            command=self._force_degrade).pack(side="left")

        # ── CENTER: Tabbed Workspace ──
        center = ctk.CTkFrame(body, fg_color="transparent")
        center.grid(row=0, column=1, sticky="nsew")
        center.grid_rowconfigure(0, weight=1)
        center.grid_columnconfigure(0, weight=1)

        self._tabview = ctk.CTkTabview(center, fg_color=C["bg2"],
            segmented_button_selected_color=C["accent2"],
            segmented_button_unselected_color=C["bg3"],
            border_width=1, border_color=C["border"])
        self._tabview.grid(row=0, column=0, sticky="nsew")
        self._tab_chat = self._tabview.add("Chat")
        self._tab_steps = self._tabview.add("Steps")
        self._tab_plan = self._tabview.add("Plan")
        self._tab_reason = self._tabview.add("Reasoning")

        for tab in [self._tab_chat, self._tab_steps, self._tab_plan, self._tab_reason]:
            tab.grid_rowconfigure(0, weight=1)
            tab.grid_columnconfigure(0, weight=1)

        self._chat_box = ctk.CTkTextbox(self._tab_chat, font=self._f13m,
            fg_color=C["bg"], state="disabled", border_width=0)
        self._chat_box.grid(row=0, column=0, sticky="nsew")

        self._steps_box = ctk.CTkTextbox(self._tab_steps, font=self._f12m,
            fg_color=C["bg"], state="disabled", border_width=0)
        self._steps_box.grid(row=0, column=0, sticky="nsew")

        self._plan_canvas = ctk.CTkCanvas(self._tab_plan, bg=C["bg"], highlightthickness=0)
        self._plan_canvas.grid(row=0, column=0, sticky="nsew")
        self._dag_nodes = {}

        self._reason_box = ctk.CTkTextbox(self._tab_reason, font=self._f12m,
            fg_color=C["bg"], state="disabled", border_width=0)
        self._reason_box.grid(row=0, column=0, sticky="nsew")

        # Input bar
        inp = ctk.CTkFrame(center, fg_color="transparent", height=50)
        inp.grid(row=1, column=0, sticky="ew", pady=(4,0))
        inp.grid_columnconfigure(0, weight=1)
        self._entry = ctk.CTkEntry(inp, placeholder_text="Ask MY_CLAW to do something...",
            height=42, font=self._f14, border_color=C["border"],
            fg_color=C["bg3"])
        self._entry.grid(row=0, column=0, sticky="ew", padx=(0,6))
        self._entry.bind("<Return>", lambda e: self._submit())
        self._send_btn = ctk.CTkButton(inp, text="▶ Send", width=100, height=42,
            fg_color=C["accent2"], hover_color=C["accent"], command=self._submit,
            font=("Arial", 14, "bold"))
        self._send_btn.grid(row=0, column=1)


        # ── RIGHT: Telemetry Dashboard ──
        right = ctk.CTkFrame(body, width=220, fg_color=C["bg2"], corner_radius=10,
                             border_width=1, border_color=C["border"])
        right.grid(row=0, column=2, sticky="ns", padx=(4,0))
        right.grid_propagate(False)

        self._sec("━━ SYSTEM GAUGES ━━", right, C["accent"])
        self._cpu_lbl = ctk.CTkLabel(right, text="CPU: 0%", font=self._f11,
            text_color=C["text"]); self._cpu_lbl.pack(anchor="w", padx=14)
        self._cpu_bar = ctk.CTkProgressBar(right, progress_color=C["green"],
            fg_color=C["bg4"], height=10, corner_radius=4)
        self._cpu_bar.pack(padx=14, fill="x"); self._cpu_bar.set(0)

        self._ram_lbl = ctk.CTkLabel(right, text="RAM: 0%", font=self._f11,
            text_color=C["text"]); self._ram_lbl.pack(anchor="w", padx=14, pady=(6,0))
        self._ram_bar = ctk.CTkProgressBar(right, progress_color=C["green"],
            fg_color=C["bg4"], height=10, corner_radius=4)
        self._ram_bar.pack(padx=14, fill="x"); self._ram_bar.set(0)

        self._vram_lbl = ctk.CTkLabel(right, text="VRAM: N/A", font=self._f11,
            text_color=C["text"]); self._vram_lbl.pack(anchor="w", padx=14, pady=(6,0))
        self._vram_bar = ctk.CTkProgressBar(right, progress_color=C["amber"],
            fg_color=C["bg4"], height=10, corner_radius=4)
        self._vram_bar.pack(padx=14, fill="x"); self._vram_bar.set(0)

        self._sec("━━ PERFORMANCE ━━", right, C["think"])
        self._tps_lbl = ctk.CTkLabel(right, text="⚡ 0.0 tok/s",
            font=self._f18b, text_color=C["think"])
        self._tps_lbl.pack(pady=(2,0))
        self._infer_lbl = ctk.CTkLabel(right, text="Inference: 0.0s",
            font=self._f10, text_color=C["dim"]); self._infer_lbl.pack()
        self._tooltime_lbl = ctk.CTkLabel(right, text="Tool exec: 0.0s",
            font=self._f10, text_color=C["dim"]); self._tooltime_lbl.pack()

        self._sec("━━ AGENT STATS ━━", right, C["green"])
        self._steps_lbl = ctk.CTkLabel(right, text="Steps: 0", font=self._f11,
            text_color=C["text"]); self._steps_lbl.pack(anchor="w", padx=14)
        self._tools_lbl = ctk.CTkLabel(right, text="Tool Calls: 0", font=self._f11,
            text_color=C["text"]); self._tools_lbl.pack(anchor="w", padx=14)
        self._tokens_lbl = ctk.CTkLabel(right, text="Tokens: 0", font=self._f11,
            text_color=C["text"]); self._tokens_lbl.pack(anchor="w", padx=14)
        self._errors_lbl = ctk.CTkLabel(right, text="Errors: 0", font=self._f11,
            text_color=C["red"]); self._errors_lbl.pack(anchor="w", padx=14)

        self._sec("━━ CONTEXT WINDOW ━━", right, C["accent"])
        self._ctx_lbl = ctk.CTkLabel(right, text="0 / 8192 tokens",
            font=self._f10, text_color=C["dim"]); self._ctx_lbl.pack(anchor="w", padx=14)
        self._ctx_bar = ctk.CTkProgressBar(right, progress_color=C["accent"],
            fg_color=C["bg4"], height=8, corner_radius=4)
        self._ctx_bar.pack(padx=14, fill="x", pady=(2,0)); self._ctx_bar.set(0)

        self._uptime_lbl = ctk.CTkLabel(right, text="Uptime: 0s",
            font=self._f10, text_color=C["dim"])
        self._uptime_lbl.pack(anchor="w", padx=14, pady=(10,0))

    # ══════════════════════════════════════════════════════════════════
    # ZONE 5: STATUS BAR
    # ══════════════════════════════════════════════════════════════════
    def _build_status_bar(self):
        sb = ctk.CTkFrame(self, height=26, fg_color=C["bar"], corner_radius=0,
                          border_width=1, border_color=C["border"])
        sb.pack(fill="x")
        sb.pack_propagate(False)
        self._status_lbl = ctk.CTkLabel(sb, text="● Ready", font=self._f10,
            text_color=C["green"]); self._status_lbl.pack(side="left", padx=12)
        self._sb_model = ctk.CTkLabel(sb, text=engine.active_model,
            font=self._f10, text_color=C["dim"]); self._sb_model.pack(side="right", padx=12)
        self._sb_ctx = ctk.CTkLabel(sb, text=f"CTX: {settings.inference.context_window}",
            font=self._f10, text_color=C["dim"]); self._sb_ctx.pack(side="right", padx=12)
        self._sb_session = ctk.CTkLabel(sb, text="Session: —",
            font=self._f10, text_color=C["dim"]); self._sb_session.pack(side="right", padx=12)
        self._sb_health = ctk.CTkLabel(sb, text="🟢 All Systems",
            font=self._f10, text_color=C["green"]); self._sb_health.pack(side="right", padx=12)

    # ── Helpers ──
    def _sec(self, title, parent, color):
        ctk.CTkLabel(parent, text=title, font=self._f10b,
                     text_color=color).pack(anchor="w", padx=10, pady=(10,2))

    def _refresh_tools(self):
        self._tools_box.configure(state="normal")
        self._tools_box.delete("1.0", "end")
        tc = profiler.stats.tool_calls if profiler.stats.tool_calls else {}
        for t in self._tools_list:
            if t in tc:
                self._tools_box.insert("end", f"  ● {t} ×{tc[t]}\n")
            else:
                self._tools_box.insert("end", f"  ◦ {t}\n")
        self._tools_box.configure(state="disabled")


    # ══════════════════════════════════════════════════════════════════
    # CHAT MESSAGES (color-coded)
    # ══════════════════════════════════════════════════════════════════
    def _chat_msg(self, msg_type, text):
        self._chat_box.configure(state="normal")
        colors = {"user": C["user"], "thinking": C["think"], "action": C["action"],
                  "observation": C["obs"], "answer": C["answer"], "error": C["red"],
                  "system": C["dim"]}
        icons = {"user": "👤 YOU", "thinking": "💭 THINKING", "action": "⚡ ACTION",
                 "observation": "👁 OBSERVE", "answer": "✅ ANSWER", "error": "❌ ERROR",
                 "system": "🔧 SYSTEM"}
        tag = f"t_{msg_type}_{time.time()}"
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        hdr = icons.get(msg_type, msg_type.upper())
        self._chat_box.insert("end", f"\n{'─'*60}\n")
        self._chat_box.insert("end", f" [{ts}] {hdr}\n", tag)
        self._chat_box.insert("end", f" {text}\n")
        self._chat_box.tag_config(tag, foreground=colors.get(msg_type, "#fff"))
        self._chat_box.see("end")
        self._chat_box.configure(state="disabled")

    # ══════════════════════════════════════════════════════════════════
    # STEPS TABLE
    # ══════════════════════════════════════════════════════════════════
    def _add_step_row(self, step, tool, elapsed, status):
        self._steps_data.append({"step": step, "tool": tool, "elapsed": elapsed, "status": status})
        self._steps_box.configure(state="normal")
        if len(self._steps_data) == 1:
            self._steps_box.insert("end", f"{'#':>4s}  {'Tool':<22s}  {'Time':>8s}  {'Status'}\n")
            self._steps_box.insert("end", "─" * 55 + "\n")
        icon = "✔" if "ok" in status.lower() or status == "✔" else "✖" if "err" in status.lower() else "⏳"
        self._steps_box.insert("end", f"{step:>4d}  {tool:<22s}  {elapsed:>7.1f}s  {icon} {status}\n")
        self._steps_box.see("end")
        self._steps_box.configure(state="disabled")

    # ══════════════════════════════════════════════════════════════════
    # PLAN DISPLAY (DAG VISUALIZER)
    # ══════════════════════════════════════════════════════════════════
    def _show_plan(self, steps):
        self._plan_canvas.delete("all")
        self._dag_nodes.clear()
        if not steps: return
        
        # 1. Compute depths
        depths = {}
        step_map = {s.get("id"): s for s in steps}
        
        def get_depth(sid):
            if sid in depths: return depths[sid]
            deps = step_map.get(sid, {}).get("dependencies", [])
            if not deps:
                depths[sid] = 0
            else:
                depths[sid] = max((get_depth(d) for d in deps if d in step_map), default=-1) + 1
            return depths[sid]
            
        for s in steps: get_depth(s.get("id"))
        
        # 2. Group by depth to compute X
        layers = {}
        for sid, d in depths.items():
            layers.setdefault(d, []).append(sid)
            
        coords = {}
        for d, sids in layers.items():
            y = d * 80 + 40
            width_per_node = 300
            total_width = len(sids) * width_per_node
            start_x = 400 - (total_width / 2) + (width_per_node / 2)
            for i, sid in enumerate(sids):
                x = start_x + (i * width_per_node)
                coords[sid] = (x, y)
                
        # 3. Draw edges
        for sid, step in step_map.items():
            cx, cy = coords[sid]
            for dep in step.get("dependencies", []):
                if dep in coords:
                    px, py = coords[dep]
                    self._plan_canvas.create_line(px, py+20, cx, cy-20, arrow="last", fill=C["border"], width=2)
                    
        # 4. Draw nodes
        for sid, step in step_map.items():
            cx, cy = coords[sid]
            goal = step.get("goal", "Unknown")
            box_id = self._plan_canvas.create_rectangle(cx-140, cy-20, cx+140, cy+20, 
                                                        fill=C["bg3"], outline=C["border"], width=2)
            text_id = self._plan_canvas.create_text(cx, cy, text=f"Step {sid}: {goal[:30]}", 
                                                    fill=C["dim"], font=("Arial", 10))
            badge_id = self._plan_canvas.create_text(cx+120, cy-10, text="", fill=C["amber"], font=("Arial", 10, "bold"))
            self._dag_nodes[sid] = {"box": box_id, "text": text_id, "badge": badge_id}
            
        self._plan_canvas.configure(scrollregion=self._plan_canvas.bbox("all"))

    def _update_plan_status(self, step_id, status):
        node = self._dag_nodes.get(step_id)
        if not node: return
        
        if status == "retrying":
            self._plan_canvas.itemconfig(node["badge"], text="↺")
            self._plan_canvas.itemconfig(node["box"], outline=C["amber"])
            return
            
        colors = {
            "running": (C["accent2"], "#fff"),
            "done": (C["green"], "#000"),
            "failed": (C["red"], "#fff")
        }
        bg, fg = colors.get(status, (C["bg3"], C["dim"]))
        self._plan_canvas.itemconfig(node["box"], fill=bg, outline=bg)
        self._plan_canvas.itemconfig(node["text"], fill=fg)
        if status in ("done", "failed"):
            self._plan_canvas.itemconfig(node["badge"], text="")

    # ══════════════════════════════════════════════════════════════════
    # REASONING TAB (NEW)
    # ══════════════════════════════════════════════════════════════════
    def _add_reasoning(self, step, thought):
        self._reason_box.configure(state="normal")
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self._reason_box.insert("end", f"\n┌─ Step {step} [{ts}] ─────────────────────────\n")
        self._reason_box.insert("end", f"│ {thought}\n")
        self._reason_box.insert("end", f"└{'─'*48}\n")
        self._reason_box.see("end")
        self._reason_box.configure(state="disabled")

    # ══════════════════════════════════════════════════════════════════
    # TELEMETRY TICK (1s interval)
    # ══════════════════════════════════════════════════════════════════
    def _tick(self):
        try:
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            self._cpu_bar.set(cpu / 100)
            self._cpu_bar.configure(progress_color=_gauge_color(cpu))
            self._cpu_lbl.configure(text=f"CPU: {cpu:.0f}%")
            self._ram_bar.set(ram / 100)
            self._ram_bar.configure(progress_color=_gauge_color(ram))
            self._ram_lbl.configure(text=f"RAM: {ram:.0f}%")
            try:
                vs = vram_monitor.get_status()
                if vs.available:
                    self._vram_bar.set(vs.usage_pct / 100)
                    self._vram_bar.configure(progress_color=_gauge_color(vs.usage_pct))
                    self._vram_lbl.configure(text=f"VRAM: {vs.usage_pct:.0f}% ({vs.used_mb}MB)")
            except: pass
            try:
                tps = profiler.stats.tokens_per_sec
                self._tps_lbl.configure(text=f"⚡ {tps:.1f} tok/s")
                self._infer_lbl.configure(text=f"Inference: {profiler.stats.inference_time:.1f}s")
                self._tooltime_lbl.configure(text=f"Tool exec: {profiler.stats.tool_exec_time:.1f}s")
                self._tokens_lbl.configure(text=f"Tokens: {profiler.stats.total_tokens}")
                tc = sum(profiler.stats.tool_calls.values()) if profiler.stats.tool_calls else 0
                self._tools_lbl.configure(text=f"Tool Calls: {tc}")
            except: pass
            self._model_badge.configure(text=engine.active_model)
            self._sb_model.configure(text=engine.active_model)
            if engine._degraded:
                self._mode_badge.configure(text="⚠ DEGRADED", text_color=C["red"])
                self._sb_health.configure(text="🟡 Degraded", text_color=C["amber"])
            else:
                self._mode_badge.configure(text="● NORMAL", text_color=C["green"])
                self._sb_health.configure(text="🟢 All Systems", text_color=C["green"])
            self._steps_lbl.configure(text=f"Steps: {self._step_count}")
            self._errors_lbl.configure(text=f"Errors: {self._error_count}")
            # Safety stats
            hs = hitl.stats
            self._hitl_lbl.configure(text=f"HITL: ✔ ON  │  {hs['approved']}A / {hs['denied']}D")
            ls = loop_breaker.stats
            ads = anomaly_detector.stats
            self._loop_lbl.configure(text=f"Loops: {ls['loops_detected']}  │  Anomalies: {ads['anomalies_detected']}")
            self._kb_lbl.configure(text=f"Tips: {len(knowledge_base._tips)}")
            # Uptime and clock
            uptime = int(time.time() - self._start_time)
            m, s = divmod(uptime, 60)
            self._uptime_lbl.configure(text=f"Uptime: {m}m {s}s")
            self._clock_lbl.configure(text=datetime.datetime.now().strftime("%H:%M:%S"))
            # Highlight active tools
            self._refresh_tools()
        except: pass
        self.after(1000, self._tick)


    # ══════════════════════════════════════════════════════════════════
    # AGENT EVENT CALLBACK
    # ══════════════════════════════════════════════════════════════════
    def _on_agent_event(self, event_type, data):
        def _update():
            if event_type == "thinking":
                self._step_count = data.get("step", 0)
                thought = data.get("thought", "")
                self._chat_msg("thinking", thought)
                self._add_reasoning(self._step_count, thought)
                self._steps_lbl.configure(text=f"Steps: {self._step_count}")
            elif event_type == "action":
                tool = data.get("tool", "?")
                elapsed = data.get("elapsed", 0)
                params_str = str(data.get("params", {}))[:100]
                self._chat_msg("action", f"{tool}({params_str})")
                self._add_step_row(data.get("step", 0), tool, elapsed, "✔")
                self._status_lbl.configure(text=f"● Executing: {tool}", text_color=C["action"])
                self._tool_use += 1
            elif event_type == "observation":
                self._chat_msg("observation", data.get("output", "")[:400])
            elif event_type == "answer":
                self._chat_msg("answer", data.get("summary", ""))
                self._status_lbl.configure(text="● Task completed", text_color=C["green"])
                self._task_running = False
                self._task_lbl.configure(text="Idle")
            elif event_type == "error":
                self._chat_msg("error", data.get("error", ""))
                self._error_count += 1
                self._errors_lbl.configure(text=f"Errors: {self._error_count}")
            elif event_type == "plan":
                self._show_plan(data.get("steps", []))
            elif event_type == "plan_step_status":
                self._update_plan_status(data.get("id"), data.get("status"))
        self.after(0, _update)

    # ══════════════════════════════════════════════════════════════════
    # SUBMIT / RUN TASK
    # ══════════════════════════════════════════════════════════════════
    def _submit(self):
        task = self._entry.get().strip()
        if not task or self._task_running:
            return
        self._entry.delete(0, "end")
        self._chat_msg("user", task)
        self._send_btn.configure(state="disabled")
        self._status_lbl.configure(text="● Processing...", text_color=C["amber"])
        self._task_running = True
        self._step_count, self._error_count, self._tool_use = 0, 0, 0
        self._steps_data.clear()
        self._steps_box.configure(state="normal")
        self._steps_box.delete("1.0", "end")
        self._steps_box.configure(state="disabled")
        self._reason_box.configure(state="normal")
        self._reason_box.delete("1.0", "end")
        self._reason_box.configure(state="disabled")
        self._start_time = time.time()
        self._task_lbl.configure(text=task[:40])
        # Reset tool highlights
        self._refresh_tools()
        self._current_task_future = asyncio.run_coroutine_threadsafe(
            self._run_task(task), self._loop)

    async def _run_task(self, task):
        try:
            profiler.reset()
            result = await orchestrator.start_task(task)
            summary = profiler.get_summary()
            sid = orchestrator.current_session_id or "—"
            res = result
            summ = summary
            self.after(0, lambda: self._chat_msg("answer", res))
            self.after(0, lambda: self._chat_msg("system", f"Performance:\n{summ}"))
            self.after(0, lambda: self._session_lbl.configure(text=f"SES: {sid}"))
            self.after(0, lambda: self._sb_session.configure(text=f"Session: {sid}"))
        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda: self._chat_msg("error", err_msg))
        finally:
            self._task_running = False
            self.after(0, lambda: self._send_btn.configure(state="normal"))
            self.after(0, lambda: self._status_lbl.configure(text="● Ready", text_color=C["green"]))

    # ══════════════════════════════════════════════════════════════════
    # EMERGENCY CONTROLS
    # ══════════════════════════════════════════════════════════════════
    def _kill_task(self):
        if self._current_task_future and self._task_running:
            self._current_task_future.cancel()
            self._task_running = False
            self._chat_msg("error", "Task killed by operator.")
            self._status_lbl.configure(text="● Task killed", text_color=C["red"])
            self._send_btn.configure(state="normal")
            self._task_lbl.configure(text="Idle")

    def _force_degrade(self):
        if engine._degraded:
            engine.restore()
            self._chat_msg("system", "Model RESTORED to primary.")
        else:
            engine.degrade()
            self._chat_msg("system", "Model DEGRADED to fallback.")

    # ══════════════════════════════════════════════════════════════════
    # ADAPTIVE MEMORY EDITOR
    # ══════════════════════════════════════════════════════════════════
    def _open_kb_editor(self):
        d = ctk.CTkToplevel(self)
        d.title("🧠 Adaptive Memory Editor")
        d.geometry("600x400")
        d.configure(fg_color=C["bg"])
        d.attributes("-topmost", True)
        d.grab_set()
        
        sf = ctk.CTkScrollableFrame(d, fg_color="transparent")
        sf.pack(fill="both", expand=True, padx=10, pady=10)
        
        def refresh():
            for widget in sf.winfo_children():
                widget.destroy()
            for i, tip in enumerate(knowledge_base._tips):
                f = ctk.CTkFrame(sf, fg_color=C["bg3"], corner_radius=6)
                f.pack(fill="x", pady=4)
                lbl = ctk.CTkLabel(f, text=tip.content[:100] + ("..." if len(tip.content)>100 else ""), 
                                   font=("Arial", 12), text_color=C["text"], justify="left", anchor="w")
                lbl.pack(side="left", padx=10, pady=10, fill="x", expand=True)
                def make_del(idx=i): 
                    return lambda e: (knowledge_base.delete_tip(idx), refresh(), self._kb_lbl.configure(text=f"Tips: {len(knowledge_base._tips)}"))
                del_lbl = ctk.CTkLabel(f, text="[DELETE]", text_color=C["red"], font=("Arial", 12), cursor="hand2")
                del_lbl.pack(side="right", padx=10)
                del_lbl.bind("<Button-1>", make_del())
        
        refresh()

    # ══════════════════════════════════════════════════════════════════
    # HITL DIALOG (Enhanced)
    # ══════════════════════════════════════════════════════════════════
    async def _handle_hitl(self, action_desc, risk_category):
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self.after(0, lambda: self._hitl_dialog(action_desc, risk_category, loop, future))
        return await future

    def _hitl_dialog(self, action_desc, risk_category, loop, future):
        d = ctk.CTkToplevel(self)
        d.title("🛡️ APPROVAL REQUIRED")
        d.geometry("640x440")
        d.configure(fg_color=C["bg"])
        d.attributes("-topmost", True)
        d.grab_set()
        rc = risk_category.lower()
        if "critical" in rc: rcolor = C["red"]
        elif "high" in rc: rcolor = C["amber"]
        else: rcolor = C["think"]
        ctk.CTkLabel(d, text="🛡️ HUMAN-IN-THE-LOOP GATE", font=self._f14b,
                     text_color=C["accent"]).pack(pady=(16,4))
        ctk.CTkLabel(d, text=risk_category, text_color=rcolor,
                     font=self._f12).pack(pady=4)
        tb = ctk.CTkTextbox(d, width=580, height=180, fg_color=C["bg3"],
                            font=self._f12m)
        tb.pack(padx=24, pady=8)
        tb.insert("0.0", action_desc)
        tb.configure(state="disabled")
        me = ctk.CTkEntry(d, placeholder_text="Optional modification...", width=580,
                          fg_color=C["bg3"], border_color=C["border"])
        me.pack(padx=24, pady=8)
        bf = ctk.CTkFrame(d, fg_color="transparent"); bf.pack(pady=12)
        def approve():
            m = me.get().strip()
            loop.call_soon_threadsafe(future.set_result, (True, m if m else None))
            d.destroy()
        def deny():
            loop.call_soon_threadsafe(future.set_result, (False, None))
            d.destroy()
        ctk.CTkButton(bf, text="✅ Approve", fg_color="#238636", hover_color=C["green"],
                      width=130, height=38, command=approve).pack(side="left", padx=10)
        ctk.CTkButton(bf, text="❌ Deny", fg_color="#b62324", hover_color=C["red"],
                      width=130, height=38, command=deny).pack(side="left", padx=10)

    def on_closing(self):
        self._loop.call_soon_threadsafe(self._loop.stop)
        self.destroy()


def launch_gui():
    app = MyClawApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
