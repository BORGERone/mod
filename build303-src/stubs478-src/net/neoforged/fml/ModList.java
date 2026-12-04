package net.neoforged.fml;

import java.util.Optional;

/**
 * Compile-time mirror (Build 478): the loader's list of mods.
 *
 * <p>Every member here is already invoked by the base jar - {@code ModList.get()},
 * {@code getModContainerById(String)} and {@code isLoaded(String)} - so the calls and their kinds are
 * proved by the running mod. Build 478 needs them to say which jar the game really loaded, instead of
 * assuming the newest file in the mods folder is the one in memory.</p>
 */
public class ModList {

    public static ModList get() {
        return new ModList();
    }

    public Optional<ModContainer> getModContainerById(String id) {
        return Optional.empty();
    }

    public boolean isLoaded(String id) {
        return false;
    }
}
