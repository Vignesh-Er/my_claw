import customtkinter as ctk
from src.agent.orchestrator import orchestrator
from src.inference.engine import engine
app = ctk.CTk()
app.after(1000, app.destroy)
app.mainloop()
print("Clean exit")
