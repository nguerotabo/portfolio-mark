package mark;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * A folder of case folders is one batch. Proves every fixture under {@code spec/fixtures}: each
 * line matches that fixture run alone, in name order.
 */
final class FolderOfCasesTest {
  private static final ObjectMapper JSON = new ObjectMapper();

  @Test
  void everyFixtureInOneBatchMatchesItsOwnReport() throws IOException {
    Path root = fixturesRoot();
    List<Path> cases = Cases.caseFolders(root);
    Assertions.assertTrue(cases.size() >= 2, "spec/fixtures should hold the case folders");
    List<String> lines = Cases.reportLines(root);
    Assertions.assertEquals(cases.size(), lines.size());
    for (int i = 0; i < cases.size(); i++) {
      JsonNode batch = JSON.readTree(lines.get(i));
      JsonNode alone = JSON.readTree(Cases.reportJson(cases.get(i)));
      Assertions.assertEquals(alone, batch, cases.get(i).getFileName().toString());
    }
  }

  @Test
  void aCaseFolderStaysOneCase(@TempDir Path root) throws IOException {
    Files.writeString(root.resolve("activities.csv"), "x");
    Path nested = root.resolve("nested");
    Files.createDirectories(nested);
    Files.writeString(nested.resolve("activities.csv"), "y");
    Assertions.assertEquals(List.of(root), Cases.caseFolders(root));
    Assertions.assertEquals(1, Cases.reportLines(fixturesRoot().resolve("half-cent")).size());
  }

  @Test
  void childrenWithoutActivitiesAreSkippedAndTheRestAreNamedInOrder(@TempDir Path root)
      throws IOException {
    Files.createDirectories(root.resolve("notes"));
    Files.createDirectories(root.resolve("b"));
    Files.writeString(root.resolve("b").resolve("activities.csv"), "x");
    Files.createDirectories(root.resolve("a"));
    Files.writeString(root.resolve("a").resolve("activities.csv"), "x");
    List<String> names =
        Cases.caseFolders(root).stream().map(path -> path.getFileName().toString()).toList();
    Assertions.assertEquals(List.of("a", "b"), names);
  }

  private static Path fixturesRoot() {
    Path dir = Path.of("").toAbsolutePath();
    while (dir != null) {
      Path candidate = dir.resolve("spec").resolve("fixtures");
      if (Files.isDirectory(candidate)) {
        return candidate;
      }
      dir = dir.getParent();
    }
    throw new UncheckedIOException(
        new IOException("spec/fixtures not found from " + Path.of("").toAbsolutePath()));
  }
}
