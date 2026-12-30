package mark.analytics;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import mark.ledger.Activity;
import mark.ledger.Buy;
import mark.ledger.CsvReader;
import mark.ledger.Deposit;
import mark.ledger.Dividend;
import mark.ledger.Fee;
import mark.ledger.Fields;
import mark.ledger.Interest;
import mark.ledger.Sell;
import mark.ledger.Split;
import mark.ledger.Tax;
import mark.ledger.Withdrawal;
import mark.market.Market;

/**
 * The replay of your account and the benchmark, with sales by fraction, and the pick impacts, in
 * whole cents.
 *
 * <p>Proves buys-only, half-cent, refuse-missing-close, walkthrough, refuse-oversell,
 * dividend-quantity, interest-and-tax, dividend-then-buy, dividend-and-distribution, self-holding,
 * withdrawal, withdrawal-weekend, withdrawal-shortfall, usd-stock, and refuse-missing-rate.
 */
public final class Picks {

  public record Lot(long account, long fund) {}

  public record Pick(String symbol, long impact, long dividends, List<Lot> lots) {}

  public sealed interface Result permits Replay, Refused {}

  public record Replay(long account, long benchmark, List<Pick> picks) implements Result {
    public long stockSelection() {
      return account - benchmark;
    }

    /** The most positive impact, or null. A tie goes to the symbol that sorts first. */
    public String bestPick() {
      Pick best = null;
      for (Pick pick : picks) {
        if (pick.impact() > 0 && (best == null || pick.impact() > best.impact())) {
          best = pick;
        }
      }
      return best == null ? null : best.symbol();
    }

    /** The most negative impact, or null. A tie goes to the symbol that sorts first. */
    public String largestDrag() {
      Pick drag = null;
      for (Pick pick : picks) {
        if (pick.impact() < 0 && (drag == null || pick.impact() < drag.impact())) {
          drag = pick;
        }
      }
      return drag == null ? null : drag.symbol();
    }
  }

  /** {@code sourceRow} is the row the refusal was hit on, so the earliest one can win. */
  public record Refused(CsvReader.Error error, int sourceRow) implements Result {}

  /**
   * One purchase, exact until it is rounded once on the as-of date. The fund side keeps the shares
   * it held from each fill date, so a distribution can be paid on the shares held the day before
   * its ex-date.
   */
  private static final class OpenLot {
    private final Rational close;
    private final Rational fundClose;
    private Rational shares;
    private Rational proceeds = Rational.ZERO;
    private Rational fundShares;
    private Rational fundProceeds = Rational.ZERO;
    private final List<Distributions.Held> fundHeld = new ArrayList<>();

    private OpenLot(
        Rational shares,
        Rational close,
        Rational fundShares,
        Rational fundClose,
        LocalDate fundFilled) {
      this.shares = shares;
      this.close = close;
      this.fundShares = fundShares;
      this.fundClose = fundClose;
      fundHeld.add(new Distributions.Held(fundFilled, fundShares));
    }

    /**
     * Rounds the lot once. Every owed distribution is paid inside it on the fund side. Your side is
     * never paid one, even when the lot is the comparison fund itself: the dividend rows are what
     * your account was paid, and paying it again would count that cash twice.
     */
    private Lot toLot(List<Distributions.Owed> owed) {
      Rational fundPaid = Rational.ZERO;
      for (Distributions.Owed distribution : owed) {
        fundPaid =
            fundPaid.add(
                Distributions.heldBefore(fundHeld, distribution.exDate())
                    .multiply(distribution.amount()));
      }
      return new Lot(
          shares.multiply(close).add(proceeds).toCents(),
          fundShares.multiply(fundClose).add(fundProceeds).add(fundPaid).toCents());
    }
  }

  private Picks() {}

  public static Result calculatePicks(
      List<Activity> activities, Market.Book market, String fund, LocalDate asOfDate) {
    Map<String, List<OpenLot>> lotsBySymbol = new TreeMap<>();
    Map<String, Long> dividendsBySymbol = new TreeMap<>();
    List<Distributions.Owed> owed = Distributions.owed(market, fund, asOfDate);
    long deposits = 0;
    long spent = 0;
    long withdrawn = 0;
    long interestTaxAndFees = 0;
    boolean hasDeposits = false;

    for (Activity activity : activities) {
      switch (activity) {
        case Buy buy -> {
          Rational dollars = Rational.ofCents(-buy.cash());
          Rational shares =
              Splits.shares(market, buy.symbol(), buy.date(), buy.quantity(), asOfDate);

          // The comparison fund is priced only in the activities' currency, even when you hold it.
          Market.Lookup stockClose =
              buy.symbol().equals(fund)
                  ? market.valuation(buy.symbol(), asOfDate)
                  : market.holding(buy.symbol(), asOfDate);
          if (stockClose instanceof Market.Missing missing) {
            return new Refused(missing.error(), buy.sourceRow());
          }
          Market.Conversion rate = market.conversion((Market.Found) stockClose);
          if (rate instanceof Market.MissingRate missing) {
            return new Refused(missing.error(), buy.sourceRow());
          }
          Market.Lookup fundTrade = market.tradeClose(fund, buy.date(), asOfDate);
          if (fundTrade instanceof Market.Missing missing) {
            return new Refused(missing.error(), buy.sourceRow());
          }
          Market.Lookup fundClose = market.valuation(fund, asOfDate);
          if (fundClose instanceof Market.Missing missing) {
            return new Refused(missing.error(), buy.sourceRow());
          }

          Rational fundShares = dollars.divide(close(fundTrade, market, asOfDate));
          LocalDate fundFilled =
              Distributions.fillDate((Market.Found) fundTrade, buy.date(), asOfDate);
          lotsBySymbol
              .computeIfAbsent(buy.symbol(), symbol -> new ArrayList<>())
              .add(
                  new OpenLot(
                      shares,
                      close(stockClose, market, asOfDate)
                          .multiply(Rational.parse(((Market.Converted) rate).rate())),
                      fundShares,
                      close(fundClose, market, asOfDate),
                      fundFilled));
          spent += -buy.cash();
        }
        case Sell sell -> {
          Refused refused = sell(sell, lotsBySymbol, market, fund, asOfDate);
          if (refused != null) {
            return refused;
          }
        }
        case Deposit deposit -> {
          hasDeposits = true;
          deposits += deposit.cash();
        }
        case Withdrawal withdrawal -> withdrawn += -withdrawal.cash();
        case Interest interest -> interestTaxAndFees += interest.cash();
        case Tax tax -> interestTaxAndFees += tax.cash();
        case Fee fee -> interestTaxAndFees += fee.cash();
        case Dividend dividend -> receiveDividend(dividend, dividendsBySymbol);
        case Split split -> {
          // Splits enter through the share basis of every close and share count, not here.
        }
      }
    }

    long contributions = hasDeposits ? deposits : spent;
    long cashOutsideLots = contributions - spent - withdrawn + interestTaxAndFees;

    Map<String, List<OpenLot>> symbols = new TreeMap<>(lotsBySymbol);
    for (String symbol : dividendsBySymbol.keySet()) {
      symbols.putIfAbsent(symbol, List.of());
    }

    List<Pick> picks = new ArrayList<>();
    long accountLots = 0;
    long benchmarkLots = 0;
    long dividends = 0;
    for (Map.Entry<String, List<OpenLot>> entry : symbols.entrySet()) {
      List<Lot> lots = new ArrayList<>();
      long accountSum = 0;
      long fundSum = 0;
      for (OpenLot open : entry.getValue()) {
        Lot lot = open.toLot(owed);
        lots.add(lot);
        accountSum += lot.account();
        fundSum += lot.fund();
      }
      long symbolDividends = dividendsBySymbol.getOrDefault(entry.getKey(), 0L);
      picks.add(
          new Pick(
              entry.getKey(),
              accountSum + symbolDividends - fundSum,
              symbolDividends,
              List.copyOf(lots)));
      accountLots += accountSum;
      benchmarkLots += fundSum;
      dividends += symbolDividends;
    }

    return new Replay(
        accountLots + dividends + cashOutsideLots,
        benchmarkLots + cashOutsideLots,
        List.copyOf(picks));
  }

  /**
   * A symbol's dividend is cash on its real path, outside any lot, and one trace line under that
   * symbol. It is on your account only, never on a fund path. The reader refuses a dividend with no
   * symbol, so every dividend here names one.
   */
  private static void receiveDividend(Dividend dividend, Map<String, Long> dividendsBySymbol) {
    dividendsBySymbol.merge(dividend.symbol(), dividend.cash(), Long::sum);
  }

  /**
   * The sale fraction: shares sold over shares held just before the sale. Every lot of the symbol,
   * and the fund lot that came from it, sells that fraction. Proceeds stay in the lot as cash. A
   * sale never consumes one chosen lot.
   */
  private static Refused sell(
      Sell sell,
      Map<String, List<OpenLot>> lotsBySymbol,
      Market.Book market,
      String fund,
      LocalDate asOfDate) {
    List<OpenLot> lots = lotsBySymbol.getOrDefault(sell.symbol(), List.of());
    Rational held = Rational.ZERO;
    for (OpenLot lot : lots) {
      held = held.add(lot.shares);
    }
    Rational sold = Splits.shares(market, sell.symbol(), sell.date(), sell.quantity(), asOfDate);
    if (sold.compareTo(held) > 0) {
      return new Refused(
          new CsvReader.Error(
              "oversell",
              Fields.of("symbol", sell.symbol(), "date", sell.date().toString()),
              "Sale of "
                  + sell.quantity()
                  + " "
                  + sell.symbol()
                  + " on "
                  + sell.date()
                  + " is more than the shares held."),
          sell.sourceRow());
    }
    Market.Lookup fundTrade = market.tradeClose(fund, sell.date(), asOfDate);
    if (fundTrade instanceof Market.Missing missing) {
      return new Refused(missing.error(), sell.sourceRow());
    }
    if (held.signum() == 0) {
      return null;
    }

    Rational fraction = sold.divide(held);
    Rational cash = Rational.ofCents(sell.cash());
    Rational fundClose = close(fundTrade, market, asOfDate);
    LocalDate fundFilled = Distributions.fillDate((Market.Found) fundTrade, sell.date(), asOfDate);
    for (OpenLot lot : lots) {
      lot.proceeds = lot.proceeds.add(cash.multiply(lot.shares).divide(held));
      lot.shares = lot.shares.subtract(lot.shares.multiply(fraction));
      Rational fundSold = lot.fundShares.multiply(fraction);
      lot.fundProceeds = lot.fundProceeds.add(fundSold.multiply(fundClose));
      lot.fundShares = lot.fundShares.subtract(fundSold);
      lot.fundHeld.add(new Distributions.Held(fundFilled, lot.fundShares));
    }
    return null;
  }

  private static Rational close(Market.Lookup lookup, Market.Book market, LocalDate asOfDate) {
    return Splits.close(market, (Market.Found) lookup, asOfDate);
  }
}
