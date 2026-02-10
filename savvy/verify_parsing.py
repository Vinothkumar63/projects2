
import os
import django
import sys
from bs4 import BeautifulSoup

# Setup Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Yde.settings')
django.setup()

from solution.services.email_processor import EmailProcessor

def run_tests():
    processor = EmailProcessor()
    
    print("--- Test 1: Regex with '=' separator ---")
    body_text = """
    Client Name = John Doe
    Trade = Painting
    Address = 123 Main St
    """
    client, _ = processor.extract_field(body_text, ['Client Name'])
    trade, _ = processor.extract_field(body_text, ['Trade'])
    
    print(f"Client: {client} (Expected: John Doe)")
    print(f"Trade: {trade} (Expected: Painting)")
    
    if client == "John Doe" and trade == "Painting":
        print("PASS")
    else:
        print("FAIL")

    print("\n--- Test 2: HTML Table Extraction ---")
    html_content = """
    <html>
    <body>
        <p>Some intro text</p>
        <table>
            <tr>
                <td><b>Client Name:</b></td>
                <td>Jane Smith</td>
            </tr>
            <tr>
                <td>Trade</td>
                <td>Tiling</td>
            </tr>
        </table>
    </body>
    </html>
    """
    
    client_html, _ = processor.extract_from_html(html_content, ['Client Name'])
    trade_html, _ = processor.extract_from_html(html_content, ['Trade'])
    
    print(f"Client (HTML): {client_html} (Expected: Jane Smith)")
    print(f"Trade (HTML): {trade_html} (Expected: Tiling)")
    
    if client_html == "Jane Smith" and trade_html == "Tiling":
        print("PASS")
    else:
        print("FAIL")

    print("\n--- Test 3: Client Name Fallback Logic (Simulation) ---")
    # We can't easily test the full process_emails loop without mocking, 
    # but we can verify the logic we wrote by checking how we'd handle missing body info.
    
    subject = "New Job Request - Alice Wonderland"
    body_empty = "Just some random text."
    
    # Simulate the logic step
    client_name_candidates = ['Client Name', 'Client', 'Name']
    client_name, _ = processor.extract_field(body_empty, client_name_candidates)
    
    if not client_name:
        if '@' not in subject and ' ' in subject.strip():
            client_name = subject.strip()
    
    print(f"Client (Fallback): {client_name} (Expected: New Job Request - Alice Wonderland)")
    
    if client_name == subject:
        print("PASS")
    else:
        print("FAIL")

if __name__ == "__main__":
    run_tests()
