print("Importing")
from src.ui.gui import MyClawApp
print("Instantiating")
app = MyClawApp()
print("Setting after")
app.after(500, app.destroy)
print("Entering mainloop")
app.mainloop()
print("Done")
