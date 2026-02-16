import re
import os
from datetime import datetime
import pandas as pd
from .base import BaseProcessor

class StandardBankCreditProcessor(BaseProcessor):
    def can_process(self, doc) -> bool:
        text = doc[0].get_text()
        return "Standard Bank" in text and "Credit Card" in text

    def get_account_number(self, doc) -> str:
        for page in doc:
            blocks = page.get_text("blocks")
            for b in blocks:
                txt = b[4]
                if "Account Summary" in txt:
                    match = re.search(r"Account\s+(\d{4}\s+[\*\s]+\d{4})", txt, re.IGNORECASE)
                    if match:
                        return match.group(1).strip().replace(" ", "")
        return "Unknown"

    def get_statement_date(self, doc) -> datetime:
        text_p1 = doc[0].get_text()
        match = re.search(r"Statement\s+Date\s*[\n\r]*\s*(\d{1,2}\s+\w+\s+\d{2,4})", text_p1, re.IGNORECASE)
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
            table_rects = [d['rect'] for d in drawings if d['rect'].width > 100 and d['rect'].height > 50]
            words = page.get_text("words")
            page_text = page.get_text()
            if "Transaction details" not in page_text and "Closing balance" not in page_text: continue

            lines = []
            for w in words:
                y_center = (w[1] + w[3]) / 2
                found = False
                for line in lines:
                    if abs(line['y_center'] - y_center) < 2.5:
                        line['words'].append(w)
                        line['y_center'] = (line['y_center'] * (len(line['words']) - 1) + y_center) / len(line['words'])
                        found = True
                        break
                if not found: lines.append({'y_center': y_center, 'words': [w]})
            lines.sort(key=lambda l: l['y_center'])

            current_section = "DEBIT"
            table_started = False
            for line in lines:
                line_words = sorted(line['words'], key=lambda w: w[0])
                line_text = " ".join([w[4] for w in line_words])
                if "Transaction details" in line_text:
                    table_started = True
                    continue
                if not table_started: continue
                y_mid = line['y_center']
                if table_rects:
                    if not any(r.y0 - 2 <= y_mid <= r.y1 + 2 for r in table_rects):
                        if "Closing balance" in line_text or "Continued on" in line_text:
                            table_started = False
                            break
                        continue

                left_half = [w for w in line_words if w[0] < 300]
                right_half = [w for w in line_words if w[0] >= 300]
                for half in [left_half, right_half]:
                    if not half: continue
                    txt = " ".join([w[4] for w in half])
                    if "Credits" in txt: current_section = "CREDIT"; continue
                    if "Debit" in txt: current_section = "DEBIT"; continue
                    h_words = half
                    if len(h_words) < 2: continue
                    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                    found_month_idx = -1
                    for idx, w in enumerate(h_words):
                        if w[4] in months:
                            found_month_idx = idx
                            break
                    if found_month_idx != -1 and found_month_idx > 0:
                        day = h_words[found_month_idx-1][4]
                        month_name = h_words[found_month_idx][4]
                        year_short = h_words[found_month_idx+1][4] if (found_month_idx+1 < len(h_words) and h_words[found_month_idx+1][4].isdigit() and len(h_words[found_month_idx+1][4])==2) else str(statement_date.year)[2:]
                        try:
                            trans_date = datetime.strptime(f"{day} {month_name} {year_short}", "%d %b %y")
                            date_val = trans_date.strftime("%Y-%m-%d")
                            amount_str = h_words[-1][4]
                            desc_words = h_words[found_month_idx + (2 if year_short.isdigit() and len(year_short)==2 else 1) : -1]
                            description = " ".join([w[4] for w in desc_words])
                            if description:
                                all_data.append({"Details": description, "Service Fee": "", "Debits": amount_str if current_section == "DEBIT" else "", "Credits": amount_str if current_section == "CREDIT" else "", "Date": date_val, "Balance": "", "Source": os.path.basename(pdf_path)})
                        except:
                            if all_data: all_data[-1]["Details"] += " " + " ".join([w[4] for w in h_words])
                    elif all_data and not any(m in txt for m in months):
                        all_data[-1]["Details"] += " " + txt
        df = pd.DataFrame(all_data)
        if not df.empty: df['Details'] = df['Details'].str.replace(r'\s+', ' ', regex=True)
        return df
