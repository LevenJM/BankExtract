import re
import os
from datetime import datetime
import pandas as pd

class BaseProcessor:
    """Base class for all statement processors."""
    
    def can_process(self, doc) -> bool:
        """Return True if this processor can handle the given PDF document."""
        raise NotImplementedError
        
    def extract_transactions(self, doc, pdf_path, statement_date) -> pd.DataFrame:
        """Extract transactions from the PDF document."""
        raise NotImplementedError
        
    def get_account_number(self, doc) -> str:
        """Extract account number from the PDF document."""
        raise NotImplementedError
        
    def get_statement_date(self, doc) -> datetime:
        """Extract statement date from the PDF document."""
        raise NotImplementedError

    def parse_amount(self, amount_str):
        if not amount_str or amount_str == "##": return 0.0
        clean = re.sub(r'[^\d,\.-]', '', amount_str)
        if not clean: return 0.0
        is_negative = clean.endswith("-")
        if is_negative: clean = clean[:-1]
        
        if "." in clean and "," in clean:
            if clean.find(".") < clean.find(","): clean = clean.replace(".", "").replace(",", ".")
            else: clean = clean.replace(",", "")
        elif "," in clean:
            parts = clean.split(",")
            if len(parts[-1]) == 2: clean = clean.replace(",", ".")
            else: clean = clean.replace(",", "")
        try:
            val = float(clean)
            return -val if is_negative else val
        except ValueError: return 0.0

    def is_footer_text(self, text):
        footer_patterns = [
            r"Continued on next page",
            r"The Standard Bank of South Africa",
            r"Die Standard Bank van Suid-Afrika",
            r"VAT Reg\. No\.",
            r"Authorised financial services",
            r"Please verify all transactions",
            r"BizDirect",
            r"Account Number",
            r"Statement from",
            r"Page \d+ of \d+",
            r"^\d{10}$",
            r"## These fees",
            r"VAT Summary",
            r"Total charge amount",
            r"Details of Agreement",
            r"Balance at date of statement",
            r"this document constitutes a credit note",
            r"Ombudsman for Banking Services",
            r"Banking Association South Africa"
        ]
        for p in footer_patterns:
            if re.search(p, text, re.IGNORECASE): return True
        return False
