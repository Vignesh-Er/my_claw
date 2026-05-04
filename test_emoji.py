import customtkinter as ctk
app = ctk.CTk()
lbl = ctk.CTkLabel(app, text="💬")
lbl.pack()
app.after(500, app.destroy)
app.mainloop()
print("Clean exit")
