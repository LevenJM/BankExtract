# BankExtract: Standard Bank PDF to Excel Converter

A modern, robust tool for extracting and organizing transaction data from Standard Bank PDF statements (Debit and Credit Card). Built with Python, CustomTkinter, and PyMuPDF.

## Features

- **Automatic Statement Detection**: Intelligently identifies different statement types (e.g., Titanium Credit Card vs. Standard Debit accounts).
- **Modern GUI**: Clean, dark-themed user interface for easy file selection and conversion.
- **Account Grouping**: Processes multiple files at once and automatically groups transactions by Account Number into separate Excel files.
- **Password Support**: Handles encrypted PDFs by prompting for passwords and remembering them for batch processing.
- **PDF Unlocking & Renaming**: Optional feature to output unencrypted PDFs renamed by their statement date (e.g., `2026-02-07.pdf`).
- **Data Integrity**: Uses coordinate-based table analysis to prevent footer noise from leaking into transaction details.
- **Excel Formatting**: Outputs dates and currencies in native Excel formats for immediate financial analysis.
- **Plugin Architecture**: Easily extendable to support other banks or statement formats.

## Installation

### Prerequisites
- Python 3.10 or higher
- `tkinter` (usually comes with Python, but on Linux you might need `sudo apt-get install python3-tk`)

### Setup
1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/BankExtract.git
   cd BankExtract
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the application using the entry point script:

```bash
python3 run.py
```

1. **Add PDF Files**: Click the button to select one or more PDF statements.
2. **Convert to Excel**: Choose an output directory. The tool will generate separate `.xlsx` files for each unique account number found.
3. **Unlock PDFs (Optional)**: Click to save unencrypted versions of the files. Use the "Rename by Date" checkbox to automatically name them using the statement date found in the PDF header.

## Project Structure

- `run.py`: Entry point for the application.
- `app/`: Core application logic.
  - `gui.py`: CustomTkinter interface logic.
  - `extractor.py`: Dynamic engine that loads processors and manages metadata.
  - `processors/`: Plugin directory.
    - `base.py`: Base class defining the processor interface.
    - `standard_bank_debit.py`: Logic for standard bank accounts.
    - `standard_bank_credit.py`: Logic for credit card accounts.

## Extending the Tool (Plugins)

To add support for a new statement type:
1. Create a new `.py` file in `app/processors/`.
2. Inherit from `BaseProcessor`.
3. Implement `can_process`, `get_account_number`, `get_statement_date`, and `extract_transactions`.
4. The application will automatically detect and use your new processor!

## License

[MIT](LICENSE) - Feel free to use and contribute!
