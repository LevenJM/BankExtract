import re
import os
from datetime import datetime
import pandas as pd
from .base import BaseProcessor

class StandardBankDebitProcessor(BaseProcessor):
    def can_process(self, doc) -> bool:
        text = doc[0].get_text()
        return "Standard Bank" in text and "Credit Card" not in text

    def get_account_number(self, doc) -> str:
        for page in doc:
            blocks = page.get_text("blocks")
            for b in blocks:
                txt = b[4]
                if "Account Summary" in txt or "Account Number" in txt:
                    match = re.search(r"(?:Account Summary|Account Number)\s*(?:Account)?\s*([\d\s\*]{5,})", txt, re.IGNORECASE)
                    if match:
                        return match.group(1).strip().replace(" ", "")
        return "Unknown"

    def get_statement_date(self, doc) -> datetime:
        text_p1 = doc[0].get_text()
        match = re.search(r"Statement\s+Date\s*[\n\r]*\s*(\d{1,2}\s+\w+\s+\d{2,4})", text_p1, re.IGNORECASE)
        if not match:
            match = re.search(r"to\s+(\d{1,2}\s+\w+\s+(\d{4}))", text_p1, re.IGNORECASE)
        if not match:
            match = re.search(r"(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{2,4})", text_p1, re.IGNORECASE)
        
        if match:
            date_str = re.sub(r'\s+', ' ', match.group(1).strip())
            formats = ["%d %B %Y", "%d %b %y", "%d %B %y", "%d %b %Y"]
            for fmt in formats:
                try:
                    dt = datetime.strptime(date_str, fmt)
                    if dt.year < 100: dt = dt.replace(year=2000 + dt.year)
                    return dt
                except: continue
        return datetime.now()

    def extract_transactions(self, doc, pdf_path, statement_date) -> pd.DataFrame:
        all_data = []
        for page_num in range(len(doc)):
            page = doc[page_num]
            drawings = page.get_drawings()
            table_rects = [d['rect'] for d in drawings if d['rect'].width > 200 and d['rect'].height > 50]
            words = page.get_text("words")
            
            found_headers = {}
            for w in words:
                txt = w[4].strip()
                if txt in ["Debits", "Credits", "Date"]: found_headers[txt] = w[0]
            
            is_2026_format = "Credits" in found_headers and found_headers["Credits"] < 350
            
            lines = []
            for w in words:
                y_center = (w[1] + w[3]) / 2
                found = False
                for line in lines:
                    if abs(line['y_center'] - y_center) < 3.0:
                        line['words'].append(w)
                        line['y_center'] = (line['y_center'] * (len(line['words']) - 1) + y_center) / len(line['words'])
                        found = True
                        break
                if not found: lines.append({'y_center': y_center, 'words': [w]})
            lines.sort(key=lambda l: l['y_center'])
            
            table_started = False
            for line in lines:
                line_words = sorted(line['words'], key=lambda w: w[0])
                line_text = " ".join([w[4] for w in line_words])
                if "Details" in line_text and "Balance" in line_text:
                    table_started = True
                    continue
                if not table_started: continue
                
                # Check for footer patterns first to stop processing immediately
                if self.is_footer_text(line_text):
                    table_started = False
                    break # Break the current page loop

                if table_rects:
                    y_mid = line['y_center']
                    if not any(r.y0 - 5 <= y_mid <= r.y1 + 5 for r in table_rects):
                        if any(x in line_text for x in ["Total", "VAT", "Standard Bank", "Summary"]):
                            table_started = False
                            break
                        continue

                if any(x in line_text for x in ["Fee Structure", "Account Summary", "VAT Summary", "Ageing Analysis", "Please verify"]):
                    table_started = False
                    break

                row_data = {"details": [], "service_fee": "", "debit": "", "credit": "", "date": [], "balance": ""}
                found_cols = False
                for w in line_words:
                    x_start, text = w[0], w[4]
                    if is_2026_format:
                        if x_start < 210:
                            if not any(x in text for x in ["Statement", "Invoice", "VAT", "Page"]):
                                row_data["details"].append(text)
                                found_cols = True
                        elif 210 <= x_start < 270:
                            row_data["service_fee"] = text
                            found_cols = True
                        elif 270 <= x_start < 335:
                            row_data["debit"] = text
                            found_cols = True
                        elif 335 <= x_start < 385:
                            row_data["credit"] = text
                            found_cols = True
                        elif 385 <= x_start < 460:
                            row_data["date"].append(text)
                            found_cols = True
                        elif 460 <= x_start:
                            row_data["balance"] = text
                            found_cols = True
                    else:
                        if x_start < 220:
                            if not any(x in text for x in ["Statement", "Invoice", "VAT", "Page"]):
                                row_data["details"].append(text)
                                found_cols = True
                        elif 220 <= x_start < 280:
                            row_data["service_fee"] = text
                            found_cols = True
                        elif 280 <= x_start < 385:
                            if text.endswith('-'): row_data["debit"] = text
                            else: row_data["credit"] = text
                            found_cols = True
                        elif 385 <= x_start < 450:
                            row_data["date"].append(text)
                            found_cols = True
                        elif 450 <= x_start:
                            row_data["balance"] = text
                            found_cols = True

                if not found_cols: continue
                details = " ".join(row_data["details"]).strip()
                date_str = " ".join(row_data["date"]).strip()
                balance = row_data["balance"].strip()
                debit = row_data["debit"].strip()
                credit = row_data["credit"].strip()
                service_fee = row_data["service_fee"].strip()
                if details in ["Details", "Service Fee", "Credits Debits", "Debits", "Credits", "Date", "Balance"]: continue
                
                final_date = date_str
                if date_str and re.match(r'^\d{2}\s\d{2}$', date_str):
                    m, d = map(int, date_str.split())
                    y = statement_date.year
                    if m == 12 and statement_date.month == 1: y -= 1
                    elif m > statement_date.month: y -= 1
                    final_date = f"{y}-{m:02d}-{d:02d}"
                
                is_new_transaction = (date_str != "" and (debit != "" or credit != "" or balance != "")) or \
                                     "OPENING BALANCE" in details.upper() or \
                                     "BALANCE BROUGHT FORWARD" in details.upper() or \
                                     ("BALANCE" in details.upper() and balance != "")
                if is_new_transaction:
                    all_data.append({"Details": details, "Service Fee": service_fee, "Debits": debit, "Credits": credit, "Date": final_date, "Balance": balance, "Source": os.path.basename(pdf_path)})
                else:
                    if all_data:
                        if details: all_data[-1]["Details"] += " " + details
                        if service_fee and not all_data[-1]["Service Fee"]: all_data[-1]["Service Fee"] = service_fee
                        if debit and not all_data[-1]["Debits"]: all_data[-1]["Debits"] = debit
                        if credit and not all_data[-1]["Credits"]: all_data[-1]["Credits"] = credit
                        if date_str and not all_data[-1]["Date"]: all_data[-1]["Date"] = final_date
                        if balance and not all_data[-1]["Balance"]: all_data[-1]["Balance"] = balance
        df = pd.DataFrame(all_data)
        if not df.empty: df['Details'] = df['Details'].str.replace(r'\s+', ' ', regex=True)
        return df
