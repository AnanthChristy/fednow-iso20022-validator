# Independent fixture evidence

These synthetic XML fixtures were authored directly from the selected official
XSD sequences on 2026-11-18, not exported by the builder. Original fixture code is
MIT licensed; no real party/account data or external XML samples were copied.
The implementation agent checked the sequences below against the downloaded XSDs.
They are structural examples, not certified payments or independent expert approval.

| Source type (exact packaged XSD) | Assertion / test |
| --- | --- |
| pacs.008 FIToFICustomerCreditTransferV08 / GroupHeader93 | GrpHdr before transaction; required count and settlement information; independent golden fixture |
| pacs.008 CreditTransferTransaction39 / PaymentIdentification7 | Amount, charge bearer, debtor/agents/creditor order and end-to-end identifier; full-tree builder comparison |
| pacs.008 ActiveCurrencyAndAmount / SettlementMethod1Code | Decimal scale, currency lexical pattern, required charge bearer and settlement enumeration; negative mutations |
| pacs.002 OriginalGroupHeader17 | Original message ID and name under OrgnlGrpInfAndSts; independent golden fixture |
| pacs.002 PaymentTransaction110 / StatusReasonInformation12 | OrgnlEndToEndId and TxSts at transaction level; Rsn/Prtry explicit synthetic reason |
| pacs.002 ExternalPaymentTransactionStatus1Code | XSD length constraint only: ZZZZ passes structure; no semantic status membership claimed |

Tests compare complete normalized trees and explicit status placement, catching
XSD-valid mutations such as swapping debtor/creditor, changing the amount, changing
an original ID or reporting group status instead of transaction status. Negative
fixtures are derived by documented byte mutations in test_phase2.py. A future
simulator must separately source semantic status mappings; this release defines none.
