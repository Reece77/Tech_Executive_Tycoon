"""Double-entry ledger (ADR-0003). Debits are positive, credits negative; every entry sums to 0.

Since M56 (SC-3) the entry, line, balances and chart are sim-core's (`simcore.kernel.ledger`,
SC-0004); this module keeps TST's account codes, its two-book chart, its company-book rule and
the `division_id` dimension's helpers."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from simcore.kernel import ledger as _core
from simcore.kernel.ledger import (
    DEFAULT_CURRENCY,
    AccountCode,
    Book,
    Chart,
    CurrencyCode,
    LedgerBalances,
    LedgerLine,
)
from simcore.kernel.money import Cents

from tst.sim.errors import UnbalancedEntryError

# (company_id, account, currency) -> balance (ADR-0012; keyed by currency since M56, SC-0004).
# AccountCode, CurrencyCode, LedgerBalances and LedgerLine are sim-core's, re-exported.
__all__ = ["AccountCode", "CurrencyCode", "LedgerBalances", "LedgerLine"]  # and the names below

USD: Final = DEFAULT_CURRENCY  # every TST line's currency (ADR-0025 point 1)
PERSONAL_DIGIT: Final = "9"  # M24 (32.2): personal-book codes; never in a company entry

# Account codes the engine posts to. All must exist in data/accounts.yaml (checked by tests).
CASH: Final = "1000_cash"
COMMON_EQUITY: Final = "3000_common_equity"
PREFERRED_EQUITY: Final = "3100_preferred_equity"
GENERAL_ADMIN: Final = "6900_general_admin"
SALARIES: Final = "6000_salaries"
BENEFITS: Final = "6010_benefits"
RENT: Final = "6100_rent"
RECRUITING: Final = "6200_recruiting"
REVENUE_SUBSCRIPTIONS: Final = "4000_revenue_subscriptions"  # M3
COMPUTE: Final = "6300_compute"  # hosting (M3)
MARKETING: Final = "6400_marketing"  # M3
SAFES: Final = "2600_safes"  # SAFEs until they convert (M4)
OTHER_INCOME: Final = "4900_other_income"  # event cash gains (M6, 16.3)
DEBT: Final = "2500_debt"  # loans' principal owed (M10, 20.3)
INTEREST: Final = "7000_interest"  # interest and lenders' fees (M10, 20.3)
PPE: Final = "1500_ppe"  # facilities' capex as built (M12a, 22.2)
ACCUMULATED_DEPRECIATION: Final = "1510_accumulated_depreciation"  # contra-asset (M12a)
DEPRECIATION: Final = "6700_depreciation"  # facilities' depreciation and losses on sale (M12a)
RESEARCH: Final = "6500_research_development"  # localization (M9, 19.5); research (M11, 21.3)
LICENSE_REVENUE: Final = "4100_revenue_licenses"  # licence prices and royalties (M11, 21.5)
COGS: Final = "5000_cogs"  # hardware: bills of materials, chips and assembly at sale (M12b, 26.2)
GOODWILL: Final = "1800_goodwill"  # price - the target's book equity at closing (M14, 28.3)
INVESTMENT_SUBSIDIARIES: Final = "1810_investment_subsidiaries"  # kept brands (M14, 28.5)
LOBBYING: Final = "6950_lobbying"  # a company's lobbying by region (M24, 32.5)
DISPOSAL: Final = "4930_gain_on_disposal"  # a subsidiary leaving the group (M16, 31.1)
ASSOCIATES: Final = "1820_investment_associates"  # 20-50% stakes, equity method (M16, 31.3)
FINANCIAL_INVESTMENTS: Final = "1830_financial_investments"  # under 20%, fair value (M16, 31.3)
NCI: Final = "3500_non_controlling_interest"  # outside holders of subsidiaries (M16, 31.3)
ASSOCIATES_PROFIT: Final = "4910_share_of_associates"  # the group's share (M16, 31.3)
FAIR_VALUE: Final = "4920_fair_value_gains"  # December marks of financial investments (M16)
INTERCOMPANY_SALES: Final = "4300_intercompany_sales"  # at the transfer price (M16, 31.6)
INTERCOMPANY_PURCHASES: Final = "5900_intercompany_purchases"  # the other side (M16, 31.6)
NCI_SHARE: Final = "4990_nci_share_of_profit"  # outsiders' share, consolidated only (M16, 31.3)
PREPAID: Final = "1200_prepaid"  # offtake prepayments not yet drawn (M17, 33.3)
EXPLORATION: Final = "6600_exploration"  # exploration spending, expensed (M18, 34.2)
MATERIALS_SALES: Final = "4410_materials_sales"  # refined goods sold at spot or contract (M20)
FOUNDRY_SALES: Final = "4420_foundry_sales"  # own fabs' spare starts sold as slots (M21, 38.2)
MINERAL_PROPERTIES: Final = "1520_mineral_properties"  # mines' capitalized cost (M19, 35.2)
ARO: Final = "2610_asset_retirement_obligation"  # mines' reclamation provision (M19, 35.3)
COMMODITY_REVENUE: Final = "4400_revenue_commodities"  # mines' sales (M19, 35.3)
DEPLETION: Final = "6750_depletion"  # units-of-production depletion (M19, 35.3)
TARIFFS: Final = "5100_tariffs"  # tariffs on goods crossing blocs (M22, 39.3)
LOCAL_PARTNER_SHARE: Final = "5110_local_partner_share"  # a local partner's share (M22, 39.3)
PLATFORM_FEE_REVENUE: Final = "4150_platform_fees"  # a store owner's fees (M31, 44.4)
PLATFORM_FEES: Final = "5150_platform_fees"  # store fees and platform licences (M31, 44.4)
ENERGY: Final = "5950_energy"  # power settlement: plants, PPAs, displaced grid energy (M32, 46.2)
ENERGY_SALES: Final = "4950_energy_sales"  # surplus own energy sold to the grid (M32, 46.2)
FINES: Final = "6970_fines"  # regulators' fines and periodic penalties (M34, 48.3)
TOOL_INVENTORY: Final = "1530_tool_inventory"  # tools held, not yet in a fab (M33, 47.2, 47.4)
TOOL_SALES: Final = "4430_tool_sales"  # own lithography tools sold to rivals (M33, 47.4)
TOOL_COST: Final = "5200_tool_cost"  # their made cost (M33, 47.4)
DRUG_SALES: Final = "4060_revenue_drugs"  # marketed drugs' net sales (M42, 55.4)
MEDICAL_RECURRING: Final = "4050_revenue_consumables"  # instruments, sensors, service (M41, 50.1)
RECALLS: Final = "6980_recalls"  # field actions and recall lawsuits (M41, 50.5)
QUALITY_REGULATORY: Final = "6985_quality_regulatory"  # quality systems, surveillance, fees (M41)
GOVERNMENT_REVENUE: Final = "4070_revenue_government"  # government contracts (M44, 57.2)
CONTRACT_COSTS: Final = "5300_contract_costs"  # their delivery cost (M44, 57.2)
BIDS_CLEARANCES: Final = "6990_bids_clearances"  # proposals, protests, clearances (M44, 57.2-57.4)
ROYALTIES: Final = "6960_royalties"  # host governments' royalties, state shares (M19, 35.3)
SPECTRUM: Final = "1540_spectrum_licences"  # spectrum won, less amortization (M53, 62.2)
SPECTRUM_AMORTIZATION: Final = "6760_spectrum_amortization"  # a licence over its term (M53, 62.2)
ENGINE_ACCOUNTS: Final = (
    DEBT,
    INTEREST,
    OTHER_INCOME,
    CASH,
    COMMON_EQUITY,
    PREFERRED_EQUITY,
    GENERAL_ADMIN,
    SALARIES,
    BENEFITS,
    RENT,
    RECRUITING,
    REVENUE_SUBSCRIPTIONS,
    COMPUTE,
    MARKETING,
    SAFES,
    RESEARCH,
    PPE,
    ACCUMULATED_DEPRECIATION,
    DEPRECIATION,
    LICENSE_REVENUE,
    GOODWILL,
    INVESTMENT_SUBSIDIARIES,
    LOBBYING,
    DISPOSAL,
    ASSOCIATES,
    FINANCIAL_INVESTMENTS,
    NCI,
    ASSOCIATES_PROFIT,
    FAIR_VALUE,
    NCI_SHARE,
    INTERCOMPANY_SALES,
    INTERCOMPANY_PURCHASES,
    PREPAID,
    EXPLORATION,
    MATERIALS_SALES,
    FOUNDRY_SALES,
    MINERAL_PROPERTIES,
    ARO,
    COMMODITY_REVENUE,
    DEPLETION,
    ROYALTIES,
    TARIFFS,
    LOCAL_PARTNER_SHARE,
    PLATFORM_FEE_REVENUE,
    PLATFORM_FEES,
    ENERGY,
    ENERGY_SALES,
    FINES,
    TOOL_INVENTORY,
    TOOL_SALES,
    TOOL_COST,
    MEDICAL_RECURRING,
    RECALLS,
    QUALITY_REGULATORY,
    GOVERNMENT_REVENUE,
    CONTRACT_COSTS,
    BIDS_CLEARANCES,
    SPECTRUM,
    SPECTRUM_AMORTIZATION,
)


# --- The ledger is sim-core's (M56, SC-3; SC-0004) -----------------------------------------
# TST's chart: the company book (every code but 9xxx, the default) and the founder's personal
# book (9xxx, M24 32.2). Every line is US cents (ADR-0003, ADR-0025 point 1: currencies are
# translated, never held), so every line's currency is sim-core's default, "USD".
CHART: Final = Chart(books=(Book("company", ""), Book("personal", PERSONAL_DIGIT, "person")))
DIVISION: Final = "division_id"  # the reporting dimension of M8 (18.1); None = corporate


def ledger_line(account: AccountCode, amount: Cents, division_id: int | None = None) -> LedgerLine:
    """A line in US cents with its division as the `division_id` dimension (none: corporate)."""
    if division_id is None:
        return LedgerLine(account, amount)
    return LedgerLine(account, amount, dims=((DIVISION, division_id),))


def division_of(line: LedgerLine) -> int | None:
    """The line's division (M8, 18.1), or None for a corporate line."""
    for name, value in line.dims:
        if name == DIVISION:
            return int(value)
    return None


def check_recordable(line: LedgerLine, memo: str) -> None:
    """M67r-A (review 11 #25): a line TST can save: US cents (ADR-0025 point 1) and no
    dimension but an int `division_id`. Persistence writes account, amount and division only,
    so anything else would reload as something it is not; refused when the entry is made."""
    if line.currency != USD:
        raise UnbalancedEntryError(f"entry {memo!r}: {line.currency} line; TST posts US cents only")
    if not line.dims:
        return
    (name, value), *rest = line.dims
    if rest or name != DIVISION or isinstance(value, bool) or not isinstance(value, int):
        raise UnbalancedEntryError(f"entry {memo!r}: unknown dimensions {line.dims!r}")


@dataclass(frozen=True, slots=True)
class LedgerEntry(_core.LedgerEntry):
    """sim-core's entry, in the company book: a 9xxx (personal) line is refused when the entry
    is made, not only when it is posted (M24, 32.2: the founder's book is apart), as is a line
    TST cannot save (`check_recordable`, M67r-A)."""

    def __post_init__(self) -> None:
        _core.LedgerEntry.__post_init__(self)
        for line in self.lines:
            check_recordable(line, self.memo)
            if line.account[0] == PERSONAL_DIGIT:
                raise UnbalancedEntryError(
                    f"entry {self.memo!r}: {line.account} is a personal account, not a company's"
                )

    @classmethod
    def transfer(
        cls,
        *,
        turn: int,
        entity_id: int,
        memo: str,
        debit: AccountCode,
        credit: AccountCode,
        amount: Cents,
        book: str = "",
        currency: CurrencyCode = USD,
    ) -> LedgerEntry:
        """A two-line entry moving `amount` from the credit account to the debit account
        (sim-core's, typed as TST's entry)."""
        return cls(
            turn=turn,
            entity_id=entity_id,
            memo=memo,
            lines=(LedgerLine(debit, amount, currency), LedgerLine(credit, -amount, currency)),
            book=book,
        )


def apply_entries(
    balances: LedgerBalances, entries: Iterable[_core.LedgerEntry]
) -> dict[tuple[int, AccountCode, CurrencyCode], Cents]:
    """Return a new balance mapping with the entries posted, each checked against TST's chart.
    The input is not modified.

    `_core.apply_entries(balances, entries, CHART)` with the chart's check written for TST's two
    books (M56 decision 15: an account is the personal book's when it starts with
    PERSONAL_DIGIT); anything else, or a line outside its entry's book, goes to `CHART.check`,
    which raises sim-core's own error."""
    result = dict(balances)
    for entry in entries:
        book = entry.book
        personal = book == "personal"
        if not personal and book != "company" and book != "":
            CHART.check(entry)
        for line in entry.lines:
            account = line.account
            if (account[:1] == PERSONAL_DIGIT) is not personal:
                CHART.check(entry)
            key = (entry.entity_id, account, line.currency)
            result[key] = result.get(key, 0) + line.amount
    return result


def account_balance(
    balances: LedgerBalances, company_id: int, account: AccountCode, currency: CurrencyCode = USD
) -> Cents:
    return balances.get((company_id, account, currency), 0)
