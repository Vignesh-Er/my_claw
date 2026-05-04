import sys
print("Importing", flush=True)
from src.ui.gui import MyClawApp
print("Instantiating", flush=True)
app = MyClawApp()
print("Setting after", flush=True)
app.after(500, app.destroy)
print("Entering mainloop", flush=True)
app.mainloop()
print("Done", flush=True)
