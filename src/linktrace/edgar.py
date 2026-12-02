"""Fetch EDGAR data and select one reported annual value per fiscal cell."""

import gzip
import hashlib
import html
import json
import os
import re
from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .finance import decimal_string

REVENUE_CONCEPTS = [
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "RevenuesNetOfInterestExpense",
    "SalesRevenueNet",
]
OCF_CONCEPTS = [
    "NetCashProvidedByUsedInOperatingActivities",
    "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
]
CONCEPTS = {"revenue": REVENUE_CONCEPTS, "operating_cash_flow": OCF_CONCEPTS}
DEFAULT_UA = "LinkTrace-Hackathon research@example.com"
WIKI_URL = (
    "https://en.wikipedia.org/w/api.php?action=parse&page=List_of_S%26P_500_companies"
    "&prop=wikitext&format=json&formatversion=2"
)
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/"
MIN_CONSTITUENTS = 450
COMMON_WORDS = set(
    "target gap block pool key crown brown delta dollar general match fox news booking on it all has so "
    "do go up am an be by in is of or to we us me my no a t c f d x s".split()
)
CORPORATE_SUFFIXES = set(
    "inc corp corporation company co ltd plc holdings group incorporated llc lp n.v s.a".split()
)
SYMBOL_TEMPLATE = re.compile(r"\{\{\s*(Nyse|Nasdaq|Bats|Cboe)Symbol\s*\|\s*([\w.-]+)\s*\}\}", re.I)
CONSTITUENTS_TABLE = re.compile(
    r"^\{\|[^\n]*\bid\s*=\s*[\"']?constituents(?=[\s\"']|$)[^\n]*\n(.*?)^\|\}",
    re.MULTILINE | re.DOTALL,
)
_last_company_request = None


class CompanyFactsNotFound(ValueError):
    """EDGAR has no company-facts document for a requested CIK."""


def user_agent():
    return os.environ.get("LINKTRACE_EDGAR_UA") or DEFAULT_UA


def retrieved_date():
    return datetime.now(timezone.utc).date().isoformat()


def _download(url, **headers):
    request = Request(url, headers={"User-Agent": user_agent(), **headers})
    with urlopen(request, timeout=30) as response:
        return response.read()


def _json_payload(raw):
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    return json.loads(raw, parse_float=Decimal)


def _read_cache(path):
    try:
        return path.read_bytes()
    except FileNotFoundError as error:
        raise ValueError(f"Offline cache missing: {path}") from error


def _write_cache(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def _cached_document(path, url, offline):
    raw = _read_cache(path) if offline else _download(url)
    payload = _json_payload(raw)
    if not offline:
        _write_cache(path, raw)
    return payload, hashlib.sha256(raw).hexdigest()


def normalize_ticker(ticker):
    return ticker.strip().upper().replace(".", "-")


def fetch_sec_tickers(cache_dir, *, offline=False):
    path = Path(cache_dir) / "sec_tickers_exchange.json"
    payload, digest = _cached_document(path, SEC_TICKERS_URL, offline)
    tickers = {}
    for row in payload["data"]:
        item = dict(zip(payload["fields"], row))
        symbol = normalize_ticker(item["ticker"])
        tickers[symbol] = {
            "symbol": symbol, "symbol_wiki": item["ticker"], "cik": int(item["cik"]),
            "title_sec": item["name"], "exchange": (item["exchange"] or "UNKNOWN").upper(),
        }
    return tickers, digest


def _clean_wikitext(text):
    text = re.sub(r'^\s*[\w-]+\s*=.*?\|', "", text, count=1)
    text = re.sub(r"<ref\b[^>]*?/\s*>|<ref\b[^>]*>.*?</ref\s*>", "", text, flags=re.I | re.S)
    text = re.sub(r"<!--.*?-->|<[^>]+>", "", text, flags=re.S)
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[\[([^\[\]]+)\]\]", lambda match: match[1].split("|")[-1], text)
    return " ".join(html.unescape(re.sub(r"'{2,}", "", text)).split())


def _parse_constituents(wikitext):
    table = CONSTITUENTS_TABLE.search(wikitext)
    if not table:
        raise ValueError("Wikipedia wikitext is missing the constituents table")
    constituents = []
    for row in re.split(r"(?m)^\|-.*$", table[1]):
        cells = re.split(r"\n[ \t]*\|\|?|\|\|", re.sub(r"^\|\|?", "", row.strip()))
        symbol = SYMBOL_TEMPLATE.search(cells[0])
        if not symbol:
            continue
        exchange, ticker = symbol.groups()
        cik = re.search(r"\d+", _clean_wikitext(cells[6])) if len(cells) >= 7 else None
        if not cik:
            raise ValueError(f"Wikipedia constituent {ticker} is missing a valid CIK")
        constituents.append({
            "symbol": normalize_ticker(ticker), "symbol_wiki": ticker,
            "security": _clean_wikitext(cells[1]), "gics_sector": _clean_wikitext(cells[2]),
            "gics_sub_industry": _clean_wikitext(cells[3]), "exchange": exchange.upper(),
            "cik": int(cik[0]),
        })
    return constituents


def fetch_constituents(cache_dir, *, offline=False):
    path = Path(cache_dir) / "constituents_wiki_api.json"
    wiki, wiki_digest = _cached_document(path, WIKI_URL, offline)
    constituents = _parse_constituents(wiki["parse"]["wikitext"])
    if len(constituents) < MIN_CONSTITUENTS:
        raise ValueError(f"Parsed {len(constituents)} Wikipedia constituents, expected at least {MIN_CONSTITUENTS}")
    tickers, sec_digest = fetch_sec_tickers(cache_dir, offline=offline)
    cik_mismatches, exchange_mismatches = [], []
    for constituent in constituents:
        symbol = constituent["symbol"]
        sec = tickers.get(symbol)
        constituent["title_sec"] = sec["title_sec"] if sec else ""
        if not sec:
            continue
        for field, mismatches in [("cik", cik_mismatches), ("exchange", exchange_mismatches)]:
            if constituent[field] != sec[field]:
                mismatches.append({"symbol": symbol, "wiki": constituent[field], "sec": sec[field]})
        constituent["cik"] = sec["cik"]
    return {
        "constituents": constituents,
        "provenance": {
            "wiki_url": WIKI_URL, "sec_url": SEC_TICKERS_URL, "retrieved": retrieved_date(),
            "wiki_sha256": wiki_digest, "sec_sha256": sec_digest,
            "cik_mismatches": cik_mismatches, "exchange_mismatches": exchange_mismatches,
        },
    }


def _download_company_facts(url):
    global _last_company_request
    for backoff in (1, 2, 4, None):
        if _last_company_request is not None:
            remaining = 0.21 - (monotonic() - _last_company_request)
            if remaining > 0:
                sleep(remaining)
        _last_company_request = monotonic()
        try:
            return _download(url, **{"Accept-Encoding": "gzip"})
        except HTTPError as error:
            error.close()
            if error.code == 404:
                raise CompanyFactsNotFound("no company-facts for CIK") from error
            if backoff is None or not (error.code == 429 or 500 <= error.code < 600):
                raise
            sleep(backoff)


def fetch_company_facts(cik, cache_dir, *, offline=False):
    filename = f"CIK{int(cik):010d}.json"
    path = Path(cache_dir) / "companyfacts" / filename
    raw = _read_cache(path) if offline else _download_company_facts(COMPANY_FACTS_URL + filename)
    payload = _json_payload(raw)
    if not offline:
        _write_cache(path, raw)
    return payload, hashlib.sha256(raw).hexdigest(), offline


def _annual_periods(concept):
    periods = {}
    for entry in concept.get("units", {}).get("USD", []):
        if entry.get("form") not in {"10-K", "10-K/A"} or entry.get("fp") != "FY":
            continue
        if not entry.get("start") or not entry.get("end"):
            continue
        try:
            start, end = date.fromisoformat(entry["start"]), date.fromisoformat(entry["end"])
        except ValueError:
            continue
        if 300 <= (end - start).days + 1 <= 400:
            periods.setdefault(end, []).append(entry)
    return periods


def _fiscal_labels(periods_by_concept):
    minimum_fy = {}
    for periods in periods_by_concept.values():
        for end, entries in periods.items():
            label = minimum_fy.get(end)
            for entry in entries:
                try:
                    fy = int(entry.get("fy"))
                except (TypeError, ValueError, OverflowError):
                    continue
                if label is None or fy < label:
                    label = fy
            minimum_fy[end] = label

    votes = [label == end.year for end, label in minimum_fy.items()
             if end.month in (1, 2) and label in (end.year - 1, end.year)]
    use_end_year = 2 * sum(votes) > len(votes)

    labels, duplicate_labels = {}, set()
    next_end = next_label = None
    for end in sorted(minimum_fy, reverse=True):
        if next_end is not None and (next_end - end).days <= 430:
            label = next_label - 1
        else:
            label = minimum_fy[end]
            if label not in (end.year - 1, end.year):
                label = end.year - (end.month in (1, 2) and not use_end_year)
            if next_label is not None and label >= next_label:
                if next_label - 1 < end.year - 1:
                    duplicate_labels.add(label)
                    continue
                label = next_label - 1
        labels[end] = label
        next_end, next_label = end, label
    return labels, duplicate_labels


def _selected_year(end, entries, concept, label):
    winner = max(entries, key=lambda entry: (entry["filed"], entry["accn"]))
    original = None
    if winner["form"] == "10-K/A":
        original = min(
            (entry for entry in entries if entry["form"] == "10-K" and entry["accn"] != winner["accn"]),
            key=lambda entry: (entry["filed"], entry["accn"]), default=None,
        )
    raw = str(winner["val"])
    value = Decimal(raw)
    with localcontext() as context:
        context.prec = max(context.prec, len(value.as_tuple().digits))
        millions = decimal_string(value.scaleb(-6))
    return {
        "fiscal_period": label, "value_decimal": millions,
        "value_raw_usd": raw, "period_start": date.fromisoformat(winner["start"]).isoformat(),
        "period_end": end.isoformat(), "accession": winner["accn"], "form": winner["form"],
        "filed": winner["filed"], "concept": concept, "amended_from": original["accn"] if original else None,
        "amended_from_filed": original["filed"] if original else None,
    }


def select_annual_facts(payload, *, years=5):
    if years < 1:
        raise ValueError("Years must be positive")
    gaap = payload.get("facts", {}).get("us-gaap", {})
    metrics, reasons, years_found = {}, [], {}
    for metric, concepts in CONCEPTS.items():
        periods_by_concept = {concept: _annual_periods(gaap.get(concept, {})) for concept in concepts}
        labels, duplicate_labels = _fiscal_labels(periods_by_concept)
        latest = max(labels.values(), default=None)
        if latest is None:
            years_found[metric] = 0
            if gaap:
                reasons.append(f"{metric} concept not found")
            continue

        window = range(latest - years + 1, latest + 1)
        latest_ends = {concept: max(periods, default=None)
                       for concept, periods in periods_by_concept.items()}
        facts_by_concept = {
            candidate: {
                labels[end]: _selected_year(end, entries, candidate, labels[end])
                for end, entries in periods.items() if labels.get(end) in window
            }
            for candidate, periods in periods_by_concept.items()
        }
        # max keeps the first candidate in preference order when both keys tie.
        concept = max(
            (candidate for candidate in concepts if facts_by_concept[candidate]),
            key=lambda candidate: (len(facts_by_concept[candidate]), latest_ends[candidate]),
        )
        primary = facts_by_concept[concept]
        selected = primary.copy()
        filled_labels = {}
        for candidate, secondary in facts_by_concept.items():
            missing = [label for label in window if label in secondary and label not in selected]
            if not missing or any(
                Decimal(primary[label]["value_raw_usd"]) != Decimal(secondary[label]["value_raw_usd"])
                for label in primary.keys() & secondary.keys()
            ):
                continue
            for label in missing:
                selected[label] = secondary[label]
                filled_labels[label] = candidate

        reasons.extend(f"duplicate fiscal label {label}" for label in window if label in duplicate_labels)
        metrics[metric] = {
            "concept": concept,
            "years": dict(sorted(selected.items())),
            "filled_labels": filled_labels,
            "concepts_considered": [
                {"concept": candidate, "latest_period_end": end.isoformat() if end is not None else None,
                 "periods": len(periods_by_concept[candidate]),
                 "in_window_count": len(facts_by_concept[candidate]), "selected": candidate == concept}
                for candidate, end in latest_ends.items()
            ],
        }
        years_found[metric] = len(selected)
        if len(selected) < years:
            reasons.append(f"{metric} years {len(selected)}/{years}")
    if not metrics:
        status = "missing"
        reasons.append("no annual USD facts")
    else:
        status = "full" if all(count == years for count in years_found.values()) else "partial"
    return {"metrics": metrics, "coverage": {
        "status": status, "reasons": list(dict.fromkeys(reasons)), "years_found": years_found,
    }}


def constituent_company_id(constituent):
    return f'{constituent["exchange"]}:{constituent["symbol"]}'


def sec_title(text):
    title = " ".join(text.split()).title()
    title = re.sub(r"\s*,\s*", ", ", title).strip()
    return re.sub(r"(?<=\w)(['’])([A-Z])", lambda match: match[1] + match[2].lower(), title)


def build_aliases(constituent):
    name = constituent["security"].strip()
    if name.endswith(" (The)"):
        name = "The " + name.removesuffix(" (The)")
    name = re.sub(r"\s+\(Class\s+[^()]+\)$", "", name, flags=re.I)
    base = re.sub(r"\s*\([^()]*\)", "", name).strip()
    words = (base or name).split()
    while len(words) > 1 and words[-1].casefold().rstrip(".,") in CORPORATE_SUFFIXES:
        words.pop()
    stem = " ".join(words).rstrip(",").rstrip()
    exact = [stem] if stem.casefold() in COMMON_WORDS else []
    title = sec_title(constituent.get("title_sec", ""))
    aliases = {}
    excluded = {word.casefold() for word in exact}
    for alias in (name, base, stem, title):
        if alias and alias.casefold() not in excluded:
            aliases.setdefault(alias.casefold(), alias)
    return name, list(aliases.values()), exact
