import customtkinter as ctk
app = ctk.CTk()
print("Starting mainloop, will destroy in 1s")
app.after(1000, app.destroy)
app.mainloop()
print("Mainloop finished cleanly")
