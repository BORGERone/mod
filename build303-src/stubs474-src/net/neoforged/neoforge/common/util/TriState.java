package net.neoforged.neoforge.common.util;

/**
 * Compile-time mirror (Build 474) of NeoForge 1.21.1 {@code common.util.TriState}.
 *
 * <p>Verified against the NeoForge 1.21.1 source: a public enum with the constants {@code TRUE},
 * {@code DEFAULT}, {@code FALSE} and the three patch helpers. {@code RightClickBlock#setUseBlock}
 * takes this type - build 371 called it with the wrong argument type and threw NoSuchMethodError,
 * which is why build 373 dropped the method from the mirror instead of fixing its descriptor.</p>
 */
public enum TriState {
    TRUE,
    DEFAULT,
    FALSE;

    public boolean isTrue() { return this == TRUE; }
    public boolean isDefault() { return this == DEFAULT; }
    public boolean isFalse() { return this == FALSE; }
}
