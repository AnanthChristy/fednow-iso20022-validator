# FedNow ISO 20022 Validator & Compliance Engine

## Mission
The transition to the FedNow Service represents a modernization of the US financial infrastructure. This project aims to **lower the technological barrier for US Community Banks** to adopt real-time payments. By providing an open-source reference implementation for validation and compliance, we help smaller institutions integrate with the national payment rail while maintaining rigorous standards for **system reliability**, **financial compliance**, and **national security** as mandated by US Treasury regulations.

## Features
*   **Schema Validation**: strict parsing of ISO 20022 (pacs.008) messages using `lxml` to ensure full interoperability with the FedNow service.
*   **OFAC/AML Screening**: A "National Security Layer" that intercepts illicit financial flows by screening transaction participants (Creditor/Debtor) against a watchlist (e.g., Specially Designated Nationals).
*   **Robust Error Handling**: Prevents malformed or dangerous transactions from entering the clearing system.

## Usage

### Prerequisites
*   Python 3.8+
*   Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```

### Running the Validator
To validate a payment file, run the `main.py` script with the path to your XML file:

```bash
python3 main.py data/samples/valid_payment.xml
```

### Expected Output
Successful validation will show:
```
🚀 Starting FedNow Transaction Processing...
Step 1: ISO 20022 Schema Validation
✅ Structure Validated...
Step 2: National Security & Compliance Screening
✅ OFAC Screening Passed...
✅ Transaction Successfully Cleared for Settlement.
```

If a transaction involves a sanctioned entity (e.g., "KNOWN_HACKER_GROUP"), the system will flag it as **BLOCKED** and halt processing to comply with federal law.
