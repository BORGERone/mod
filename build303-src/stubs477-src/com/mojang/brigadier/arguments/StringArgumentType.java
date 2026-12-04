package com.mojang.brigadier.arguments;

import com.mojang.brigadier.context.CommandContext;

/**
 * Compile-time mirror (Build 477): Build 425's mirror plus {@link #string()}.
 *
 * <p>{@code StringArgumentType.string()} is already called by the base jar (invokestatic, alongside
 * {@code word()} and {@code getString(CommandContext, String)}), so the call and its kind are proved by
 * the running mod. A schematic's file name may contain spaces, which {@code word()} would cut short -
 * {@code /settledlands anchor inspect "my build"} has to arrive whole.</p>
 */
public class StringArgumentType implements ArgumentType<String> {
    private StringArgumentType() {}

    public static StringArgumentType word() {
        return new StringArgumentType();
    }

    /** A quoted-or-single-word string: everything up to the closing quote, spaces included. */
    public static StringArgumentType string() {
        return new StringArgumentType();
    }

    public static String getString(CommandContext<?> context, String name) {
        return "";
    }
}
