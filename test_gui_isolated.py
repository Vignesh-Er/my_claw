from src.ui.gui import MyClawApp
app = MyClawApp()
app.after(1000, app.destroy)
app.mainloop()
print("Clean exit")
