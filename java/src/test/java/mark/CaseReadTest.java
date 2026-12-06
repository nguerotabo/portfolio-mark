package mark;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

final class CaseReadTest {
  private static final ObjectMapper JSON = new ObjectMapper();
  private static final String HEADER =
      "effective_date,effective_time,settlement_date,account_id,account_type,activity_type,activity_sub_type,description,direction,symbol,name,currency,quantity,unit_price,commission,net_cash_amount\n";

  @Test
  void aRunFileSuppliesTheAsOfDateAndTheFund() {
    CaseRead.WithRun read =
        assertInstanceOf(CaseRead.WithRun.class, CaseRead.read(fixture("deposit-quantity")));
    assertEquals(LocalDate.parse("2026-06-22"), read.asOf());
    assertEquals("FUND", read.fund());
    assertEquals(1, read.activities().size());
    assertEquals(2, read.activities().get(0).sourceRow());
    assertTrue(read.warnings().isEmpty());
    assertEquals(2, read.market().closes().size());
    assertEquals("100", read.market().closes().get(0).close());
    assertTrue(read.market().distributions().isEmpty());
  }

  @Test
  void aFolderWithoutRunJsonOnlyReads(@TempDir Path folder) throws Exception {
    Files.writeString(
        folder.resolve("activities.csv"),
        """
        effective_date,effective_time,settlement_date,account_id,account_type,activity_type,activity_sub_type,description,direction,symbol,name,currency,quantity,unit_price,commission,net_cash_amount
        2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,10,10,0,-100
        """);
    CaseRead.ActivitiesOnly read =
        assertInstanceOf(CaseRead.ActivitiesOnly.class, CaseRead.read(folder));
    assertEquals(1, read.activities().size());
    assertTrue(read.warnings().isEmpty());
    assertTrue(read.market().closes().isEmpty());
  }

  @Test
  void anAsOfDateBeforeTheLastActivityRefuses() {
    CaseRead.Refused read =
        assertInstanceOf(CaseRead.Refused.class, CaseRead.read(fixture("refuse-as-of")));
    assertEquals("as-of", read.error().code());
    assertEquals("2026-06-01", read.error().fields().get("asOf"));
    assertEquals("2026-06-10", read.error().fields().get("lastActivity"));
  }

  @Test
  void aFractionalShortfallIsTextInTheReport(@TempDir Path folder) throws Exception {
    Files.writeString(
        folder.resolve("activities.csv"),
        HEADER
            + """
            2026-06-01,,,DEMO,,MoneyMovement,EFT,,,,,CAD,10,,,10
            2026-06-02,,,DEMO,,Trade,BUY,,,Stock A,,CAD,1,10.25,0,-10.25
            """);
    JsonNode shortfall = refusal(folder, "cash-below-zero").get("shortfall");
    assertTrue(shortfall.isTextual());
    assertEquals("0.25", shortfall.asText());
  }

  @Test
  void aFractionalGapIsTextInTheReport(@TempDir Path folder) throws Exception {
    Files.writeString(
        folder.resolve("activities.csv"),
        HEADER
            + """
            2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,1,10,0,-10.25
            """);
    JsonNode gap = refusal(folder, "cash").get("gap");
    assertTrue(gap.isTextual());
    assertEquals("0.25", gap.asText());
  }

  @Test
  void aReaderRefusalStopsBeforeTheRunFile() {
    CaseRead.Refused read =
        assertInstanceOf(CaseRead.Refused.class, CaseRead.read(fixture("refuse-column")));
    assertEquals("column", read.error().code());
    assertEquals("symbol", read.error().fields().get("column"));
  }

  private static JsonNode refusal(Path folder, String code) throws Exception {
    JsonNode error = JSON.readTree(Cases.reportJson(folder)).get("error");
    assertEquals(code, error.get("code").asText());
    return error.get("fields");
  }

  private static Path fixture(String name) {
    Path dir = Path.of("").toAbsolutePath();
    while (dir != null) {
      Path candidate = dir.resolve("spec").resolve("fixtures").resolve(name);
      if (Files.isDirectory(candidate)) {
        return candidate;
      }
      dir = dir.getParent();
    }
    throw new IllegalStateException("missing fixture " + name);
  }
}
