package mark.ledger;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Lines, cells, and columns, shared by the activities reader and the price files. */
public final class Csv {

  /** A file's lines, or, when {@code badLine} is above zero, the first line that is not UTF-8. */
  public record Text(List<String> lines, int badLine) {}

  private Csv() {}

  public static List<String> readLines(Path file) {
    try {
      return Files.readAllLines(file);
    } catch (IOException ex) {
      throw new UncheckedIOException(ex);
    }
  }

  /**
   * The file's lines, split where {@link Files#readAllLines} splits them: at a line feed, a
   * carriage return, or both together. Each line is decoded on its own, and the first one that is
   * not UTF-8 is named instead.
   */
  public static Text readText(Path file) {
    byte[] bytes;
    try {
      bytes = Files.readAllBytes(file);
    } catch (IOException ex) {
      throw new UncheckedIOException(ex);
    }
    CharsetDecoder utf8 =
        StandardCharsets.UTF_8
            .newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    List<String> lines = new ArrayList<>();
    int start = 0;
    for (int i = 0; i <= bytes.length; i++) {
      boolean end = i == bytes.length;
      if (!end && bytes[i] != '\n' && bytes[i] != '\r') {
        continue;
      }
      if (end && start == bytes.length) {
        break;
      }
      try {
        lines.add(utf8.decode(ByteBuffer.wrap(bytes, start, i - start)).toString());
      } catch (CharacterCodingException ex) {
        return new Text(List.of(), lines.size() + 1);
      }
      if (!end && bytes[i] == '\r' && i + 1 < bytes.length && bytes[i + 1] == '\n') {
        i++;
      }
      start = i + 1;
    }
    return new Text(List.copyOf(lines), 0);
  }

  /** The cells of one line. A quoted cell may hold commas, and {@code ""} inside it is a quote. */
  public static List<String> split(String line) {
    List<String> cells = new ArrayList<>();
    StringBuilder current = new StringBuilder();
    boolean quoted = false;
    for (int i = 0; i < line.length(); i++) {
      char c = line.charAt(i);
      if (c == '"') {
        if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') {
          current.append('"');
          i++;
        } else {
          quoted = !quoted;
        }
      } else if (c == ',' && !quoted) {
        cells.add(current.toString());
        current.setLength(0);
      } else {
        current.append(c);
      }
    }
    cells.add(current.toString());
    return cells;
  }

  /** Each trimmed header name and its index. A repeated name keeps its first column. */
  public static Map<String, Integer> columns(List<String> names) {
    Map<String, Integer> columns = new HashMap<>();
    for (int i = 0; i < names.size(); i++) {
      columns.putIfAbsent(names.get(i).trim(), i);
    }
    return columns;
  }

  /** The trimmed cell, or empty when the row is short or the file has no such column. */
  public static String cell(Map<String, Integer> columns, List<String> cells, String name) {
    Integer index = columns.get(name);
    if (index == null || index >= cells.size()) {
      return "";
    }
    return cells.get(index).trim();
  }
}
