"""Read an injection and independently construct the application's actual response."""

import base64
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from client import arguments, command, session, submit, wait_event


def main():
    args = arguments()
    path = session(args, "receiver_under_test")
    receipt = command(args, path, "/runs", scenario="receiver")
    event = wait_event(args, path, "transfer")
    transfer = ET.fromstring(base64.b64decode(event["xml_base64"]))
    mid = escape(transfer.find(".//{*}GrpHdr/{*}MsgId").text)
    e2e = escape(transfer.find(".//{*}EndToEndId").text)
    response = f"""<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10">
<FIToFIPmtStsRpt><GrpHdr><MsgId>external-response</MsgId><CreDtTm>2026-11-21T00:00:00Z</CreDtTm>
</GrpHdr><OrgnlGrpInfAndSts><OrgnlMsgId>{mid}</OrgnlMsgId><OrgnlMsgNmId>pacs.008.001.08</OrgnlMsgNmId>
</OrgnlGrpInfAndSts><TxInfAndSts><OrgnlEndToEndId>{e2e}</OrgnlEndToEndId>
<TxSts>{args.decision}</TxSts></TxInfAndSts></FIToFIPmtStsRpt></Document>""".encode()
    submit(args, path, receipt["run"], response)
    result = wait_event(args, path, "outcome")
    assert result["outcome"] == ("accepted" if args.decision == "ACCP" else "rejected")
    print(f"Synthetic receiver exercise: {result['outcome']}; no settlement claim.")


if __name__ == "__main__":
    main()
