"""Send an independently authored synthetic transfer, then consume an SSE/poll event."""

from client import arguments, command, session, submit, wait_event

TRANSFER = b"""<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
<FIToFICstmrCdtTrf><GrpHdr><MsgId>external-transfer</MsgId><CreDtTm>2026-11-21T00:00:00Z</CreDtTm>
<NbOfTxs>1</NbOfTxs><SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf></GrpHdr><CdtTrfTxInf>
<PmtId><EndToEndId>external-e2e</EndToEndId></PmtId><IntrBkSttlmAmt Ccy="USD">1.23</IntrBkSttlmAmt>
<ChrgBr>SLEV</ChrgBr><Dbtr><Nm>Synthetic Sender</Nm></Dbtr>
<DbtrAgt><FinInstnId><BICFI>TESTUS33XXX</BICFI></FinInstnId></DbtrAgt>
<CdtrAgt><FinInstnId><BICFI>DEMOUS44XXX</BICFI></FinInstnId></CdtrAgt>
<Cdtr><Nm>Synthetic Recipient</Nm></Cdtr></CdtTrfTxInf></FIToFICstmrCdtTrf></Document>"""


def main():
    args = arguments()
    path = session(args, "sender_under_test")
    receipt = command(args, path, "/runs", scenario="accepted")
    submit(args, path, receipt["run"], TRANSFER)
    result = wait_event(args, path, "response")
    assert result["outcome"] == "accepted"
    print("Synthetic sender exercise: accepted; no payment sent or settled.")


if __name__ == "__main__":
    main()
