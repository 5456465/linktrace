import gzip
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from linktrace.edgar import (
    OCF_CONCEPTS,
    _parse_constituents,
    build_aliases,
    constituent_company_id,
    fetch_company_facts,
    fetch_constituents,
    select_annual_facts,
)
from linktrace.finance import query_company_financials
from linktrace.graph import Graph
from linktrace.ingest import build_store, ingest
from linktrace.llm import KEY_VARIABLE
from linktrace.model import DEFAULT_CIK_OVERRIDES, DEFAULT_SEED, EDGAR_SNAPSHOT_VERSION, METRICS
from linktrace.research import CANONICAL_QUESTION, ask, parse_question
from linktrace.traversal import resolve_company, traverse_graph

FIXTURES = Path(__file__).with_name("fixtures_edgar")
CAPTURED_AT = "2026-12-02"
CONTRACT_REVENUE = "RevenueFromContractWithCustomerExcludingAssessedTax"


def annual(year, value, **overrides):
    return {
        "start": f"{year}-01-01", "end": f"{year}-12-31", "fy": year, "fp": "FY",
        "val": value, "accn": f"A-{year}", "form": "10-K", "filed": f"{year + 1}-02-20",
        **overrides,
    }


def companyfacts(cik, **entries):
    return {"cik": cik, "facts": {"us-gaap": {
        concept: {"units": {"USD": values}} for concept, values in entries.items()
    }}}


def acme_facts():
    return companyfacts(111, **{
        CONTRACT_REVENUE: [annual(year, (year - 1900) * 1000000 + 123456) for year in range(2020, 2026)],
        OCF_CONCEPTS[0]: [annual(year, (year - 2000) * 1000000) for year in range(2020, 2026)],
    })


def hd_facts():
    revenue = [annual(year, value * 1000000, accn=f"HD-{year}") for year, value in
               enumerate([132110, 148502, 152669, 159514, 164683], 2021)]
    comparative = {**revenue[0], "fy": 2022, "accn": "HD-2022", "filed": "2023-02-20"}
    return companyfacts(354950, **{
        CONTRACT_REVENUE: [*revenue, comparative],
        OCF_CONCEPTS[0]: [annual(year, value * 1000000, accn=f"HD-{year}") for year, value in
                         enumerate([16571, 14615, 21172, 19810, 16325], 2021)],
    })


def constituent(symbol, name, cik, sector, industry, *, exchange="NYSE", title_sec=None):
    return {
        "symbol": symbol, "symbol_wiki": symbol, "security": name, "cik": cik, "exchange": exchange,
        "gics_sector": sector, "gics_sub_industry": industry, "title_sec": title_sec or name.upper(),
    }


def prepare_cache(cache, *, wikitext=None):
    cache.mkdir(exist_ok=True)
    wikitext = (FIXTURES / "constituents.wiki").read_text() if wikitext is None else wikitext
    wiki = json.dumps({"parse": {"wikitext": wikitext}}).encode()
    sec = (FIXTURES / "sec_tickers_exchange.json").read_bytes()
    (cache / "constituents_wiki_api.json").write_bytes(wiki)
    (cache / "sec_tickers_exchange.json").write_bytes(sec)
    return wiki, sec


class AnnualFactsTest(unittest.TestCase):
    def test_latest_five_calendar_years(self):
        selection = select_annual_facts(acme_facts())
        self.assertEqual(selection["coverage"],
                         {"status": "full", "reasons": [], "years_found": dict.fromkeys(METRICS, 5)})
        for metric in METRICS:
            self.assertEqual(list(selection["metrics"][metric]["years"]), list(range(2021, 2026)))
        fact = selection["metrics"]["revenue"]["years"][2025]
        self.assertEqual(fact["value_decimal"], "125.123456")
        self.assertEqual(fact["value_raw_usd"], "125123456")

    def test_duplicate_fiscal_labels_are_reported_only_for_selected_years(self):
        payload = companyfacts(111, Revenues=[
            annual(2023, 1, fy=2022),
            annual(2025, 2, start="2024-07-01", end="2025-06-30"),
            annual(2025, 3, start="2024-09-01", end="2025-08-31"),
            annual(2025, 4, start="2024-11-01", end="2025-10-31"),
            annual(2025, 5),
        ], **{OCF_CONCEPTS[0]: [annual(year, 100) for year in range(2022, 2026)]})
        self.assertEqual(select_annual_facts(payload, years=3)["coverage"]["reasons"], [])

        selection = select_annual_facts(payload, years=4)
        self.assertEqual(selection["coverage"]["reasons"], ["duplicate fiscal label 2022"])
        self.assertEqual(selection["metrics"]["revenue"]["years"][2022]["period_end"], "2025-06-30")

    def test_latest_fiscal_label_anchors_consecutive_periods(self):
        result = select_annual_facts(companyfacts(111, **{
            "Revenues": [annual(2024, 100), annual(2025, 200, fy=2024)],
        }))
        self.assertEqual(list(result["metrics"]["revenue"]["years"]), [2023, 2024])
        self.assertNotIn("duplicate fiscal label 2024", result["coverage"]["reasons"])

    def test_gapped_fiscal_label_steps_back_when_the_calendar_year_allows_it(self):
        result = select_annual_facts(companyfacts(111, Revenues=[
            annual(2024, 100, start="2023-07-01", end="2024-06-30"),
            annual(2025, 200, fy=2024),
        ]))
        self.assertEqual(list(result["metrics"]["revenue"]["years"]), [2023, 2024])
        self.assertNotIn("duplicate fiscal label 2024", result["coverage"]["reasons"])

    def test_window_excludes_old_years_even_when_it_has_a_gap(self):
        result = select_annual_facts(companyfacts(111, **{
            "Revenues": [annual(year, 100) for year in [2020, 2021, 2022, 2024, 2025]],
        }))
        self.assertEqual(list(result["metrics"]["revenue"]["years"]), [2021, 2022, 2024, 2025])
        self.assertIn("revenue years 4/5", result["coverage"]["reasons"])

    def test_january_year_end_keeps_original_fy(self):
        original = annual(2025, 130000000, start="2025-02-02", end="2026-01-31",
                          accn="R1", filed="2026-03-01")
        comparative = {**original, "fy": 2026, "val": 131000000, "accn": "R2",
                       "filed": "2027-03-01", "frame": "CY2026"}
        result = select_annual_facts(companyfacts(222, **{CONTRACT_REVENUE: [comparative, original]}))
        years = result["metrics"]["revenue"]["years"]
        self.assertEqual(list(years), [2025])
        self.assertEqual(years[2025]["accession"], "R2")
        self.assertEqual(years[2025]["value_decimal"], "131")

    def test_home_depot_comparatives_preserve_fiscal_labels_and_seed_values(self):
        periods = [
            (2018, "2018-01-29", "2019-02-03", 108203),
            (2019, "2019-02-04", "2020-02-02", 110225),
            (2020, "2020-02-03", "2021-01-31", 132110),
            (2021, "2021-02-01", "2022-01-30", 151157),
            (2022, "2022-01-31", "2023-01-29", 157403),
            (2023, "2023-01-30", "2024-01-28", 152669),
            (2024, "2024-01-29", "2025-02-02", 159514),
            (2025, "2025-02-03", "2026-02-01", 164683),
        ]
        # The earliest available 10-K includes two years solely as comparatives.
        revenue = [
            annual(year, value * 1000000, start=start, end=end, fy=filing_year,
                   accn=f"HD-{filing_year}", filed=f"{filing_year + 1}-03-18")
            for year, start, end, value in periods
            for filing_year in range(max(year, 2020), min(year + 2, 2025) + 1)
        ]
        result = select_annual_facts(companyfacts(354950, **{CONTRACT_REVENUE: revenue}))
        years = result["metrics"]["revenue"]["years"]
        self.assertEqual({year: fact["value_decimal"] for year, fact in years.items()}, {
            2021: "151157", 2022: "157403", 2023: "152669", 2024: "159514", 2025: "164683",
        })
        self.assertEqual(years[2023]["accession"], "HD-2025")

    def test_walmart_comparative_keeps_end_year_fiscal_label(self):
        original = annual(2026, 713163000000, start="2025-02-01", end="2026-01-31",
                          accn="WMT-2026", filed="2026-03-13")
        comparative = {**original, "fy": 2027, "accn": "WMT-2027", "filed": "2027-03-13"}
        result = select_annual_facts(companyfacts(104169, Revenues=[original, comparative]))
        years = result["metrics"]["revenue"]["years"]
        self.assertEqual(list(years), [2026])
        self.assertEqual(years[2026]["accession"], "WMT-2027")

    def test_dominos_fiscal_year_change_uses_annual_period_sequence(self):
        periods = [
            ("2021-01-04", "2022-01-02", (2022, 2023)),
            ("2022-01-03", "2023-01-01", (2023, 2024)),
            ("2023-01-02", "2023-12-31", (2023, 2024, 2025)),
            ("2024-01-01", "2024-12-29", (2024, 2025)),
            ("2024-12-30", "2025-12-28", (2025,)),
        ]
        revenue = [
            annual(year, year * 1000000, start=start, end=end, fy=filing_year,
                   accn=f"DPZ-{filing_year}", filed=f"{filing_year + 1}-02-20")
            for year, (start, end, filing_years) in enumerate(periods, 2021)
            for filing_year in filing_years
        ]
        result = select_annual_facts(companyfacts(1286681, Revenues=revenue))
        years = result["metrics"]["revenue"]["years"]
        self.assertEqual({year: fact["period_end"] for year, fact in years.items()},
                         {year: end for year, (_, end, _) in enumerate(periods, 2021)})
        self.assertEqual(years[2022]["value_decimal"], "2022")
        self.assertEqual(years[2022]["accession"], "DPZ-2024")

    def test_merck_gap_stays_partial_when_secondary_overlap_differs(self):
        revenue_years = [2020, 2022, 2023, 2024, 2025]
        concepts = {
            "Revenues": [annual(year, 100 * year) for year in revenue_years],
            OCF_CONCEPTS[0]: [annual(year, 100) for year in range(2021, 2026)],
        }
        payload = companyfacts(310158, **concepts)
        expanded = select_annual_facts(payload, years=6)["metrics"]["revenue"]["years"]
        self.assertEqual(list(expanded), revenue_years)

        concepts[CONTRACT_REVENUE] = [annual(2021, 202100), annual(2022, 202201)]
        result = select_annual_facts(companyfacts(310158, **concepts))
        primary = result["metrics"]["revenue"]
        self.assertEqual(list(primary["years"]), [2022, 2023, 2024, 2025])
        self.assertEqual(primary["filled_labels"], {})
        self.assertEqual(result["coverage"], {
            "status": "partial", "reasons": ["revenue years 4/5"],
            "years_found": {"revenue": 4, "operating_cash_flow": 5},
        })

    def test_january_and_february_fiscal_year_conventions(self):
        for label, month_day, prior_start, current_start in (
            (2026, "01-31", "2024-02-01", "2025-02-01"),
            (2025, "02-01", "2024-02-02", "2025-02-02"),
        ):
            with self.subTest(label=label):
                result = select_annual_facts(companyfacts(111, **{
                    "Revenues": [
                        annual(label - 1, 100, start=prior_start, end=f"2025-{month_day}"),
                        annual(label, 200, fy=None, start=current_start, end=f"2026-{month_day}"),
                    ],
                }))
                self.assertEqual(list(result["metrics"]["revenue"]["years"]), [label - 1, label])

    def test_recast_periods_use_fy_evidence_from_both_concepts(self):
        original = [
            annual(2021, 900, start="2021-01-31", end="2022-01-29"),
            annual(2022, 1000, start="2022-01-30", end="2023-01-28"),
            annual(2023, 1100, start="2023-01-29", end="2024-02-03"),
        ]
        recast = [{**entry, "fy": 2024, "val": 1200, "accn": "recast-2024", "filed": "2025-03-01"}
                  for entry in original[1:]]
        result = select_annual_facts(companyfacts(111, **{
            CONTRACT_REVENUE: [annual(year, 500) for year in range(2021, 2026)],
            OCF_CONCEPTS[0]: original,
            OCF_CONCEPTS[1]: [
                *recast,
                annual(2024, 1300, start="2024-02-04", end="2025-02-01"),
                annual(2025, 1400, start="2025-02-02", end="2026-01-31"),
            ],
        }))
        ocf = result["metrics"]["operating_cash_flow"]
        self.assertEqual(ocf["concept"], OCF_CONCEPTS[1])
        self.assertEqual(list(ocf["years"]), [2022, 2023, 2024, 2025])
        self.assertEqual(ocf["years"][2023]["accession"], "recast-2024")
        self.assertEqual(ocf["filled_labels"], {})
        self.assertEqual(result["coverage"]["status"], "partial")
        self.assertIn("operating_cash_flow years 4/5", result["coverage"]["reasons"])

    def test_concept_switch_fills_only_when_all_overlaps_agree(self):
        for overlap, expected_status in [(121572000000, "full"), (121572000001, "partial")]:
            with self.subTest(overlap=overlap):
                result = select_annual_facts(companyfacts(111, **{
                    CONTRACT_REVENUE: [
                        annual(2022, 121427000000), annual(2023, 121572000000),
                        annual(2024, 123000000000), annual(2025, 124000000000),
                    ],
                    "Revenues": [
                        annual(2021, 116000000000, accn="secondary-2021"),
                        annual(2022, "121427000000.0"), annual(2023, overlap),
                    ],
                    OCF_CONCEPTS[0]: [annual(year, 100) for year in range(2021, 2026)],
                }))
                revenue = result["metrics"]["revenue"]
                self.assertEqual(revenue["concept"], CONTRACT_REVENUE)
                self.assertEqual(result["coverage"]["status"], expected_status)
                if expected_status == "full":
                    self.assertEqual(list(revenue["years"]), list(range(2021, 2026)))
                    self.assertEqual(revenue["filled_labels"], {2021: "Revenues"})
                    self.assertEqual(revenue["years"][2021]["concept"], "Revenues")
                    self.assertEqual(revenue["years"][2021]["accession"], "secondary-2021")
                else:
                    self.assertEqual(list(revenue["years"]), list(range(2022, 2026)))
                    self.assertEqual(revenue["filled_labels"], {})
                    self.assertIn("revenue years 4/5", result["coverage"]["reasons"])

    def test_net_interest_expense_revenue_concept(self):
        concept = "RevenuesNetOfInterestExpense"
        result = select_annual_facts(companyfacts(886982, **{
            concept: [annual(year, 100) for year in range(2011, 2026)],
        }))
        self.assertEqual(result["metrics"]["revenue"]["concept"], concept)
        self.assertEqual(list(result["metrics"]["revenue"]["years"]), list(range(2021, 2026)))
        self.assertEqual(result["coverage"]["years_found"]["revenue"], 5)

    def test_amended_filing_with_a_different_start_replaces_original(self):
        original = annual(2024, 100, accn="A1", filed="2025-03-01")
        amendment = {**original, "start": "2024-01-02", "val": 90, "accn": "A2",
                     "form": "10-K/A", "filed": "2025-06-01"}
        result = select_annual_facts(companyfacts(111, **{CONTRACT_REVENUE: [original, amendment]}))
        revenue = result["metrics"]["revenue"]
        self.assertEqual(list(revenue["years"]), [2024])
        considered = {candidate["concept"]: candidate for candidate in revenue["concepts_considered"]}
        self.assertEqual(considered[CONTRACT_REVENUE]["periods"], 1)
        fact = revenue["years"][2024]
        self.assertEqual(fact["period_start"], "2024-01-02")
        self.assertEqual((fact["value_raw_usd"], fact["amended_from"], fact["amended_from_filed"]),
                         ("90", "A1", "2025-03-01"))

    def test_bank_without_a_revenue_concept(self):
        result = select_annual_facts(companyfacts(333, **{
            "InterestIncomeExpenseNet": [annual(2024, 9000000)],
            OCF_CONCEPTS[0]: [annual(2024, 10000000)],
        }))
        self.assertEqual(result["coverage"]["status"], "partial")
        self.assertIn("revenue concept not found", result["coverage"]["reasons"])
        self.assertEqual(set(result["metrics"]), {"operating_cash_flow"})
        self.assertEqual(select_annual_facts({})["coverage"]["reasons"], ["no annual USD facts"])

    def test_stale_contract_revenue_loses_to_recent_revenues(self):
        result = select_annual_facts(companyfacts(111, **{
            CONTRACT_REVENUE: [annual(year, 100 + year) for year in range(2017, 2022)],
            "Revenues": [annual(year, 200 + year) for year in range(2020, 2026)],
        }))
        revenue = result["metrics"]["revenue"]
        self.assertEqual(revenue["concept"], "Revenues")
        self.assertEqual(list(revenue["years"]), list(range(2021, 2026)))

    def test_revenues_win_latest_period_tie_with_more_labels(self):
        result = select_annual_facts(companyfacts(111, **{
            CONTRACT_REVENUE: [annual(2025, 247244000000)],
            "Revenues": [annual(2024, 371433000000), annual(2025, 371444000000)],
        }))
        revenue = result["metrics"]["revenue"]
        self.assertEqual(revenue["concept"], "Revenues")
        self.assertEqual(revenue["years"][2025]["value_decimal"], "371444")
        self.assertEqual(revenue["concepts_considered"][2:], [
            {"concept": candidate, "latest_period_end": None, "periods": 0,
             "in_window_count": 0, "selected": False}
            for candidate in (
                "RevenueFromContractWithCustomerIncludingAssessedTax",
                "RevenuesNetOfInterestExpense",
                "SalesRevenueNet",
            )
        ])

    def test_netapp_complete_contract_revenue_wins_over_holed_revenues(self):
        periods = {
            year: annual(year, 100 + year, start=f"{year - 1}-05-01", end=f"{year}-04-30")
            for year in range(2022, 2027)
        }
        result = select_annual_facts(companyfacts(1002047, **{
            CONTRACT_REVENUE: list(periods.values()),
            "Revenues": [periods[year] for year in range(2024, 2027)],
            OCF_CONCEPTS[0]: list(periods.values()),
        }))
        revenue = result["metrics"]["revenue"]
        self.assertEqual(revenue["concept"], CONTRACT_REVENUE)
        self.assertEqual(list(revenue["years"]), list(range(2022, 2027)))
        self.assertEqual(revenue["filled_labels"], {})
        self.assertEqual(result["coverage"]["status"], "full")
        self.assertEqual(revenue["concepts_considered"][:2], [
            {"concept": "Revenues", "latest_period_end": "2026-04-30", "periods": 3,
             "in_window_count": 3, "selected": False},
            {"concept": CONTRACT_REVENUE, "latest_period_end": "2026-04-30", "periods": 5,
             "in_window_count": 5, "selected": True},
        ])

    def test_air_products_continuing_ocf_wins_over_fresher_main_concept(self):
        result = select_annual_facts(companyfacts(2969, **{
            "Revenues": [annual(year, 300 + year) for year in range(2022, 2027)],
            OCF_CONCEPTS[0]: [annual(year, 200 + year) for year in range(2024, 2027)],
            OCF_CONCEPTS[1]: [annual(year, 100 + year) for year in range(2021, 2026)],
        }))
        ocf = result["metrics"]["operating_cash_flow"]
        self.assertEqual(ocf["concept"], OCF_CONCEPTS[1])
        self.assertEqual(list(ocf["years"]), list(range(2022, 2026)))
        self.assertEqual(ocf["filled_labels"], {})
        self.assertEqual(result["coverage"], {
            "status": "partial", "reasons": ["operating_cash_flow years 4/5"],
            "years_found": {"revenue": 5, "operating_cash_flow": 4},
        })
        self.assertEqual(ocf["concepts_considered"], [
            {"concept": OCF_CONCEPTS[0], "latest_period_end": "2026-12-31", "periods": 3,
             "in_window_count": 3, "selected": False},
            {"concept": OCF_CONCEPTS[1], "latest_period_end": "2025-12-31", "periods": 5,
             "in_window_count": 4, "selected": True},
        ])

    def test_berkshire_revenues_win_when_coverage_and_recency_tie(self):
        result = select_annual_facts(companyfacts(1067983, **{
            CONTRACT_REVENUE: [annual(year, 247244000000) for year in range(2021, 2026)],
            "Revenues": [annual(year, 371444000000) for year in range(2021, 2026)],
        }))
        revenue = result["metrics"]["revenue"]
        self.assertEqual(revenue["concept"], "Revenues")
        self.assertEqual(list(revenue["years"]), list(range(2021, 2026)))
        self.assertEqual(revenue["years"][2025]["value_decimal"], "371444")

    def test_recent_contract_revenue_wins_over_stale_revenues(self):
        result = select_annual_facts(companyfacts(111, **{
            CONTRACT_REVENUE: [annual(2025, 100)],
            "Revenues": [annual(2023, 200)],
        }))
        self.assertEqual(result["metrics"]["revenue"]["concept"], CONTRACT_REVENUE)

    def test_stub_is_excluded_and_window_coverage_takes_precedence(self):
        stub = annual(2025, 65, end="2025-06-29")
        contract_including_tax = "RevenueFromContractWithCustomerIncludingAssessedTax"
        result = select_annual_facts(companyfacts(111, **{
            CONTRACT_REVENUE: [stub, annual(2025, 70, form="10-Q")],
            "Revenues": [stub],
            contract_including_tax: [annual(year, 100 + year) for year in range(2022, 2025)] + [stub],
            "SalesRevenueNet": [annual(year, 90 + year) for year in range(2020, 2025)],
        }))
        revenue = result["metrics"]["revenue"]
        # The concepts end together. SalesRevenueNet covers five labels and the
        # formerly preferred contract concept covers three.
        self.assertEqual(revenue["concept"], "SalesRevenueNet")
        self.assertEqual(list(revenue["years"]), list(range(2020, 2025)))
        considered = {candidate["concept"]: candidate for candidate in revenue["concepts_considered"]}
        self.assertEqual(considered[contract_including_tax]["latest_period_end"], "2024-12-31")
        self.assertEqual(considered[contract_including_tax]["in_window_count"], 3)

    def test_filler_preference_and_agreement_are_scoped_to_the_window(self):
        result = select_annual_facts(companyfacts(111, **{
            CONTRACT_REVENUE: [annual(year, 100 + year) for year in (2021, 2023, 2024, 2025, 2026)],
            "Revenues": [annual(2021, 10), annual(2022, 20), annual(2023, 2123)],
            "RevenueFromContractWithCustomerIncludingAssessedTax": [annual(2022, 30), annual(2023, 2123)],
        }))
        revenue = result["metrics"]["revenue"]
        self.assertEqual(revenue["concept"], CONTRACT_REVENUE)
        self.assertEqual(revenue["filled_labels"], {2022: "Revenues"})
        self.assertEqual(revenue["years"][2022]["value_raw_usd"], "20")


class CachedEdgarTest(unittest.TestCase):
    def test_wikipedia_constituent_rows(self):
        wikitext = (FIXTURES / "constituents.wiki").read_text()
        constituents = _parse_constituents(wikitext)
        self.assertEqual([row["symbol"] for row in constituents], ["BRK-B", "ACME", "HD", "EME"])
        self.assertEqual([row["cik"] for row in constituents], [1067983, 1, 354950, 105634])
        for row in constituents:
            self.assertIsInstance(row["cik"], int)
        emcor = constituents[-1]
        self.assertEqual((emcor["security"], emcor["gics_sector"], emcor["gics_sub_industry"]),
                         ("Emcor", "Industrials", "Construction & Engineering"))

    def test_constituent_cik_is_extracted_from_cell_text(self):
        wikitext = (FIXTURES / "constituents.wiki").read_text()
        wikitext = wikitext.replace("0000105634", "CIK [[0000105634]] (updated 2025)")
        self.assertEqual(_parse_constituents(wikitext)[-1]["cik"], 105634)

    def test_constituent_missing_cik_names_symbol(self):
        wikitext = (FIXTURES / "constituents.wiki").read_text()
        emcor_cik = wikitext.replace("0000105634", "unknown")
        emcor_short_row = wikitext.replace("|| 0000105634\n|| 1994\n", "")
        for case, text in (("nonnumeric CIK", emcor_cik), ("missing CIK cell", emcor_short_row)):
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "EME.*CIK"):
                _parse_constituents(text)
        self.assertEqual(len(_parse_constituents(emcor_cik.replace("{{NyseSymbol|EME}}", "EME"))), 3)

    def test_constituent_table_and_sec_cross_check(self):
        with TemporaryDirectory() as tmp:
            wiki, sec = prepare_cache(Path(tmp))
            with self.assertRaisesRegex(ValueError, "expected at least 450"):
                fetch_constituents(tmp, offline=True)
            with patch("linktrace.edgar.MIN_CONSTITUENTS", 4):
                result = fetch_constituents(tmp, offline=True)

        brk, acme, hd, _ = result["constituents"]
        self.assertEqual((brk["symbol"], brk["symbol_wiki"], brk["exchange"]), ("BRK-B", "BRK.B", "NYSE"))
        self.assertEqual((acme["cik"], acme["security"], acme["gics_sub_industry"]), (111, "Acme Corp", "Machinery"))
        self.assertEqual(acme["exchange"], "NASDAQ")
        provenance = result["provenance"]
        self.assertEqual(provenance["wiki_sha256"], hashlib.sha256(wiki).hexdigest())
        self.assertEqual(provenance["sec_sha256"], hashlib.sha256(sec).hexdigest())
        self.assertEqual(provenance["cik_mismatches"], [{"symbol": "ACME", "wiki": 1, "sec": 111}])
        self.assertEqual(provenance["exchange_mismatches"], [{"symbol": "ACME", "wiki": "NASDAQ", "sec": "NYSE"}])
        self.assertEqual(build_aliases(brk)[0], "Berkshire Hathaway")
        self.assertEqual(build_aliases(hd), ("The Home Depot",
                                            ["The Home Depot", "Home Depot, Inc."], []))

    def test_company_facts_offline_and_raw_gzip_hash(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Offline cache missing"):
                fetch_company_facts(111, tmp, offline=True)
            path = Path(tmp) / "companyfacts" / "CIK0000000111.json"
            path.parent.mkdir()
            raw = gzip.compress(json.dumps(acme_facts()).encode())
            path.write_bytes(raw)
            self.assertEqual(fetch_company_facts(111, tmp, offline=True),
                             (acme_facts(), hashlib.sha256(raw).hexdigest(), True))

    def test_stub_modes_manifest_and_force(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            prepare_cache(cache)
            file = cache / "companyfacts" / "CIK0000000111.json"
            file.parent.mkdir()
            file.write_text(json.dumps(acme_facts()))
            store, manifest = root / "store", root / "out" / "manifest.json"
            options = {
                "seed_source": DEFAULT_SEED, "cache_dir": cache, "offline": True, "manifest_out": manifest,
                "cik_overrides": root / "missing-overrides.json",
            }
            summary = ingest(store, tickers=" acme ", **options)
            self.assertEqual(summary["coverage"]["full"], 1)
            contents = json.loads(manifest.read_text())
            self.assertEqual(contents["provenance"]["cik_overrides"], {})
            self.assertEqual(list(contents["coverage"]["per_company"]), ["NYSE:ACME"])
            self.assertEqual(contents["payloads"], {"111": hashlib.sha256(file.read_bytes()).hexdigest()})
            self.assertEqual(contents["constituents"][0]["gics_sector"], "Unclassified")
            with self.assertRaisesRegex(ValueError, "Use --force"):
                ingest(store, tickers="ACME", **options)
            marker = store / "old-store-marker"
            marker.touch()
            ciks = root / "ciks.txt"
            ciks.write_text("cik\n0000000111\n")
            rebuilt = ingest(store, cik_list=ciks, force=True, **options)
            self.assertEqual(rebuilt, summary)
            self.assertFalse(marker.exists())
            self.assertTrue(file.exists())

    def test_ingest_writes_store_readme(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            prepare_cache(cache)
            facts = cache / "companyfacts" / "CIK0000000111.json"
            facts.parent.mkdir()
            facts.write_text(json.dumps(acme_facts()), encoding="utf-8")
            store = root / "store"
            readme = store / "STORE_README.md"
            options = {
                "seed_source": DEFAULT_SEED, "cache_dir": cache, "offline": True, "tickers": "ACME",
                "cik_overrides": root / "missing-overrides.json", "snapshot_version": "test-store-readme", "years": 3,
            }

            with self.assertRaisesRegex(ValueError, "must differ from STORE_README"):
                ingest(store, manifest_out=readme, **options)
            ingest(store, manifest_out=root / "ingest.json", **options)

            contents = readme.read_text(encoding="utf-8")
            self.assertIn("Snapshot `test-store-readme`.", contents)
            self.assertIn("3 consecutive fiscal years", contents)
            self.assertIn("1 full, 0 partial, and 0 missing (1 total)", contents)
            self.assertIn("relate info --database data/relate-store", contents)
            self.assertIn("--read-only --mode table", contents)

    def test_missing_successor_uses_predecessor_facts_and_filing_cik(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            prepare_cache(cache)
            tickers = cache / "sec_tickers_exchange.json"
            sec = json.loads(tickers.read_text())
            sec["data"].extend([
                [2115436, "EXXONMOBIL HOLDINGS CORP", "XOM", "NYSE"],
                [2115436, "EXXONMOBIL HOLDINGS CORP", "XOM-B", "NYSE"],
            ])
            tickers.write_text(json.dumps(sec))
            facts = cache / "companyfacts"
            facts.mkdir()
            (facts / "CIK0002115436.json").write_text("{}")
            predecessor = facts / "CIK0000034088.json"
            predecessor.write_text(json.dumps(companyfacts(34088, **{
                concept: [annual(year, 100, accn=f"0000034088-{(year + 1) % 100:02}-000001")
                          for year in range(2021, 2026)]
                for concept in [CONTRACT_REVENUE, OCF_CONCEPTS[0]]
            })))
            store, manifest = root / "store", root / "manifest.json"
            summary = ingest(store, seed_source=DEFAULT_SEED, cache_dir=cache, offline=True,
                             manifest_out=manifest, tickers="XOM,XOM-B")
            self.assertEqual((summary["coverage"]["full"], summary["coverage"]["missing"]), (1, 1))
            contents = json.loads(manifest.read_text())
            overrides = json.loads(Path(DEFAULT_CIK_OVERRIDES).read_text())
            self.assertEqual(contents["provenance"]["cik_overrides"], overrides)
            xom = contents["coverage"]["per_company"]["NYSE:XOM"]
            self.assertEqual((xom["status"], xom["predecessor_cik"], xom["reason"]),
                             ("full", 34088, overrides["XOM"]["reason"]))
            self.assertEqual(contents["payloads"]["34088"], hashlib.sha256(predecessor.read_bytes()).hexdigest())
            self.assertNotIn("predecessor_cik", contents["coverage"]["per_company"]["NYSE:XOM-B"])
            with Graph(store) as graph:
                self.assertEqual(graph.query(
                    "MATCH (c:Company {company_id: 'NYSE:XOM'}) "
                    "RETURN c.cik AS cik, c.predecessor_cik AS predecessor_cik"
                ), [{"cik": 2115436, "predecessor_cik": 34088}])
                self.assertEqual(graph.query(
                    "MATCH (:Company {company_id: 'NYSE:XOM'})-[:FILES]->"
                    "(f:Filing {filing_id: 'sec-0000034088-26-000001'}) "
                    "RETURN f.cik AS cik, f.source_url AS source_url"
                ), [{"cik": 34088, "source_url": "https://www.sec.gov/Archives/edgar/data/34088/"
                     "000003408826000001/0000034088-26-000001-index.htm"}])


class BuildStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.store = Path(tmp.name) / "store"
        retailers = "Consumer Discretionary", "Home Improvement Retail"
        constituents = [
            constituent("HD", "Home Depot (The)", 354950, *retailers),
            constituent("LOW", "Lowe's Companies", 60667, *retailers),
            constituent("ACME", "Acme Corp (Class A)", 111, "Industrials", "Machinery"),
            constituent("ACME-B", "Acme Corp (Class B)", 111, "Industrials", "Machinery"),
            constituent("ON", "ON Semiconductor", 1097864, "Information Technology", "Semiconductors",
                        exchange="NASDAQ"),
            constituent("WMT", "Walmart Inc.", 104169, "Consumer Staples", "Consumer Staples Merchandise Retail"),
        ]
        payloads = {354950: hd_facts(), 111: acme_facts()}
        original = annual(2024, 100, accn="A1", filed="2025-03-01")
        amendment = {**original, "val": 90, "accn": "A2", "form": "10-K/A", "filed": "2025-06-01"}
        payloads[104169] = companyfacts(104169, **{CONTRACT_REVENUE: [original, amendment]})
        cls.summary = build_store(
            cls.store, seed_source=DEFAULT_SEED, constituents=constituents, snapshot_version=EDGAR_SNAPSHOT_VERSION,
            captured_at=CAPTURED_AT, payload_hashes={
                cik: hashlib.sha256(json.dumps(payload).encode()).hexdigest() for cik, payload in payloads.items()
            }, selections={
                constituent_company_id(item): select_annual_facts(payloads.get(item["cik"], {}))
                for item in constituents
            },
        )

    def test_seed_wins_and_historical_xbrl_is_added(self):
        with Graph(self.store) as graph:
            results = query_company_financials(graph, ["NYSE:HD", "NYSE:LOW"], [2023, 2025], list(METRICS))
            self.assertEqual([row["changes"]["cagr"]["value_decimal"] for row in results["series"]],
                             ["3.860152", "-12.189661", "-0.05269", "10.081498"])
            self.assertEqual(results["series"][0]["facts"][0]["evidence_ids"], ["E-hd-2025-revenue-2023"])
            result = query_company_financials(graph, ["NYSE:HD"], [2021, 2023], ["revenue"])
            self.assertEqual(result["series"][0]["facts"][0]["evidence_ids"], ["E-xbrl-HD-2021-revenue"])
            self.assertEqual(graph.snapshot()["seed_snapshot_version"], "sec-hd-low-20261128-v1")
            self.assertEqual(graph.snapshot()["companies_total"], 6)
            self.assertEqual(graph.query(
                "MATCH (:Company {company_id: 'NYSE:HD'})-[r:PEER_OF]-(:Company {company_id: 'NYSE:LOW'}) "
                "RETURN r.basis AS basis"
            ), [{"basis": "Home improvement retail"}])
            self.assertEqual(graph.query("MATCH (f:Filing {filing_id: 'sec-HD-2023'}) RETURN f.filing_id"), [])
        self.assertEqual(len(self.summary["seed_agreements"]), 6)
        self.assertTrue(all(item["match"] for item in self.summary["seed_agreements"]))
        self.assertEqual(self.summary["nodes"]["Company"], 6)
        self.assertGreater(self.summary["nodes"]["Evidence"], 20)

    def test_matching_and_sector_paths(self):
        with Graph(self.store) as graph:
            self.assertEqual(set(parse_question(graph, CANONICAL_QUESTION, None)["companies"]),
                             {"NYSE:HD", "NYSE:LOW"})
            comparison = "Compare WMT and HD on revenue FY2023 vs FY2025"
            self.assertEqual(set(parse_question(graph, comparison, None)["companies"]), {"NYSE:WMT", "NYSE:HD"})
            self.assertEqual(parse_question(graph, "HD on revenue FY2023 vs FY2025", None)["companies"], ["NYSE:HD"])
            self.assertEqual(parse_question(graph, "ON revenue FY2023 vs FY2025", None)["companies"], ["NASDAQ:ON"])
            self.assertEqual(resolve_company(graph, "on")["candidates"][0]["company_id"], "NASDAQ:ON")
            branch = traverse_graph(graph, ["NYSE:HD", "NYSE:LOW"])
            self.assertTrue(any(path["name"] == "sector" for path in branch["paths"]))
            focused = traverse_graph(graph, focus_type="topic", focus_id="sector-consumer-discretionary")
            self.assertEqual({node["id"] for node in focused["nodes"] if node["kind"] == "Company"},
                             {"NYSE:HD", "NYSE:LOW"})

    def test_operating_cash_flow_gap_reflects_retrieved_narrative_evidence(self):
        with patch.dict("os.environ", {KEY_VARIABLE: ""}):
            with_narrative = ask(self.store, CANONICAL_QUESTION)
            without_narrative = ask(self.store, "WMT on operating cash flow FY2022 vs FY2026")

        explained = ("The operating-driver excerpts explain FY2025 versus FY2024. "
                     "The filings captured here do not explain the entire FY2023–FY2025 change.")
        missing = "No operating-driver excerpts are captured for the selected companies in this snapshot."
        self.assertIn(explained, with_narrative["gaps"])
        self.assertNotIn(missing, with_narrative["gaps"])
        self.assertIn(missing, without_narrative["gaps"])
        self.assertNotIn(explained, without_narrative["gaps"])

    def test_evidence_walk_and_direction_claim_use_comparative_filing(self):
        companies = ["NYSE:HD", "NYSE:LOW"]
        reference = "E-xbrl-HD-2021-revenue"
        with Graph(self.store) as graph:
            walk = traverse_graph(graph, companies, [2021, 2025], ["revenue"])
            self.assertIn(["NYSE:HD", "sec-HD-2022", reference],
                          [path["nodes"] for path in walk["paths"] if path["name"] == "filing evidence"])
            nodes = {node["id"]: node for node in walk["nodes"]}
            self.assertEqual(nodes["sec-HD-2022"]["fiscal_period"], 2022)
            self.assertNotIn("E-xbrl-HD-2022-revenue", nodes)

        with patch.dict("os.environ", {KEY_VARIABLE: ""}):
            result = ask(self.store, "Compare HD vs LOW on revenue FY2021 vs FY2025")
        self.assertEqual(result["draft"]["state"], "needs_key")
        claims = {claim["claim_id"]: claim for claim in result["claims"]}
        self.assertIn("NYSE:HD/revenue/direction", claims)
        self.assertIn(reference, claims["NYSE:HD/revenue/direction"]["evidence_ids"])

    def test_evidence_walk_uses_evidence_year_for_curated_filing(self):
        with Graph(self.store) as graph:
            walk = traverse_graph(graph, ["NYSE:HD"], [2023, 2024], ["revenue"])
        refs = {path["nodes"][-1] for path in walk["paths"] if path["name"] == "filing evidence"}
        self.assertIn("E-hd-2025-revenue-2023", refs)
        self.assertIn("E-hd-2025-revenue-2024", refs)
        self.assertNotIn("E-hd-2025-revenue-2025", refs)

    def test_shared_accession_and_amendment_edges(self):
        with Graph(self.store) as graph:
            result = query_company_financials(graph, ["NYSE:ACME-B"], [2023, 2025], ["revenue"])
            self.assertEqual(result["series"][0]["facts"][0]["evidence_ids"], ["E-xbrl-ACME-B-2023-revenue"])
            walk = traverse_graph(graph, ["NYSE:ACME-B"], [2023, 2025], ["revenue"])
            acme_refs = {node["id"] for node in walk["nodes"] if node["kind"] == "Evidence"}
            self.assertIn("E-xbrl-ACME-B-2023-revenue", acme_refs)
            self.assertNotIn("E-xbrl-ACME-2023-revenue", acme_refs)
            revision = graph.query(
                "MATCH (amendment:Filing {filing_id: 'sec-A2'})-[:REVISION_OF]->(original:Filing) "
                "RETURN original.filing_id AS original, original.publication AS publication"
            )
            self.assertEqual(revision, [{"original": "sec-A1", "publication": "2025-03-01"}])
