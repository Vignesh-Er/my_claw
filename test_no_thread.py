from src.ui.gui import MyClawApp
class NoThreadApp(MyClawApp):
    def __init__(self):
        super().__init__()
        # Wait, the thread is started in super().__init__(). We have to patch threading.Thread
import threading
threading.Thread = lambda *args, **kwargs: None
app = MyClawApp()
app.after(1000, app.destroy)
app.mainloop()
print("Clean exit")
