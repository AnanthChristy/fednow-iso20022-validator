import sys
import argparse
import os

# Ensure src is in the python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from validator import FedNowValidator
from compliance import OFACSanctionScreener

def main():
    parser = argparse.ArgumentParser(description="FedNow ISO 20022 Validator & Compliance Engine")
    parser.add_argument("xml_path", help="Path to the ISO 20022 XML payment file")
    args = parser.parse_args()

    xml_path = args.xml_path
    
    # Define paths
    base_dir = os.path.dirname(os.path.abspath(__file__))
    schema_path = os.path.join(base_dir, 'data', 'schemas', 'simple_pacs008.xsd')

    print(f"\n🚀 Starting FedNow Transaction Processing for: {os.path.basename(xml_path)}\n")
    print("-" * 50)

    # Step 1: Schema Validation
    print("Step 1: ISO 20022 Schema Validation")
    validator = FedNowValidator(schema_path)
    if not validator.validate_structure(xml_path):
        print("\n❌ Transaction Failed: Malformed XML Structure.")
        print("   Processing halted to protect system integrity.")
        sys.exit(1)
    
    print("-" * 50)

    # Step 2: OFAC Compliance Screening
    print("Step 2: National Security & Compliance Screening")
    screener = OFACSanctionScreener()
    if not screener.scan_transaction(xml_path):
        print("\n🚫 Transaction Failed: Security Violation.")
        print("   This event has been logged for audit.")
        sys.exit(1)

    print("-" * 50)
    print("\n✅ Transaction Successfully Cleared for Settlement.")
    print("   Sent to FedNow Core for instant finality.\n")

if __name__ == "__main__":
    main()
