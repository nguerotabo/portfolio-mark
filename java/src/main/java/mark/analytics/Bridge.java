package mark.analytics;

import java.time.LocalDate;
import java.util.List;
import mark.ledger.Activity;
import mark.ledger.CsvReader;
import mark.market.Market;

/**
 * The four paths, the three steps, and the headline. Each step is the gap between two neighbouring
 * paths, so all on day one plus the three steps is your account.
 *
 * <p>Proves walkthrough, weekend-deposit, as-of-input, buys-only, and half-cent.
 */
public record Bridge(long allOnDayOne, long fundOnYourDates, long benchmark, long account) {

  public sealed interface Result permits Built, Refused {}

  public record Built(
      Bridge bridge, Picks.Replay replay, List<ContributionPaths.Shortfall> shortfalls)
      implements Result {}

  public record Refused(CsvReader.Error error) implements Result {}

  public long whenMoneyArrived() {
    return fundOnYourDates - allOnDayOne;
  }

  public long cashAndSales() {
    return benchmark - fundOnYourDates;
  }

  public long stockSelection() {
    return account - benchmark;
  }

  /** Your choices versus the fund on your dates. */
  public long headline() {
    return cashAndSales() + stockSelection();
  }

  /** When both replays refuse, the refusal on the earlier row wins. */
  public static Result calculate(
      List<Activity> activities, Market.Book market, String fund, LocalDate asOfDate) {
    record Both(Picks.Result picks, ContributionPaths.Result paths) {}
    Both both =
        new Both(
            Picks.calculatePicks(activities, market, fund, asOfDate),
            ContributionPaths.calculate(activities, market, fund, asOfDate));
    return switch (both) {
      case Both(Picks.Replay replay, ContributionPaths.Values values) ->
          new Built(
              new Bridge(
                  values.allOnDayOne(),
                  values.fundOnYourDates(),
                  replay.benchmark(),
                  replay.account()),
              replay,
              values.shortfalls());
      case Both(Picks.Refused picks, ContributionPaths.Values values) -> new Refused(picks.error());
      case Both(Picks.Replay replay, ContributionPaths.Refused paths) -> new Refused(paths.error());
      case Both(Picks.Refused picks, ContributionPaths.Refused paths) ->
          new Refused(paths.sourceRow() < picks.sourceRow() ? paths.error() : picks.error());
    };
  }
}
