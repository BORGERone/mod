package org.slf4j;

/**
 * Compile-time shape of the logger the mod writes its bounded warnings to.
 *
 * <p>Build 478 adds the {@code error} overloads. A failed command registration used to go through a
 * deduped, capped WARN helper, so losing the whole command tree could pass unnoticed; it is now logged
 * at ERROR with the stack trace.</p>
 */
public interface Logger {
    void info(String message);

    void info(String message, Object argument);

    void warn(String message);

    void warn(String message, Object argument);

    void warn(String message, Object first, Object second);

    void warn(String message, Object... arguments);

    void error(String message);

    void error(String message, Object argument);

    void error(String message, Throwable failure);

    void error(String message, Object... arguments);
}
