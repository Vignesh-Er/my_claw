import customtkinter as ctk
app = ctk.CTk()
tv = ctk.CTkTabview(app)
tv.pack()
tv.add("Tab 1")
tv.add("Tab 2")
app.after(500, app.destroy)
app.mainloop()
print("Clean exit")
