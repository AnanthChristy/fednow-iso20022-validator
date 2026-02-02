import os
from lxml import etree

class OFACSanctionScreener:
    """
    The National Security Layer.
    Implements basic AML (Anti-Money Laundering) checks to prevent illicit 
    financial flows through the FedNow system.
    
    This component simulates real-time screening against the Office of Foreign 
    Assets Control (OFAC) Specially Designated Nationals (SDN) list.
    """

    # Mock OFAC Watchlist for demonstration purposes
    # In production, this would connect to a secure, real-time government database.
    MOCK_WATCHLIST = ["NORTH KOREA", "IRAN", "KNOWN_HACKER_GROUP"]

    # Namespace map for parsing ISO 20022 XML with lxml
    NAMESPACES = {
        'ns': 'urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08'
    }

    def scan_transaction(self, xml_path):
        """
        Scans payment participants (Debtor and Creditor) against the sanctions list.
        
        Args:
            xml_path (str): Path to the XML payment file.
            
        Returns:
            bool: True if safe (passed), False if blocked.
        """
        if not os.path.exists(xml_path):
            print(f"❌ Error: File not found {xml_path}")
            return False

        try:
            tree = etree.parse(xml_path)
            
            # Extract Creditor and Debtor Names using XPath
            # XPath queries are designed to locate 'Nm' within 'Dbtr' and 'Cdtr' 
            # inside the Transaction Information block.
            debtor_names = tree.xpath('//ns:CdtTrfTxInf/ns:Dbtr/ns:Nm/text()', namespaces=self.NAMESPACES)
            creditor_names = tree.xpath('//ns:CdtTrfTxInf/ns:Cdtr/ns:Nm/text()', namespaces=self.NAMESPACES)
            
            parties_to_check = debtor_names + creditor_names
            
            for party in parties_to_check:
                if self._is_sanctioned(party):
                    print(f"🚨 SECURITY ALERT: Transaction BLOCKED.")
                    print(f"   Reason: Entity '{party}' matches entry in Global Sanctions List.")
                    return False
            
            print("✅ OFAC Screening Passed. No sanctions matches found.")
            return True

        except Exception as e:
            print(f"❌ Error during sanction screening: {e}")
            return False

    def _is_sanctioned(self, name):
        """
        Internal method to check a name against the mock watchlist.
        Performs a case-insensitive check.
        """
        name_upper = name.upper()
        for blocked_entity in self.MOCK_WATCHLIST:
            if blocked_entity in name_upper:
                return True
        return False
