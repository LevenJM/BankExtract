import fitz
import pandas as pd
import re
import os
from datetime import datetime
import importlib
import pkgutil

# Error used by GUI to trigger password prompt
class PasswordRequiredError(Exception):
    pass

# Expose parse_amount for GUI
def parse_amount(amount_str):
    from .processors.base import BaseProcessor
    return BaseProcessor().parse_amount(amount_str)

def get_all_processors():
    """Dynamically load all processors in the processors package."""
    from .processors.base import BaseProcessor
    processors = []
    
    # Iterate through all modules in the processors package
    # We use relative import path for pkgutil
    from . import processors as processors_pkg
    for _, name, ispkg in pkgutil.iter_modules(processors_pkg.__path__):
        if name == "base":
            continue
        
        # Import module using relative path
        module = importlib.import_module(f".processors.{name}", package="app")
        for attribute_name in dir(module):
            attribute = getattr(module, attribute_name)
            if (isinstance(attribute, type) and 
                issubclass(attribute, BaseProcessor) and 
                attribute is not BaseProcessor):
                processors.append(attribute())
    return processors

def get_processor_for_doc(doc):
    for processor in get_all_processors():
        if processor.can_process(doc):
            return processor
    return None

def get_statement_metadata(pdf_path, passwords=None):
    if passwords is None: passwords = []
    doc = fitz.open(pdf_path)
    if doc.is_encrypted:
        success = False
        for pw in passwords:
            if doc.authenticate(pw):
                success = True
                break
        if not success:
            doc.close()
            raise PasswordRequiredError(f"Password required for {os.path.basename(pdf_path)}")
    
    processor = get_processor_for_doc(doc)
    if not processor:
        doc.close()
        raise ValueError(f"No processor found for {os.path.basename(pdf_path)}")
        
    account_number = processor.get_account_number(doc)
    statement_date = processor.get_statement_date(doc)
    
    return account_number, statement_date, doc, processor

def unlock_pdf(pdf_path, output_path, passwords=None):
    acc, date, doc, processor = get_statement_metadata(pdf_path, passwords)
    doc.save(output_path, encryption=fitz.PDF_ENCRYPT_NONE)
    doc.close()
    return acc, date

def extract_bank_statement(pdf_path, passwords=None):
    account_number, statement_date, doc, processor = get_statement_metadata(pdf_path, passwords)
    df = processor.extract_transactions(doc, pdf_path, statement_date)
    doc.close()
    return df, account_number, statement_date

def validate_statement(df):
    if df.empty: return False, "Empty DataFrame"
    if 'Balance' in df.columns and not df['Balance'].isna().all():
        try:
            from .processors.base import BaseProcessor
            bp = BaseProcessor()
            def safe_parse(x): return bp.parse_amount(str(x)) if pd.notna(x) else 0.0
            
            balances = df['Balance'].apply(safe_parse).tolist()
            debits = df['Debits'].apply(safe_parse).tolist() if 'Debits' in df.columns else [0.0]*len(df)
            credits = df['Credits'].apply(safe_parse).tolist() if 'Credits' in df.columns else [0.0]*len(df)
            
            for i in range(1, len(balances)):
                if balances[i] == 0 and df.iloc[i]['Balance'] == "": continue
                expected = balances[i-1] + debits[i] + credits[i]
                if abs(expected - balances[i]) > 0.1:
                    return False, f"Balance mismatch at row {i}"
        except: pass
    return True, "OK"
