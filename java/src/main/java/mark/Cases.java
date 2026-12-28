package mark;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import mark.analytics.Bridge;
import mark.analytics.ContributionPaths;
import mark.analytics.Picks;
import mark.ledger.Activity;
import mark.ledger.Buy;
import mark.ledger.CsvReader;
import mark.ledger.Deposit;
import mark.ledger.Fields;
import mark.ledger.ReportRow;

/**
 * One case folder in, its report as JSON text.
 *
 * <p>Proves the activities of deposit-quantity, dividend-quantity, cash-check, and same-second, and
 * the errors of refuse-column, refuse-currency, refuse-account, refuse-type, refuse-withdrawal,
 * refuse-cash, refuse-cash-below-zero, and refuse-as-of. With {@code run.json}, also the paths,
 * steps, headline, and picks of every fixture with {@code run.json}, refuse-missing-close and
 * refuse-oversell, and the warnings of withdrawal-shortfall. A folder of those fixtures is one
 * batch: one line per fixture, in name order, each the same report as running that fixture alone.
 */
public final class Cases {
  private static final ObjectMapper JSON = new ObjectMapper();

  private Cases() {}

  public static String reportJson(Path caseFolder) {
    try {
      return write(CaseRead.read(caseFolder));
    } catch (JsonProcessingException ex) {
      throw new UncheckedIOException(ex);
    }
  }

  /**
   * A folder that itself holds {@code activities.csv} is that one case. Otherwise each child folder
   * that holds {@code activities.csv} is a case, in name order. Anything else is not a case.
   */
  public static List<Path> caseFolders(Path path) throws IOException {
    if (Files.isRegularFile(path.resolve("activities.csv"))) {
      return List.of(path);
    }
    if (!Files.isDirectory(path)) {
      return List.of();
    }
    try (Stream<Path> children = Files.list(path)) {
      return children
          .filter(child -> Files.isRegularFile(child.resolve("activities.csv")))
          .sorted(Comparator.comparing(child -> child.getFileName().toString()))
          .toList();
    }
  }

  /** One compact JSON report per case. A folder of cases is how one JVM run covers hundreds. */
  public static List<String> reportLines(Path path) throws IOException {
    List<String> lines = new ArrayList<>();
    for (Path folder : caseFolders(path)) {
      lines.add(reportJson(folder));
    }
    return lines;
  }

  private static String write(CaseRead read) throws JsonProcessingException {
    ObjectNode root =
        switch (read) {
          case CaseRead.Refused refused -> refusal(refused.error());
          case CaseRead.ActivitiesOnly only -> activitiesOnly(only);
          case CaseRead.WithRun run ->
              switch (Bridge.calculate(run.activities(), run.market(), run.fund(), run.asOf())) {
                case Bridge.Refused refused -> refusal(refused.error());
                case Bridge.Built built -> report(run, built);
              };
        };
    return JSON.writeValueAsString(root);
  }

  private static ObjectNode refusal(CsvReader.Error error) {
    ObjectNode root = JSON.createObjectNode();
    root.set("error", errorNode(error));
    return root;
  }

  private static ObjectNode activitiesOnly(CaseRead.ActivitiesOnly only) {
    ObjectNode root = JSON.createObjectNode();
    root.set("activities", activitiesNode(only.activities()));
    root.set("warnings", warningsNode(only.warnings()));
    return root;
  }

  private static ObjectNode report(CaseRead.WithRun run, Bridge.Built built) {
    Bridge bridge = built.bridge();
    Picks.Replay replay = built.replay();
    ObjectNode root = JSON.createObjectNode();
    root.put("asOf", run.asOf().toString());
    root.put("fund", run.fund());
    ObjectNode paths = root.putObject("paths");
    paths.put("allOnDayOne", bridge.allOnDayOne());
    paths.put("fundOnYourDates", bridge.fundOnYourDates());
    paths.put("benchmark", bridge.benchmark());
    paths.put("account", bridge.account());
    root.put("cash", cash(run.activities()));
    ObjectNode steps = root.putObject("steps");
    steps.put("whenMoneyArrived", bridge.whenMoneyArrived());
    steps.put("cashAndSales", bridge.cashAndSales());
    steps.put("stockSelection", bridge.stockSelection());
    root.put("headline", bridge.headline());
    root.set("picks", picksNode(replay.picks()));
    root.put("bestPick", replay.bestPick());
    root.put("largestDrag", replay.largestDrag());
    root.set("activities", activitiesNode(run.activities()));
    root.set("warnings", warningsNode(withShortfalls(run.warnings(), built.shortfalls())));
    return root;
  }

  /**
   * Every row's cash. In a file with no deposits, each purchase brought exactly the cash it spent,
   * so purchases are left out.
   */
  private static long cash(List<Activity> activities) {
    boolean deposits = activities.stream().anyMatch(Deposit.class::isInstance);
    return activities.stream()
        .filter(activity -> deposits || !(activity instanceof Buy))
        .mapToLong(Activity::cash)
        .sum();
  }

  /** The reader's warnings, then one {@code withdrawal-shortfall} per short path. */
  private static List<CaseRead.Warning> withShortfalls(
      List<CaseRead.Warning> warnings, List<ContributionPaths.Shortfall> shortfalls) {
    List<CaseRead.Warning> all = new ArrayList<>(warnings);
    for (ContributionPaths.Shortfall shortfall : shortfalls) {
      String date = shortfall.date().toString();
      String path =
          shortfall.path().equals("allOnDayOne") ? "All on day one" : "Fund on your dates";
      all.add(
          new CaseRead.Warning(
              "withdrawal-shortfall",
              Fields.of("date", date, "path", shortfall.path()),
              path + " held fewer fund shares than the withdrawal on " + date + " needed."));
    }
    return all;
  }

  private static ArrayNode picksNode(List<Picks.Pick> picks) {
    ArrayNode rows = JSON.createArrayNode();
    for (Picks.Pick pick : picks) {
      ObjectNode node = rows.addObject();
      node.put("symbol", pick.symbol());
      node.put("impact", pick.impact());
      node.put("dividends", pick.dividends());
      ArrayNode lots = node.putArray("lots");
      for (Picks.Lot lot : pick.lots()) {
        lots.addObject().put("account", lot.account()).put("fund", lot.fund());
      }
    }
    return rows;
  }

  private static ArrayNode activitiesNode(List<Activity> activities) {
    ArrayNode rows = JSON.createArrayNode();
    for (ReportRow row : ReportRow.from(activities)) {
      rows.add(JSON.valueToTree(row));
    }
    return rows;
  }

  private static ArrayNode warningsNode(List<CaseRead.Warning> warnings) {
    ArrayNode rows = JSON.createArrayNode();
    for (CaseRead.Warning warning : warnings) {
      ObjectNode node = rows.addObject();
      node.put("code", warning.code());
      node.set("fields", fieldsNode(warning.fields()));
      node.put("message", warning.message());
    }
    return rows;
  }

  private static ObjectNode errorNode(CsvReader.Error error) {
    ObjectNode node = JSON.createObjectNode();
    node.put("code", error.code());
    node.set("fields", fieldsNode(error.fields()));
    node.put("message", error.message());
    return node;
  }

  private static ObjectNode fieldsNode(Map<String, Object> fields) {
    ObjectNode node = JSON.createObjectNode();
    for (Map.Entry<String, Object> field : fields.entrySet()) {
      Object value = field.getValue();
      if (value instanceof Integer || value instanceof Long) {
        node.put(field.getKey(), ((Number) value).longValue());
      } else if (value instanceof String text) {
        node.put(field.getKey(), text);
      } else if (value instanceof BigDecimal amount) {
        // A shortfall or gap that is not a whole number of dollars stays that field, as text.
        node.put(field.getKey(), amount.toPlainString());
      } else if (value instanceof List<?> texts) {
        ArrayNode array = node.putArray(field.getKey());
        for (Object text : texts) {
          array.add((String) text);
        }
      } else {
        throw new IllegalArgumentException(
            "Report field " + field.getKey() + " is " + value.getClass().getName());
      }
    }
    return node;
  }
}
