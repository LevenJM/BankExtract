import os
import pandas as pd
from extractor import extract_bank_statement, validate_statement, parse_amount

def main():
    output_file = "statement_analysis_formatted.xlsx"
    
    # Files to process: root PDFs and newest from pdfs/
    root_pdfs = [f for f in os.listdir(".") if f.endswith(".pdf") and "merged" not in f]
    pdf_files = [os.path.join("pdfs", f) for f in os.listdir("pdfs") if f.endswith(".pdf")]
    newest_5 = sorted(pdf_files, reverse=True)[:5]
    
    all_to_process = sorted(list(set(root_pdfs + newest_5)))
    
    print(f"Processing files: {all_to_process}")
    
    all_dfs = []
    summary = []
    
    for pdf_path in all_to_process:
        filename = os.path.basename(pdf_path)
        print(f"Processing {filename}...", end=" ", flush=True)
        
        try:
            df = extract_bank_statement(pdf_path)
            if df.empty:
                print("FAILED (No data found)")
                summary.append({"File": filename, "Status": "Failed", "Error": "No data found"})
                continue
            
            is_valid, msg = validate_statement(df)
            if is_valid:
                print("OK")
                summary.append({"File": filename, "Status": "Valid", "Error": ""})
            else:
                print("VALIDATION WARNING")
                summary.append({"File": filename, "Status": "Invalid", "Error": msg})
            
            # Filter out balance rows
            df_filtered = df[~df['Details'].str.contains("BALANCE BROUGHT FORWARD|OPENING BALANCE", case=False, na=False)].copy()
            
            df_filtered['Date'] = pd.to_datetime(df_filtered['Date'], errors='coerce')
            currency_cols = ['Service Fee', 'Debits', 'Credits', 'Balance']
            for col in currency_cols:
                if col in df_filtered.columns:
                    df_filtered[col] = df_filtered[col].apply(parse_amount)
            
            all_dfs.append(df_filtered)
            
        except Exception as e:
            print(f"ERROR: {e}")
            summary.append({"File": filename, "Status": "Error", "Error": str(e)})

    if all_dfs:
        combined_df = pd.concat(all_dfs, ignore_index=True)
        cols_to_check = [c for c in combined_df.columns if c not in ['Source', 'Date']]
        combined_df = combined_df.dropna(how='all', subset=cols_to_check)
        
        with pd.ExcelWriter(output_file, engine='xlsxwriter', datetime_format='yyyy-mm-dd') as writer:
            combined_df.to_excel(writer, sheet_name='Transactions', index=False)
            workbook  = writer.book
            worksheet = writer.sheets['Transactions']
            currency_format = workbook.add_format({'num_format': 7})
            worksheet.set_column('B:D', 15, currency_format)
            worksheet.set_column('F:F', 18, currency_format)
            worksheet.set_column('A:A', 60)
            worksheet.set_column('E:E', 12)
            worksheet.set_column('G:G', 25)
            
            summary_df = pd.DataFrame(summary)
            summary_df.to_excel(writer, sheet_name='Processing Summary', index=False)
            
        print(f"\nSuccessfully combined {len(all_dfs)} files into {output_file}")
    else:
        print("\nNo data extracted.")

if __name__ == "__main__":
    main()
