import customtkinter as ctk
app = ctk.CTk()
tv = ctk.CTkTabview(app)
tv.pack()
tv.add("📋 Plan")
app.after(500, app.destroy)
app.mainloop()
print("Clean exit")
