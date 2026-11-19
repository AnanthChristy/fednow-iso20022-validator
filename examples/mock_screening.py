"""Synthetic substring-matching example, not OFAC/AML screening or legal advice.

Run after installation: python examples/mock_screening.py data/samples/valid_payment.xml
"""

import argparse
from pathlib import Path

from lxml import etree

NAMESPACE = {"d": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"}
MOCK_WATCHLIST = ("DEMO_BLOCKED_ENTITY", "KNOWN_HACKER_GROUP")


def screen_demo(path: str) -> str:
    """Return clear, potential_match, incomplete, or unavailable for demo participants."""
    try:
        parser = etree.XMLParser(
            resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False
        )
        source = Path(path)
        if not source.is_file():
            return "unavailable"
        with source.open("rb") as stream:
            tree = etree.parse(stream, parser)
        if tree.docinfo.doctype:
            return "incomplete"
        transactions = tree.xpath(
            "/d:Document/d:CstmrCdtTrfInitn/d:CdtTrfTxInf", namespaces=NAMESPACE
        )
        if not transactions:
            return "incomplete"
        names = []
        for transaction in transactions:
            for role in ("Dbtr", "Cdtr"):
                parties = transaction.xpath(f"d:{role}", namespaces=NAMESPACE)
                if len(parties) != 1:
                    return "incomplete"
                found = parties[0].xpath("d:Nm", namespaces=NAMESPACE)
                if len(found) != 1 or len(found[0]) or not (found[0].text or "").strip():
                    return "incomplete"
                names.append(found[0].text)
        if any(marker in name.upper() for name in names for marker in MOCK_WATCHLIST):
            return "potential_match"
        return "clear"
    except (OSError, etree.LxmlError, ValueError):
        return "unavailable"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml_path")
    result = screen_demo(parser.parse_args().xml_path)
    print(f"Mock screening only: {result}. No compliance decision or audit record created.")
    raise SystemExit(0 if result == "clear" else 1)
