package mark.ledger;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

/** A refusal's or a warning's fields, kept in the order the spec lists their keys. */
public final class Fields {

  private Fields() {}

  public static Map<String, Object> of(String key, Object value) {
    return ordered(key, value);
  }

  public static Map<String, Object> of(String key1, Object value1, String key2, Object value2) {
    return ordered(key1, value1, key2, value2);
  }

  public static Map<String, Object> of(
      String key1, Object value1, String key2, Object value2, String key3, Object value3) {
    return ordered(key1, value1, key2, value2, key3, value3);
  }

  private static Map<String, Object> ordered(Object... keysAndValues) {
    Map<String, Object> fields = new LinkedHashMap<>();
    for (int i = 0; i < keysAndValues.length; i += 2) {
      fields.put((String) keysAndValues[i], Objects.requireNonNull(keysAndValues[i + 1]));
    }
    return Collections.unmodifiableMap(fields);
  }
}
