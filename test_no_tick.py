from src.ui.gui import MyClawApp
class NoTickApp(MyClawApp):
    def _tick(self):
        print("Tick blocked")
app = NoTickApp()
app.after(1000, app.destroy)
app.mainloop()
print("Clean exit")
