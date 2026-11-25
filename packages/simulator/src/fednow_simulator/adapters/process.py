"""Bounded two-slot pool of disposable children. Sessions never enter child state."""

import asyncio
import base64
import json
import math
import multiprocessing
import pickle
import sys
import threading
import time
from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256

from ..domain.model import WorkerResult


def _child(workload, output, size, memory_bytes):
    try:
        if memory_bytes is not None:
            import resource

            resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        # Trusted internally serialized Work, not a network pickle endpoint.
        serialized = bytes(workload)
        work = pickle.loads(serialized)
        result = _evaluate(work)
        record = asdict(result)
        record["xml"] = base64.b64encode(result.xml).decode()
        payload = json.dumps(
            {"job_digest": sha256(serialized).hexdigest(), "result": record}
        ).encode()
        if len(payload) <= len(output):
            output[: len(payload)] = payload
            size.value = len(payload)
    except BaseException:
        pass  # No raw XML, exception or native parser log crosses this boundary.


def _evaluate(work):
    # XML/schema/builder imports and execution are confined to the child.
    from fednow_iso20022._xml_support import xml_parser
    from fednow_iso20022.api import validate
    from fednow_iso20022.builders.generic import GenericMessageBuilder
    from fednow_iso20022.domain.messages import CreditTransfer, TransactionStatus
    from fednow_iso20022.domain.models import Limits, Outcome, ValidationContext
    from fednow_iso20022.validation.schema import BundledSchemaValidator
    from lxml import etree

    builder = GenericMessageBuilder(BundledSchemaValidator())
    if work.kind == "generate":
        xml = builder.build(
            CreditTransfer(
                work.message_id,
                work.created_at,
                work.message_id,
                Decimal("1.00"),
                "USD",
                "Synthetic Debtor",
                "TESTUS33XXX",
                "Synthetic Creditor",
                "DEMOUS44XXX",
                "CLRG",
                "SLEV",
            ),
            work.profiles[0],
        )
        return WorkerResult("valid", work.message_id, work.message_id, xml=xml)
    profile = work.profiles[0 if work.kind == "sender" else 1]
    result = validate(work.content, profile, ValidationContext(profile.digest, Limits().digest))
    if result.outcome != Outcome.VALID:
        return WorkerResult(
            "invalid_xml" if result.outcome == Outcome.INVALID else "validation_error"
        )
    root = etree.fromstring(work.content, xml_parser())
    ns = {"m": root.nsmap[None]}
    body = root.find("m:FIToFICstmrCdtTrf" if work.kind == "sender" else "m:FIToFIPmtStsRpt", ns)

    def text(path):
        nodes = body.findall(path, ns)
        if len(nodes) != 1 or not nodes[0].text or len(nodes[0].text) > 35:
            raise ValueError("unsupported shape")
        return nodes[0].text

    try:
        mid = text("m:GrpHdr/m:MsgId")
        if work.kind == "sender":
            if len(body.findall("m:CdtTrfTxInf", ns)) != 1 or text("m:GrpHdr/m:NbOfTxs") != "1":
                return WorkerResult("unsupported_message")
            e2e = text("m:CdtTrfTxInf/m:PmtId/m:EndToEndId")
            xml = builder.build(
                TransactionStatus(
                    work.message_id,
                    work.created_at,
                    mid,
                    "pacs.008.001.08",
                    e2e,
                    work.decision,
                    "SYNTHETIC_EXERCISE",
                ),
                work.profiles[1],
            )
            return WorkerResult("valid", mid, e2e, xml=xml)
        if (
            len(body.findall("m:TxInfAndSts", ns)) != 1
            or len(body.findall("m:OrgnlGrpInfAndSts", ns)) != 1
            or body.find("m:OrgnlGrpInfAndSts/m:GrpSts", ns) is not None
            or body.find("m:TxInfAndSts/m:OrgnlGrpInf", ns) is not None
        ):
            return WorkerResult("unsupported_message")
        status = text("m:TxInfAndSts/m:TxSts")
        if status not in ("ACCP", "RJCT"):
            return WorkerResult("unsupported_status")
        return WorkerResult(
            "valid",
            mid,
            text("m:TxInfAndSts/m:OrgnlEndToEndId"),
            text("m:OrgnlGrpInfAndSts/m:OrgnlMsgId"),
            text("m:OrgnlGrpInfAndSts/m:OrgnlMsgNmId"),
            status,
        )
    except ValueError:
        return WorkerResult("unsupported_message")


class ProcessPool:
    def __init__(self, *, wall_seconds=5.0, development_no_memory_cap=False):
        if not math.isfinite(wall_seconds) or not 0 < wall_seconds <= 5:
            raise ValueError("Worker wall budget must be within five seconds")
        if sys.platform != "linux" and not development_no_memory_cap:
            raise ValueError("Linux required for memory cap; development opt-out must be explicit")
        self.memory_bytes = None if development_no_memory_cap else 512 * 1024 * 1024
        self.wall_seconds = wall_seconds
        self.slots = asyncio.Semaphore(2)

    def cancellation(self):
        return threading.Event()

    async def execute(self, work, cancel):
        async with self.slots:
            if cancel.is_set():
                return WorkerResult("cancelled")
            task = asyncio.create_task(asyncio.to_thread(self._run, work, cancel))
            try:
                return await asyncio.shield(task)
            except asyncio.CancelledError:
                cancel.set()
                await task  # A cancelled await must not release a still-running child slot.
                raise

    def _run(self, work, cancel):
        child = None
        started = False
        try:
            payload = pickle.dumps(work, protocol=5)
            if len(payload) > 2 * 1024 * 1024:
                return WorkerResult("worker_limit")
            mp = multiprocessing.get_context("spawn")
            shared = mp.RawArray("B", len(payload))
            shared[:] = payload
            output, size = mp.RawArray("B", 65536), mp.RawValue("i", 0)
            child = mp.Process(target=_child, args=(shared, output, size, self.memory_bytes))
            deadline = time.monotonic() + self.wall_seconds
            child.start()
            started = True
            while child.is_alive():
                if cancel.is_set():
                    return WorkerResult("cancelled")
                if time.monotonic() >= deadline:
                    return WorkerResult("worker_timeout")
                child.join(timeout=min(0.02, max(0, deadline - time.monotonic())))
            if child.exitcode != 0 or not 0 < size.value <= len(output):
                return WorkerResult("worker_failed")
            envelope = json.loads(bytes(output[: size.value]))
            if envelope["job_digest"] != sha256(payload).hexdigest():
                return WorkerResult("worker_failed")
            data = envelope["result"]
            data["xml"] = base64.b64decode(data["xml"], validate=True)
            result = WorkerResult(**data)
            if result.code not in (
                "valid",
                "invalid_xml",
                "validation_error",
                "unsupported_message",
                "unsupported_status",
            ):
                return WorkerResult("worker_failed")
            if len(result.xml) > 16384 or any(
                not isinstance(v, str) or len(v) > 35
                for v in (
                    result.message_id,
                    result.end_to_end,
                    result.original_message,
                    result.original_name,
                    result.status,
                )
            ):
                return WorkerResult("worker_failed")
            if (
                result.code == "valid"
                and work.kind == "receiver"
                and result.status not in ("ACCP", "RJCT")
            ):
                return WorkerResult("worker_failed")
            return result
        except (OSError, MemoryError, RuntimeError, ValueError, TypeError, KeyError):
            return WorkerResult("worker_failed")
        finally:
            if child is not None and started:
                if child.is_alive():
                    child.terminate()
                    child.join(timeout=0.2)
                if child.is_alive():
                    child.kill()
                    child.join(timeout=0.2)
                if not child.is_alive():
                    child.join()
                    child.close()
