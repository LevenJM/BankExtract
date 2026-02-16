import os
import threading
import pandas as pd
import customtkinter as ctk
from tkinter import filedialog, messagebox
from .extractor import extract_bank_statement, validate_statement, parse_amount, PasswordRequiredError, unlock_pdf

# Set appearance and theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class PasswordDialog(ctk.CTkToplevel):
    def __init__(self, master, filename):
        super().__init__(master)
        self.title("Password Required")
        self.geometry("400x200")
        self.result = None
        self.label = ctk.CTkLabel(self, text=f"Enter password for:\n{filename}", wraplength=350)
        self.label.pack(pady=20)
        self.entry = ctk.CTkEntry(self, show="*", width=300)
        self.entry.pack(pady=10)
        self.entry.bind("<Return>", lambda e: self.on_ok())
        self.btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.btn_frame.pack(pady=10)
        self.ok_btn = ctk.CTkButton(self.btn_frame, text="OK", command=self.on_ok, width=100)
        self.ok_btn.pack(side="left", padx=10)
        self.cancel_btn = ctk.CTkButton(self.btn_frame, text="Skip", command=self.on_cancel, width=100, fg_color="gray")
        self.cancel_btn.pack(side="left", padx=10)
        self.grab_set()
        self.entry.focus_set()

    def on_ok(self):
        self.result = self.entry.get()
        self.destroy()

    def on_cancel(self):
        self.result = None
        self.destroy()

class StatementConverterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Standard Bank PDF Tool")
        self.geometry("900x700")
        self.pdf_files = []
        self.passwords = []
        self.processing = False

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(6, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="BankExtract", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.add_btn = ctk.CTkButton(self.sidebar_frame, text="Add PDF Files", command=self.add_files)
        self.add_btn.grid(row=1, column=0, padx=20, pady=10)

        self.clear_btn = ctk.CTkButton(self.sidebar_frame, text="Clear List", fg_color="transparent", border_width=2, command=self.clear_list)
        self.clear_btn.grid(row=2, column=0, padx=20, pady=10)

        self.convert_btn = ctk.CTkButton(self.sidebar_frame, text="Convert to Excel", fg_color="#2ecc71", hover_color="#27ae60", command=self.start_conversion)
        self.convert_btn.grid(row=3, column=0, padx=20, pady=10)

        self.unlock_btn = ctk.CTkButton(self.sidebar_frame, text="Unlock PDFs", fg_color="#3498db", hover_color="#2980b9", command=self.start_unlock)
        self.unlock_btn.grid(row=4, column=0, padx=20, pady=10)

        self.rename_var = ctk.BooleanVar(value=True)
        self.rename_check = ctk.CTkCheckBox(self.sidebar_frame, text="Rename by Date", variable=self.rename_var)
        self.rename_check.grid(row=5, column=0, padx=20, pady=10)

        self.appearance_mode_label = ctk.CTkLabel(self.sidebar_frame, text="Appearance Mode:", anchor="w")
        self.appearance_mode_label.grid(row=7, column=0, padx=20, pady=(10, 0))
        self.appearance_mode_optionemenu = ctk.CTkOptionMenu(self.sidebar_frame, values=["Light", "Dark", "System"], command=self.change_appearance_mode_event)
        self.appearance_mode_optionemenu.grid(row=8, column=0, padx=20, pady=(10, 20))
        self.appearance_mode_optionemenu.set("Dark")

        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.grid(row=0, column=1, padx=(20, 20), pady=(20, 20), sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(1, weight=1)

        self.header_label = ctk.CTkLabel(self.main_frame, text="Select Standard Bank PDF statements to process.", font=ctk.CTkFont(size=14))
        self.header_label.grid(row=0, column=0, padx=20, pady=10, sticky="w")

        self.file_list_frame = ctk.CTkScrollableFrame(self.main_frame, label_text="Files to Process")
        self.file_list_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        self.file_list_widgets = {}

        self.progress_bar = ctk.CTkProgressBar(self.main_frame)
        self.progress_bar.grid(row=2, column=0, padx=20, pady=(10, 0), sticky="ew")
        self.progress_bar.set(0)

        self.log_textbox = ctk.CTkTextbox(self.main_frame, height=150, font=("Courier New", 12))
        self.log_textbox.grid(row=3, column=0, padx=20, pady=10, sticky="ew")
        self.log_textbox.insert("0.0", "Welcome! Click 'Add PDF Files' to begin...\n")
        self.log_textbox.configure(state="disabled")

    def log(self, text):
        self.log_textbox.configure(state="normal")
        self.log_textbox.insert("end", text + "\n")
        self.log_textbox.see("end")
        self.log_textbox.configure(state="disabled")

    def change_appearance_mode_event(self, new_appearance_mode: str):
        ctk.set_appearance_mode(new_appearance_mode)

    def add_files(self):
        files = filedialog.askopenfilenames(filetypes=[("PDF files", "*.pdf")])
        for f in files: self.add_file_to_list(f)

    def add_file_to_list(self, file_path):
        if file_path not in self.pdf_files:
            self.pdf_files.append(file_path)
            row_frame = ctk.CTkFrame(self.file_list_frame)
            row_frame.pack(fill="x", padx=5, pady=2)
            name_label = ctk.CTkLabel(row_frame, text=os.path.basename(file_path), anchor="w", width=400)
            name_label.pack(side="left", padx=10)
            status_label = ctk.CTkLabel(row_frame, text="Pending", text_color="gray")
            status_label.pack(side="right", padx=10)
            self.file_list_widgets[file_path] = status_label
            self.log(f"Added: {os.path.basename(file_path)}")

    def clear_list(self):
        if self.processing: return
        self.pdf_files = []
        for widget in self.file_list_frame.winfo_children(): widget.destroy()
        self.file_list_widgets = {}
        self.progress_bar.set(0)
        self.log("List cleared.")

    def request_password(self, filename):
        result = []
        def ask():
            dialog = PasswordDialog(self, filename)
            self.wait_window(dialog)
            result.append(dialog.result)
        self.after(0, ask)
        import time
        while not result: time.sleep(0.1)
        return result[0]

    def set_processing_state(self, is_processing):
        self.processing = is_processing
        state = "disabled" if is_processing else "normal"
        self.add_btn.configure(state=state)
        self.clear_btn.configure(state=state)
        self.convert_btn.configure(state=state)
        self.unlock_btn.configure(state=state)

    def start_conversion(self):
        if not self.pdf_files:
            messagebox.showwarning("No Files", "Please add at least one PDF file.")
            return
        output_dir = filedialog.askdirectory(title="Select Output Directory for Excel Files")
        if not output_dir: return
        self.set_processing_state(True)
        threading.Thread(target=self.run_conversion, args=(output_dir,), daemon=True).start()

    def run_conversion(self, output_dir):
        grouped_dfs = {}
        total = len(self.pdf_files)
        for i, pdf_path in enumerate(self.pdf_files):
            filename = os.path.basename(pdf_path)
            self.log(f"Converting {filename}...")
            self.update_status(pdf_path, "Processing...", "orange")
            extracted = False
            while not extracted:
                try:
                    df, account_number, st_date = extract_bank_statement(pdf_path, passwords=self.passwords)
                    extracted = True
                    if df.empty:
                        self.update_status(pdf_path, "No Data Found", "red")
                        continue
                    
                    is_valid, msg = validate_statement(df)
                    self.update_status(pdf_path, f"OK ({account_number})", "green" if is_valid else "yellow")
                    
                    df_filtered = df[~df['Details'].str.contains("BALANCE BROUGHT FORWARD|OPENING BALANCE", case=False, na=False)].copy()
                    df_filtered['Date'] = pd.to_datetime(df_filtered['Date'], errors='coerce')
                    for col in ['Service Fee', 'Debits', 'Credits', 'Balance']:
                        if col in df_filtered.columns: df_filtered[col] = df_filtered[col].apply(parse_amount)
                    
                    if account_number not in grouped_dfs: grouped_dfs[account_number] = []
                    grouped_dfs[account_number].append(df_filtered)
                except PasswordRequiredError:
                    pw = self.request_password(filename)
                    if pw:
                        if pw not in self.passwords: self.passwords.append(pw)
                    else:
                        self.update_status(pdf_path, "Locked", "red")
                        extracted = True
                except Exception as e:
                    self.log(f"  Error: {str(e)}")
                    self.update_status(pdf_path, "Error", "red")
                    extracted = True
            self.progress_bar.set((i + 1) / total)

        if grouped_dfs:
            for acc_num, dfs in grouped_dfs.items():
                combined_df = pd.concat(dfs, ignore_index=True).sort_values('Date')
                output_path = os.path.join(output_dir, f"Statement_Account_{acc_num}.xlsx")
                with pd.ExcelWriter(output_path, engine='xlsxwriter', datetime_format='yyyy-mm-dd') as writer:
                    combined_df.to_excel(writer, sheet_name='Transactions', index=False)
                    workbook, worksheet = writer.book, writer.sheets['Transactions']
                    fmt = workbook.add_format({'num_format': 7})
                    worksheet.set_column('B:D', 15, fmt); worksheet.set_column('F:F', 18, fmt)
                    worksheet.set_column('A:A', 60); worksheet.set_column('E:E', 12)
                self.log(f"Saved account {acc_num}")
            messagebox.showinfo("Success", "Excel conversion complete!")
        self.set_processing_state(False)

    def start_unlock(self):
        if not self.pdf_files:
            messagebox.showwarning("No Files", "Please add at least one PDF file.")
            return
        output_dir = filedialog.askdirectory(title="Select Output Directory for Unlocked PDFs")
        if not output_dir: return
        self.set_processing_state(True)
        threading.Thread(target=self.run_unlock, args=(output_dir,), daemon=True).start()

    def run_unlock(self, output_dir):
        total = len(self.pdf_files)
        used_names = {}
        for i, pdf_path in enumerate(self.pdf_files):
            filename = os.path.basename(pdf_path)
            self.log(f"Unlocking {filename}...")
            self.update_status(pdf_path, "Unlocking...", "orange")
            extracted = False
            while not extracted:
                try:
                    # First get metadata to know the name
                    from .extractor import get_statement_metadata
                    acc, date, doc, processor = get_statement_metadata(pdf_path, self.passwords)
                    doc.close() # Close immediately as get_metadata opens it
                    
                    if self.rename_var.get():
                        base_name = date.strftime("%Y-%m-%d")
                        idx = used_names.get(base_name, 0)
                        final_name = f"{base_name}_{idx}.pdf" if idx > 0 else f"{base_name}.pdf"
                        used_names[base_name] = idx + 1
                    else:
                        final_name = filename.replace(".pdf", "_unlocked.pdf")
                    
                    output_path = os.path.join(output_dir, final_name)
                    unlock_pdf(pdf_path, output_path, self.passwords)
                    self.update_status(pdf_path, "Unlocked", "green")
                    extracted = True
                except PasswordRequiredError:
                    pw = self.request_password(filename)
                    if pw:
                        if pw not in self.passwords: self.passwords.append(pw)
                    else:
                        self.update_status(pdf_path, "Locked", "red")
                        extracted = True
                except Exception as e:
                    self.log(f"  Error: {str(e)}")
                    self.update_status(pdf_path, "Error", "red")
                    extracted = True
            self.progress_bar.set((i + 1) / total)
        messagebox.showinfo("Success", "PDF Unlocking complete!")
        self.set_processing_state(False)

    def update_status(self, file_path, status, color):
        self.after(0, lambda: self.file_list_widgets[file_path].configure(text=status, text_color=color))

if __name__ == "__main__":
    app = StatementConverterApp()
    app.mainloop()
