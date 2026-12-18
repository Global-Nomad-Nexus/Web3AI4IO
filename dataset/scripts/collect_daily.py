"""Collect one fixed UTC day of launch and lifecycle logs using public JSON-RPC."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from web3ai4io_dataset import contracts as c

BNB_ARCHIVE = "https://portal.sqd.dev/datasets/binance-mainnet/finalized-stream"
START = date(2026, 12, 17)
DAY = timedelta(days=1)
DAILY = re.compile(r"daily-([0-9]{4}-[0-9]{2}-[0-9]{2})")
# Chain ID, public endpoint, maximum blocks per log request, contract and event filters.
CHAINS = {
    "base": (8453, "https://base-rpc.publicnode.com", 9000, {
        c.CLANKER_FACTORY: {c.CLANKER_CREATED: "TokenCreated"},
    }),
    "bnb": (56, "https://bsc-rpc.publicnode.com", 50000, {
        m["address"]: {m["token_create_topic"]: "TokenCreate", m["lifecycle_topic"]: m["lifecycle_event"]}
        for m in c.MANAGERS
    }),
    "tron": (0x2B6653DC, "https://api.trongrid.io/jsonrpc", 4000, {
        "0x" + c.CONTRACT_HEX: {
            "0x" + c.TOKEN_CREATE_TOPIC: "TokenCreate",
            "0x" + c.TOKEN_LAUNCHED_TOPIC: "TokenLaunched",
            "0x" + c.NEW_IMPLEMENTATION_TOPIC: "NewImplementation",
        },
    }),
}
FIELDS = ("chain", "utc_day", "event", "token_hex", "block_number", "block_hash",
          "transaction_hash", "log_index", "contract", "topics", "data", "block_time_utc")


def pending_days(index, now):
    last = now.astimezone(timezone.utc) - timedelta(hours=2)
    days = sorted(date.fromisoformat(m[1]) for tag in index if (m := DAILY.fullmatch(tag)))
    for offset, day in enumerate(days):
        if day != START + DAY * offset or day >= last.date():
            raise ValueError("Non-contiguous or premature daily index")
    first = START + DAY * len(days)
    return [d for d in (first, first + DAY) if d < last.date()]


def rpc(url, method, params):
    body = json.dumps(dict(jsonrpc="2.0", method=method, params=params, id=1)).encode()
    request = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json", "User-Agent": "Web3AI4IO-research/1",
    })
    for delay in (0.5, 3, 10, 30):
        time.sleep(delay)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
            if payload.get("error") or payload.get("id") != 1 or payload.get("result") is None:
                raise ValueError(str(payload.get("error", "missing RPC result"))[:160])
            return payload["result"]
        except (OSError, ValueError) as exc:
            failure = str(exc)
    raise RuntimeError(f"{url} {method} failed: {failure}")


def word(value):
    if not re.fullmatch(r"0x[0-9a-fA-F]{64}", value):
        raise ValueError("Invalid 32-byte value")
    return value.lower()


def header(call, height):
    raw = call("eth_getBlockByNumber", [height if isinstance(height, str) else hex(height), False])
    number = int(raw["number"], 16)
    if isinstance(height, int) and number != height:
        raise ValueError("Unexpected block number")
    return number, int(raw["timestamp"], 16), word(raw["hash"])


def boundary(call, target, high):
    """First block at or after target. Check the adjacent pair even for subsecond blocks."""
    if high[1] < target:
        raise ValueError("Finalized chain has not reached the UTC boundary")
    span = 4096
    while True:
        low = header(call, max(0, high[0] - span))
        if low[1] < target:
            break
        if low[0] == 0:
            raise ValueError("Boundary precedes genesis")
        span *= 2
    while high[0] - low[0] > 1:
        step = (high[0] - low[0]) * (target - low[1]) // (high[1] - low[1])
        mid = header(call, min(high[0] - 1, low[0] + max(1, step)))
        if mid[1] < target:
            low = mid
        else:
            high = mid
    return high


def event_row(chain, day, log, left, right):
    contract = log["address"].lower()
    topics = [word(t) for t in log["topics"]]
    event = CHAINS[chain][3][contract][topics[0]]
    number, index = int(log["blockNumber"], 16), int(log["logIndex"], 16)
    if log.get("removed") or not left <= number <= right or index < 0:
        raise ValueError("Removed or out-of-range log")
    data = log["data"].lower()
    if not re.fullmatch(r"0x(?:[0-9a-f]{64})*", data):
        raise ValueError("Invalid event data")
    stamp = datetime.fromtimestamp(int(log["blockTimestamp"], 16), timezone.utc)
    if stamp.date() != day:
        raise ValueError("Log timestamp falls outside the requested UTC day")
    token = ""
    if event != "NewImplementation":
        if event in ("TokenCreated", "TokenLaunched"):
            address = topics[1]
        else:
            start = 66 if chain == "bnb" and event == "TokenCreate" else 2
            address = word("0x" + data[start:start + 64])
        if int(address, 16) == 0 or int(address, 16) >= 2**160:
            raise ValueError("Invalid token address")
        token = ("41" if chain == "tron" else "0x") + address[-40:]
    return (chain, day.isoformat(), event, token, number, word(log["blockHash"]),
            word(log["transactionHash"]), index, contract, "|".join(topics), data, stamp.strftime("%Y-%m-%dT%H:%M:%SZ"))


def scan_logs(call, contract, events, left, right):
    query = {"address": contract, "topics": [list(events)],
             "fromBlock": hex(left), "toBlock": hex(right)}
    logs = call("eth_getLogs", [query])
    if not isinstance(logs, list):
        raise ValueError("Invalid log response")
    if len(logs) < 1000:
        yield from logs
        return
    if left == right:
        raise ValueError(f"Possibly truncated log response at {left}")
    mid = (left + right) // 2
    yield from scan_logs(call, contract, events, left, mid)
    yield from scan_logs(call, contract, events, mid + 1, right)


def archive_page(body):
    request = urllib.request.Request(BNB_ARCHIVE, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "User-Agent": "Web3AI4IO-research/1",
    })
    for delay in (0, 3, 10, 30):
        time.sleep(delay)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return [json.loads(line) for line in response if line.strip()]
        except (OSError, ValueError) as exc:
            failure = str(exc)
    raise RuntimeError(f"BNB archive query failed: {failure}")


def archive_logs(contracts, first, end, size):
    # Include the exclusive end header for an independent RPC hash check.
    cursor = first[0]
    while cursor <= end[0]:
        stop = min(cursor + size - 1, end[0])
        page = archive_page({
            "type": "evm", "fromBlock": cursor, "toBlock": stop,
            "fields": {"block": {"number": True, "hash": True, "timestamp": True},
                       "log": {k: True for k in ("logIndex", "transactionHash", "address", "topics", "data")}},
            "logs": [{"address": [address], "topic0": list(events)} for address, events in contracts.items()],
        })
        if not page or page[0]["header"]["number"] != cursor:
            raise ValueError("Missing first BNB archive block")
        for item in page:
            block = item["header"]
            n = block["number"]
            if not cursor <= n <= stop:
                raise ValueError("Unordered BNB archive blocks")
            cursor = n + 1
            for boundary_block in (first, end):
                if n == boundary_block[0] and (n, block["timestamp"], word(block["hash"])) != boundary_block:
                    raise ValueError("BNB archive and RPC disagree on the UTC boundary")
            if n < end[0]:
                for log in item.get("logs", []):
                    yield dict(log, blockNumber=hex(n), blockHash=block["hash"],
                               blockTimestamp=hex(block["timestamp"]), logIndex=hex(log["logIndex"]))


def logs_for_day(chain, call, contracts, first, end_block, size):
    if chain == "bnb":
        yield from archive_logs(contracts, first, end_block, size)
        return
    for left in range(first[0], end_block[0], size):
        right = min(left + size, end_block[0]) - 1
        for contract, events in contracts.items():
            for log in scan_logs(call, contract, events, left, right):
                if log["address"].lower() != contract or not left <= int(log["blockNumber"], 16) <= right:
                    raise ValueError(f"Unexpected {chain} contract or block")
                yield log


def collect_chain(chain, day, folder):
    chain_id, url, size, contracts = CHAINS[chain]

    def call(method, params):
        return rpc(url, method, params)

    if int(call("eth_chainId", []), 16) != chain_id:
        raise ValueError(f"Wrong network for {chain}")
    start = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())
    end_block = boundary(call, start + 86400, header(call, "finalized"))
    first = boundary(call, start, end_block)
    if first[0] >= end_block[0]:
        raise ValueError(f"Empty block range for {chain}")
    rows = {}
    for log in logs_for_day(chain, call, contracts, first, end_block, size):
        if "blockTimestamp" not in log:
            _, timestamp, digest = header(call, int(log["blockNumber"], 16))
            if digest != word(log["blockHash"]):
                raise ValueError("Log does not match its block")
            log = dict(log, blockTimestamp=hex(timestamp))
        row = event_row(chain, day, log, first[0], end_block[0] - 1)
        key = row[4], row[7], row[6]
        if key in rows:
            raise ValueError(f"Duplicate {chain} event")
        rows[key] = row
    if header(call, first[0]) != first or header(call, end_block[0]) != end_block:
        raise ValueError(f"Chain changed while scanning {chain}")
    output = folder / f"{chain}.csv"
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(rows[k] for k in sorted(rows))
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(f"Daily {day} {chain}: blocks [{first[0]}, {end_block[0]}), {len(rows)} logs, SHA-256 {digest}",
          flush=True)
    return [day, chain, chain_id, url, BNB_ARCHIVE if chain == "bnb" else url, first[0], first[2], end_block[0], end_block[2],
            size, json.dumps(contracts, sort_keys=True), len(rows), digest]


def coverage_edges(data, day, edge):
    records = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    if (len(records) != len(CHAINS) or {row["chain"] for row in records} != set(CHAINS)
            or any(row["utc_day"] != day.isoformat() for row in records)):
        raise ValueError("Daily coverage does not match the requested chains and date")
    return {row["chain"]: (int(row[edge + "_block"]), word(row[edge + "_hash"])) for row in records}


def collect(day, folder):
    folder.mkdir()
    with ThreadPoolExecutor(max_workers=len(CHAINS)) as pool:
        futures = [pool.submit(collect_chain, chain, day, folder) for chain in CHAINS]
        records = [future.result() for future in futures]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    with (folder / "coverage.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["utc_day", "chain", "chain_id", "rpc", "log_source", "first_block", "first_hash",
                         "exclusive_end_block", "exclusive_end_hash", "chunk_size", "filters",
                         "rows", "sha256", "github_commit"])
        for record in records:
            writer.writerow([*record, revision])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", type=date.fromisoformat)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(args.day, args.output)
